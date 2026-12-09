from database.database import Database

def make_database(path):
    db = Database(path)
    db.initialize()
    db.create_user("alice", "hash")
    db.create_user("bob", "hash")
    db.create_user("carol", "hash")
    return db

def save_message(db, message_id, cid, sender, body="Hello"):
    db.insert_message({
        "message_id": message_id,
        "conversation_id": cid,
        "sender": sender,
        "body": body,
        "timestamp": "2026-12-07T10:00:00Z",
        "protocol": "json",
    })
