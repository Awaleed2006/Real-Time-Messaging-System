from datetime import datetime, timezone
from protocols import protocol_1, protocol_2

def normalize_message(data, default_sender=None):
    if isinstance(data, str):
        message = protocol_2.decode(data) if data.startswith("P2|") else protocol_1.decode(data)
    elif isinstance(data, dict):
        if data.get("protocol") == "compact":
            message = protocol_2.decode(data["packet"])
        else:
            message = protocol_1.decode(data)
    else:
        raise ValueError("Unsupported message format.")
    message["sender"] = message.get("sender") or default_sender
    if not message.get("message_id") or not message.get("sender") or not message.get("conversation_id"):
        raise ValueError("Message ID, sender and conversation are required.")
    if not isinstance(message.get("body"), str) or not message["body"].strip():
        raise ValueError("Message cannot be empty.")
    message.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    return message
