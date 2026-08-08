"""Local account and record service. No tool execution or target networking."""
import os
import re
import secrets
import sqlite3
import time
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

import jwt
import pyotp
from dotenv import load_dotenv
from flask import Blueprint, Flask, abort, current_app, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_socketio import SocketIO, emit
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from records_store import close_database, database

load_dotenv()
UI = Path(__file__).parent / "frontend" / "dist"
INFO = {"service": "CyberResilience", "mode": "records", "version": "14.0.3"}
socketio = SocketIO(async_mode="threading")
api = Blueprint("api", __name__)


def now():
    return datetime.now(timezone.utc).isoformat()


def failure(message, code):
    return jsonify(success=False, error=message), code


def data():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        abort(400, "Send a JSON object")
    return body


def text(value, maximum):
    if not isinstance(value, str) or not 1 <= len(value) <= maximum:
        abort(400, "Invalid field length or type")
    if not value.isprintable() or not value.strip():
        abort(400, "Invalid text")
    return value


def credentials():
    fields = data()
    email = text(fields.get("email"), 254).strip().casefold()
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", email):
        abort(400, "Invalid email")
    return email, text(fields.get("password"), 256)


def require_auth(view):
    @wraps(view)
    def authenticated(*args, **kwargs):
        token = request.headers.get("Authorization", "")
        if not token.startswith("Bearer "):
            abort(401)
        try:
            claims = jwt.decode(token[7:], current_app.config["JWT_SECRET"], algorithms=["HS256"],
                                options={"require": ["sub", "exp", "iat", "jti"]})
        except jwt.InvalidTokenError:
            abort(401)
        g.user, g.session_id = claims["sub"], claims["jti"]
        row = database().execute(
            "SELECT 1 FROM sessions WHERE id=? AND user_id=? AND expires>?",
            (g.session_id, g.user, time.time())
        ).fetchone()
        if row is None:
            abort(401)
        return view(*args, **kwargs)
    return authenticated


@api.get("/")
def index():
    preferred = request.accept_mimetypes.best_match(["application/json", "text/html"])
    if preferred == "text/html" and (UI / "index.html").exists():
        return frontend()
    return jsonify(**INFO, status="online")


@api.get("/health")
def health():
    database().execute("SELECT 1 FROM users LIMIT 1")
    return jsonify(**INFO, status="healthy", timestamp=now())


@api.get("/login")
@api.get("/attacks")
def frontend():
    return current_app.send_static_file("index.html")


@api.post("/api/auth/register")
def register():
    email, password = credentials()
    if len(password) < 12:
        abort(400, "Use at least 12 characters")
    uid = secrets.token_hex(16)
    secret = pyotp.random_base32()
    try:
        with database() as db:
            db.execute("INSERT INTO users(id,email,password_hash,secret) VALUES(?,?,?,?)",
                       (uid, email, generate_password_hash(password), secret))
    except sqlite3.IntegrityError:
        return failure("Account already exists", 409)
    return jsonify(success=True, user_id=uid, totp_secret=secret), 201


@api.post("/api/auth/login")
def login():
    email, password = credentials()
    with database() as db:
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            return failure("Invalid credentials", 401)
        challenge = secrets.token_urlsafe(32)
        db.execute("UPDATE users SET challenge=?, deadline=?, attempts=0 WHERE id=?",
                   (challenge, int(time.time())+300, user["id"]))
    return jsonify(success=True, challenge=challenge)


@api.post("/api/auth/verify-otp")
def verify_otp():
    body = data()
    challenge = text(body.get("challenge"), 64)
    otp = text(body.get("otp"), 6)
    if not re.fullmatch("[0-9]{6}", otp):
        abort(400, "Enter six digits")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        timestamp = int(time.time())
        user = db.execute("SELECT * FROM users WHERE challenge=? AND deadline>? AND attempts<5",
                          (challenge, timestamp)).fetchone()
        if not user:
            return failure("Invalid or expired challenge", 401)
        totp = pyotp.TOTP(user["secret"])
        period = timestamp // totp.interval
        matched = next((step for step in (period, period-1)
                        if step > user["last_period"] and
                        secrets.compare_digest(totp.at(step*totp.interval), otp)), None)
        if matched is None:
            db.execute("UPDATE users SET attempts=attempts+1 WHERE id=?", (user["id"],))
            return failure("Invalid or reused code", 401)
        db.execute("UPDATE users SET challenge=NULL,last_period=? WHERE id=?", (matched,user["id"]))
        claims = {"sub": user["id"], "jti": secrets.token_hex(16),
                  "iat": timestamp, "exp": timestamp+3600}
        db.execute("DELETE FROM sessions WHERE expires<=?", (timestamp,))
        db.execute("INSERT INTO sessions VALUES(?,?,?)", (claims["jti"], user["id"], claims["exp"]))
        token = jwt.encode(claims, current_app.config["JWT_SECRET"], algorithm="HS256")
    return jsonify(success=True, token=token)


@api.post("/api/auth/logout")
@require_auth
def logout():
    with database() as db:
        db.execute("DELETE FROM sessions WHERE id=?", (g.session_id,))
    return jsonify(success=True)


@api.post("/api/attacks")
@require_auth
def create_record():
    label = text(data().get("target_url"), 512).strip()
    key = secrets.token_hex(16)
    with database() as db:
        db.execute("INSERT INTO records VALUES(?,?,?,'created',?,NULL)", (key, g.user, label, now()))
    return jsonify(success=True, attack_id=key), 201


@api.get("/api/attacks")
@require_auth
def records():
    limit = request.args.get("limit", "50")
    if not re.fullmatch("[0-9]{1,3}", limit) or not 1 <= int(limit) <= 100:
        abort(400, "Limit must be between 1 and 100")
    rows = database().execute("SELECT * FROM records WHERE user_id=? ORDER BY rowid DESC LIMIT ?",
                              (g.user, int(limit)))
    return jsonify(success=True, attacks=[dict(row) for row in rows])


def owned(key):
    row = database().execute("SELECT * FROM records WHERE id=? AND user_id=?", (key, g.user)).fetchone()
    if not row:
        abort(404)
    return dict(row)


@api.get("/api/attacks/<key>")
@require_auth
def detail(key):
    return jsonify(success=True, attack=owned(key))


@api.delete("/api/attacks/<key>")
@require_auth
def archive(key):
    owned(key)
    with database() as db:
        db.execute("""UPDATE records SET status='stopped', completed_at=COALESCE(completed_at,?)
                      WHERE id=? AND user_id=?""", (now(), key, g.user))
    return jsonify(success=True)


@api.get("/api/attacks/<key>/metrics")
@require_auth
def metrics(key):
    record = owned(key)
    return jsonify(success=True, metrics=None, status=record["status"])


@api.get("/api/attacks/<key>/vulnerabilities")
@require_auth
def findings(key):
    owned(key)
    return jsonify(success=True, vulnerabilities=None)


@api.get("/api/analytics/payload-effectiveness")
@require_auth
def analytics():
    return jsonify(success=True, effectiveness=None)


@api.post("/api/real/assess")
@require_auth
def unavailable():
    return failure("This service only stores records", 501)


@socketio.on("connect")
def connect():
    emit("status", {"timestamp": now(), "mode": "records"})


@socketio.on("ping")
def ping(_data=None):
    emit("pong", {"timestamp": now()})


def create_app(config=None):
    app = Flask(__name__, static_folder=str(UI), static_url_path="/ui")
    app.config.update(
        DATABASE=os.getenv("DATABASE") or str(Path(app.instance_path)/"records.sqlite3"),
        JWT_SECRET=os.getenv("JWT_SECRET") or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=16384,
    )
    app.config.update(config or {})
    if len(app.config["JWT_SECRET"]) < 32:
        raise ValueError("Configure a JWT_SECRET of at least 32 characters or leave it empty")
    app.register_blueprint(api)
    app.teardown_appcontext(close_database)
    Limiter(get_remote_address, app=app, default_limits=["60 per minute"], storage_uri="memory://")
    socketio.init_app(app)

    @app.errorhandler(HTTPException)
    def http_error(error):
        return failure(error.description, error.code)

    @app.errorhandler(sqlite3.Error)
    @app.errorhandler(OSError)
    def storage_error(_error):
        return failure("Local storage unavailable", 503)

    @app.after_request
    def protect(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
        return response

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT") or os.getenv("API_PORT") or 5000)
    app.run(host="127.0.0.1", port=port, debug=False)
