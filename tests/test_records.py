import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import jwt
import pyotp
import pytest
from werkzeug.security import check_password_hash

from backend_api import create_app, socketio


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "data.db"),
                       "RATELIMIT_ENABLED": False})


@pytest.fixture
def client(app):
    return app.test_client()


AUTH = "/api/auth/"
RECORDS = "/api/attacks"
USER = {"email": "qa@example.test", "password": "long test phrase 🔐"}


def enroll(client, email=USER["email"]):
    fields = dict(USER, email=email)
    response = client.post(AUTH + "register", json=fields)
    assert response.status_code == 201
    key = response.json["totp_secret"]
    challenge = client.post(AUTH + "login", json=fields)
    assert challenge.status_code == 200
    assert set(challenge.json) == {"success", "challenge"}
    return key, challenge.json["challenge"]


def verify(client, challenge, code):
    return client.post(AUTH + "verify-otp", json={"challenge": challenge, "otp": code})


def account(client, email=USER["email"]):
    key, challenge = enroll(client, email)
    token = verify(client, challenge, pyotp.TOTP(key).now()).json["token"]
    return {"Authorization": "Bearer " + token}


@pytest.fixture
def headers(client):
    return account(client)


def test_startup_and_persistence(app, client, headers):
    health = client.get("/health").json
    assert health["status"] == "healthy" and health["mode"] == "records"
    assert client.get("/").json["version"] == health["version"]
    saved = client.post(RECORDS, headers=headers, json={"target_url": "東京"})
    assert saved.status_code == 201
    again = create_app({"DATABASE": app.config["DATABASE"], "TESTING": True,
                        "JWT_SECRET": app.config["JWT_SECRET"]}).test_client()
    assert again.get(RECORDS, headers=headers).json["attacks"][0]["target_url"] == "東京"
    assert again.post(AUTH+"register", json=dict(USER, email=" QA@example.test ")).status_code == 409
    with sqlite3.connect(app.config["DATABASE"]) as db:
        hashed, = db.execute("SELECT password_hash FROM users").fetchone()
        assert hashed != USER["password"] and check_password_hash(hashed, USER["password"])


@pytest.mark.parametrize("bad", [None, [], {}, True, 123, "", "a", "a@" + "b"*256])
def test_bad_email(client, bad):
    for action in ["register", "login"]:
        assert client.post(AUTH + action, json=dict(USER, email=bad)).status_code == 400


@pytest.mark.parametrize("bad", [None, [], {}, 1, "", "x"*11, "x"*257])
def test_bad_password(client, bad):
    assert client.post(AUTH+"register", json=dict(USER, password=bad)).status_code == 400


@pytest.mark.parametrize("length", [12, 256])
def test_password_limits(client, length):
    assert client.post(AUTH+"register", json=dict(USER, password="é"*length)).status_code == 201


@pytest.mark.parametrize("body,status", [("null",400), ("[]",400), ("{",400),
                                           (" "*16385,413), ('"text"',400)])
def test_json(client, body, status):
    for path in ("login", "register", "verify-otp"):
        r = client.post(AUTH+path, data=body, content_type="application/json")
        assert r.status_code == status and r.is_json


def test_auth(client, caplog):
    assert client.post(AUTH+"login", json=USER).status_code == 401
    key, challenge = enroll(client)
    assert client.post(AUTH+"login", json=dict(USER, password="wrong")).status_code == 401
    code = pyotp.TOTP(key).now()
    wrong = str((int(code)+1)%1000000).zfill(6)
    assert verify(client, challenge, wrong).status_code == 401
    assert verify(client, challenge, code).status_code == 200
    assert verify(client, challenge, code).status_code == 401
    challenge = client.post(AUTH+"login", json=USER).json["challenge"]
    assert verify(client, challenge, code).status_code == 401
    assert key not in caplog.text and code not in caplog.text


def test_expired_challenge(client):
    key, challenge = enroll(client)
    future = time.time()+301
    with patch("backend_api.time.time", return_value=future):
        assert verify(client, challenge, pyotp.TOTP(key).at(future)).status_code == 401


def test_attempt_limit(client):
    key, challenge = enroll(client)
    code = pyotp.TOTP(key).now()
    for i in range(5):
        assert verify(client, challenge, str((int(code)+1)%1000000).zfill(6)).status_code == 401
    assert verify(client, challenge, code).status_code == 401


def test_token_lifecycle(app, client, headers):
    token = headers["Authorization"].split()[1]
    secret = app.config["JWT_SECRET"]
    claims = jwt.decode(token, secret, algorithms=["HS256"])
    expired = jwt.encode(dict(claims, exp=1), secret, algorithm="HS256")
    for value in ["", token, "Bearer broken", "Bearer "+expired, "Bearer "+token+"extra"]:
        assert client.get(RECORDS, headers={"Authorization":value}).status_code == 401
    assert client.post(AUTH+"logout", headers=headers).status_code == 200
    assert client.get(RECORDS, headers=headers).status_code == 401


@pytest.mark.parametrize("path,method", [
    (RECORDS, "get"), (RECORDS,"post"), (RECORDS+"/id","get"), (RECORDS+"/id","delete"),
    (RECORDS+"/id/metrics","get"), (RECORDS+"/id/vulnerabilities","get"),
    ("/api/analytics/payload-effectiveness","get"), ("/api/real/assess","post"),
    (AUTH+"logout","post")])
def test_protected(client, path, method):
    assert getattr(client, method)(path).status_code == 401


def test_ownership(client, headers):
    other = account(client, "other@example.test")
    item = client.post(RECORDS, json={"target_url": "α"}, headers=headers).json["attack_id"]
    url = RECORDS+"/"+item
    assert not client.get(RECORDS, headers=other).json["attacks"]
    for address, auth in [(url,other),(RECORDS+"/missing",headers)]:
        for tail in ["","/metrics","/vulnerabilities"]:
            assert client.get(address+tail, headers=auth).status_code == 404
        assert client.delete(address, headers=auth).status_code == 404
    assert client.get(url, headers=headers).json["attack"]["status"] == "created"
    for name in ["metrics","vulnerabilities"]:
        assert client.get(url+"/"+name, headers=headers).json[name] is None
    for _ in range(2):
        assert client.delete(url, headers=headers).status_code == 200
    assert client.get(url, headers=headers).json["attack"]["status"] == "stopped"


def test_limits_and_literal_data(client, headers, tmp_path):
    labels = ["../sample", "<b>é</b>", "a'b; & | $(literal)", "x"*512, "x"*512]
    with patch("subprocess.Popen",side_effect=AssertionError), patch("socket.socket.connect",side_effect=AssertionError):
        for label in labels:
            assert client.post(RECORDS,json={"target_url":label},headers=headers).status_code == 201
    assert not (tmp_path.parent/"sample").exists()
    for bad in [None, " ", 0, [], {}, "x"*513, "a\x00"]:
        assert client.post(RECORDS,json={"target_url":bad},headers=headers).status_code == 400
    for limit in ["0","101","-1","lots"]:
        assert client.get(RECORDS+"?limit="+limit,headers=headers).status_code == 400
    for limit in [1,100]:
        rows = client.get(RECORDS+"?limit="+str(limit),headers=headers).json["attacks"]
        assert [x["target_url"] for x in rows] == labels[::-1][:limit]


def test_no_fake_results(client, headers):
    assert client.get("/api/analytics/payload-effectiveness",headers=headers).json["effectiveness"] is None
    assert client.post("/api/real/assess",json={},headers=headers).status_code == 501
    assert client.get(RECORDS,headers=headers).json["attacks"] == []


def test_socket_privacy(app, client, headers):
    peer = socketio.test_client(app)
    assert [event["name"] for event in peer.get_received()] == ["status"]
    peer.emit("ping", {})
    assert [event["name"] for event in peer.get_received()] == ["pong"]
    saved = client.post(RECORDS,json={"target_url":"private"},headers=headers)
    client.delete(RECORDS+"/"+saved.json["attack_id"],headers=headers)
    assert peer.get_received() == []
    peer.disconnect()


def test_races(app):
    def signup(_):
        return app.test_client().post(AUTH+"register", json=USER).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(pool.map(signup, range(3))) == [201,409,409]
        start = time.monotonic()
        assert list(pool.map(lambda _: app.test_client().get("/health").status_code, range(30))) == [200]*30
        assert time.monotonic()-start < 10


def test_database_failure(app, client, tmp_path):
    app.config["DATABASE"] = str(tmp_path)
    r = client.get("/health")
    assert r.status_code == 503 and r.is_json and str(tmp_path) not in r.text
