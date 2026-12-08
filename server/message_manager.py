from datetime import datetime, timezone
class MessageManager:
    def __init__(self, database):
        self.database = database

    def store_message(self, message):
        for field in ("message_id", "sender", "conversation_id", "body"):
            if not message.get(field):
                raise ValueError(f"Message is missing {field}.")
        if len(message["body"]) > 4000:
            raise ValueError("Message is too long (maximum 4000 characters).")
        message = dict(message)
        message.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
        return self.database.insert_message(message)
