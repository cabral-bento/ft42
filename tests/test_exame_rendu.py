"""The exam at `rendu>` and in `--grade` and `--watch`, with an owner of its own.

It shared the session with the training: training erased it, and an answer from
last week in `rendu/` passed in it. What is lost here is somebody's work, so
what is looked at is the files, and not only what was said.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sqlite3
import time

import pytest

from ft42 import app, cli, prova, rendu
from ft42.cli import build_parser
from terminal24 import ft42
from test_cartao import CERTO, ERRADO, Corretor, abre_ctx, casa  # noqa: F401
from test_marcador import disco_cheio

PRIMEIROS = ["exame/020-first_word", "exame/021-union", "exame/022-hidenp",
             "exame/023-rostring"]
COMO = pytest.mark.parametrize("lang", ["pt", "en", "fr"])


class Relogio:
    """The hour is the test's; only it moves it."""

    monotonic = staticmethod(time.monotonic)
    localtime = staticmethod(time.localtime)
    strftime = staticmethod(time.strftime)

    def __init__(self) -> None:
        self.agora = time.time()
        self.dorme = lambda: None

    def time(self) -> float:
        return self.agora

    def sleep(self, _) -> None:
        self.dorme()


@pytest.fixture
def relogio(monkeypatch):
    r = Relogio()
    for modulo in (rendu, prova):
        monkeypatch.setattr(modulo, "time", r)
    return r


@pytest.fixture
def pasta(casa):  # noqa: F811
    return casa / "ft42-rendu"


@pytest.fixture
def drill(capsys, monkeypatch):
    """`ft42 drill <args>`: the code, and what it said on one line.

    `passos` is what is typed at `rendu>`, with functions for what happens
    between one line and the next.
    """
    def corre(ctx, *args, passos=(), chegou=None):
        fila = iter(passos)

        def pergunta(_):
            for passo in fila:
                if isinstance(passo, str):
                    return passo
                passo()
            raise EOFError

        monkeypatch.setattr("builtins.input", pergunta)
        pedido = build_parser().parse_args(["drill", *args])
        if chegou is not None:
            pedido.chegou = chegou
        capsys.readouterr()
        codigo = rendu.cmd_rendu(ctx, pedido)
        assert next(fila, None) is None, "acabou antes do fim dos passos"
        return codigo, " ".join(capsys.readouterr().out.split())
    return corre


def exame(pasta, **muda) -> dict:
    """The exam's file; with something in it changed, if asked."""
    ficheiro = pasta / ".exame.json"
    if muda:
        ficheiro.write_text(json.dumps(
            json.loads(ficheiro.read_text()) | muda))
    return json.loads(ficheiro.read_text())


def comeca_exame(ctx, drill, exercicios=PRIMEIROS) -> dict:
    """One with these exercises, at the first of them."""
    codigo, _ = drill(ctx, "--exam", "--status")
    assert codigo == 0
    dados = exame(ctx.pasta, exercicios=exercicios)
    drill(ctx, "--exam", "--status")
    return dados


def resposta(ctx, onde=None):
    """The file of the exercise the exam is at, or of the same one trained."""
    dados = exame(ctx.pasta)
    e = ctx.by_id[dados["exercicios"][dados["nivel"]]]
    return rendu.resposta(ctx.pasta, e, onde or dados["respostas"])


def responde(ctx, texto=CERTO) -> None:
    resposta(ctx).write_text(texto)


def tentativas(ctx) -> list:
    return ctx.progress._conn.execute(
        "SELECT exercise, passed FROM attempts ORDER BY id").fetchall()


def certas(ctx) -> list[str]:
    return [t[0] for t in tentativas(ctx) if t[1]]


def somas(onde) -> dict:
    """Every file and folder below: the bytes, and when it was written."""
    return {p.relative_to(onde).as_posix(): (
        p.stat().st_mtime_ns,
        hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "")
        for p in sorted(onde.rglob("*"))}


def cheia(ctx) -> None:
    """`rendu/` with a right answer to every exercise of the rank."""
    for e in ctx.track("exame/02"):
        alvo = rendu.resposta(ctx.pasta, e)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(CERTO)


# ===========================================================================
#  The training and the exam do not touch each other
# ===========================================================================


def test_treinar_nao_apaga_o_exame(abre_ctx, drill, pasta, relogio):
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    responde(ctx)
    assert drill(ctx, "--grade")[0] == 0
    responde(ctx, "a meio\n")
    guardado, respostas = exame(pasta), somas(pasta / "exam-1")
    assert guardado["nivel"] == 1

    for args in (["--rank", "03"], ["--track", "python"], ["--random"],
                 ["--weak"], ["--review"], ["--in-order"], ["--rank", "2"]):
        codigo, saiu = drill(ctx, *args, "--status")
        assert codigo == 0 and "⏱" not in saiu, args
    assert rendu.em_subject(pasta)[1].parts[-3] == "rendu"
    #: From here on, plain `drill` is the training, until the exam is asked for.
    alvo = rendu.em_subject(pasta)[1]
    alvo.write_text(CERTO)
    codigo, saiu = drill(ctx, passos=["", "next", "status", "q"])
    assert codigo == 0 and "passou 17/17" in saiu and "⏱" not in saiu
    assert "O exame continua" in saiu and "ft42 exam --rank 02" in saiu
    assert drill(ctx, "--next")[0] == 0 and drill(ctx, "--grade")[0] == 2
    assert (exame(pasta), somas(pasta / "exam-1")) == (guardado, respostas)

    relogio.agora += 3600
    codigo, saiu = drill(ctx, "--exam", "--status")
    assert codigo == 0 and "union · nível 2/4 · ⏱ 120:00" in saiu
    hora = time.strftime("%H:%M", time.localtime(guardado["fim"]))
    assert f"acaba às {hora}" in saiu
    assert resposta(ctx).read_text() == "a meio\n"
    assert exame(pasta) == guardado
    #: And now `subject/` is the exam's: plain `drill` goes on with it. On the
    #: way out, with `q` or Ctrl-D, how to come back.
    for passos in (["q"], []):
        saiu = drill(ctx, passos=passos)[1]
        assert "nível 2/4" in saiu and "ft42 exam --rank 02" in saiu


def test_o_mesmo_exercicio_dos_dois_lados(abre_ctx, drill, pasta, relogio):
    """`first_word` trained and in the exam: only the folder tells them apart."""
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    drill(ctx, "--rank", "02", "--status")
    sessao = pasta / ".sessao.json"
    assert json.loads(sessao.read_text())["actual"] == PRIMEIROS[0]
    resposta(ctx, "rendu").write_text(CERTO)
    assert drill(ctx, "--grade")[0] == 0
    assert exame(pasta)["nivel"] == 0, "avançou o exame com a do treino"
    treino = sessao.read_text()
    assert json.loads(treino)["actual"] != PRIMEIROS[0]

    drill(ctx, "--exam", "--status")
    assert drill(ctx, "--grade")[0] == 2, "não há resposta no exame"
    responde(ctx)
    assert drill(ctx, "--grade")[0] == 0
    assert exame(pasta)["nivel"] == 1 and sessao.read_text() == treino


def test_resposta_antiga_em_rendu_nao_passa(abre_ctx, drill, pasta, relogio):
    """Nothing in `rendu/` is read, written, moved or deleted by an exam."""
    ctx = abre_ctx()
    cheia(ctx)
    antes = somas(pasta / "rendu")
    comeca_exame(ctx, drill)
    codigo, saiu = drill(ctx, passos=["", "grademe", "status", "q"])
    assert saiu.count("Ainda não há resposta") == 2
    assert "exam-1/first_word/first_word.c" in saiu
    assert drill(ctx, "--grade")[0] == 2 and tentativas(ctx) == []
    assert exame(pasta)["nivel"] == 0

    #: From the first level to the end, and one more exam.
    for texto in (ERRADO, CERTO, CERTO, CERTO, CERTO):
        responde(ctx, texto)
        drill(ctx, "--grade")
    assert exame(pasta)["nivel"] == 4
    drill(ctx, "--exam", passos=["", "finish", "finish"])
    assert exame(pasta)["respostas"] == "exam-2"
    assert somas(pasta / "rendu") == antes
    assert (pasta / "exam-1/union/union.c").read_text() == CERTO


# ===========================================================================
#  Going up, and ending
# ===========================================================================


def test_grade_e_watch_avancam_o_exame(abre_ctx, drill, pasta, relogio):
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    responde(ctx, ERRADO)
    codigo, saiu = drill(ctx, "--grade")
    assert codigo == 1 and exame(pasta)["nivel"] == 0
    responde(ctx)
    codigo, saiu = drill(ctx, "--grade")
    assert codigo == 0 and "union · nível 2/4" in saiu
    assert rendu.em_subject(pasta) == (
        PRIMEIROS[1], pasta / "exam-1/union/union.c")

    #: An answer that was already there is not a save.
    responde(ctx, ERRADO)
    gestos = [lambda: None, lambda: responde(ctx),
              #: The next one, saved while nothing was being looked at.
              lambda: None, lambda: responde(ctx), None]

    def dorme():
        gesto = gestos.pop(0)
        if gesto is None:
            raise KeyboardInterrupt
        gesto()

    relogio.dorme = dorme
    codigo, saiu = drill(ctx, "--watch")
    assert codigo == 0 and exame(pasta)["nivel"] == 3
    assert certas(ctx) == PRIMEIROS[:3] and len(tentativas(ctx)) == 4
    assert "rostring · nível 4/4" in saiu and "O exame continua" in saiu

    responde(ctx)
    codigo, saiu = drill(ctx, passos=[""])
    assert codigo == 0 and "Exame completo" in saiu
    assert "Níveis passados: 4/4" in saiu and "nível 5" not in saiu
    assert exame(pasta)["nivel"] == 4
    #: It is over: asked again, it says the same and grades nothing.
    for args in (["--grade"], ["--status"], ["--watch"]):
        codigo, saiu = drill(ctx, *args)
        assert codigo == 0 and "Exame completo" in saiu, args
    assert len(tentativas(ctx)) == 5


@pytest.mark.parametrize("args", [["--exam"], ["--rank", "02"]])
def test_o_tempo_de_cada_tentativa(abre_ctx, drill, pasta, relogio, args):
    """Every enter at `rendu>` started counting again, and all took zero."""
    ctx = abre_ctx()
    agora = [100.0]
    relogio.monotonic = lambda: agora[0]

    def pensa():
        agora[0] += 90
        rendu.em_subject(pasta)[1].write_text(CERTO)

    drill(ctx, *args, passos=["status", pensa, "", pensa, "", "q"])
    assert [t[0] for t in ctx.progress._conn.execute(
        "SELECT seconds FROM attempts ORDER BY id")] == [90, 90]


def test_watch_corrige_o_que_se_grava_durante_a_correcao(
        abre_ctx, drill, pasta, relogio, monkeypatch):
    """The second save was taken for the one just graded, and never graded."""
    ctx = abre_ctx()
    drill(ctx, "--status")
    alvo = rendu.em_subject(pasta)[1]

    class Devagar(Corretor):
        def check(self, answer):
            alvo.write_text(CERTO)
            return super().check(answer)

    monkeypatch.setattr(app.Context, "runner_for", lambda _, e: Devagar(e))
    gestos = [lambda: alvo.write_text(ERRADO), lambda: None]

    def dorme():
        if not gestos:
            raise KeyboardInterrupt
        gestos.pop(0)()

    relogio.dorme = dorme
    drill(ctx, "--watch")
    assert [t[1] for t in tentativas(ctx)] == [0, 1]


@COMO
def test_finish_duas_vezes_termina(abre_ctx, drill, pasta, relogio, lang):
    ctx = abre_ctx(lang)
    comeca_exame(ctx, drill)
    responde(ctx)
    drill(ctx, "--grade")
    relogio.agora += 90 * 60
    codigo, saiu = drill(ctx, passos=["finish", "finish"])
    assert codigo == 0 and "1/4" in saiu and "1h30" in saiu
    dados = exame(pasta)
    assert (dados["nivel"], dados["acabou"]) == (1, relogio.agora)
    for titulo, comando in (("union", "ft42 exam --rank 02"),
                            (str(pasta / "exam-1"), "ft42 drill")):
        assert titulo in saiu and comando in saiu
    #: No mark. The folder's name is not ours, and may have a number in it.
    dito = saiu.replace(str(pasta), "")
    assert "100" not in dito and "%" not in dito

    #: Over, and nothing brings it back or grades it.
    responde(ctx)
    assert drill(ctx, "--grade")[0] == 1
    assert len(tentativas(ctx)) == 1 and exame(pasta) == dados
    codigo, saiu = drill(ctx, passos=["q"])
    assert codigo == 0 and "⏱" not in saiu, "volta ao treino"
    assert rendu.em_subject(pasta)[1].parts[-3] == "rendu"
    assert drill(ctx, "--exam", "--status")[0] == 0
    assert exame(pasta)["respostas"] == "exam-2"
    assert (pasta / "exam-1/union/union.c").read_text() == CERTO


@pytest.mark.parametrize("outra", ["", "status", "next", "subject", "?",
                                   "finishh", "SAI"])
def test_finish_e_outra_coisa_nao_termina(abre_ctx, drill, pasta, relogio,
                                          outra):
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    antes = exame(pasta)
    if outra == "SAI":
        for _ in range(2):
            saiu = drill(ctx, passos=["finish", "q"])[1]
    else:
        saiu = drill(ctx, passos=["finish", outra, "finish", outra])[1]
    assert saiu.count("Terminar o exame?") == (1 if outra == "SAI" else 2)
    assert exame(pasta) == antes


def test_next_nao_salta(abre_ctx, drill, pasta, relogio):
    ctx = abre_ctx()
    #: Nor does it start one, to refuse right after.
    assert drill(ctx, "--exam", "--next")[0] == 1
    assert not (pasta / ".exame.json").exists()
    comeca_exame(ctx, drill)
    antes = exame(pasta), rendu.em_subject(pasta)
    _, saiu = drill(ctx, passos=["next", "n", "seguinte"])
    assert saiu.count("No exame não se salta") == 3
    codigo, saiu = drill(ctx, "--next")
    assert codigo == 1 and "No exame não se salta" in saiu
    assert (exame(pasta), rendu.em_subject(pasta)) == antes


def test_no_exame_nao_ha_ajuda(abre_ctx, drill, pasta, relogio):
    """Not after three failures, and not on passing: the training has both."""
    from dataclasses import replace

    ctx = abre_ctx()
    eid = PRIMEIROS[0]
    ctx.by_id[eid] = replace(ctx.by_id[eid], hints=("SENTINELA pista",) * 3,
                             explanation="SENTINELA explicação",
                             solution="SENTINELA solução")
    for _ in range(4):
        ctx.progress.record(eid, passed=False)
    comeca_exame(ctx, drill)
    responde(ctx, ERRADO)
    _, saiu = drill(ctx, passos=["", "", "?", "status", "subject"])
    responde(ctx)
    saiu += drill(ctx, passos=[""])[1]
    assert "passou 17/17" in saiu and "caso 1" in saiu
    assert "SENTINELA" not in saiu and "pista" not in saiu
    assert ctx.progress._conn.execute(
        "SELECT count(*) FROM revealed").fetchone()[0] == 0

    #: The same, trained: that is what the sentinels are for.
    drill(ctx, "--rank", "02", "--status")
    resposta_ = pasta / "rendu/first_word/first_word.c"
    ctx.progress.reset(eid)
    drill(ctx, "--in-order", "--rank", "02", "--status")
    if rendu.em_subject(pasta)[0] != eid:
        rendu.prepara(ctx, pasta, ctx.by_id[eid])
    for texto, sentinela in ((ERRADO, "SENTINELA pista"),
                             (CERTO, "SENTINELA explicação")):
        resposta_.write_text(texto)
        assert sentinela in drill(ctx, "--grade")[1]


# ===========================================================================
#  The time: what counts is when it was handed in
# ===========================================================================


def por_grade(ctx, drill, relogio, quando):
    responde(ctx)
    return drill(ctx, "--grade", chegou=quando)


def por_enter(ctx, drill, relogio, quando):
    responde(ctx)
    return drill(ctx, passos=[lambda: setattr(relogio, "agora", quando), ""])


def por_watch(ctx, drill, relogio, quando):
    """Saved at that hour, and seen three seconds later."""
    voltas = []

    def dorme():
        voltas.append(1)
        assert len(voltas) < 5, "não acabou com o tempo"
        if len(voltas) == 2:
            responde(ctx)
            os.utime(resposta(ctx), (quando, quando))
            relogio.agora = quando + 3

    relogio.dorme = dorme
    return drill(ctx, "--watch")


@pytest.mark.parametrize("entrega", [por_grade, por_enter, por_watch])
@pytest.mark.parametrize("falta", [2, 0, -3600])
@pytest.mark.parametrize("anotado", [False, True])
def test_conta_a_hora_a_que_se_entrega(abre_ctx, drill, pasta, relogio,
                                       monkeypatch, entrega, falta, anotado):
    """Two seconds before the end, with grading ending ten after it: it counts,
    even if another process has given the time as over meanwhile. At the end or
    later, it is not even graded."""
    ctx = abre_ctx()
    fim = comeca_exame(ctx, drill)["fim"]
    relogio.agora = fim - 5

    class Devagar(Corretor):
        def check(self, answer):
            relogio.agora = fim + 10
            if anotado:
                prova.Prova.le(pasta).esgota()
            return super().check(answer)

    monkeypatch.setattr(app.Context, "runner_for", lambda _, e: Devagar(e))
    codigo, saiu = entrega(ctx, drill, relogio, fim - falta)
    dados, a_tempo = exame(pasta), falta > 0
    assert (dados["nivel"], certas(ctx)) \
        == ((1, PRIMEIROS[:1]) if a_tempo else (0, []))
    assert len(tentativas(ctx)) == a_tempo
    assert dados["acabou"] == fim, "o tempo acabou, e ficou escrito"
    assert ("passou 17/17" in saiu) == a_tempo
    assert "O tempo acabou" in saiu and f"{int(a_tempo)}/4, em 3h00" in saiu
    assert ("union" if a_tempo else "first_word") in saiu.split("Ficaste")[1]
    assert codigo == (entrega is por_grade and not a_tempo)
    assert (pasta / "exam-1/first_word/first_word.c").read_text() == CERTO


def test_grade_conta_desde_que_se_pede(abre_ctx, drill, pasta, relogio,
                                       monkeypatch, capsys):
    """And not since ft42 is loaded, which took more than what was left."""
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    responde(ctx)
    exame(pasta, fim=relogio.agora + 2)
    monkeypatch.setattr(cli, "time", relogio)

    @contextlib.contextmanager
    def carrega(*_, **__):
        relogio.agora += 5
        yield ctx

    monkeypatch.setattr(cli.app, "Context", carrega)
    assert cli.main(["drill", "--grade"]) == 0
    assert exame(pasta)["nivel"] == 1
    assert cli.main(["drill", "--grade"]) == 1
    assert exame(pasta)["nivel"] == 1 and len(tentativas(ctx)) == 1


def test_a_tempo_mesmo_que_ja_esteja_anotado(abre_ctx, drill, pasta, relogio):
    """The other terminal gave the time as over while this one was loading."""
    ctx = abre_ctx()
    fim = comeca_exame(ctx, drill)["fim"]
    responde(ctx)
    relogio.agora = fim + 1
    prova.Prova.le(pasta).esgota()
    assert drill(ctx, "--grade", chegou=fim)[0] == 1
    assert exame(pasta)["nivel"] == 0 and tentativas(ctx) == []
    codigo, saiu = drill(ctx, "--grade", chegou=fim - 1)
    assert codigo == 0 and exame(pasta)["nivel"] == 1
    assert "O tempo acabou" in saiu


def test_o_relogio_da_pasta_pode_estar_adiantado(abre_ctx, drill, pasta,
                                                 relogio):
    """A network folder writes the server's hour. Saved an hour from now, it
    was not saved after the end, if the end has not come yet."""
    ctx = abre_ctx()
    fim = comeca_exame(ctx, drill)["fim"]
    relogio.agora = fim - 60

    def dorme():
        if exame(pasta)["nivel"]:
            raise KeyboardInterrupt
        responde(ctx)
        os.utime(resposta(ctx), (fim + 3600, fim + 3600))

    relogio.dorme = dorme
    drill(ctx, "--watch")
    assert exame(pasta)["nivel"] == 1


def test_o_tempo_que_acabou_sem_ninguem_ver(abre_ctx, drill, pasta, relogio):
    """Coming back the next day: how it went, once, and not a new clock."""
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    responde(ctx)
    relogio.agora += 86400
    codigo, saiu = drill(ctx, "--exam")
    assert codigo == 1 and "O tempo acabou" in saiu and "em 3h00" in saiu
    assert exame(pasta)["respostas"] == "exam-1" and tentativas(ctx) == []
    codigo, saiu = drill(ctx, "--exam", passos=["q"])
    assert codigo == 0 and "⏱ 180:00" in saiu
    assert exame(pasta)["respostas"] == "exam-2"

    #: `--watch` says it by itself, with nobody saving anything.
    gestos = [lambda: None, lambda: setattr(relogio, "agora",
                                            exame(pasta)["fim"])]
    relogio.dorme = lambda: gestos.pop(0)()
    codigo, saiu = drill(ctx, "--watch")
    assert "O tempo acabou" in saiu and gestos == []

    #: With one over and not seen, training says nothing of it.
    drill(ctx, "--exam", "--status")
    relogio.agora += 86400
    codigo, saiu = drill(ctx, "--rank", "02", "--status")
    assert codigo == 0 and "exame continua" not in saiu


# ===========================================================================
#  Another terminal
# ===========================================================================


def test_dois_grades_ao_mesmo_tempo_sobem_um_nivel(abre_ctx, drill, pasta,
                                                   monkeypatch):
    """Both grading the first exercise before either of them is done."""
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    responde(ctx)
    chegaram = pasta.parent / "chegaram"
    chegaram.mkdir()

    class Encontro(Corretor):
        def check(self, answer):
            (chegaram / str(os.getpid())).touch()
            fim = time.monotonic() + 60
            while len(list(chegaram.iterdir())) < 2:
                if time.monotonic() > fim:
                    os._exit(98)
                time.sleep(0.01)
            return super().check(answer)

    monkeypatch.setattr(app.Context, "runner_for", lambda _, e: Encontro(e))
    pids = []
    for _ in range(2):
        pid = os.fork()
        if pid == 0:
            codigo = 99
            try:
                with app.Context(pasta.parent / "p.db", lang="pt") as meu:
                    codigo = rendu.cmd_rendu(
                        meu, build_parser().parse_args(["drill", "--grade"]))
            finally:
                os._exit(codigo)
        pids.append(pid)
    codigos = [os.waitstatus_to_exitcode(os.waitpid(p, 0)[1]) for p in pids]
    assert codigos == [0, 0]
    assert exame(pasta)["nivel"] == 1
    assert rendu.em_subject(pasta)[0] == PRIMEIROS[1]


def test_o_exame_mexeu_se_noutro_terminal(abre_ctx, drill, pasta, relogio):
    ctx = abre_ctx()
    comeca_exame(ctx, drill)

    def corrige_no_vim():
        prova.Prova.le(pasta).passa(PRIMEIROS[0])

    #: Enter goes to the right one, with no attempt on the one already passed.
    responde(ctx)
    _, saiu = drill(ctx, passos=[corrige_no_vim, "", "q"])
    assert "union · nível 2/4" in saiu and tentativas(ctx) == []
    assert rendu.em_subject(pasta)[0] == PRIMEIROS[1]

    #: Ended there: nothing more is graded here, by nobody.
    responde(ctx)
    termina = lambda: prova.Prova.le(pasta).termina()  # noqa: E731
    codigo, saiu = drill(ctx, passos=[termina, ""])
    assert codigo == 0 and "Terminaste o exame" in saiu
    assert tentativas(ctx) == [] and exame(pasta)["nivel"] == 1

    #: And another one started: its folder, and not the first one's.
    comeca_exame(ctx, drill)

    def outro():
        termina()
        prova.Prova.comeca(ctx, pasta, "02", 60)
        exame(pasta, exercicios=PRIMEIROS)

    responde(ctx)
    _, saiu = drill(ctx, passos=[outro, "", "q"])
    assert "exam-3/first_word" in saiu and tentativas(ctx) == []
    assert (exame(pasta)["respostas"], exame(pasta)["nivel"]) == ("exam-3", 0)


def test_watch_muda_de_lado_com_o_subject(abre_ctx, drill, pasta, relogio):
    """The same exercise opened to train, with the exam's `--watch` running."""
    ctx = abre_ctx()
    drill(ctx, "--status")
    comeca_exame(ctx, drill)
    treino = resposta(ctx, "rendu")
    gestos = [
        lambda: rendu.prepara(ctx, pasta, ctx.by_id[PRIMEIROS[0]]),
        lambda: treino.write_text(CERTO),
        lambda: None,
    ]

    def dorme():
        if not gestos:
            raise KeyboardInterrupt
        gestos.pop(0)()

    relogio.dorme = dorme
    drill(ctx, "--watch")
    assert certas(ctx) == PRIMEIROS[:1] and exame(pasta)["nivel"] == 0


# ===========================================================================
#  A full disk, a broken file
# ===========================================================================


def test_passou_e_o_disco_esta_cheio(abre_ctx, drill, pasta, relogio,
                                     monkeypatch):
    """It says so and stays. With space, enter stores it, without grading
    again: also when the time has run out since."""
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    antes = (pasta / ".exame.json").read_bytes()
    responde(ctx)
    ha_espaco = prova.grava

    def cheio(alvo, _):
        raise OSError(28, os.strerror(28), str(alvo))

    enche = lambda: monkeypatch.setattr(prova, "grava", cheio)  # noqa: E731
    esvazia = lambda: monkeypatch.setattr(  # noqa: E731
        prova, "grava", ha_espaco)

    enche()
    codigo, saiu = drill(ctx, "--grade")
    assert codigo == 1 and "Passou, mas não consegui gravar o exame" in saiu
    assert (pasta / ".exame.json").read_bytes() == antes

    def igual():
        assert (pasta / ".exame.json").read_bytes() == antes

    def tarde():
        esvazia()
        relogio.agora += 86400

    codigo, saiu = drill(ctx, passos=["", igual, "status", igual, tarde, ""])
    assert codigo == 0 and saiu.count("Passou, mas não consegui") == 2
    assert exame(pasta)["nivel"] == 1 and "O tempo acabou" in saiu
    assert "Níveis passados: 1/4" in saiu
    assert len(tentativas(ctx)) == 2, "corrigiu outra vez"

    #: `finish` does not lose its confirmation, and cannot be given twice.
    comeca_exame(ctx, drill)
    responde(ctx)
    codigo, saiu = drill(ctx, passos=[
        enche, "", esvazia, "finish", enche, "finish", "finish", esvazia,
        "finish"])
    assert codigo == 0 and saiu.count("Terminar o exame?") == 1
    assert (exame(pasta)["nivel"], exame(pasta)["acabou"]) \
        == (1, relogio.agora)


def test_o_watch_grava_quando_ha_espaco(abre_ctx, drill, pasta, relogio,
                                        monkeypatch):
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    ha_espaco = prova.grava

    def cheio(alvo, _):
        raise OSError(28, os.strerror(28), str(alvo))

    gestos = [lambda: (responde(ctx),
                       monkeypatch.setattr(prova, "grava", cheio)),
              lambda: None, lambda: None,
              lambda: monkeypatch.setattr(prova, "grava", ha_espaco)]

    def dorme():
        if not gestos:
            raise KeyboardInterrupt
        gestos.pop(0)()

    relogio.dorme = dorme
    _, saiu = drill(ctx, "--watch")
    assert saiu.count("Passou, mas não consegui") == 1
    assert exame(pasta)["nivel"] == 1 and len(tentativas(ctx)) == 1


def test_disco_mesmo_cheio(abre_ctx, drill, pasta, relogio, capsys):
    """No file grows by one byte, the database and `subject/` included."""
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    responde(ctx)
    antes = somas(pasta)
    pedidos = [build_parser().parse_args(["drill", *args]) for args in (
        ["--grade"], ["--status"], ["--exam", "--status"],
        ["--rank", "03", "--status"])]
    with capsys.disabled(), contextlib.redirect_stdout(io.StringIO()), \
            disco_cheio():
        assert [rendu.cmd_rendu(ctx, p) for p in pedidos[:3]] == [1, 0, 0]
        with pytest.raises(OSError):
            rendu.cmd_rendu(ctx, pedidos[3])
    assert somas(pasta) == antes
    assert drill(ctx, "--grade")[0] == 0 and exame(pasta)["nivel"] == 1

    #: With the time over, how it went is said all the same.
    relogio.agora = exame(pasta)["fim"]
    with capsys.disabled(), disco_cheio(), \
            contextlib.redirect_stdout(io.StringIO()) as disse:
        assert rendu.cmd_rendu(ctx, pedidos[1]) == 1
    assert "O tempo acabou" in disse.getvalue()


@pytest.mark.parametrize("texto", ["", '{"rank": "02", "ini', "[]", "null",
                                   '{"nivel": 9}'])
def test_um_exame_partido_nao_rebenta(abre_ctx, drill, pasta, relogio, texto):
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    responde(ctx, "a meio\n")
    (pasta / ".exame.json").write_text(texto)
    for args in (["--status"], ["--rank", "02", "--status"], ["--next"]):
        assert drill(ctx, *args)[0] == 0, args
    codigo, saiu = drill(ctx, "--exam", "--status")
    assert codigo == 0 and "exam-2" in saiu
    assert (pasta / "exam-1/first_word/first_word.c").read_text() == "a meio\n"


# ===========================================================================
#  The version before
# ===========================================================================


def antiga(actual, falta=3600, modo="exame") -> str:
    return json.dumps({
        "trilho": "exame", "rank": actual[6:8], "actual": actual,
        "modo": modo, "nivel": 1, "fim": time.time() + falta
        if modo == "exame" else 0}, indent=1) + "\n"


ANTIGAS = {
    "rank 02": (antiga("exame/021-union"), "exame/021-union", True),
    "rank 03": (antiga("exame/032-rip"), "exame/032-rip", True),
    "esgotada": (antiga("exame/021-union", -60), "exame/021-union", True),
    "partida": (antiga("exame/021-union")[:40], PRIMEIROS[0], False),
    "treino": (antiga("exame/032-rip", modo="ordem"), "exame/032-rip", False),
}


@pytest.mark.parametrize("com_exame", [False, True])
@pytest.mark.parametrize("qual", ANTIGAS)
def test_sessoes_antigas_passam_a_treino(abre_ctx, drill, pasta, relogio,
                                         qual, com_exame):
    texto, eid, avisa = ANTIGAS[qual]
    ctx = abre_ctx()
    cheia(ctx)
    if com_exame:
        comeca_exame(ctx, drill)
        #: The menu opened something else after it.
        rendu.prepara(ctx, pasta, ctx.by_id["exame/020-ft_strcpy"])
    (pasta / ".sessao.json").write_text(texto)
    e = ctx.by_id[eid]
    rendu.resposta(pasta, e).parent.mkdir(exist_ok=True)
    rendu.resposta(pasta, e).write_text("/* a meio */\n")
    respostas = somas(pasta / "rendu")
    novo = exame(pasta) if com_exame else None

    linha = "O exame da versão anterior acabou"
    codigo, saiu = drill(ctx, passos=["q"])
    assert codigo == 0 and (linha in saiu) == avisa
    assert f" {e.title} · " in f" {saiu}" and "⏱" not in saiu
    assert rendu.em_subject(pasta) == (eid, rendu.resposta(pasta, e))
    guardada = json.loads((pasta / ".sessao.json").read_text())
    assert guardada == {"trilho": "exame", "rank": eid[6:8], "actual": eid,
                        "modo": "ordem"}
    codigo, saiu = drill(ctx, "--status")
    assert codigo == 0 and linha not in saiu and e.title in saiu
    assert somas(pasta / "rendu") == respostas
    assert (pasta / ".exame.json").exists() == com_exame
    assert novo is None or exame(pasta) == novo


@COMO
def test_a_sessao_antiga_com_ft42_exam(abre_ctx, drill, pasta, relogio,
                                       capsys, monkeypatch, lang):
    """Whoever asks for the exam again, to go on with it: the line, and a new
    one in its own folder; or the rank's screen, where there is none."""
    ctx = abre_ctx(lang)
    linha = {"pt": "O exame da versão anterior acabou",
             "en": "The exam from the previous version is over",
             "fr": "L'examen de la version précédente est terminé"}[lang]
    pasta.mkdir()
    monkeypatch.setattr("builtins.input", lambda *_: "q")
    for eid in ("exame/021-union", "exame/032-rip"):
        (pasta / ".sessao.json").write_text(antiga(eid))
        for avisa in (True, False):
            capsys.readouterr()
            assert cli.cmd_exame(ctx, eid[6:8], None, clear=False) == 0
            saiu = " ".join(capsys.readouterr().out.split())
            assert (linha in saiu) == avisa, (eid, avisa)
            assert ("⏱" in saiu) == (eid[6:8] == "02")
        assert json.loads((pasta / ".sessao.json").read_text())["actual"] \
            == eid
    assert exame(pasta)["respostas"] == "exam-1"


# ===========================================================================
#  Who starts one, and what is on the screen
# ===========================================================================


def test_so_ha_exame_do_rank_02(abre_ctx, drill, pasta, relogio):
    """`drill --exam` started one in the old C of rank 03, and one of make."""
    ctx = abre_ctx()
    for args, diz in ((["--rank", "01"], "ft42 drill --rank 01"),
                      (["--rank", "3"], "ft42 drill --track python"),
                      (["--rank", "05"], "ft42 drill --track python"),
                      (["--rank", "06"], "ft42 shell exame/060-mini_serv"),
                      (["--rank", "99"], "não há exercícios do rank 99"),
                      (["--track", "make"], "só do rank 02"),
                      (["--track", "python"], "só do rank 02")):
        codigo, saiu = drill(ctx, "--exam", *args)
        assert codigo == 1 and diz in saiu, (args, saiu)
        assert "⏱" not in saiu
    assert not pasta.exists()
    #: With the training somewhere else, `--exam` alone is still rank 02.
    drill(ctx, "--rank", "03", "--status")
    assert "nível 1/4" in drill(ctx, "--exam", "--status")[1]
    #: And the one running does not become another rank's.
    antes = exame(pasta)
    assert drill(ctx, "--exam", "--rank", "03")[0] == 1
    assert exame(pasta) == antes


def test_um_exame_a_decorrer_continua_seja_de_que_rank_for(
        abre_ctx, drill, pasta, relogio, capsys, monkeypatch):
    """One of a rank that this version has none for, but another one had."""
    ctx = abre_ctx()
    comeca_exame(ctx, drill)
    exame(pasta, rank="03", exercicios=["exame/031-broken_gnl"] * 2)
    antes = exame(pasta)
    monkeypatch.setattr("builtins.input", lambda *_: "q")
    for rank, continua in (("03", True), ("02", True), ("04", False)):
        capsys.readouterr()
        assert cli.cmd_exame(ctx, rank, None, clear=False) == 0
        saiu = capsys.readouterr().out
        assert ("⏱" in saiu and "broken_gnl" in saiu) == continua, rank
        assert exame(pasta) == antes
    exame(pasta, acabou=relogio.agora)
    capsys.readouterr()
    assert cli.cmd_exame(ctx, "03", None, clear=False) == 0
    assert "⏱" not in capsys.readouterr().out


@COMO
@pytest.mark.parametrize("cols", [40, 80, 120])
def test_as_frases_do_exame_cabem(abre_ctx, casa, pasta, relogio,  # noqa: F811
                                  monkeypatch, capsys, lang, cols):
    """Everything that is said, but the paths and the commands to copy."""
    ctx = abre_ctx(lang)
    ctx.width = cols
    pedido = build_parser().parse_args(["drill", "--exam"])
    pedido.minutes = 180
    fila = iter(["", "next", "?", "finish", "finish"])
    monkeypatch.setattr("builtins.input", lambda _: next(fila))
    rendu.cmd_rendu(ctx, build_parser().parse_args(
        ["drill", "--exam", "--status"]))
    rendu._o_exame_continua(ctx, prova.Prova.le(pasta))
    assert rendu.cmd_rendu(ctx, pedido) == 0
    linhas = [l for l in capsys.readouterr().out.splitlines()
              if str(casa) not in l and "ft42 exam" not in l]
    assert len(linhas) > 20
    assert [l for l in linhas if len(l) > cols] == []


def test_o_exame_num_terminal(casa, pasta):  # noqa: F811
    """The real command, on 80x24: starts, asks before ending, and ends."""
    (casa / ".ft42").mkdir()
    (casa / ".ft42" / "lang").write_text("pt\n")

    def espera(vt):
        return vt.linha_do_cursor().strip() == "rendu>"

    with ft42("exam", home=casa) as s:
        assert s.le(espera)
        assert s.vt.onde("nível 1/4") and s.vt.onde("finish termina o exame")
        assert s.linha("", pronto=espera) and s.vt.onde("Ainda não há resposta")
        assert s.linha("finish", pronto=espera)
        assert s.vt.onde("Terminar o exame?") and not exame(pasta)["acabou"]
        assert not s.linha("finish"), "ficou aberto"
        assert s.vt.onde("Terminaste o exame") and s.fecha() == 0
    assert exame(pasta)["acabou"] and exame(pasta)["nivel"] == 0
    assert not (pasta / "rendu").exists()
    with contextlib.closing(sqlite3.connect(casa / ".ft42/progress.db")) as b:
        assert b.execute("SELECT count(*) FROM attempts").fetchone() == (0,)
