"""Teste da versão para PC: fala com o servidor local como a página faria (roda no GitHub Actions)."""
import json, sys, time, urllib.request
BASE = "http://127.0.0.1:8000"
VIDEO = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"  # Big Buck Bunny — Blender Foundation, CC BY

def call(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")

for i in range(180):
    try:
        print("versao:", call("/api/versao")[1]); break
    except Exception:
        time.sleep(2)
else:
    print("SERVIDOR NAO SUBIU"); sys.exit(1)

code, info = call("/api/yt/info", {"url": VIDEO})
print("info:", code, {k: info.get(k) for k in ("title", "uploader", "duration", "license", "erro")})
if code != 200:
    if "anti-rob" in (info.get("erro") or ""):
        # o YouTube bloqueia IPs de data center (como os do GitHub); em casa funciona.
        # Até aqui ficou testado: instalação pelo script, Deno, ffmpeg, servidor e tradução do erro.
        print("::notice::YouTube bloqueou o IP do GitHub (esperado). Instalação e servidor OK.")
        sys.exit(0)
    sys.exit(1)
ok = True
for modo in ("audio", "video"):
    code, j = call("/api/yt/baixar", {"url": VIDEO, "modo": modo, "id_video": info.get("id")})
    tid = j["id"]; t0 = time.time(); last = None
    while True:
        time.sleep(2)
        t = call("/api/yt/status?id=" + tid)[1]
        s = (t["status"], t.get("parte"), t.get("pct"))
        if s != last and (t["status"] != "baixando" or t.get("pct", 0) % 25 == 0): print("  ", modo, s)
        last = s
        if t["status"] in ("pronto", "erro", "cancelado") or time.time() - t0 > 900: break
    print(modo.upper(), t["status"], t.get("nome"), round((t.get("tamanho") or 0) / 1e6, 1), "MB", t.get("erro") or "",
          f"{time.time() - t0:.0f}s")
    ok = ok and t["status"] == "pronto"
sys.exit(0 if ok else 1)
