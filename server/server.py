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

    # -------------------------
    # MARK CONVERSATION AS READ
    # -------------------------

    @app.post("/api/read/<path:conversation_id>")
    def mark_read(conversation_id):
        username = session.get("username")
        if not username:
            return jsonify(error="Login required."), 401
        if not db.mark_conversation_read(username, conversation_id):
            return jsonify(error="Conversation not found."), 404
        socketio.emit(
            "conversations_changed", {},
            to=f"user:{username.casefold()}"
        )
        return jsonify(status="read", unread_count=0)

    # -------------------------
    # MESSAGE HISTORY
    # -------------------------

    @app.get("/api/history/<path:conversation_id>")
    def history(conversation_id):

        username = session.get("username")

        if not username:
            return jsonify(error="Login required."), 401

        if not db.user_can_access_conversation(
            username, conversation_id
        ):
            return jsonify(
                error="Conversation not found."
            ), 404

        return jsonify(
            messages=db.get_messages(conversation_id)
        )

    # -------------------------
    # GROUP CONVERSATIONS
    # -------------------------

    @app.post("/api/groups")
    def groups():

        username = session.get("username")

        if not username:
            return jsonify(error="Login required."), 401

        data = request.get_json(silent=True) or {}

        try:
            cid = db.create_group(
                data.get("name", ""),
                username,
                data.get("members", [])
            )

        except (ValueError, TypeError) as exc:
            return jsonify(error=str(exc)), 400

        for member in db.get_members(cid):
            socketio.emit(
                "conversations_changed", {},
                to=f"user:{member.casefold()}"
            )

        return jsonify(conversation_id=cid), 201

    # -------------------------
    # SERVER METRICS
    # -------------------------

    @app.get("/api/metrics")
    def api_metrics():

        if not session.get("username"):
            return jsonify(error="Login required."), 401

        return jsonify(metrics.snapshot())

    # =====================================
    # SOCKET.IO EVENTS
    # =====================================

    # -------------------------
    # CONNECTION
    # -------------------------

    @socketio.on("connect")
    def on_connect(auth=None):

        username = session.get("username")

        if not username:
            return False

        join_room(f"user:{username.casefold()}")

        # Auto-join every conversation this user belongs to, so live
        # messages arrive even if the chat is not currently open.
        for conv in db.list_conversations(username):
            join_room(f"conversation:{conv['conversation_id']}")

        metrics.connect(request.sid, username)

        emit(
            "connection_status",
            {
                "connected": True,
                "username": username
            }
        )

    # -------------------------
    # DISCONNECTION
    # -------------------------

    @socketio.on("disconnect")
    def on_disconnect(reason=None):

        metrics.disconnect(request.sid)

    # -------------------------
    # JOIN CONVERSATION
    # -------------------------

    @socketio.on("join_conversation")
    def on_join(data):

        username = session.get("username")

        cid = str(
            (data or {}).get("conversation_id", "")
        )

        if not username or not db.user_can_access_conversation(
            username, cid
        ):

            emit(
                "chat_error",
                {"error": "You cannot access this conversation."}
            )

            return

        join_room(f"conversation:{cid}")

        emit(
            "conversation_joined",
            {"conversation_id": cid}
        )

    # -------------------------
    # LEAVE CONVERSATION
    # -------------------------

    @socketio.on("leave_conversation")
    def on_leave(data):

        leave_room(
            f"conversation:{str((data or {}).get('conversation_id', ''))}"
        )

    # -------------------------
    # SEND MESSAGE
    # -------------------------

    @socketio.on("send_message")
    def on_send(data):

        username = session.get("username")

        if not username:

            emit(
                "chat_error",
                {"error": "Login required."}
            )

            return

        metrics.record("in", len(json.dumps(data).encode()))

        try:

            message = normalize_message(
                data,
                default_sender=username
            )

            validate_sender(username, message["sender"])

            if not db.user_can_access_conversation(
                username,
                message["conversation_id"]
            ):

                raise ValueError(
                    "You are not a member of this conversation."
                )

            stored, created = manager.store_message(message)

        except (ValueError, KeyError, TypeError) as exc:

            emit(
                "chat_error",
                # message_id lets the client stop retrying this message
                {"error": str(exc), "message_id": message_id_of(data)}
            )

            return

        if created:
            metrics.increment("messages_stored")

        # Broadcast the message to ALL connected clients
        # who have joined this conversation room.
        # Deliver to each member's personal room. Every logged-in device
        # of every member is in its own user room, so nobody misses a
        # message because they had not opened the chat yet.
        # Deliver in the same protocol the message was sent with.
        wire = protocol_2.encode(stored) if stored["protocol"] == "compact" else stored
        size = len(json.dumps(wire).encode())
        for member in db.get_members(stored["conversation_id"]):
            socketio.emit("new_message", wire, to=f"user:{member.casefold()}")
            for _ in range(metrics.devices(member)):
                metrics.record("out", size)

        # Confirm successful storage to the sender.
        emit(
            "message_ack",
            {
                "message_id": stored["message_id"],
                "stored": True
            }
        )

    return app


# =====================================
# RUN SERVER
# =====================================

if __name__ == "__main__":

    app = create_app()

    socketio.run(
        app,
        host="0.0.0.0",
        port=5000,
        debug=True,
        use_reloader=False,
        allow_unsafe_werkzeug=True
    )
