from database.database import Database

def make_database(path):
    db = Database(path)
    db.initialize()
    db.create_user("alice", "hash")
    db.create_user("bob", "hash")
    db.create_user("carol", "hash")
    return db
