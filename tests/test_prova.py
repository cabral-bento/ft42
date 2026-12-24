"""`prova.py`: the exam in progress, in a file of its own.

What is at stake is an exam somebody is in the middle of: a cut, a full disk or
two processes at the same time must not lose it, nor move it twice.
"""

from __future__ import annotations

import json
import os
import resource
import signal
import sys
from collections import Counter
from types import SimpleNamespace

import pytest

from ft42 import app, prova
from ft42.prova import Prova, em_curso, nivel_do_exame

AGORA = 1_800_000_000.0


@pytest.fixture
def ctx(tmp_path):
    with app.Context(tmp_path / "p.db", lang="en") as contexto:
        yield contexto


@pytest.fixture
def pasta(tmp_path):
    return tmp_path / "ft42-rendu"


@pytest.fixture
def relogio(monkeypatch):
    """The hour is the test's: `relogio.agora`, which only it moves."""
    hora = SimpleNamespace(agora=AGORA)
    monkeypatch.setattr(prova, "time", SimpleNamespace(time=lambda: hora.agora))
    return hora


@pytest.fixture
def exame(ctx, pasta, relogio):
    return Prova.comeca(ctx, pasta, "02", 180)


def no_disco(pasta) -> dict:
    return json.loads((pasta / ".exame.json").read_text())


def filhos(quantos, faz) -> list[int]:
    """`faz(k)` in as many processes, all let go at the same time."""
    espera, larga = os.pipe()
    pids = []
    for k in range(quantos):
        pid = os.fork()
        if pid == 0:
            codigo = 99
            try:
                os.close(larga)
                os.read(espera, 1)
                codigo = faz(k)
            finally:
                os._exit(codigo)
        pids.append(pid)
    os.close(espera)
    os.close(larga)
    return [os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) for pid in pids]


# ===========================================================================
#  The start
# ===========================================================================


def test_os_niveis_do_rank_02_sao_12_18_15_10(ctx):
    """They were two: the rungs of the ladder of concepts, and not the exam's."""
    quantos = Counter(nivel_do_exame(e.id) for e in ctx.track("exame/02"))
    assert quantos == {0: 12, 1: 18, 2: 15, 3: 10}


def test_comeca_com_um_de_cada_nivel(ctx, pasta, relogio):
    p = Prova.comeca(ctx, pasta, "02", 30)
    assert [nivel_do_exame(eid) for eid in p.exercicios] == [0, 1, 2, 3]
    assert (p.total, p.actual, p.restam) == (4, p.exercicios[0], 30 * 60)
    assert p.a_decorrer and not p.completo and not p.expirou
    #: And what is on the disk is that, all of it.
    assert vars(Prova.le(pasta)) == vars(p)


@pytest.mark.parametrize("por_resolver", [55, 4, 0])
def test_o_exame_e_sorteado(ctx, pasta, relogio, monkeypatch, por_resolver):
    """From the whole level, whatever is solved: with one left to solve in
    each, every exam had the same four."""
    todos = ctx.track("exame/02")
    ultimos = {nivel_do_exame(e.id): e.id for e in todos}
    for e in todos:
        if por_resolver == 0 or por_resolver == 4 \
                and e.id not in ultimos.values():
            ctx.progress.record(e.id, passed=True)
    entre = []

    def escolhe(deste):
        entre.append([e.id for e in deste])
        return deste[len(deste) // 2]

    monkeypatch.setattr(prova.random, "choice", escolhe)
    p = Prova.comeca(ctx, pasta, "02", 30)
    assert [len(deste) for deste in entre] == [12, 18, 15, 10]
    assert sorted(sum(entre, [])) == sorted(e.id for e in todos)
    assert p.exercicios == [deste[len(deste) // 2] for deste in entre]


def test_cada_exame_tem_pasta_nova(ctx, pasta, relogio):
    """An answer of the exam before passed in the one after it."""
    primeiro = Prova.comeca(ctx, pasta, "02", 180)
    resposta = pasta / "exam-1" / "union" / "union.c"
    resposta.parent.mkdir()
    resposta.write_text("/* minha */\n")
    #: Somebody's file, with the name that came next.
    (pasta / "exam-2").write_text("notas\n")
    primeiro.termina()
    segundo = Prova.comeca(ctx, pasta, "02", 180)
    assert (primeiro.respostas, segundo.respostas) == ("exam-1", "exam-3")
    assert list((pasta / "exam-3").iterdir()) == []
    assert resposta.read_text() == "/* minha */\n"
    assert (pasta / "exam-2").read_text() == "notas\n"
    #: Six at the same time, six folders.
    assert filhos(6, lambda _: Prova.comeca(ctx, pasta, "02", 5) is None) \
        == [0] * 6
    assert len(list(pasta.glob("exam-*"))) == 9
    assert Prova.le(pasta).respostas in {f"exam-{n}" for n in range(4, 10)}


# ===========================================================================
#  Going up
# ===========================================================================


def test_seis_processos_sobem_um_nivel(ctx, pasta, relogio):
    """`grademe`, `--grade` and `--watch`, at the same time on one answer."""
    for _ in range(10):
        p = Prova.comeca(ctx, pasta, "02", 180)
        primeiro = p.actual

        def passa(_):
            return not Prova.le(pasta).passa(primeiro)

        assert 0 in filhos(6, passa)
        assert no_disco(pasta)["nivel"] == 1
        assert Prova.le(pasta).actual == p.exercicios[1]


def test_quem_ficou_para_tras_nao_o_puxa(exame, pasta):
    """A screen left open in another terminal, two levels ago."""
    velho = Prova.le(pasta)
    primeiro, segundo = exame.exercicios[:2]
    assert exame.passa(primeiro) and exame.passa(segundo)
    assert not velho.passa(primeiro)
    assert no_disco(pasta)["nivel"] == 2
    assert velho.actual == exame.exercicios[2], "e fica a saber onde ele vai"
    #: The one it had is not lost on it, if it is the current one.
    assert not velho.passa(segundo)
    assert velho.passa(exame.exercicios[2])


def test_o_fim_e_o_ultimo_nivel(exame, pasta, relogio):
    for n, eid in enumerate(exame.exercicios):
        assert exame.actual == eid
        relogio.agora = AGORA + 600 * (n + 1)
        assert exame.passa(eid)
    assert exame.completo and not exame.a_decorrer and not exame.expirou
    assert (exame.actual, no_disco(pasta)["nivel"]) == ("", 4)
    assert no_disco(pasta)["acabou"] == AGORA + 2400
    assert not exame.passa("") and not exame.passa(exame.exercicios[3])
    #: Ending it afterwards does not change the hour, nor what it was.
    relogio.agora += 60
    exame.termina()
    exame.esgota()
    assert no_disco(pasta)["acabou"] == AGORA + 2400


def test_passa_depois_de_esgotado_ainda_conta(ctx, exame, pasta, relogio):
    """It was handed in on time, and grading took longer than what was left."""
    entregou, antes, depois = exame.actual, exame.fim - 1, exame.fim
    relogio.agora = exame.fim + 5
    outro = Prova.le(pasta)
    assert outro.a_decorrer and outro.expirou and outro.restam == 0
    outro.esgota()
    assert not outro.a_decorrer and outro.expirou
    assert no_disco(pasta)["acabou"] == exame.fim
    assert outro.a_tempo(antes) and not outro.a_tempo(depois)
    assert em_curso(ctx, pasta, antes).actual == entregou
    assert em_curso(ctx, pasta, depois) is em_curso(ctx, pasta) is None
    assert exame.passa(entregou)
    assert (no_disco(pasta)["nivel"], no_disco(pasta)["acabou"]) \
        == (1, exame.fim), "o tempo continua esgotado"
    assert Prova.le(pasta).expirou

    #: The last one too: all passed, which is not running out of time.
    for eid in exame.exercicios[1:]:
        assert exame.passa(eid)
    assert exame.completo and not exame.expirou and not exame.a_tempo(antes)
    assert no_disco(pasta)["acabou"] == exame.fim


def test_depois_de_terminado_nada_conta(exame, pasta, relogio):
    relogio.agora += 60
    Prova.le(pasta).termina()
    assert no_disco(pasta)["acabou"] == AGORA + 60
    assert not exame.passa(exame.exercicios[0])
    assert not exame.a_decorrer and not exame.expirou
    assert not exame.a_tempo(AGORA)
    relogio.agora = exame.fim + 1
    exame.esgota()
    assert (no_disco(pasta)["nivel"], no_disco(pasta)["acabou"]) \
        == (0, AGORA + 60)


def test_o_de_um_exame_nao_mexe_no_seguinte(ctx, exame, pasta, relogio):
    """The first exam left open somewhere, and the second drew the same."""
    exercicios = list(exame.exercicios)
    Prova.le(pasta).termina()
    relogio.agora += 60
    segundo = Prova.comeca(ctx, pasta, "02", 180)
    segundo.exercicios = exercicios
    segundo._guarda()
    antes = no_disco(pasta)
    assert not exame.passa(exercicios[0])
    exame.termina()
    exame.esgota()
    assert no_disco(pasta) == antes


# ===========================================================================
#  What the file can come to
# ===========================================================================


@pytest.mark.parametrize("muda", [
    None, "", "corta", "[]", "3", '"exam-1"', "\x00\xff", "[" * 5000,
    {"rank": 2}, {"fim": "tarde"}, {"fim": None}, {"fim": float("nan")},
    {"fim": float("inf")}, {"fim": 10 ** 400}, {"inicio": -1}, {"acabou": True},
    {"exercicios": []}, {"exercicios": "exame/020-first_word"},
    {"exercicios": [1, 2, 3, 4]}, {"nivel": 5}, {"nivel": -1}, {"nivel": 1.0},
    {"nivel": "1"}, {"respostas": "rendu"}, {"respostas": "exam-1/../rendu"},
    {"respostas": "/etc"}, {"respostas": "exam-1\n"}, {"respostas": 1}],
    ids=str)
def test_ficheiro_cortado_nao_rebenta(ctx, exame, pasta, muda):
    """No exam, and never an error. The answers stay, and a new one has its
    own folder."""
    ficheiro, inteiro = pasta / ".exame.json", no_disco(pasta)
    (pasta / "exam-1" / "minha.c").write_text("/* minha */\n")
    if muda is None:
        ficheiro.unlink()
    elif isinstance(muda, dict):
        ficheiro.write_text(json.dumps(inteiro | muda))
    else:
        ficheiro.write_text(ficheiro.read_text()[:60] if muda == "corta"
                            else muda, encoding="latin-1")
    assert Prova.le(pasta) is None and em_curso(ctx, pasta) is None
    segundo = Prova.comeca(ctx, pasta, "02", 180)
    assert segundo.respostas == "exam-2"
    assert (pasta / "exam-1" / "minha.c").read_text() == "/* minha */\n"

    #: Whoever was in the middle of it still has it, whole.
    if isinstance(muda, str):
        ficheiro.write_text(muda, encoding="latin-1")
        assert exame.passa(exame.actual)
        assert no_disco(pasta) == inteiro | {"nivel": 1}


def test_id_que_ja_nao_existe(ctx, exame, pasta, monkeypatch):
    """ft42 was updated in the middle of the exam."""
    assert exame.passa(exame.actual)
    primeiro, _, terceiro, quarto = exame.exercicios
    exame.exercicios[1] = "exame/021-que_ja_houve"
    exame._guarda()
    p = em_curso(ctx, pasta)
    assert p.actual in ctx.by_id and nivel_do_exame(p.actual) == 1
    assert (p.exercicios[0], *p.exercicios[2:]) == (primeiro, terceiro, quarto)
    assert (p.nivel, p.fim, p.respostas) == (1, exame.fim, "exam-1")
    #: The same one from here on, and not another draw each time.
    assert {em_curso(ctx, pasta).actual for _ in range(8)} == {p.actual}

    #: With nowhere to store it, it is still the one that counts.
    exame._guarda()
    with monkeypatch.context() as cheio:
        cheio.setattr(prova, "grava", sem_espaco)
        p = em_curso(ctx, pasta)
    assert p.actual in ctx.by_id
    assert p.passa(p.actual) and no_disco(pasta)["nivel"] == 2

    #: And a rank that ft42 does not have any more cannot go on: `parou`.
    p.rank, p.exercicios[2] = "99", "exame/992-nada"
    p._guarda()
    p = em_curso(ctx, pasta)
    assert p.retirado and p.parou and not p.expirou and ctx.prova is None
    p.esgota()
    assert em_curso(ctx, pasta) is None and Prova.le(pasta).retirado


def sem_espaco(alvo, _):
    raise OSError(28, os.strerror(28), str(alvo))


def test_disco_cheio_deixa_o_exame_como_estava(ctx, exame, pasta):
    """Every write fails by itself; and works, the same one, with space."""
    primeiro, antes = exame.actual, (pasta / ".exame.json").read_bytes()
    limite = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, limite[1]))
    try:
        for grava in (lambda: exame.passa(primeiro), exame.termina,
                      exame.esgota,
                      lambda: Prova.comeca(ctx, pasta, "02", 180)):
            with pytest.raises(OSError) as erro:
                grava()
            assert ".exame.json" in str(erro.value.filename), "não diz onde"
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, limite)
    assert (pasta / ".exame.json").read_bytes() == antes
    assert {p.name for p in pasta.iterdir()} == {".exame.json", "exam-1"}
    assert (exame.nivel, exame.acabou, exame.actual) == (0, 0, primeiro)
    assert exame.passa(primeiro) and no_disco(pasta)["nivel"] == 1


def test_um_corte_em_qualquer_ponto_deixa_um_exame_inteiro(exame, pasta):
    """Killed before each thing it does to the disk: the one before, or the
    one after, and never half of one."""
    ficheiro, cortes = pasta / ".exame.json", 0
    antes = ficheiro.read_text()
    for corte in range(50):
        ficheiro.write_text(antes)

        def morre(_):
            faltam = [corte]

            def espia(evento, args):
                if evento in ("open", "os.rename", "os.remove") \
                        and str(pasta) in str(args[0]):
                    if faltam[0] == 0:
                        os.kill(os.getpid(), signal.SIGKILL)
                    faltam[0] -= 1

            sys.addaudithook(espia)
            return not Prova.le(pasta).passa(exame.exercicios[0])

        fim, = filhos(1, morre)
        assert Prova.le(pasta).nivel == (fim == 0)
        if fim == 0:
            break
        assert fim == -signal.SIGKILL
        cortes += 1
    assert cortes >= 3 and fim == 0
