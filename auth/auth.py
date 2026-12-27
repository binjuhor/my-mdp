"""Login page and session check for the myMPD gateway (standard library only).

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
import sys
import tempfile
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DATA_DIR = Path(os.getenv("AUTH_DATA_DIR", "/data"))
USERS_FILE = DATA_DIR / "users.json"
SECRET_FILE = DATA_DIR / "secret"
SESSION_SECONDS = int(os.getenv("SESSION_DAYS", "30")) * 86400
COOKIE = "mympd_session"
USERNAME_RE = re.compile(r"[A-Za-z0-9._-]{1,32}")
MIN_PASSWORD = 10
ROLES = ("admin", "user")
MAX_BODY = 4096
# Where to go after login, by the "next" query value. A fixed list, so a crafted
# login link cannot send users to another site.
NEXT_PAGES = {"app": "/app/"}
SCRYPT = {"n": 2**15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024}
# Each hash needs about 32 MB, so limit how many run at once.
HASH_SLOTS = threading.BoundedSemaphore(2)

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Log in - myMPD</title>
<style>
*{box-sizing:border-box}
body{margin:0;min-height:100vh;display:grid;place-items:center;padding:1rem;
background:#212529;color:#f8f9fa;font:16px/1.5 system-ui,sans-serif}
form{width:100%;max-width:22rem;padding:2rem;background:#343a40;border-radius:.5rem}
h1{margin:0 0 1.5rem;font-size:1.5rem}
label{display:block;margin-bottom:1rem}
input{display:block;width:100%;margin-top:.25rem;padding:.6rem .75rem;font:inherit;
color:inherit;background:#212529;border:1px solid #868e96;border-radius:.25rem}
button{width:100%;padding:.65rem;font:inherit;font-weight:600;color:#fff;
background:#1e7e34;border:0;border-radius:.25rem;cursor:pointer}
button:hover{background:#19692c}
:focus-visible{outline:2px solid #5dd879;outline-offset:2px}
.error{margin:0 0 1rem;color:#ffa8a8}
</style>
</head>
<body>
<form method="post" action="/login{next}">
<h1>Log in to myMPD</h1>
{error}
<label>Username
<input name="username" value="{username}" autocomplete="username" autocapitalize="none" required autofocus>
</label>
<label>Password
<input name="password" type="password" autocomplete="current-password" required>
</label>
<button>Log in</button>
</form>
</body>
</html>
"""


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


def save_users(users: dict) -> None:
    # mkstemp creates the file with mode 600; the rename makes the update atomic.
    fd, tmp = tempfile.mkstemp(dir=DATA_DIR)
    with os.fdopen(fd, "w") as f:
        json.dump(users, f, indent=2)
    os.replace(tmp, USERS_FILE)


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


def sign(secret: bytes, username: str, expires: int, stored: str) -> str:
    # Signing the stored hash too means a password change ends existing sessions.
    message = f"{username}\n{expires}\n{stored}".encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def make_token(secret: bytes, username: str) -> str:
    expires = int(time.time()) + SESSION_SECONDS
    name = base64.urlsafe_b64encode(username.encode()).decode().rstrip("=")
    signature = sign(secret, username, expires, load_users()[username]["password"])
    return f"{name}.{expires}.{signature}"


def check_token(secret: bytes, token: str) -> tuple[str, str] | None:
    """Name and role of the person a valid session belongs to."""
    try:
        name, expires_raw, signature = token.split(".")
        username = base64.urlsafe_b64decode(name + "=" * (-len(name) % 4)).decode()
        expires = int(expires_raw)
    except ValueError:
        return None
    account = load_users().get(username)
    if account is None or expires < time.time():
        return None
    expected = sign(secret, username, expires, account["password"])
    if not hmac.compare_digest(expected.encode(), signature.encode()):
        return None
    return username, account["role"]


class Handler(BaseHTTPRequestHandler):
    secret = b""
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
            "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
            "base-uri 'none'; frame-ancestors 'none'",
        )
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def logged_in(self) -> tuple[str, str] | None:
        try:
            morsel = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
        except CookieError:
            return None
        return check_token(self.secret, morsel.value) if morsel else None

    def next_key(self) -> str:
        key = parse_qs(urlsplit(self.path).query).get("next", [""])[0]
        return key if key in NEXT_PAGES else ""

    def next_query(self) -> str:
        return f"?next={self.next_key()}" if self.next_key() else ""

    def next_page(self) -> str:
        return NEXT_PAGES.get(self.next_key(), "/")

    def login_page(self, status: int = 200, error: str = "", username: str = "") -> None:
        message = f'<p class="error" role="alert">{html.escape(error)}</p>' if error else ""
        page = PAGE.replace("{next}", self.next_query()).replace("{error}", message).replace("{username}", html.escape(username))
        self.reply(status, page)

    def cookie(self, value: str, max_age: int) -> str:
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        return f"{COOKIE}={value}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Lax{secure}"

    def do_GET(self) -> None:
        if self.path == "/check":
            person = self.logged_in()
            self.reply(204 if person else 401, headers={"X-User-Role": person[1]} if person else None)
        elif self.path == "/me":
            person = self.logged_in()
            body = json.dumps({"name": person[0], "role": person[1]}) if person else ""
            self.reply(200 if person else 401, body, content_type="application/json")
        elif self.path.split("?")[0] == "/login":
            if self.logged_in():
                self.reply(303, headers={"Location": self.next_page()})
            else:
                self.login_page()
        else:
            self.reply(404)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path == "/logout":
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
        token = make_token(self.secret, username)
        self.reply(303, headers={"Location": self.next_page(), "Set-Cookie": self.cookie(token, SESSION_SECONDS)})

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
            Handler.secret = load_secret()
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
