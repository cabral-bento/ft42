"""What each rank is: the table, and the marks on the exercises of the old exam.

The exams of ranks 03 to 05 are in Python today. The 14 exercises in C with
those numbers stay, and say so wherever they show up; the only one of rank 06
says what its grader leaves out. The last part is the screens: what each rank
offers, and in which order.
"""

from __future__ import annotations

import json
import re
import shlex
import time
from pathlib import Path

import pytest

from ft42 import cli, rendu
from ft42.cli import build_parser
from ft42.core import ranks
from ft42.ui import screens
from terminal24 import desenha, ft42
from test_cartao import CERTO, abre_ctx, casa  # noqa: F401  two fixtures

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


# ===========================================================================
#  The screens: `Exames`, and the one of each rank
# ===========================================================================

OPCAO = re.compile(r"  • (\d+) +(.+)")


def opcoes(vt) -> dict[str, str]:
    """What a screen offers, by the number to type."""
    return dict(m.groups() for l in vt.linhas() if (m := OPCAO.match(l)))


def resolve(ctx, *ids: str) -> None:
    for eid in ids:
        ctx.progress.record(eid, passed=True)


def responde(ctx, eid: str) -> None:
    """The right answer, in the file where the screen says it goes."""
    e = ctx.by_id[eid]
    alvo = rendu.resposta(ctx.pasta, e)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(CERTO)


def aberto(vt) -> str:
    """The exercise on the screen, by the breadcrumbs: `136 A primeira…`."""
    return vt.linhas()[1].split(" › ")[-1]


def titulo(ctx, eid: str) -> str:
    return f"{eid.split('/')[1]} {ctx.by_id[eid].title}"


@COMO
def test_os_ecras_dos_ranks_cabem(abre_ctx, lang):
    """Whole in 80x24, in the three languages, and with a way to go on."""
    ctx = abre_ctx(lang)
    resolve(ctx, "exame/020-fizzbuzz", "python/136", "python/212")
    todos, = desenha(ctx, screens.Exames())
    assert [l.split()[1] for l in opcoes(todos).values()] == [
        r.numero for r in ranks.RANKS]
    feitos = {n: re.findall(r"\d+/\d+", l) for n, l in opcoes(todos).items()}
    assert feitos == {"1": ["0/131"], "2": ["1/55"], "3": ["2/17"],
                      "4": ["2/17"], "5": ["2/17"], "6": []}
    for rank in ranks.RANKS:
        tem = bool(rank.lingua)
        for vt in (todos, *desenha(ctx, screens.EcraRank(rank.numero),
                                   ["2"] if rank.exame else [])):
            assert vt.rolou == 0
            assert not any(re.search(r"\d–\d+ (de|of|sur) \d", l)
                           for l in vt.linhas()), "um texto cortado"
            assert not any(len(l) > 80 for l in vt.linhas())
        for linha in ranks.aviso(rank, lang).splitlines():
            assert vt.onde(linha)
        assert bool(opcoes(vt)) == tem
        assert bool(re.search(r"enter " + ctx.t("tecla.treinar"),
                              " ".join(vt.linhas()))) == tem


def test_a_lista_do_rank_02_tem_55(abre_ctx):
    """`Exames → rank 02 → lista`: on all its pages, and of no other rank."""
    ctx = abre_ctx()
    _, _, do_rank = desenha(ctx, screens.Home(), ["4", "2"])
    ver = next(n for n, l in opcoes(do_rank).items() if "lista" in l)
    assert "55" in opcoes(do_rank)[ver]
    linhas = set()
    for vt in desenha(ctx, screens.Home(), ["4", "2", ver, *["n"] * 12])[3:]:
        assert vt.linhas()[1].endswith("› rank 02 › lista")
        linhas |= {m.group(1) for l in vt.linhas()
                   if (m := re.fullmatch(r" +\S \d+ +(\w+)", l))}
    assert linhas == {e.title for e in ctx.exame if e.id[6:8] == "02"}
    assert len(linhas) == 55


@COMO
@pytest.mark.parametrize("rank", ["03", "04", "05"])
def test_rank_03_oferece_python_primeiro(abre_ctx, lang, rank):
    """And says that it is the language, and not the exam."""
    ctx = abre_ctx(lang)
    vt, por_numero = desenha(ctx, screens.EcraRank(rank), ["1"])
    primeira, segunda = opcoes(vt).values()
    assert "Python" in primeira and "Python" not in segunda
    assert ctx.by_id["python/136"].title in primeira
    _, por_enter = desenha(ctx, screens.EcraRank(rank), [""])
    assert aberto(por_numero) == aberto(por_enter) == titulo(ctx, "python/136")
    velhos = [e for e in antigos(ctx) if e.id[6:8] == rank]
    assert segunda.split("  ")[-1].strip().startswith(f"{len(velhos)}, ")
    _, lista = desenha(ctx, screens.EcraRank(rank), ["2"])
    assert sum(l.endswith(MARCA[lang]) for l in lista.linhas()) == len(velhos)


@COMO
def test_rank_06_nao_tem_treinar(abre_ctx, lang):
    """Nothing to choose; and no dead end either: `mini_serv` and back."""
    ctx = abre_ctx(lang)
    todos, ecra, um, enter, procura, exercicio = desenha(
        ctx, screens.Exames(), ["6", "1", "", "/mini_serv", "1"])
    assert ecra.onde(ranks.aviso(ranks.do("06"), lang).split("\n")[0])
    assert not opcoes(ecra) and not re.search(
        "treinar|practi|entraîner|enter ", " ".join(ecra.linhas()), re.I)
    for vt in (um, enter):
        assert vt.linhas()[1].endswith("› rank 06")
    assert ecra.onde("/mini_serv") and procura.onde(SO_ISTO[lang])
    assert aberto(exercicio) == titulo(ctx, MINI)
    assert exercicio.onde(SO_ISTO[lang])
    *_, volta = desenha(ctx, screens.Exames(), ["6", "v"])
    assert volta.linhas() == todos.linhas()


@COMO
@pytest.mark.parametrize("nome", ["ft42-rendu", "os meus"])
def test_fazer_exame_da_o_comando_que_o_comeca(abre_ctx, casa, monkeypatch,
                                               capsys, lang, nome):
    """Alone on its line, on the screen and on the terminal after leaving;
    typed as it is, it starts the exam of rank 02 in the person's folder."""
    ctx = abre_ctx(lang)
    ctx.pasta = casa / nome
    #: Wide enough for the temporary folder, which may have a long name.
    vt, dado = desenha(ctx, screens.EcraRank("02"), ["2"], cols=400)
    comando = next(l.strip() for l in dado.linhas() if "    ft42" in l)
    assert ctx.ao_sair.strip() == comando
    assert ("--dir" in comando) == (nome != "ft42-rendu")
    assert opcoes(dado) == opcoes(vt), "fica no mesmo ecrã"
    assert not (ctx.pasta / ".sessao.json").exists()

    monkeypatch.setattr("builtins.input", lambda *_: "q")
    args = build_parser().parse_args(shlex.split(comando)[1:])
    assert (cli.cmd_exame(ctx, args.rank, args.minutos)
            if args.command == "exam" else rendu.cmd_rendu(ctx, args)) == 0
    assert "⏱" in capsys.readouterr().out
    sessao = rendu.Sessao(casa / nome)
    assert (sessao.modo, sessao.rank) == ("exame", "02")
    assert 179 * 60 < sessao.restam <= ranks.do("02").minutos * 60


def test_um_comando_comprido_nao_desarruma_o_ecra(abre_ctx, casa):
    """Wider than the terminal, it took a row nobody had counted."""
    ctx = abre_ctx("fr")
    ctx.pasta = Path("/" + "uma pasta com um nome comprido " * 3 + "e fim")
    _, vt = desenha(ctx, screens.EcraRank("02"), ["2"], cols=40)
    assert vt.rolou == 0 and vt.linhas()[0].startswith(" ft42")
    assert vt.onde("RANK 02") and vt.onde("fim'") and vt.onde("q quitter")


def test_a_fila_de_python_e_depois_o_resto(abre_ctx):
    """The 17 in their order, and not by number; then the track goes on."""
    ctx = abre_ctx()
    fila = ranks.do("03").fila
    ecra = screens.EcraRank("03")
    responde(ctx, fila[0])
    *_, segundo, terceiro, quarto = desenha(ctx, ecra, ["", "", "l", "l"])
    assert segundo.onde("✔ correcto")
    assert aberto(segundo) == titulo(ctx, fila[1])
    assert aberto(terceiro) == titulo(ctx, fila[2]), "saltar também a segue"
    assert aberto(quarto) == titulo(ctx, fila[3])
    #: What was skipped is not given back, today or after closing.
    for saltou in (ctx.saltou, None):
        ctx.saltou = saltou
        assert aberto(desenha(ctx, ecra, [""])[-1]) == titulo(ctx, fila[3])
    #: One opened from somewhere else does not take its place.
    desenha(ctx, screens.abre(ctx, ctx.by_id["python/001"]))
    assert aberto(desenha(ctx, ecra, [""])[-1]) == titulo(ctx, fila[1])

    resolve(ctx, *fila[1:-1])
    responde(ctx, fila[-1])
    *_, ultimo, depois = desenha(ctx, ecra, ["", ""])
    assert aberto(ultimo) == titulo(ctx, fila[-1])
    seguinte = ctx.next_after(ctx.by_id[fila[-1]])
    assert seguinte.id.startswith("python/") and seguinte.id not in fila
    assert aberto(depois) == titulo(ctx, seguinte.id)
    #: And with everything solved, it says so and stays.
    resolve(ctx, *(e.id for e in ctx.python))
    assert "está tudo resolvido" in opcoes(desenha(ctx, ecra)[0])["1"]
    fica = desenha(ctx, ecra, [""])[-1]
    assert opcoes(fica) and fica.onde("Já resolveste tudo")


# ===========================================================================
#  `ft42 exam` in the ranks that have none
# ===========================================================================


@COMO
def test_exam_do_rank_03_abre_o_ecra(casa, lang):
    """It started an exam in C. It starts nothing now, and Python is first."""
    with ft42("--lang", lang, "exam", "--rank", "3", home=casa) as s:
        s.le()
        assert s.vt.linhas()[1].strip() == "rank 03"
        assert "Python" in opcoes(s.vt)["1"]
        assert not (casa / "ft42-rendu").exists()
        s.linha("")
        assert rendu.em_subject(casa / "ft42-rendu")[0] == "python/136"
        s.linha("q")
        assert s.fecha() == 0
    assert not (casa / "ft42-rendu" / ".sessao.json").exists()


def test_so_o_rank_02_comeca_um_exame(abre_ctx, casa, capsys, monkeypatch):
    """The screen of rank 01 says there is none, and the command started one."""
    ctx = abre_ctx()
    monkeypatch.setattr("builtins.input", lambda *_: "q")
    for rank in ranks.RANKS:
        capsys.readouterr()
        assert cli.cmd_exame(ctx, rank.numero, None, clear=False) == 0
        saiu = capsys.readouterr().out
        assert ("⏱" in saiu) == rank.exame == (rank.numero == "02")
        assert (f"RANK {rank.numero}" in saiu) != rank.exame


@pytest.mark.parametrize("falta, continua", [(3600, True), (-5, False)])
@pytest.mark.parametrize("eid, oferece", [
    ("exame/011-ascii_code", "Treinar"), ("exame/031-broken_gnl",
                                          "Treinar Python"), (MINI, "escreve /mini_serv")])
def test_um_exame_a_meio_nao_se_perde(
        abre_ctx, casa, capsys, monkeypatch, eid, oferece, falta, continua):
    """Whoever was in one, from the version before, comes back to it."""
    ctx = abre_ctx()
    pasta = casa / "ft42-rendu"
    pasta.mkdir()
    fim = time.time() + falta
    (pasta / ".sessao.json").write_text(json.dumps(
        {"trilho": "exame", "rank": eid[6:8], "actual": eid,
         "modo": "exame", "nivel": 0, "fim": fim}))
    monkeypatch.setattr("builtins.input", lambda *_: "q")
    assert cli.cmd_exame(ctx, eid[6:8], None, clear=False) == 0
    saiu = capsys.readouterr().out
    assert ("⏱" in saiu and ctx.by_id[eid].title in saiu) == continua
    assert (oferece in saiu) != continua
    assert rendu.Sessao(pasta).fim == fim


# ===========================================================================
#  What is proposed says it too
# ===========================================================================


@COMO
def test_o_que_se_propoe_leva_a_marca(abre_ctx, capsys, monkeypatch, lang):
    """The enter line at the start, and `ft42 next`."""
    ctx = abre_ctx(lang)
    velhos = antigos(ctx)
    for e, tem in ((velhos[0], True), (ctx.by_id[MINI], True),
                   (ctx.by_id["exame/020-first_word"], False)):
        *_, menu = desenha(ctx, screens.Home(), [f"/{e.id}", "1", "i"])
        linhas = menu.linhas()[4:menu.onde(ctx.t("menu.titulo").upper()) - 1]
        assert linhas[0].startswith("  enter") and e.id in " ".join(linhas)
        assert any(l.strip() == MARCA[lang] for l in linhas) == tem
    assert MARCA[lang] not in escreve(ctx, capsys, cli.cmd_next)
    #: Handed over: the ladder has always had others to put before these.
    monkeypatch.setattr(ctx.learner, "next_steps",
                        lambda **_: [ctx.shell[0], *velhos[:2]])
    proximos = escreve(ctx, capsys, cli.cmd_next)
    assert proximos.count(MARCA[lang]) == 2
    assert f"{velhos[0].id} {velhos[0].title} {MARCA[lang]}" in proximos
