from server.server import create_app

def test_health_endpoint(tmp_path):
    app=create_app({"TESTING":True,"DATABASE":str(tmp_path/"test.sqlite3"),"SECRET_KEY":"test"})
    response=app.test_client().get("/api/health")
    assert response.status_code == 200 and response.json["status"] == "ok"

def test_register_and_login(tmp_path):
    app=create_app({"TESTING":True,"DATABASE":str(tmp_path/"test.sqlite3"),"SECRET_KEY":"test"})
    client=app.test_client()
    assert client.post("/api/register",json={"username":"alice","password":"secret1"}).status_code == 201
    client.post("/api/logout")
    assert client.post("/api/login",json={"username":"alice","password":"secret1"}).status_code == 200

def test_register_rejects_delimiters_in_username(tmp_path):
    app=create_app({"TESTING":True,"DATABASE":str(tmp_path/"test.sqlite3"),"SECRET_KEY":"test"})
    client=app.test_client()
    for name in ("a|b", "a:b"):
        assert client.post("/api/register",json={"username":name,"password":"secret1"}).status_code == 400
