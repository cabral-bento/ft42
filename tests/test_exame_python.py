"""The exam of rank 03, in Python: closed until it has the exercises, and then
the whole of it on the screens, on 24x80.

The exercises are a test pack (`dados/exames-py`): what ft42 ships opens the
rank by itself, when each level has enough of them.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time

import pytest

from ft42 import app, prova, respostas
from ft42.core import exames, pyex, ranks
from ft42.core.verdict import Finding, Report, Severity
from ft42.sessao import da_sessao
from ft42.ui import exercicio, screens
from ft42.ui.screen import Palette, display_width, linhas_de_aviso
from ft42_com_exame import PACK
from terminal24 import RAIZ, Sessao, desenha
from test_cartao import casa  # noqa: F401  a fixture
from test_exame_rendu import drill, exame, pasta, relogio  # noqa: F401

COMO = pytest.mark.parametrize("lang", ["pt", "en", "fr"])
ESTIMATIVA = ("O formato é a nossa melhor estimativa, não o oficial.",
              "The format is our best estimate, not the official one.",
              "Le format est notre meilleure estimation, pas l'officiel.")
EM_C = [f"exame/0{n}" for n in (3, 4, 5)]


@pytest.fixture
def abre(casa, monkeypatch):  # noqa: F811
    """`ctx` with the test pack, or with the one ft42 ships."""
    abertos = []

    def com(pack=PACK, lang="pt"):
        if pack is not None:
            monkeypatch.setattr(exames, "PASTA_PY", pack)
        ctx = app.Context(casa / "p.db", palette=Palette(enabled=False),
                          lang=lang)
        abertos.append(ctx)
        return ctx
    yield com
    for ctx in abertos:
        ctx.close()


def sem_um(tmp_path, quantos=1):
    """The test pack short of the last exercises of level 6."""
    nova = tmp_path / "pack"
    nova.mkdir()
    blocos = (PACK / "rank03.toml").read_text().split("\n[[exercise]]")
    (nova / "rank03.toml").write_text(
        "\n[[exercise]]".join(blocos[:-quantos]))
    return nova


def texto(vt) -> str:
    return " ".join(" ".join(vt.linhas()).split())


def resolve(ctx, *ids) -> None:
    for eid in ids:
        ctx.progress.record(eid, passed=True, seconds=1)


# ===========================================================================
#  When it opens
# ===========================================================================


def test_um_rank_abre_quando_cada_nivel_tem_que_chegue():
    """The 04 and the 05 with the same code: only the table knows them."""
    def ids(rank, niveis, cada):
        return [f"exame-py/{rank}{n}-ex{k}" for n in range(1, niveis + 1)
                for k in range(cada)]

    assert ranks.com_exame([]) == {"02"}
    for rank, niveis in (("03", 6), ("04", 4), ("05", 3)):
        cheio = ids(rank, niveis, 3)
        assert ranks.com_exame(cheio) == {"02", rank}
        for falta in cheio:
            assert ranks.com_exame(set(cheio) - {falta}) == {"02"}
    #: The C ones of those ranks open nothing, however many.
    assert ranks.com_exame(
        f"exame/03{n}-ex{k}" for n in range(1, 7) for k in range(9)) == {"02"}


def test_enquanto_nao_abre_nada_muda(abre, tmp_path):
    """Neither the totals, nor the lists, nor the screen of the rank."""
    com_ele = abre(tmp_path / "vazia")
    antes = (com_ele.total, len(com_ele.track("exame")),
             [e.id for e in com_ele.exercises])
    ecra = desenha(com_ele, screens.EcraRank("03"))[0].linhas()
    assert "o ft42 ainda não o tem" in " ".join(ecra)
    assert not any("Fazer exame" in linha for linha in ecra)

    ctx = abre(sem_um(tmp_path))
    assert ctx.com_exame == {"02"}
    assert (ctx.total, len(ctx.track("exame")),
            [e.id for e in ctx.exercises]) == antes
    assert ctx.track("exame-py/03") == []
    assert desenha(ctx, screens.EcraRank("03"))[0].linhas() == ecra
    #: Loaded all the same: what was solved of it is never lost.
    assert "exame-py/031-dobro" in ctx.by_id


@COMO
def test_o_menu_do_rank_e_a_frase(abre, lang):
    ctx = abre(lang=lang)
    assert ctx.com_exame == {"02", "03"}
    vt = desenha(ctx, screens.EcraRank("03"))[0]
    assert vt.rolou == 0 and any(map(vt.onde, ESTIMATIVA))
    opcoes = [m[1] for m in (re.match(r"  • \d  (.*)", linha)
                             for linha in vt.linhas()) if m]
    assert len(opcoes) == 4
    for opcao, (palavra, quanto) in zip(opcoes, (
            ("Python", ""), ("exam", "180"), ("list", "18"), (" C ", "7"))):
        assert palavra in opcao and quanto in opcao, opcoes
    antigos = desenha(ctx, screens.EcraRank("03"), ["4"])[-1]
    assert antigos.onde(ctx.t("rank.antigo")) and not antigos.onde("dobro")
    #: The other two ranks are as they were.
    for numero in ("04", "05"):
        assert "exam" not in " ".join(
            t[0] for t in screens.EcraRank(numero)._opcoes(ctx)).lower()


@pytest.mark.parametrize("muda", [
    ("exame-py/031-dobro", "exame-py/031-outro"),
    ("exame-py/031-dobro", "exame-py/021-dobro"),
    ("exame-py/031-dobro", "exame-py/dobro"),
    ('signature = "def dobro(n: int) -> int:"\n', ""),
])
def test_um_exercicio_mal_escrito_diz_porque(tmp_path, muda):
    original = (PACK / "rank03.toml").read_text()
    assert muda[0] in original
    (tmp_path / "rank03.toml").write_text(original.replace(*muda, 1))
    with pytest.raises(pyex.PyPackError):
        exames.load_exames_py(tmp_path)


# ===========================================================================
#  The draw, and the C ones
# ===========================================================================


def test_quinhentos_sorteios_completos_e_sem_c(abre, tmp_path):
    ctx, saiu = abre(), set()
    for n in range(500):
        p = prova.Prova.comeca(ctx, tmp_path / "x", "03", 180)
        shutil.rmtree(tmp_path / "x" / p.respostas)
        assert [ranks.nivel(i) for i in p.exercicios] == [1, 2, 3, 4, 5, 6]
        assert all(i.startswith("exame-py/03") for i in p.exercicios)
        saiu |= set(p.exercicios)
    assert len(saiu) == 18, "há exercícios que nunca saem"


def test_um_nivel_a_mais_so_serve_para_treinar(abre, tmp_path):
    """The table says how long the exam is, and not the exercises."""
    ctx = abre()
    antes = ranks.RANKS
    try:
        ranks.RANKS = tuple(r if r.numero != "03" else type(r)(
            "03", "python", fila=r.fila, niveis=4) for r in antes)
        assert prova.Prova.comeca(ctx, tmp_path, "03", 1).total == 4
    finally:
        ranks.RANKS = antes


def test_os_catorze_em_c_ficam_como_estavam(abre, tmp_path):
    antes = abre(tmp_path / "vazia")
    velhos = {r: [e.id for e in antes.track(r)] for r in EM_C}
    assert sum(map(len, velhos.values())) == 14
    resolve(antes, *(i for deste in velhos.values() for i in deste[::2]))
    ctx = abre()
    for lista, ids in velhos.items():
        assert [e.id for e in ctx.track(lista)] == ids
        for i, eid in enumerate(ids):
            assert ctx.progress.stats(eid).solved == (i % 2 == 0)
            assert ranks.marca(eid, "pt") == "C · currículo antigo"
            assert type(ctx.runner_for(ctx.by_id[eid])).__name__ == "CRunner"


# ===========================================================================
#  Training
# ===========================================================================


def test_treinar_da_primeiro_o_percurso_e_depois_os_do_rank(abre):
    ctx = abre()
    rank = ranks.do("03")
    filas = ctx.filas(rank)
    fila = filas[-1]
    assert filas[0] == rank.fila and len(fila) == 35
    visto, actual = [], ctx.para_continuar("python", filas)
    while actual.id in fila and actual.id not in visto:
        visto.append(actual.id)
        resolve(ctx, actual.id)
        actual = ctx.next_after(actual, filas)
    assert visto == list(fila)
    #: From the list, Python leads to Python.
    assert actual.id.startswith("python/")


def test_treinar_salta_o_que_esta_no_exame(abre, pasta):  # noqa: F811
    ctx = abre()
    filas = ctx.filas(ranks.do("03"))
    resolve(ctx, *filas[0])
    prova.Prova.comeca(ctx, pasta, "03", 180)
    exame(pasta, exercicios=["exame-py/031-dobro", "exame-py/032-vogais"])
    ultimo = ctx.by_id[filas[0][-1]]
    assert ctx.next_after(ultimo, filas).id == "exame-py/031-maior"
    assert ctx.para_continuar("python", filas).id != "exame-py/031-dobro"


def test_drill_abre_python_e_o_c_a_meio_acaba_em_c(
        abre, drill, pasta, tmp_path):  # noqa: F811
    velho = abre(tmp_path / "vazia")
    em_c = [e.id for e in velho.track("exame/03")]
    drill(velho, "--rank", "03", "--status")
    assert respostas.Sessao(pasta).actual == em_c[0]

    ctx = abre()
    for pedido in (["--rank", "03", "--status"], ["--status"],
                   ["--rank", "03", "--next"]):
        _, saiu = drill(ctx, *pedido)
        assert respostas.Sessao(pasta).actual in em_c, pedido
    assert "começou em C" in drill(ctx, "--rank", "03", "--status")[1]
    resolve(ctx, *em_c)
    _, saiu = drill(ctx, "--rank", "03", "--status")
    assert respostas.Sessao(pasta).actual == ranks.do("03").fila[0]
    assert "currículo antigo" not in saiu and "em C" not in saiu
    drill(ctx, "--status")
    assert respostas.Sessao(pasta).actual == ranks.do("03").fila[0]


def test_drill_do_zero_abre_python(abre, drill, pasta):  # noqa: F811
    ctx = abre()
    drill(ctx, "--rank", "3", "--status")
    assert respostas.Sessao(pasta).actual == ranks.do("03").fila[0]
    #: And the menu carries on with the same session.
    corrida = da_sessao(ctx, ctx.by_id[ranks.do("03").fila[0]])
    assert len(corrida.conjunto) == 35


@pytest.mark.parametrize("a_outra", [[], ["--rank", "02"]],
                         ids=["empty", "in rank 02"])
def test_mudar_de_pasta_a_meio_nao_acaba_o_rank(
        abre, drill, pasta, a_outra, casa):  # noqa: F811
    """The rank was read from the session of the new folder, which has none or
    another, and rank 03 was over after the first exercise."""
    ctx, fila = abre(), ranks.do("03").fila
    outra = casa / "outra"
    if a_outra:
        drill(ctx, *a_outra, "--dir", str(outra), "--status")
        ctx.dir = None
    drill(ctx, "--rank", "03", "--status")
    corrida = da_sessao(ctx, ctx.by_id[fila[0]])
    assert corrida.seguinte().id == fila[1]
    ctx.pasta = outra
    assert corrida.segue_a_sessao().id == fila[0]
    assert corrida.sessao.pasta == outra
    assert corrida.sessao.rank == ("02" if a_outra else "")
    assert corrida.seguinte().id == fila[1]


# ===========================================================================
#  The help is closed
# ===========================================================================


@COMO
@pytest.mark.parametrize("eid", [
    "shell/001", "make/001", "exame/011-ft_putchar", "python/136"])
def test_com_um_exame_o_treino_nao_da_pistas(
        abre, drill, pasta, lang, eid):  # noqa: F811
    ctx = abre(lang=lang)
    e = ctx.by_id[eid]
    dica = " ".join((e.hints[0] if e.hints else "—").replace(
        "`", "").split())[:25]
    fora = desenha(ctx, exercicio.Exercise(e), ["h"])[-1]
    assert not e.hints or dica in texto(fora)
    ctx.progress.reset(eid)
    prova.Prova.comeca(ctx, pasta, "02", 180)
    for falhas in (0, 9):
        for _ in range(falhas):
            ctx.progress.record(eid, passed=False, seconds=1)
        vt = desenha(ctx, exercicio.Exercise(e), ["h"])[-1]
        assert dica not in texto(vt) and "finish" in texto(vt), eid
        assert vt.rolou == 0
    assert ctx.progress.help_since_last_pass(eid) is None \
        or not ctx.progress.help_since_last_pass(eid)
    ctx.prova.termina()
    assert "finish" not in texto(desenha(ctx, exercicio.Exercise(e), ["h"])[-1])


# ===========================================================================
#  What an answer that passed still has wrong
# ===========================================================================

LONGO = [Finding(Severity.WARN, f"aviso {n} " + "comprido " * 14, why="porque")
         for n in range(4)]


def test_cinco_linhas_de_avisos_no_maximo():
    linhas = linhas_de_aviso("nome", LONGO, 80)
    assert len(linhas) == 5 and "e mais 2" in linhas[-1]
    for largura in (40, 80, 120):
        assert max(map(display_width, linhas_de_aviso(
            "um\x1b[31mnome", LONGO, largura))) < largura
    assert "\x1b" not in "".join(linhas_de_aviso("um\x1b[31mnome", LONGO, 80))
    assert linhas_de_aviso("nome", [], 80) == []


class ComAvisos:
    achados = LONGO

    def __init__(self, exercise) -> None:
        self.id = exercise.id

    def check(self, answer: str) -> Report:
        return Report(self.id, passed_cases=1, total_cases=1,
                      findings=list(self.achados))


@COMO
def test_os_avisos_nao_tiram_o_enunciado_do_ecra(
        abre, monkeypatch, lang, pasta):  # noqa: F811
    """In every exercise in Python, coming from the one before it."""
    ctx = abre(lang=lang)
    monkeypatch.setattr(ComAvisos, "achados", LONGO[:2])
    monkeypatch.setattr(app.Context, "runner_for", lambda _, e: ComAvisos(e))
    monkeypatch.setattr(exercicio.Exercise, "_prepara", lambda *_, **__: None)
    cabeca = ("ENUNCIADO", "STATEMENT", "ÉNONCÉ")
    lista = [*ctx.track("python"), *ctx.track("exame-py/03")]
    for antes, depois in zip(lista, lista[1:]):
        ecra = exercicio.Exercise(depois, "✔ " + "x" * 90, "explica " * 90,
                                avisos=(antes.title, tuple(LONGO[:2])))
        vt = desenha(ctx, ecra)[0]
        assert vt.rolou == 0 and vt.onde(" ⚠ " + antes.title[:20])
        onde = max(map(vt.onde, cabeca))
        assert onde and any(vt.linhas()[onde:onde + 3]), "\n".join(vt.linhas())


def escreve(ctx, eid, corpo) -> None:
    alvo = respostas.resposta(ctx.pasta, ctx.by_id[eid])
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(corpo)


def test_os_avisos_no_menu_no_drill_e_no_exame(
        abre, drill, pasta, monkeypatch):  # noqa: F811
    """With what ft42 ships, whatever the track: they used to be thrown away."""
    ctx = abre(None)
    monkeypatch.setattr(ComAvisos, "achados", LONGO[:1])
    monkeypatch.setattr(app.Context, "runner_for", lambda _, e: ComAvisos(e))
    for eid in ("python/001", "make/001"):
        e = ctx.by_id[eid]
        escreve(ctx, eid, "x\n")
        vt = desenha(ctx, exercicio.Exercise(e), [""])[-1]
        assert vt.onde(f" ⚠ {e.title}: aviso 0"), "\n".join(vt.linhas())
    respostas.prepara(ctx, pasta, e)
    assert f"⚠ {e.title}: aviso 0" in drill(ctx, "--grade")[1]

    p = prova.Prova.comeca(ctx, pasta, "02", 180)
    ecra = exercicio.abre(ctx, ctx.by_id[p.actual])
    for eid in p.exercicios:
        alvo = respostas.resposta(pasta, ctx.by_id[eid], p.respostas)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text("x\n")
    vistos = desenha(ctx, ecra, [""] * p.total)
    for eid, vt in zip(p.exercicios, vistos[1:]):
        assert vt.onde(f" ⚠ {ctx.by_id[eid].title}: aviso 0")
    assert vistos[-1].onde("✔ Exame completo.") and vistos[-1].rolou == 0


@COMO
def test_nada_transborda_e_o_aviso_do_exame_cabe(abre, lang):
    ctx = abre(lang=lang)
    dobro = ctx.by_id["exame-py/031-dobro"]
    for largura in (40, 60, 80, 120):
        ctx.width = largura
        for ecra in (screens.Exames(), screens.EcraRank("03"),
                     exercicio.AntesDoExame("03"),
                     exercicio.Exercise(dobro, avisos=("a", tuple(LONGO)))):
            canvas = ctx.canvas()
            ecra.draw(ctx, canvas)
            assert max(map(display_width, canvas.lines)) <= largura, \
                (largura, ecra)
    ctx.width = None
    vt = desenha(ctx, exercicio.AntesDoExame("03"))[0]
    assert vt.rolou == 0 and "`" not in texto(vt)
    #: Whole, with nothing left under the fold.
    assert vt.onde({"pt": "imita.", "en": "imitate.", "fr": "imite pas."}[lang])


COM_PRINT = "def dobro(n):\n    print(n)\n    return n * 2\n"


@COMO
def test_um_print_esquecido_ve_se_no_ecra_seguinte(
        abre, drill, pasta, lang):  # noqa: F811
    """From the menu, in `ft42 drill`, and with `--grade`."""
    ctx = abre(lang=lang)
    dobro = ctx.by_id["exame-py/031-dobro"]
    escreve(ctx, dobro.id, COM_PRINT)
    vt = desenha(ctx, exercicio.Exercise(dobro), [""])[-1]
    assert vt.onde(" ✔ ") == vt.onde(" ⚠ dobro: ") - 1 > 0
    assert vt.rolou == 0 and "def maior" not in COM_PRINT

    ctx.progress.reset(dobro.id)
    resolve(ctx, *ranks.do("03").fila)
    drill(ctx, "--rank", "03", "--status")
    assert respostas.Sessao(pasta).actual == dobro.id
    corrida = da_sessao(ctx, dobro)
    vt = desenha(ctx, exercicio.ExercicioDaSessao(corrida), [""])[-1]
    assert vt.onde(" ⚠ dobro: ") \
        and respostas.Sessao(pasta).actual != dobro.id

    ctx.progress.reset(dobro.id)
    respostas.prepara(ctx, pasta, dobro)
    assert "⚠ dobro: " in drill(ctx, "--grade")[1]


def test_sem_avisos_o_ecra_e_o_mesmo(abre):
    ctx = abre()
    dobro = ctx.by_id["exame-py/031-dobro"]
    escreve(ctx, dobro.id, dobro.solution)
    vt = desenha(ctx, exercicio.Exercise(dobro), [""])[-1]
    assert not vt.onde("⚠") and vt.onde("DO QUE ACABASTE DE PASSAR")


# ===========================================================================
#  The whole exam, with the real command
# ===========================================================================


def ft42_com_exame(casa, *args) -> Sessao:  # noqa: F811
    fora = ("COLUMNS", "LINES", "FT42_DIR", "FT42_WORK", "NO_COLOR")
    env = {k: v for k, v in os.environ.items() if k not in fora}
    env.update(HOME=str(casa), TERM="xterm-256color",
               PYTHONDONTWRITEBYTECODE="1")
    return Sessao(sys.executable, RAIZ / "tests" / "ft42_com_exame.py", *args,
                  env=env)


@COMO
def test_um_exame_inteiro_do_menu_ao_resultado(casa, lang):  # noqa: F811
    """Six levels, with a failure, a forgotten `print`, ft42 closed halfway;
    and then another one, which runs out of time."""
    (casa / ".ft42").mkdir()
    (casa / ".ft42" / "lang").write_text(f"{lang}\n")
    solucoes = {e.id: e for e in exames.load_exames_py(PACK)}
    pasta = casa / "ft42-rendu"  # noqa: F811

    def agora():
        dados = json.loads((pasta / ".exame.json").read_text())
        return dados, solucoes[dados["exercicios"][dados["nivel"]]]

    def ve(s, nivel):
        """In sight, with nothing pressed: the level, the file, the task."""
        dados, e = agora()
        vt = s.vt
        assert vt.rolou == 0 and f"{nivel}/6" in vt.linhas()[0]
        assert any(linha.strip() == f"~/ft42-rendu/{dados['respostas']}/"
                   f"{e.title}/{e.title}.py" for linha in vt.linhas())
        assert max(map(vt.onde, ("ENUNCIADO", "STATEMENT", "ÉNONCÉ")))
        assert vt.onde(f"`{e.title}`") or vt.onde(e.title)
        return pasta / dados["respostas"] / e.title / f"{e.title}.py", e

    with ft42_com_exame(casa) as s:
        s.le()
        for tecla in ("6", "3"):
            assert s.linha(tecla)
        assert any(map(s.vt.onde, ESTIMATIVA))
        assert s.linha("2") and s.vt.rolou == 0
        assert not (pasta / ".exame.json").exists(), "o relógio já corre"
        assert s.linha()
        for nivel in (1, 2, 3):
            alvo, e = ve(s, nivel)
            if nivel == 2:
                alvo.write_text("def nada():\n    pass\n")
                assert s.linha()
                assert s.vt.onde(" ✘ ") and agora()[0]["nivel"] == 1
                assert agora()[1] is e
            if nivel == 3:
                linhas = e.solution.strip().splitlines()
                alvo.write_text("\n".join(
                    (linhas[0], "    print('aqui')", *linhas[1:])) + "\n")
            else:
                alvo.write_text(e.solution)
            assert s.linha("grademe" if nivel == 1 else "")
            assert s.vt.onde(" ✔ ")
            assert bool(s.vt.onde(f" ⚠ {e.title}: ")) == (nivel == 3)
        ve(s, 4)
        assert not s.linha("q")

    with ft42_com_exame(casa) as s:
        s.le()
        assert s.linha()
        for nivel in (4, 5, 6):
            alvo, e = ve(s, nivel)
            alvo.write_text(e.solution)
            assert s.linha()
        assert s.vt.onde({"pt": "✔ Exame completo.", "en": "✔ Exam complete.",
                          "fr": "✔ Examen terminé."}[lang])
        assert s.vt.onde("6/6") and s.vt.rolou == 0

        assert s.linha("1") and s.linha()
        dados = json.loads((pasta / ".exame.json").read_text())
        assert dados["respostas"] == "exam-2" and dados["nivel"] == 0
        dados["fim"] = time.time() + 2
        (pasta / ".exame.json").write_text(json.dumps(dados))
        acabou = {"pt": "⏱ O tempo acabou.", "en": "⏱ Time is up.",
                  "fr": "⏱ Le temps est écoulé."}[lang]
        time.sleep(2.1)
        assert s.linha()
        assert s.vt.onde(acabou) and s.vt.onde("0/6")


# ===========================================================================
#  ft42 changes in the middle of an exam
# ===========================================================================


def sem(tmp_path, nome, *tirados):
    """The test pack without these ids."""
    nova = tmp_path / nome
    nova.mkdir()
    blocos = (PACK / "rank03.toml").read_text().split("\n[[exercise]]")
    (nova / "rank03.toml").write_text("\n[[exercise]]".join(
        b for b in blocos if not any(f'id = "{t}"' in b for t in tirados)))
    return nova


def test_um_exercicio_retirado_nao_acaba_o_exame(
        abre, drill, pasta, tmp_path):  # noqa: F811
    """The rank closes with it, and the exam that began goes on."""
    p = prova.Prova.comeca(abre(), pasta, "03", 180)
    for n in (0, 1):
        ctx = abre(sem(tmp_path, f"p{n}", p.exercicios[n]))
        assert "03" not in ctx.com_exame and ctx.sem_ajuda
        assert ctx.prova.nivel == n and ctx.prova.fim == p.fim
        novo = ctx.prova.actual
        assert novo != p.exercicios[n] and ranks.nivel(novo) == n + 1
        assert ranks.em_python(novo)
        escreve(ctx, novo, "x")
        alvo = respostas.resposta(pasta, ctx.by_id[novo], p.respostas)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(ctx.by_id[novo].solution)
        vt = desenha(ctx, exercicio.abre(ctx, ctx.by_id[novo]), [""])[-1]
        assert vt.onde(" ✔ ") and f"nível {n + 2}/6" in vt.linhas()[0]


@COMO
@pytest.mark.parametrize("rank", ["02", "03"])
def test_sem_nada_no_nivel_acaba_e_diz_porque(
        abre, drill, pasta, lang, rank, monkeypatch, tmp_path):  # noqa: F811
    ctx = abre(lang=lang)
    p = prova.Prova.comeca(ctx, pasta, rank, 180)
    era = ctx.by_id[p.actual]
    comeco = p.actual[:len(ranks.lista_de(p.actual)) + 1]
    for eid in [e for e in ctx.by_id if e.startswith(comeco)]:
        del ctx.by_id[eid]
    ctx._trilhos["exame"] = [e for e in ctx._trilhos["exame"]
                             if e.id in ctx.by_id]
    ficheiro = pasta / ".exame.json"
    antes = ficheiro.read_text()
    porque = {"pt": "a culpa não é tua", "en": "not your fault",
              "fr": "pas ta faute"}[lang]

    #: With any screen open, and once.
    vistos = desenha(ctx, screens.Home(), ["", ""])
    assert porque in texto(vistos[0]) and "0/" in texto(vistos[0])
    assert vistos[0].rolou == 0 and "3h00" not in texto(vistos[0])
    assert porque not in texto(vistos[1])
    dados = json.loads(ficheiro.read_text())
    assert dados["retirado"] and dados["acabou"] < p.fim - 9000
    assert not ctx.sem_ajuda

    for pedido in (["--status"], ["--grade"], ["--exam", "--grade"]):
        ficheiro.write_text(antes)
        respostas.prepara(ctx, pasta, era, p.respostas)
        codigo, saiu = drill(ctx, *pedido, *(
            ["--rank", rank] if "--exam" in pedido else []))
        assert codigo == 2 and porque in saiu, (pedido, saiu)


# ===========================================================================
#  What is said, and what is not said twice
# ===========================================================================


@COMO
def test_sem_pistas_diz_o_comando_do_exame(
        abre, pasta, lang, tmp_path):  # noqa: F811
    ctx = abre(lang=lang)
    prova.Prova.comeca(ctx, pasta, "03", 180)
    e = ctx.by_id["python/001"]
    for dir_ in (None, tmp_path / "outra"):
        ctx.dir = dir_
        vt = desenha(ctx, exercicio.Exercise(e), ["h"])[-1]
        assert "ft42 exam --rank 03" in texto(vt) and vt.rolou == 0
        assert "--dir" not in texto(vt)


@COMO
def test_o_aviso_do_compilador_ve_se(abre, lang):
    """The real one: title, and the line that says what and where."""
    ctx = abre(None, lang=lang)
    e = ctx.by_id["exame/021-max"]
    #: `-Werror` stops nearly all of them; this is how one gets through.
    relatorio = ctx.runner_for(e).check(
        e.solution + '\n#pragma GCC diagnostic warning "-Wunused-variable"\n'
        "int sobra(void)\n{\n    int por_usar;\n    return 1;\n}\n")
    assert relatorio.resolvido, relatorio.findings
    for largura in (60, 80, 120):
        linhas = linhas_de_aviso("max", relatorio.sorted_findings(), largura)
        junto = " ".join(linhas)
        assert "max.c:" in junto and "/ft42-" not in junto
        assert len(linhas) <= 5
        assert max(map(display_width, linhas)) < largura
    assert "por_usar" in junto


def test_apagado_a_seguir_a_falhar_so_diz_uma_coisa(abre):
    ctx = abre()
    dobro = ctx.by_id["exame-py/031-dobro"]
    escreve(ctx, dobro.id, "")
    alvo = respostas.resposta(ctx.pasta, dobro)
    _, falhou, depois = desenha(
        ctx, exercicio.Exercise(dobro), ["", alvo.unlink, ""])
    assert falhou.onde(" ✘ ")
    assert not depois.onde(" ✘ ") and depois.onde("esse ficheiro não existe")
