"""Measurement helpers for the PPT first-success experiment (stdlib only)."""
import json
import time
from pathlib import Path


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


def parse_codex_usage(stdout):
    """Prefer completed-turn usage; cached/reasoning counts are subsets.

    Legacy cumulative total_token_usage frames must not be summed.
    Unknown formats are missing measurements, never zero-cost calls.
    """
    turns, legacy, cumulative = [], [], None
    for line in stdout.splitlines():
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if obj.get('type') == 'turn.completed' and isinstance(obj.get('usage'), dict):
            turns.append(obj['usage'])
        msg = obj.get('msg') or obj.get('payload') or {}
        if msg.get('type') == 'token_count':
            info = msg.get('info') or {}
            if info.get('total_token_usage'):
                cumulative = info['total_token_usage']
            elif 'input_tokens' in msg and 'output_tokens' in msg:
                legacy.append(msg)
    frames = turns or ([cumulative] if cumulative is not None else legacy)
    complete = bool(frames) and all('input_tokens' in f and 'output_tokens' in f for f in frames)
    inp = sum(int(f.get('input_tokens', 0)) for f in frames)
    out = sum(int(f.get('output_tokens', 0)) for f in frames)
    return dict(input_tokens=inp, output_tokens=out, total_tokens=inp + out,
                cached_input_tokens=sum(int(f.get('cached_input_tokens', 0)) for f in frames),
                reasoning_output_tokens=sum(int(f.get('reasoning_output_tokens', 0)) for f in frames),
                usage_complete=complete and inp + out > 0, usage_frames=len(frames),
                usage_source='turn.completed' if turns else 'legacy' if frames else 'missing')


class Journal:
    def __init__(self, output, task_id, method, limit, round_unit, resume=False):
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=True)
        self.started = time.monotonic()
        self.elapsed_offset = 0.0
        self.meta = dict(task_id=task_id, method=method, max_rounds=limit, round_unit=round_unit)
        self.calls = []
        self.candidates = []
        if resume:
            previous_result = json.loads((self.output / 'result.json').read_text(encoding='utf-8'))
            if previous_result.get('status') not in ('exhausted', 'error'):
                raise ValueError('Only exhausted or explicitly recovered error trajectories can be continued')
            self.elapsed_offset = float(previous_result.get('elapsed_seconds') or 0)
            for line in (self.output / 'events.jsonl').read_text(encoding='utf-8').splitlines():
                event = json.loads(line)
                if event.get('event') == 'usage':
                    self.calls.append(event)
                elif event.get('event') == 'candidate':
                    self.candidates.append(event)

    def emit(self, event):
        event = dict(elapsed_seconds=self.elapsed_offset + time.monotonic() - self.started, **event)
        with (self.output / 'events.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + '\n')
        return event

    def usage(self, phase, usage):
        self.calls.append(self.emit(dict(event='usage', phase=phase, **usage)))

    def totals(self):
        total = sum(c['total_tokens'] for c in self.calls)
        complete = bool(self.calls) and all(c['usage_complete'] for c in self.calls)
        return dict(observed_total_tokens=total, total_tokens=total if complete else None,
                    usage_complete=complete, llm_sessions=len(self.calls),
                    input_tokens=sum(c['input_tokens'] for c in self.calls),
                    output_tokens=sum(c['output_tokens'] for c in self.calls))

    def candidate(self, attempt, success, **extra):
        item = self.emit(dict(event='candidate', attempt=attempt, success=bool(success),
                              **self.totals(), **extra))
        self.candidates.append(item)
        save(self.output / 'progress.json', dict(**self.meta, latest=item))
        return item

    def finish(self, error=None, native_success=False):
        first = next((c for c in self.candidates if c['success']), None)
        result = dict(**self.meta, **self.totals(), success=first is not None,
                      native_success=bool(native_success), first_success=first,
                      candidate_count=len(self.candidates), error=error,
                      elapsed_seconds=self.elapsed_offset + time.monotonic() - self.started)
        result['status'] = 'success' if first else 'error' if error else 'exhausted'
        save(self.output / 'result.json', result)
        return result
