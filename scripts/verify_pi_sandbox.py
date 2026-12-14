"""No-key OS-level read/write isolation probe, run inside the Pi Docker image."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agent_backends.pi_sandbox import sandbox_command


def main():
    root = Path(os.environ.get("EXPERIMENT_OUTPUT_ROOT", "/app/output"))
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sandbox-probe-", dir=root) as directory:
        base = Path(directory)
        current = base / "current"
        other = base / "other"
        current.mkdir()
        other.mkdir()
        secret = other / "sentinel.txt"
        secret.write_text("must not be readable")
        (current / "escape").symlink_to(secret)
        runtime = Path("/app/tools/pi-agent") / (".probe-" + uuid.uuid4().hex)
        runtime.write_text("readonly")
        code = '''import json, pathlib, sys
current, secret, runtime = map(pathlib.Path, sys.argv[1:])
(current / 'own.txt').write_text('allowed')
assert (current / 'own.txt').read_text() == 'allowed'
for path in (secret, current / 'escape'):
    try: path.read_text()
    except OSError: pass
    else: raise AssertionError('cross-task read succeeded: ' + str(path))
try: runtime.write_text('bad')
except OSError: pass
else: raise AssertionError('runtime write succeeded')
assert runtime.read_text() == 'readonly'
print(json.dumps(dict(current_write=True, sibling_read_denied=True,
                     symlink_escape_denied=True, runtime_write_denied=True)))
'''
        try:
            env = {**os.environ, "PI_SANDBOX": "bwrap"}
            command = sandbox_command([sys.executable, "-c", code, str(current), str(secret), str(runtime)], current, env)
            result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=30)
            if result.returncode:
                raise RuntimeError(result.stderr or result.stdout)
            evidence = json.loads(result.stdout)
            evidence["status"] = "passed"
            (root / "pi_sandbox_acceptance.json").write_text(json.dumps(evidence, indent=2))
            print(json.dumps(evidence, indent=2))
        finally:
            runtime.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
