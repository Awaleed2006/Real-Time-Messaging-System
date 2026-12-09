# Real-Time Messaging System

A browser-based real-time chat application using Python, Flask, Flask-SocketIO and SQLite.

## Requirements
- Python 3.12 (64-bit recommended)
- VS Code
- A modern browser
- Internet access for the Socket.IO browser client CDN on first page load
- ## Windows setup
Open this folder in VS Code, then choose Terminal > New Terminal and run:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m server.main
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again.

Open http://127.0.0.1:5000. Register two accounts using separate browser windows/profiles to test live messaging. Run tests with `python -m pytest -v`.

## Included functionality
- Account registration and login with hashed passwords
- One-to-one and group conversations
- Live message delivery through Socket.IO
- Persistent messages and history in SQLite
- Offline history available after the recipient logs in again
- Persistent unread-message counts that clear when a conversation is opened
- Group member names displayed in the conversation list and group header
- Two application message encodings (JSON and compact P2)
- Basic authenticated server metrics
- Tests for authentication, persistence and protocol round trips

This is a functional baseline, not a guarantee of matching every coursework rubric. Check the official project handout for required protocol definitions, performance experiments, security constraints and deliverables before submission. The Flask development server is for local coursework use, not public deployment.

## Using it from other devices (phone / another PC)
1. Run `python -m server.main` on the host (needs internet once so it can save `frontend/socket.io.min.js`).
2. Use the "Other devices" URL printed in the terminal, e.g. `http://192.168.x.x:5000`.
3. All devices must be on the same Wi-Fi. On Windows, allow Python through the firewall (or allow inbound TCP 5000).
4. Log in with a different account on each device.

