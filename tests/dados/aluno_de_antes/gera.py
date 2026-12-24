"""Writes the student of before: what someone who used ft42 at 8508d6c has.

    python3 tests/dados/aluno_de_antes/gera.py

Everything is written by the code of that commit, taken from git, in a
temporary home and with a clock of its own, so running it again gives the same
files. Nobody real is in here: Ana is invented. It is not part of the suite,
which only reads what this left; there is no reason to run it again unless the
student has to have something more, and then the numbers in
`test_aluno_de_antes.py` change with it.

`progress_8508d6c.py` is not written by this: it is `core/progress.py` of that
commit, as it was, for the tests that open a database of today with it.
"""

from __future__ import annotations

import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ANTES = "8508d6c"
AQUI = Path(__file__).resolve().parent
CASA_DELA = "/home/ana"

PUTCHAR = """#include <unistd.h>

void\tft_putchar(char c)
{
\twrite(1, &c, 1);
}
"""
FIRST_WORD = """#include <unistd.h>

int\tmain(int argc, char **argv)
{
\tint\ti;

\ti = 0;
\tif (argc == 2)
\t{
\t\twhile (argv[1][i] == ' ' || argv[1][i] == '\\t')
\t\t\ti++;
\t\twhile (argv[1][i] && argv[1][i] != ' ' && argv[1][i] != '\\t')
\t\t\twrite(1, &argv[1][i++], 1);
\t}
\twrite(1, "\\n", 1);
\treturn (0);
}
"""
FT_STRLEN = """int\tft_strlen(char *str)
{
\tint\tn;

\tn = 0;
\twhile (str[n])
\t\tn++;
\treturn (n);
}
"""
FT_STRCMP = """int\tft_strcmp(char *s1, char *s2)
{
\twhile (*s1 && *s1 == *s2)
\t{
\t\ts1++;
\t\ts2++;
\t}
\treturn ((unsigned char)*s1 - (unsigned char)*s2);
}
"""
#: Left in the middle, as people leave them: not even valid C.
A_MEIO = "int\tmain(int argc, char **argv)\n{\n\t/* Ana: {} */\n\twhile (\n"


def dentro() -> None:
    """The student's life, in the old code. `HOME` is already the temporary."""
    from ft42 import app, cli, prova, rendu
    from ft42.ui import terminal

    casa = Path(os.environ["CASA_TEMPORARIA"])
    pasta = casa / "ft42-rendu"
    assert Path.home() == casa and rendu.PASTA == pasta \
        and app.CONFIG.parent == casa / ".ft42", "this is not a temporary home"

    agora = [0.0]
    time.time = lambda: agora[0]
    enunciado = rendu._enunciado
    rendu._enunciado = lambda *a: enunciado(*a).replace(str(casa), CASA_DELA)

    def dia(texto: str) -> None:
        agora[0] = datetime.strptime(texto, "%Y-%m-%d %H:%M").replace(
            tzinfo=timezone.utc).timestamp()

    def tenta(eid: str, *resultados: bool) -> None:
        """One attempt every five minutes."""
        for passou in resultados:
            agora[0] += 300
            ctx.progress.record(eid, passed=passou, seconds=42.5)

    def escreve(eid: str, texto: str, respostas: str = "rendu") -> None:
        """Opens it, as the menu does, and writes the answer."""
        exercicio = ctx.by_id[eid]
        rendu.prepara(ctx, pasta, exercicio, respostas)
        rendu.abriu_agora(pasta)
        rendu.resposta(pasta, exercicio, respostas).write_text(texto)

    def comeca(*sorteados: str) -> prova.Prova:
        prova._sorteia = lambda deste: next(
            e.id for e in deste if e.id in sorteados)
        return prova.Prova.comeca(ctx, pasta, "02", 60)

    dia("2026-03-02 09:00")
    assert cli.main(["language", "fr"]) == 0
    assert cli.main(["declare", "depurar", "recursao"]) == 0
    with app.Context() as ctx:
        ctx.set_tema("ascii")
        for eid in ("shell/001", "shell/002", "shell/003"):
            tenta(eid, True)
        tenta("shell/004", False, False, True)
        tenta("shell/005", False, False, False)
        ctx.progress.mark_revealed("shell/005")
        tenta("shell/006", False, False, False)
        ctx.progress.mark_revealed("shell/006")
        tenta("shell/006", True)
        #: A shell answer is typed and stays in no file, only in the history.
        historico = terminal._prepara_readline()
        historico.clear_history()
        for linha in ("pwd", "ls", "ls -a", "mkdir -p a/b", "6"):
            historico.add_history(linha)
        historico.write_history_file(terminal.HISTORICO)

        dia("2026-03-04 14:00")
        for eid in ("make/001", "make/002"):
            escreve(eid, ctx.by_id[eid].solution + "\n")
            tenta(eid, True)
        escreve("make/003", "programa:\n\tcc main.c\n# Ana: and -o?\n")
        tenta("make/003", False, False)

        dia("2026-03-05 10:00")
        for eid in ("python/001", "python/002"):
            escreve(eid, ctx.by_id[eid].solution)
            tenta(eid, True)
        escreve("python/003", "import sys\n\ntotal = 0\n# Ana: the loop\n")
        tenta("python/003", False)

        dia("2026-03-06 16:00")
        escreve("exame/011-ft_putchar", PUTCHAR)
        tenta("exame/011-ft_putchar", False, True)
        escreve("exame/020-first_word", A_MEIO.replace("{}", "the spaces"))
        tenta("exame/020-first_word", False)
        (pasta / "rendu" / "notas.txt").write_text("Ana: ask about argv\n")

        #: The first exam: one level, and the time ran out.
        dia("2026-03-08 18:00")
        exame = comeca("exame/020-first_word", "exame/021-union",
                       "exame/022-hidenp", "exame/023-rostring")
        escreve("exame/020-first_word", FIRST_WORD, exame.respostas)
        tenta("exame/020-first_word", True)
        exame.passa("exame/020-first_word")
        escreve("exame/021-union", A_MEIO.replace("{}", "seen[256]"),
                exame.respostas)
        dia("2026-03-08 19:00")
        exame.esgota()

        #: The second one: two levels, and it is still running.
        dia("2026-03-10 18:00")
        exame = comeca("exame/020-ft_strlen", "exame/021-ft_strcmp",
                       "exame/022-hidenp", "exame/023-rostring")
        for eid, texto in (("exame/020-ft_strlen", FT_STRLEN),
                           ("exame/021-ft_strcmp", FT_STRCMP)):
            escreve(eid, texto, exame.respostas)
            tenta(eid, True)
            exame.passa(eid)
        escreve("exame/022-hidenp", A_MEIO.replace("{}", "two indexes"),
                exame.respostas)
        tenta("exame/022-hidenp", False)
        (pasta / "subject" / "rascunho.txt").write_text("Ana: s1 inside s2\n")
        sessao = rendu.Sessao(pasta)
        sessao.trilho, sessao.actual = "make", "make/003"
        sessao.guarda()
        assert cli.main(["progress", "--export",
                         str(casa / "export.json")]) == 0
        shutil.copytree(casa, casa.parent / "a_meio")

        #: Later: she ended it, and went back to the Makefile.
        dia("2026-03-10 18:40")
        exame.termina()
        rendu.prepara(ctx, pasta, ctx.by_id["make/003"])


def fora() -> None:
    raiz = AQUI.parents[2]
    antigo = subprocess.run(["git", "-C", raiz, "archive", ANTES, "src"],
                            check=True, capture_output=True).stdout
    with tempfile.TemporaryDirectory(prefix="aluno-de-antes-") as onde:
        temp = Path(onde).resolve()
        with tarfile.open(fileobj=io.BytesIO(antigo)) as arquivo:
            arquivo.extractall(temp)
        casa = temp / "casa"
        casa.mkdir()
        ambiente = {k: v for k, v in os.environ.items()
                    if not k.startswith("FT42_")}
        subprocess.run(
            [sys.executable, "-B", __file__, "--dentro"], check=True,
            cwd=casa, env={**ambiente, "HOME": str(casa),
                           "CASA_TEMPORARIA": str(casa),
                           "PYTHONPATH": str(temp / "src")})

        for nome in ("casa", "depois_do_exame"):
            shutil.rmtree(AQUI / nome, ignore_errors=True)
        a_meio = temp / "a_meio"
        base = a_meio / ".ft42" / "progress.db"
        conn = sqlite3.connect(base)
        (AQUI / "progress.sql").write_text("\n".join(conn.iterdump()) + "\n")
        conn.close()
        base.unlink()
        shutil.move(a_meio / "export.json", AQUI / "export.json")
        shutil.copytree(a_meio, AQUI / "casa")
        #: Only what changed when the exam ended.
        for nome in ("subject", ".exame.json"):
            depois = AQUI / "depois_do_exame" / "ft42-rendu" / nome
            depois.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(temp / "casa" / "ft42-rendu" / nome, depois)


if __name__ == "__main__":
    dentro() if "--dentro" in sys.argv else fora()
