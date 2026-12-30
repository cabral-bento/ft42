#!/usr/bin/env python3
"""Every reference solution passes its own exercise, every time.

    python3 tools/prova_referencias.py                      all of them, 3 rounds
    python3 tools/prova_referencias.py --voltas 10 --em-paralelo 4
    python3 tools/prova_referencias.py exame/041 make       only the ids that start so

A reference that fails is a right answer refused. The dangerous ones fail only
sometimes, with the machine busy: that is why there are several rounds, with
several gradings at once, through the same graders the student uses.

Nothing counts as passed without having run. Without a compiler, the sanitizer
or the isolation it does not even start. And because the grader compares the
reference with itself, one that stops halfway (a command that does not exist
here, a Python exception) would give the same twice and pass: here it does not.
What this cannot see is a reference that runs well and gives a wrong answer.

It runs with the system's Python, installs nothing, and keeps ft42's files in a
temporary home. Exits with 1 when something failed, and says which reference, in
which rounds and why.
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import re
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

#: How many there are. Written here, and not counted, because a pack that is
#: missing would lower the count and nobody would notice. It changes with the
#: content.
TOTAL = 864

#: What a reference writes when it is the machine, or the reference, that is
#: broken. No reference writes any of this on purpose.
_NAO_CORREU = re.compile(
    r"command not found|: not found$|Error 12[67]\b|syntax error"
    r'|^  File ".*", line \d+', re.M)

_ctx = None


class Falhou(Exception):
    """There is no proof: some references did not run."""


def _abre():
    from ft42 import app

    return app.Context(Path(os.environ["FT42_DIR"]) / f"{os.getpid()}.db",
                       lang="en")


def _prepara() -> None:
    global _ctx
    _ctx = _abre()


def _corrige(eid: str) -> tuple[bool, str]:
    """Grades a reference: whether it ran to the end, and what went wrong
    (empty: it passed)."""
    from ft42.core import corretor, runner, varios

    correu, real = [], runner.run

    def run(*args, **como):
        correu.append(real(*args, **como))
        return correu[-1]

    exercicio = _ctx.by_id[eid]
    with mock.patch.object(runner, "run", run):
        relatorio = corretor.corrige(_ctx.runner_for(exercicio),
                                     varios.referencia(exercicio), eid)
    if not relatorio.resolvido:
        partes = [p for f in relatorio.sorted_findings()[:1]
                  for p in (f.title, f.why, f.evidence)]
        #: What is not the student's fault is a reference that did not compile,
        #: did not start or crashed.
        return (not relatorio.not_student_fault,
                "\n".join(filter(None, partes)) or "not solved, and no reason")
    if not relatorio.total_cases:
        return False, "no case ran"
    for r in correu:
        if r.status in (126, 127) or _NAO_CORREU.search(r.stderr):
            return False, ("the grader accepts it, but the reference itself "
                           f"does not run (status {r.status}):\n"
                           + r.stderr.strip()[-600:])
    return True, ""


def _exige_o_ambiente() -> None:
    from ft42.core import jail, runner

    falta = [f"`{t}`" for t in ("cc", "make") if not runner.tool_available(t)]
    if not falta and not runner.sanitizer_works():
        falta.append("the sanitizer (-fsanitize=address)")
    if not jail.available().is_real:
        falta.append("isolation with bwrap")
    if falta:
        raise Falhou("0 references ran. Missing here: " + ", ".join(falta))


def _onde() -> str:
    """The packs that are not valid TOML: the reader's error has the line, but
    not the file."""
    from ft42.core.toml import tomllib

    maus = []
    for pack in sorted((RAIZ / "src/ft42/packs").rglob("*.toml")):
        try:
            tomllib.loads(pack.read_text(encoding="utf-8"))
        except ValueError:
            maus.append(f"\n    {pack.relative_to(RAIZ)}")
    return "".join(maus)


def _escolhe(prefixos: list[str]) -> list[str]:
    try:
        ctx = _abre()
    except Exception as erro:  # noqa: BLE001
        raise Falhou("0 references ran. The packs do not load: "
                     f"{type(erro).__name__}: {erro}{_onde()}") from erro
    ids = list(ctx.by_id)
    if len(set(ids)) != TOTAL:
        raise Falhou(f"0 references ran. The packs have {len(set(ids))} "
                     f"exercises and there should be {TOTAL}. If the content "
                     f"changed on purpose, change TOTAL in {Path(__file__).name}")
    escolhidos = [i for i in ids
                  if not prefixos or i.startswith(tuple(prefixos))]
    for p in prefixos:
        if not any(i.startswith(p) for i in ids):
            raise Falhou(f"no exercise starts with {p!r}")
    return escolhidos


def prova(prefixos: list[str], voltas: int, em_paralelo: int) -> int:
    _exige_o_ambiente()
    ids = _escolhe(prefixos)
    print(f"{len(ids)} of {TOTAL} references, {voltas} round(s), "
          f"{em_paralelo} at a time, Python {sys.version.split()[0]}",
          flush=True)
    falhas: dict[str, list[tuple[int, str]]] = {}
    with ProcessPoolExecutor(
            em_paralelo, multiprocessing.get_context("spawn"),
            _prepara) as pool:
        for volta in range(1, voltas + 1):
            inicio, correram, passaram = time.monotonic(), 0, 0
            try:
                futuros = {pool.submit(_corrige, eid): eid for eid in ids}
                for futuro in as_completed(futuros):
                    try:
                        correu, motivo = futuro.result()
                    except BrokenProcessPool:
                        raise
                    except Exception as erro:  # noqa: BLE001
                        correu, motivo = False, (
                            f"the grader stopped: {type(erro).__name__}: "
                            f"{erro}")
                    correram += correu
                    if motivo:
                        falhas.setdefault(futuros[futuro], []).append(
                            (volta, motivo))
                    else:
                        passaram += 1
            except BrokenProcessPool as erro:
                raise Falhou(f"a grading process died in round {volta}, after "
                             f"{passaram} had passed: {erro}") from erro
            print(f"round {volta}: {correram} of {len(ids)} ran to the end, "
                  f"{passaram} passed, "
                  f"{time.monotonic() - inicio:.0f} s", flush=True)
    for eid, vezes in sorted(falhas.items()):
        quais = ", ".join(str(v) for v, _ in vezes)
        print(f"\nFAILED {eid}: round(s) {quais} of {voltas}")
        for linha in vezes[0][1].splitlines()[:20]:
            print(f"    {linha}")
    if falhas:
        print(f"\n{len(falhas)} of {len(ids)} references failed. To repeat:\n"
              f"    python3 tools/prova_referencias.py --voltas 10 "
              + " ".join(sorted(falhas)[:5]))
    else:
        print(f"ok: {len(ids)} references passed {voltas} time(s) in a row")
    return 1 if falhas else 0


def _positivo(texto: str) -> int:
    if not texto.isdecimal() or int(texto) < 1:
        raise argparse.ArgumentTypeError("a number from 1 up")
    return int(texto)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("prefixo", nargs="*",
                   help="only the ids that start like this (default: all)")
    p.add_argument("--voltas", type=_positivo, default=3, metavar="N",
                   help="how many times each one is graded (default: 3)")
    p.add_argument("--em-paralelo", type=_positivo, metavar="N",
                   default=os.cpu_count() or 1,
                   help="gradings at once (default: one per processor)")
    args = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="ft42-referencias-") as casa:
        #: Before the first import of ft42, which reads them once. The grading
        #: processes inherit them.
        os.environ.update(HOME=casa, FT42_DIR=os.path.join(casa, ".ft42"))
        try:
            return prova(args.prefixo, args.voltas, args.em_paralelo)
        except Falhou as erro:
            print(f"FAILED: {erro}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    sys.exit(main())
