import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError


def call(path, body=None, headers=None, expected=200):
    h = dict(headers or {})
    if body is not None:
        h['Content-Type'] = 'application/json'
    req = Request(f'http://127.0.0.1:{PORT}' + path,
                  data=None if body is None else json.dumps(body).encode(), headers=h)
    try:
        with urlopen(req, timeout=10) as r:
            status, data, trace = r.status, json.load(r), r.headers.get('X-Request-ID')
    except HTTPError as r:
        status, data, trace = r.code, json.load(r), r.headers.get('X-Request-ID')
    assert status == expected, (path, status, data)
    assert trace, path
    return data


def wait_ready(proc, path):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError('Application exited')
        try:
            call(path)
            return
        except (OSError, AssertionError):
            time.sleep(1)
    raise RuntimeError('Readiness timeout')


def main():
    assert os.getuid() == 10001
    setup()
    proc = subprocess.Popen(COMMAND)
    try:
        wait_ready(proc, READY)
        checks()
        print('SMOKE: PASS', flush=True)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


PORT = 9992
READY = '/health'
COMMAND = [sys.executable, '-m', 'uvicorn', 'service_desk.api:app', '--host', '127.0.0.1', '--port', str(PORT)]
KEY = 'ci-only-key'


def setup():
    import hashlib
    p = Path('/tmp/ci-users.json')
    p.write_text(json.dumps([{'id': 'ci-user', 'sha256': hashlib.sha256(KEY.encode()).hexdigest()}]))
    os.environ.update(SERVICE_DESK_DB_PATH='/data/service_desk.db', SERVICE_DESK_USERS_FILE=str(p), SERVICE_DESK_LOCAL_PROCEDURES='true', SERVICE_DESK_MANAGED_DIAGNOSTICS='true', SERVICE_DESK_DIAGNOSTIC_LOOKUP='local', SERVICE_DESK_GENERATION_ENABLED='false')


def checks():
    h = {'Authorization': 'Bearer ' + KEY}
    call('/identity', expected=401)
    assert call('/identity', headers=h) == {'user_id': 'ci-user', 'auth_required': True}
    data = call('/procedures/KB-007', headers=h)
    assert data['model'] == 'local-procedure' and 'Outlook' in data['answer']
    assert all(v == 0 for v in data['usage'].values())
    session = call('/sessions', {'user_id': 'ignored'}, h, 201)
    assert session['user_id'] == 'ci-user'
    data = call('/sessions/' + session['id'] + '/messages', {'query': 'Не запускается Outlook'}, h)
    assert data['answer'] and all(v == 0 for v in data['usage'].values()), data
    assert call('/sessions/' + session['id'] + '/close', {}, h)['status'] == 'closed'


if __name__ == '__main__':
    main()
