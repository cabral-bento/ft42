"""What each rank is: the table, and the marks on the exercises of the old exam.

The exams of ranks 03 to 05 are in Python today. The 14 exercises in C with
those numbers stay, and say so wherever they show up; the only one of rank 06
says what its grader leaves out.
"""

from __future__ import annotations

import json
import re
import shlex

import pytest

from ft42 import cli, rendu
from ft42.cli import build_parser
from ft42.core import ranks
from ft42.ui import screens
from terminal24 import desenha
from test_cartao import abre_ctx, casa  # noqa: F401  two fixtures

MARCA = {"pt": "C · currículo antigo", "en": "C · old curriculum",
         "fr": "C · ancien cursus"}
SO_ISTO = {"pt": "só se verifica a chamada sem argumentos",
           "en": "only the call with no arguments is checked",
           "fr": "seul l'appel sans arguments est vérifié"}
COMO = pytest.mark.parametrize("lang", list(MARCA))
MINI = "exame/060-mini_serv"


def antigos(ctx) -> list:
    """Counted by the ids, and not asked of the code."""
    return [e for e in ctx.exame if e.id[6:8] in ("03", "04", "05")]


def tudo(ctx, ecra) -> list[str]:
    """Every line of a screen, as someone sees them who presses `n` to the end."""
    linhas = []
    for vt in desenha(ctx, ecra, ["n"] * 45):
        assert vt.rolou == 0
        linhas += [l for l in vt.linhas()[3:] if l not in linhas]
    return linhas


def da_lista(linhas, titulo: str) -> str:
    """The line of a list with this title."""
    achadas = [l for l in linhas if re.search(
        rf" \d+ +(\S+ +)?{re.escape(titulo)}(  |$)", l)]
    assert len(achadas) == 1, (titulo, achadas)
    return achadas[0]


def escreve(ctx, capsys, faz, *args) -> str:
    """What a command prints, on one line."""
    capsys.readouterr()
    faz(ctx, *args)
    return " ".join(capsys.readouterr().out.split())


@COMO
def test_os_14_dizem_que_sao_antigos_em_todo_o_lado(abre_ctx, capsys, lang):
    """In the lists, the search, the exercise, the concept, the path and
    `ft42 list`; and no other exercise says it."""
    ctx, marca = abre_ctx(lang), MARCA[lang]
    velhos = antigos(ctx)
    assert len(velhos) == 14
    de_todos = tudo(ctx, screens.Track("exame", "exames"))
    dos_ranks = [l for n in ("03", "04", "05")
                 for l in tudo(ctx, screens.Track(f"exame/{n}", n))]
    for e in velhos:
        for linhas in (de_todos, dos_ranks):
            assert da_lista(linhas, e.title).endswith(marca)
        assert da_lista(tudo(ctx, screens.Search(e.id)), e.title) \
            .endswith(marca)
        aberto, = desenha(ctx, screens.abre(ctx, e))
        assert aberto.onde(marca) and "0" in \
            aberto.linhas()[aberto.onde(marca) - 1]
        for conceito in e.teaches:
            assert da_lista(tudo(ctx, screens.ConceptScreen(conceito)),
                            e.title).endswith(marca)
    #: Two of them teach no concept of the ladder, and no path has them.
    assert {e.title for e in velhos if not e.teaches} == {"bsq", "life"}

    caminhos = 0
    for projeto in ctx.projetos:
        quantos = [sum(e.id in etapa.exercicios for e in velhos)
                   for etapa in ctx.caminho(projeto).etapas]
        alto, = desenha(ctx, screens.ProjetoCaminho(projeto), rows=90)
        no_ecra = " ".join(alto.linhas())
        escrito = escreve(ctx, capsys, cli.cmd_percurso, projeto.id)
        for texto in (no_ecra, escrito):
            assert re.findall(rf"(\d+) (?:destes|of these|de ceux-ci) ?: "
                              + marca, texto) == [
                str(n) for n in quantos if n], projeto.id
        caminhos += any(quantos)
    assert caminhos

    listado = escreve(ctx, capsys, cli.cmd_list)
    for e in (*velhos, ctx.by_id[MINI]):
        assert f"{e.id.split('/')[1]} {e.title} {marca}" in listado
    assert listado.count(marca) == 15
    for linhas in (de_todos, tudo(ctx, screens.Track("exame/02", "02"))):
        assert sum(marca in l for l in linhas) == (
            15 if linhas is de_todos else 0)
    for eid in ("exame/020-first_word", "python/136", "shell/030"):
        aberto, = desenha(ctx, screens.abre(ctx, ctx.by_id[eid]))
        assert not aberto.onde(marca)


@COMO
def test_mini_serv_diz_o_que_nao_verifica(abre_ctx, capsys, lang):
    """A program that only writes «Wrong number of arguments» passes."""
    ctx, frase = abre_ctx(lang), SO_ISTO[lang]
    e = ctx.by_id[MINI]
    #: The day it has a case with arguments, the sentence is no longer true.
    assert all(not caso.args for caso in e.cases)
    aberto, = desenha(ctx, screens.abre(ctx, e))
    assert aberto.onde(MARCA[lang]) and aberto.onde(frase)
    for ecra in (screens.Search("mini_serv"), screens.Track("exame/06", "06"),
                 screens.Track("exame", "exames")):
        linhas = tudo(ctx, ecra)
        onde = linhas.index(da_lista(linhas, "mini_serv"))
        assert MARCA[lang] in linhas[onde]
        assert linhas[onde + 1].strip() == frase
    assert f"mini_serv {MARCA[lang]} {frase}" in escreve(
        ctx, capsys, cli.cmd_list)


def test_a_fila_de_python_existe_no_pack(abre_ctx):
    ctx = abre_ctx()
    python = {e.id for e in ctx.python}
    for rank in ranks.RANKS:
        assert ctx.track(f"exame/{rank.numero}"), rank
        if rank.lingua != "python":
            assert not rank.fila
            continue
        assert len(set(rank.fila)) == len(rank.fila) == 17
        assert set(rank.fila) <= python
    assert [r.numero for r in ranks.RANKS if r.lingua == "python"] == [
        "03", "04", "05"]
    assert [r.numero for r in ranks.RANKS if r.exame] == ["02"]
    assert {e.id[6:8] for e in ctx.exame} == {r.numero for r in ranks.RANKS}


@COMO
def test_o_aviso_de_cada_rank(abre_ctx, lang):
    """Two lines that fit, in the three languages."""
    ctx = abre_ctx(lang)
    for rank in ranks.RANKS:
        linhas = ranks.aviso(rank, lang).splitlines()
        assert len(linhas) == (0 if rank.numero == "02" else 2)
        assert all(len(l) <= 61 for l in linhas)
    assert "Python" in ranks.aviso(ranks.do("04"), lang)
    assert ctx.canvas().width >= 63


# ===========================================================================
#  `ft42 drill --rank`
# ===========================================================================


@pytest.fixture
def drill(abre_ctx, capsys):
    """`ft42 drill <args>`: the exit code and the lines it wrote."""
    def pede(ctx, *args):
        capsys.readouterr()
        codigo = rendu.cmd_rendu(
            ctx, build_parser().parse_args(["drill", *args]))
        return codigo, capsys.readouterr().out.splitlines()
    return pede


@COMO
@pytest.mark.parametrize("nome", ["ft42-rendu", "os meus"])
def test_drill_do_rank_03_diz_o_comando_de_python(abre_ctx, drill, casa, lang,
                                                  nome):
    """The command alone on its line; typed as it is, it opens a Python one."""
    ctx, onde = abre_ctx(lang), casa / nome
    codigo, saiu = drill(ctx, "--rank", "3", "--dir", str(onde), "--status")
    texto = " ".join(" ".join(saiu).split())
    assert codigo == 0 and MARCA[lang] in texto and "broken_gnl" in texto
    comando = next(l.strip() for l in saiu if l.startswith("    ft42 drill"))
    assert ("--dir" in comando) == (nome != "ft42-rendu")

    codigo, saiu = drill(ctx, *shlex.split(comando)[2:], "--status")
    assert codigo == 0 and rendu.em_subject(onde)[0].startswith("python/")
    assert MARCA[lang] not in " ".join(saiu)


def test_so_se_avisa_onde_se_treina(abre_ctx, drill):
    """`--grade` runs inside vim, on every save: the verdict and nothing else."""
    ctx = abre_ctx()
    assert "Python" in " ".join(drill(ctx, "--rank", "03", "--status")[1])
    assert "Python" in " ".join(drill(ctx, "--status")[1]), "on coming back"
    for args in (["--grade"], ["--next"], ["--rank", "02", "--status"],
                 ["--rank", "01", "--status"]):
        assert "Python" not in " ".join(drill(ctx, *args)[1]), args


@COMO
def test_drill_do_rank_06_nao_comeca_sessao(abre_ctx, drill, casa, lang):
    """It says so, and what there is; the session that was there stays."""
    ctx = abre_ctx(lang)
    drill(ctx, "--rank", "02", "--status")
    sessao = casa / "ft42-rendu" / ".sessao.json"
    antes = sessao.read_text(), rendu.em_subject(ctx.pasta)
    for args, sai in (([], 1), (["--status"], 1), (["--exam"], 1),
                      (["--grade"], 2)):
        codigo, saiu = drill(ctx, "--rank", "6", *args)
        texto = " ".join(" ".join(saiu).split())
        assert codigo == sai, args
        assert ranks.aviso(ranks.do("06"), lang).split("\n")[0] in texto
        assert SO_ISTO[lang] in texto and "rendu>" not in texto
        assert (sessao.read_text(), rendu.em_subject(ctx.pasta)) == antes
    #: No dead end: the command it gives opens the exercise.
    comando = next(l.strip() for l in saiu if l.startswith("    ft42"))
    assert comando == f"ft42 shell {MINI}" and MINI in ctx.by_id


def test_uma_sessao_do_rank_06_continua(abre_ctx, drill, casa, monkeypatch):
    """Whoever was already in it, from the version before, loses nothing."""
    ctx = abre_ctx()
    pasta = casa / "ft42-rendu"
    pasta.mkdir()
    (pasta / ".sessao.json").write_text(json.dumps(
        {"trilho": "exame", "rank": "06", "actual": MINI, "modo": "ordem",
         "nivel": 0, "fim": 0}))
    monkeypatch.setattr("builtins.input", lambda *_: "q")
    codigo, saiu = drill(ctx)
    assert codigo == 0
    assert any("ainda não prepara este exame" in l for l in saiu)
    assert any(l.startswith(" mini_serv") for l in saiu)
    assert rendu.em_subject(pasta)[0] == MINI
