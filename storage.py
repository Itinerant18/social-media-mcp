"""Local account vault and durable, per-destination publication records."""
import hashlib
import json
import os
import sqlite3
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from cryptography.fernet import Fernet


def _crypt(data, *, decrypt=False):
    key = os.getenv("SOCIAL_MCP_ENCRYPTION_KEY")
    if key:
        codec = Fernet(key)
        return codec.decrypt(data) if decrypt else codec.encrypt(data)
    if sys.platform == "win32":
        import win32crypt
        if decrypt:
            return win32crypt.CryptUnprotectData(data, None, None, None, 1)[1]
        return win32crypt.CryptProtectData(data, "Social MCP", None, None, None, 1)
    raise ValueError("Set SOCIAL_MCP_ENCRYPTION_KEY before connecting accounts.")


class Store:
    def __init__(self, directory=None):
        directory = Path(directory or os.getenv("SOCIAL_MCP_DATA_DIR") or Path.home() / ".social-mcp")
        directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.file = directory / "social.sqlite3"
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS accounts (
                    target TEXT PRIMARY KEY, platform TEXT NOT NULL, name TEXT NOT NULL,
                    credentials BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS posts (
                    id TEXT PRIMARY KEY, request_key TEXT UNIQUE, fingerprint TEXT NOT NULL,
                    body TEXT NOT NULL, image TEXT, created REAL NOT NULL, due REAL);
                CREATE TABLE IF NOT EXISTS deliveries (
                    post TEXT NOT NULL REFERENCES posts(id), target TEXT NOT NULL,
                    state TEXT NOT NULL, provider_id TEXT, detail TEXT, started REAL,
                    PRIMARY KEY(post,target));
                CREATE INDEX IF NOT EXISTS delivery_queue ON deliveries(state,post);
                CREATE TABLE IF NOT EXISTS linkedin_content (
                    post TEXT PRIMARY KEY REFERENCES posts(id), options TEXT NOT NULL, image_bytes BLOB);
                CREATE TABLE IF NOT EXISTS meta_content (
                    post TEXT PRIMARY KEY REFERENCES posts(id), options TEXT NOT NULL);
            """)

    @contextmanager
    def db(self, *, write=False):
        db = sqlite3.connect(self.file, timeout=60)
        db.row_factory = sqlite3.Row
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        finally:
            db.close()

    def save_accounts(self, platform, accounts):
        with self.db(write=True) as db:
            for account in accounts:
                target = f"{platform}:{account['id']}"
                vault = _crypt(json.dumps(account).encode())
                db.execute("INSERT OR REPLACE INTO accounts VALUES(?,?,?,?)",
                           (target, platform, account["name"], vault))

    def accounts(self):
        with self.db() as db:
            return [dict(row) for row in db.execute(
                "SELECT target,platform,name FROM accounts ORDER BY platform,name,target")]

    def disconnect(self, target):
        with self.db(write=True) as db:
            return bool(db.execute("DELETE FROM accounts WHERE target=?", (target,)).rowcount)

    def credential(self, target, refresh):
        # Serialize rotating refresh tokens across independent agent processes.
        with self.db(write=True) as db:
            row = db.execute("SELECT credentials FROM accounts WHERE target=?", (target,)).fetchone()
            if row is None:
                raise ValueError("Target disconnected. Connect the account again.")
            account = json.loads(_crypt(row[0], decrypt=True))
            if account.get("expires_at") and account["expires_at"] <= time.time() + 300:
                account = refresh(account)
                db.execute("UPDATE accounts SET credentials=? WHERE target=?",
                           (_crypt(json.dumps(account).encode()), target))
            return account

    def create(self, targets, body, image, request_key, *, linkedin=None, image_bytes=None, meta=None):
        parts = [sorted(targets), body, image]
        if linkedin is not None:
            parts += [linkedin, hashlib.sha256(image_bytes).hexdigest() if image_bytes else None]
        if meta is not None:
            parts.append({"meta": meta})
        payload = json.dumps(parts, ensure_ascii=False, sort_keys=True)
        signature = hashlib.sha256(payload.encode()).hexdigest()
        with self.db(write=True) as db:
            prior = db.execute("SELECT id,fingerprint FROM posts WHERE request_key=?", (request_key,)).fetchone()
            if prior:
                if prior["fingerprint"] != signature:
                    raise ValueError("Request key is already in use for a different draft.")
                return prior["id"]
            active = {r[0] for r in db.execute("SELECT target FROM accounts")}
            if set(targets) - active:
                raise ValueError("Unknown target. Select identifiers from list_accounts.")
            post = uuid.uuid4().hex
            db.execute("INSERT INTO posts VALUES(?,?,?,?,?,?,NULL)",
                       (post, request_key, signature, body, image, time.time()))
            if linkedin is not None:
                db.execute("INSERT INTO linkedin_content VALUES(?,?,?)", (post, json.dumps(linkedin), image_bytes))
            if meta is not None:
                db.execute("INSERT INTO meta_content VALUES(?,?)", (post, json.dumps(meta)))
            db.executemany("INSERT INTO deliveries(post,target,state) VALUES(?,?,'draft')",
                           [(post, target) for target in targets])
            return post

    def post(self, post):
        with self.db() as db:
            row = db.execute("SELECT id,body AS text,image AS image_url,created,due FROM posts WHERE id=?",
                             (post,)).fetchone()
            if not row:
                raise ValueError("Unknown post ID.")
            items = db.execute("SELECT target,state,provider_id,detail FROM deliveries WHERE post=? ORDER BY target",
                               (post,))
            result = dict(row) | {"deliveries": [dict(item) for item in items]}
            content = db.execute("SELECT options FROM linkedin_content WHERE post=?", (post,)).fetchone()
            if content:
                result["linkedin"] = json.loads(content[0])
            media = db.execute("SELECT options FROM meta_content WHERE post=?", (post,)).fetchone()
            if media:
                result["meta"] = json.loads(media[0])
            return result

    def recent(self, limit):
        with self.db() as db:
            ids = [r[0] for r in db.execute("SELECT id FROM posts ORDER BY created DESC LIMIT ?", (limit,))]
        return [self.post(post) for post in ids]

    def enqueue(self, post, due):
        with self.db(write=True) as db:
            updated = db.execute("UPDATE deliveries SET state='queued' WHERE post=? AND state='draft'", (post,))
            if updated.rowcount:
                db.execute("UPDATE posts SET due=? WHERE id=?", (due, post))
            elif not db.execute("SELECT id FROM posts WHERE id=?", (post,)).fetchone():
                raise ValueError("Unknown post ID.")

    def cancel(self, post):
        with self.db(write=True) as db:
            db.execute("UPDATE deliveries SET state='canceled' WHERE post=? AND state IN ('draft','queued')",
                       (post,))

    def claim(self):
        with self.db(write=True) as db:
            now = time.time()
            db.execute("""UPDATE deliveries SET state='uncertain', detail='Delivery interrupted. Check the platform.'
                          WHERE state='sending' AND started < ?""", (now - 1800,))
            row = db.execute("""SELECT p.id, d.target, p.body, p.image, l.options, l.image_bytes, m.options AS meta_options
                                FROM posts p JOIN deliveries d ON p.id=d.post LEFT JOIN linkedin_content l ON l.post=p.id
                                LEFT JOIN meta_content m ON m.post=p.id
                                WHERE d.state='queued' AND p.due<=? ORDER BY p.due,p.id,d.target LIMIT 1""",
                             (now,)).fetchone()
            if row:
                db.execute("UPDATE deliveries SET state='sending',started=? WHERE post=? AND target=?",
                           (now, row["id"], row["target"]))
            return row

    def finish(self, post, target, state, *, provider_id=None, detail=None):
        with self.db(write=True) as db:
            db.execute("""UPDATE deliveries SET state=?,provider_id=?,detail=?
                          WHERE post=? AND target=? AND state IN ('sending','uncertain')""",
                       (state, provider_id, detail, post, target))
