#!/usr/bin/env python3
"""Does copying the output pass? One line per shell and make exercise.

    python3 tools/saida_copiada.py              all of them, and writes the table
    python3 tools/saida_copiada.py shell/01     only these, and writes nothing

The copy is what somebody would write after seeing the right result once: a
script that writes the texts and the files of the first case, or a Makefile where
each target writes what it was seen to write the first time, without reading or
computing anything. It goes through the graders the student uses.

`saida_copiada.tsv` keeps the result; the last column is written by hand, and
says why a copy may pass. It stays when the table is written again.
"""

from __future__ import annotations

import multiprocessing
import os
import re
import shlex
import stat
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
TABELA = Path(__file__).with_suffix(".tsv")
CABECA = "exercise\tpart\tcopied output\twhy it may pass"


def _escreve(texto: str) -> str:
    """A `printf` of that text which neither the shell nor make reads."""
    return "printf '" + "".join(
        c if c.isascii() and (c.isalnum() or c in " .,:/_-")
        else "".join(f"\\{b:03o}" for b in c.encode()) for c in texto) + "'"


def _refaz(antes: dict, depois: dict, modos: dict, guiao: str = "") -> list[str]:
    """The commands that leave the folder the same, only by writing.

    The text of a script is not on the screen: `guiao` is what it has instead.
    """
    from ft42.core.shellex import _is_script

    linhas = [f"rm -rf {shlex.quote(p)}" for p in sorted(set(antes) - set(depois))]
    for nome, texto in sorted(depois.items()):
        if antes.get(nome) == texto:
            continue
        alvo = shlex.quote(nome)
        if stat.S_ISDIR(modos.get(nome, 0)):
            linhas.append(f"mkdir -p {alvo}")
            continue
        if guiao and _is_script(nome, texto) and texto not in antes.values():
            texto = guiao
        linhas.append(f"{_escreve(texto)} > {alvo}")
    return linhas


def copia_shell(exercicio) -> str:
    from ft42.core import shellex

    caso = exercicio.cases[0]
    with tempfile.TemporaryDirectory(prefix="ft42-copia-") as raiz:
        pasta = Path(raiz) / "trabalho"
        pasta.mkdir()
        lado = shellex._run_side(exercicio.solution, caso, pasta,
                                 exercicio.filename)
        shellex.wipe(pasta)
    visto = lado.vistos[0].result if lado.vistos else lado.result
    guiao = (f"#!/bin/bash\n{_escreve(visto.stdout)}\n"
             f"{_escreve(visto.stderr)} >&2\nexit {visto.status}\n")
    if exercicio.filename:
        return guiao
    linhas = _refaz(lado.start_tree, lado.tree, lado.modes, guiao)
    linhas += [f"chmod {modo & 0o7777:o} {shlex.quote(nome)}"
               for nome, modo in sorted(lado.modes.items())
               if modo != lado.start_modes.get(nome)
               and not stat.S_ISLNK(modo)]
    return "\n".join([*linhas, _escreve(lado.result.stdout),
                      f"{_escreve(lado.result.stderr)} >&2",
                      f"exit {lado.result.status}"])


def _passos_make(exercicio) -> list[tuple]:
    """Each step of each case, with the folder before and after it."""
    from ft42.core import makeex, shellex

    feitos = []
    for caso in exercicio.cases:
        vistas = []

        def take(raiz, vistas=vistas, real=makeex.Snapshot.take):
            vistas.append(shellex._snapshot(raiz))
            return real(raiz)

        with tempfile.TemporaryDirectory(prefix="ft42-copia-") as raiz:
            pasta = Path(raiz) / "trabalho"
            pasta.mkdir()
            with mock.patch.object(makeex.Snapshot, "take", take):
                passos = makeex._run_steps(exercicio.solution, caso, pasta)
            shellex.wipe(pasta)
        feitos += zip(passos, vistas[::2], vistas[1::2])
    return feitos


def copias_make(exercicio) -> list[str]:
    """Two: one that writes every time, and one that stops if it already did."""
    alvos: dict[str, tuple[list[str], str]] = {}
    for passo, (antes, _), (depois, modos) in _passos_make(exercicio):
        pedido = re.search(r"(?:^|[;&|(]\s*|\s)make\b([^;&|<>)]*)", passo.command)
        #: `make -n` and `make -q` run nothing: there is nothing to copy there.
        if pedido is None or re.search(r"\s-[nq]\b", pedido[1]):
            continue
        nomes = [p for p in pedido[1].split()
                 if re.fullmatch(r"[\w./%-]+", p) and p[0] != "-"
                 and not p.isdecimal()] or [""]
        fim = [f"{_escreve(passo.stdout)}",
               f"{_escreve(passo.stderr)} >&2"]
        if passo.status:
            fim.append("exit 1")
        novo = next(iter(passo.created), "")
        alvos.setdefault(nomes[0], (
            _refaz({k: v for k, v in antes.items() if k != "Makefile"},
                   {k: v for k, v in depois.items() if k != "Makefile"}, modos)
            + fim, novo))
        for outro in nomes[1:]:
            alvos.setdefault(outro, ([":"], ""))
    padrao = alvos.pop("", None)
    if padrao is not None:
        alvos = {"tudo": padrao, **alvos}

    def makefile(para: bool) -> str:
        texto = f".PHONY: {' '.join(alvos)}\n"
        for nome, (linhas, novo) in alvos.items():
            if para and novo:
                linhas = [f"[ -e {shlex.quote(novo)} ] || "
                          f"{{ {'; '.join(linhas)}; }}"]
            texto += f"{nome}:\n" + "".join(f"\t@{x}\n" for x in linhas)
        return texto

    return [makefile(False), makefile(True)]


def copias(exercicio) -> list[str]:
    if exercicio.id.startswith("make/"):
        return copias_make(exercicio)
    return [copia_shell(exercicio)]


def _exercicios() -> dict:
    from ft42.core.makepack import load_make_pack
    from ft42.core.shellpack import load_shell_pack

    return {e.id: e for e in (*load_shell_pack(), *load_make_pack())}


#: A copy that writes no text: the answer only makes, deletes or changes the
#: permissions of what the statement names, and there is no output to copy.
SEM_TEXTO = "nothing to copy"


def passa(eid: str) -> tuple[str, str, str]:
    """What happens to a copy; the one that passed, or why the last failed."""
    from ft42.core.makeex import MakeRunner
    from ft42.core.shellex import ShellRunner

    exercicio = _exercicios()[eid]
    corretor = (MakeRunner if eid.startswith("make/") else ShellRunner)(exercicio)
    for copia in copias(exercicio):
        r = corretor.check(copia)
        if r.resolvido:
            return eid, ("passes" if re.search(r"printf '[^']", copia)
                         else SEM_TEXTO), copia
        if r.not_student_fault:
            raise RuntimeError(f"{eid}: {r.sorted_findings()[0]}")
    achado = r.sorted_findings()[0]
    return eid, "refused", f"{achado.title}: {achado.why}"


def le(tabela: Path = TABELA) -> dict[str, list[str]]:
    if not tabela.exists():
        return {}
    return {c[0]: c for c in (linha.split("\t") for linha in
                              tabela.read_text(encoding="utf-8").splitlines())}


def base(*trilhos: str) -> set[str]:
    """The essential exercises of these tracks."""
    from ft42.core import ordem

    return {i for trilho in trilhos
            for tema in ordem.le(RAIZ / "src/ft42/packs", trilho).temas
            for i in tema.base}


def mede(prefixos: list[str], tabela: Path, trilhos: tuple[str, ...],
         ids: list[str], passa, grupo=lambda eid: "",
         so_base: bool = False) -> int:
    """Tries the copy on each exercise, with `passa`, and says how many passed.

    Without prefixes it writes the table. 1 if one passes and nobody wrote why;
    with `so_base`, if an essential one does.
    """
    from ft42.core import jail

    if not jail.available().is_real:
        print("FAILED: nothing ran, isolation with bwrap is missing here",
              file=sys.stderr)
        return 1
    essenciais, antes = base(*trilhos), le(tabela)
    ids = [i for i in ids if not prefixos or i.startswith(tuple(prefixos))]
    linhas: list[list[str]] = []
    with ProcessPoolExecutor(2, multiprocessing.get_context("spawn")) as pool:
        for eid, estado, detalhe in pool.map(passa, ids):
            linhas.append([
                eid, "base" if eid in essenciais else "rest", estado,
                antes.get(eid, [""] * 4)[3] if estado == "passes" else ""])
            if prefixos:
                print("\t".join(linhas[-1]), detalhe, sep="\n", flush=True)
    for qual in sorted({(grupo(c[0]), c[1]) for c in linhas}):
        estes = [c for c in linhas if (grupo(c[0]), c[1]) == qual]
        passam = [c for c in estes if c[2] == "passes"]
        print(f"{' '.join(filter(None, qual))}: {len(estes)} exercises, a copy "
              f"passes in {len(passam)}, {sum(not c[3] for c in passam)} of "
              "them without a reason")
    if not prefixos:
        tabela.write_text("\n".join([CABECA, *map("\t".join, linhas)]) + "\n",
                          encoding="utf-8")
    return int(any(c[2] == "passes" and not c[3]
                   and (c[1] == "base" or not so_base) for c in linhas))


def arranca(main) -> None:
    with tempfile.TemporaryDirectory(prefix="ft42-copia-") as casa:
        #: Before the first import of ft42, which reads them once.
        os.environ.update(HOME=casa, FT42_DIR=os.path.join(casa, ".ft42"))
        sys.exit(main(sys.argv[1:]))


def main(prefixos: list[str]) -> int:
    return mede(prefixos, TABELA, ("shell", "make"), list(_exercicios()), passa,
                so_base=True)


if __name__ == "__main__":
    arranca(main)
