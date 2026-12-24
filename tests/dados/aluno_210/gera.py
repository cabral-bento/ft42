"""Writes the student of 2.1.0, and what 2.1.0 taught in each exercise.

    python3 tests/dados/aluno_210/gera.py

Everything is written by the code of the v2.1.0 tag, taken from git, in a
temporary home and with a clock of its own, so running it again gives the same
files. Nobody real is in here: Rui is invented. It is not part of the suite,
which only reads what this left (`test_etiquetas.py`):

- `ensinava.json`: the concepts of every exercise of 2.1.0;
- `casa/`, `progress.sql` and `export.json`: his home, with 40 exercises
  solved, an exam and a training in the middle;
- `visto.json`: what 2.1.0 itself answered when asked for all that is his.

He declared nothing: all he knows came from the exercises, and 32 of the 40 are
ones whose labels were corrected after 2.1.0.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ANTES = "v2.1.0"
AQUI = Path(__file__).resolve().parent
TESTES = AQUI.parents[1]
#: 2026-12-20 18:25 UTC: 25 minutes into an exam of 60.
AGORA = 1797791100
DIA = 86400

FEITOS = (
    "shell/001", "shell/002", "shell/003", "shell/013", "shell/035",
    "shell/036", "shell/037", "shell/038", "shell/121", "shell/141",
    "make/001", "make/002", "make/068", "make/074", "make/109",
    "python/001", "python/002", "python/004", "python/005", "python/006",
    "python/007", "python/008", "python/009",
    "exame/011-ft_putchar", "exame/011-is_negative", "exame/011-first_last",
    "exame/011-repeat_char", "exame/012-abs_value", "exame/014-reverse_array",
    "exame/019-mul_cabe", "exame/020-first_word", "exame/020-ft_strcpy",
    "exame/021-ft_atoi", "exame/022-lcm", "exame/023-ft_split",
    "exame/031-filter", "exame/032-tsp", "exame/042-vbc",
)
#: The two of the exam he is in the middle of make 40.
NO_EXAME = ("exame/020-ft_strlen", "exame/021-ft_strcmp")
SORTEADOS = (*NO_EXAME, "exame/022-hidenp", "exame/023-rostring")
ESCRITOS = ("make/001", "make/002", "python/001", "python/007",
            "exame/020-first_word", "exame/023-ft_split")
A_MEIO = "/* Rui: {} */\nint\tmain(void)\n{{\n\twhile (\n"


def ensinava() -> dict[str, list[str]]:
    from ft42.core.trilhos import TRILHOS

    return {e.id: list(e.teaches) for t in TRILHOS for e in t.carrega()}


def dentro() -> None:
    """His life, in the code of 2.1.0. `HOME` is already the temporary."""
    from ft42 import app, cli, prova, rendu

    casa = Path(os.environ["CASA_TEMPORARIA"])
    pasta = casa / "ft42-rendu"
    assert Path.home() == casa and app.CONFIG.parent == casa / ".ft42", \
        "this is not a temporary home"
    agora = [AGORA - 30.0 * DIA]
    time.time = lambda: agora[0]
    enunciado = rendu._enunciado
    rendu._enunciado = lambda *a: enunciado(*a).replace(str(casa), "/home/rui")

    def escreve(eid: str, texto: str, respostas: str = "rendu") -> None:
        exercicio = ctx.by_id[eid]
        rendu.prepara(ctx, pasta, exercicio, respostas)
        rendu.abriu_agora(pasta)
        rendu.resposta(pasta, exercicio, respostas).write_text(texto)

    def tenta(eid: str, *resultados: bool) -> None:
        for passou in resultados:
            agora[0] += 300
            ctx.progress.record(eid, passed=passou, seconds=42.5)

    assert cli.main(["language", "pt"]) == 0
    with app.Context() as ctx:
        for n, eid in enumerate(FEITOS):
            agora[0] += DIA / 2
            if eid in ESCRITOS:
                escreve(eid, ctx.by_id[eid].solution + "\n")
            tenta(eid, *([False] * (n % 3)), True)
        #: A training in the middle, and then an exam in the middle.
        escreve("make/080", "all:\n\t@echo $(NOME)\n# Rui: and NOME?\n")
        tenta("make/080", False)
        sessao = rendu.Sessao(pasta)
        sessao.trilho, sessao.actual = "make", "make/080"
        sessao.guarda()
        prova._sorteia = lambda deste: next(
            e.id for e in deste if e.id in SORTEADOS)
        agora[0] = AGORA - 25 * 60
        exame = prova.Prova.comeca(ctx, pasta, "02", 60)
        for eid in NO_EXAME:
            escreve(eid, ctx.by_id[eid].solution + "\n", exame.respostas)
            tenta(eid, True)
            exame.passa(eid)
        escreve("exame/022-hidenp", A_MEIO.format("two indexes"),
                exame.respostas)
        tenta("exame/022-hidenp", False)
        assert sum(ctx.progress.stats(e).solved for e in ctx.by_id) == 40
        assert cli.main(["progress", "--export",
                         str(casa.parent / "export.json")]) == 0


def ve() -> None:
    """The questions `aluno_de_antes` asks today's ft42, to that one."""
    import aluno_de_antes

    time.time = lambda: AGORA
    print(json.dumps({"ensinava": ensinava(), "visto": aluno_de_antes._ve()}))


def fora() -> None:
    antigo = subprocess.run(
        ["git", "-C", str(TESTES.parent), "archive", ANTES, "src"],
        check=True, capture_output=True).stdout
    with tempfile.TemporaryDirectory(prefix="aluno-210-") as onde:
        temp = Path(onde).resolve()
        with tarfile.open(fileobj=io.BytesIO(antigo)) as arquivo:
            arquivo.extractall(temp)
        casa = temp / "casa"
        casa.mkdir()
        ambiente = {k: v for k, v in os.environ.items()
                    if not k.startswith("FT42_")}
        ambiente |= {"HOME": str(casa), "CASA_TEMPORARIA": str(casa),
                     "PYTHONPATH": f"{temp / 'src'}{os.pathsep}{TESTES}",
                     "TERM": "xterm-256color", "TZ": "UTC", "PYTHONUTF8": "1"}

        def corre(que: str) -> str:
            return subprocess.run(
                [sys.executable, "-B", __file__, que], check=True, cwd=casa,
                env=ambiente, stdout=subprocess.PIPE, text=True).stdout

        corre("--dentro")
        shutil.rmtree(AQUI / "casa", ignore_errors=True)
        base = casa / ".ft42" / "progress.db"
        conn = sqlite3.connect(base)
        (AQUI / "progress.sql").write_text("\n".join(conn.iterdump()) + "\n")
        conn.close()
        shutil.copy(temp / "export.json", AQUI / "export.json")
        shutil.copytree(casa, AQUI / "casa", ignore=shutil.ignore_patterns(
            "progress.db*", "*.lock"))
        onde_responde = AQUI / "casa" / ".ft42" / "work"
        onde_responde.write_text(onde_responde.read_text().replace(
            str(casa), "/home/rui"))
        dito = json.loads(corre("--ve"))
        for nome in ("ensinava", "visto"):
            linhas = ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}"
                                for k, v in dito[nome].items())
            (AQUI / f"{nome}.json").write_text(f"{{\n{linhas}\n}}\n")


if __name__ == "__main__":
    {"--dentro": dentro, "--ve": ve}.get("".join(sys.argv[1:]), fora)()
