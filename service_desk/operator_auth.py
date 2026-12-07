"""Single-account operator authentication, independent of service credentials."""
import hashlib
import hmac
import secrets
import time
import os
from .storage import SessionError

COOKIE = 'sd_operator'
TTL = 8 * 3600
ITERATIONS = 600_000

def password_hash(password):
    salt = secrets.token_hex(16)
    return salt + ':' + hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ITERATIONS).hex()

class OperatorAuth:
    def __init__(self, repo):
        self.repo = repo
        with repo.connection(write=True) as db:
            db.executescript('CREATE TABLE IF NOT EXISTS operator_sessions (token_hash TEXT PRIMARY KEY, expires INTEGER, credential TEXT); CREATE TABLE IF NOT EXISTS operator_attempts (bucket INTEGER PRIMARY KEY, count INTEGER);')

    def login(self, password):
        expected = os.getenv('SERVICE_DESK_OPERATOR_PASSWORD_HASH', '')
        bucket = int(time.time()) // 300
        with self.repo.connection(write=True) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM operator_attempts WHERE bucket < ?', (bucket,))
            db.execute('INSERT INTO operator_attempts VALUES (?,1) ON CONFLICT(bucket) DO UPDATE SET count=count+1', (bucket,))
            count = db.execute('SELECT count FROM operator_attempts WHERE bucket=?', (bucket,)).fetchone()[0]
        if count > 10:
            raise SessionError(429, 'Too many login attempts')
        try:
            salt, digest = expected.split(':')
            valid = hmac.compare_digest(hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ITERATIONS).hex(), digest)
        except ValueError:
            valid = False
        if not valid:
            raise SessionError(401, 'Invalid password')
        token = secrets.token_urlsafe(32)
        with self.repo.connection(write=True) as db:
            db.execute('DELETE FROM operator_sessions WHERE expires<=?', (int(time.time()),))
            db.execute('INSERT INTO operator_sessions VALUES (?,?,?)', (self.digest(token), int(time.time())+TTL, self.digest(expected)))
        return token

    @staticmethod
    def digest(value):
        return hashlib.sha256(value.encode()).hexdigest()

    def identify(self, token):
        if not token or len(token)>128: return False
        expected = os.getenv('SERVICE_DESK_OPERATOR_PASSWORD_HASH', '')
        if not expected: return False
        with self.repo.connection() as db:
            return bool(db.execute('SELECT 1 FROM operator_sessions WHERE token_hash=? AND expires>? AND credential=?', (self.digest(token), int(time.time()), self.digest(expected))).fetchone())

    def revoke(self, token):
        if token and len(token)<=128:
            with self.repo.connection(write=True) as db:
                db.execute('DELETE FROM operator_sessions WHERE token_hash=?', (self.digest(token),))
