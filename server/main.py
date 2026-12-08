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
def ensure_local_client():
    """Save the Socket.IO browser client locally so other devices on the
    network do not need internet access to load it."""
    if CLIENT_JS.exists() and CLIENT_JS.stat().st_size > 10000:
        return
    try:
        urllib.request.urlretrieve(CDN_URL, CLIENT_JS)
        print("Downloaded Socket.IO client ->", CLIENT_JS)
    except Exception as exc:
        print("WARNING: could not download the Socket.IO client:", exc)
        print("Download it manually from", CDN_URL)
        print("and save it as", CLIENT_JS)   
if __name__ == "__main__":
    ensure_local_client()
    print(f"Real-Time Messaging System: http://127.0.0.1:{PORT}")
    print(f"Other devices (same Wi-Fi): http://{lan_ip()}:{PORT}")
    socketio.run(
        app,
        host="0.0.0.0",
        port=PORT,
        allow_unsafe_werkzeug=True,
         )
