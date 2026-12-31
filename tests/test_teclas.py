"""One table of keys, the same on every screen and in the three languages.

The letter is the initial of the English word; what is written next to it is
translated. Here the screens are walked through, on a terminal of 24x80, and
what they show and do is compared with the table in `ui/keys.py`:

- a letter on the bar, in a sentence or in the help works on that screen;
- a letter that works there is on the bar;
- the letters from before version 2.1 end, erase and mark nothing.
"""

import ast
import contextlib
import re
from pathlib import Path
from unittest import mock

import pytest

from ft42 import app, rendu, respostas
from ft42.cli import main
from ft42.core import idioma
from ft42.prova import Prova
from ft42.ui import biblioteca, caminho, exercicio, nav, screens
from ft42.ui.keys import LETRAS, Act
from ft42.ui.screen import Canvas, Palette
from terminal24 import desenha, ft42

FONTE = Path(app.__file__).resolve().parent
COMO = pytest.mark.parametrize("lang", idioma.IDIOMAS)
#: The ones that were in use until version 2.0.0, with what they did.
DE_ANTES = {"v": "back", "i": "home", "a": "previous page", "p": "hint",
            "s": "solution", "b": "library", "j": "I know this", "l": "skip",
            "t": "end the exam"}
C, ACIMA = "exame/020-ft_strcpy", "make/030"
CONCEITO = "navegar"
#: A letter in bold: how a sentence names a key.
CITADA = re.compile(r"\*\*(finish|[a-z/?])\*\*")


@pytest.fixture
def abre(tmp_path, monkeypatch):
    """A context in a language, on a home of its own."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    with contextlib.ExitStack() as fechar:
        def faz(lang="pt"):
            return fechar.enter_context(app.Context(
                tmp_path / f"{lang}.db", palette=Palette(enabled=False),
                lang=lang))
        yield faz


def falha(ctx, eid, vezes=1):
    for _ in range(vezes):
        ctx.progress.record(eid, passed=False)


def no_exame(ctx):
    return Prova.comeca(ctx, ctx.pasta, "02", 60)


# ---------------------------------------------------------------------------
#  The walk
# ---------------------------------------------------------------------------


def treino(ctx) -> dict:
    """The screens without an exam: what is under it, the screen, the keys."""
    projeto = next(p for p in ctx.projetos if p.contrato)
    falha(ctx, "make/001", 3)
    return {
        "menu": (None, []),
        "first question": (screens.Language(primeira=True), []),
        "settings": (screens.Home(), ["10"]),
        "language": (screens.Home(), ["10", "1"]),
        "look": (screens.Home(), ["10", "2"]),
        "folder": (screens.Home(), ["10", "3"]),
        "exams": (screens.Home(), ["6"]),
        "rank with an exam": (screens.Exames(), ["2"]),
        "rank with no practice": (screens.Exames(), ["6"]),
        "before the exam": (screens.EcraRank("02"), ["2"]),
        "themes": (screens.Home(), ["2"]),
        "theme": (screens.Home(), ["2", "1"]),
        "list": (screens.Home(), ["2", "f"]),
        "list with nothing": (screens.Home(), ["2", "f", "f", "f"]),
        "command": (screens.Track("shell"), ["1"]),
        "file": (screens.Track("make", "make"), ["1"]),
        "above the level": (screens.Home(), [f"/{ACIMA}", "1"]),
        "do you know it?": (screens.Home(), [f"/{ACIMA}", "1", "k"]),
        "do you want the solution?": (screens.Track("make", "make"),
                                      ["1", "h"]),
        "the solution": (screens.Track("make", "make"), ["1", "h", "y"]),
        "skipped": (screens.Track("make", "make"), ["1", "s"]),
        "path": (screens.Home(), ["1"]),
        "project": (caminho.Percurso(), [""]),
        "project with a contract": (caminho.ProjetoCaminho(projeto), []),
        "projects": (screens.Home(), ["8"]),
        "library": (screens.Home(), ["7"]),
        "subject": (biblioteca.LibraryIndex(), ["1"]),
        "page": (biblioteca.LibraryIndex(), ["1", "1"]),
        "search": (screens.Home(), ["/pipe"]),
        "concept": (biblioteca.ConceptScreen(CONCEITO), []),
        "progress": (screens.Home(), ["9"]),
        "help": (screens.Home(), ["2", "?"]),
        "help on the menu": (screens.Home(), ["?"]),
    }


def exame(ctx) -> dict:
    return {
        "exam running": (screens.EcraRank("02"), ["2"]),
        "end it? on the menu": (screens.EcraRank("02"), ["2", "finish"]),
        "exam": (screens.Home(), [""]),
        "end it?": (screens.Home(), ["", "finish"]),
        "help in the exam": (screens.Home(), ["", "?"]),
    }


class Visto:
    """The bar and the sentences of the last screen drawn."""

    def __init__(self):
        self.barra, self.frases = [], []


def ve(ctx, baixo, teclas):
    """What the last of `teclas` leads to, and every screen until then.

    `baixo` is the screen it starts at, over the menu, which is always the
    first one; except for the very first question.
    """
    visto = Visto()
    raiz, por_cima = screens.Home(), ()
    if isinstance(baixo, screens.Language) and baixo.primeira:
        raiz = baixo
    elif baixo is not None and not isinstance(baixo, screens.Home):
        por_cima = (baixo,)

    class Pilha(nav.Stack):
        def __init__(self, _):
            super().__init__(raiz)
            for ecra in por_cima:
                self.push(ecra)

    def espia(nome):
        verdadeiro = getattr(Canvas, nome)

        def faz(self, *args, **kw):
            visto.frases += [a for a in args if isinstance(a, str)]
            return verdadeiro(self, *args, **kw)
        return mock.patch.object(Canvas, nome, faz)

    def barra(self, entradas, *nota):
        visto.barra = entradas
        return verdadeira(self, entradas, *nota)

    verdadeira, cabeca = Canvas.keybar, Canvas.header

    def comeca(self, *args, **kw):
        visto.frases = []
        return cabeca(self, *args, **kw)

    with mock.patch.object(nav, "Stack", Pilha), espia("text"), \
            espia("entry"), mock.patch.object(Canvas, "keybar", barra), \
            mock.patch.object(Canvas, "header", comeca):
        telas = desenha(ctx, raiz, teclas)
    return visto, telas


def lido(tela) -> str:
    return " ".join(" ".join(tela.linhas()).split())


def nao_e_daqui(ctx, letra, tela) -> bool:
    """Whether the answer was that the key does nothing here."""
    return any(dito in lido(tela) for dito in (
        ctx.t("erro.tecla", nome=letra).replace("**", ""),
        ctx.t("erro.tecla_antiga", nome=letra, agora="", faz="")
        .split("**")[0].strip(),
        ctx.t("erro.primeiro_ecra").replace("**", ""),
        #: The hint, which was the letter that now goes up.
        ctx.t("erro.pista_agora").replace("**", "")))


@COMO
@pytest.mark.parametrize("quando", [treino, exame])
def test_a_barra_as_frases_e_as_teclas_dizem_o_mesmo(abre, lang, quando):
    ctx = abre(lang)
    if quando is exame:
        no_exame(ctx)
    de_letra = {letra: act for act, letra in LETRAS.items()}
    for nome, (baixo, teclas) in quando(ctx).items():
        visto, telas = ve(ctx, baixo, teclas)
        assert len(telas) == len(teclas) + 1 and telas[-1].rolou == 0, nome
        letras = [k for k, _ in visto.barra if k not in ("enter", "↑↓")]
        #: No two actions share a letter, and each one is from the table.
        assert len(set(letras)) == len(letras), (nome, letras)
        assert set(letras) <= set(de_letra), (nome, letras)
        assert {"?", "q"} <= set(letras), nome
        #: A sentence only names the keys that are there.
        for frase in visto.frases:
            for letra in CITADA.findall(frase):
                assert letra in letras, (nome, letra, frase)
        antes = telas[-1].linhas()
        for letra in letras:
            if letra in (LETRAS[Act.QUIT], LETRAS[Act.SEARCH]):
                continue
            tela = ve(ctx_de(ctx), copia(baixo), [*teclas, letra])[1][-1]
            assert not nao_e_daqui(ctx, letra, tela), (nome, letra)
            #: Asking again what was just asked shows the same.
            assert tela.linhas() != antes or letra == teclas[-1], (nome, letra)
        #: What works without being shown is a secret. One after the other:
        #: none of them may do anything. A whole word, where it is no key, is
        #: an answer; and the two that scroll come and go with the messages.
        restam = [k for act, k in LETRAS.items() if k not in letras and act
                  not in (Act.DEFAULT, Act.FINISH, Act.NEXT_PAGE,
                          Act.PREV_PAGE)]
        for letra, tela in zip(restam, ve(
                ctx_de(ctx), copia(baixo),
                [*teclas, *restam])[1][len(teclas) + 1:]):
            assert tela.linhas()[1] == antes[1], (nome, letra)
            assert nao_e_daqui(ctx, letra, tela) \
                or diz_porque(ctx, letra, tela), (nome, letra)


def ctx_de(ctx):
    ctx.saltou = None
    ctx.message = ""
    return ctx


def copia(ecra):
    """The same screen, as it was before anybody saw it."""
    import copy

    if isinstance(ecra, (screens.Track, screens.EcraRank, caminho.Percurso,
                         biblioteca.LibraryIndex, screens.Exames)):
        novo = copy.copy(ecra)
        if hasattr(novo, "page"):
            novo.page = None
        return novo
    return ecra


def diz_porque(ctx, letra, tela) -> bool:
    """The screens that say more about a key than that it is not there."""
    ecra = exercicio.Exercise(ctx.by_id[ACIMA])
    do_exame = [rendu.nao_se_salta()]
    if ctx.prova is not None:
        dentro = exercicio.ExercicioDeExame(
            ctx.by_id[ctx.prova.actual], ctx.prova)
        do_exame += [dentro.outra_tecla(ctx, k) for k in "lh"]
    ditos = [biblioteca.LibraryIndex().outra_tecla(ctx, letra),
             ecra.outra_tecla(ctx, letra), *do_exame]
    return any(d and d.replace("*", "") in lido(tela) for d in ditos)


# ---------------------------------------------------------------------------
#  The table
# ---------------------------------------------------------------------------


def test_a_tabela():
    """Written again, on purpose: changing a key is a decision."""
    assert {a.value: k for a, k in LETRAS.items()} == {
        "default": "", "back": "b", "home": "m", "next_page": "n",
        "prev_page": "p", "hint": "h", "skip": "s", "library": "l",
        "edit": "e", "declare": "k", "filter": "f", "test": "t",
        "search": "/", "help": "?", "quit": "q", "finish": "finish",
        "confirm": "y"}
    assert set(LETRAS) == set(Act)
    assert len(set(LETRAS.values())) == len(LETRAS)


def test_as_letras_nao_se_escrevem_a_mao():
    """Each one was in three or four places, and changing the table left the
    sentences teaching the old one."""
    a_mao = re.compile(r"\*\*(finish|[a-z/?])\*\*|(?<!`)`[a-z?/]`(?!`)")
    for ficheiro in ("app.py", "cli.py", "contexto.py", "rendu.py", "prova.py",
                     "sessao.py", "respostas.py", "correcao.py",
                     "ui/relatorio.py", "core/idioma.py", "ui/screens.py",
                     "ui/exercicio.py",
                     "ui/caminho.py", "ui/biblioteca.py", "ui/keys.py"):
        arvore = ast.parse((FONTE / ficheiro).read_text(encoding="utf-8"))
        soltas = {id(no.value) for no in ast.walk(arvore)
                  if isinstance(no, ast.Expr)}
        for no in ast.walk(arvore):
            if isinstance(no, ast.Constant) and isinstance(no.value, str) \
                    and id(no) not in soltas:
                assert not a_mao.search(no.value), (ficheiro, no.lineno)
            if isinstance(no, ast.Call) \
                    and getattr(no.func, "attr", "") == "Key":
                assert ast.literal_eval(no.args[0]) == "", (
                    ficheiro, no.lineno)


# ---------------------------------------------------------------------------
#  The old ones
# ---------------------------------------------------------------------------


def dela(ctx) -> tuple:
    """Everything that belongs to the person."""
    pasta, progresso = ctx.pasta, ctx.progress.export()
    #: One of the screens is the solution, with its hint, seen again.
    for vista in progresso["revealed"]:
        del vista["last_at"]
    for vista in progresso["hints"]:
        del vista["at"]
    return (progresso, ctx.progress.declarations(), ctx.lang,
            {str(f): f.read_bytes() for f in pasta.rglob("*") if f.is_file()
             and "subject" not in f.parts})


@pytest.mark.parametrize("quando", [treino, exame])
def test_uma_tecla_antiga_nao_estraga_nada(abre, quando):
    """Twice in a row, which ended the exam, and with a `y` after them."""
    ctx = abre()
    if quando is exame:
        no_exame(ctx)
    ecras = quando(ctx)
    for eid in ("make/001", C):
        alvo = respostas.resposta(ctx.pasta, ctx.by_id[eid])
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text("a meio\n")
    #: The answer's folder of the screens it walks by is made on opening.
    for baixo, teclas in ecras.values():
        ve(ctx, copia(baixo), teclas)
    antes = dela(ctx)
    for nome, (baixo, teclas) in ecras.items():
        if nome.startswith(("do you", "end it?")):
            continue  # there a `y` is the answer to what is on the screen
        for letra in DE_ANTES:
            ve(ctx_de(ctx), copia(baixo), [*teclas, letra, letra, "y"])
        agora = dela(ctx)
        for era, e in zip(antes[:3], agora[:3]):
            assert era == e, nome
        for ficheiro, tinha in antes[3].items():
            assert agora[3][ficheiro] == tinha, nome
    assert (ctx.prova is not None) == (quando is exame)


@COMO
def test_uma_tecla_antiga_diz_a_nova(abre, lang):
    ctx = abre(lang)
    for baixo, teclas, antiga, nova in (
            (screens.Home(), ["2"], "v", "b"),
            (screens.Home(), ["2"], "i", "m"),
            (screens.Home(), ["2", "f"], "a", "p"),
            (screens.Track("shell"), ["1"], "p", "h"),
            (screens.Home(), [f"/{ACIMA}", "1"], "j", "k")):
        tela = ve(ctx, baixo, [*teclas, antiga])[1][-1]
        fundo = lido(tela)
        assert re.search(rf" {nova}( \(|\.)", fundo), (antiga, fundo[-300:])
    no_exame(ctx)
    tela = ve(ctx, None, ["", "t"])[1][-1]
    assert f"finish ({ctx.t('tecla.terminar')})" in lido(tela)


def test_saltar_diz_que_a_resposta_ficou_e_como_voltar(abre):
    """`s` was the solution: whoever presses it by habit lands on another
    exercise, and has to know the way back. It is followed here."""
    ctx = abre()
    e = ctx.by_id["make/001"]
    alvo = respostas.resposta(ctx.pasta, e)
    for escrito in ("", "ola:\n\techo ola\n"):
        if escrito:
            alvo.write_text(escrito)
        tela = desenha(ctx, exercicio.abre(ctx, e), ["s"])[-1]
        fundo = lido(tela)
        assert f"Saltaste {e.title}." in fundo
        assert ("A tua resposta fica guardada." in fundo) == bool(escrito)
        assert "Para voltares a ele: /, enter, e o nome." in fundo
    *_, volta = desenha(ctx, exercicio.abre(ctx, e),
                        ["s", f"/{e.title}", "1"])
    assert e.title in volta.linhas()[1]
    assert alvo.read_text() == "ola:\n\techo ola\n"


def test_saltar_no_shell_nao_faz_do_caminho_de_volta_uma_resposta(abre):
    """What is typed there is an answer, and `/name` was one."""
    ctx = abre()
    e = ctx.by_id["shell/001"]
    *_, volta = desenha(ctx, exercicio.abre(ctx, e), ["s", "/", e.title, "1"])
    assert e.title in volta.linhas()[1]
    assert ctx.progress.last_attempt() is None


@COMO
def test_a_solucao_pergunta_e_enter_sozinho_so_fecha(abre, lang):
    ctx = abre(lang)
    e = ctx.by_id["make/001"]
    falha(ctx, e.id, 3)
    y = f"y {ctx.t('tecla.ver_solucao')}"
    _, pergunta, fechada, tarde = desenha(
        ctx, exercicio.abre(ctx, e), ["h", "", "y"])
    assert ctx.t("tecla.ver_solucao") and pergunta.onde(y)
    assert not fechada.onde(y)
    assert not any(t.onde("echo ola > ola.txt") and t.onde("→")
                   for t in (fechada, tarde))
    assert ctx.progress.stats(e.id).attempts == 3


# ---------------------------------------------------------------------------
#  «I know this»
# ---------------------------------------------------------------------------


@COMO
def test_ja_sei_isto_diz_o_que_marca_e_pergunta(abre, lang, capsys):
    ctx = abre(lang)
    e = ctx.by_id[ACIMA]
    falta = ctx.learner.study_path(e.id)
    _, pergunta, nao = desenha(ctx, exercicio.abre(ctx, e), ["k", "x"])
    fundo = lido(pergunta)
    assert all(c.name in fundo for c in falta[:8]) and pergunta.rolou == 0
    assert pergunta.onde(f"y {ctx.t('tecla.marcar')}")
    assert not nao.onde(f"y {ctx.t('tecla.marcar')}")
    desenha(ctx, exercicio.abre(ctx, e), ["k", "x", "y"])
    assert not ctx.progress.declarations()
    *_, sim, outra = desenha(ctx, exercicio.abre(ctx, e), ["k", "y", "k"])
    assert ctx.progress.declarations() == {c.id for c in falta}
    #: With their names, or the command undoes nothing.
    comando = "ft42 declare --forget " + " ".join(c.id for c in falta)
    assert comando in lido(sim)
    nomes = comando.split()[3:]
    assert main(["declare", *nomes]) == 0
    capsys.readouterr()
    assert main(comando.split()[1:]) == 0
    assert re.search(rf"\b{len(nomes)}\b.*\b{len(nomes)}\b",
                     capsys.readouterr().out)
    assert not sim.onde(f"k {ctx.t('tecla.declarar')}")
    assert outra.onde({"pt": "Já não falta nada", "en": "Nothing is missing",
                       "fr": "Il ne manque plus rien"}[lang])


# ---------------------------------------------------------------------------
#  The exam
# ---------------------------------------------------------------------------


@COMO
def test_no_exame_nada_abre_a_biblioteca(abre, lang, monkeypatch, capsys):
    """The menu, a search, an exercise, a concept, a project, `ft42 read`."""
    ctx = abre(lang)
    projeto = next(p for p in ctx.projetos if ctx.caminho(p).total_paginas)
    pagina = next(n for n, e in enumerate(ctx.caminho(projeto).etapas, 1)
                  if e.pagina)
    da_pesquisa = next(n for n, h in enumerate(ctx.index.query("pipe"), 1)
                       if h.kind == "page")
    assert da_pesquisa <= 12, "não está na primeira página"
    abertos = []
    monkeypatch.setattr(
        biblioteca.LibraryPage, "draw",
        lambda self, ctx, canvas: abertos.append(self.concept))
    caminhos = {
        "menu": (None, ["7"]),
        "search": (None, ["/pipe", str(da_pesquisa)]),
        "exercise": (screens.Track("shell"), ["1", "l"]),
        "concept": (biblioteca.ConceptScreen(CONCEITO), ["l"]),
        "project": (caminho.ProjetoCaminho(projeto), [str(pagina)]),
    }
    frase = {"pt": "Durante o exame não há biblioteca",
             "en": "There is no library during an exam",
             "fr": "Pas de bibliothèque pendant l'examen"}[lang]
    prova = no_exame(ctx)
    for nome, (baixo, teclas) in caminhos.items():
        antes, tela = ve(ctx, copia(baixo), teclas)[1][-2:]
        assert tela.onde(frase) and not abertos, nome
        assert tela.linhas()[1] == antes.linhas()[1], nome
    dentro = ve(ctx, None, ["", "l"])[1][-1]
    assert dentro.onde(frase) and not abertos
    monkeypatch.setattr("builtins.input", lambda *_: "q")
    for args in (["read"], ["read", CONCEITO]):
        assert main(["--db", str(ctx.progress.path), "--no-color",
                     "--no-clear", "--lang", lang, *args]) == 0
        #: Said by the page that does not open and by the library under it.
        assert capsys.readouterr().out.count(frase) == 1 and not abertos

    #: And when it is over it opens, by the same ways.
    prova.termina()
    for nome, (baixo, teclas) in caminhos.items():
        tela = ve(ctx, copia(baixo), teclas)[1][-1]
        assert not tela.onde(frase), nome
        assert abertos or nome == "menu", nome
        abertos.clear()


@COMO
def test_acabar_o_exame_num_terminal_a_serio(tmp_path, lang):
    """The whole way, with the real program: `t` twice, as before, does not end
    it; `finish` asks, and only `y` is a yes."""
    ficheiro = tmp_path / "ft42-rendu" / ".exame.json"
    with ft42("--lang", lang, "exam", home=tmp_path,
              extra={"VISUAL": "true"}) as s:
        s.le()
        for tecla in ("", "t", "t", "finish", "", "y", "finish", "b", "2", "",
                      "l"):
            s.linha(tecla)
            assert s.vt.rolou == 0
            assert '"acabou": 0' in ficheiro.read_text(), tecla
        s.linha("finish")
        rotulo = idioma.t("tecla.terminar", lang)
        assert s.vt.onde(f"y {rotulo}") and s.vt.onde(f"finish {rotulo}")
        s.linha("y")
        assert s.vt.linhas()[1].endswith(idioma.t("crumb.resultado", lang))
        s.linha("q")
        assert s.fecha() == 0
    assert '"acabou": 0' not in ficheiro.read_text()


# ---------------------------------------------------------------------------
#  Two defects seen on the way
# ---------------------------------------------------------------------------


@COMO
def test_uma_pagina_escolhida_na_pesquisa_abre(abre, lang):
    """It said that the concept did not exist: the id of a page has its
    language in it."""
    ctx = abre(lang)
    n, pagina = next((n, h) for n, h in enumerate(ctx.index.query("pipe"), 1)
                     if h.kind == "page" and n <= 12)
    tela = desenha(ctx, screens.Home(), ["/pipe", str(n)])[-1]
    assert tela.linhas()[1].endswith(f"› {pagina.title}"), tela.linhas()
    assert tela.linhas()[4] == f" {pagina.title}"
    assert idioma.L("conceito: ", "concept: ", "concept : ") \
        + pagina.detail in lido(tela)


def test_drill_salta_com_s(abre, monkeypatch, capsys):
    """The letters are the menu's, `rendu>` had others: the ones that do
    nothing now say which key does it."""
    from ft42.cli import build_parser

    ctx = abre()

    def corre(*linhas):
        fila = iter([*linhas, "q"])
        monkeypatch.setattr("builtins.input", lambda *_: next(fila))
        capsys.readouterr()
        rendu.cmd_rendu(ctx, build_parser().parse_args(
            ["drill", "--track", "make"]))
        return respostas.Sessao(ctx.pasta).actual, capsys.readouterr().out

    primeiro, saiu = corre()
    assert "s saltar" in " ".join(saiu.split()) and "rendu>" not in saiu
    ficou, saiu = corre("g")
    assert ficou == primeiro and "Para corrigir: enter" in saiu
    segundo, saiu = corre("s")
    assert segundo not in ("", primeiro)
    assert f"Saltaste {ctx.by_id[primeiro].title}." in saiu
    ficou, saiu = corre("subject")
    assert ficou == segundo and ctx.by_id[segundo].title in saiu
