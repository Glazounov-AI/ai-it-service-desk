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

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + ':' + hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ITERATIONS).hex()

class OperatorAuth:
    def __init__(self, repo):
        self.repo = repo
        self.credentials = None
        if path := os.getenv("SERVICE_DESK_OPERATOR_CREDENTIAL_DB"):
            from .operator_credentials import Credentials
            self.credentials = Credentials(path)
        with repo.connection(write=True) as db:
            db.executescript('CREATE TABLE IF NOT EXISTS operator_sessions (token_hash TEXT PRIMARY KEY, expires INTEGER, credential TEXT); CREATE TABLE IF NOT EXISTS operator_attempts (bucket INTEGER PRIMARY KEY, count INTEGER);')

    def current_hash(self):
        return self.credentials.current() if self.credentials else os.getenv("SERVICE_DESK_OPERATOR_PASSWORD_HASH", "")

    def change_password(self, token, current, new):
        if not self.identify(token):
            raise SessionError(401, "Operator authentication required")
        if not self.credentials:
            raise SessionError(409, "Credential store not configured")
        try:
            status = self.credentials.change(current, new)
        except ValueError:
            raise SessionError(422, "Password length outside policy") from None
        if status != 200:
            raise SessionError(status, "Password change rejected")
        import logging
        logging.getLogger(__name__).info("operator password changed")

    def login(self, password, scope="local"):
        expected = self.current_hash()
        bucket = int(time.time()) // 300
        with self.repo.connection(write=True) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM operator_attempts_v2 WHERE bucket < ?', (bucket,))
            db.execute('INSERT INTO operator_attempts_v2 VALUES (?,?,1) ON CONFLICT(scope,bucket) DO UPDATE SET count=count+1', (scope,bucket))
            count = db.execute('SELECT count FROM operator_attempts_v2 WHERE scope=? AND bucket=?', (scope,bucket)).fetchone()[0]
        if count > 10:
            raise SessionError(429, 'Too many login attempts')
        try:
            salt, digest = expected.split(':')
            salt_bytes = bytes.fromhex(salt)
            valid = (len(salt_bytes) == 16 and len(bytes.fromhex(digest)) == 32
                     and hmac.compare_digest(hashlib.pbkdf2_hmac('sha256', password.encode(), salt_bytes, ITERATIONS).hex(), digest))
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
        expected = self.current_hash()
        if not expected: return False
        with self.repo.connection() as db:
            return bool(db.execute('SELECT 1 FROM operator_sessions WHERE token_hash=? AND expires>? AND credential=?', (self.digest(token), int(time.time()), self.digest(expected))).fetchone())

    def revoke(self, token):
        if token and len(token)<=128:
            with self.repo.connection(write=True) as db:
                db.execute('DELETE FROM operator_sessions WHERE token_hash=?', (self.digest(token),))
