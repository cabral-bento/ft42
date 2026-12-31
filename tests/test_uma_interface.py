"""One interface: `ft42 drill` opens the menu's screens.

It had a prompt of its own, `rendu>`, with other keys and other words for the
same exercise. What its modes chose, and what was typed there, has to go on
working; and what runs without a terminal must not notice.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import time
from unittest import mock

import pytest

from ft42 import app, prova, rendu, respostas
from ft42.cli import build_parser
from ft42.ui import biblioteca, exercicio, keys, nav, screens
from ft42.ui.keys import LETRAS, Act
from terminal24 import RAIZ, caminho, desenha, ft42
from test_cartao import CERTO, ERRADO, abre_ctx, casa  # noqa: F401

LINGUAS = pytest.mark.parametrize("lang", ["pt", "en", "fr"])
DIAS = 86400


def drill(ctx, *args, teclas=()):
    """`ft42 drill <args>` with a 24x80 terminal: the names of the screens it
    opened over the menu, and then what was seen before each key.

    `teclas` may have functions, for what another terminal does meanwhile.
    """
    vistos: list = []
    verdadeira = nav.Stack

    def run(ctx, raiz, clear, abertos):
        def pilha(_):
            cheia = verdadeira(raiz)
            for ecra in abertos:
                cheia.push(ecra)
            return cheia

        vistos.append([type(e).__name__ for e in abertos])
        with mock.patch.object(nav, "Stack", pilha):
            vistos.extend(desenha(ctx, raiz, teclas, ctx.message))
        return 0

    with mock.patch.object(app, "run", run):
        assert rendu.cmd_rendu(ctx, build_parser().parse_args(
            ["drill", *args])) == 0
    return vistos


def texto(vt) -> str:
    return " ".join(" ".join(vt.linhas()).split())


def actual(ctx) -> str:
    return respostas.Sessao(ctx.pasta).actual


def escreve(ctx, o_que=CERTO):
    def agora():
        respostas.em_subject(ctx.pasta)[1].write_text(o_que)
    return agora


def passou(ctx, eid: str, ha_dias: float) -> None:
    ctx.progress.record(eid, passed=True)
    ctx.progress._conn.execute(
        "UPDATE attempts SET at = ? WHERE exercise = ?",
        (time.time() - ha_dias * DIAS, eid))
    ctx.progress._conn.commit()


# ===========================================================================
#  On a real terminal
# ===========================================================================


@LINGUAS
def test_o_drill_abre_o_ecra_do_menu(tmp_path, lang):
    """The same screen `ft42 shell` and the menu open, whole in 24 lines, and
    every key on its bar does something."""
    with ft42("--lang", lang, "drill", home=tmp_path) as s:
        assert s.le(), s.bruto
        abre = texto(s.vt)
        assert "\x1b[?1049h" in s.bruto and "rendu>" not in s.bruto
        assert s.vt.onde("ft42 › Rank 02 › ") == 1 and "first_word.c" in abre
        s.linha(LETRAS[Act.HINT])
        assert texto(s.vt) != abre
        #: Going back leads to the rank, and not out.
        s.linha(LETRAS[Act.BACK])
        assert caminho(s.vt).endswith("› Rank 02")
        s.linha(LETRAS[Act.HOME])
        assert "first_word" in texto(s.vt)
        s.linha("")
        assert s.vt.onde("first_word.c"), "enter goes on with the last one"
        assert not s.linha("quit")
    assert s.fecha() == 0


@LINGUAS
def test_antes_do_exame_diz_se_que_pode_haver_espera(tmp_path, lang):
    """And the whole screen still fits in 24 lines."""
    diz = {"pt": "pode haver uma espera entre correções, que o ft42 não imita",
           "en": "there may be a wait between gradings, which ft42 does not "
                 "imitate",
           "fr": "il peut y avoir une attente entre deux corrections, que "
                 "ft42 n'imite pas"}[lang]
    with ft42("--lang", lang, "exam", home=tmp_path) as s:
        s.le()
        assert diz in texto(s.vt), "\n".join(s.vt.linhas())
        assert s.vt.onde("180 minut")


def test_voltar_do_drill_da_a_lista_do_menu(abre_ctx):  # noqa: F811
    """With the name the menu gives it, and not the track's own."""
    lista = drill(abre_ctx(), "--track", "make", teclas=[LETRAS[Act.BACK]])[-1]
    assert caminho(lista).split(" › ")[-1] == "Makefile"


def test_sem_terminal_o_drill_le_linhas(tmp_path):
    def corre(*args, entrada=""):
        return subprocess.run(
            [sys.executable, RAIZ / "bin" / "ft42", "--lang", "en", "drill",
             "--track", "make", *args], input=entrada, capture_output=True,
            text=True, timeout=60,
            env={**{k: v for k, v in os.environ.items()
                    if k not in ("FT42_DIR", "FT42_WORK")},
                 "HOME": str(tmp_path)})

    feito = corre()
    assert feito.returncode == 0 and "\x1b" not in feito.stdout
    assert "rendu>" not in feito.stdout and not feito.stderr
    feito = corre(entrada="grademe\nnext\nstatus\nquit\n")
    assert feito.returncode == 0 and "You skipped" in feito.stdout
    assert corre("--grade").returncode in (1, 2)
    assert corre("--status").returncode == 0


# ===========================================================================
#  The words, and the session
# ===========================================================================


def test_as_palavras_do_examshell(abre_ctx):  # noqa: F811
    ctx = abre_ctx("en")
    ecras, abre, estado, onde, acaba, letra, errou, passa, saltou = drill(
        ctx, "--rank", "02", teclas=[
            "status", "subject", "finish", "g", escreve(ctx, ERRADO),
            "grademe", escreve(ctx), "grademe", "next"])
    assert ecras == ["EcraRank", "ExercicioDaSessao"]
    assert "first_word · exame 02 · 0/55 solved" in texto(estado)
    assert "subject/subject.txt" in texto(onde)
    assert "ends an exam" in texto(acaba)
    assert "To grade: enter" in texto(letra)
    assert "✘" in texto(errou)
    assert "✔ Correct: 020 first_word" in texto(passa)
    assert "You skipped" in texto(saltou)
    assert ctx.progress.stats("exame/020-first_word").attempts == 2
    assert actual(ctx) == respostas.em_subject(ctx.pasta)[0]


def test_as_palavras_do_examshell_nas_tres_linguas():
    assert {"subject", "enunciado", "sujet"} <= set(keys.ENUNCIADO)
    assert {"next", "seguinte", "suivant"} <= set(keys.SALTA)
    assert {"quit", "exit", "sair", "quitter"} <= set(keys.SAI)


def test_ao_acaso_continua_ao_acaso(abre_ctx, monkeypatch):  # noqa: F811
    ctx = abre_ctx()
    monkeypatch.setattr(random, "choice", lambda lista: lista[-1])
    todos = [e.id for e in ctx.track("make")]
    drill(ctx, "--track", "make", "--random",
          teclas=[escreve(ctx), ""])
    assert actual(ctx) == todos[-2]
    #: And from the menu too: enter goes on with the session, not the track.
    vistos = desenha(ctx, screens.Home(), ["", escreve(ctx), ""])
    assert actual(ctx) == todos[-3]
    assert ctx.by_id[todos[-3]].title in texto(vistos[-1])


def test_o_menu_nao_salta_o_que_esta_em_revisao(abre_ctx):  # noqa: F811
    """`--status` starts the review; the menu's enter went past it."""
    ctx = abre_ctx()
    passou(ctx, "make/002", 9)
    assert rendu.cmd_rendu(ctx, build_parser().parse_args(
        ["drill", "--track", "make", "--review", "--status"])) == 0
    assert ctx.para_continuar().id == "make/002"
    #: In the track's list, what is to be done is still what is not solved.
    assert ctx.para_continuar("make").id != "make/002"


def test_continuar_a_meio_de_uma_revisao(abre_ctx):  # noqa: F811
    """The menu took it for solved, and enter opened the one after it."""
    ctx = abre_ctx()
    passou(ctx, "make/002", 9)
    passou(ctx, "make/005", 8)
    alvo = respostas.resposta(ctx.pasta, ctx.by_id["make/002"])
    alvo.parent.mkdir(parents=True)
    alvo.write_text(CERTO)
    _, abre = drill(ctx, "--track", "make", "--review")
    assert actual(ctx) == "make/002" and not alvo.exists()
    assert "A tua resposta antiga está em" in texto(abre)
    antiga, = alvo.parent.glob("*old*")
    assert antiga.read_text() == CERTO

    menu, volta, passa, fim = desenha(
        ctx, screens.Home(), ["", escreve(ctx), "", escreve(ctx), ""])
    assert ctx.by_id["make/002"].title in menu.linhas()[2]
    assert "make-002" in texto(volta)
    assert actual(ctx) == "make/005" and "make-005" in texto(passa)
    assert "Não há mais exercícios nesta sessão" in texto(fim)
    #: Reviewed: from here on it is the one after it.
    assert ctx.para_continuar().id not in ("make/002", "make/005")


def test_o_que_passou_no_vim_nao_se_corrige_outra_vez(
        abre_ctx):  # noqa: F811
    ctx = abre_ctx("en")
    drill(ctx, "--track", "make")
    primeiro = actual(ctx)

    def no_vim():
        escreve(ctx)()
        assert rendu.cmd_rendu(ctx, build_parser().parse_args(
            ["drill", "--grade"])) == 0

    vistos = drill(ctx, teclas=[no_vim, ""])
    assert ctx.progress.stats(primeiro).attempts == 1
    assert actual(ctx) != primeiro
    assert "The session is already at " \
        + ctx.by_id[actual(ctx)].title in texto(vistos[-1])


def test_o_que_se_resolveu_no_menu_nao_volta(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    drill(ctx, "--track", "make")
    primeiro = actual(ctx)
    desenha(ctx, exercicio.abre(ctx, ctx.by_id[primeiro]), [escreve(ctx), ""])
    _, abre = drill(ctx)
    assert actual(ctx) != primeiro
    assert ctx.by_id[actual(ctx)].title in texto(abre)


def test_o_aviso_do_rank_fica_no_ecra(abre_ctx):  # noqa: F811
    """Printed before, the screen covered it."""
    ctx = abre_ctx()
    _, abre = drill(ctx, "--rank", "04", "--minutes", "30")
    assert "ft42 drill --track python" in texto(abre)
    assert "--minutes só conta com --exam" in texto(abre)
    assert "ft_popen.c" in texto(abre) and ctx.message == ""


# ===========================================================================
#  The exam
# ===========================================================================


def test_durante_o_exame_nem_o_treino_mostra_a_solucao(
        abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    treino = ctx.by_id["make/002"]
    for _ in range(9):
        ctx.progress.record(treino.id, passed=False)
    pista, sim = LETRAS[Act.HINT], LETRAS[Act.CONFIRM]

    def comeca():
        prova.Prova.comeca(ctx, ctx.pasta, "02", 60)

    #: One begins in another terminal, with the question on the screen.
    *_, fim = desenha(ctx, exercicio.abre(ctx, treino), [pista, comeca, sim])
    assert "não há pistas nem soluções" in texto(fim), texto(fim)
    _, recusa, nada = desenha(ctx, exercicio.abre(ctx, treino), [pista, sim])
    assert "não há pistas nem soluções" in texto(recusa)
    assert f"{sim} mostra-a" not in texto(recusa)


def test_o_exame_da_pasta_habitual_conta_noutra_pasta(
        abre_ctx, tmp_path):  # noqa: F811
    """`drill --dir` elsewhere, with an exam running: no solution, no library."""
    ctx = abre_ctx()
    treino = ctx.by_id["make/002"]
    for _ in range(9):
        ctx.progress.record(treino.id, passed=False)
    prova.Prova.comeca(ctx, ctx.pasta, "02", 60)
    ctx.dir = tmp_path / "outra"
    assert ctx.prova is None
    pista, sim = LETRAS[Act.HINT], LETRAS[Act.CONFIRM]
    _, recusa, nada = desenha(ctx, exercicio.abre(ctx, treino), [pista, sim])
    assert "não há pistas nem soluções" in texto(recusa), texto(recusa)
    assert biblioteca._sem_biblioteca(ctx)


def test_no_exame_as_palavras_e_o_finish(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    prova.Prova.comeca(ctx, ctx.pasta, "02", 60)
    no_exame = ctx.no_exame()
    _, estado, salta, letra, pergunta, fica = desenha(
        ctx, exercicio.abre(ctx, ctx.by_id[no_exame]),
        ["status", "next", "g", "finish", "status"])
    assert "nível 1/4" in texto(estado).split("›")[-1]
    assert "No exame não se salta" in texto(salta)
    assert "Para corrigir: enter" in texto(letra)
    assert "Terminar o exame?" in texto(pergunta)
    assert ctx.no_exame() == no_exame, "sem o sim, continua"
    desenha(ctx, exercicio.abre(ctx, ctx.by_id[no_exame]),
            ["finish", LETRAS[Act.CONFIRM]])
    assert ctx.prova is None


def test_a_mensagem_do_make_ve_se_sem_rolar(tmp_path):
    """The real grader, and what make wrote on its stderr. The menu's screen
    already showed it before `drill` opened there: this keeps it in sight."""
    with ft42("--lang", "pt", "drill", "--track", "make", home=tmp_path) as s:
        s.le()
        pasta = next(p for p in (tmp_path / "ft42" / "work",
                                 tmp_path / "ft42-rendu") if p.is_dir())
        respostas.em_subject(pasta)[1].write_text("ola: nao_existe\n")
        s.linha("grademe")
        assert s.vt.onde("No rule to make target 'nao_existe'"), \
            "\n".join(s.vt.linhas())
    assert json.loads((pasta / ".sessao.json").read_text())["trilho"] == "make"
