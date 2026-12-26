"""Stands in for nct-proxy in tests, without internet or a token."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

STREAM = "http://nct-proxy:5000/stream?url="


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parts = urlsplit(self.path)
        link = parse_qs(parts.query).get("url", [""])[0]
        if "missing" in link:
            self.reply(404, b"{}")
        elif parts.path == "/resolve":
            self.reply(200, b'{"ok":true}')
        elif parts.path == "/info":
            name = link.rsplit("/", 1)[-1]
            self.reply(200, json.dumps({"title": f"Tết {name}", "artist": "Quốc Hùng & CT"}).encode())
        elif parts.path == "/tracks":
            self.reply(200, f'{{"uris":["{STREAM}aaa","{STREAM}bbb","{STREAM}ccc"]}}'.encode())
        else:
            self.reply(200, Path("/music/one.mp3").read_bytes(), "audio/mpeg")

    def reply(self, status: int, body: bytes, content_type: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("", 5000), Handler).serve_forever()
