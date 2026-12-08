"""Protocol 2 compact packet: P2|id|sender|conversation|base64(JSON extras)."""
import base64
import json

def encode(message):
    extras = {k: v for k, v in message.items() if k not in {"message_id", "sender", "conversation_id"}}
    raw = json.dumps(extras, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    payload = base64.urlsafe_b64encode(raw).decode("ascii")
    return "|".join(("P2", message["message_id"], message["sender"], message["conversation_id"], payload))

def decode(packet):
    if not isinstance(packet, str):
        raise ValueError("Protocol 2 packet must be text.")
    parts = packet.split("|", 4)
    if len(parts) != 5 or parts[0] != "P2":
        raise ValueError("Invalid Protocol 2 packet.")
    try:
        extras = json.loads(base64.urlsafe_b64decode(parts[4].encode("ascii")).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid Protocol 2 payload.") from exc
    return {"message_id": parts[1], "sender": parts[2], "conversation_id": parts[3], **extras}
