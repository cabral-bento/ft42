"""The order of study is in `packs/ordem/`, and not in the ids.

Each track has its file. Here one is changed, as a later version will: two
exercises swap places and one is archived. Nothing of the learner's may be lost.
"""

from __future__ import annotations

import re
from dataclasses import replace

import pytest
from terminal24 import desenha

from ft42 import app, cli, prova, rendu, respostas
from ft42.core import ordem, ranks, traducao
from ft42.core.cpack import load_c_pack
from ft42.core.ordem import Ordem, OrdemError
from ft42.core.shellpack import load_shell_pack
from ft42.core.trilhos import PACKS, TRILHOS
from ft42.sessao import da_sessao
from ft42.ui import screens

NOTA = {"pt": "mais 1 arquivado", "en": "plus 1 archived",
        "fr": "plus 1 archivé"}


@pytest.mark.parametrize("trilho", TRILHOS, ids=lambda t: t.nome)
def test_cada_exercicio_esta_uma_so_vez_na_ordem_ou_no_arquivo(trilho):
    """`le` refuses one that is there twice."""
    dela = ordem.le(PACKS, trilho.nome)
    carregados = [e.id for e in trilho.carrega()]
    assert dela.ids
    assert sorted((*dela.ids, *dela.arquivados)) == sorted(carregados)
    assert tuple(carregados) == (*dela.ids, *dela.arquivados)


def test_as_filas_dos_ranks_nao_tem_arquivados():
    arquivados = {i for t in TRILHOS for i in t.arquivados()}
    assert not arquivados & {i for r in ranks.RANKS for i in r.fila}


# ---------------------------------------------------------------------------
#  Another order
# ---------------------------------------------------------------------------


@pytest.fixture
def muda(monkeypatch):
    """`muda(track, primeiros=[...], arquivados=[...])`."""
    le, novas = ordem.le, {}

    def nova(packs, trilho):
        antes = le(packs, trilho)
        primeiros, arquivados = novas.get(trilho, ((), ()))
        return Ordem((*primeiros, *(i for i in antes.ids if i not in
                                    {*primeiros, *arquivados})), arquivados)

    monkeypatch.setattr(ordem, "le", nova)
    return lambda trilho, primeiros=(), arquivados=(): novas.update(
        {trilho: (tuple(primeiros), tuple(arquivados))})


def abre(tmp_path, lang="pt"):
    return app.Context(tmp_path / "p.db", lang=lang)


def test_a_ordem_manda_e_nao_o_id(muda, tmp_path, monkeypatch):
    muda("shell", ["shell/003", "shell/001"])
    muda("make", ["make/002", "make/001"])
    #: A word they all have: the search ties, and the order decides.
    localiza = traducao.localiza
    monkeypatch.setattr(traducao, "localiza", lambda e, lang: replace(
        localiza(e, lang), statement="ft42-comum"))
    with abre(tmp_path) as ctx:
        assert [e.id for e in ctx.track("shell")][:4] \
            == ["shell/003", "shell/001", "shell/002", "shell/004"]
        ctx.learner.declare(*ctx.curriculum.concepts)
        assert ctx.next_exercise("shell").id == "shell/003"
        assert ctx.next_after(ctx.by_id["shell/003"]).id == "shell/001"
        #: What mixes tracks, or sorts by level, keeps it too.
        for ids in ([i.id for i in ctx.curriculum.available(
                        ctx.learner.mastered)],
                    [h.id for h in ctx.index.query("ft42-comum", 9999)]):
            assert [i for i in ids if i in ("shell/001", "shell/002",
                                            "shell/003")] \
                == ["shell/003", "shell/001", "shell/002"]
        feito = [i for p in ctx.projetos for e in ctx.caminho(p).etapas
                 for i in e.exercicios if {"make/001", "make/002"}
                 <= set(e.exercicios)]
        assert feito.index("make/002") < feito.index("make/001")
        #: And the training, that starts at the one it is told to go on from.
        make, sessao = ctx.track("make"), respostas.Sessao(tmp_path)
        sessao.modo = "ordem"
        assert rendu.proximo(ctx, sessao, make).id == "make/002"
        assert rendu.proximo(ctx, sessao, make, make[0]).id == "make/001"
        assert rendu.proximo(ctx, sessao, make, make[1]).id == "make/003"


def test_um_arquivado_sai_das_listas_e_fica_com_quem_o_fez(muda, tmp_path):
    """838 solved of 809: it left the total and stayed in the count."""
    alvo = "shell/002"
    with abre(tmp_path) as ctx:
        total, no_trilho = ctx.total, len(ctx.track("shell"))
        for e in ctx.track("shell"):
            ctx.progress.record(e.id, passed=True)
        ctx.progress.record(alvo, passed=False)
        #: From an ft42 newer than this one, brought by `ft42 import`.
        ctx.progress.record("shell/999", passed=True)
        ctx.reload_learner()
        sabia = ctx.learner.mastered
        assert ctx.solved == no_trilho and not ctx.nota_dos_arquivados

    muda("shell", (), [alvo])
    with abre(tmp_path) as ctx:
        #: Still loaded, still counts for what is known, still opens by its id.
        assert ctx.by_id[alvo] and ctx.resolve("2").id == alvo
        assert ctx.learner.mastered == sabia
        assert ctx.runner_for(ctx.by_id[alvo])
        assert ctx.next_after(ctx.by_id[alvo]) is not None
        #: Out of every list and total.
        assert ctx.total == total - 1
        assert ctx.solved == len(ctx.track("shell")) == no_trilho - 1
        titulo = ctx.by_id[alvo].title
        assert alvo not in [e.id for e in ctx.exercises]
        assert alvo not in [h.id for h in ctx.index.query(titulo, 9999)]
        assert alvo not in [i.id for i in ctx.curriculum.available(
            set(ctx.curriculum.concepts))]
        assert alvo not in [i for p in ctx.projetos
                            for i in ctx.caminho(p).ids]


def test_continuar_abre_o_arquivado_que_estava_a_meio(muda, tmp_path):
    """It left the lists while somebody was in the middle of it: enter, and
    `ft42 drill`, went to another one."""
    shell, make = "shell/002", "make/002"
    muda("shell", (), [shell])
    muda("make", (), [make])
    with abre(tmp_path) as ctx:
        ctx.dir = tmp_path / "rendu"
        ctx.progress.record(shell, passed=False)
        assert ctx.para_continuar().id == shell
        assert ctx.para_continuar("shell").id == shell
        assert ctx.para_continuar("make").id == "make/001"

        respostas.prepara(ctx, ctx.pasta, ctx.by_id[make])
        assert ctx.para_continuar().id == make
        assert ctx.para_continuar("make").id == make
        assert ctx.para_continuar("exame/02").id.startswith("exame/02")
        #: One that is solved is over, archived or not.
        ctx.progress.record(make, passed=True)
        assert ctx.para_continuar("make").id == "make/001"


def test_o_drill_segue_no_arquivado_em_que_a_sessao_ia(
        muda, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "rendu"))
    alvo = "make/002"
    drill = ["--db", str(tmp_path / "p.db"), "--no-color", "drill"]
    assert cli.main([*drill, "--track", "make", "--status"]) == 0
    sessao = respostas.Sessao(tmp_path / "rendu")
    sessao.actual = alvo
    sessao.guarda()
    with abre(tmp_path) as ctx:
        respostas.prepara(ctx, sessao.pasta, ctx.by_id[alvo])
    muda("make", (), [alvo])
    capsys.readouterr()
    assert cli.main([*drill, "--status"]) == 0
    assert respostas.Sessao(tmp_path / "rendu").actual == alvo
    with abre(tmp_path) as ctx:
        assert ctx.by_id[alvo].title in capsys.readouterr().out
        corrida = da_sessao(ctx, ctx.by_id[alvo])
        assert corrida and corrida.segue_a_sessao().id == alvo
        #: And when it passes, there is a next one, from the list.
        assert corrida.seguinte().id == "make/001"
        #: One of another track is still not this session's.
        sessao = respostas.Sessao(tmp_path / "rendu")
        assert not rendu._e_da_sessao(ctx, sessao, ctx.track("make"),
                                      ctx.by_id["shell/002"])


def test_os_tentados_nao_passam_do_total(tmp_path):
    """An id that ft42 does not have counted as one more tried."""
    with abre(tmp_path) as ctx:
        for eid in ("shell/001", "shell/999", "outro/001"):
            ctx.progress.record(eid, passed=False)
        vt, = desenha(ctx, screens.ProgressScreen())
        ecra = "\n".join(vt.linhas())
        assert "Fizeste 0 dos" in ecra and "em 1 tentativa\n" in ecra, ecra
        assert "999" not in ecra and "outro/001" not in ecra
        #: Every attempt counts, also the one that passed.
        ctx.progress.record("shell/001", passed=True)
        ctx.progress.record("shell/002", passed=False)
        vt, = desenha(ctx, screens.ProgressScreen())
        assert vt.onde("Fizeste 1 dos") and vt.onde("em 3 tentativas")


@pytest.mark.parametrize("lang", NOTA)
@pytest.mark.parametrize("cols", [40, 80])
def test_os_arquivados_contam_se_a_parte(muda, tmp_path, lang, cols, capsys):
    muda("shell", (), ["shell/002"])
    with abre(tmp_path, lang) as ctx:
        for tela in (screens.Home(), screens.ProgressScreen()):
            vt, = desenha(ctx, tela, cols=cols)
            assert not vt.onde(NOTA[lang]), "nobody solved it"
        for eid in ("shell/001", "shell/002"):
            ctx.progress.record(eid, passed=False)
            ctx.progress.record(eid, passed=True)
        for tela in (screens.Home(), screens.ProgressScreen()):
            vt, = desenha(ctx, tela, cols=cols, rows=60)
            assert vt.onde(NOTA[lang]), "\n".join(vt.linhas())
            assert not vt.onde(ctx.by_id["shell/002"].title)
            assert max(map(len, vt.linhas())) <= cols
        vt, = desenha(ctx, screens.Home(), cols=80)
        assert re.search(r"  1 (feito|done|fait)$", vt.linhas()[0])
        assert vt.onde(NOTA[lang])
        capsys.readouterr()
        cli.cmd_list(ctx)
        saida = re.sub(r"\x1b\[[0-9;]*m", "", capsys.readouterr().out)
        assert f"1/{ctx.total}\n {NOTA[lang]}\n" in saida


def test_um_exame_nao_sorteia_um_arquivado_e_acaba_o_que_o_tem(
        muda, tmp_path):
    """The one in the middle of it goes on: it is in no list, and it opens."""
    with abre(tmp_path) as ctx:
        nivel_0 = [e.id for e in prova.por_nivel(ctx, "02")[0]]
    pasta = tmp_path / "rendu"
    muda("exame", (), nivel_0[1:])
    with abre(tmp_path) as ctx:
        ctx.dir = pasta
        assert [e.id for e in prova.por_nivel(ctx, "02")[0]] == nivel_0[:1]
        p = prova.Prova.comeca(ctx, pasta, "02", 60)
        assert p.actual == nivel_0[0]
    muda("exame", (), nivel_0[:1])
    with abre(tmp_path) as ctx:
        ctx.dir = pasta
        assert ctx.prova.actual == nivel_0[0]
        assert ctx.para_continuar().id == nivel_0[0]


# ---------------------------------------------------------------------------
#  The file
# ---------------------------------------------------------------------------


def escreve(tmp_path, texto: str):
    (tmp_path / "ordem").mkdir(exist_ok=True)
    (tmp_path / "ordem" / "x.toml").write_text(texto, encoding="utf-8")
    return tmp_path


def test_as_fases_cabem_no_mesmo_ficheiro(tmp_path):
    escreve(tmp_path, 'ordem = ["x/2", "x/1"]\narquivados = ["x/3"]\n'
            '[[fases]]\nid = "strings"\nobrigatorios = ["x/2"]\n')
    assert ordem.le(tmp_path, "x") == Ordem(("x/2", "x/1"), ("x/3",))


@pytest.mark.parametrize("texto, porque", [
    ('ordem = ["x/1", "x/1"]\narquivados = []', "mais de uma vez: x/1"),
    ('ordem = ["x/1"]\narquivados = ["x/1"]', "mais de uma vez: x/1"),
    ('ordem = ["x/1"]', "'arquivados' tem de ser uma lista"),
    ('ordem = "x/1"\narquivados = []', "'ordem' tem de ser uma lista"),
    ('ordem = [1]\narquivados = []', "'ordem' tem de ser uma lista"),
    ('ordem = [', "x.toml"),
])
def test_um_ficheiro_mal_escrito_diz_o_que_tem(tmp_path, texto, porque):
    with pytest.raises(OrdemError, match=porque):
        ordem.le(escreve(tmp_path, texto), "x")


def test_um_exercicio_esquecido_vai_para_o_fim_e_o_ft42_abre(monkeypatch):
    todos = [e.id for e in load_shell_pack()]
    monkeypatch.setattr(ordem, "le", lambda *_: Ordem(
        tuple(todos[2:]), (todos[1],)))
    assert [e.id for e in load_shell_pack()] \
        == [*todos[2:], todos[0], todos[1]]


def test_uns_packs_sem_ordem_vao_por_id(tmp_path):
    """The ones a test writes, in a folder of their own."""
    dela = tmp_path / "exames"
    dela.mkdir()
    um = (PACKS / "exames" / "rank01-011-write.toml").read_text()
    (dela / "a.toml").write_text(um, encoding="utf-8")
    ids = [e.id for e in load_c_pack(dela)]
    assert ids and ids == sorted(ids)
