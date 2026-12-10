#!/usr/bin/env python3
"""
Baixador de GIFs — versão para computador.

Roda um pequeno servidor só no seu computador (http://127.0.0.1:8000) com a mesma
tela do site. O Twitter / X funciona direto do navegador; o YouTube é baixado aqui
pelo yt-dlp, que usa o Deno (runtime JavaScript exigido pelo YouTube) e o ffmpeg
(para juntar vídeo e áudio). Os arquivos vão para Downloads/Baixador de GIFs.

Use os scripts iniciar.bat (Windows) ou iniciar.sh / iniciar.command (Linux / Mac),
que instalam e atualizam tudo sozinhos.
"""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import yt_dlp
except ImportError:
    print("O yt-dlp não está instalado. Abra pelo iniciar.bat (Windows) ou iniciar.sh (Linux/Mac).")
    sys.exit(1)

HOST = "127.0.0.1"
PORTA = int(os.environ.get("PORTA", "8000"))
WEB = Path(__file__).resolve().parent / "web"
PASTA = Path(os.environ.get("PASTA_DOWNLOADS", Path.home() / "Downloads" / "Baixador de GIFs"))
MODO_TESTE = os.environ.get("BAIXADOR_TESTE") == "1"  # aceita qualquer link (só para testes automáticos)
YT_RE = re.compile(r"^https?://([\w-]+\.)?(youtube\.com|youtu\.be)/", re.I)


# ------------------------------------------------------------ ferramentas

def achar_deno():
    try:
        import deno
        p = deno.find_deno_bin()
        if p and Path(p).exists():
            return str(p)
    except Exception:
        pass
    return shutil.which("deno")


def achar_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


DENO = achar_deno()
FFMPEG = achar_ffmpeg()


def opcoes_base():
    o = {"quiet": True, "no_warnings": True, "noplaylist": True, "noprogress": True}
    if DENO:
        o["js_runtimes"] = {"deno": {"path": DENO}}
    if FFMPEG:
        o["ffmpeg_location"] = FFMPEG
    return o


def link_valido(url):
    return isinstance(url, str) and (MODO_TESTE and url.startswith("http") or bool(YT_RE.match(url.strip())))


def erro_amigavel(e):
    m = str(e)
    if "Sign in to confirm" in m or "not a bot" in m:
        return "O YouTube pediu verificação anti-robô. Tente de novo mais tarde ou em outra rede."
    if "Private video" in m:
        return "Esse vídeo é privado."
    if "confirm your age" in m or "age-restricted" in m or "inappropriate" in m:
        return "Esse vídeo tem restrição de idade e não pode ser baixado sem login."
    if "members-only" in m or "Join this channel" in m:
        return "Esse vídeo é só para membros do canal."
    if "Video unavailable" in m or "not available" in m:
        return "Vídeo indisponível."
    if "getaddrinfo" in m or "timed out" in m or "Connection" in m:
        return "Falha de conexão. Confira a internet e tente de novo."
    if "ffmpeg" in m.lower() and "not installed" in m.lower():
        return "O ffmpeg não foi encontrado. Feche e abra de novo pelo script iniciar."
    ultima = re.sub(r"\x1b\[[0-9;]*m", "", m).strip().splitlines()[-1:] or [""]
    ultima = ultima[0].replace("ERROR:", "").strip()
    return ("Não consegui baixar esse vídeo. " + ultima[:180]).strip()


# ------------------------------------------------------------ downloads

class Cancelado(Exception):
    pass


TAREFAS = {}
TRAVA = threading.Lock()


def publico(t):
    return {k: v for k, v in t.items() if k not in ("cancelar", "caminho", "inicio")}


def baixar(tid, url, modo):
    t = TAREFAS[tid]

    def progresso(d):
        if t["cancelar"].is_set():
            raise Cancelado()
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            feito = d.get("downloaded_bytes") or 0
            info = d.get("info_dict") or {}
            t["status"] = "baixando"
            t["parte"] = "áudio" if info.get("vcodec") == "none" else "vídeo"
            t["pct"] = min(100, round(feito * 100 / total)) if total else t["pct"]
            t["eta"] = d.get("eta") or 0
            t["velocidade"] = d.get("speed") or 0

    def pos(d):
        if t["cancelar"].is_set():
            raise Cancelado()
        if d["status"] == "started" and "Merger" in str(d.get("postprocessor", "")):
            t["status"] = "juntando"

    o = opcoes_base()
    o.update({
        "outtmpl": str(PASTA / "%(title).80B [%(id)s].%(ext)s"),
        "progress_hooks": [progresso],
        "postprocessor_hooks": [pos],
        "windowsfilenames": True,
    })
    if modo == "audio":
        o["format"] = "ba[ext=m4a]/ba"
    else:
        # H.264 + AAC em MP4: abre em qualquer player, celular e WhatsApp
        o["format"] = "bv*[vcodec^=avc1][height<=1080]+ba[ext=m4a]/b[ext=mp4]/bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b"
        o["merge_output_format"] = "mp4"
    try:
        PASTA.mkdir(parents=True, exist_ok=True)
        with yt_dlp.YoutubeDL(o) as ydl:
            info = ydl.extract_info(url, download=True)
        baixados = (info or {}).get("requested_downloads") or []
        caminho = Path(baixados[0]["filepath"]) if baixados and baixados[0].get("filepath") else None
        if not caminho or not caminho.exists():
            raise RuntimeError("Nenhum arquivo foi gerado.")
        t.update(status="pronto", pct=100, eta=0, caminho=str(caminho),
                 nome=caminho.name, tamanho=caminho.stat().st_size, pasta=str(PASTA))
    except BaseException as e:  # Cancelado pode vir embrulhado em DownloadError
        if t["cancelar"].is_set():
            t["status"] = "cancelado"
            # apaga só os pedaços deste download (criados depois que ele começou)
            vid = t.get("id_video")
            if vid:
                for f in PASTA.glob(f"*[[]{vid}[]]*"):
                    try:
                        if f.stat().st_mtime >= t["inicio"] - 1:
                            f.unlink()
                    except OSError:
                        pass
        else:
            t.update(status="erro", erro=erro_amigavel(e))


# ------------------------------------------------------------ servidor

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(WEB), **k)

    def log_message(self, fmt, *args):
        pass  # terminal limpo

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    # só aceita pedidos feitos a este computador (protege contra sites maliciosos)
    def host_ok(self):
        h = (self.headers.get("Host") or "").split(":")[0]
        return h in ("127.0.0.1", "localhost")

    def json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def corpo(self):
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return None
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(min(n, 65536)) or b"{}")
        except ValueError:
            return None

    def do_GET(self):
        if not self.host_ok():
            return self.json(403, {"erro": "proibido"})
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path == "/api/versao":
            return self.json(200, {"ytdlp": yt_dlp.version.__version__, "deno": bool(DENO),
                                   "ffmpeg": bool(FFMPEG), "pasta": str(PASTA)})
        if u.path == "/api/yt/status":
            t = TAREFAS.get((q.get("id") or [""])[0])
            return self.json(200, publico(t)) if t else self.json(404, {"erro": "tarefa não encontrada"})
        if u.path == "/api/yt/arquivo":
            t = TAREFAS.get((q.get("id") or [""])[0])
            if not t or t.get("status") != "pronto":
                return self.json(404, {"erro": "arquivo não encontrado"})
            p = Path(t["caminho"])
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(p.stat().st_size))
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(p.name))
            self.end_headers()
            with open(p, "rb") as f:
                shutil.copyfileobj(f, self.wfile)
            return
        if u.path.startswith("/api/"):
            return self.json(404, {"erro": "não encontrado"})
        return super().do_GET()

    def do_POST(self):
        if not self.host_ok():
            return self.json(403, {"erro": "proibido"})
        d = self.corpo()
        if d is None:
            return self.json(400, {"erro": "pedido inválido"})
        p = urllib.parse.urlparse(self.path).path

        if p == "/api/yt/info":
            url = (d.get("url") or "").strip()
            if not link_valido(url):
                return self.json(400, {"erro": "Esse não é um link do YouTube."})
            try:
                with yt_dlp.YoutubeDL(opcoes_base()) as ydl:
                    i = ydl.extract_info(url, download=False)
                return self.json(200, {"id": i.get("id"), "title": i.get("title"), "uploader": i.get("uploader") or i.get("channel"),
                                       "duration": i.get("duration") or 0, "thumb": i.get("thumbnail") or "",
                                       "license": i.get("license") or ""})
            except Exception as e:
                return self.json(400, {"erro": erro_amigavel(e)})

        if p == "/api/yt/baixar":
            url = (d.get("url") or "").strip()
            modo = "audio" if d.get("modo") == "audio" else "video"
            if not link_valido(url):
                return self.json(400, {"erro": "Esse não é um link do YouTube."})
            tid = uuid.uuid4().hex[:12]
            with TRAVA:
                TAREFAS[tid] = {"id": tid, "status": "preparando", "pct": 0, "eta": 0, "velocidade": 0, "parte": "",
                                "modo": modo, "id_video": re.sub(r"[^\w-]", "", str(d.get("id_video") or ""))[:32],
                                "inicio": time.time(), "cancelar": threading.Event()}
            threading.Thread(target=baixar, args=(tid, url, modo), daemon=True).start()
            return self.json(200, {"id": tid})

        if p == "/api/yt/cancelar":
            t = TAREFAS.get(d.get("id") or "")
            if t:
                t["cancelar"].set()
            return self.json(200, {"ok": True})

        if p == "/api/abrir-pasta":
            t = TAREFAS.get(d.get("id") or "")
            alvo = Path(t["caminho"]) if t and t.get("caminho") else PASTA
            PASTA.mkdir(parents=True, exist_ok=True)
            try:
                sistema = platform.system()
                if sistema == "Windows":
                    subprocess.Popen(["explorer", "/select,", str(alvo)] if alvo.is_file() else ["explorer", str(alvo)])
                elif sistema == "Darwin":
                    subprocess.Popen(["open", "-R", str(alvo)] if alvo.is_file() else ["open", str(alvo)])
                else:
                    subprocess.Popen(["xdg-open", str(alvo.parent if alvo.is_file() else alvo)])
                return self.json(200, {"ok": True})
            except Exception:
                return self.json(500, {"erro": "Não consegui abrir a pasta: " + str(PASTA)})

        return self.json(404, {"erro": "não encontrado"})


def main():
    endereco = f"http://{HOST}:{PORTA}/"
    try:
        srv = ThreadingHTTPServer((HOST, PORTA), Handler)
    except OSError:
        print(f"A porta {PORTA} já está em uso. Talvez o Baixador já esteja aberto: {endereco}")
        if os.environ.get("SEM_NAVEGADOR") != "1":
            webbrowser.open(endereco)
        return
    print("=" * 56)
    print("  Baixador de GIFs — versão para computador")
    print(f"  Abra no navegador: {endereco}")
    print(f"  Arquivos do YouTube vão para: {PASTA}")
    print(f"  yt-dlp {yt_dlp.version.__version__} · Deno: {'ok' if DENO else 'NÃO encontrado'} · ffmpeg: {'ok' if FFMPEG else 'NÃO encontrado'}")
    print("  Para fechar, feche esta janela ou aperte Ctrl+C.")
    print("=" * 56)
    if os.environ.get("SEM_NAVEGADOR") != "1":
        threading.Timer(0.8, lambda: webbrowser.open(endereco)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nAté mais!")


if __name__ == "__main__":
    main()
