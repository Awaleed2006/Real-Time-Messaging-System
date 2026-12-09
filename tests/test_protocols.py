from protocols.protocol_1 import encode as encode_json, decode as decode_json
from protocols.protocol_2 import encode as encode_compact, decode as decode_compact

def sample():
    return {"message_id":"m1","sender":"alice","conversation_id":"dm:alice:bob","body":"Hello | مرحبا 🌍" }

def test_json_round_trip():
    assert decode_json(encode_json(sample()))["body"] == sample()["body"]

def test_compact_round_trip():
    assert decode_compact(encode_compact(sample()))["body"] == sample()["body"]
