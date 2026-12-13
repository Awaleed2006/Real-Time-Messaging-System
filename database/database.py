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

    def get_members(self, cid):
        with self.connect() as conn:
            rows = conn.execute("SELECT username FROM conversation_members WHERE conversation_id=?", (cid,)).fetchall()
            return [row["username"] for row in rows]

    def list_conversations(self, username):
        with self.connect() as conn:
            rows = conn.execute('''SELECT c.conversation_id,c.kind,c.title,
                (SELECT body FROM messages m WHERE m.conversation_id=c.conversation_id ORDER BY m.rowid DESC LIMIT 1) AS last_message
                FROM conversations c JOIN conversation_members cm ON cm.conversation_id=c.conversation_id
                WHERE cm.username=? COLLATE NOCASE
                ORDER BY COALESCE((SELECT MAX(rowid) FROM messages WHERE conversation_id=c.conversation_id),0) DESC, c.id DESC''', (username,)).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                cid = item["conversation_id"]
                if item["kind"] == "direct":
                    parts = cid.split(":", 2)
                    if len(parts) == 3:
                        item["title"] = parts[2] if parts[1] == username.casefold() else parts[1]
                item["members"] = self.get_members(cid)
                read = conn.execute(
                    "SELECT last_read_rowid FROM conversation_reads WHERE conversation_id=? AND username=? COLLATE NOCASE",
                    (cid, username)
                ).fetchone()
                last_read = read["last_read_rowid"] if read else 0
                item["unread_count"] = conn.execute(
                    """SELECT COUNT(*) FROM messages
                       WHERE conversation_id=? AND rowid>? AND sender<>? COLLATE NOCASE""",
                    (cid, last_read, username)
                ).fetchone()[0]
                result.append(item)
            return result

    def mark_conversation_read(self, username, cid):
        """Advance this user's read position to the latest stored message."""
        with self.connect() as conn:
            if not conn.execute(
                "SELECT 1 FROM conversation_members WHERE conversation_id=? AND username=? COLLATE NOCASE",
                (cid, username)
            ).fetchone():
                return False
            latest = conn.execute(
                "SELECT COALESCE(MAX(rowid), 0) FROM messages WHERE conversation_id=?",
                (cid,)
            ).fetchone()[0]
            conn.execute(
                """INSERT INTO conversation_reads(conversation_id, username, last_read_rowid)
                   VALUES (?, ?, ?)
                   ON CONFLICT(conversation_id, username)
                   DO UPDATE SET last_read_rowid=MAX(last_read_rowid, excluded.last_read_rowid)""",
                (cid, username, latest)
            )
            return True

    def insert_message(self, message):
        with self._lock, self.connect() as conn:
            existing = conn.execute("SELECT * FROM messages WHERE message_id=?", (message["message_id"],)).fetchone()
            if existing:
                return dict(existing), False
            conn.execute("INSERT INTO messages(message_id,conversation_id,sender,body,timestamp,protocol) VALUES (?,?,?,?,?,?)",
                         (message["message_id"], message["conversation_id"], message["sender"], message["body"], message.get("timestamp", ""), message.get("protocol", "json")))
            saved = conn.execute("SELECT * FROM messages WHERE message_id=?", (message["message_id"],)).fetchone()
            return dict(saved), True

    def get_messages(self, cid, limit=-1):  # -1 = full history in SQLite
        with self.connect() as conn:
            rows = conn.execute("SELECT message_id,conversation_id,sender,body,timestamp,protocol FROM messages WHERE conversation_id=? ORDER BY rowid DESC LIMIT ?", (cid, limit)).fetchall()
            return [dict(row) for row in reversed(rows)]
