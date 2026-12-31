"""What comes back to be done again (`core/revisao.py`), with the days made up.

One test for each history of the rule. The exercises are the real ones, by
their place in the order and not by number, where the number says nothing.
"""

from __future__ import annotations

import random
import time
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from ft42.core.progress import SOLUCAO, Progress
from ft42.core.revisao import Materia, fila, materias
from ft42.core.trilhos import do_nome

ZERO = date(2026, 9, 1)
SHELL = do_nome("shell")
DELA = materias(SHELL.carrega(), SHELL.temas())
A, B, C, *RESTO = DELA[0].niveis
LISBOA = "WET0WEST,M3.5.0/1,M10.5.0"


def em(dia: int, hora: float = 12) -> float:
    """That hour of the learner's day, in seconds."""
    return (datetime.combine(ZERO + timedelta(days=dia), datetime.min.time())
            + timedelta(hours=hora)).timestamp()


def fez(dia, eid, passou=True, origem="training", ajuda=0, hora=12):
    return {"exercise": eid, "passed": int(passou), "at": em(dia, hora),
            "origin": origem, "help": ajuda}


def viu(eid, *quando):
    """The solution, on these days, an hour before `fez`."""
    vezes = [em(dia, 11) for dia in quando]
    return {"exercise": eid, "at": vezes[0], "last_at": vezes[-1]}


def no_dia(dia, tentativas, reveladas=(), deles=DELA, **mais):
    return fila(tentativas, reveladas, deles, ZERO + timedelta(days=dia),
                **mais)


def vem(dias, tentativas, *resto, **mais):
    """In which of these days there is something to do again."""
    return [d for d in dias if no_dia(d, tentativas, *resto, **mais)]


APRENDEU = [fez(0, A), fez(0, B), fez(0, C)]


# ---------------------------------------------------------------------------
#  The histories of the rule
# ---------------------------------------------------------------------------

def test_sem_historico_nao_ha_nada():
    assert no_dia(0, []) == []


def test_tres_certos_voltam_dois_dias_depois_com_um_por_fazer():
    assert (A, B, C) == ("shell/001", "shell/002", "shell/003")
    assert [no_dia(d, APRENDEU) for d in range(3)] == [[], [], ["shell/004"]]
    assert not vem(range(60), APRENDEU[:2])  # two are not a subject learned
    assert not vem(range(60), [APRENDEU[0]] * 3)  # nor is one, three times


def test_falhar_a_revisao_volta_no_dia_seguinte():
    falhou = [*APRENDEU, fez(2, RESTO[0], False, "review")]
    assert vem(range(5), falhou) == [3, 4]
    #: Failing outside the review does not put it off, and gets no other one.
    treino = [*APRENDEU, fez(2, RESTO[0], False)]
    assert no_dia(2, treino) == [RESTO[1]]
    #: And the returns it had stay: after the one that passes come 7 days, 21.
    assert vem(range(40), [*falhou, fez(3, RESTO[0], origem="review")])[0] == 10


def test_ao_terceiro_regresso_certo_nao_volta_mais():
    certos = [*APRENDEU, fez(2, A, origem="review"), fez(9, B)]
    assert vem(range(9, 31), certos) == [30]
    assert not vem((30, 31, 60, 400), [*certos, fez(30, C)])
    #: Training before the day it is due changes nothing.
    assert vem(range(9, 31), [*certos, fez(15, C), fez(29, A)]) == [30]


def test_a_solucao_vista_volta_no_dia_seguinte():
    copiou = [fez(0, A, ajuda=SOLUCAO)]
    assert [no_dia(d, copiou, [viu(A, 0)]) for d in range(3)] == [[], [A], [A]]
    #: Alone, a day later, is solved; also for who only looked on day 0, and
    #: `help` still says it was seen.
    assert not vem(range(9), [*copiou, fez(1, A)], [viu(A, 0)])
    assert not vem(range(9), [fez(1, A, ajuda=SOLUCAO)], [viu(A, 0)])
    assert vem(range(5), [*copiou, fez(1, A, ajuda=SOLUCAO)],
               [viu(A, 0, 1)]) == [2, 3, 4]
    #: Solved alone, and seen later: to be done again too.
    assert vem(range(7), [fez(0, A)], [viu(A, 4)]) == [5, 6]
    #: What was copied does not make a subject learned.
    assert no_dia(2, [*APRENDEU[1:], *copiou], [viu(A, 0)]) == [A]


def vive(dias, por_dia, acerta, reve, trilho=SHELL):
    """A learner who does, each day, what is due and as many new ones."""
    sorte, feitas, vistas, revistas = random.Random(1), [], {}, 0
    deles = materias(trilho.carrega(), trilho.temas())
    ids = [e.id for e in trilho.carrega()]
    espera = []
    for dia in range(dias):
        hora = iter(range(1, 999))
        espera.append(len(no_dia(dia, feitas, vistas.values(), deles,
                                 limite=99)))
        hoje = no_dia(dia, feitas, vistas.values(), deles, limite=por_dia)
        assert len(hoje) <= por_dia
        for eid in hoje:
            feitas.append(fez(dia, eid, sorte.random() < reve, "review",
                              hora=next(hora) / 60))
            revistas += 1
        passados = {t["exercise"] for t in feitas if t["passed"]}
        for eid in [i for i in ids if i not in passados][:por_dia]:
            falhas = 0
            while falhas < 3 and sorte.random() > acerta:
                feitas.append(fez(dia, eid, False, hora=next(hora) / 60))
                falhas += 1
            if falhas == 3:
                quando = em(dia, next(hora) / 60)
                vistas[eid] = {"exercise": eid, "at": quando, "last_at": None}
            feitas.append(fez(dia, eid, hora=next(hora) / 60,
                              ajuda=SOLUCAO if falhas == 3 else 0))
    return feitas, list(vistas.values()), revistas, max(espera)


def test_quinze_minutos_por_dia_nao_acumulam():
    feitas, vistas, revistas, espera = vive(60, 2, .8, .8)
    assert 0 < revistas < 60 and espera <= 4
    #: Most of what was learned has already left for good.
    aprendidas = sum(
        len({t["exercise"] for t in feitas if t["passed"]} & m.niveis.keys())
        >= 3 for m in DELA)
    ficam = no_dia(400, feitas, vistas, limite=99)
    assert aprendidas >= 8 and len(ficam) < aprendidas / 2


def test_quem_falha_muito_tem_mais_novos_do_que_revisoes():
    feitas, vistas, revistas, espera = vive(30, 2, .35, .4)
    dias = {(date.fromtimestamp(t["at"]), t["exercise"]) for t in feitas}
    assert vistas and 0 < revistas < len(dias) / 2 and espera <= 8


def test_depois_de_cinco_semanas_parado_so_vem_tres():
    feitas, vistas, *_ = vive(14, 2, .8, .8)
    hoje = no_dia(49, feitas, vistas)
    assert len(hoje) == 3 < len(no_dia(49, feitas, vistas, limite=99))
    assert len({n for n, m in enumerate(DELA) for i in hoje
                if i in m.niveis}) == 3


def test_cento_e_vinte_num_so_dia_nao_enchem_o_dia_seguinte():
    ids = [e.id for e in SHELL.carrega()][:120]
    feitas = [fez(0, i) for i in ids]
    assert [len(no_dia(d, feitas)) for d in range(3)] == [0, 0, 3]
    assert len(no_dia(2, feitas, limite=99)) > 3


def test_a_data_do_exame_encurta_a_espera():
    #: Ten days to go: no wait is over two, whenever the date was written down.
    certos = [*APRENDEU, fez(2, A), fez(9, B)]
    assert vem(range(9, 31), certos) == [30]
    for hoje in range(9, 13):
        assert bool(no_dia(hoje, certos, dias_ate_exame=19 - hoje)) \
            == (hoje >= 11)
    #: A fifth, rounded down: ten days are two, and nine are one.
    assert not no_dia(1, APRENDEU, dias_ate_exame=9)
    assert no_dia(1, APRENDEU, dias_ate_exame=8)
    #: At the door, every day; and once it is over, as if there were none.
    assert no_dia(1, APRENDEU, dias_ate_exame=1)
    assert not no_dia(0, APRENDEU, dias_ate_exame=1)
    assert vem((1, 2), APRENDEU, dias_ate_exame=0) == [1, 2]
    assert not no_dia(10, [*APRENDEU, fez(5, A)], dias_ate_exame=-9)


def test_o_que_tem_data_futura_nao_conta():
    amanha = [fez(9, i) for i in (A, B, C)]
    assert not vem(range(9), amanha) and no_dia(11, amanha)
    assert no_dia(2, [*amanha, *APRENDEU]) == no_dia(2, APRENDEU)
    #: Nor does a solution seen in it hide that it had been seen before.
    assert no_dia(1, [], [viu(A, 0, 9)]) == [A]
    assert not vem(range(9), [], [viu(A, 9)])
    #: `help` knows of it all the same: that one was not solved alone.
    assert not vem(range(9), [*APRENDEU[1:], fez(0, A, ajuda=SOLUCAO)],
                   [viu(A, 9)])


def test_exportar_e_importar_da_a_mesma_fila(tmp_path):
    feitas, vistas, *_ = vive(14, 2, .6, .6)
    tudo = {"ft42": 2, "attempts": feitas, "revealed": vistas}
    #: Half here and all of it there, brought together out of order.
    metade = {"ft42": 2, "attempts": feitas[len(feitas) // 2:]}
    with Progress(tmp_path / "a.db") as casa, \
            Progress(tmp_path / "b.db") as escola:
        casa.import_(tudo)
        escola.import_(metade)
        escola.import_(casa.export())
        for dados in (casa.export(), escola.export()):
            for dia in range(14, 40):
                assert no_dia(dia, dados["attempts"], dados["revealed"]) \
                    == no_dia(dia, feitas, vistas)
        #: Of before `origin`, `help` and `last_at`: they count as solved.
        antigo = {"ft42": 1, "attempts": [
            {k: t[k] for k in ("exercise", "passed", "at")}
            for t in APRENDEU], "revealed": [{"exercise": B, "at": em(-3)}]}
        with Progress(tmp_path / "c.db") as velha:
            velha.import_(antigo)
            dados = velha.export()
        assert no_dia(2, dados["attempts"], dados["revealed"]) == [RESTO[0]]


@pytest.fixture()
def fuso(monkeypatch):
    def muda(nome):
        monkeypatch.setenv("TZ", nome)
        time.tzset()
    yield muda
    monkeypatch.undo()
    time.tzset()


@pytest.mark.parametrize("onde", [LISBOA, "UTC0", "JST-9", "PST8PDT"])
@pytest.mark.parametrize("dia", [
    date(2026, 3, 27), date(2026, 3, 28), date(2026, 3, 29),
    date(2026, 10, 23), date(2026, 10, 24), date(2026, 10, 25)])
@pytest.mark.parametrize("hora", [0.25, 23.75])
def test_a_mudanca_de_hora_nao_muda_o_dia(fuso, onde, dia, hora):
    """A day has 23 or 25 hours twice a year, and at a quarter past midnight
    it is still the day before in UTC. The learner's day is what counts."""
    fuso(onde)
    d = (dia - ZERO).days
    feitas = [fez(d, i, hora=hora) for i in (A, B, C)]
    assert vem(range(d, d + 4), feitas) == [d + 2, d + 3]


# ---------------------------------------------------------------------------
#  Around them
# ---------------------------------------------------------------------------

def test_o_mesmo_minuto_pode_ser_de_dois_dias():
    antes, depois = 24 - 1 / 3600, 24 + 1 / 3600
    assert vem(range(5), [fez(0, i, hora=antes) for i in (A, B, C)])[0] == 2
    assert vem(range(5), [fez(0, i, hora=h) for i, h in (
        (A, antes), (B, antes), (C, depois))])[0] == 3
    #: And the day after the solution begins at midnight, not a day later.
    assert not vem(range(9), [fez(1, A, hora=1)], [viu(A, 0)])


def test_o_relogio_para_tras_nao_muda_a_ordem():
    """Written later, and dated before: by date, as in an import."""
    certos = [*APRENDEU, fez(2, A), fez(9, B)]
    assert vem(range(40), certos[::-1]) == vem(range(40), certos)


def test_o_que_ja_nao_existe_nao_conta_nem_volta():
    outros = [fez(0, f"shell/{n}") for n in ("901", "902", "903")]
    assert not vem(range(9), outros, [viu("shell/901", 0)])
    #: Archived: in no list, so what is left of its subject decides.
    sem_c = materias([e for e in SHELL.carrega() if e.id != C], SHELL.temas())
    assert not vem(range(9), APRENDEU, (), sem_c)
    assert no_dia(2, [*APRENDEU, fez(0, RESTO[0])], (), sem_c) == [RESTO[1]]


def test_um_por_fazer_do_exame_nunca_vem():
    exame = do_nome("exame")
    deles = materias(exame.carrega(), exame.temas())
    assert not any(m.novos for m in deles)
    for m in deles:
        feitos = list(m.niveis)[:3]
        assert no_dia(2, [fez(0, i, hora=9 + n) for n, i in enumerate(feitos)],
                      (), deles) == [feitos[0]]
    #: And C is not reviewed in Python, nor any of them in two subjects.
    assert all(len({i.partition("/")[0] for i in m.niveis}) == 1
               for m in deles)
    assert sorted(i for m in deles for i in m.niveis) \
        == sorted(e.id for e in exame.carrega())


def test_o_que_vai_mais_fundo_nao_vem_por_fazer():
    base = SHELL.temas()[0].base
    feitas = [fez(0, i, hora=9 + n / 60) for n, i in enumerate(base)]
    assert no_dia(2, feitas) == [A] and len(DELA[0].niveis) > len(base)
    assert [m.novos for m in DELA] == [t.base for t in SHELL.temas()]


ESCOLHA = [Materia({"a": 1, "b": 1, "c": 2, "d": 3, "e": 2, "f": 1},
                   ("a", "b", "c", "d", "e")), Materia({"x": 1}, ("x",)),
           Materia({"y": 1, "z": 1}, ("y", "z"))]


def test_que_exercicio_da_materia():
    feitas = [fez(0, "a", hora=3), fez(0, "b", hora=2), fez(0, "c", hora=4)]
    vem_hoje = lambda *mais: no_dia(2, [*feitas, *mais], (), ESCOLHA)  # noqa: E731
    assert vem_hoje() == ["e"]  # «d» is harder, «f» is not one to start with
    #: Then the one solved the longest ago, and never one tried today.
    assert vem_hoje(fez(1, "e")) == ["b"]
    assert vem_hoje(fez(2, "e", False)) == ["b"]
    assert vem_hoje(fez(1, "e"), fez(1, "b", hora=5)) == ["a"]
    #: The solution of «e» is open today: there is nothing to find out in it.
    assert no_dia(2, feitas, [viu("e", 2)], ESCOLHA) == ["b"]


def test_uma_materia_pequena_aprende_se_com_todos():
    assert no_dia(2, [fez(0, "x")], (), ESCOLHA) == ["x"]
    assert not no_dia(2, [fez(0, "y")], (), ESCOLHA)
    assert no_dia(3, [fez(0, "y"), fez(1, "z")], (), ESCOLHA) == ["y"]


def test_um_que_nao_ensina_nada_nao_rebenta():
    solto = SimpleNamespace(id="shell/901", level=1, teaches=())
    assert no_dia(2, [fez(0, solto.id)], (), materias([solto], ())) \
        == [solto.id]


def test_a_ordem_e_uma_de_cada_materia():
    feitas = [*(fez(1, i) for i in "abc"), fez(0, "x"), fez(0, "y")]
    vistas = [viu("z", 4)]
    #: First what was seen; then what is due the longest.
    assert no_dia(9, feitas, vistas, ESCOLHA) == ["z", "x", "e"]
    #: The longest ago first, and two of the same subject on two days.
    assert no_dia(9, [], [viu("z", 4), viu("a", 3), viu("b", 2)],
                  ESCOLHA) == ["b", "z"]
    #: Those already reviewed today are taken from the limit, once each.
    hoje = [fez(9, "z", False, "review", hora=h) for h in (8, 9)]
    for limite, vem_hoje in ((3, ["x", "e"]), (2, ["x"]), (1, []), (0, [])):
        assert no_dia(9, [*feitas, *hoje], vistas, ESCOLHA,
                      limite=limite) == vem_hoje


def test_a_solucao_vista_entre_duas_datas():
    """Seen on days 0, 5 and 9, and only 0 and 9 are on record: the one of day
    5 was copied, and `help` is what says so."""
    feitas = [fez(0, "x", ajuda=SOLUCAO), fez(5, "x", ajuda=SOLUCAO)]
    assert no_dia(7, feitas, [viu("x", 0, 5)], ESCOLHA) == ["x"]
    assert no_dia(9, feitas, [viu("x", 0, 9)], ESCOLHA) == []
    #: Solved the day after the first time, and seen again much later: it was
    #: learned, and what is on record of then still says so.
    feitas = [fez(0, "x", False), fez(1, "x", ajuda=SOLUCAO)]
    assert no_dia(9, feitas, [viu("x", 0, 9)], ESCOLHA) == ["x"]
