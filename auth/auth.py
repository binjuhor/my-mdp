"""Login page and session check for HomeJuke (standard library only).

Server:  python auth.py serve
Users:   python auth.py add <username> [admin|user]
         python auth.py role <username> admin|user
         python auth.py remove <username>
         python auth.py list

Admins can change everything. Users can play music, but can't change scripts or settings.
The first account is an admin and later ones are users, unless you say otherwise.
"""
import base64
import getpass
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import select
import socket
import sys
import tempfile
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import NamedTuple
from urllib.parse import parse_qs, urlsplit

DATA_DIR = Path(os.getenv("AUTH_DATA_DIR", "/data"))
USERS_FILE = DATA_DIR / "users.json"
SECRET_FILE = DATA_DIR / "secret"
SESSIONS_FILE = DATA_DIR / "sessions.json"
# Live updates pass through here, so they can end together with a session.
MYMPD_HOST, _, MYMPD_PORT = os.getenv("MYMPD_ADDRESS", "mympd:8080").rpartition(":")
SESSION_CHECK_SECONDS = 5
SESSION_SECONDS = int(os.getenv("SESSION_DAYS", "30")) * 86400
COOKIE = "mympd_session"
LIVE_PATH_RE = re.compile(r"/ws/[^\s?#]*")
USERNAME_RE = re.compile(r"[A-Za-z0-9._-]{1,32}")
MIN_PASSWORD = 10
ROLES = ("admin", "user")
MAX_BODY = 4096
# Where to go after login, by the "next" query value. A fixed list, so a crafted
# login link cannot send users to another site.
NEXT_PAGES = {"app": "/app/", "classic": "/?classic=1"}
SCRYPT = {"n": 2**15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024}
# Each hash needs about 32 MB, so limit how many run at once.
HASH_SLOTS = threading.BoundedSemaphore(2)

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<link rel="icon" type="image/svg+xml" href="/app/icons/icon.svg">
<title>Log in - HomeJuke</title>
<style>
:root{color-scheme:light dark;--canvas:light-dark(#f4f4f5,#121214);--raised:light-dark(#fff,#232327);
--line:light-dark(#8a8a94,#777782);--ink:light-dark(#18181b,#f4f4f5);--accent:light-dark(#d6185a,#ff5c8f);
--on-accent:light-dark(#fff,#1b0009)}
*{box-sizing:border-box}
body{margin:0;min-height:100dvh;display:grid;place-items:center;padding:1rem;
background:var(--canvas);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
main{width:100%;max-width:23rem}
form{padding:2rem;background:var(--raised);border-radius:1rem;
box-shadow:0 8px 30px rgb(0 0 0/.12)}
img{display:block;width:3rem;height:3rem;margin-bottom:1rem}
h1{margin:0 0 1.5rem;font-size:1.5rem}
label{display:block;margin-bottom:1rem;font-size:.875rem}
input{display:block;width:100%;height:2.75rem;margin-top:.25rem;padding:0 .75rem;font:inherit;font-size:1rem;
color:inherit;background:transparent;border:1px solid var(--line);border-radius:.5rem}
button{width:100%;height:2.75rem;margin-top:.5rem;font:inherit;font-weight:600;color:var(--on-accent);
background:var(--accent);border:0;border-radius:99rem;cursor:pointer}
button:hover{filter:brightness(1.1)}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.error{margin:0 0 1rem;color:var(--accent)}
.setup{margin:0 0 1rem;font-size:.875rem}
code{overflow-wrap:anywhere;font-size:.8125rem}
</style>
</head>
<body>
<main>
<form method="post" action="/login{next}">
<img src="/app/icons/icon.svg" alt="">
<h1>Log in to HomeJuke</h1>
{error}{setup}
<label>Username
<input name="username" value="{username}" autocomplete="username" autocapitalize="none" required autofocus>
</label>
<label>Password
<input name="password" type="password" autocomplete="current-password" required>
</label>
<button>Log in</button>
</form>
</main>
</body>
</html>
"""


# Creating the first account needs access to the server. Otherwise the first visitor could take over.
SETUP = """<p class="setup">There are no accounts yet. Create yours on the server, in the folder of this project:<br>
<code>docker compose exec auth python auth.py add yourname</code></p>"""


def load_users() -> dict:
    """Accounts by name, each with a password hash and a role."""
    try:
        users = json.loads(USERS_FILE.read_text())
    except FileNotFoundError:
        return {}
    # Files from before there were roles only hold the hash. Everyone could do everything then.
    return {
        name: {"password": entry, "role": "admin"} if isinstance(entry, str) else entry
        for name, entry in users.items()
    }


def save_json(path: Path, content: dict) -> None:
    # mkstemp creates the file with mode 600; the rename makes the update atomic.
    fd, tmp = tempfile.mkstemp(dir=DATA_DIR)
    with os.fdopen(fd, "w") as f:
        json.dump(content, f, indent=2)
    os.replace(tmp, path)


def save_users(users: dict) -> None:
    save_json(USERS_FILE, users)


class EndedSessions:
    """Sessions that were logged out before they expired. Only the server process uses this."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        try:
            content = json.loads(SESSIONS_FILE.read_text())
        except FileNotFoundError:
            content = {}
        # Expiry times by session, so entries can go once the session would have ended anyway.
        self.ended: dict[str, int] = content.get("ended", {})
        # Part of each signature. A new value ends all earlier sessions of that person.
        self.markers: dict[str, str] = content.get("markers", {})

    def is_ended(self, session: str) -> bool:
        return session in self.ended

    def marker(self, username: str) -> str:
        return self.markers.get(username, "")

    def end(self, session: str, expires: int) -> None:
        with self.lock:
            now = time.time()
            self.ended = {key: end for key, end in self.ended.items() if end > now} | {session: expires}
            self.save()

    def end_all(self, username: str) -> None:
        with self.lock:
            self.markers = self.markers | {username: secrets.token_hex(8)}
            self.save()

    def save(self) -> None:
        save_json(SESSIONS_FILE, {"ended": self.ended, "markers": self.markers})


def load_secret() -> bytes:
    try:
        fd = os.open(SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(secrets.token_bytes(32))
    except FileExistsError:
        pass
    secret = SECRET_FILE.read_bytes()
    if len(secret) < 32:
        raise SystemExit(f"{SECRET_FILE} is invalid. Delete it and restart.")
    return secret


def hash_password(password: str, salt: bytes) -> str:
    with HASH_SLOTS:
        digest = hashlib.scrypt(password.encode(), salt=salt, **SCRYPT)
    return f"{salt.hex()}${digest.hex()}"


DUMMY_HASH = f"{'00' * 16}${'00' * 64}"


def verify_password(username: str, password: str) -> bool:
    stored = load_users().get(username, {}).get("password")
    # Hash for unknown users too, so response time does not reveal who exists.
    salt = bytes.fromhex((stored or DUMMY_HASH).split("$")[0])
    matches = hmac.compare_digest(hash_password(password, salt), stored or DUMMY_HASH)
    return matches and stored is not None


class Session(NamedTuple):
    username: str
    role: str
    expires: int
    signature: str


class Sessions:
    """Issues and checks the signed values that are kept in the session cookie."""

    def __init__(self, secret: bytes) -> None:
        self.secret = secret
        self.ended = EndedSessions()

    def sign(self, username: str, expires: int, stored: str, nonce: str) -> str:
        # Signing the stored hash too means a password change ends existing sessions.
        parts = [username, str(expires), stored]
        # Left out when empty, as in sessions from before these existed.
        parts += [f"{name}:{value}" for name, value in (("nonce", nonce), ("marker", self.ended.marker(username))) if value]
        return hmac.new(self.secret, "\n".join(parts).encode(), hashlib.sha256).hexdigest()

    def create(self, username: str) -> str:
        expires = int(time.time()) + SESSION_SECONDS
        name = base64.urlsafe_b64encode(username.encode()).decode().rstrip("=")
        # Without it, two logins in the same second would share one session.
        nonce = secrets.token_hex(8)
        signature = self.sign(username, expires, load_users()[username]["password"], nonce)
        return f"{name}.{expires}.{nonce}.{signature}"

    def check(self, token: str) -> Session | None:
        try:
            name, expires_raw, *nonce, signature = token.split(".")
            username = base64.urlsafe_b64decode(name + "=" * (-len(name) % 4)).decode()
            expires = int(expires_raw)
        except ValueError:
            return None
        account = load_users().get(username)
        if account is None or expires < time.time() or len(nonce) > 1:
            return None
        expected = self.sign(username, expires, account["password"], "".join(nonce))
        if not hmac.compare_digest(expected.encode(), signature.encode()) or self.ended.is_ended(signature):
            return None
        return Session(username, account["role"], expires, signature)


class Handler(BaseHTTPRequestHandler):
    sessions: Sessions
    timeout = 15

    def reply(
        self,
        status: int,
        body: str = "",
        headers: dict | None = None,
        content_type: str = "text/html; charset=utf-8",
    ) -> None:
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; form-action 'self'; "
            "base-uri 'none'; frame-ancestors 'none'",
        )
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def same_origin(self) -> bool:
        """Cookies ignore ports, so pages of other services on this server could send requests too."""
        origin = self.headers.get("Origin")
        if origin is None or urlsplit(origin).netloc.lower() == self.headers.get("Host", "").lower():
            return True
        self.log_message("Refused %s from another site. An HTTPS proxy has to pass on the Host header.", self.path)
        return False

    def token(self) -> str:
        try:
            morsel = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
        except CookieError:
            return ""
        return morsel.value if morsel else ""

    def session(self) -> Session | None:
        return self.sessions.check(self.token())

    def next_key(self) -> str:
        key = parse_qs(urlsplit(self.path).query).get("next", [""])[0]
        return key if key in NEXT_PAGES else ""

    def next_query(self) -> str:
        return f"?next={self.next_key()}" if self.next_key() else ""

    def next_page(self) -> str:
        return NEXT_PAGES.get(self.next_key(), "/app/")

    def login_page(self, status: int = 200, error: str = "", username: str = "") -> None:
        message = f'<p class="error" role="alert">{html.escape(error)}</p>' if error else ""
        page = PAGE.replace("{next}", self.next_query()).replace("{setup}", "" if load_users() else SETUP)
        page = page.replace("{error}", message).replace("{username}", html.escape(username))
        self.reply(status, page)

    def cookie(self, value: str, max_age: int) -> str:
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        return f"{COOKIE}={value}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Lax{secure}"

    def do_GET(self) -> None:
        if self.path == "/check":
            session = self.session()
            self.reply(204 if session else 401, headers={"X-User-Role": session.role} if session else None)
        elif self.path == "/me":
            session = self.session()
            body = json.dumps({"name": session.username, "role": session.role}) if session else ""
            self.reply(200 if session else 401, body, content_type="application/json")
        elif LIVE_PATH_RE.fullmatch(self.path):
            self.live_updates()
        elif self.path.split("?")[0] == "/login":
            if self.session():
                self.reply(303, headers={"Location": self.next_page()})
            else:
                self.login_page()
        else:
            self.reply(404)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path == "/logout":
            if not self.same_origin():
                self.reply(403)
                return
            if session := self.session():
                if parse_qs(urlsplit(self.path).query).get("all"):
                    self.sessions.ended.end_all(session.username)
                else:
                    self.sessions.ended.end(session.signature, session.expires)
            location = f"/login{self.next_query()}"
            self.reply(303, headers={"Location": location, "Set-Cookie": self.cookie("", 0)})
        elif path == "/login":
            self.login()
        else:
            self.reply(404)

    def login(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self.reply(400)
            return
        form = parse_qs(self.rfile.read(length).decode(errors="replace"))
        username = form.get("username", [""])[0].strip()
        password = form.get("password", [""])[0]
        if not verify_password(username, password):
            self.log_message("Failed login from %s", self.headers.get("X-Real-IP", "?"))
            self.login_page(401, "Wrong username or password.", username)
            return
        token = self.sessions.create(username)
        self.reply(303, headers={"Location": self.next_page(), "Set-Cookie": self.cookie(token, SESSION_SECONDS)})

    def live_updates(self) -> None:
        """Passes a WebSocket on to myMPD and closes it soon after its session ends."""
        token = self.token()
        if not self.sessions.check(token):
            self.reply(401)
            return
        if not self.same_origin():
            self.reply(403)
            return
        has_body = self.headers.get("Content-Length", "0") != "0" or "Transfer-Encoding" in self.headers
        if has_body or self.headers.get("Upgrade", "").lower() != "websocket":
            self.reply(400)
            return
        try:
            upstream = socket.create_connection((MYMPD_HOST, int(MYMPD_PORT)), timeout=self.timeout)
        except OSError:
            self.reply(502)
            return
        self.close_connection = True
        with upstream:
            headers = [f"{key}: {value}" for key, value in self.headers.items() if key.lower() != "cookie"]
            try:
                upstream.sendall("\r\n".join([f"GET {self.path} HTTP/1.1", *headers, "", ""]).encode("latin-1"))
                self.relay(upstream, token)
            except OSError:
                pass  # Either side went away.

    def relay(self, upstream: socket.socket, token: str) -> None:
        other = {self.connection: upstream, upstream: self.connection}
        next_check = time.monotonic() + SESSION_CHECK_SECONDS
        while True:
            for source in select.select(list(other), [], [], max(0, next_check - time.monotonic()))[0]:
                data = source.recv(65536)
                if not data:
                    return
                other[source].sendall(data)
            if time.monotonic() >= next_check:
                if not self.sessions.check(token):
                    return
                next_check = time.monotonic() + SESSION_CHECK_SECONDS

    def log_request(self, code="-", size="-") -> None:
        pass  # /check runs on every request; the gateway already has an access log.


def require_admin(users: dict) -> None:
    if users and all(account["role"] != "admin" for account in users.values()):
        raise SystemExit("There must be at least one admin.")


def add_user(username: str, role: str | None = None) -> None:
    if not USERNAME_RE.fullmatch(username):
        raise SystemExit("Use 1-32 letters, numbers, dots, dashes or underscores.")
    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD:
        raise SystemExit(f"Use at least {MIN_PASSWORD} characters.")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("The passwords do not match.")
    users = load_users()
    action = "Updated" if username in users else "Added"
    role = role or users.get(username, {}).get("role") or ("user" if users else "admin")
    users[username] = {"password": hash_password(password, secrets.token_bytes(16)), "role": role}
    require_admin(users)
    save_users(users)
    print(f"{action} {username} ({role}).")


def set_role(username: str, role: str) -> None:
    users = load_users()
    if username not in users:
        raise SystemExit(f"No user named {username}.")
    users[username]["role"] = role
    require_admin(users)
    save_users(users)
    print(f"{username} is now {'an admin' if role == 'admin' else 'a user'}.")


def remove_user(username: str) -> None:
    users = load_users()
    if users.pop(username, None) is None:
        raise SystemExit(f"No user named {username}.")
    require_admin(users)
    save_users(users)
    print(f"Removed {username}.")


def main(args: list[str]) -> None:
    match args:
        case ["serve"]:
            Handler.sessions = Sessions(load_secret())
            if not load_users():
                print("No users yet. Add one with: python auth.py add <username>", flush=True)
            ThreadingHTTPServer(("0.0.0.0", 5001), Handler).serve_forever()
        case ["add", username]:
            add_user(username)
        case ["add", username, role] if role in ROLES:
            add_user(username, role)
        case ["role", username, role] if role in ROLES:
            set_role(username, role)
        case ["remove", username]:
            remove_user(username)
        case ["list"]:
            accounts = sorted(load_users().items())
            print("\n".join(f"{name} ({account['role']})" for name, account in accounts) or "No users.")
        case _:
            raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
