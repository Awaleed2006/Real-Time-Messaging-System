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
