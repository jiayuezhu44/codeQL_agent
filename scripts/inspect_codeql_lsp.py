"""Print the capabilities advertised by a local CodeQL language server."""
import argparse
import json
import queue
import subprocess
import threading
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--codeql', required=True)
    parser.add_argument('--workspace', default='.')
    parser.add_argument('--timeout', type=float, default=60)
    args = parser.parse_args()
    workspace = Path(args.workspace).resolve()
    messages = queue.Queue()
    proc = subprocess.Popen(
        [args.codeql, 'execute', 'language-server', '--check-errors=ON_CHANGE'],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )

    def read():
        try:
            while True:
                headers = {}
                while True:
                    line = proc.stdout.readline()
                    if not line:
                        raise EOFError('Language server closed stdout')
                    if line in (b'\r\n', b'\n'):
                        break
                    key, value = line.decode().split(':', 1)
                    headers[key.lower()] = value.strip()
                payload = proc.stdout.read(int(headers['content-length']))
                messages.put(json.loads(payload))
        except Exception as exc:
            messages.put(exc)

    threading.Thread(target=read, daemon=True).start()
    def send(message):
        payload = json.dumps(message).encode()
        proc.stdin.write(f'Content-Length: {len(payload)}\r\n\r\n'.encode() + payload)
        proc.stdin.flush()

    request = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                          'params': {'processId': None, 'rootUri': workspace.as_uri(),
                                     'capabilities': {},
                                     'workspaceFolders': [{'uri': workspace.as_uri(),
                                                           'name': workspace.name}]}}
    try:
        send(request)
        while True:
            try:
                message = messages.get(timeout=args.timeout)
            except queue.Empty:
                raise SystemExit(f'No LSP response within {args.timeout:g}s; initialization was not verified.')
            if isinstance(message, Exception):
                raise message
            if 'method' in message and 'id' in message:
                result = [] if message['method'] == 'workspace/configuration' else None
                send({'jsonrpc': '2.0', 'id': message['id'], 'result': result})
                continue
            if message.get('id') == 1:
                if 'error' in message:
                    raise RuntimeError(message['error'])
                print(json.dumps(message['result'], indent=2))
                return
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


if __name__ == '__main__':
    main()
