#!/usr/bin/env python3
"""The first minutes of a new student, run for real.

    python3 tools/conta_limpa.py                 the README's commands, and the wheel
    python3 tools/conta_limpa.py --python PATH   the same, with another Python
    python3 tools/conta_limpa.py --caixa [3.10]  the Python that runs the exercises

**The account.** It reads the commands from the README's Installation section
and types them, in order, on a 24x80 terminal: an empty home, no `sudo`, no
network. They have to reach the language choice and the menu. Then it builds the
wheel and installs it in another empty home, also without network: if ft42 asked
for a package, it would stop there. What gets cloned is what is in this folder,
committed or not, without what `.gitignore` leaves out.

With `bwrap` the account is closed by the kernel. Without it (or where it cannot
isolate), the home is still empty and `sudo` still refused, but there is network:
the first line says which of the two it was.

**The box** (`--caixa`). The exercises run with the system's `python3`, not with
the one that runs ft42. It runs one through the real grader and prints the
version. With a version, that one is required, and so is real isolation.

Exits with 1, and the screen as it was, on the first thing that fails.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "tests"), str(RAIZ / "src")]

from terminal24 import PROMPT, Sessao  # noqa: E402

LINGUAS = ("português", "English", "français")


class Falhou(Exception):
    """Something a new student would trip on."""


def comandos_do_readme() -> list[str]:
    """The lines of the `bash` blocks under `## Installation`, as they are."""
    texto = (RAIZ / "README.md").read_text(encoding="utf-8")
    seccao = re.search(r"^## Installation\n(.*?)^## ", texto, re.S | re.M)
    blocos = re.findall(r"^```bash\n(.*?)^```", seccao.group(1) if seccao
                        else "", re.S | re.M)
    comandos = [linha for b in blocos for linha in b.splitlines()
                if linha.split("#")[0].strip()]
    if not any(c.startswith("git clone ") for c in comandos):
        raise Falhou("no `git clone` in a bash block of the README's "
                     "Installation section")
    return comandos


def copia_do_repositorio(destino: Path) -> None:
    """This folder as a repository with one commit, to be cloned."""
    lista = sp.run(["git", "ls-files", "-z", "-co", "--exclude-standard"],
                   cwd=RAIZ, check=True, capture_output=True).stdout
    for nome in filter(None, lista.decode().split("\0")):
        if not os.path.lexists(RAIZ / nome):
            continue  # deleted here and not yet committed
        (destino / nome).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(RAIZ / nome, destino / nome, follow_symlinks=False)
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_CONFIG_NOSYSTEM": "1"}
    for args in (["init", "-q", "-b", "main"], ["add", "-A", "-f"],
                 ["-c", "user.name=x", "-c", "user.email=x@localhost",
                  "commit", "-q", "-m", "x"]):
        sp.run(["git", *args], cwd=destino, env=env, check=True)


class Conta:
    """An account with an empty home, and a shell open in it."""

    def __init__(self, pasta: Path, nome: str, url: str, origem: Path,
                 python: Path | None, le: tuple[Path, ...] = ()) -> None:
        self.primeira_vez: list[str] = []
        casa, atalhos = pasta / nome, pasta / f"{nome}-bin"
        casa.mkdir()
        atalhos.mkdir()
        if python is not None:
            (atalhos / "python3").symlink_to(python)
            le += (python.parent.parent,)
        prefixo = self._isola(casa, (*le, atalhos))
        self.isolada = bool(prefixo)
        if not self.isolada:
            (atalhos / "sudo").write_text("#!/bin/sh\nexit 1\n")
            (atalhos / "sudo").chmod(0o755)
        env = {
            "HOME": str(casa), "PATH": f"{atalhos}:/usr/bin:/bin",
            "TERM": "xterm-256color", "LANG": "C.UTF-8", "PS1": "$ ",
            #: The README's address, served from this folder.
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": f"url.file://{origem}.insteadOf",
            "GIT_CONFIG_VALUE_0": url,
        }
        self.s = Sessao(*prefixo, "bash", "--norc", "-i", env=env, cwd=casa)
        self.s.le(self._na_shell)

    @staticmethod
    def _isola(casa: Path, le: tuple[Path, ...]) -> list[str]:
        bwrap = shutil.which("bwrap")
        if bwrap is None:
            return []
        cmd = [bwrap]
        for nome in ("/usr", "/etc", "/bin", "/sbin", "/lib", "/lib64"):
            if os.path.islink(nome):
                cmd += ["--symlink", os.readlink(nome), nome]
            elif os.path.isdir(nome):
                cmd += ["--ro-bind", nome, nome]
        cmd += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
        for p in le:
            cmd += ["--ro-bind", str(p), str(p)]
        cmd += ["--bind", str(casa), str(casa), "--chdir", str(casa),
                "--unshare-all", "--die-with-parent"]
        serve = sp.run([*cmd, "true"], capture_output=True).returncode == 0
        return cmd if serve else []

    @staticmethod
    def _na_shell(vt) -> bool:
        return vt.linha_do_cursor() == "$"

    def escreve(self, comando: str) -> str:
        """Types a command, walks through ft42 if it opens, and returns what
        was written. It has to end well."""
        antes = len(self.s.bruto)
        self.s.linha(comando, limite=60, pronto=lambda vt: (
            self._na_shell(vt) or vt.linha_do_cursor() == PROMPT))
        passou = "ok"
        if not self._na_shell(self.s.vt):
            passou = self._ate_ao_menu()
        saida = self.s.bruto[antes:]
        self.s.linha('echo "[$?]"', pronto=self._na_shell)
        codigo = int(self.s.vt.linhas()[self.s.vt.y - 1].strip("[]"))
        #: `doctor` ends with 1 when a recommended tool is missing, and says
        #: which: in a clean account that is the right answer.
        aceites = (0, 1) if comando.split("#")[0].split()[-1] == "doctor" \
            else (0,)
        if codigo not in aceites or "Traceback" in saida:
            raise Falhou(f"`{comando}` ended with {codigo}:\n"
                         + "\n".join(filter(None, self.s.vt.linhas())))
        print(f"  $ {comando.split('  #')[0]:<56} {passou}", flush=True)
        return saida

    def _ate_ao_menu(self) -> str:
        """ft42 is open: language, menu, `q`."""
        vt, passos = self.s.vt, []
        if all(vt.onde(nome) for nome in LINGUAS):
            passos.append("language")
            self.s.linha("2")
        #: The options are numbered and the tracks say how many exercises they
        #: have: with the content missing there would be none.
        if not all(vt.onde(f"• {n} ") for n in (1, 2, 3)) \
                or not re.search(r" 0/[1-9]\d+ ", "\n".join(vt.linhas())):
            raise Falhou("this is not the menu:\n" + "\n".join(vt.linhas()))
        passos.append("menu")
        self.primeira_vez = self.primeira_vez or passos
        self.s.linha("q", pronto=self._na_shell)
        return " → ".join([*passos, "q"])

    def exige_a_primeira_vez(self) -> None:
        """The first time ft42 opened here, it asked for the language."""
        if self.primeira_vez != ["language", "menu"]:
            raise Falhou("ft42 had to open on the language choice and then on "
                         f"the menu; it was: {self.primeira_vez}")


def constroi_o_wheel(origem: Path, destino: Path) -> Path:
    """Offline when the `setuptools` that is here is recent enough."""
    try:
        import setuptools
        serve = int(setuptools.__version__.split(".")[0]) >= 77
    except ImportError:
        serve = False
    r = sp.run([sys.executable, "-m", "pip", "wheel", str(origem), "--no-deps",
                "-w", str(destino),
                *(["--no-index", "--no-build-isolation"] if serve else [])],
               cwd=destino, capture_output=True, text=True)
    if r.returncode:
        raise Falhou("the wheel was not built:\n" + (r.stdout + r.stderr)[-3000:])
    roda, = destino.glob("ft42-*.whl")
    return roda


def conta_limpa(python: Path | None) -> None:
    comandos = comandos_do_readme()
    url = next(c for c in comandos if c.startswith("git clone ")).split()[2]
    with tempfile.TemporaryDirectory(prefix="ft42-conta-") as t:
        pasta = Path(t).resolve()
        origem, rodas = pasta / "origem", pasta / "rodas"
        origem.mkdir()
        rodas.mkdir()
        copia_do_repositorio(origem)

        conta = Conta(pasta, "aluno", url, origem, python, (origem,))
        with conta.s as s:
            print("empty home, no sudo, "
                  + ("no network (bwrap)" if conta.isolada else
                     "WITH network: bwrap is missing or cannot isolate here"))
            s.linha("sudo -n true || echo refused", pronto=conta._na_shell)
            if "refused" not in s.vt.linhas():
                raise Falhou("`sudo` works in this account")
            versao = conta.escreve("python3 --version")
            print("  " + re.search(r"Python [\d.]+\S*", versao).group())
            print("the README, in order")
            for comando in comandos:
                saida = conta.escreve(comando)
                #: The installer says which line to add to the shell's file. Do
                #: as it says, and «open a new terminal».
                linha = re.search(r"^  bash +(echo .*?)\r?$", saida, re.M)
                if linha:
                    conta.escreve(linha.group(1))
                    conta.escreve(". ~/.bashrc")
            conta.exige_a_primeira_vez()

        roda = constroi_o_wheel(origem, rodas)
        conta = Conta(pasta, "outro", url, origem, python, (rodas,))
        with conta.s:
            print("the wheel, in another empty home")
            for comando in ("python3 -m venv v", f"v/bin/pip install {roda}",
                            "v/bin/ft42"):
                conta.escreve(comando)
            conta.exige_a_primeira_vez()
    print("ok")


def caixa(versao: str) -> None:
    """Runs one program the way the grader runs an exercise's answer."""
    from ft42.core import jail
    from ft42.core.pyex import PyCase, PyRunner, load_py_pack

    with tempfile.TemporaryDirectory(prefix="ft42-caixa-") as t:
        r = PyRunner(load_py_pack()[0])._run(
            "import sys\nprint(sys.version.split()[0], sys.executable)\n",
            PyCase(), Path(t))
    if r is None or r.status:
        raise Falhou(f"the program did not run: {r}")
    real = jail.available().is_real
    print(f"ft42 runs on Python {sys.version.split()[0]}, {sys.executable}")
    print(f"the exercises run on Python {r.stdout.strip()}, "
          + ("inside the box (bwrap)" if real else "WITHOUT a box"))
    if versao and not real:
        raise Falhou("bwrap is missing or cannot isolate here")
    if versao and r.stdout.split(".")[:2] != versao.split(".")[:2]:
        raise Falhou(f"it had to be Python {versao}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--python", type=Path, metavar="PATH",
                   help="use this Python as the account's `python3`")
    p.add_argument("--caixa", nargs="?", const="", metavar="X.Y",
                   help="print the Python the exercises run on; require X.Y")
    args = p.parse_args()
    try:
        if args.caixa is not None:
            caixa(args.caixa)
        else:
            conta_limpa(args.python and args.python.resolve(strict=True))
    except (Falhou, TimeoutError) as erro:
        print(f"FAILED: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
