import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pyotp
import pytest

from backend_api import create_app
from tests.test_records import AUTH, RECORDS, USER, account, enroll, verify


def test_local_defaults(tmp_path, monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.setenv("DATABASE", str(tmp_path / "data" / "private.db"))
    app = create_app()
    client = app.test_client()
    headers = account(client)
    assert client.get(RECORDS, headers=headers).status_code == 200
    assert create_app().test_client().get(RECORDS, headers=headers).status_code == 401
    with pytest.raises(ValueError):
        create_app({"JWT_SECRET": "too short"})


def test_content_negotiation(tmp_path):
    client = create_app({"DATABASE": str(tmp_path / "data.db")}).test_client()
    assert client.get("/", headers={"Accept": "*/*"}).is_json
    html = client.get("/", headers={"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
    assert html.mimetype == "text/html" and b'id="root"' in html.data
    assert html.headers["Cache-Control"] == "no-store"
    assert "frame-ancestors 'none'" in html.headers["Content-Security-Policy"]
    assert client.get("/ui/../backend_api.py").status_code == 404


def test_address_limits():
    client = create_app().test_client()
    for _ in range(60):
        assert client.get("/").status_code == 200
    assert client.get("/").status_code == 429
    assert client.get("/", environ_base={"REMOTE_ADDR": "127.0.0.2"}).status_code == 200


def test_single_challenge_race_and_revocation(tmp_path):
    path = tmp_path / "data.db"
    app = create_app({"DATABASE": str(path)})
    client = app.test_client()
    key, previous = enroll(client)
    challenge = client.post(AUTH + "login", json=USER).json["challenge"]
    code = pyotp.TOTP(key).now()
    assert verify(client, previous, code).status_code == 401
    for invalid in ["", None, [], {}, "非数字", "1234567"]:
        assert verify(client, challenge, invalid).status_code == 400

    def sign_in(_):
        return verify(app.test_client(), challenge, code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(sign_in, range(2)))
    assert sorted(r.status_code for r in responses) == [200, 401]
    token = next(r.json["token"] for r in responses if r.status_code == 200)
    headers = {"Authorization": "Bearer " + token}
    assert client.post(AUTH + "logout", headers=headers).status_code == 200
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT COUNT(*) FROM sessions").fetchone() == (0,)
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO records VALUES('a','u','','created','now',NULL)")
