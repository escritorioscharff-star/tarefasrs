"""Gera o instalador do Windows (Instalador-TarefasRS-X.Y.Z.exe) a partir do Linux.

Precisa de: python3, pip, makensis (nsis) e zstd.
Uso: python3 instalador/gera.py /pasta/de/trabalho
A versão vem de VERSAO, em tarefas_rs.py. O Python que vai dentro é o do conda-forge.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CANAL = "https://conda.anaconda.org/conda-forge/win-64/"
PYTHON = "3.13"
PACOTES = ["python", "bzip2", "libexpat", "libffi", "liblzma", "libmpdec", "libsqlite", "libzlib", "openssl", "vc14_runtime"]
RODAS = ["pywebview==6.2.1", "pythonnet==3.2.1", "clr_loader==0.3.1", "cffi==2.1.1", "pycparser", "bottle", "typing_extensions"]


def baixa(url: str, destino: Path) -> Path:
    if not destino.exists():
        subprocess.run(["curl", "-sSfL", "-o", str(destino), url], check=True)
    return destino


def escolhe(todos: dict) -> list:
    def melhor(nome, vale=lambda p: True):
        c = [([int(x) for x in re.findall(r"\d+", p["version"])], p["build_number"], k)
             for k, p in todos.items() if p["name"] == nome and k.endswith(".conda") and vale(p)]
        return max(c)[2]
    py = melhor("python", lambda p: p["version"].startswith(PYTHON + ".") and "cp3" in p["build"]
                and not p["build"].endswith("t") and not re.search("[a-z]", p["version"]))
    ffi = next(d.split(">=")[1].split(",")[0] for d in todos[py]["depends"] if d.startswith("libffi"))
    serie = ".".join(ffi.split(".")[:2]) + "."
    regra = {"openssl": lambda p: p["version"].startswith("3."), "libffi": lambda p: p["version"].startswith(serie)}
    return [py] + [melhor(n, regra.get(n, lambda p: True)) for n in PACOTES[1:]]


def prepara_python(trab: Path) -> None:
    indice = json.loads(baixa(CANAL + "current_repodata.json", trab / "indice.json").read_text())
    todos = {**indice["packages"], **indice["packages.conda"]}
    for arq in escolhe(todos):
        p = baixa(CANAL + arq, trab / arq)
        if hashlib.sha256(p.read_bytes()).hexdigest() != todos[arq]["sha256"]:
            raise SystemExit(f"{arq} veio diferente do esperado")
        with zipfile.ZipFile(p) as z:
            for prefixo, destino in (("pkg-", trab / "py"), ("info-", trab / "lic" / todos[arq]["name"])):
                destino.mkdir(parents=True, exist_ok=True)
                nome = next(n for n in z.namelist() if n.startswith(prefixo))
                z.extract(nome, trab)
                subprocess.run(["tar", "--zstd", "-xf", str(trab / nome), "-C", str(destino)], check=True)
    pip = [sys.executable, "-m", "pip"]
    subprocess.run(pip + ["wheel", "-q", "--no-deps", "-w", str(trab / "rodas"), "proxy_tools==0.1.0"], check=True)
    subprocess.run(pip + ["download", "-q", "--only-binary=:all:", "--no-deps", "--platform", "win_amd64", "--python-version",
                          PYTHON.replace(".", ""), "--implementation", "cp", "-d", str(trab / "rodas"), *RODAS], check=True)


def monta(trab: Path) -> None:
    pacote = trab / "pacote"
    pacote.mkdir()
    for f in ("tarefas_rs.py", "icone.ico"):
        shutil.copy(RAIZ / f, pacote / f)
    shutil.copytree(RAIZ / "web", pacote / "web")
    py, destino = trab / "py", pacote / "python"
    (destino / "DLLs").mkdir(parents=True)
    for f in [*py.iterdir(), *(py / "Library" / "bin").glob("*.dll")]:
        if f.suffix in (".dll", ".exe", ".txt") and f.name not in ("vcamp140.dll", "concrt140.dll"):
            shutil.copy(f, destino / f.name)
    for f in (py / "DLLs").iterdir():
        if f.suffix in (".pyd", ".dll") and "tkinter" not in f.name and "test" not in f.name:
            shutil.copy(f, destino / "DLLs" / f.name)
    fora = {"test", "idlelib", "tkinter", "ensurepip", "turtledemo", "venv", "pydoc_data", "site-packages", "__pycache__"}
    shutil.copytree(py / "Lib", destino / "Lib", ignore=lambda d, nomes: [n for n in nomes if n in fora])
    for roda in (trab / "rodas").glob("*.whl"):
        with zipfile.ZipFile(roda) as z:
            z.extractall(destino / "Lib" / "site-packages", [n for n in z.namelist() if not n.endswith(".jar")])
    for d in (trab / "lic").iterdir():
        if (d / "info" / "licenses").is_dir():
            shutil.copytree(d / "info" / "licenses", destino / "licencas" / d.name)
    for f in ("instalador.nsi", "lateral.bmp"):
        shutil.copy(RAIZ / "instalador" / f, trab / f)


def main() -> None:
    trab = Path(sys.argv[1]).resolve()
    if trab.exists():
        raise SystemExit("Use uma pasta que ainda não existe.")
    trab.mkdir(parents=True)
    versao = re.search(r'^VERSAO = "(\d+\.\d+\.\d+)"', (RAIZ / "tarefas_rs.py").read_text(encoding="utf-8"), re.M)[1]
    prepara_python(trab)
    monta(trab)
    subprocess.run(["makensis", "-V2", f"-DVERSAO={versao}", "instalador.nsi"], cwd=trab, check=True)
    print(trab / f"Instalador-TarefasRS-{versao}.exe")


if __name__ == "__main__":
    main()
