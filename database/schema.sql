PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
 username TEXT PRIMARY KEY COLLATE NOCASE,
 password_hash TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS conversations (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 conversation_id TEXT UNIQUE,
 kind TEXT NOT NULL CHECK(kind IN ('direct','group')),
 title TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS conversation_members (
 conversation_id TEXT NOT NULL,
 username TEXT NOT NULL COLLATE NOCASE,
 PRIMARY KEY(conversation_id, username),
 FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE,
 FOREIGN KEY(username) REFERENCES users(username) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS messages (
 message_id TEXT PRIMARY KEY,
 conversation_id TEXT NOT NULL,
 sender TEXT NOT NULL COLLATE NOCASE,
 body TEXT NOT NULL,
 timestamp TEXT NOT NULL,
 protocol TEXT NOT NULL DEFAULT 'json',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE,
 FOREIGN KEY(sender) REFERENCES users(username) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_messages_conversation_created ON messages(conversation_id, created_at);

-- Per-user read position for each conversation. Existing databases are
-- upgraded automatically when Database.initialize() runs.
CREATE TABLE IF NOT EXISTS conversation_reads (
 conversation_id TEXT NOT NULL,
 username TEXT NOT NULL COLLATE NOCASE,
 last_read_rowid INTEGER NOT NULL DEFAULT 0,
 PRIMARY KEY(conversation_id, username),
 FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE,
 FOREIGN KEY(username) REFERENCES users(username) ON DELETE CASCADE
);

