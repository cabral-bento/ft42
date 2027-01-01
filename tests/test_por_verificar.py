"""What the grader did not read is said next to the pass, in both places.

A script the answer writes is only seen to exist and to run. The report knew
it, and whoever passed was never told.
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import time
from unittest import mock

import pytest

from ft42 import app, rendu
from ft42.core import idioma
from ft42.core.verdict import Report
from ft42.ui import exercicio
from ft42.ui.screen import Palette, display_width
from ft42_sem_verifica import GUIAO, RAIZ, sem_verifica
from terminal24 import Sessao, desenha

#: Right for its one case, and not the text of the reference.
RESPOSTA = (r"printf '#!/bin/bash\ncp $1 $2; echo copiado\n' > copiar.sh; "
            "chmod +x copiar.sh; ./copiar.sh a.txt b.txt")
DIZ = {
    "pt": ("ficou por verificar:", " o que está escrito em `copiar.sh` — só vi",
           "Corre-o tu com outros"),
    "en": ("not checked:", " what is written in `copiar.sh` — I only saw",
           "Run it yourself"),
    "fr": ("reste à vérifier :", " ce qui est écrit dans `copiar.sh` — j'ai",
           "Lance-le avec"),
}
LINGUAS = tuple(DIZ)


@pytest.fixture
def abre_ctx(tmp_path, monkeypatch):
    monkeypatch.setattr("ft42.core.shellpack.load_shell_pack", sem_verifica)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    with contextlib.ExitStack() as pilha:
        def abre(lang="pt"):
            idioma.define(lang)
            return pilha.enter_context(app.Context(
                tmp_path / "p.db", palette=Palette(enabled=False), lang=lang))
        yield abre


def corrido(linhas) -> str:
    """The text without the breaks of the wrapping."""
    return " ".join(" ".join(linhas).split())


def no_ecra(ctx, resposta, **como):
    """The screen right after answering: the one of the next exercise."""
    return desenha(ctx, exercicio.abre(ctx, ctx.by_id[GUIAO]), [resposta],
                   **como)[1]


def no_rendu(ctx, tmp_path, resposta, **como) -> list[str]:
    alvo = tmp_path / "resposta"
    alvo.write_text(resposta)
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida), \
            mock.patch.dict("os.environ", COLUMNS="80", LINES="24"):
        assert rendu.corrige(ctx, alvo, ctx.by_id[GUIAO], time.monotonic(),
                             **como)
    return saida.getvalue().splitlines()


def sem_notas(linhas, lang="pt") -> list[str]:
    """Without the heading, its note and the blank line that goes with them."""
    a = next(i for i, x in enumerate(linhas) if DIZ[lang][0] in x)
    b = next(i for i in range(a, len(linhas)) if not linhas[i].strip())
    return linhas[:a] + linhas[b + 1:]


@pytest.mark.parametrize("lang", LINGUAS)
def test_o_ecra_diz_o_que_nao_foi_lido(abre_ctx, lang):
    vt = no_ecra(abre_ctx(lang), RESPOSTA)
    feito = next(i for i, x in enumerate(vt.linhas()) if "✔" in x)
    depois = corrido(vt.linhas()[feito + 1:])
    for texto in DIZ[lang]:
        assert texto in depois, "\n".join(vt.linhas())
    assert not any("✘" in x or "⚠" in x for x in vt.linhas())


@pytest.mark.parametrize("lang", LINGUAS)
def test_o_terminal_verdadeiro_tambem(tmp_path, lang):
    env = {k: v for k, v in os.environ.items()
           if k not in ("COLUMNS", "LINES", "FT42_DIR", "FT42_WORK")}
    env.update(HOME=str(tmp_path), TERM="xterm-256color",
               PYTHONDONTWRITEBYTECODE="1")
    with Sessao(sys.executable, RAIZ / "tests" / "ft42_sem_verifica.py",
                "--lang", lang, "shell", GUIAO, env=env) as s:
        s.le()
        #: This one takes several lines: the empty one grades it.
        s.linha(RESPOSTA,
                pronto=lambda vt: vt.linha_do_cursor().rstrip() == "  .")
        s.linha("")
        linhas = corrido(s.vt.linhas())
    assert "✔" in linhas
    for texto in DIZ[lang]:
        assert texto in linhas, linhas


@pytest.mark.parametrize("lang", LINGUAS)
def test_o_rendu_diz_o_que_nao_foi_lido(abre_ctx, tmp_path, lang):
    linhas = no_rendu(abre_ctx(lang), tmp_path, RESPOSTA)
    assert "✔" in linhas[0]
    for texto in DIZ[lang]:
        assert texto in corrido(linhas), linhas


def test_sem_avisos_o_ecra_e_o_mesmo(abre_ctx, tmp_path):
    """The note is the only difference, and without it nothing is added."""
    ctx = abre_ctx()
    com = no_ecra(ctx, RESPOSTA, rows=200).linhas()
    com_rendu = no_rendu(ctx, tmp_path, RESPOSTA)
    with mock.patch.object(Report, "leave_out", lambda *_: None):
        sem = no_ecra(ctx, RESPOSTA, rows=200).linhas()
        sem_rendu = no_rendu(ctx, tmp_path, RESPOSTA)
    assert DIZ["pt"][0] not in "\n".join(sem + sem_rendu)
    #: The note comes above the statement and the explanation below it: each
    #: says what it is about.
    titulo = " Do que acabaste de passar"
    com = sem_notas(com)
    assert com.index(titulo) < com.index(titulo, com.index(titulo) + 1)
    com.remove(titulo)
    assert [x for x in com if x] == [x for x in sem if x]
    assert sem_notas(com_rendu) == sem_rendu


def test_no_ultimo_exercicio_tambem_se_diz(abre_ctx, monkeypatch):
    ctx = abre_ctx()
    monkeypatch.setattr(ctx, "next_after", lambda *_: None)
    assert DIZ["pt"][0] in "\n".join(no_ecra(ctx, RESPOSTA).linhas())


def test_uma_falha_a_seguir_apaga_o_aviso(abre_ctx, monkeypatch):
    ctx = abre_ctx()
    monkeypatch.setattr(ctx, "next_after", lambda *_: None)
    vistos = desenha(ctx, exercicio.abre(ctx, ctx.by_id[GUIAO]),
                     [RESPOSTA, "false"])
    assert DIZ["pt"][0] not in "\n".join(vistos[2].linhas())


def test_no_exame_so_o_veredito(abre_ctx, tmp_path):
    linhas = no_rendu(abre_ctx(), tmp_path, RESPOSTA, ajuda=False)
    assert "✔" in linhas[0]
    assert DIZ["pt"][0] not in "\n".join(linhas)


@pytest.mark.parametrize("largura", [40, 80, 120])
def test_cabe_e_nao_repete(largura):
    from ft42.ui.screen import linhas_por_verificar

    idioma.define("pt")
    report = Report("x")
    for _ in range(2):
        report.leave_out("script", "o que está em `a\x1b[2Jb.sh`", "só vi",
                         "Corre-o tu com outros argumentos. " * 3)
    linhas = linhas_por_verificar(report.sorted_unchecked(), largura)
    assert sum(x.startswith(" o que está") for x in linhas) == 1
    assert all(display_width(x) < largura for x in linhas)
    assert "\x1b" not in "".join(linhas)
    assert linhas_por_verificar([], largura) == []
