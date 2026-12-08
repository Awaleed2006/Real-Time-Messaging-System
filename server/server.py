
from pathlib import Path

from flask import Flask, jsonify, render_template, request, session
from flask_socketio import SocketIO, join_room, leave_room, emit
from werkzeug.security import generate_password_hash, check_password_hash

from database.database import Database
from server.message_manager import MessageManager
from server.metrics import Metrics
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

        if not 3 <= len(username) <= 24:
            return jsonify(
                error="Username must be 3–24 characters."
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
