"""Ana, who used ft42 at 8508d6c, and what the ft42 of today shows of hers.

The only place that knows how that is asked. When the answers change folder,
or the progress changes shape, it is `_ve` that changes; what she had, in
`dados/aluno_de_antes/`, and the numbers in `test_aluno_de_antes.py` do not.

- `monta(home)` puts her files in a temporary home, as that version left them.
- `abre(home)` is the real ft42 on a terminal, on the day she stopped at.
- `olha(home)` asks ft42, in another process, for everything that is hers.

The clock stands still at `AGORA`, and nothing is read from outside `home`.
"""

from __future__ import annotations

import json
import os
import readline
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from terminal24 import RAIZ, Sessao

DADOS = Path(__file__).resolve().parent / "dados" / "aluno_de_antes"
EXPORTADO = DADOS / "export.json"
#: 2026-03-10 18:25 UTC: 25 minutes into an exam of 60.
AGORA = 1773167100
#: The same day at 18:45, five minutes after she ended it.
DEPOIS = AGORA + 20 * 60

_ARRANCA = ("import runpy, sys, time; agora = float(sys.argv[1]);"
            " time.time = lambda: agora; sys.argv = sys.argv[2:];"
            " runpy.run_path(sys.argv[0], run_name='__main__')")


def monta(home: Path, exame_acabado: bool = False) -> Path:
    """Her home in the middle of the second exam, or right after it."""
    shutil.copytree(DADOS / "casa", home, dirs_exist_ok=True)
    if exame_acabado:
        shutil.rmtree(home / "ft42-rendu" / "subject")
        shutil.copytree(DADOS / "depois_do_exame", home, dirs_exist_ok=True)
    conn = sqlite3.connect(home / ".ft42" / "progress.db")
    conn.executescript((DADOS / "progress.sql").read_text(encoding="utf-8"))
    conn.close()
    if "libedit" in (readline.__doc__ or ""):
        #: The Python of macOS and of uv writes the history in another format,
        #: and does not read the usual one. Hers is the one of this Python:
        #: what changes here is ft42, and not Python.
        historico = home / ".ft42" / "historico"
        historico.write_text("_HiStOrY_V2_\n" + historico.read_text(
            encoding="utf-8").replace(" ", "\\040"), encoding="utf-8")
    #: Git does not keep the hours, and ft42 goes by when it was opened.
    aberto = DEPOIS - 300 if exame_acabado else AGORA - 600
    os.utime(home / "ft42-rendu" / "subject" / ".ft42.json", (aberto, aberto))
    return home


def _ambiente(home: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("FT42_")
           and k not in ("COLUMNS", "LINES", "NO_COLOR")}
    return {**env, "HOME": str(home), "TERM": "xterm-256color", "TZ": "UTC",
            "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def _comando(guiao: Path, *args, agora: float = AGORA) -> list[str]:
    return [sys.executable, "-c", _ARRANCA, str(agora), str(guiao),
            *map(str, args)]


def abre(home: Path, agora: float = AGORA) -> Sessao:
    return Sessao(*_comando(RAIZ / "bin" / "ft42", agora=agora),
                  env=_ambiente(home), cwd=home)


def corre(home: Path, *args) -> None:
    """An ft42 command that asks nothing, and that has to work."""
    feito = subprocess.run(
        _comando(RAIZ / "bin" / "ft42", *args), env=_ambiente(home), cwd=home,
        capture_output=True, text=True, encoding="utf-8")
    assert feito.returncode == 0, \
        f"ft42 {' '.join(map(str, args))} failed:\n{feito.stdout}{feito.stderr}"


def olha(home: Path, agora: float = AGORA) -> dict:
    """What ft42 says is hers, and which of her files are still somewhere."""
    feito = subprocess.run(
        _comando(Path(__file__).resolve(), agora=agora),
        env={**_ambiente(home), "PYTHONPATH": os.pathsep.join(
            [str(RAIZ / "src"), str(RAIZ / "tests")])},
        cwd=home, capture_output=True, text=True, encoding="utf-8")
    assert feito.returncode == 0, f"ft42 does not open:\n{feito.stderr}"
    visto = json.loads(feito.stdout)
    ha = {f.read_bytes() for f in home.rglob("*") if f.is_file()}
    visto["her files"] = {
        str(f.relative_to(DADOS / "casa")): f.read_bytes() in ha
        for f in _escritos_por_ela()}
    return visto


def _escritos_por_ela() -> list[Path]:
    pasta = DADOS / "casa" / "ft42-rendu"
    return sorted(f for f in pasta.rglob("*") if f.is_file()
                  and not f.name.startswith(".") and f.name != "subject.txt")


# ---------------------------------------------------------------------------
#  Inside the other process: the questions, in the words of today's ft42
# ---------------------------------------------------------------------------


def _dia(quando: float | None) -> str:
    return "" if quando is None else datetime.fromtimestamp(
        quando, timezone.utc).strftime("%Y-%m-%d %H:%M")


def _respostas(ctx) -> dict[str, str]:
    """Every answer ft42 finds, by where it is from and its exercise."""
    from ft42 import respostas

    onde = ["rendu", *sorted(p.name for p in ctx.pasta.glob("exam-*"))]
    ha = {f"{de} {e.id}": respostas.resposta(ctx.pasta, e, de)
          for de in onde for e in ctx.by_id.values() if hasattr(e, "filename")}
    return {qual: f.read_text(encoding="utf-8")
            for qual, f in ha.items() if f.is_file()}


def _ve() -> dict:
    from ft42 import app
    from ft42.prova import Prova
    from ft42.respostas import prepara
    from ft42.ui import terminal

    with app.Context() as ctx:
        contas = {e.id: ctx.progress.stats(e.id) for e in ctx.by_id.values()}
        contas = {eid: s for eid, s in contas.items() if s.attempts}
        ultimo, quando = ctx.progress.last_attempt() or ("", None)
        exame = Prova.le(ctx.pasta)
        historico = terminal._prepara_readline()
        respostas = _respostas(ctx)
        continua = ctx.para_continuar()
        visto = {
            "language": ctx.lang,
            "look": ctx.tema.nome,
            "typed": [] if historico is None else [
                historico.get_history_item(n + 1)
                for n in range(historico.get_current_history_length())],
            "solved": {t: sum(s.solved for eid, s in contas.items()
                              if eid.startswith(t + "/"))
                       for t in ("shell", "make", "python", "exame")},
            "history": {eid: [s.attempts, s.passes,
                              _dia(ctx.progress.last_pass(eid))]
                        for eid, s in contas.items()},
            "solutions seen": [e.id for e in ctx.by_id.values()
                               if ctx.progress.was_revealed(e.id)],
            "concepts declared": sorted(ctx.progress.declarations()),
            "concepts known": sorted(ctx.learner.mastered),
            "level": int(ctx.learner.level),
            "last exercise": [ultimo, _dia(quando)],
            "enter opens": continua.id,
            "exam": {} if exame is None else {
                "exercises": exame.exercicios,
                "levels passed": exame.nivel,
                "running": ctx.prova is not None,
                "seconds left": exame.restam,
                "ended": _dia(exame.acabou or None),
            },
            "answers": respostas,
        }
        #: And opening an exercise again does not write over its answer.
        for qual in respostas:
            de, eid = qual.split(" ")
            prepara(ctx, ctx.pasta, ctx.by_id[eid], de)
        visto["answers, opened again"] = _respostas(ctx)
    return visto


if __name__ == "__main__":
    print(json.dumps(_ve()))
