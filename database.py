import sqlite3
from pathlib import Path
from threading import Lock

class Database:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def connect(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def initialize(self):
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        with self.connect() as conn:
            conn.executescript(schema)

    def create_user(self, username, password_hash):
        try:
            with self.connect() as conn:
                conn.execute("INSERT INTO users(username,password_hash) VALUES (?,?)", (username, password_hash))
        except sqlite3.IntegrityError as exc:
            raise ValueError("That username is already taken.") from exc

    def get_user(self, username):
        with self.connect() as conn:
            row = conn.execute("SELECT username,password_hash FROM users WHERE username=? COLLATE NOCASE", (username,)).fetchone()
            return dict(row) if row else None

    def list_users(self, exclude=None):
        with self.connect() as conn:
            rows = conn.execute("SELECT username FROM users WHERE username != ? COLLATE NOCASE ORDER BY username", (exclude or "",)).fetchall()
            return [row["username"] for row in rows]



     @staticmethod
    def direct_id(first, second):
        a, b = sorted((first.casefold(), second.casefold()))
        return f"dm:{a}:{b}"

    def ensure_direct_conversation(self, first, second):
        cid = self.direct_id(first, second)
        with self.connect() as conn:
            conn.execute("INSERT OR IGNORE INTO conversations(conversation_id,kind,title) VALUES (?,'direct',?)", (cid, f"{first} and {second}"))
            conn.executemany("INSERT OR IGNORE INTO conversation_members(conversation_id,username) VALUES (?,?)", [(cid, first), (cid, second)])
        return cid

    def create_group(self, name, owner, members):
        name = str(name).strip()
        if not name:
            raise ValueError("Group name is required.")
        if not isinstance(members, list):
            raise ValueError("Members must be a list.")
        all_members = list(dict.fromkeys([owner] + [str(x).strip() for x in members if str(x).strip()]))
        if len(all_members) < 2:
            raise ValueError("A group needs at least two members.")
        with self.connect() as conn:
            for member in all_members:
                if not conn.execute("SELECT 1 FROM users WHERE username=? COLLATE NOCASE", (member,)).fetchone():
                    raise ValueError(f"User '{member}' does not exist.")
            cursor = conn.execute("INSERT INTO conversations(conversation_id,kind,title) VALUES (NULL,'group',?)", (name,))
            cid = f"group:{cursor.lastrowid}"
            conn.execute("UPDATE conversations SET conversation_id=? WHERE id=?", (cid, cursor.lastrowid))
            conn.executemany("INSERT INTO conversation_members(conversation_id,username) VALUES (?,?)", [(cid, member) for member in all_members])
        return cid

    def user_can_access_conversation(self, username, cid):
        with self.connect() as conn:
            row = conn.execute("SELECT 1 FROM conversation_members WHERE conversation_id=? AND username=? COLLATE NOCASE", (cid, username)).fetchone()
            return row is not None

    



