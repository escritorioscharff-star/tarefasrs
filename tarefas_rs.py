# -*- coding: utf-8 -*-
"""
Tarefas RS - painel de tarefas da Ricardo Scharff Assessoria Contábil.

Para abrir:  python tarefas_rs.py

As tarefas ficam só neste computador, em um banco SQLite:
  Windows: %APPDATA%\\TarefasRS\\tarefas.db
O diário de bordo (PDF) é salvo em Documentos\\Diário de Bordo.

Funciona só com o Python. Com o pacote pywebview instalado, abre em janela
própria; sem ele, abre em uma janela do Edge ou do Chrome.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from contextlib import closing
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

NOME = "Tarefas RS"
VERSAO = "1.0.3"
REPOSITORIO = "escritorioscharff-star/tarefasrs"
API_VERSOES = f"https://api.github.com/repos/{REPOSITORIO}/releases/latest"
ENDERECO_BAIXAR = f"https://github.com/{REPOSITORIO}/releases/download/"
BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
WEB = BASE / "web"
CHAVE = secrets.token_urlsafe(24)          # só a janela deste programa conhece
LIMITE = 40 * 1024 * 1024                  # tamanho máximo de um envio
TIPOS = {".html": "text/html", ".css": "text/css", ".js": "text/javascript",
         ".svg": "image/svg+xml", ".png": "image/png"}
CAMINHO = re.compile(r"(tarefas|config)/[A-Za-z0-9_-]{1,80}")
trava = threading.Lock()
ultimo_sinal = time.monotonic()
navegador = None                           # processo do Edge/Chrome, quando é ele que abre a tela


# ---------------------------------------------------------------- pastas
def pasta_dados() -> Path:
    if os.environ.get("TAREFAS_RS_DADOS"):
        p = Path(os.environ["TAREFAS_RS_DADOS"])
    elif os.name == "nt":
        p = Path(os.environ.get("APPDATA", Path.home())) / "TarefasRS"
    else:
        p = Path.home() / ".tarefas_rs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def pasta_pdf() -> Path:
    docs = Path.home() / "Documents"
    if os.name == "nt":                    # respeita Documentos no OneDrive
        try:
            import winreg
            chave = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, chave) as k:
                docs = Path(os.path.expandvars(winreg.QueryValueEx(k, "Personal")[0]))
        except OSError:
            pass
    if os.environ.get("TAREFAS_RS_DADOS"):
        docs = pasta_dados()
    p = docs / "Diário de Bordo"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ---------------------------------------------------------------- banco
def banco() -> sqlite3.Connection:
    return sqlite3.connect(pasta_dados() / "tarefas.db", timeout=10)


def prepara_banco() -> None:
    arquivo = pasta_dados() / "tarefas.db"
    if arquivo.exists():                         # uma cópia de segurança por dia, guarda 15
        copias = pasta_dados() / "copias"
        copias.mkdir(exist_ok=True)
        destino = copias / f"tarefas-{date.today():%Y-%m-%d}.db"
        if not destino.exists():
            with closing(banco()) as origem, closing(sqlite3.connect(destino)) as c:
                origem.backup(c)
        for velha in sorted(copias.glob("tarefas-*.db"))[:-15]:
            velha.unlink(missing_ok=True)
    with closing(banco()) as con, con:
        con.execute("CREATE TABLE IF NOT EXISTS documentos (caminho TEXT PRIMARY KEY, dados TEXT NOT NULL)")


def le_tudo() -> dict:
    with closing(banco()) as con:
        return {c: json.loads(d) for c, d in con.execute("SELECT caminho, dados FROM documentos ORDER BY caminho")}


def grava(caminho: str, dados) -> None:
    with trava, closing(banco()) as con, con:
        if dados is None:
            con.execute("DELETE FROM documentos WHERE caminho = ?", (caminho,))
        else:
            con.execute("INSERT INTO documentos VALUES (?, ?) ON CONFLICT(caminho) DO UPDATE SET dados = excluded.dados",
                        (caminho, json.dumps(dados, ensure_ascii=False)))


def salva_pdf(nome: str, conteudo: bytes) -> Path:
    if not conteudo.startswith(b"%PDF"):
        raise ValueError("arquivo não é PDF")
    nome = re.sub(r"[^A-Za-z0-9._-]", "-", nome)
    nome = nome if nome.lower().endswith(".pdf") else nome + ".pdf"
    destino = pasta_pdf() / nome
    try:
        destino.write_bytes(conteudo)
    except PermissionError:                # o PDF do dia está aberto em outro programa
        destino = destino.with_name(f"{destino.stem}-{time.strftime('%H%M%S')}.pdf")
        destino.write_bytes(conteudo)
    return destino


def abre_arquivo(p: Path) -> None:
    if os.environ.get("TAREFAS_RS_DADOS"):
        return
    try:
        if os.name == "nt":
            os.startfile(p)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(p)])
    except OSError:
        pass                               # o PDF já foi salvo; só não abriu sozinho


# ---------------------------------------------------------------- atualização pelo GitHub
def numeros(versao: str) -> tuple:
    return tuple(int(n) for n in re.findall(r"\d+", versao)[:3])


def instalado() -> bool:
    """Só o programa instalado pelo instalador se atualiza sozinho."""
    return os.name == "nt" and (BASE / "Desinstalar.exe").exists()


def busca_versao():
    """Devolve os dados da versão nova, ou None se já está na mais recente."""
    pedido = urllib.request.Request(API_VERSOES, headers={"User-Agent": "TarefasRS", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(pedido, timeout=10) as r:
        v = json.load(r)
    if numeros(v["tag_name"]) <= numeros(VERSAO):
        return None
    for a in v["assets"]:
        soma = a.get("digest") or ""
        if a["name"].endswith(".exe") and a["browser_download_url"].startswith(ENDERECO_BAIXAR) and soma.startswith("sha256:"):
            return {"versao": v["tag_name"].lstrip("v"), "endereco": a["browser_download_url"], "sha256": soma[7:]}
    return None


def tentou_hoje(versao: str) -> bool:
    """Evita ficar reinstalando sem parar se uma atualização falhar."""
    try:
        t = json.loads((pasta_dados() / "atualizacao.json").read_text(encoding="utf-8"))
        return t == {"versao": versao, "dia": date.today().isoformat()}
    except (OSError, ValueError):
        return False


def anota_tentativa(versao: str) -> None:
    (pasta_dados() / "atualizacao.json").write_text(
        json.dumps({"versao": versao, "dia": date.today().isoformat()}), encoding="utf-8")


def baixa_versao(nova: dict) -> Path:
    """Baixa o instalador e só aceita se o conteúdo for idêntico ao publicado."""
    destino = Path(tempfile.mkdtemp(prefix="TarefasRS-")) / "Instalador-TarefasRS.exe"
    soma = hashlib.sha256()
    with urllib.request.urlopen(nova["endereco"], timeout=60) as r, open(destino, "wb") as f:
        while bloco := r.read(1 << 16):
            soma.update(bloco)
            f.write(bloco)
    if soma.hexdigest() != nova["sha256"]:
        destino.unlink()
        raise ValueError("o arquivo baixado não confere")
    return destino


def instala_e_fecha(instalador: Path) -> None:
    subprocess.Popen([str(instalador), "/S", "/ATUALIZA"], cwd=str(instalador.parent))

    def fecha():
        time.sleep(1)
        if navegador:
            navegador.terminate()
        os._exit(0)                        # o instalador espera fechar, troca os arquivos e reabre
    threading.Thread(target=fecha, daemon=True).start()


# ---------------------------------------------------------------- servidor interno
class Pedido(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responde(self, codigo, corpo=b"", tipo="application/json"):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + "; charset=utf-8" if tipo.startswith("text") else tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(corpo)

    def permitido(self, api):
        global ultimo_sinal
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return False
        if not api:
            return True
        if not secrets.compare_digest(self.headers.get("X-Chave", "").encode(), CHAVE.encode()):
            return False
        ultimo_sinal = time.monotonic()
        return True

    def do_GET(self):
        rota = self.path.split("?")[0]
        if not self.permitido(rota.startswith("/api/")):
            return self.responde(403)
        if rota == "/api/dados":
            return self.responde(200, json.dumps(le_tudo(), ensure_ascii=False).encode())
        if rota == "/api/versao":
            nova = None
            try:
                nova = busca_versao() if instalado() else None
            except (OSError, ValueError, KeyError, TypeError):
                pass                       # sem internet: continua com a versão atual
            return self.responde(200, json.dumps({
                "atual": VERSAO, "nova": nova and nova["versao"],
                "sozinho": bool(nova) and not tentou_hoje(nova["versao"])}).encode())
        arquivo = WEB / ("index.html" if rota == "/" else rota.lstrip("/"))
        if arquivo.parent != WEB or not arquivo.is_file():
            return self.responde(404)
        corpo = arquivo.read_bytes()
        if arquivo.name == "index.html":
            corpo = corpo.replace(b"__CHAVE__", CHAVE.encode())
        self.responde(200, corpo, TIPOS.get(arquivo.suffix, "application/octet-stream"))

    def do_POST(self):
        tamanho = int(self.headers.get("Content-Length") or 0)
        if not self.permitido(True) or not 0 < tamanho <= LIMITE:
            return self.responde(403)
        try:
            corpo = json.loads(self.rfile.read(tamanho))
            if self.path == "/api/grava":
                caminho, dados = corpo["caminho"], corpo["dados"]
                if not CAMINHO.fullmatch(caminho) or not (dados is None or isinstance(dados, dict)):
                    return self.responde(400)
                grava(caminho, dados)
                return self.responde(200, b"{}")
            if self.path == "/api/pdf":
                p = salva_pdf(str(corpo["nome"]), base64.b64decode(corpo["conteudo"]))
                abre_arquivo(p)
                return self.responde(200, json.dumps({"status": "saved"}).encode())
            if self.path == "/api/atualiza":
                nova = busca_versao() if instalado() else None
                if not nova:
                    return self.responde(400)
                anota_tentativa(nova["versao"])
                instalador = baixa_versao(nova)
                self.responde(200, b"{}")
                return instala_e_fecha(instalador)
            self.responde(404)
        except (ValueError, KeyError, TypeError):
            self.responde(400)
        except (OSError, sqlite3.Error):
            self.responde(500)


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass                               # janela fechada no meio de um pedido


# ---------------------------------------------------------------- janela
def navegador_em_janela():
    """Edge ou Chrome, para abrir como janela de programa."""
    if os.name == "nt":
        raizes = [os.environ.get(v) for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        for resto in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            for raiz in filter(None, raizes):
                if (Path(raiz) / resto).exists():
                    return str(Path(raiz) / resto)
    return shutil.which("microsoft-edge") or shutil.which("google-chrome") or shutil.which("chromium")


def abre_janela(url: str) -> None:
    global navegador
    try:
        import webview
        webview.create_window(NOME, url, width=1440, height=900, min_size=(420, 600),
                              background_color="#17100C", text_select=True)
        webview.start(icon=str(BASE / "icone.ico"))
        return
    except Exception:                      # sem pywebview (ou sem WebView2): usa o navegador
        pass
    exe = navegador_em_janela()
    if exe:
        inicio = time.monotonic()
        navegador = subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={pasta_dados() / 'janela'}",
                                      "--no-first-run", "--window-size=1440,900"])
        navegador.wait()
        if time.monotonic() - inicio > 5:
            return
    else:
        webbrowser.open(url)
    while time.monotonic() - ultimo_sinal < 300:   # encerra 5 min depois de fechar a aba
        time.sleep(5)


def identidade_windows() -> None:
    """Faz a barra de tarefas mostrar o logo, e não o ícone do Python."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RicardoScharff.TarefasRS")


def main() -> None:
    identidade_windows()
    prepara_banco()
    servidor = Servidor(("127.0.0.1", 0), Pedido)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{servidor.server_port}/"
    if "--so-servidor" in sys.argv:        # para testes
        print(url, flush=True)
        threading.Event().wait()
    abre_janela(url)
    servidor.shutdown()


if __name__ == "__main__":
    main()
