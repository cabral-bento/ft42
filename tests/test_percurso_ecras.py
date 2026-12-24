"""The way from the menu to an exercise, out, and back.

The complaint that started this was «it looks like a maze»: an entry for the
exams, a rank, and the answer was to quit and type a command. Here every screen
is walked with the keys it shows, on a 24x80 terminal.
"""

from __future__ import annotations

import contextlib
import re
import time

import pytest

from ft42 import app
from ft42.core import idioma
from ft42.ui import definicoes, keys, nav, screens
from ft42.ui.screen import Palette
from terminal24 import desenha, ft42

LINGUAS = ("pt", "en", "fr")
C, OUTRO_C = "exame/020-ft_swap", "exame/020-ft_strlen"


@pytest.fixture
def casa(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    return tmp_path


@pytest.fixture
def abre_ctx(casa):
    with contextlib.ExitStack() as pilha:
        def abre(lang="pt"):
            idioma.define(lang)
            return pilha.enter_context(app.Context(
                casa / "p.db", palette=Palette(enabled=False), lang=lang))
        yield abre


def numero(vt, texto: str) -> str:
    """The number a list shows for this line: what the person would type."""
    linha = next(l for l in vt.linhas() if re.search(rf"\d+ +{texto}", l))
    return re.search(rf"(\d+) +{texto}", linha).group(1)


# ===========================================================================
#  Choosing a rank
# ===========================================================================


@pytest.mark.parametrize("rank", ["01", "02", "03", "04", "05"])
@pytest.mark.parametrize("lang", LINGUAS)
def test_do_menu_ao_exercicio_do_rank(abre_ctx, lang, rank):
    """The exams, the rank, and enter: five keys. The list is one of them.

    Rank 01 has no exam: its line opens the themes of C, the ones of the menu.
    """
    ctx = abre_ctx(lang)
    menu, = desenha(ctx, screens.Home())
    exames = numero(menu, ctx.t("menu.exame"))
    todos = desenha(ctx, screens.Home(), [exames])[-1]
    teclas = [exames, numero(todos, f"Rank {rank}")]
    *_, do_rank, exercicio = desenha(ctx, screens.Home(), [*teclas, ""])
    python = rank in ("03", "04", "05")
    primeiro = ctx.by_id["python/136"] if python \
        else ctx.next_exercise(f"exame/{rank}")
    assert do_rank.onde(primeiro.title), "antes de carregar, diz o que abre"
    onde = "c" if rank == "01" else f"rank {rank}"
    assert exercicio.linhas()[1].endswith(
        f"› {onde} › {primeiro.id.split('/')[1]} {primeiro.title}")
    assert exercicio.onde("~/ft42-rendu/rendu/")

    ver = keys.LETRAS[keys.Act.FILTER] if rank == "01" else numero(
        do_rank, ctx.t("rank.lista_antiga" if python else "rank.lista"))
    *_, lista = desenha(ctx, screens.Home(), [*teclas, ver])
    assert lista.onde(ctx.track(f"exame/{rank}")[0].title)
    for vt in (menu, todos, do_rank, exercicio, lista):
        assert vt.rolou == 0


@pytest.mark.parametrize("lang", LINGUAS)
def test_o_menu_tem_uma_so_entrada_para_os_exames(abre_ctx, lang):
    """There were two, and it took opening both to know which was which."""
    linhas = [vt.linhas() for vt in desenha(abre_ctx(lang), screens.Home(),
                                            ["n"])]
    opcoes = {l for tela in linhas for l in tela if re.search(r" \d+ +\w", l)}
    assert len([l for l in opcoes if re.search(r"\d +Exam", l)]) == 1
    assert not re.search("cronomet|timed|chrono|relógio|clock",
                         " ".join(opcoes), re.I)


def test_nenhum_ecra_e_um_beco(abre_ctx, monkeypatch):
    """Every screen reached from the menu, by every key it shows.

    None answers a choice with «quit and type this», which is what a rank did;
    each one that lists something opens it; and going back always works.
    """
    ctx = abre_ctx()
    monkeypatch.setattr(screens, "_read_lines", lambda *a, **k: None)
    manda_sair = re.compile(r"\(q\)|\bsai\b", re.I)
    vistos, por_ver, mudos = {}, [(screens.Home(),)], []
    while por_ver:
        caminho = por_ver.pop()
        ecra = caminho[-1]
        quem = (type(ecra).__name__, getattr(ecra, "name", "") or (
            ecra.crumb if isinstance(ecra, screens.EcraRank) else ""))
        if quem in vistos or isinstance(ecra, screens.Language):
            continue
        ecra.entra(ctx)
        vt, = desenha(ctx, ecra)
        canvas = ctx.canvas()
        ecra.draw(ctx, canvas)
        assert not manda_sair.search(canvas.render()), quem
        opcoes = [int(k) for k, _ in canvas.selecionaveis if k.isdigit()]
        accoes = [*opcoes, *(k.act for k in ecra.extra_keys())]
        for accao in accoes:
            if isinstance(ecra, definicoes._Escolha) and accao in opcoes:
                continue  # it changes the look right there
            passo = ecra.on_key(ctx, accao)
            assert not manda_sair.search(passo.message), (quem, accao)
            if passo.screen is not None:
                por_ver.append((*caminho, passo.screen))
            elif accao in opcoes and not passo.message:
                mudos.append((quem, accao))
        vistos[quem] = vt
        #: And back, one level at a time, to the start.
        pilha = nav.Stack(caminho[0])
        for outro in caminho[1:]:
            pilha.push(outro)
        for _ in caminho[1:]:
            assert pilha.apply(nav.POP)
        assert pilha.at_root()
    assert not mudos, "há números que não abrem nada nem dizem porquê"
    nomes = {nome for nome, _ in vistos}
    assert {"Home", "Track", "Exames", "EcraRank", "Exercise", "Percurso",
            "Projects", "ProjetoCaminho", "LibraryIndex", "LibraryPage",
            "ProgressScreen", "Temas", "UmTema"} <= nomes
    assert {nome for _, nome in vistos} >= {
        *(f"exame/0{n}" for n in range(1, 6)),
        #: Rank 01 opens the themes of C, `exame/01` above.
        *(f"rank 0{n}" for n in range(2, 7))}


# ===========================================================================
#  Out, and back
# ===========================================================================


def abre_e_sai(ctx, eid: str) -> None:
    desenha(ctx, screens.abre(ctx, ctx.by_id[eid]), ["q"])


def ao_carregar_enter(ctx):
    """The exercise that enter opens at the start, by its line on the menu."""
    menu, aberto = desenha(ctx, screens.Home(), [""])
    linhas = menu.linhas()
    onde = next(n for n, l in enumerate(linhas) if l.startswith("  enter"))
    #: A long title takes two lines.
    eid = re.search(r"\b(?:shell|make|exame|python)/[\w-]+",
                    " ".join(linhas[onde:onde + 2])).group()
    e = ctx.by_id[eid]
    assert aberto.onde(f"{e.id.split('/')[1]} {e.title}"[:40]), eid
    return e.id


def test_enter_no_inicio_volta_ao_ultimo(casa):
    """In three real processes: open, leave, come back; pass it, come back."""
    with ft42("--lang", "pt", "shell", C, home=casa) as s:
        s.le()
        s.linha("q")
        assert s.fecha() == 0
        #: The path stays on the terminal: whoever has only one leaves with
        #: `q` to write there, and the screen that had it is gone.
        assert s.vt.onde("  ~/ft42-rendu/rendu/ft_swap/ft_swap.c")
    with ft42("--lang", "pt", home=casa) as s:
        s.le()
        assert s.vt.onde("enter  continuar") and s.vt.onde(C)
        s.linha("")
        assert s.vt.onde("~/ft42-rendu/rendu/ft_swap/ft_swap.c")
        with app.Context(casa / "x.db", lang="pt") as ctx:
            (casa / "ft42-rendu/rendu/ft_swap/ft_swap.c").write_text(
                ctx.by_id[C].solution)
            seguinte = ctx.next_after(ctx.by_id[C])
        s.linha("", limite=60)
        assert s.vt.onde("✔")
        s.linha("q")
    with ft42("--lang", "pt", home=casa) as s:
        s.le()
        assert s.vt.onde(seguinte.id)


@pytest.mark.parametrize("de, para", [
    (C, "exame/020-ft_strcpy"), ("make/007", "make/008"),
    ("shell/030", "shell/031")])
def test_saltar_abre_o_seguinte(abre_ctx, de, para):
    """From wherever it was opened, and enter at the start does not go back."""
    ctx = abre_ctx()
    e, seguinte = ctx.by_id[de], ctx.next_after(ctx.by_id[de])
    trilho = de.split("/")[0]
    ctx.progress.record(de, passed=False)
    for origem in (screens.Home(), screens.Track(trilho, trilho),
                   screens.Search(e.title), None):
        ctx.saltou = None
        time.sleep(0.01)
        abre_e_sai(ctx, de)
        pilha = nav.Stack(origem or screens.abre(ctx, e))
        if origem:
            pilha.push(screens.abre(ctx, e))
        passo = pilha.current.on_key(ctx, keys.Act.SKIP)
        assert pilha.apply(passo)
        assert pilha.current.exercise.id == seguinte.id
        assert pilha.depth == (2 if origem else 1)
        assert ao_carregar_enter(ctx) == seguinte.id
    #: Three in a row: the last one opened, and not the first one skipped.
    *_, vt = desenha(ctx, screens.abre(ctx, e), ["s", "s", "s"])
    terceiro = seguinte
    for _ in range(2):
        terceiro = ctx.next_after(terceiro)
    assert vt.onde(f"{terceiro.id.split('/')[1]} {terceiro.title}"[:40])
    assert ao_carregar_enter(ctx) == terceiro.id


@pytest.mark.parametrize("de, lista, outra", [
    (C, "exame/02", "exame/01"), ("make/007", "make", "python"),
    ("shell/030", "shell", "make")])
def test_o_enter_da_lista_segue_o_do_inicio(abre_ctx, de, lista, outra):
    """It offered again what had just been skipped. And it never leaves the
    list: with nothing of its own left behind, the first one to solve."""
    ctx = abre_ctx()
    titulo = ctx.next_after(ctx.by_id[de]).title
    ctx.progress.record(de, passed=False)
    desenha(ctx, screens.abre(ctx, ctx.by_id[de]), ["s"])
    _, aberto = desenha(ctx, screens.Track(lista, lista), [""])
    assert titulo[:40] in aberto.linhas()[1]
    assert ao_carregar_enter(ctx) == ctx.next_after(ctx.by_id[de]).id

    _, aberto = desenha(ctx, screens.Track(outra, outra), [""])
    primeiro = ctx.next_exercise(outra)
    assert f"{primeiro.id.split('/')[1]} {primeiro.title}"[:40] \
        in aberto.linhas()[1]
    #: The last one of the list is solved: it is not the next track's turn.
    itens = ctx.track(lista)
    for e in itens[1:]:
        ctx.progress.record(e.id, passed=True)
    desenha(ctx, screens.abre(ctx, itens[-1]))
    _, aberto = desenha(ctx, screens.Track(lista, lista), [""])
    assert itens[0].title[:40] in aberto.linhas()[1]
    ctx.progress.record(itens[0].id, passed=True)
    *_, vt = desenha(ctx, screens.Track(lista, lista), [""])
    assert vt.onde("Já resolveste tudo")


@pytest.mark.parametrize("lang, frase", [
    ("pt", "Não há outro exercício"), ("en", "no other exercise"),
    ("fr", "pas d'autre exercice")])
def test_saltar_o_ultimo_volta_atras(abre_ctx, lang, frase):
    ctx = abre_ctx(lang)
    e, noutro = ctx.by_id[C], ctx.by_id["shell/200"]
    for outro in ctx.exercises:
        if outro not in (e, noutro):
            ctx.progress.record(outro.id, passed=True)
    #: Out of the track before saying there is nothing left.
    *_, vt = desenha(ctx, screens.abre(ctx, noutro), ["s"])
    assert vt.onde(e.title)
    ctx.progress.record(noutro.id, passed=True)
    *_, aberto, vt = desenha(ctx, screens.Track("exame/02", "rank 02"),
                             ["", "s"])
    assert aberto.linhas()[1].startswith(f" rank 02 › {C.split('/')[1]}"[:24])
    assert vt.linhas()[1] == " rank 02" and vt.onde(frase)
    #: Opened straight from the shell there is no list to go back to.
    *_, vt = desenha(ctx, screens.abre(ctx, e), ["s"])
    assert vt.onde(e.title) and vt.onde(frase)


def test_continuar_segue_o_que_se_abriu(abre_ctx):
    ctx = abre_ctx()
    assert ao_carregar_enter(ctx) == ctx.next_exercise().id, "como dantes"
    abre_e_sai(ctx, C)
    assert ao_carregar_enter(ctx) == C
    abre_e_sai(ctx, "make/007")
    assert ao_carregar_enter(ctx) == "make/007"
    ctx.progress.record("make/007", passed=False)
    assert ao_carregar_enter(ctx) == "make/007"
    ctx.progress.record("make/007", passed=True)
    assert ao_carregar_enter(ctx) == "make/008"


def test_continuar_tambem_serve_o_shell(abre_ctx):
    """«Where you left off» is the last one worked on, in any track."""
    ctx = abre_ctx()
    ctx.progress.record("shell/030", passed=False)
    assert ao_carregar_enter(ctx) == "shell/030"
    abre_e_sai(ctx, C)
    assert ao_carregar_enter(ctx) == C
    time.sleep(0.02)
    ctx.progress.record("shell/031", passed=False)
    assert ao_carregar_enter(ctx) == "shell/031"
    ctx.progress.record("shell/031", passed=True)
    assert ao_carregar_enter(ctx) == "shell/032"

    #: Back at the C one, whose `subject/` is still there, ready: it is not
    #: written again, and the last one opened is still that one.
    time.sleep(0.02)
    antes = (ctx.pasta / "subject" / "subject.txt").stat().st_mtime_ns
    abre_e_sai(ctx, C)
    assert (ctx.pasta / "subject" / "subject.txt").stat().st_mtime_ns == antes
    assert ao_carregar_enter(ctx) == C


def test_um_import_antigo_nao_muda_onde_se_continua(abre_ctx):
    ctx = abre_ctx()
    ctx.progress.record("shell/030", passed=False)
    ctx.progress.import_({"ft42": ctx.progress.FORMATO, "attempts": [{
        "exercise": "shell/005", "passed": False, "seconds": 1.0,
        "at": time.time() - 90000, "detail": ""}]})
    assert ctx.progress.last_attempt()[0] == "shell/030"
    assert ao_carregar_enter(ctx) == "shell/030"


def test_ao_sair_so_fica_o_que_esta_por_escrever(casa):
    """Nothing, for whoever did not open an exercise with a file."""
    for args, fica in (((), ""), (("shell", "shell/001"), ""),
                       (("shell", "make/007"),
                        "  ~/ft42-rendu/rendu/make-007/Makefile")):
        with ft42("--lang", "pt", *args, home=casa) as s:
            s.le()
            s.linha("q")
            assert s.fecha() == 0
            assert any(s.vt.linhas()) == bool(fica), s.vt.linhas()
            assert fica in s.vt.linhas()


def test_a_ajuda_nao_fala_do_ponto(abre_ctx):
    """The files are written in the editor: a lone `.` submits nothing now."""
    for lang in LINGUAS:
        ctx = abre_ctx(lang)
        canvas = ctx.canvas()
        screens.Help(screens.abre(ctx, ctx.by_id["make/007"])).draw(ctx, canvas)
        texto = " ".join(canvas.render().split())
        assert re.search("edit|édit", texto)
        assert not re.search(r"sozinho|alone|seul sur", texto)
        assert not hasattr(screens, "END")
