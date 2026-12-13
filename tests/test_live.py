from server.server import create_app, socketio
from protocols import protocol_2

def test_compact_delivery_and_metrics(tmp_path):
    app = create_app({"DATABASE": str(tmp_path / "t.sqlite3"), "SECRET_KEY": "t"})
    a, b = app.test_client(), app.test_client()
    for client, name in ((a, "alice"), (b, "bob")):
        client.post("/api/register", json={"username": name, "password": "secret1"})
    cid = a.post("/api/direct", json={"username": "bob" }).json["conversation_id"]
    sa = socketio.test_client(app, flask_test_client=a)
    sb = socketio.test_client(app, flask_test_client=b)
    body = "a|b % مرحبا"
    packet = protocol_2.encode({"message_id": "m1", "sender": "alice", "conversation_id": cid, "body": body})
    sa.emit("send_message", {"protocol": "compact", "packet": packet})
    got = [e["args"][0] for e in sb.get_received() if e["name"] == "new_message"]
    assert protocol_2.decode(got[0])["body"] == body
    data = a.get("/api/metrics").json
    assert data["active_connections"] == 2 and data["bytes_out_per_sec"] > 0
    sa.disconnect()
    sb.disconnect()
    assert a.get("/api/metrics").json["active_connections"] == 0


