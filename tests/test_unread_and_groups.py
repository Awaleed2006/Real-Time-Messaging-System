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


def test_unread_count_and_mark_read(tmp_path):
    db = make_database(tmp_path / "chat.sqlite3")
    cid = db.ensure_direct_conversation("alice", "bob")

    save_message(db, "m1", cid, "bob")
    save_message(db, "m2", cid, "bob")
    save_message(db, "m3", cid, "alice")

    alice_chat = next(c for c in db.list_conversations("alice")
                      if c["conversation_id"] == cid)
    bob_chat = next(c for c in db.list_conversations("bob")
                    if c["conversation_id"] == cid)

    assert alice_chat["unread_count"] == 2
    assert bob_chat["unread_count"] == 1

    assert db.mark_conversation_read("alice", cid) is True
    alice_chat = next(c for c in db.list_conversations("alice")
                      if c["conversation_id"] == cid)
    assert alice_chat["unread_count"] == 0

    save_message(db, "m4", cid, "bob")
    alice_chat = next(c for c in db.list_conversations("alice")
                      if c["conversation_id"] == cid)
    assert alice_chat["unread_count"] == 1


def test_group_conversation_returns_all_members(tmp_path):
    db = make_database(tmp_path / "chat.sqlite3")
    cid = db.create_group("Project Team", "alice", ["bob", "carol"])

    chat = next(c for c in db.list_conversations("alice")
                if c["conversation_id"] == cid)

    assert chat["kind"] == "group"
    assert set(chat["members"]) == {"alice", "bob", "carol"}
    assert chat["unread_count"] == 0


def test_non_member_cannot_mark_conversation_read(tmp_path):
    db = make_database(tmp_path / "chat.sqlite3")
    cid = db.ensure_direct_conversation("alice", "bob")

    assert db.mark_conversation_read("carol", cid) is False

