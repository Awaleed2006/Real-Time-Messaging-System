import socket
import urllib.request
from pathlib import Path

from server.server import create_app, socketio
app = create_app()

PORT = 5000
CLIENT_JS = Path(__file__).resolve().parent.parent / "frontend" / "socket.io.min.js"
CDN_URL = "https://cdn.jsdelivr.net/npm/socket.io-client@4.8.1/dist/socket.io.min.js"


def lan_ip():
    """Best-effort detection of this machine's LAN address."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()
