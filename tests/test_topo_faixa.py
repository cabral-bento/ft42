"""Lines 1 to 4, the same on every screen: where I am and the count, and the
band, which says what happened and what to press now.

Everything is read from an emulated terminal, as the person sees it.
"""

from __future__ import annotations

import re

import pytest

import terminal24
from ft42 import app, respostas
from ft42.contexto import Context
from ft42.core.library import LANGS
from ft42.prova import Prova
from ft42.ui import keys, nav, screens
from ft42.ui.biblioteca import LibraryPage
from ft42.ui.exercicio import Exercise, abre
from ft42.ui.screen import Palette
from ft42.ui.tema import NOMES
from ft42.ui.terminal import BAIXO


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "work"))
    with Context(tmp_path / "p.db", palette=Palette(enabled=False),
                 lang="pt") as aberto:
        yield aberto


def _resolve(ctx, ids) -> None:
    for eid in ids:
        ctx.progress.record(eid, passed=True)


def _escreve(ctx, eid: str, texto: str):
    """The answer, written in the editor while the screen waits."""
    alvo = respostas.resposta(ctx.pasta, ctx.by_id[eid])
    return lambda: (alvo.parent.mkdir(parents=True, exist_ok=True),
                    alvo.write_text(texto))


def _faixa(vt) -> list[str]:
    linhas = vt.linhas()[2:4]
    assert all(re.match(r" \S", linha) for linha in linhas), linhas
    return [linha[1:] for linha in linhas]


def _corre(monkeypatch, ctx, teclas, raiz=None, **como):
    """The stack at each draw, by the loop itself."""
    vistos, abre_o_ecra = [], app._abre_o_ecra

    def espia(ctx, canvas, stack, pergunta):
        vistos.append(stack.ecras)
        return abre_o_ecra(ctx, canvas, stack, pergunta)

    monkeypatch.setattr(app, "_abre_o_ecra", espia)
    return terminal24.desenha(ctx, raiz or screens.Home(), teclas,
                              **como), vistos


#: One way to each kind of screen, from the menu.
CAMINHOS = [
    [], ["?"], ["1"], ["1", "1"], ["1", "1", "t"], ["1", "1", "1"], ["2"],
    ["2", "1"], ["2", "13"], ["2", "1", "l"], ["2", "1", "1"],
    ["2", "1", "1", "l"], ["2", "1", "1", "h"], ["2", "1", "1", "ls"],
    ["2", "1", "1", "pwd"], ["2", "1", "1", "?"], ["3", "1", "1"],
    ["5", "1", "1"], ["6"], ["6", "2"], ["6", "3"], ["6", "6"],
    ["6", "3", "2"], ["7"], ["7", "1"], ["7", "1", "1"], ["8"], ["9"],
    ["10"], ["10", "1"], ["10", "2"], ["10", "3"], ["10", "4"], ["10", "5"],
    ["/ponteiros"], ["/ponteiros", "1"], ["/zzzz"],
]


@pytest.mark.parametrize("lang, tema, cols", [
    *((lang, tema, 80) for lang, tema in zip(LANGS, NOMES)),
    ("fr", "simples", 40), ("fr", "ascii", 60), ("pt", "nerd", 40),
    ("en", "nerd", 120)])
def test_o_topo_e_a_faixa_estao_em_todos_os_ecras(ctx, lang, tema, cols):
    ctx.set_lang(lang)
    ctx.set_tema(tema)
    for teclas in CAMINHOS:
        if (lang, cols) != ("pt", 80) and teclas[-1:] in (["ls"], ["pwd"]):
            continue  # grading is what takes long
        vt = terminal24.desenha(ctx, screens.Home(), teclas,
                                cols=cols)[-1]
        onde, linhas = (lang, tema, cols, teclas), vt.linhas()
        assert vt.rolou == 0, onde
        assert linhas[0].startswith(" ft42"), onde
        for nivel in ("nível", "level", "niveau"):
            assert nivel not in linhas[0], onde
        assert set(linhas[1]) <= set("─━="), onde
        dito, fazer = _faixa(vt)
        assert dito and fazer, onde
        assert linhas[4].strip("╹┗━╸ '+-") == "", onde
        assert linhas[-1] == "", onde
        assert linhas[-2] == terminal24.PROMPT, onde


def test_a_conta_do_topo_e_a_verdadeira(ctx):
    passa = _escreve(ctx, "python/001", 'print("ola")\n')
    vistos = terminal24.desenha(ctx, screens.Home(),
                                ["5", "1", "1", passa, "", "b", "b", "b"])
    total = len(ctx.track("python"))
    seguinte, tema, trilho, menu = vistos[-4:]
    assert _faixa(seguinte)[0] == "✔ Certo: 1 Imprimir uma linha"
    assert "2 Ler da entrada e devolver" in seguinte.linhas()[0]
    do_tema = len(ctx.temas("python")[0].ids)
    assert seguinte.linhas()[0].endswith(f" 1/{do_tema}")
    assert tema.linhas()[0].endswith(f" 1/{do_tema} feitos")
    assert trilho.linhas()[0].startswith(" ft42 › Python  ")
    assert trilho.linhas()[0].endswith(f" 1/{total} feitos")
    assert menu.linhas()[0].split() == ["ft42", "1", "feito"]
    assert menu.onde(f"1/{total}")


def test_o_caminho_corta_se_no_meio(ctx):
    linha = ctx.canvas()
    linha.width = 40
    linha.header(["Shell", "Andar e mexer em ficheiros", "002 O que está"],
                 ("1/19",))
    assert linha.lines[0].split("  ")[0] == " ft42 › Shell › … › 002 O que está"
    linha.lines.clear()
    linha.header(["Shell", "um nome " * 9], ("1/19",))
    assert linha.lines[0].startswith(" ft42 › … › um nome")
    assert "…  1/19" in linha.lines[0] and len(linha.lines[0]) <= 40


def test_o_caminho_e_o_do_exercicio_e_nao_o_da_lista(ctx):
    """The next one may be of another theme: the path said the old one."""
    um, dois = ctx.temas("shell")[:2]
    _resolve(ctx, set(um.ids) - {"shell/001"})
    vt = terminal24.desenha(ctx, screens.Home(), ["2", "1", "1", "pwd"])[-1]
    seguinte = ctx.next_exercise("shell")
    assert ctx.tema_de(seguinte.id)[1] == dois
    assert vt.linhas()[0].startswith(f" ft42 › Shell › {dois.nome} › ")
    #: Straight from the menu too.
    vt = terminal24.desenha(ctx, screens.Home(), [""])[-1]
    assert vt.linhas()[0].startswith(f" ft42 › Shell › {dois.nome} › ")


def test_b_volta_sempre_ao_ecra_anterior(monkeypatch, ctx):
    for teclas in (*CAMINHOS[1:], ["1", "1", "1", ""], ["7", "2", "1", ""],
                   ["/malloc", "1", "1"]):
        _, vistos = _corre(monkeypatch, ctx, [*teclas, "b"])
        antes, depois = vistos[-2], vistos[-1]
        if len(antes) > 1:
            assert depois == antes[:-1], teclas


def test_enter_na_barra_e_na_linha_dizem_o_mesmo(ctx):
    """And with an item marked, both say that enter opens it."""
    for teclas in (["2"], ["2", "1"], ["1"], ["1", "1"], ["6", "3"], ["9"],
                   []):
        vistos = terminal24.desenha(ctx, screens.Home(),
                                    [*teclas, BAIXO]
                                    if teclas != ["9"] else teclas)
        for vt in vistos[len(teclas):]:
            enter = _faixa(vt)[1].split("     ")[0].split(":")[0]
            assert enter.startswith("enter  "), teclas
            assert vt.onde(enter.replace("  ", " ")), (teclas, enter)


def test_com_um_exame_a_decorrer_o_menu_volta_a_ele(ctx):
    prova = Prova.comeca(ctx, ctx.pasta, "03", 60)
    vt = terminal24.desenha(ctx, screens.Home())[0]
    titulo = ctx.by_id[prova.actual].title
    assert _faixa(vt) == [f"Exame a decorrer: {titulo}",
                          "enter  voltar ao exame"]
    assert vt.onde("enter voltar ao exame") == 21
    assert "faltam" in vt.linhas()[0] and "até" in vt.linhas()[0]
    #: In the amber of the band, and only with an exam running.
    ctx.palette = Palette(True)
    amarelo = ctx.palette.amber("x").partition("x")[0]
    topo = terminal24.quadro(ctx, screens.Home()).lines[0]
    assert topo.split("  ")[-1].lstrip(" ").startswith(amarelo)
    ctx.palette = Palette(enabled=False)
    vt = terminal24.desenha(ctx, screens.Home(), [""])[-1]
    topo = vt.linhas()[0]
    assert topo.startswith(f" ft42 › Exame do rank 03 › {titulo}")
    assert " 1/" in topo and "\u23f1" not in topo


@pytest.mark.parametrize("feitos, ultimo", [
    (("shell/", "make/", "exame/"), "exame/060-mini_serv"),
    #: With the terminal still to do; and with it done after C.
    (("exame/",), "exame/060-mini_serv"),
    (("make/", "exame/", "shell/"), "shell/200")])
def test_com_o_c_feito_vem_o_python_antes_dos_exames_de_python(
        ctx, feitos, ultimo):
    for trilho in feitos:
        _resolve(ctx, (e.id for e in ctx.exercises
                       if e.id.startswith(trilho) and e.id != ultimo))
    ultimo = ctx.by_id[ultimo]
    terminal24.desenha(ctx, abre(ctx, ultimo))
    _resolve(ctx, [ultimo.id])
    assert ctx.next_after(ultimo).id == "python/001"
    assert ctx.para_continuar().id == "python/001"
    assert ctx.proximos()[0].id == "python/001"
    assert not any(e.id.startswith("exame-py/") for e in ctx.proximos())


def test_k_nao_faz_nada_e_o_que_foi_declarado_fica(ctx):
    ctx.progress.declare("ponteiro")
    ctx.reload_learner()
    sabia = set(ctx.learner.mastered)
    antes, depois = terminal24.desenha(
        ctx, abre(ctx, ctx.by_id["python/150"]), ["k"])
    assert not antes.onde("k já sei isto")
    assert "Não conheço 'k' aqui" in _faixa(depois)[0]
    assert ctx.learner.mastered == sabia >= {"ponteiro"}
    assert "k" not in keys.LETRAS.values()


def test_nenhuma_seta_para_cima_nas_listas(ctx):
    for teclas in (["2", "1"], ["4", "1"], ["2", "13"], ["/ponteiros"]):
        vt = terminal24.desenha(ctx, screens.Home(), teclas)[-1]
        corpo = "\n".join(vt.linhas()[4:19])
        assert "↑" not in corpo and "trancado" not in corpo, teclas


# -- the states of an exercise --------------------------------------------


def test_os_estados_de_um_comando(ctx):
    exercicio = Exercise(ctx.by_id["shell/001"])
    vistos = terminal24.desenha(ctx, exercicio, [
        "", "h", "ls", "", "ls /", "ls -a", "h", "n", "pwd"])
    abre_, nada, pista, erro, nada2, _, tres, pergunta, depois, certo = vistos
    escreve = "escreve o comando e carrega enter     h  pista"
    assert _faixa(abre_) == ["Responde com um comando", escreve]
    assert _faixa(nada) == ["Não escreveste nada", escreve]
    assert _faixa(pista)[0] == "Tens a pista aqui em baixo"
    assert pista.onde(" Pista") == 6 and pista.onde("mais 3 tentativa(s)")
    assert _faixa(erro)[0].startswith("✘ ") and erro.onde("respondeste ls")
    assert not erro.onde(" Pista")
    outro = "escreve outro comando e carrega enter     h  pista"
    assert _faixa(erro)[1] == outro
    #: The result keeps the place, and the message goes whole to the body.
    assert _faixa(nada2) == _faixa(erro)
    assert nada2.onde("Não escreveste nada") == 6
    assert _faixa(tres)[1].endswith("h  ver a solução")
    assert _faixa(pergunta) == ["Queres ver a solução?",
                                "y  ver a solução     outra tecla  não"]
    assert pergunta.onde(_faixa(erro)[0]) == 6
    assert _faixa(depois)[0].startswith("✘ ")
    assert _faixa(certo)[0] == "✔ Certo: 1 Onde estou?"


def test_um_exercicio_ja_feito_di_lo(ctx):
    _resolve(ctx, ["shell/001", "python/001"])
    vt = terminal24.desenha(ctx, Exercise(ctx.by_id["shell/001"]))[0]
    assert _faixa(vt) == [
        "✔ Já fizeste este exercício",
        "podes repeti-lo: escreve o comando e carrega enter     h  pista"]


def test_a_resposta_esquece_se_com_o_resultado(ctx, monkeypatch):
    """What was answered is on the screen with its result, and only with it."""
    exercicio = Exercise(ctx.by_id["shell/001"])
    vistos = terminal24.desenha(ctx, exercicio, ["echo \x1b[31m"])
    assert vistos[-1].onde("respondeste echo ")
    assert "\x1b" not in vistos[-1].linhas()[5]
    assert exercicio.report is not None and exercicio.respondeu

    def rebenta(*_, **__):
        raise OSError(28, "sem espaço")

    monkeypatch.setattr("ft42.correcao.corrige", rebenta)
    vt = terminal24.desenha(ctx, exercicio, ["ls"])[-1]
    assert not vt.onde("respondeste")
    assert exercicio.report is None and exercicio.respondeu == ""


# -- messages --------------------------------------------------------------


class _Ecra(nav.Base):
    def draw(self, ctx, canvas):
        canvas.raw(" o corpo")


def test_uma_mensagem_que_nao_cabe_vai_inteira_para_o_corpo(ctx):
    curta, comprida = "a " * 36 + "zz", "a " * 37 + "z"
    vt = terminal24.desenha(ctx, _Ecra(), mensagem=curta)[0]
    assert _faixa(vt)[0] == f"{curta}" and vt.onde("o corpo") == 6
    vt = terminal24.desenha(ctx, _Ecra(), mensagem=comprida)[0]
    assert _faixa(vt)[0] == "Escolhe da lista"
    assert vt.onde("a a") == 6 and vt.onde("a z")
    #: In the same column with colours, where the sign it has not is a code.
    ctx.palette = Palette(True)
    vt = terminal24.desenha(ctx, _Ecra(), mensagem=comprida)[0]
    assert re.match(r" a a", vt.linhas()[5]), vt.linhas()[5]
    ctx.palette = Palette(enabled=False)
    #: What says what to do is never cut, however narrow it is.
    for cols in (40, 60, 80):
        vt = terminal24.desenha(ctx, _Ecra(), cols=cols, mensagem=(
            "Liberta espaço no disco e carrega **enter** para gravar já."))[0]
        dito = " ".join(" ".join(vt.linhas()[2:10]).split())
        assert "gravar já." in dito, cols


def test_uma_pergunta_comprida_le_se_no_corpo(ctx):
    class Pergunta(_Ecra):
        def on_key(self, ctx, action):
            return nav.pergunta("Queres isto? " + "porque sim " * 12,
                                "tecla.mudar_pasta", lambda _: nav.STAY,
                                "Queres isto mesmo?")

    vt = terminal24.desenha(ctx, Pergunta(), ["1"])[-1]
    assert _faixa(vt) == ["Queres isto mesmo?",
                          "y  mudar de pasta     outra tecla  não"]
    assert vt.onde("Queres isto?") == 6


def test_o_logotipo_so_no_menu_e_nunca_por_cima_do_nome(ctx):
    ctx.set_tema("nerd")
    logo = ctx.tema.logo[0]
    menu, trilho = terminal24.desenha(ctx, screens.Home(), ["2"])
    assert menu.onde(logo) == 3 and not trilho.onde(logo)
    assert "Onde estou?" in menu.linhas()[2]
    vt = terminal24.desenha(ctx, screens.Home(), cols=40)[0]
    assert not vt.onde(logo) and "Onde estou?" in vt.linhas()[2]


def test_sem_cor_e_em_ascii_a_faixa_diz_o_mesmo(ctx):
    ditos = {}
    for tema in ("simples", "ascii"):
        ctx.set_tema(tema)
        vt = terminal24.desenha(ctx, Exercise(ctx.by_id["shell/001"]),
                                ["ls"])[-1]
        ditos[tema] = _faixa(vt)[0][2:]
        assert _faixa(vt)[0][0] == {"simples": "✘", "ascii": "x"}[tema]
    assert ditos["simples"] == ditos["ascii"]


# -- the drawing says only what it has to ----------------------------------


def _do_conteudo(ecra) -> str:
    """The words of a screen that are the exercise's, and not the program's."""
    e = getattr(ecra, "exercise", None)
    textos = (e.statement, e.explanation, e.solution, *e.hints) if e else ()
    return " ".join(re.sub(r"[`*]", "", " ".join(textos)).split())


@pytest.mark.parametrize("lang", LANGS)
def test_nenhum_ecra_tem_enfeites(monkeypatch, ctx, lang):
    """No bar on the left, no title in capitals, no dot between two things,
    and in the band no arrow. The exercises and the pages say what they say."""
    ctx.set_lang(lang)
    caminhos = [*CAMINHOS, ["BAIXO"], ["6", "3", "2", "", "finish"],
                #: With that one running.
                [], ["6"], ["6", "3"], ["9"], ["2", "1", "1", "h"],
                ["6", "3", "2", "", "finish", "y"]]
    for teclas in caminhos:
        if lang != "pt" and teclas[-1:] in (["ls"], ["pwd"]):
            continue  # grading is what takes long
        vts, pilhas = _corre(monkeypatch, ctx, [
            BAIXO if t == "BAIXO" else t for t in teclas])
        ecra, linhas = pilhas[-1][-1], vts[-1].linhas()
        dele = _do_conteudo(ecra)
        assert not set("→›┃│") & set("".join(linhas[2:4])), (teclas, linhas)
        for n, linha in enumerate(linhas):
            if " ".join(linha.split()) in dele and linha or (
                    isinstance(ecra, LibraryPage) and 5 <= n < 19):
                continue
            letras = "".join(filter(str.isalpha, linha))
            assert not re.match(r" *[┃│▌▎|](?: |$)", linha), (teclas, linha)
            assert " · " not in linha, (teclas, linha)
            assert len(letras) < 4 or not letras.isupper(), (teclas, linha)
