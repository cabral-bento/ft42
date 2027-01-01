#!/usr/bin/env python3
"""The first minutes of a new student, run for real.

    python3 tools/conta_limpa.py                 the README's commands, and the wheel
    python3 tools/conta_limpa.py --python PATH   the same, with another Python
    python3 tools/conta_limpa.py --wheel FILE    the same, with this wheel, already built
    python3 tools/conta_limpa.py --caixa [3.10]  the Python that runs the exercises
    python3 tools/conta_limpa.py --volta v2.1.0  that version, this one, that one again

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

**Going back** (`--volta`). In an empty home, that version (out of this
repository's history) starts a progress, a language and an exercise; this one
opens them; and that one has to show the same as before, letter by letter. Then
each one writes, and the other has to count it: that one grades an answer, and
this one adds an attempt, and another of an exercise that one does not have, if
there is any.

Exits with 1, and the screen as it was, on the first thing that fails.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess as sp
import sys
import tarfile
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
        if not all(re.search(rf"^ +(• )?{n}  ", "\n".join(vt.linhas()), re.M)
                   for n in (1, 2, 3)) or not re.search(r" 0/[1-9]\d+ ", "\n".join(vt.linhas())):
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


def conta_limpa(python: Path | None, roda: Path | None) -> None:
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

        if roda is None:
            roda = constroi_o_wheel(origem, rodas)
        else:
            roda = Path(shutil.copy(roda, rodas))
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


#: What the older version is given: three solved, one tried, a solution seen,
#: a hint and a concept declared.
_FEITO = {
    "ft42": 1,
    "attempts": [
        {"exercise": e, "passed": passou, "seconds": 30.5,
         "at": 1766000000.0 + i, "detail": "", "origin": None, "help": None}
        for i, (e, passou) in enumerate((
            ("shell/001", 0), ("shell/001", 1), ("shell/002", 1),
            ("make/001", 1), ("python/001", 0)))],
    "revealed": [{"exercise": "python/001", "at": 1766000009.0,
                  "last_at": None}],
    "declared": [{"concept": "caminhos", "at": 1766000010.0}],
    "hints": [{"exercise": "python/001", "level": 1, "at": 1766000008.0}],
}
_CONTAS = {"solved": 3, "tried": 4, "attempts": 5}
_EXERCICIOS = ("import sys; sys.path.insert(0, sys.argv[1])\n"
               "from ft42.app import Context\n"
               "with Context() as c: print(*(e.id for e in c.exercises))")


def contas(visto: dict, ha: set[str]) -> dict[str, int]:
    """The numbers of the `progress` screen. Now it is one sentence,
    without how many were tried: that one comes from the export, among the
    exercises there are (`ha`)."""
    frase = re.search(r"You did (\d+) of the \d+ exercises, in (\d+) attempt",
                      visto["progress"])
    if frase is None:
        return {nome: int(n) for nome, n in re.findall(
            r"^ +(solved|tried|attempts) +(\d+)", visto["progress"], re.M)}
    tentados = {a["exercise"] for a in visto["export"]["attempts"]}
    return {"solved": int(frase[1]), "tried": len(tentados & ha),
            "attempts": int(frase[2])}


def volta(etiqueta: str) -> None:
    r = sp.run(["git", "archive", etiqueta], cwd=RAIZ, capture_output=True)
    if r.returncode:
        raise Falhou(f"{etiqueta} is not in this repository: git fetch origin "
                     f"tag {etiqueta}")
    with tempfile.TemporaryDirectory(prefix="ft42-volta-") as t:
        pasta = Path(t).resolve()
        antiga, casa = pasta / "antiga", pasta / "casa"
        antiga.mkdir()
        casa.mkdir()
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
            tar.extractall(antiga)
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("FT42_", "PYTHON"))}

        def ft42(raiz: Path, *args: str, codigo: int = 0) -> str:
            r = sp.run([sys.executable, str(raiz / "bin" / "ft42"),
                        "--no-color", *args], stdin=sp.DEVNULL,
                       capture_output=True, text=True,
                       env={**env, "HOME": str(casa)}, cwd=casa, timeout=60)
            if r.returncode != codigo or "Traceback" in r.stderr:
                raise Falhou(f"`ft42 {' '.join(args)}` in {raiz} ended with "
                             f"{r.returncode}:\n{r.stdout}{r.stderr}")
            return r.stdout

        def exercicios(raiz: Path) -> set[str]:
            return set(sp.run(
                [sys.executable, "-c", _EXERCICIOS, str(raiz / "src")],
                env={**env, "HOME": str(casa)}, check=True, text=True,
                stdout=sp.PIPE, timeout=60).stdout.split())

        def importa(raiz: Path, dados: dict) -> None:
            (pasta / "e.json").write_text(json.dumps(dados))
            ft42(raiz, "progress", "--import", str(pasta / "e.json"))

        def mostra(raiz: Path) -> dict:
            """All that says what this student has done."""
            visto = {c: ft42(raiz, *c.split()) for c in (
                "progress", "list", "next", "drill --status")}
            ft42(raiz, "progress", "--export", str(pasta / "s.json"))
            visto["export"] = json.loads((pasta / "s.json").read_text())
            visto["answer"] = resposta.read_text()
            return visto

        def confere(nome: str, visto: dict, esperadas: dict) -> None:
            tem = contas(visto, ha)
            print(f"  {nome:<20} {tem}", flush=True)
            if tem != esperadas:
                raise Falhou(f"{nome}: it had to be {esperadas}")

        importa(antiga, _FEITO)
        ft42(antiga, "language", "en")
        onde = re.search(r"^ +answer +(/.*)$", ft42(
            antiga, "drill", "--track", "make", "--status"), re.M)
        if not onde:
            raise Falhou(f"{etiqueta} does not say where the answer goes")
        resposta = Path(onde.group(1))
        resposta.write_text("# mine\n")

        ha = exercicios(RAIZ)
        print(f"the same home, in {etiqueta} and in this one")
        antes = mostra(antiga)
        confere(etiqueta, antes, _CONTAS)
        nova = mostra(RAIZ)
        confere("this one", nova, _CONTAS)
        depois = mostra(antiga)
        confere(f"{etiqueta} again", depois, _CONTAS)
        for que in antes:
            if antes[que] != depois[que]:
                raise Falhou(f"`{que}` changed in {etiqueta}:\n{antes[que]}\n"
                             f"and then:\n{depois[que]}")
        if nova["export"] != antes["export"]:
            raise Falhou("this one reads another progress in the same file")

        #: What is in the file is not a Makefile: 1 is a fail, and it counts.
        ft42(antiga, "drill", "--grade", codigo=1)
        com_a_dela = {**_CONTAS, "tried": 5, "attempts": 6}
        confere(f"{etiqueta} grades", mostra(antiga), com_a_dela)
        confere("this one", mostra(RAIZ), com_a_dela)

        novos = sorted(ha - exercicios(antiga))[:1]
        print("  only in this one:  " + (
            novos[0] if novos else "no exercise, so that part is skipped"))
        importa(RAIZ, {**_FEITO, "attempts": [
            {**_FEITO["attempts"][-1], "exercise": e, "passed": 1,
             "at": 1766000100.0, "origin": "training", "help": 0}
            for e in ("python/001", *novos)]})
        n = len(novos)
        com_as_duas = {"solved": 4 + n, "tried": 5 + n, "attempts": 7 + n}
        nova = mostra(RAIZ)
        confere("this one adds", nova, com_as_duas)
        confere(f"{etiqueta} again", mostra(antiga),
                {**com_as_duas, "solved": 4, "tried": 5})
        outra = mostra(RAIZ)
        confere("this one", outra, com_as_duas)
        if outra["export"] != nova["export"]:
            raise Falhou(f"{etiqueta} changed what this one wrote")
    print("ok")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--python", type=Path, metavar="PATH",
                   help="use this Python as the account's `python3`")
    p.add_argument("--wheel", type=Path, metavar="FILE",
                   help="install this wheel, instead of building one")
    p.add_argument("--volta", metavar="TAG",
                   help="the same progress in that version, this one, and back")
    p.add_argument("--caixa", nargs="?", const="", metavar="X.Y",
                   help="print the Python the exercises run on; require X.Y")
    args = p.parse_args()
    try:
        if args.caixa is not None:
            caixa(args.caixa)
        elif args.volta:
            volta(args.volta)
        else:
            conta_limpa(args.python and args.python.resolve(strict=True),
                        args.wheel and args.wheel.resolve(strict=True))
    except (Falhou, TimeoutError) as erro:
        print(f"FAILED: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
