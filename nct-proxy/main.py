import os
import re
import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse

app = FastAPI()

def load_token() -> str:
    token_path = "/app/token.txt"
    raw = open(token_path, "r", encoding="utf-8").read() if os.path.exists(token_path) else os.getenv("X_NCT_TOKEN", "")
    return re.sub(r"\s+", "", raw).encode("ascii", errors="ignore").decode("ascii")

X_NCT_TOKEN = load_token()
WEB_HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
    "Referer": "https://www.nhaccuatui.com/",
    "X-NCT-Token": X_NCT_TOKEN,
}

def extract_key(url: str) -> str:
    url = url.strip().rstrip("/")
    m_html = re.search(r"\.([a-zA-Z0-9]{10,15})\.html", url)
    if m_html:
        return m_html.group(1)
    m_path = re.search(r"/(?:song|bai-hat|playlist|create)/([a-zA-Z0-9]{10,15})", url)
    return m_path.group(1) if m_path else url.split("/")[-1]

async def resolve_stream_url(song_url: str) -> str:
    key = extract_key(song_url)
    pages = [
        f"https://www.nhaccuatui.com/song/{key}",
        f"https://www.nct.vn/song/{key}",
    ]
    if song_url.startswith("http") and "/song/" in song_url:
        pages.insert(0, song_url)

    async with httpx.AsyncClient(headers=WEB_HEADERS, verify=False, follow_redirects=True, timeout=15.0) as client:
        for page_url in pages:
            try:
                resp = await client.get(page_url)
                if resp.status_code != 200:
                    print(f"[WARN] {page_url} -> HTTP {resp.status_code}")
                    continue
                html = resp.text
                for pat in [
                    r'(https?://[^"\'\s\\]+\.flac[^"\'\s\\]*)',
                    r'(https?://[^"\'\s\\]+_hq\.mp3[^"\'\s\\]*)',
                    r'(https?://[^"\'\s\\]+\.mp3[^"\'\s\\]*)'
                ]:
                    m = re.search(pat, html)
                    if m:
                        return m.group(1).replace("\\u002F", "/").replace("\\/", "/")
            except Exception as e:
                print(f"[WARN] Lỗi {page_url}: {e}")

    raise HTTPException(status_code=404, detail=f"Không tìm thấy luồng nhạc cho {key}")

@app.get("/stream")
async def stream_nct(url: str = Query(...)):
    stream_url = await resolve_stream_url(url)
    stream_client = httpx.AsyncClient(
        headers={"User-Agent": WEB_HEADERS["User-Agent"], "Referer": "https://www.nhaccuatui.com/"},
        follow_redirects=True,
        timeout=None
    )
    req = stream_client.build_request("GET", stream_url)
    r = await stream_client.send(req, stream=True)

    async def iter_audio():
        try:
            async for chunk in r.aiter_bytes(chunk_size=65536):
                yield chunk
        finally:
            await r.aclose()
            await stream_client.aclose()

    media_type = "audio/flac" if ".flac" in stream_url else "audio/mpeg"
    return StreamingResponse(iter_audio(), media_type=media_type)

@app.get("/tracks")
async def get_playlist_tracks(url: str = Query(...)):
    key = extract_key(url)
    song_keys = []
    pages = [url] if url.startswith("http") else []
    pages.extend([
        f"https://www.nhaccuatui.com/playlist/{key}",
        f"https://www.nct.vn/playlist/{key}",
        f"https://www.nct.vn/me/create/{key}",
    ])

    async with httpx.AsyncClient(headers=WEB_HEADERS, verify=False, follow_redirects=True, timeout=15.0) as client:
        for page_url in pages:
            try:
                resp = await client.get(page_url)
                if resp.status_code != 200:
                    continue
                html = resp.text
                # 1. Ưu tiên bắt link thẻ <a href="/song/...">
                found = re.findall(r'/song/([a-zA-Z0-9]{12})', html)
                # 2. Nếu là dữ liệu JSON nhúng, chỉ lấy key nằm gần trường duration (đặc trưng của bài hát)
                if not found:
                    found = re.findall(r'"key"\s*:\s*"([a-zA-Z0-9]{12})"[^}]{0,400}"duration"', html)
                for k in found:
                    if k != key and k not in song_keys:
                        song_keys.append(k)
                if song_keys:
                    break
            except Exception as e:
                print(f"[WARN] Lỗi playlist {page_url}: {e}")

    if not song_keys:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy bài hát thật nào trong playlist {key}")

    print(f"[OK] Đã lọc được {len(song_keys)} bài hát thật từ playlist {key}")
    return {"uris": [f"http://nct-proxy:5000/stream?url={sk}" for sk in song_keys]}
