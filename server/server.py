import json
import re
from pathlib import Path

from flask import Flask, jsonify, render_template, request, session
from flask_socketio import SocketIO, join_room, leave_room, emit
from werkzeug.security import generate_password_hash, check_password_hash

from database.database import Database
from server.message_manager import MessageManager
from server.metrics import Metrics
from server.client_handler import validate_sender
from protocols import protocol_2
from protocols.message_format import normalize_message


BASE_DIR = Path(__file__).resolve().parent.parent

# Allow connections from other devices on the network
socketio = SocketIO(
    cors_allowed_origins="*",
    async_mode="threading",
    ping_interval=10,
    ping_timeout=30
)

metrics = Metrics()


def message_id_of(data):
    """Best-effort message ID from a payload that failed validation."""
    if not isinstance(data, dict):
        return None
    parts = str(data.get("packet", "")).split("|")
    return data.get("message_id") or (parts[1] if len(parts) > 1 else None)


def create_app(test_config=None):

    app = Flask(
        __name__,
        static_folder="../frontend",
        static_url_path="/static",
        template_folder="../frontend"
    )

    app.config.update(
        SECRET_KEY="change-this-local-development-secret",
        DATABASE=str(BASE_DIR / "database" / "messaging.sqlite3"),
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True
    )

    if test_config:
        app.config.update(test_config)

    # Initialize Socket.IO
    socketio.init_app(app)

    db = Database(app.config["DATABASE"])
    db.initialize()

    manager = MessageManager(db)

    app.extensions["chat_db"] = db
    app.extensions["message_manager"] = manager

    # -------------------------
    # HOME
    # -------------------------

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.after_request
    def no_cache(resp):
        if request.path == "/" or request.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # -------------------------
    # HEALTH CHECK
    # -------------------------

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    # -------------------------
    # REGISTER
    # -------------------------

    @app.post("/api/register")
    def register():

        data = request.get_json(silent=True) or {}

        username = str(data.get("username", "")).strip()
        password = str(data.get("password", ""))

        # Letters, digits and _ only: "|" and ":" are delimiters in
        # Protocol 2 packets and conversation IDs.
        if not re.fullmatch(r"[A-Za-z0-9_]{3,24}", username):
            return jsonify(
                error="Username must be 3–24 letters, digits or underscores."
            ), 400

        if len(password) < 6:
            return jsonify(
                error="Password must contain at least 6 characters."
            ), 400

        try:
            db.create_user(
                username,
                generate_password_hash(password)
            )

        except ValueError as exc:
            return jsonify(error=str(exc)), 409

        session["username"] = username

        metrics.increment("registrations")

        return jsonify(username=username), 201

    # -------------------------
    # LOGIN
    # -------------------------

    @app.post("/api/login")
    def login():

        data = request.get_json(silent=True) or {}

        user = db.get_user(
            str(data.get("username", "")).strip()
        )

        if not user or not check_password_hash(
            user["password_hash"],
            str(data.get("password", ""))
        ):

            metrics.increment("login_failures")

            return jsonify(
                error="Invalid username or password."
            ), 401

        session["username"] = user["username"]

        metrics.increment("logins")

        return jsonify(username=user["username"])

    # -------------------------
    # LOGOUT
    # -------------------------

    @app.post("/api/logout")
    def logout():

        session.clear()

        return jsonify(status="logged_out")

    # -------------------------
    # CURRENT USER
    # -------------------------

    @app.get("/api/me")
    def me():

        username = session.get("username")

        if username:
            return jsonify(username=username), 200

        return jsonify(error="Not logged in."), 401

    # -------------------------
    # USERS
    # -------------------------

    @app.get("/api/users")
    def users():

        username = session.get("username")

        if not username:
            return jsonify(error="Login required."), 401

        return jsonify(
            users=db.list_users(exclude=username)
        )

    # -------------------------
    # DIRECT CONVERSATION
    # -------------------------

    @app.post("/api/direct")
    def direct():

        username = session.get("username")

        if not username:
            return jsonify(error="Login required."), 401

        other = str(
            (request.get_json(silent=True) or {}).get("username", "")
        ).strip()

        if not db.get_user(other):
            return jsonify(
                error="That user does not exist."
            ), 404

        if other.casefold() == username.casefold():
            return jsonify(
                error="You cannot message yourself."
            ), 400

        cid = db.ensure_direct_conversation(username, other)
        socketio.emit(
            "conversations_changed", {},
            to=f"user:{other.casefold()}"
        )
        return jsonify(conversation_id=cid)

    # -------------------------
    # CONVERSATIONS
    # -------------------------

    @app.get("/api/conversations")
    def conversations():

        username = session.get("username")

        if not username:
            return jsonify(error="Login required."), 401

        return jsonify(
            conversations=db.list_conversations(username)
        )
