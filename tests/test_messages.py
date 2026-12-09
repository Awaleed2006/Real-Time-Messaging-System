from database.database import Database
from server.message_manager import MessageManager

def test_message_is_not_duplicated(tmp_path):
    db=Database(tmp_path/"test.sqlite3");db.initialize()
    db.create_user("alice","hash");db.create_user("bob","hash")
    cid=db.ensure_direct_conversation("alice","bob")
    message={"message_id":"same-id","sender":"alice","conversation_id":cid,"body":"Hi","timestamp":"now"}
    manager=MessageManager(db)
    _,first=manager.store_message(message);_,second=manager.store_message(message)
    assert first is True and second is False
    assert len(db.get_messages(cid)) == 1
