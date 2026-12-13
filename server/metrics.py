"""Live server metrics: totals, active connections and rates over a sliding window."""
from collections import Counter, deque
from threading import Lock
from time import monotonic

WINDOW = 10  # seconds used for the rate figures

class Metrics:
    def __init__(self):
        self._counts = Counter()
        self._sessions = {}       # socket id -> username
        self._traffic = deque()   # (time, direction, bytes)
        self._lock = Lock()

    def increment(self, name, amount=1):
        with self._lock:
            self._counts[name] += amount

    def connect(self, sid, username):
        with self._lock:
            self._sessions[sid] = username.casefold()
            self._counts["connections"] += 1

    def disconnect(self, sid):
        with self._lock:
            if self._sessions.pop(sid, None):
                self._counts["disconnects"] += 1

    def devices(self, username):
        with self._lock:
            return list(self._sessions.values()).count(username.casefold())

    def record(self, direction, size):
        with self._lock:
            self._traffic.append((monotonic(), direction, size))

    def snapshot(self):
        with self._lock:
            while self._traffic and self._traffic[0][0] < monotonic() - WINDOW:
                self._traffic.popleft()
            data = dict(self._counts)
            data["active_connections"] = len(self._sessions)
            for d in ("in", "out"):
                sizes = [s for _, way, s in self._traffic if way == d]
                data[f"messages_{d}_per_sec"] = round(len(sizes) / WINDOW, 2)
                data[f"bytes_{d}_per_sec"] = round(sum(sizes) / WINDOW, 1)
            return data
