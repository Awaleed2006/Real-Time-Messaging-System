"""Protocol 2 compact packet: P2|id|sender|conversation|base64(JSON extras)."""
import base64
import json

def encode(message):
    head = [message["message_id"], message["sender"], message["conversation_id"]]
    if any("|" in field for field in head):
        raise ValueError("Protocol 2 header fields cannot contain '|'.")
    tail = [message.get("timestamp", ""), message.get("body", "")]
    return "|".join(["P2", *head, *(quote(x, safe="") for x in tail)])

def decode(packet):
    parts = packet.split("|") if isinstance(packet, str) else []
    if len(parts) != 6 or parts[0] != "P2":
        raise ValueError("Invalid Protocol 2 packet.")
    message = {"message_id": parts[1], "sender": parts[2], "conversation_id": parts[3],
               "body": unquote(parts[5]), "protocol": "compact"}
    if parts[4]:
        message["timestamp"] = unquote(parts[4])
    return message
