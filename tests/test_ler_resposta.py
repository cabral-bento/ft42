"""An answer that is not a file to read: it is said, and it is no attempt.

A link to `/dev/zero` took all the memory there was, and a FIFO held the screen
for good. So each case runs in a process of its own, with a ceiling on memory
and a deadline: `TimeoutExpired` is no `OSError`, which ft42 could swallow.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path
from unittest import mock

import pytest

EID = "exame/020-ft_strcpy"
CERTO = "int certo;\n"
TETO_DE_MEMORIA = 1_200_000_000
PRAZO = 20
VIAS = ("menu", "rendu", "exame", "exame-rendu")
DIZ = {
    "normal": {"pt": "não é um ficheiro normal", "en": "is not a regular file",
               "fr": "n'est pas un fichier normal"},
    "grande": {"pt": "tem mais de 1 MB", "en": "is over 1 MB",
               "fr": "dépasse 1 Mo"},
}
CASOS = {"zero": "normal", "fifo": "normal", "pasta": "normal",
         "esparso": "grande", "2mib": "grande"}


def poe(caso: str, alvo: Path) -> None:
    """What the person left where the answer goes."""
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.unlink(missing_ok=True)
    if caso == "zero":
        alvo.symlink_to("/dev/zero")
    elif caso == "fifo":
        os.mkfifo(alvo)
    elif caso == "pasta":
        alvo.mkdir()
    elif caso == "esparso":
        with open(alvo, "wb") as f:
            f.truncate(50 << 30)
    elif caso == "2mib":
        alvo.write_bytes(b"/* */\n" * ((2 << 20) // 6 + 1))
    elif caso == "link":
        outro = alvo.parent.parent / "outro.c"
        outro.write_bytes(CERTO.replace("\n", "\r\n").encode())
        alvo.symlink_to(outro)


def cena(via: str, caso: str, lang: str) -> dict:
    """In the child: opens the exercise, puts that there and has it graded."""
    from ft42 import app, prova, rendu, respostas
    from ft42.core import idioma
    from ft42.core.verdict import Report
    from ft42.ui import screens
    from ft42.ui.screen import Palette
    from terminal24 import desenha

    casa = Path(os.environ["HOME"])
    os.environ["FT42_WORK"] = str(casa / "ft42-rendu")
    lidas: list[str] = []

    class Corretor:
        def __init__(self, exercise) -> None:
            self.id = exercise.id

        def check(self, answer: str) -> Report:
            lidas.append(answer[:100])
            return Report(self.id, passed_cases=answer == CERTO, total_cases=1)

    idioma.define(lang)
    with mock.patch.object(app.Context, "runner_for",
                           lambda _, e: Corretor(e)), \
            app.Context(casa / "p.db", palette=Palette(enabled=False),
                        lang=lang) as ctx:
        if via.startswith("exame"):
            prova.Prova.comeca(ctx, ctx.pasta, "02", 180)
            exercicio = ctx.by_id[ctx.prova.actual]
            alvo = respostas.resposta(ctx.pasta, exercicio, ctx.prova.respostas)
        else:
            exercicio = ctx.by_id[EID]
            alvo = respostas.resposta(ctx.pasta, exercicio)
        if via in ("menu", "exame"):
            vt = desenha(ctx, screens.abre(ctx, exercicio),
                         [lambda: poe(caso, alvo), ""])[1]
            texto = "\n".join(vt.linhas())
        else:
            poe(caso, alvo)
            saida = io.StringIO()
            with contextlib.redirect_stdout(saida):
                rendu.corrige(ctx, alvo, exercicio, time.monotonic(),
                              ajuda=via == "rendu")
            texto = saida.getvalue()
        return {"texto": " ".join(texto.split()), "lidas": lidas,
                "tentativas": ctx.progress.stats(exercicio.id).attempts,
                "nivel": ctx.prova.nivel if ctx.prova else 0}


def corre(casa: Path, via: str, caso: str, lang: str = "pt") -> dict:
    def limites() -> None:
        resource.setrlimit(resource.RLIMIT_AS, (TETO_DE_MEMORIA,) * 2)

    raiz = Path(__file__).resolve().parents[1]
    #: With another HOME, a pytest installed in the real one is not found.
    onde = (raiz / "src", raiz / "tests", Path(pytest.__file__).parents[1])
    feito = subprocess.run(
        [sys.executable, __file__, via, caso, lang], timeout=PRAZO,
        capture_output=True, text=True, preexec_fn=limites,
        env={**os.environ, "HOME": str(casa), "COLUMNS": "80", "LINES": "24",
             "PYTHONPATH": os.pathsep.join(map(str, onde))})
    assert feito.returncode == 0, feito.stderr[-600:]
    return json.loads(feito.stdout.splitlines()[-1])


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("caso", CASOS)
def test_diz_o_que_e_e_nao_conta(tmp_path, via, caso):
    visto = corre(tmp_path, via, caso)
    assert DIZ[CASOS[caso]]["pt"] in visto["texto"], visto["texto"]
    assert "corrige outra vez" in visto["texto"], visto["texto"]
    assert (visto["lidas"], visto["tentativas"], visto["nivel"]) == ([], 0, 0)


@pytest.mark.parametrize("via", VIAS)
def test_uma_ligacao_para_um_ficheiro_passa(tmp_path, via):
    """And with Windows line ends, which are read as always."""
    visto = corre(tmp_path, via, "link")
    assert visto["lidas"] == [CERTO] and "✔" in visto["texto"]
    assert visto["tentativas"] == 1


@pytest.mark.parametrize("lang", ["en", "fr"])
@pytest.mark.parametrize("caso", ["fifo", "2mib"])
def test_nas_outras_linguas(tmp_path, caso, lang):
    visto = corre(tmp_path, "menu", caso, lang)
    assert DIZ[CASOS[caso]][lang] in visto["texto"], visto["texto"]


def test_o_teto_e_exato(tmp_path):
    from ft42.core.gravar import TETO, NaoSeLe, le

    (tmp_path / "a").write_bytes(b"x" * TETO)
    assert len(le(tmp_path / "a")) == TETO
    (tmp_path / "a").write_bytes(b"x" * (TETO + 1))
    with pytest.raises(NaoSeLe):
        le(tmp_path / "a")


if __name__ == "__main__":
    print(json.dumps(cena(*sys.argv[1:])))
