import hashlib
import secrets
import time
import os
from .storage import SessionError

COOKIE = "sd_client"

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

class PublicAccess:
    def __init__(self, repo):
        self.repo = repo
        with repo.connection(write=True) as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS public_clients(token_hash TEXT PRIMARY KEY, owner TEXT UNIQUE, created INTEGER, touched INTEGER);
            CREATE TABLE IF NOT EXISTS public_limits(subject TEXT, bucket INTEGER, kind TEXT, count INTEGER, PRIMARY KEY(subject,bucket,kind));""")

    def limit(self, subject, kind, seconds, maximum):
        bucket = int(time.time()) // seconds
        with self.repo.connection(write=True) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM public_limits WHERE kind=? AND bucket<?", (kind,bucket-1))
            db.execute("INSERT INTO public_limits VALUES(?,?,?,1) ON CONFLICT(subject,bucket,kind) DO UPDATE SET count=count+1", (subject,bucket,kind))
            if db.execute("SELECT count FROM public_limits WHERE subject=? AND bucket=? AND kind=?",(subject,bucket,kind)).fetchone()[0]>maximum:
                raise SessionError(429,"Лимит запросов")

    def identify(self, token):
        if not token or len(token)>128: return None
        now=int(time.time())
        with self.repo.connection(write=True) as db:
            row=db.execute("SELECT * FROM public_clients WHERE token_hash=?",(digest(token),)).fetchone()
            if not row or now-row['created']>=604800 or now-row['touched']>=86400: return None
            db.execute("UPDATE public_clients SET touched=? WHERE token_hash=?",(now,digest(token)))
            return row['owner']

    def issue(self, ip):
        self.limit(ip,'issue',3600,20)
        self.limit('global','issue_global',3600,200)
        token=secrets.token_urlsafe(32); owner='public-'+secrets.token_hex(16); now=int(time.time())
        with self.repo.connection(write=True) as db:
            db.execute("DELETE FROM public_clients WHERE created<? OR touched<?",(now-604800,now-86400))
            db.execute("INSERT INTO public_clients VALUES(?,?,?,?)",(digest(token),owner,now,now))
        return token,owner

    def revoke(self, token):
        if token and len(token) <= 128:
            with self.repo.connection(write=True) as db:
                db.execute("DELETE FROM public_clients WHERE token_hash=?", (digest(token),))

    def history(self, owner):
        with self.repo.connection() as db:
            return [dict(x) for x in db.execute("SELECT * FROM sessions WHERE user_id=? ORDER BY updated_at DESC LIMIT 100",(owner,))]
