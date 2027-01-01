"""The exam on its screens, from the menu to the result, on 24x80.

«I cannot find where to send the code, nor how» and «this feels like a maze»:
four choices and no command to the first statement, and from there on the file,
the level, the time left and the hour it ends always in sight. Whatever ends it
leads to the same screen, with the application open; and nothing the person
wrote is lost on the way.

The hour is the test's: only the test moves it.
"""

from __future__ import annotations

import contextlib
import os
import re
import shlex
import string
import time
from dataclasses import replace
from unittest import mock

import pytest

from ft42 import app, cli, prova, rendu, respostas
from ft42.cli import build_parser
from ft42.core import cpack
from ft42.ui import exercicio, keys, nav, screens, terminal
from ft42.ui.screen import display_width
from terminal24 import PROMPT, caminho, desenha, ft42
from test_cartao import (  # noqa: F401  the first two are fixtures
    abre_ctx, casa, CERTO, ERRADO, Corretor, confere_a_falha,
    confere_ao_abrir)
from test_editor import no_fundo, programa
from test_exame_rendu import (  # noqa: F401  the first three are fixtures
    drill, pasta, relogio, PRIMEIROS, antiga, certas, cheia, exame, responde,
    resposta, somas, tentativas)

COMO = pytest.mark.parametrize("lang", ["pt", "en", "fr"])
#: What the screen of the result says, whichever way the exam ended.
ACABOU = {"tempo": "✘ O tempo acabou", "completo": "✔ Exame completo",
          "terminado": "Terminaste o exame"}


def comeca(ctx, exercicios=PRIMEIROS) -> dict:
    """An exam of 180 minutes with these exercises, at the first of them."""
    prova.Prova.comeca(ctx, ctx.pasta, "02", 180)
    return exame(ctx.pasta, exercicios=exercicios)


def no_exame(ctx, *teclas, **como):
    """The exam's screen, over the rank's, and what was seen after each key."""
    def ecra():
        return exercicio.abre(ctx, ctx.by_id[ctx.prova.actual])

    with abertos(screens.EcraRank("02"), ecra):
        return desenha(ctx, screens.Home(), teclas, **como)


@contextlib.contextmanager
def abertos(*ecras):
    """`desenha` opens one screen; here, with these already on top of it."""
    corre = app._run

    def com_eles(ctx, root, clear, ecra):
        return corre(ctx, root, clear, ecra, tuple(
            e() if callable(e) else e for e in ecras))

    with mock.patch.object(app, "_run", com_eles):
        yield


def e_o_resultado(vt, como: str, niveis: str) -> None:
    """The result, on its screen, with the application open under it."""
    assert caminho(vt).endswith("Resultado"), "\n".join(
        vt.linhas())
    assert vt.linha_do_cursor() == PROMPT and vt.rolou == 0
    assert vt.onde(ACABOU[como]) and vt.onde(f"Níveis passados: {niveis}")
    assert vt.onde("~/ft42-rendu/exam-1")


def veem_se(vt, onde: str, falta: str, fim: float) -> None:
    """The four things, with nothing pressed, on the line that never scrolls."""
    hora = time.strftime("%H:%M", time.localtime(fim))
    linha = vt.linhas()[0]
    assert onde in linha and falta in linha and hora in linha, linha


# ===========================================================================
#  Starting
# ===========================================================================


@COMO
def test_quatro_escolhas_ate_ao_enunciado(casa, pasta, lang):  # noqa: F811
    """The real command, for whoever has already chosen the language."""
    (casa / ".ft42").mkdir()
    (casa / ".ft42" / "lang").write_text(f"{lang}\n")
    exames, fazer = {"pt": ("Exames", "Fazer exame"),
                     "en": ("Exams", "Take the exam"),
                     "fr": ("Examens", "Passer l'examen")}[lang]

    with ft42(home=casa) as s:
        escolhas = []

        def escolhe(o_que=""):
            """The number in front of it, or enter, as anyone would."""
            assert not re.search(r"ft42 (exam|drill|shell)",
                                 " ".join(s.vt.linhas())), "um comando"
            n = o_que and re.search(
                rf"^\W*(\d+)\s+{re.escape(o_que)}\b",
                "\n".join(s.vt.linhas()), re.M).group(1)
            escolhas.append(n)
            assert s.linha(n)

        s.le()
        for o_que in (exames, "Rank 02", fazer):
            escolhe(o_que)
        assert not pasta.exists(), "o relógio ainda não começou"
        antes = time.time()
        escolhe()
        dados, vt = exame(pasta), s.vt
        assert len(escolhas) == 4 and len("".join(escolhas)) == 3
        assert antes <= dados["inicio"] <= time.time()
        assert 0 <= dados["fim"] - dados["inicio"] - 180 * 60 < 1
        veem_se(vt, "1/4", "2h59", dados["fim"])
        titulo = dados["exercicios"][0].split("-", 1)[1]
        assert vt.onde(f"  ~/ft42-rendu/exam-1/{titulo}/{titulo}.c")
        assert re.search(r"\*?(enter|entrée)\b", vt.linhas()[3])
        assert vt.onde("Assignment name") and vt.rolou == 0
        assert caminho(vt).split(" › ")[-1] == titulo
        s.linha("status")
        assert any("1/4" in linha and "2h59" in linha
                   for linha in s.vt.linhas()[1:])
        s.linha("q")
        assert s.fecha() == 0


@COMO
def test_antes_de_comecar_diz_o_que_e(abre_ctx, relogio, pasta,  # noqa: F811
                                      lang):
    """How long, that the clock does not stop, git, and that nobody outside 42
    knows the format; and looking at it starts nothing."""
    ctx = abre_ctx(lang)
    vt = desenha(ctx, exercicio.AntesDoExame("02"), ["9", "x"])[0]
    lido = " ".join(" ".join(vt.linhas()).split())
    for diz in {"pt": ("180 minutos", "não para", "4 níveis", "sorteado",
                       "com git",
                       "a 42 não publica o oficial"),
                "en": ("180 minutes", "does not stop", "4 levels",
                       "drawn at random", "with git",
                       "42 does not publish the official one"),
                "fr": ("180 minutes", "ne s'arrête pas", "4 niveaux",
                       "tiré au sort", "avec git", "42 ne publie pas l'officiel")}[lang]:
        assert diz in lido, diz
    assert not pasta.exists() and vt.rolou == 0
    assert "1–" not in lido, "cabe sem rolar"


@pytest.mark.parametrize("pedido", ["menu", "exam", "drill", "--dir"])
def test_pedir_outro_e_recusar(abre_ctx, casa, relogio, pasta,  # noqa: F811
                               pedido):
    """It says there is one, and enter or `b` leave it exactly as it was."""
    ctx = abre_ctx()
    antes = comeca(ctx)
    for teclas, onde in ((("",), "first_word"), (("b",), "Rank 02"),
                         (("x", "9"), "Exame")):
        vistos = pede(ctx, casa, pedido, teclas)
        assert vistos[0].onde("Já tens um exame a decorrer") == 3
        assert vistos[0].onde("Faltam 3h00: acaba às")
        assert caminho(vistos[-1]).split(" › ")[-1].startswith(onde)
        assert exame(ctx.pasta) == antes
    assert not (ctx.pasta / "exam-2").exists()


@pytest.mark.parametrize("qual", [min, max])
@pytest.mark.parametrize("pedido", ["menu", "exam", "drill", "--dir"])
def test_pedir_outro_e_aceitar(abre_ctx, casa, relogio, pasta,  # noqa: F811
                               pedido, qual, monkeypatch):
    """`finish` and `y` end that one; the new clock only starts with the enter
    after it."""
    ctx = abre_ctx()
    comeca(ctx)
    #: The shortest and the longest name: the clock on top gives way to it.
    monkeypatch.setattr(prova, "_sorteia", lambda deste: qual(
        deste, key=lambda e: len(e.title)).id)
    no_exame(ctx)
    responde(ctx, "a meio\n")
    relogio.agora += 600
    _, pergunta, acabou, novo = pede(ctx, casa, pedido, ("finish", "y", ""))
    assert pergunta.onde("Terminar o exame? Não dá para voltar a ele") == 3
    assert "Terminar o exame? Passaste 0/4 e ainda tens 2h50." \
        in no_fundo(pergunta)
    assert caminho(acabou).endswith("› Rank 02 › Exame") \
        or caminho(acabou) == "ft42 › Exame"
    assert "Terminaste o exame anterior: níveis passados, 0/4." \
        in no_fundo(acabou)
    dados = exame(ctx.pasta)
    assert (dados["respostas"], dados["nivel"]) == ("exam-2", 0)
    veem_se(novo, "nível 1/4" if qual is min else " 1/4", "3h00", relogio.agora + 180 * 60)
    assert novo.onde("exam-2/")
    assert (ctx.pasta / "exam-1/first_word/first_word.c").read_text() \
        == "a meio\n"


@COMO
def test_finish_so_pergunta(abre_ctx, relogio, pasta, lang):  # noqa: F811
    """The same question as inside the exam, and only a `y` right after
    it is a yes: any other key leaves the exam running."""
    ctx = abre_ctx(lang)
    antes = comeca(ctx)
    *_, dentro = no_exame(ctx, "finish")
    pergunta = no_fundo(dentro)
    assert "**" not in pergunta and "0/4" in pergunta and "3h00" in pergunta
    for outra in ([], ["x"], ["9"], ["abacaxi"], ["?"], ["b"], ["finish"],
                  ["t", "t"], [""]):
        _, vt, *_ = vistos = pede(ctx, None, "menu", ["finish", *outra])
        assert no_fundo(vt) == pergunta and vt.rolou == 0, outra
        assert exame(pasta) == antes, outra
        if outra and outra not in ([""], ["finish"]):
            #: Too late for a yes, and it has to be asked again.
            *_, tarde, vt = pede(ctx, None, "menu",
                                 ["finish", *outra, "y", "finish"])
            assert no_fundo(tarde) != pergunta == no_fundo(vt), outra
            assert exame(pasta) == antes, outra
    #: Enter alone, the last of them, only takes the question away.
    assert len(vistos) == 3 and not no_fundo(vistos[-1])
    assert caminho(vistos[-1]) == caminho(vt)


def test_enter_a_uma_pergunta_nao_corrige(abre_ctx, relogio,  # noqa: F811
                                          pasta):  # noqa: F811
    """With a wrong answer in the file, it counted as a failed attempt."""
    ctx = abre_ctx()
    antes = comeca(ctx)
    no_exame(ctx)
    responde(ctx, "a meio\n")
    *_, vt = no_exame(ctx, "finish", "")
    assert not no_fundo(vt) and exame(pasta) == antes
    assert ctx.progress.last_attempt() is None
    no_exame(ctx, "finish", "", "")
    assert ctx.progress.last_attempt() is not None, "o segundo já corrige"


def pede(ctx, casa, como: str, teclas):  # noqa: F811
    """Asks for an exam, from the menu or with a command."""
    if como == "menu":
        with abertos(screens.EcraRank("02")):
            return desenha(ctx, screens.Home(), ["2", *teclas])[1:]
    vistos = []

    def corre(ctx, root, clear=True, abertos_=()):
        with abertos(*abertos_):
            vistos.extend(desenha(ctx, root, teclas))
        return 0

    with mock.patch.object(app, "run", corre):
        if como == "exam":
            assert cli.cmd_exame(ctx, "2", None) == 0
        else:
            args = ["drill", "--exam"]
            if como == "--dir":
                args += ["--dir", str(casa / "ft42-rendu")]
            assert rendu.cmd_rendu(ctx, build_parser().parse_args(args)) == 0
    return vistos


def test_de_um_comando_volta_se_ao_menu(abre_ctx, casa, relogio,  # noqa: F811
                                        pasta):
    """`ft42 exam` opens where the menu would: `b` and `m` lead somewhere."""
    ctx = abre_ctx()
    comeca(ctx)
    for teclas in (("", "b", "b"), ("", "m"), ("b", "b")):
        assert caminho(pede(ctx, casa, "exam", teclas)[-1]) == "ft42"


def test_noutro_terminal_acabou_ou_comecou(abre_ctx, relogio,  # noqa: F811
                                           pasta):
    """The question on the screen was about another exam: what was pressed is
    not the answer to this one."""
    ctx = abre_ctx()
    comeca(ctx)

    def acaba():
        prova.Prova.le(pasta).termina()

    def outro():
        acaba()
        comeca(ctx)

    *_, vt = desenha(ctx, exercicio.AntesDoExame("02"),
                     [outro, "finish"])
    assert vt.onde("Já tens um exame") and vt.onde("exam-2")
    assert not exame(pasta)["acabou"]
    #: Asked about one, and by the next key it is another: that one goes on.
    *_, outra, vt = desenha(ctx, exercicio.AntesDoExame("02"),
                            ["finish", outro, "y", "finish"])
    assert outra.onde("exam-3") and "Terminar o exame?" in no_fundo(vt)
    assert not exame(pasta)["acabou"]
    *_, vt = desenha(ctx, exercicio.AntesDoExame("02"), [acaba, ""])
    assert vt.onde("Exame do rank 02") == 3 and exame(pasta)["acabou"]
    *_, vt = desenha(ctx, exercicio.AntesDoExame("02"),
                     [lambda: comeca(ctx), ""])
    assert vt.onde("Já tens um exame") and not (pasta / "exam-5").exists()


@pytest.mark.parametrize("pedido", ["menu", "exam", "drill"])
def test_a_linha_da_versao_anterior(abre_ctx, casa, relogio,  # noqa: F811
                                    pasta, pedido):
    """Once, on the screen, and before any clock starts."""
    ctx = abre_ctx()
    pasta.mkdir()
    (pasta / ".sessao.json").write_text(antiga("exame/021-union"))
    for avisa in (True, False):
        primeiro = pede(ctx, casa, pedido, ())[0]
        assert ("O exame da versão anterior acabou" in no_fundo(primeiro)) \
            == avisa
    assert not (pasta / ".exame.json").exists()


def test_um_exame_de_um_rank_que_ja_nao_tem(abre_ctx, relogio,  # noqa: F811
                                            pasta):
    """Of rank 04, from a version that had it: it goes on, and it ends, but no
    new one starts with the old C exercises."""
    ctx = abre_ctx()
    comeca(ctx)
    exame(pasta, rank="04", exercicios=["exame/041-picoshell"] * 2)
    with abertos(screens.EcraRank("04"), exercicio.AntesDoExame("04")):
        ha, dentro = desenha(ctx, screens.Home(), [""])
        assert ha.onde("Rank 04, nível 1/2") and dentro.onde("picoshell")
        fim = desenha(ctx, screens.Home(), ["finish", "y"])[-1]
    assert exame(pasta)["acabou"] and caminho(fim) == "ft42 › Rank 04"
    assert "Terminaste o exame anterior" in no_fundo(fim)


# ===========================================================================
#  The training and the exam
# ===========================================================================


def test_resposta_antiga_nao_conta_no_exame(abre_ctx, relogio,  # noqa: F811
                                            pasta):
    """A right one in `rendu/`: enter says there is no answer, no attempt is
    spent, and from the start to the end nothing in `rendu/` changes."""
    ctx = abre_ctx()
    cheia(ctx)
    antes = somas(pasta / "rendu")
    comeca(ctx)
    *_, vt = no_exame(ctx, "", "grademe")
    assert "Ainda não há resposta" in no_fundo(vt)
    assert vt.onde("~/ft42-rendu/exam-1/first_word/first_word.c")
    assert tentativas(ctx) == [] and exame(pasta)["nivel"] == 0

    certo = lambda: responde(ctx)  # noqa: E731
    vt = no_exame(ctx, lambda: responde(ctx, ERRADO), "", certo, "", certo,
                  "", certo, "", certo, "")[-1]
    e_o_resultado(vt, "completo", "4/4")
    assert certas(ctx) == PRIMEIROS and len(tentativas(ctx)) == 5
    assert somas(pasta / "rendu") == antes


def test_treinar_nao_muda_o_exame(abre_ctx, relogio, pasta):  # noqa: F811
    """In the exam's rank and in the others; and the training goes past the
    exercise the exam is at, instead of falling into the exam."""
    ctx = abre_ctx()
    treino = ctx.next_exercise("exame/02")
    comeca(ctx, [treino.id, *PRIMEIROS[1:]])
    no_exame(ctx)
    responde(ctx, "a meio\n")
    antes, escritas = exame(pasta), somas(pasta / "exam-1")

    def certo():
        alvo = respostas.em_subject(pasta)[1]
        assert alvo.parts[-3] == "rendu", "o treino foi dar ao exame"
        alvo.write_text(CERTO)

    with abertos(screens.EcraRank("02")):
        rank, um, dois, _, tres, *_ = desenha(
            ctx, screens.Home(), ["1", certo, "", "s", certo, "", "m", "b"])
    #: In the band, which goes back to it, and in no option.
    assert rank.onde("Treinar") and rank.linhas()[2].endswith(treino.title) \
        and treino.title not in "\n".join(rank.linhas()[3:])
    assert rank.onde("Fazer exame   tens um a decorrer, faltam 3h00")
    for vt in (um, dois, tres):
        assert vt.onde("~/ft42-rendu/rendu/") and vt.onde("s saltar") \
            and not vt.onde("h pista")
        veem_se(vt, "nível 1/4", "3h00", antes["fim"])
    assert len(certas(ctx)) == 2 and treino.id not in certas(ctx)
    for numero in ("01", "03", "05"):
        with abertos(screens.EcraRank(numero)):
            vt = desenha(ctx, screens.Home(), ["1", certo, ""])[-1]
        assert vt.onde("~/ft42-rendu/rendu/")
    assert (exame(pasta), somas(pasta / "exam-1")) == (antes, escritas)

    #: The last one of the rank left to solve is the one the exam is at.
    for e in ctx.track("exame/02"):
        if e.id != treino.id:
            ctx.progress.record(e.id, passed=True)
    assert ctx.para_continuar("exame/02") is None \
        or not ctx.para_continuar("exame/02").id.startswith("exame/02")
    assert ctx.para_continuar().id == treino.id, "no início, o exame"


@pytest.mark.parametrize("falta", ["tudo", "o último"])
def test_o_treino_salta_por_cima_do_exame(abre_ctx, falta):  # noqa: F811
    """Whatever there is left to propose, with everything unlocked: the next
    one of the rank, of a list, and after passing or skipping."""
    ctx = abre_ctx()
    ctx.progress.declare(*(c.id for c in ctx.concepts))
    ctx.reload_learner()
    um, dois, tres = ctx.track("exame/02")[:3]
    comeca(ctx, [dois.id, *PRIMEIROS[1:]])
    assert ctx.next_after(um).id == tres.id
    exame(ctx.pasta, exercicios=[um.id, *PRIMEIROS[1:]])
    assert ctx.next_exercise("exame/02").id == dois.id
    if falta == "o último":
        for e in ctx.exercises:
            if e.id != um.id:
                ctx.progress.record(e.id, passed=True)
        assert ctx.next_after(dois) is None
        assert ctx.next_exercise() is None


def test_o_drill_nao_treina_o_do_exame(abre_ctx, relogio,  # noqa: F811
                                       drill, pasta):  # noqa: F811
    """`ft42 drill` was at the exercise that the exam then drew."""
    ctx = abre_ctx()
    drill(ctx, "--rank", "02", "--status")
    comeca(ctx)
    codigo, saiu = drill(ctx, passos=["next", "status", "q"])
    assert codigo == 0 and "first_word, " not in saiu
    assert "O exame continua" in saiu and exame(pasta)["nivel"] == 0
    #: But what is in `subject/`, opened before, is still graded there.
    prova.Prova.le(pasta).termina()
    drill(ctx, "--rank", "02", "--random", "--status")
    drill(ctx, "--in-order", "--status")
    comeca(ctx)
    assert respostas.em_subject(pasta)[0] == PRIMEIROS[0]
    resposta(ctx, "rendu").write_text(CERTO)
    assert drill(ctx, "--grade")[0] == 0 and exame(pasta)["nivel"] == 0


def test_o_exercicio_em_curso_so_tem_um_ecra(abre_ctx, casa,  # noqa: F811
                                             relogio, pasta):  # noqa: F811
    """By the list, by the search, by a command and by enter at the start."""
    ctx = abre_ctx()
    comeca(ctx, ["exame/020-first_word", *PRIMEIROS[1:]])
    lista = ctx.track("exame/02")
    pagina, n = divmod([e.id for e in lista].index(PRIMEIROS[0]), 10)
    caminhos = {
        "lista": (screens.EcraRank("02"), ["3", *["n"] * pagina, str(n + 1)]),
        "procura": (screens.Home(), ["/first_word", "1"]),
        "início": (screens.Home(), [""]),
        "comando": (exercicio.abre(ctx, ctx.by_id[PRIMEIROS[0]]), []),
    }
    for nome, (ecra, teclas) in caminhos.items():
        vt = desenha(ctx, ecra, teclas)[-1]
        assert vt.onde("~/ft42-rendu/exam-1/first_word/first_word.c"), nome
        assert vt.onde("finish terminar o exame") \
            and not vt.onde("h pista"), nome
        assert respostas.em_subject(pasta)[1].parts[-3] == "exam-1", nome
    #: And after it, the training again.
    prova.Prova.le(pasta).termina()
    vt = desenha(ctx, screens.Home(), ["/first_word", "1"])[-1]
    assert vt.onde("~/ft42-rendu/rendu/first_word") and vt.onde("h pista")


def test_sem_ajuda_no_exercicio_em_curso(abre_ctx, casa, relogio,  # noqa: F811
                                         drill, pasta, capsys,  # noqa: F811
                                         monkeypatch):
    """By no key, word, search, list or command, and not on passing; not even
    with three failures from before, that show the solution in the training."""
    eid, carrega = PRIMEIROS[0], cpack.load_c_pack
    #: In the pack, so that the search and the commands have them too.
    monkeypatch.setattr(cpack, "load_c_pack", lambda: [
        e if e.id != eid else replace(
            e, hints=("SENTINELA pista",) * 3, solution="SENTINELA solução",
            explanation="SENTINELA explicação") for e in carrega()])
    ctx = abre_ctx()
    for _ in range(4):
        ctx.progress.record(eid, passed=False)
    comeca(ctx)
    no_exame(ctx)
    responde(ctx, ERRADO)

    vistos = []
    teclas = [c for c in string.ascii_lowercase + string.digits
              if c not in "eqmb"]
    palavras = ["pista", "hint", "solução", "solution", "sentinela", "ajuda",
                "biblioteca", "skip", "saltar", "next", "status", "?"]
    for tecla in ("", *teclas, *palavras):
        for depois in ("", "n"):
            vistos += no_exame(ctx, tecla, depois)
    #: In small letters, or what was typed would be found on the screen.
    for procura in ("sentinela", "first_word"):
        vistos += desenha(ctx, screens.Home(), [f"/{procura}", "1", "", "n"])
    vistos += desenha(ctx, screens.Track("exame/02", "lista"), ["f", "n"])
    capsys.readouterr()
    for comando in (["list"], ["next"], ["progress"]):
        cli.main(["--db", str(casa / "p.db"), "--no-color", "--no-clear",
                  *comando])
    for args in (["--grade"], ["--status"], ["--exam", "--status"],
                 ["--next"]):
        rendu.cmd_rendu(ctx, build_parser().parse_args(["drill", *args]))
    lido = capsys.readouterr().out
    #: The four from before and one: the same file again is not another.
    assert exame(pasta)["nivel"] == 0 and len(tentativas(ctx)) == 5
    responde(ctx)
    passou = no_exame(ctx, "", "n")
    assert passou[1].onde("✔ Certo: first_word")
    for vt in (*vistos, *passou):
        lido += "\n".join(vt.linhas()) + "\n"
    assert "SENTINELA" not in lido
    #: Down to the end of the statement, where the training has more to say.
    dentro, fora = (desenha(ctx, ecra, rows=200)[0] for ecra in (
        exercicio.abre(ctx, ctx.by_id[PRIMEIROS[1]]),
        exercicio.Exercise(ctx.by_id[PRIMEIROS[1]])))
    assert "nível 2/4" in dentro.linhas()[0]
    #: The training, with the exam running, does not offer them either.
    assert fora.onde("s saltar") and not fora.onde("h  pista") \
        and not dentro.onde("h  pista")
    for ajuda in ("h pista", "ver a solução", "l biblioteca", "s saltar", "sei"):
        for vt in passou:
            assert not vt.onde(ajuda), ajuda
    assert ctx.progress._conn.execute(
        "SELECT count(*) FROM revealed").fetchone()[0] == 0

    #: Trained, once the exam is over: that is what the sentinels are for.
    prova.Prova.le(pasta).termina()
    for falhas, tecla, ajuda in ((1, "h", "pista"), (2, "y", "solução")):
        for _ in range(falhas):
            ctx.progress.record(eid, passed=False)
        vt = desenha(ctx, exercicio.abre(ctx, ctx.by_id[eid]),
                     [*({"h", tecla} - {tecla}), tecla])[-1]
        assert vt.onde(f"SENTINELA {ajuda}")


def test_um_ja_resolvido_e_um_como_os_outros(abre_ctx, relogio,  # noqa: F811
                                             pasta):
    """The draw does not look at what is solved. One solved in the training,
    with its solution already seen, gives the very same screens as before:
    at the start, at each key, on failing and on going up to another one."""
    ctx = abre_ctx()
    teclas = ["", "h", "s", "l", "k", "y", lambda: responde(ctx, ERRADO), "",
              lambda: responde(ctx), "", "h", "k", "",
              lambda: responde(ctx, ERRADO), "", lambda: responde(ctx), ""]

    def faz():
        comeca(ctx)
        antes = len(tentativas(ctx))
        vistos = no_exame(ctx, *teclas, rows=60)
        assert exame(pasta)["nivel"] == 2, "passou sem se corrigir"
        assert len(tentativas(ctx)) - antes == 4
        prova.Prova.le(pasta).termina()
        return ["\n".join(vt.linhas()) for vt in vistos]

    por_resolver = faz()
    for eid in PRIMEIROS:
        for passou in (False, False, False, False, True):
            ctx.progress.record(eid, passed=passou)
        ctx.progress.mark_revealed(eid)
        treino = respostas.resposta(pasta, ctx.by_id[eid])
        treino.parent.mkdir(parents=True, exist_ok=True)
        treino.write_text(CERTO)
    resolvidos = faz()
    assert resolvidos == [tela.replace("exam-1", "exam-2")
                          for tela in por_resolver]
    assert "Ainda não há resposta" in resolvidos[1]
    assert "exam-2/union/union.c" in resolvidos[8]
    assert "Ainda não há resposta" in resolvidos[11]
    assert "resolvido," not in "".join(resolvidos)


def test_as_teclas_do_exame_sao_uma_lista(abre_ctx, relogio,  # noqa: F811
                                          pasta):
    """Every action there is, as if it had a key: a help one that `Exercise`
    gets some day does not work here because somebody forgot."""
    ctx = abre_ctx()
    antes = comeca(ctx)
    ecra = exercicio.abre(ctx, ctx.by_id[PRIMEIROS[0]])
    assert [k.key for k in ecra.extra_keys()] == ["", "finish"]
    for acao in (*keys.Act, 1):
        if acao in (keys.Act.DEFAULT, keys.Act.FINISH, keys.Act.EDIT):
            continue
        passo = ecra.on_key(ctx, acao)
        assert passo.outcome is nav.Outcome.STAY and passo.screen is None
        assert "A resposta não se escreve aqui" in passo.message, acao
    assert (ecra.revealed, ecra.pedida, ecra.explicacao) == (False, False, "")
    assert exame(pasta) == antes and ctx.saltou is None
    assert not ctx.progress.declarations()


# ===========================================================================
#  In the middle
# ===========================================================================


@COMO
def test_nos_55_ve_se_tudo_sem_rolar(abre_ctx, relogio, pasta,  # noqa: F811
                                     lang):
    """On opening and after failing: the file, what to press, the level, the
    time left and the hour it ends, on 24 lines."""
    ctx = abre_ctx(lang)
    fim = comeca(ctx)["fim"]
    for n, e in enumerate(ctx.track("exame/02")):
        exame(pasta, exercicios=[e.id] * 4, nivel=n % 4)
        alvo = pasta / "exam-1" / e.title / e.filename
        ctx.pasta = pasta
        with mock.patch("test_cartao.caminho", lambda e: (
                f"~/ft42-rendu/exam-1/{e.title}/{e.filename}")):
            aberto, = desenha(ctx, exercicio.abre(ctx, e))
            confere_ao_abrir(aberto, e)
            alvo.write_text(ERRADO)
            falhou = desenha(ctx, exercicio.abre(ctx, e), [""])[-1]
            confere_a_falha(falhou, e)
        for vt in (aberto, falhou):
            veem_se(vt, f"{n % 4 + 1}/4", "3h00", fim)


@COMO
@pytest.mark.parametrize("cols", [40, 57, 80, 120])
def test_os_ecras_do_exame_em_qualquer_largura(
        abre_ctx, relogio, pasta, lang, cols):  # noqa: F811
    """Nothing wider than the terminal, and the header with the four things."""
    ctx = abre_ctx(lang)
    vistos = desenha(ctx, exercicio.AntesDoExame("02"), [""], cols=cols, rows=60)
    dados = exame(pasta, exercicios=["exame/020-search_and_replace"] * 4)
    relogio.agora += 60 * 61
    dentro = no_exame(ctx, lambda: responde(ctx, ERRADO), "", "finish", "next",
                      "abacaxi", "?", "b", lambda: responde(ctx), "",
                      cols=cols, rows=60)
    for vt in dentro:
        veem_se(vt, "/4", "1h59", dados["fim"])
    vistos += dentro
    vistos += desenha(ctx, screens.EcraRank("02"), ["2", "finish", "y"], cols=cols,
                      rows=60)
    comeca(ctx)
    vistos += desenha(ctx, screens.Home(), cols=cols, rows=60)
    vistos += no_exame(ctx, lambda: responde(ctx), "finish", "y", "1", "b", "1",
                       cols=cols, rows=60)
    assert len(vistos) > 15
    for vt in vistos:
        assert vt.rolou == 0
        for linha in vt.linhas():
            assert display_width(linha) <= cols and "**" not in linha


def test_finish_e_outra_coisa_nao_termina(abre_ctx, relogio, pasta,  # noqa: F811
                                     monkeypatch):
    """Only the very next key confirms: after any other one, `y` is no longer
    an answer.
    Also the ones the screen never sees, like scrolling or the help."""
    ctx = abre_ctx()
    monkeypatch.setenv("VISUAL", "/bin/true")
    antes = comeca(ctx)
    for outra in (["n"], ["p"], [""], ["x"], ["7"], ["next"], ["grademe"],
                  ["abacaxi"], ["e"], [terminal.BAIXO], ["?"], ["t"],
                  ["b"], ["q"], ["/first_word"]):
        *_, vt = no_exame(ctx, "finish", *outra, "y", "finish")
        assert "Terminar o exame?" in no_fundo(vt), outra
        assert exame(pasta) == antes, outra


def test_as_palavras_do_rendu(abre_ctx, relogio, pasta):  # noqa: F811
    """Whoever comes from the examshell types them; none is a dead end."""
    ctx = abre_ctx()
    antes = comeca(ctx)
    for palavra in ("next", "Next", "seguinte", "suivant"):
        *_, vt = no_exame(ctx, palavra)
        assert "No exame não se salta" in no_fundo(vt), palavra
        assert "Para o terminar, escreve finish" in no_fundo(vt)
    *_, vt = no_exame(ctx, "int main(void)")
    assert "A resposta não se escreve aqui" in no_fundo(vt)
    assert exame(pasta) == antes and tentativas(ctx) == []
    responde(ctx, ERRADO)
    no_exame(ctx, "GradeMe")
    assert len(tentativas(ctx)) == 1


def test_grade_a_meio_do_ecra_aberto(abre_ctx, relogio, drill,  # noqa: F811
                                     pasta):  # noqa: F811
    """`:!ft42 drill --grade` in vim, with this screen open: enter goes to the
    right exercise, without grading the one that has already passed."""
    ctx = abre_ctx()
    comeca(ctx)

    def grade():
        responde(ctx)
        assert drill(ctx, "--grade")[0] == 0

    aberto, a_seguir = no_exame(ctx, grade, "")
    assert aberto.onde("first_word.c")
    assert a_seguir.onde("~/ft42-rendu/exam-1/union/union.c")
    veem_se(a_seguir, "nível 2/4", "3h00", exame(pasta)["fim"])
    assert "O exame está agora no nível 2, union" in no_fundo(a_seguir)
    assert certas(ctx) == PRIMEIROS[:1] and len(tentativas(ctx)) == 1
    #: Coming back to an old screen of it, too.
    *_, vt = no_exame(ctx, "/first_word", grade, "b")
    assert vt.onde("hidenp.c") and caminho(vt).count("›") == 2
    #: And if it ended there, any key shows the result.
    for tecla in ("", "e", "finish", "9"):
        vt = no_exame(ctx, lambda: prova.Prova.le(pasta).termina(), tecla)[-1]
        e_o_resultado(vt, "terminado", "2/4")
        exame(pasta, acabou=0)


def test_o_ficheiro_do_exame_desaparece(abre_ctx, relogio,  # noqa: F811
                                        pasta):
    """Deleted with the screen open: the exam is the one on the screen, and
    passing writes it again."""
    ctx = abre_ctx()
    comeca(ctx)

    def apaga():
        responde(ctx)
        (pasta / ".exame.json").unlink()

    vt = no_exame(ctx, apaga, "")[-1]
    assert vt.onde("exam-1/union/union.c") and exame(pasta)["nivel"] == 1


# ===========================================================================
#  The end: three ways, one screen
# ===========================================================================


def test_enter_depois_da_hora_leva_ao_resultado(
        abre_ctx, relogio, pasta):  # noqa: F811
    """It grades nothing and spends no attempt; and `b` goes on from there."""
    ctx = abre_ctx()
    fim = comeca(ctx)["fim"]
    no_exame(ctx)
    responde(ctx)

    def hora():
        relogio.agora = fim

    for tecla in ("", "e", "finish", "b", "q", "x", "?"):
        exame(pasta, acabou=0)
        relogio.agora = fim - 60
        *_, vt, volta = no_exame(ctx, hora, tecla, "b")
        e_o_resultado(vt, "tempo", "0/4, em 3h00")
        assert vt.onde("Ficaste no nível 1, em first_word.")
        assert caminho(volta) == "ft42 › Rank 02"
        assert "faltam" not in volta.linhas()[0]
        assert exame(pasta)["acabou"] == fim and tentativas(ctx) == []
    assert (pasta / "exam-1/first_word/first_word.c").read_text() == CERTO


def test_passar_o_quarto_nivel_leva_ao_resultado(
        abre_ctx, relogio, pasta):  # noqa: F811
    ctx = abre_ctx()
    comeca(ctx)
    relogio.agora += 90 * 60
    certo = lambda: responde(ctx)  # noqa: E731
    _, dois, tres, quatro, vt, volta = no_exame(
        ctx, certo, "", certo, "", certo, "", certo, "", "b")
    for n, passo in enumerate((dois, tres, quatro), 2):
        assert passo.linhas()[2].startswith(" ✔ Certo: ")
        assert passo.linhas()[0].count(f"nível {n}/4")
    e_o_resultado(vt, "completo", "4/4, em 1h30")
    assert vt.onde("✔ Certo: rostring") and not vt.onde("Ficaste")
    assert caminho(volta) == "ft42 › Rank 02"
    assert exame(pasta)["acabou"] == relogio.agora


def test_finish_confirmado_leva_ao_resultado(abre_ctx, relogio,  # noqa: F811
                                        pasta):
    ctx = abre_ctx()
    comeca(ctx)
    relogio.agora += 40 * 60
    _, dois, pergunta, vt, volta = no_exame(
        ctx, lambda: responde(ctx), "", "finish", "y", "b")
    assert "Passaste 1/4 e ainda tens 2h20" in no_fundo(pergunta)
    assert pergunta.onde("~/ft42-rendu/exam-1/union/union.c")
    e_o_resultado(vt, "terminado", "1/4, em 40 min")
    assert vt.onde("Ficaste no nível 2, em union.") and not vt.onde("✔")
    assert not any(c in "\n".join(vt.linhas()) for c in ("100", "%", "nota"))
    assert caminho(volta) == "ft42 › Rank 02"
    assert exame(pasta)["acabou"] == relogio.agora
    #: Another one, from the result: it asks for the enter that starts it.
    *_, outro, dentro = desenha(ctx, exercicio.ResultadoExame(
        prova.Prova.le(pasta)), ["2", ""])
    assert outro.onde("Exame do rank 02") == 3 and dentro.onde("exam-2/")


def devagar(monkeypatch, relogio, acaba: float) -> None:  # noqa: F811
    """Grading that ends at `acaba`."""
    class Devagar(Corretor):
        def check(self, answer):
            relogio.agora = acaba
            return super().check(answer)

    monkeypatch.setattr(app.Context, "runner_for", lambda _, e: Devagar(e))


@pytest.mark.parametrize("texto, niveis", [(CERTO, "1/4"), (ERRADO, "0/4")])
def test_corrigida_a_tempo_e_acabada_depois(
        abre_ctx, relogio, pasta, monkeypatch, texto, niveis):  # noqa: F811
    """What counts is when enter was pressed; and the result says how that last
    answer went, because its own screen is gone."""
    ctx = abre_ctx()
    fim = comeca(ctx)["fim"]
    no_exame(ctx)
    responde(ctx, texto)
    relogio.agora = fim - 2

    devagar(monkeypatch, relogio, fim + 10)
    vt = no_exame(ctx, "")[-1]
    e_o_resultado(vt, "tempo", f"{niveis}, em 3h00")
    assert len(tentativas(ctx)) == 1
    if texto is CERTO:
        assert vt.onde("✔ Certo: first_word")
    else:
        assert "entregue a tempo, não passou. caso 1" in no_fundo(vt)


def test_o_tempo_acaba_por_cima_do_treino(abre_ctx, relogio,  # noqa: F811
                                          pasta, monkeypatch):
    """The answer given at that moment counted; the result comes on top of it,
    once, and `v` goes back to the training. What was typed ahead is not an
    answer to a screen nobody had seen."""
    ctx = abre_ctx()
    descartou, ditos = [], []
    monkeypatch.setattr(terminal, "descarta_teclas",
                        lambda: descartou.append(1))
    fim = comeca(ctx)["fim"]
    e = ctx.by_id["shell/003"]

    def hora():
        relogio.agora = fim + 1

    with abertos(screens.Track("shell", "shell"), exercicio.abre(ctx, e)):
        _, vt, volta, outra = desenha(ctx, screens.Home(), [
            hora, CERTO.strip(), lambda: ditos.append(ctx.ao_sair), "b",
            ERRADO.strip()])
    e_o_resultado(vt, "tempo", "0/4")
    assert caminho(vt).count("›") == 3
    assert certas(ctx) == ["shell/003"] and len(descartou) == 1
    assert ditos == ["As respostas do exame estão em:\n"
                     "  ~/ft42-rendu/exam-1"]
    assert volta.onde("✔ Certo: ") and not outra.onde("O tempo acabou")
    assert exame(pasta)["acabou"] == fim

    #: A hint asked for at that moment is about the training, and waits there.
    exame(pasta, acabou=0)
    relogio.agora = fim - 5
    with abertos(exercicio.abre(ctx, ctx.by_id["make/007"])):
        _, vt, volta, _, outra = desenha(ctx, screens.Home(), [
            hora, "h", "b", "?", "b"])
    e_o_resultado(vt, "tempo", "0/4")
    assert not no_fundo(vt) and volta.onde(" Pista")
    assert volta.onde("Tens a pista aqui em baixo") == 3
    assert outra.onde(" Pista"), "fica até à resposta seguinte"


# ===========================================================================
#  The editor
# ===========================================================================


def comeca_no_terminal(casa, pasta, *linhas):  # noqa: F811
    """The exam on a real terminal, with an editor that does `linhas`."""
    with app.Context(casa / "x.db", lang="pt") as ctx:
        prova.Prova.comeca(ctx, pasta, "02", 180)
        exame(pasta, exercicios=PRIMEIROS)
        solucao = ctx.by_id[PRIMEIROS[0]].solution
    (casa / "certo").write_text(solucao)
    ed = programa(casa / "os meus", "ed-falso", *linhas)
    s = ft42("--lang", "pt", "exam", home=casa,
             extra={"VISUAL": shlex.quote(str(ed))})
    s.le()
    assert s.linha("")
    return s


def test_e_no_exame(casa, pasta):  # noqa: F811
    """The right file, no attempt spent, and enter grades it there."""
    with comeca_no_terminal(casa, pasta, 'pwd > "$HOME/diz"',
                            'cp "$HOME/certo" "$1"') as s:
        assert s.vt.onde("e abrir no ed-falso")
        s.linha("e")
        assert (casa / "diz").read_text().strip() \
            == str(pasta / "exam-1/first_word")
        assert exame(pasta)["nivel"] == 0 and not no_fundo(s.vt)
        s.linha("", limite=60)
        assert s.vt.onde("✔ Certo: first_word")
        assert s.vt.onde("~/ft42-rendu/exam-1/union/union.c")
        veem_se(s.vt, "nível 2/4", "2h59", exame(pasta)["fim"])
        s.linha("q")
        assert s.fecha() == 0
    assert not (pasta / "rendu").exists()


def test_a_hora_acaba_com_o_editor_aberto(casa, pasta):  # noqa: F811
    """The editor stays open until the person closes it. Then the result, with
    no attempt spent and the file as it was saved."""
    muda = ('sed -i "s/\\"fim\\": [0-9.]*/\\"fim\\": 1000000000/;'
            's/\\"inicio\\": [0-9.]*/\\"inicio\\": 999990000/" '
            f'"{pasta}/.exame.json"')
    with comeca_no_terminal(casa, pasta, 'echo "a meio" > "$1"', muda,
                            'echo "mais uma linha" >> "$1"') as s:
        s.linha("e")
        e_o_resultado(s.vt, "tempo", "0/4, em 2h46")
        s.linha("b")
        assert caminho(s.vt) == "ft42 › Rank 02"
        s.linha("q")
        assert s.fecha() == 0
    assert (pasta / "exam-1/first_word/first_word.c").read_text() \
        == "a meio\nmais uma linha\n"
    assert exame(pasta)["acabou"] == exame(pasta)["fim"]
    with app.Context(casa / ".ft42/progress.db", lang="pt") as ctx:
        assert tentativas(ctx) == []


# ===========================================================================
#  A full disk
# ===========================================================================


@pytest.fixture
def disco(monkeypatch):
    """Fills up and empties the disk, for the exam's file."""
    ha_espaco = prova.grava

    def cheio(alvo, _):
        raise OSError(28, os.strerror(28), str(alvo))

    class Disco:
        def enche(self):
            monkeypatch.setattr(prova, "grava", cheio)

        def esvazia(self):
            monkeypatch.setattr(prova, "grava", ha_espaco)

    return Disco()


@COMO
def test_disco_cheio_nao_fecha_o_exame(abre_ctx, relogio, pasta,  # noqa: F811
                                       disco, lang):
    """It passed and could not be written down: it says so, stays, and with
    space enter takes it, without grading again."""
    ctx = abre_ctx(lang)
    comeca(ctx)
    no_exame(ctx)
    responde(ctx)
    passou, porque, enter = {
        "pt": ("✔ Certo: first_word", "não consegui gravar o exame",
               "carrega enter"),
        "en": ("✔ Correct: first_word", "could not save the exam",
               "press enter"),
        "fr": ("✔ Juste : first_word", "impossible d'enregistrer l'examen",
               "appuie sur entrée")}[lang]
    disco.enche()
    _, *cheios, fora = no_exame(ctx, "", "", "finish", "e", "n", "b")
    for vt in cheios[:4]:
        cartao = " ".join(" ".join(vt.linhas()[2:12]).split())
        assert passou in cartao and porque in cartao and enter in cartao
        assert "exame.json" in cartao and vt.rolou == 0
    assert caminho(fora).endswith("› Rank 02"), "`b` sai sempre"
    assert exame(pasta)["nivel"] == 0 and len(tentativas(ctx)) == 1

    disco.esvazia()
    vt = no_exame(ctx, disco.enche, "", disco.esvazia, "")[-1]
    assert vt.onde("exam-1/union/union.c") and exame(pasta)["nivel"] == 1
    assert len(tentativas(ctx)) == 2


def test_disco_cheio_e_o_tempo_acaba(abre_ctx, relogio, pasta,  # noqa: F811
                                     disco):
    """The level passed in time is not lost with the clock, and the result is
    shown all the same, once."""
    ctx = abre_ctx()
    fim = comeca(ctx)["fim"]
    no_exame(ctx)
    responde(ctx)

    def hora():
        relogio.agora = fim + 1

    *_, por_gravar, fora, resultado = no_exame(
        ctx, disco.enche, "", hora, "", "b", disco.esvazia, "2")
    assert por_gravar.onde("não consegui gravar o exame")
    exame(pasta, acabou=0)
    relogio.agora = fim - 5
    vt = no_exame(ctx, disco.enche, "", hora, "", disco.esvazia, "")[-1]
    e_o_resultado(vt, "tempo", "1/4")
    assert exame(pasta)["nivel"] == 1

    exame(pasta, acabou=0)
    relogio.agora = fim - 5
    disco.enche()
    antes = (pasta / ".exame.json").read_bytes()
    _, vt, volta, dentro, inicio = no_exame(ctx, hora, "", "b", "2", "")
    e_o_resultado(vt, "tempo", "1/4")
    assert caminho(volta) == "ft42 › Rank 02"
    #: And a new one does not start half done.
    assert dentro.onde("Exame do rank 02") == 3 and caminho(inicio) \
        == caminho(dentro)
    assert "Não consegui usar" in no_fundo(inicio)
    assert (pasta / ".exame.json").read_bytes() == antes


def test_o_disco_enche_depois_de_gravar_o_nivel(
        abre_ctx, relogio, pasta, disco, monkeypatch):  # noqa: F811
    """Passed on time, graded after the hour, and the end could not be noted
    down: one result, and not one on top of the other."""
    ctx = abre_ctx()
    fim = comeca(ctx)["fim"]
    no_exame(ctx)
    responde(ctx)
    relogio.agora = fim - 2
    devagar(monkeypatch, relogio, fim + 10)
    grava = prova.grava

    def enche_a_seguir(alvo, texto):
        grava(alvo, texto)
        disco.enche()

    monkeypatch.setattr(prova, "grava", enche_a_seguir)
    _, vt, volta = no_exame(ctx, "", "b")
    e_o_resultado(vt, "tempo", "1/4")
    assert vt.onde("✔ Certo: first_word")
    assert caminho(volta) == "ft42 › Rank 02"
    assert exame(pasta)["acabou"] == 0, "não coube"


def test_disco_cheio_ao_terminar(abre_ctx, relogio, pasta,  # noqa: F811
                                 disco):
    """It stays, still asked: the same `y` ends it when there is space."""
    ctx = abre_ctx()
    comeca(ctx)
    _, _, cheio, vt = no_exame(ctx, disco.enche, "finish", "y", disco.esvazia,
                                "y")
    assert "Não consegui usar" in no_fundo(cheio)
    assert cheio.onde("y terminar o exame")
    e_o_resultado(vt, "terminado", "0/4")
    comeca(ctx)
    disco.enche()
    *_, cheio, vt = desenha(ctx, exercicio.AntesDoExame("02"),
                            ["finish", "y", disco.esvazia, "y"])
    assert cheio.onde("y  terminar o exame") == 4 and "Não consegui usar" in no_fundo(cheio)
    assert vt.onde("enter  começar o exame") == 4 and exame(pasta)["acabou"]


# ===========================================================================
#  The commands
# ===========================================================================


def test_exam_status_e_grade_nao_comecam(abre_ctx, relogio,  # noqa: F811
                                         drill, pasta):  # noqa: F811
    """Asking how it is going started a clock of three hours."""
    ctx = abre_ctx()
    for args, codigo in ((["--status"], 1), (["--grade"], 2)):
        saiu = drill(ctx, "--exam", *args)
        assert saiu[0] == codigo and "Não há nenhum exame a decorrer" in saiu[1]
        assert "ft42 exam --rank 02" in saiu[1] and "faltam" not in saiu[1]
        assert not pasta.exists()
    #: With one, they show it and grade it.
    comeca(ctx)
    codigo, saiu = drill(ctx, "--exam", "--status")
    assert codigo == 0 and "first_word, nível 1/4" in saiu
    assert drill(ctx, "--exam", "--grade")[0] == 2
    responde(ctx)
    assert drill(ctx, "--exam", "--grade")[0] == 0
    assert exame(pasta)["nivel"] == 1
    #: And one that is over is not one.
    prova.Prova.le(pasta).termina()
    for args, codigo in ((["--status"], 1), (["--grade"], 2)):
        assert drill(ctx, "--exam", *args)[0] == codigo
    assert exame(pasta)["respostas"] == "exam-1"


def test_drill_no_meio_do_exame_abre_o_ecra(abre_ctx, casa,  # noqa: F811
                                            relogio, pasta):  # noqa: F811
    """`ft42 drill`, with `subject/` of the exam: it is what is in front of the
    person, and there is one place to do it."""
    ctx = abre_ctx()
    comeca(ctx)
    no_exame(ctx)
    vistos = []

    def corre(ctx, root, clear=True, abertos_=()):
        with abertos(*abertos_):
            vistos.extend(desenha(ctx, root))
        return 0

    with mock.patch.object(app, "run", corre):
        rendu.cmd_rendu(ctx, build_parser().parse_args(["drill"]))
    assert vistos[0].onde("~/ft42-rendu/exam-1/first_word/first_word.c")
    assert caminho(vistos[0]).startswith("ft42 › Exame do rank 02 › ")


# ===========================================================================
#  Leaving, and coming back
# ===========================================================================


@pytest.mark.parametrize("tecla", ["q\r", "\x03"], ids=["q", "Ctrl-C"])
def test_o_aviso_fica_no_terminal(casa, pasta, tecla):  # noqa: F811
    """After the screens are gone: where the answer goes, how long is left,
    until when, and how to go back. From the exam and from the menu."""
    with comeca_no_terminal(casa, pasta, "true") as s:
        assert s.tecla(tecla) is False and s.fecha() == 0
        ficou = [linha for linha in s.vt.linhas() if linha]
    antes = exame(pasta)
    fim = time.strftime("%H:%M", time.localtime(antes["fim"]))
    volta = [f"O exame continua a contar: faltam 2h59, acaba às {fim}.",
             "Para voltares a ele:", "  ft42 exam --rank 02"]
    assert ficou == ["Ficaste em first_word. A resposta escreve-se em:",
                     "  ~/ft42-rendu/exam-1/first_word/first_word.c", *volta]
    with ft42("--lang", "pt", home=casa) as s:
        s.le()
        assert s.tecla(tecla) is False and s.fecha() == 0
        assert [linha for linha in s.vt.linhas() if linha] == volta
    assert exame(pasta) == antes


def test_voltar_da_a_mesma_hora(casa, pasta):  # noqa: F811
    """What the notice says to do, done: `ft42`, and enter. The same exercise,
    with what was written, and the same hour."""
    with comeca_no_terminal(casa, pasta, 'echo "a meio" > "$1"') as s:
        s.linha("e")
        s.linha("q")
        ficou = "\n".join(s.vt.linhas())
        assert s.fecha() == 0
    antes, respostas = exame(pasta), somas(pasta / "exam-1")
    with ft42("--lang", "pt", home=casa) as s:
        s.le()
        assert s.vt.onde("Exame a decorrer: first_word") == 3
        veem_se(s.vt, "nível 1/4", "2h59", antes["fim"])
        s.linha("")
        veem_se(s.vt, "nível 1/4", "2h59", antes["fim"])
        assert s.vt.linhas()[0].split()[-1] in ficou
        assert s.vt.onde("~/ft42-rendu/exam-1/first_word/first_word.c")
        s.linha("q")
        assert s.fecha() == 0
    assert (exame(pasta), somas(pasta / "exam-1")) == (antes, respostas)


@COMO
def test_no_inicio_o_exame_vem_primeiro(abre_ctx, relogio, pasta,  # noqa: F811
                                        lang):
    """In the middle of another exercise too; and once it is over, what is on
    top is that one again."""
    ctx = abre_ctx(lang)
    mini = ctx.by_id["make/007"]
    desenha(ctx, exercicio.abre(ctx, mini))
    dados = comeca(ctx)
    diz = {"pt": "voltar ao exame", "en": "back to the exam",
           "fr": "revenir à l'examen"}
    for _ in range(2):
        inicio, dentro = desenha(ctx, screens.Home(), [""])
        assert inicio.onde(f"enter  {diz[lang]}") == 4 and inicio.rolou == 0
        assert inicio.linhas()[2].endswith(": first_word")
        veem_se(inicio, "1/4", "3h00", dados["fim"])
        assert not inicio.onde(mini.title)
        assert dentro.onde("~/ft42-rendu/exam-1/first_word/first_word.c")
        veem_se(dentro, "1/4", "3h00", dados["fim"])
        desenha(ctx, exercicio.abre(ctx, mini))
    prova.Prova.le(pasta).termina()
    inicio, dentro = desenha(ctx, screens.Home(), [""])
    assert inicio.onde(mini.title) and not inicio.onde(diz[lang][:15])
    assert dentro.onde("~/ft42-rendu/rendu/make-007/Makefile")


@COMO
def test_o_que_se_diz_ao_sair(abre_ctx, relogio, pasta, capsys,  # noqa: F811
                              lang):
    """Of the training, of an exam that goes on, and of one that ended while
    nobody looked. Never two ways back, one of them wrong."""
    ctx = abre_ctx(lang)

    def diz():
        capsys.readouterr()
        rendu.despede(ctx)
        saiu = capsys.readouterr().out
        assert len(re.findall("^  ft42 ", saiu, re.M)) <= 1, saiu
        #: The folder of the test can be a long one.
        assert all(display_width(linha) <= 80 for linha in saiu.splitlines()
                   if str(pasta) not in linha), saiu
        return saiu.splitlines()

    assert diz() == []
    desenha(ctx, exercicio.abre(ctx, ctx.by_id["make/007"]))
    onde, ficheiro, *volta = diz()
    assert ctx.by_id["make/007"].title in onde
    assert ficheiro == "  ~/ft42-rendu/rendu/make-007/Makefile"
    assert volta == [{"pt": "Para voltares:", "en": "To come back:",
                      "fr": "Pour revenir :"}[lang],
                     "  ft42 shell make/007"]

    fim = comeca(ctx)["fim"]
    hora = time.strftime("%H:%M", time.localtime(fim))
    relogio.agora += 50 * 60
    dito, o_ficheiro, *exame_continua = diz()
    o_comando = "  ft42 exam --rank 02"
    assert (dito, o_ficheiro) == (onde, ficheiro)
    assert exame_continua == {
        "pt": [f"O exame continua a contar: faltam 2h10, acaba às {hora}.",
               "Para voltares a ele:", o_comando],
        "en": [f"The exam is still running: 2h10 left, it ends at {hora}.",
               "To go back to it:", o_comando],
        "fr": [f"L'examen continue : il reste 2h10, fin à {hora}.",
               "Pour y revenir :", o_comando]}[lang]

    relogio.agora = fim + 1
    acabou = "\n".join(diz())
    assert {"pt": "O tempo acabou", "en": "Time is up",
            "fr": "Le temps est écoulé"}[lang] in acabou
    assert "0/4" in acabou and str(pasta / "exam-1") in acabou.replace("'", "")
    assert exame(pasta)["acabou"] == fim, "ficou visto"
    assert diz() == [onde, ficheiro, *volta]


def test_sair_do_resultado_nao_manda_voltar(abre_ctx, relogio,  # noqa: F811
                                            capsys):
    """There is nothing to go back to: only where the answers are."""
    ctx = abre_ctx()
    comeca(ctx)
    no_exame(ctx, "finish", "y")
    capsys.readouterr()
    rendu.despede(ctx)
    assert capsys.readouterr().out.splitlines() == [
        "As respostas do exame estão em:", "  ~/ft42-rendu/exam-1"]


def test_noutra_pasta_o_aviso_da_o_comando(abre_ctx, casa, relogio,  # noqa: F811
                                           capsys):
    """`ft42` alone looks at the usual folder, and would not find it."""
    ctx = abre_ctx()
    ctx.pasta = casa / "os meus"
    desenha(ctx, exercicio.abre(ctx, ctx.by_id["make/007"]))
    capsys.readouterr()
    rendu.despede(ctx)
    *_, volta, comando = capsys.readouterr().out.splitlines()
    quem = shlex.quote(str(ctx.pasta))
    assert (volta, comando) == ("Para voltares:", f"  ft42 drill --dir {quem}")
    comeca(ctx)
    rendu.despede(ctx)
    *_, volta, comando = capsys.readouterr().out.splitlines()
    assert volta == "Para voltares a ele:"
    assert comando == f"  ft42 drill --exam --rank 02 --dir {quem}"
    #: And it does go back to it.
    vistos = []

    def corre(ctx, root, clear=True, abertos_=()):
        with abertos(*abertos_):
            vistos.extend(desenha(ctx, root, [""], cols=400))
        return 0

    with mock.patch.object(app, "run", corre):
        rendu.cmd_rendu(ctx, build_parser().parse_args(
            shlex.split(comando)[1:]))
    assert vistos[-1].onde(f"{ctx.pasta.name}/exam-1/first_word") \
        or vistos[-1].onde("exam-1/first_word/first_word.c")


# ===========================================================================
#  Practising the one it stopped at
# ===========================================================================


@pytest.mark.parametrize("havia", [None, b"", b"a minha\n", "atalho"])
@pytest.mark.parametrize("escrita", [None, b"do exame \xff\n"])
def test_levar_para_treino_nunca_escreve_por_cima(
        abre_ctx, relogio, pasta, havia, escrita):  # noqa: F811
    """The exam's answer goes to `rendu/` as it is, only if there is none
    there: an empty one, or a link to nowhere, is the person's too."""
    ctx = abre_ctx()
    comeca(ctx)
    p, eid = prova.Prova.le(pasta), PRIMEIROS[0]
    do_exame, alvo = resposta(ctx), resposta(ctx, "rendu")
    if escrita is not None:
        do_exame.parent.mkdir(parents=True)
        do_exame.write_bytes(escrita)
    if havia is not None:
        alvo.parent.mkdir(parents=True)
        if havia == "atalho":
            alvo.symlink_to(pasta / "nada")
        else:
            alvo.write_bytes(havia)
    levou = respostas.leva_para_treino(ctx, p, eid)
    assert levou == (havia is None and escrita is not None)
    if havia == "atalho":
        assert alvo.is_symlink() and not (pasta / "nada").exists()
    elif havia is not None:
        assert alvo.read_bytes() == havia
    else:
        assert (alvo.read_bytes() if alvo.exists() else None) == escrita
    if escrita is not None:
        assert do_exame.read_bytes() == escrita
        #: And a second time finds the first one there.
        assert not respostas.leva_para_treino(ctx, p, eid)
    assert not list(pasta.rglob(".first_word*")), "ficou lixo"


def test_levar_para_treino_no_ultimo_instante(abre_ctx, relogio,  # noqa: F811
                                              pasta, monkeypatch):
    """Created by the person between looking and writing; and a full disk."""
    ctx = abre_ctx()
    comeca(ctx)
    no_exame(ctx)
    p = prova.Prova.le(pasta)
    responde(ctx, "do exame\n")
    alvo, liga = resposta(ctx, "rendu"), os.link

    def cria_antes(de, para, **como):
        alvo.write_text("a minha\n")
        return liga(de, para, **como)

    with monkeypatch.context() as m:
        m.setattr(os, "link", cria_antes)
        assert respostas.leva_para_treino(ctx, p, PRIMEIROS[0]) is False
    assert alvo.read_text() == "a minha\n"
    alvo.unlink()

    def cheio(_):
        raise OSError(28, os.strerror(28))

    with monkeypatch.context() as m:
        m.setattr(os, "fsync", cheio)
        with pytest.raises(OSError) as erro:
            respostas.leva_para_treino(ctx, p, PRIMEIROS[0])
        assert erro.value.filename == str(alvo)
    assert list(alvo.parent.iterdir()) == []


def test_o_ficheiro_como_veio_nao_e_uma_resposta(
        abre_ctx, relogio, pasta, monkeypatch):  # noqa: F811
    """Nothing was written in the exam: nothing to take, and nothing said."""
    monkeypatch.setattr(respostas, "_inicial", lambda _: "int\tmain(void);\n")
    ctx = abre_ctx()
    comeca(ctx)
    no_exame(ctx)
    p = prova.Prova.le(pasta)
    assert resposta(ctx).read_text() == "int\tmain(void);\n"
    assert respostas.leva_para_treino(ctx, p, PRIMEIROS[0]) is False
    assert not (pasta / "rendu").exists()
    treino = no_exame(ctx, "finish", "y", "1")[-1]
    assert treino.onde("~/ft42-rendu/rendu/first_word") \
        and not no_fundo(treino)


@COMO
@pytest.mark.parametrize("havia", [False, True])
def test_do_resultado_ao_treino(abre_ctx, relogio, pasta, lang,  # noqa: F811
                                havia):
    """Whoever ran out of time finds out with two enters whether it was good;
    or is told that there was another answer there, and where this one is."""
    ctx = abre_ctx(lang)
    fim = comeca(ctx)["fim"]
    no_exame(ctx)
    responde(ctx)
    if havia:
        minha = resposta(ctx, "rendu")
        minha.parent.mkdir(parents=True)
        minha.write_text(ERRADO)

    def hora():
        relogio.agora = fim + 1

    *_, vt, treino, depois, volta, outra_vez = no_exame(
        ctx, hora, "", "", "", "b", "")
    treinar = {"pt": "Treinar este exercício", "en": "Practise this exercise",
               "fr": "S'entraîner sur cet exercice"}[lang]
    assert vt.onde(f"1   {treinar}   first_word")
    assert "…" not in "".join(vt.linhas()), "um texto cortado"
    assert vt.onde(f"  enter {ctx.t('tecla.treinar')}  ")
    assert treino.onde("~/ft42-rendu/rendu/first_word/first_word.c")
    dito, falhou = no_fundo(treino), depois.onde("✘")
    assert no_fundo(outra_vez) == dito, "a que levei não é outra"
    if havia:
        assert "~/ft42-rendu/exam-1/first_word/first_word.c" in dito
        assert falhou and certas(ctx) == []
    else:
        assert {"pt": "resposta do exame", "en": "from the exam",
                "fr": "de l'examen"}[lang] in dito
        assert not falhou and certas(ctx) == [PRIMEIROS[0]]
    assert caminho(volta).split(" › ")[-1] == ctx.t("crumb.resultado")
    assert exame(pasta)["nivel"] == 0


def test_do_exame_completo_enter_vai_ao_inicio(abre_ctx,  # noqa: F811
                                               relogio, pasta):
    """Nothing to practise, and one enter too many starts no clock."""
    ctx = abre_ctx()
    comeca(ctx)
    exame(pasta, nivel=3)
    vt, inicio, dentro = no_exame(ctx, lambda: responde(ctx), "", "", "")[1:]
    e_o_resultado(vt, "completo", "4/4")
    assert not vt.onde("Treinar")
    assert vt.onde("1   Fazer outro exame   180 minutos")
    assert caminho(inicio) == "ft42"
    assert dentro.onde("~/ft42-rendu/rendu/")
    assert exame(pasta)["respostas"] == "exam-1"


def test_um_exercicio_que_ja_nao_ha_nao_se_treina(abre_ctx,  # noqa: F811
                                                  relogio, pasta):
    ctx = abre_ctx()
    comeca(ctx)
    exame(pasta, exercicios=["exame/020-saiu"] * 4, acabou=relogio.agora)
    vt, inicio = desenha(ctx, exercicio.ResultadoExame(
        prova.Prova.le(pasta)), [""])
    assert vt.onde("Fazer outro exame") and not vt.onde("Treinar este")
    assert caminho(inicio).endswith("Resultado")


def test_sem_espaco_para_levar_treina_se_na_mesma(
        abre_ctx, relogio, pasta, monkeypatch):  # noqa: F811
    ctx = abre_ctx()
    comeca(ctx)
    no_exame(ctx)
    responde(ctx)

    def cheio(*_):
        raise OSError(28, os.strerror(28), "/ali")

    monkeypatch.setattr(respostas, "leva_para_treino", cheio)
    vt = no_exame(ctx, "finish", "y", "1")[-1]
    assert vt.onde("~/ft42-rendu/rendu/first_word/first_word.c")
    assert "Não consegui usar /ali" in no_fundo(vt)
