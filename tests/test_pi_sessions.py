"""Real Pi SDK against a local deterministic SSE provider; no paid API calls."""
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agent_backends.pi_backend import PiBackend


@unittest.skipUnless(shutil.which("node"), "Node is required for SDK lifecycle tests")
class PiSessionTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.requests = []
        self.tool_loop = False
        self.provider_error = None
        self.compaction_mode = "off"
        self.trigger_compaction = False
        self.known_feedback = None
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                owner.requests.append(payload)
                if owner.provider_error:
                    status, message = owner.provider_error
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": {"message": message, "type": "fixture_error"}}).encode())
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                delta = {"role": "assistant", "content": "done"}
                finish = "stop"
                if owner.tool_loop or (owner.trigger_compaction and len(owner.requests) == 1):
                    delta = {"role": "assistant", "tool_calls": [{"index": 0,
                        "id": "call_" + str(len(owner.requests)), "type": "function",
                        "function": {"name": "read", "arguments": json.dumps({"path": "note.txt"})}}]}
                    finish = "tool_calls"
                    if owner.trigger_compaction:
                        # More than keepRecentTokens, so the SDK has a real cut
                        # point. High provider usage alone cannot create one.
                        delta["content"] = "fixture history " * 5000
                for part, reason in ((delta, None), ({}, finish)):
                    chunk = {"id": "fixture", "object": "chat.completion.chunk", "created": 1,
                             "model": "fixture", "choices": [{"index": 0, "delta": part, "finish_reason": reason}]}
                    self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
                if owner.trigger_compaction:
                    usage = {"prompt_tokens": 250000 if len(owner.requests) == 1 else 100,
                             "completion_tokens": 10, "total_tokens": 250010 if len(owner.requests) == 1 else 110}
                    self.wfile.write(("data: " + json.dumps({"id": "fixture", "object": "chat.completion.chunk",
                        "created": 1, "model": "fixture", "choices": [], "usage": usage}) + "\n\n").encode())
                self.wfile.write(b"data: [DONE]\n\n")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.config = self.root / "config"
        self.config.mkdir()
        (self.config / "models.json").write_text(json.dumps({"providers": {"fixture": {
            "baseUrl": f"http://127.0.0.1:{self.server.server_port}/v1",
            "api": "openai-completions", "apiKey": "fixture-only",
            "models": [{"id": "fixture", "name": "fixture", "reasoning": False,
                        "input": ["text"], "contextWindow": 32000, "maxTokens": 1024,
                        "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0}}]
        }}}), encoding="utf-8")

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.directory.cleanup()

    def invoke(self, name, prompt, turns=2):
        workspace = self.root / name
        workspace.mkdir(exist_ok=True)
        (workspace / "note.txt").write_text("fixture tool result")
        (workspace / "AGENTS.md").write_text("AMBIENT_INSTRUCTION_MUST_NOT_LOAD")
        backend = PiBackend("fixture", logging.getLogger(), "no_tools", False)
        backend.setup_workspace(workspace, {})
        if self.known_feedback:
            for feedback in self.known_feedback:
                backend.register_feedback(feedback)
        env = {**os.environ, "PI_AGENT_DIR": str(self.config), "PI_PROVIDER": "fixture",
               "PI_API_KEY": "fixture-only", "PI_NODE_PATH": shutil.which("node"),
               "PI_SANDBOX": "off", "PI_MAX_TURNS": str(turns), "PI_THINKING_LEVEL": "off",
               "PI_TIMEOUT_SECONDS": "90"}
        env["PI_COMPACTION_MODE"] = self.compaction_mode
        result = asyncio.run(backend.execute_prompt(prompt, env, workspace, "phase2"))
        events = [json.loads(line) for line in (workspace / "phase2_pi_events.jsonl").read_text().splitlines()]
        return result, events

    def test_rules_and_repeated_phases_have_empty_independent_history(self):
        ids = []
        for name, prompt in (("rule-a", "UNIQUE_A"), ("rule-b", "UNIQUE_B"), ("rule-a", "REPAIR_A")):
            result, events = self.invoke(name, prompt)
            self.assertEqual(result["returncode"], 0, (result, events))
            start = next(e for e in events if e["type"] == "session_start")
            self.assertEqual(start["initialMessageCount"], 0)
            self.assertFalse(start["compaction"])
            self.assertFalse(start["retry"])
            ids.append(start["sessionId"])
            user_messages = [m for m in self.requests[-1]["messages"] if m["role"] == "user"]
            self.assertEqual(len(user_messages), 1)
            self.assertIn(prompt, json.dumps(user_messages))
            self.assertNotIn("AMBIENT_INSTRUCTION_MUST_NOT_LOAD", json.dumps(self.requests[-1]))
        self.assertEqual(len(set(ids)), 3)
        self.assertNotIn("UNIQUE_A", json.dumps(self.requests[-1]))

    def test_tool_loop_stops_before_third_model_request(self):
        self.tool_loop = True
        result, events = self.invoke("loop", "Read note.txt repeatedly", turns=2)
        self.assertNotEqual(result["returncode"], 0)
        self.assertEqual(result["stop_reason"], "max_turns", result["stderr"])
        self.assertEqual(len(self.requests), 2)
        self.assertEqual(sum(e["type"] == "tool_execution_start" for e in events), 2)
        self.assertTrue(any(e["type"] == "session_end" for e in events))

    def test_context_overflow_does_not_compact_or_retry(self):
        self.provider_error = (400, "maximum context length exceeded")
        result, events = self.invoke("overflow", "overflow fixture")
        self.assertEqual(result["stop_reason"], "context_limit", (result, events))
        self.assertNotEqual(result["returncode"], 0)
        self.assertEqual(len(self.requests), 1)

    def test_rate_limit_does_not_retry(self):
        self.provider_error = (429, "rate limited")
        result, events = self.invoke("rate-limit", "rate limit fixture")
        self.assertEqual(result["stop_reason"], "model_error", (result, events))
        self.assertEqual(len(self.requests), 1)

    def test_three_modes_compact_through_real_sdk(self):
        self.trigger_compaction = True
        for mode in ("native", "priority", "layered"):
            with self.subTest(mode=mode):
                self.requests.clear()
                self.compaction_mode = mode
                result, events = self.invoke(mode, "Read note.txt then report done.", turns=3)
                self.assertEqual(result["returncode"], 0, (result, events))
                self.assertTrue(any(e["type"] == "compaction_completed" for e in events), events)
                self.assertTrue(any(e["type"] == "compaction_usage" for e in events), events)
                self.assertEqual(len(self.requests), 3 if mode == "native" else 2)
                self.assertEqual(result['api_usage']['total_output_tokens'], 30 if mode == 'native' else 20)
                self.assertNotIn("PRIVATE", json.dumps(self.requests))

    def test_enabled_compaction_still_does_not_retry_overflow(self):
        self.compaction_mode = "native"
        self.provider_error = (400, "maximum context length exceeded")
        result, events = self.invoke("native-overflow", "overflow fixture")
        self.assertEqual(result["stop_reason"], "context_limit", (result, events))
        self.assertEqual(len(self.requests), 1)

    def test_oversized_protected_prompt_stops_before_provider(self):
        self.compaction_mode = 'priority'
        result, events = self.invoke('pinned-too-large', 'PINNED ' * 150000)
        self.assertEqual(result['stop_reason'], 'context_limit', (result, events))
        self.assertEqual(len(self.requests), 0)

    def test_priority_feedback_reaches_next_provider_request(self):
        self.trigger_compaction = True
        self.known_feedback = ['ROUND1\n**Successfully targeted positive samples:**\n   - "TP_MARKER' + 't' * 800000 + '"\n',
            'ROUND2\nNo additional sample feedback.\n',
            'ROUND3\nNo additional sample feedback.\n',
            'ROUND4\n**Missed positive samples (focus on these):**\n   - "FN_MARKER' + 'n' * 100000 + '"\n']
        for mode in ('priority', 'layered'):
            with self.subTest(mode=mode):
                self.requests.clear()
                self.compaction_mode = mode
                result, events = self.invoke(mode + '-feedback', 'PINNED_TASK\n' + '\n'.join(self.known_feedback), turns=3)
                self.assertEqual(result['returncode'], 0, result['stderr'])
                final_request = json.dumps(self.requests[-1])
                self.assertIn('PINNED_TASK', final_request)
                self.assertIn('FN_MARKER', final_request)
                self.assertNotIn('TP_MARKER', final_request)
                self.assertTrue(any(e['type'] == 'compaction_completed' for e in events))


if __name__ == "__main__":
    unittest.main()
