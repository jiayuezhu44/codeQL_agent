import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { AgentMessage } from "@earendil-works/pi-agent-core";
import { Compactor, PARAMETERS, chars, publicMessages } from "./compaction.js";

const user = (text: string): AgentMessage => ({ role: "user", content: text, timestamp: 1 });
const tool = (id: string, size: number): AgentMessage => ({ role: "toolResult", toolCallId: id,
  toolName: "read", content: [{ type: "text", text: "x".repeat(size) }], isError: false, timestamp: 1 });
function fixture(run: (c: Compactor, dir: string, events: unknown[]) => void, overrides = {}) {
  const root = mkdtempSync(join(tmpdir(), "pi-compaction-")); const dir = join(root, "task"); mkdirSync(dir);
  const events: unknown[] = [];
  try { run(new Compactor(dir, root, "test", [], e => events.push(e), { ...PARAMETERS, ...overrides }), dir, events); }
  finally { rmSync(root, { recursive: true, force: true }); }
}

test("latest large batch is persisted intact, IDs retained and projection stable", () => fixture((c, dir, events) => {
  const messages = [user("instructions"), tool("one", 90000), tool("two", 90000)];
  const after = c.project(messages);
  assert.ok(chars(after) < chars(messages));
  assert.equal((after[1] as any).toolCallId, "one");
  assert.deepEqual(c.project(messages), after);
  const text = (after[1] as any).content[0].text;
  const path = text.match(/archived: (.*?)\]/)[1];
  assert.ok(path.startsWith(dir));
  assert.deepEqual(JSON.parse(readFileSync(path, "utf8")), messages[1]);
  assert.ok(JSON.stringify(events).includes("tool_result_budget"));
}));

test("priority removes TP before FP and FN; task text stays exact", () => fixture((c) => {
  const tp = "TP_evidence_" + "t".repeat(10000);
  const fp = "FP_evidence_" + "p".repeat(10000);
  const fn = "FN_evidence_" + "n".repeat(10000);
  c.feedback.push({text: tp, outcome: "TP"}, {text: fp, outcome: "FP"}, {text: fn, outcome: "FN"});
  const summary = c.summarize([user(`PINNED TASK\n${tp}\n${fp}\n${fn}`)], []);
  assert.ok(summary.includes("PINNED TASK")); assert.ok(summary.includes(fn));
  assert.ok(summary.includes(fp)); assert.ok(!summary.includes(tp));
}, { targetChars: 28000, targetTokens: 10000 }));

test("unclassified task instructions cannot silently be discarded", () => fixture(c => {
  assert.throws(() => c.summarize([user("task".repeat(10000))], []), /Protected/);
}, { targetChars: 10000, targetTokens: 10000 }));

test("micro counts tool results even when user messages are interleaved", () => fixture((c, _dir, events) => {
  const messages = Array.from({length: 12}, (_, i) => [tool(String(i), 3000), user('interleaved')]).flat();
  // An assistant boundary means older results have already been consumed.
  messages.push({role: "assistant", content: [{type: "text", text: "continue"}]} as AgentMessage);
  const after = c.project(messages, true);
  assert.ok(JSON.stringify(events).includes("micro_compact"));
  assert.deepEqual(after.filter(m => m.role === 'toolResult').slice(-6), messages.filter(m => m.role === 'toolResult').slice(-6));
}, { targetChars: 23000, targetTokens: 10000 }));

test("fit truncates largest remaining results with preview without breaking IDs", () => fixture((c, _dir, events) => {
  const messages = [tool("small", 4000), tool("large", 9000)];
  const after = c.project(messages, true);
  assert.equal((after[1] as any).toolCallId, "large");
  assert.ok((after[1] as any).content[0].text.includes("Preview:"));
  assert.ok(JSON.stringify(events).includes("fit_tool_results"));
}, { targetChars: 7000, targetTokens: 10000 }));

test("archives for summaries never contain private thinking", () => fixture(c => {
  const messages = [{role: "assistant", content: [{type: "thinking", thinking: "PRIVATE"}, {type: "text", text: "PUBLIC"}]}] as AgentMessage[];
  assert.ok(!JSON.stringify(publicMessages(messages)).includes("PRIVATE"));
  const summary = c.summarize(messages, []);
  const path = summary.split("Full archive: ")[1].split("\n")[0];
  assert.ok(!readFileSync(path, "utf8").includes("PRIVATE"));
}));

test("a twice-reduced tool result never grows back on another projection", () => fixture(c => {
  const original = tool('large', 160000);
  const first = c.project([original]);
  const history = [first[0], ...Array.from({length: 6}, (_, i) => tool('recent' + i, 600)),
    { role: 'assistant', content: [{ type: 'text', text: 'consumed' }] } as AgentMessage,
    ...Array.from({length: 6}, () => user('pinned'.repeat(2000)))];
  const second = c.project(history, true);
  assert.ok(chars(second[0]) < chars(first[0]));
  assert.deepEqual(c.project([original])[0], second[0]);
}, {targetChars: 60000, targetTokens: 20000}));
