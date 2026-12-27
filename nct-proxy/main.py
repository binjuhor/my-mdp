import asyncio
import json
import os
import re
import time
import httpx
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

app = FastAPI()

def load_token() -> str:
    try:
        with open(os.getenv("NCT_TOKEN_FILE", "/config/token.txt"), encoding="utf-8") as file:
            raw = file.read()
    except OSError as e:
        print(f"[WARN] No NCT token: {e}. Some music may not be available.")
        raw = ""
    return re.sub(r"\s+", "", raw).encode("ascii", errors="ignore").decode("ascii")

X_NCT_TOKEN = load_token()
WEB_HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
    "Referer": "https://www.nhaccuatui.com/",
    "X-NCT-Token": X_NCT_TOKEN,
}

def is_nct_url(url: str) -> bool:
    # Requests carry the NCT token, so they must never go to another site.
    try:
        parts = urlsplit(url.strip())
        host = parts.hostname or ""
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and any(
        host == domain or host.endswith("." + domain) for domain in ("nhaccuatui.com", "nct.vn")
    )

async def refuse_other_sites(request: httpx.Request) -> None:
    if request.url.scheme != "https" or not is_nct_url(str(request.url)):
        raise httpx.RequestError(f"Refusing to leave NCT for {request.url.host}", request=request)

def nct_client() -> httpx.AsyncClient:
    # The hook also runs for each redirect, where httpx would keep sending the token.
    return httpx.AsyncClient(
        headers=WEB_HEADERS, follow_redirects=True, timeout=15.0, event_hooks={"request": [refuse_other_sites]}
    )

def to_https(url: str) -> str:
    return re.sub(r"^http:", "https:", url.strip(), flags=re.IGNORECASE)

def extract_key(url: str) -> str:
    url = url.strip().rstrip("/")
    m_html = re.search(r"\.([a-zA-Z0-9]{10,15})\.html", url)
    if m_html:
        return m_html.group(1)
    m_path = re.search(r"/(?:song|bai-hat|playlist|create)/([a-zA-Z0-9]{10,15})", url)
    return m_path.group(1) if m_path else url.split("/")[-1]

INFO_CACHE_MAX = 2000
_info_cache: dict[str, dict[str, str]] = {}
INFO_RETRY_SECONDS = 300
_info_missing: dict[str, float] = {}
# A long playlist asks for many names at once. Go easy on NCT.
_info_slots = asyncio.Semaphore(3)

def parse_song_info(html: str) -> dict[str, str] | None:
    """Read title and artist from the structured data NCT publishes for search engines."""
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.DOTALL):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        if not isinstance(data, dict) or data.get("@type") != "MusicRecording" or not data.get("name"):
            continue
        artists = data.get("byArtist") or []
        if isinstance(artists, dict):
            artists = [artists]
        names = [str(artist["name"]) for artist in artists if isinstance(artist, dict) and artist.get("name")]
        return {"title": str(data["name"]), "artist": ", ".join(names)}
    return None

def remember_song_info(key: str, html: str) -> None:
    info = parse_song_info(html)
    if info is None:
        return
    if len(_info_cache) >= INFO_CACHE_MAX:
        _info_cache.pop(next(iter(_info_cache)))
    _info_cache[key] = info

async def resolve_stream_url(song_url: str) -> str:
    key = extract_key(song_url)
    pages = [
        f"https://www.nhaccuatui.com/song/{key}",
        f"https://www.nct.vn/song/{key}",
    ]
    if is_nct_url(song_url) and "/song/" in song_url:
        pages.insert(0, to_https(song_url))

    async with nct_client() as client:
        for page_url in pages:
            try:
                resp = await client.get(page_url)
                if resp.status_code != 200:
                    print(f"[WARN] {page_url} -> HTTP {resp.status_code}")
                    continue
                html = resp.text
                remember_song_info(key, html)
                for pat in [
                    r'(https?://[^"\'\s\\]+\.flac[^"\'\s\\]*)',
                    r'(https?://[^"\'\s\\]+_hq\.mp3[^"\'\s\\]*)',
                    r'(https?://[^"\'\s\\]+\.mp3[^"\'\s\\]*)'
                ]:
                    m = re.search(pat, html)
                    if m:
                        return m.group(1).replace("\\u002F", "/").replace("\\/", "/")
            except Exception as e:
                print(f"[WARN] {page_url}: {e}")

    raise HTTPException(status_code=404, detail=f"No stream found for {key}")

# MPD opens a new request on every seek; caching avoids re-scraping the song page each time.
URL_CACHE_TTL = 600
URL_CACHE_MAX = 256
_url_cache: dict[str, tuple[float, str]] = {}

async def get_stream_url(song_url: str) -> tuple[str, bool]:
    """Return (stream URL, whether it came from the cache)."""
    key = extract_key(song_url)
    cached = _url_cache.get(key)
    if cached and cached[0] > time.monotonic():
        return cached[1], True
    stream_url = await resolve_stream_url(song_url)
    _url_cache.pop(key, None)
    if len(_url_cache) >= URL_CACHE_MAX:
        _url_cache.pop(next(iter(_url_cache)))
    _url_cache[key] = (time.monotonic() + URL_CACHE_TTL, stream_url)
    return stream_url, False

# Without these headers MPD treats the stream as "Not seekable".
PASS_HEADERS = ("content-length", "content-range", "accept-ranges")

@app.get("/stream")
async def stream_nct(request: Request, url: str = Query(...)):
    headers = {
        "User-Agent": WEB_HEADERS["User-Agent"],
        "Referer": "https://www.nhaccuatui.com/",
        "Accept-Encoding": "identity",  # keep Content-Length and byte offsets accurate
    }
    if range_header := request.headers.get("range"):
        headers["Range"] = range_header

    stream_url, from_cache = await get_stream_url(url)
    client = httpx.AsyncClient(follow_redirects=True, timeout=None)
    try:
        r = await client.send(client.build_request("GET", stream_url, headers=headers), stream=True)
        if from_cache and r.status_code in (401, 403, 404, 410):
            # The cached CDN link has expired: resolve a fresh one and retry once.
            await r.aclose()
            _url_cache.pop(extract_key(url), None)
            stream_url, _ = await get_stream_url(url)
            r = await client.send(client.build_request("GET", stream_url, headers=headers), stream=True)
    except httpx.HTTPError as e:
        await client.aclose()
        raise HTTPException(status_code=502, detail=f"Upstream error: {e}")
    except BaseException:
        await client.aclose()
        raise

    async def iter_audio():
        try:
            async for chunk in r.aiter_raw(65536):
                yield chunk
        finally:
            await r.aclose()
            await client.aclose()

    return StreamingResponse(
        iter_audio(),
        status_code=r.status_code,
        media_type="audio/flac" if ".flac" in stream_url else "audio/mpeg",
        headers={k: r.headers[k] for k in PASS_HEADERS if k in r.headers},
    )

@app.get("/resolve")
async def check_song(url: str = Query(...)):
    """Check that a song can be streamed (404 if not), before it is added to the queue."""
    await get_stream_url(url)
    return {"ok": True}

@app.get("/info")
async def get_song_info(url: str = Query(...)):
    """Title and artist of a song. MPD only learns them once the song plays."""
    key = extract_key(url)
    if key not in _info_cache and _info_missing.get(key, 0) < time.monotonic():
        async with _info_slots:
            if key not in _info_cache and _info_missing.get(key, 0) < time.monotonic():
                try:
                    await resolve_stream_url(url)
                except HTTPException:
                    pass  # A song that can't be played can still have a name.
                if key not in _info_cache:
                    if len(_info_missing) >= INFO_CACHE_MAX:
                        _info_missing.clear()
                    _info_missing[key] = time.monotonic() + INFO_RETRY_SECONDS
    if key not in _info_cache:
        raise HTTPException(status_code=404, detail=f"No title found for {key}")
    return _info_cache[key]

@app.get("/tracks")
async def get_playlist_tracks(url: str = Query(...)):
    key = extract_key(url)
    song_keys = []
    pages = [to_https(url)] if is_nct_url(url) else []
    pages.extend([
        f"https://www.nhaccuatui.com/playlist/{key}",
        f"https://www.nct.vn/playlist/{key}",
        f"https://www.nct.vn/me/create/{key}",
    ])

    async with nct_client() as client:
        for page_url in pages:
            try:
                resp = await client.get(page_url)
                if resp.status_code != 200:
                    continue
                html = resp.text
                # Prefer the links to songs on the page.
                found = re.findall(r'/song/([a-zA-Z0-9]{12})', html)
                # In embedded JSON, only songs have a duration next to their key.
                if not found:
                    found = re.findall(r'"key"\s*:\s*"([a-zA-Z0-9]{12})"[^}]{0,400}"duration"', html)
                for k in found:
                    if k != key and k not in song_keys:
                        song_keys.append(k)
                if song_keys:
                    break
            except Exception as e:
                print(f"[WARN] Playlist {page_url}: {e}")

    if not song_keys:
        raise HTTPException(status_code=404, detail=f"No songs found in playlist {key}")

    print(f"[OK] Found {len(song_keys)} songs in playlist {key}")
    return {"uris": [f"http://nct-proxy:5000/stream?url={sk}" for sk in song_keys]}
