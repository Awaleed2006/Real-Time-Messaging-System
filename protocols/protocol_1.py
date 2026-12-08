"""Protocol 1: JSON envelope."""
import json

REQUIRED = {"message_id", "sender", "conversation_id", "body"}

def encode(message):
    return json.dumps(message, ensure_ascii=False, separators=(",", ":"))

def decode(payload):
    obj = json.loads(payload) if isinstance(payload, str) else dict(payload)
    missing = REQUIRED - obj.keys()
    if missing:
        raise ValueError("Protocol 1 missing fields: " + ", ".join(sorted(missing)))
    return obj
