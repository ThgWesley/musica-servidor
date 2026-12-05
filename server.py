# Servidor yt-dlp pro Musica-App — Python + FastAPI, sem banco, sem conta
# Testado em 05/12/2026: yt-dlp resolveu áudio (itag 251, audio/webm) e a
# busca "Resenha 011" voltou resultados. O segredo: o servidor PROXYA o
# áudio (não redireciona), porque a URL do googlevideo é amarrada ao IP
# de quem resolveu — era por isso que a URL direta falhava no celular.
# Endpoints: GET / (saúde)  GET /search?q=...  GET /stream?id=VIDEO_ID
import json, subprocess, sys, time
from urllib.parse import quote
import requests
from fastapi import FastAPI, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

app = FastAPI(title="musica-servidor")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_cache_url = {}   # video_id -> (url, expira_em)
_cache_search = {}  # query -> (timestamp, resultado)
TTL_URL = 4 * 60 * 60
TTL_SEARCH = 10 * 60

def run_ytdlp(args, timeout=60):
    r = subprocess.run([sys.executable, "-m", "yt_dlp", *args], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "yt-dlp falhou")[-300:])
    return r.stdout

# O IP do Render é bloqueado pelo YouTube no cliente padrão (403 na
# extração do player). Tentamos vários clientes em sequência — alguns
# (android_vr, tv, mweb) costumam passar sem PO token.
PLAYER_CLIENTS = [None]  # 1 só: do Render o YouTube bloqueia de qualquer jeito; falhar rápido é melhor que travar o player

def resolve_url(video_id):
    now = time.time()
    hit = _cache_url.get(video_id)
    if hit and hit[1] > now:
        return hit[0]
    last_err = "sem tentativa"
    for client in PLAYER_CLIENTS:
        args = ["-f", "bestaudio/best", "--get-url",
                f"https://www.youtube.com/watch?v={video_id}"]
        if client:
            args = ["--extractor-args", f"youtube:player_client={client}"] + args
        try:
            out = run_ytdlp(args, timeout=12)
            url = out.strip().splitlines()[0]
            if url.startswith("http"):
                _cache_url[video_id] = (url, now + TTL_URL)
                return url
        except Exception as e:
            last_err = str(e)
    raise RuntimeError(last_err)

@app.get("/")
def health():
    return {"ok": True, "servico": "musica-servidor", "motor": "yt-dlp"}

@app.get("/search")
def search(q: str = Query(...), limit: int = 10):
    now = time.time()
    key = f"{q}|{limit}"
    hit = _cache_search.get(key)
    if hit and now - hit[0] < TTL_SEARCH:
        return hit[1]
    out = run_ytdlp(["ytsearch%d:%s" % (limit, q), "--flat-playlist", "-J"], timeout=60)
    data = json.loads(out)
    items = []
    for e in data.get("entries", []) or []:
        if not e.get("id"):
            continue
        thumbs = e.get("thumbnails") or []
        items.append({
            "id": e["id"], "title": e.get("title", ""),
            "artist": e.get("uploader") or e.get("channel") or "",
            "img": (thumbs[-1].get("url") if thumbs else "") or f"https://i.ytimg.com/vi/{e['id']}/hqdefault.jpg",
            "duration": e.get("duration"),
        })
    res = {"items": items}
    _cache_search[key] = (now, res)
    return res

@app.get("/stream")
def stream(id: str = Query(...), request: Request = None):
    try:
        url = resolve_url(id)
    except Exception as e:
        return Response(json.dumps({"error": str(e)}), status_code=502, media_type="application/json")
    headers = {"User-Agent": "Mozilla/5.0"}
    if request and request.headers.get("range"):
        headers["Range"] = request.headers["range"]
    try:
        upstream = requests.get(url, headers=headers, timeout=20, stream=True)
    except Exception as e:
        return Response(json.dumps({"error": str(e)}), status_code=502, media_type="application/json")
    if upstream.status_code not in (200, 206):
        return Response(json.dumps({"error": f"googlevideo {upstream.status_code}"}),
                        status_code=502, media_type="application/json")
    resp_headers = {
        "Content-Type": upstream.headers.get("content-type", "audio/webm"),
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-cache",
    }
    if upstream.headers.get("content-length"):
        resp_headers["Content-Length"] = upstream.headers["content-length"]
    if upstream.headers.get("content-range"):
        resp_headers["Content-Range"] = upstream.headers["content-range"]
    return StreamingResponse(upstream.iter_content(64 * 1024),
                             status_code=upstream.status_code, headers=resp_headers)
