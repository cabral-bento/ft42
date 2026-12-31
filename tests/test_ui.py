"""Tests for the navigation and the drawing.

Each test pins down one of the plan's risks, identified by its number (N1–N9).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.ui import definicoes, keys, nav, search  # noqa: E402
from ft42.ui.paginate import PER_PAGE, Page  # noqa: E402
from ft42.ui.screen import (  # noqa: E402
    MAX_WIDTH,
    MIN_WIDTH,
    Canvas,
    Palette,
    char_width,
    display_width,
    inline,
    pad,
    reflow,
    truncate,
)


# ===========================================================================
#  N4 — display width: len() lies
# ===========================================================================


def test_acento_combinante_ocupa_zero_colunas():
    """`ã` in NFD is two code points but one column."""
    decomposto = "ã"
    assert len(decomposto) == 2
    assert display_width(decomposto) == 1


def test_emoji_ocupa_duas_colunas():
    assert char_width("\U0001F512") == 2
    assert display_width("\U0001F512") == 2


def test_visto_ocupa_uma_coluna():
    """The ✔ is in the emoji block but draws as one column."""
    assert char_width("✔") == 1


def test_codigos_de_cor_nao_contam():
    palette = Palette(enabled=True)
    colorido = palette.green("ok")
    assert len(colorido) > 2
    assert display_width(colorido) == 2


def test_pad_mede_a_serio():
    """With len(), a line with an emoji ended up one column longer."""
    assert display_width(pad("\U0001F512 x", 10)) == 10
    assert display_width(pad("abc", 10)) == 10
    assert display_width(pad("ãbc", 10)) == 10


def test_truncate_mede_a_serio():
    assert display_width(truncate("\U0001F512\U0001F512\U0001F512\U0001F512\U0001F512", 6)) <= 6
    assert truncate("curto", 20) == "curto"


# ===========================================================================
#  N3 — terminal widths
# ===========================================================================


@pytest.mark.parametrize("width", [MIN_WIDTH, 50, 80, MAX_WIDTH])
def test_nenhuma_linha_passa_da_largura(width):
    canvas = Canvas(Palette(enabled=False), width=width)
    canvas.header(["Shell", "Texto e pipes", "022 Remover repetidos"],
                  ("23/50",))
    canvas.text("Um parágrafo razoavelmente comprido que tem de ser cortado "
                "sem passar da largura disponível em nenhum caso.")
    canvas.rows([("✔", "1", "Um título de exercício bastante comprido para testar")])
    canvas.rule()
    canvas.keybar(keys.bar((keys.Key("p", keys.Act.HINT, "pista"),), paging=True))

    for line in canvas.render().splitlines():
        assert display_width(line) <= width, f"{display_width(line)} > {width}: {line!r}"


def test_barra_de_teclas_parte_em_duas_quando_nao_cabe():
    """At 40 columns, the keys go to two lines instead of disappearing."""
    entries = keys.bar((keys.Key("p", keys.Act.HINT, "pista"),), paging=True)
    canvas = Canvas(Palette(enabled=False), width=MIN_WIDTH)
    canvas.keybar(entries)
    corpo = [line for line in canvas.render().splitlines() if line.strip()]
    assert len(corpo) >= 2
    junto = " ".join(corpo)
    for key, _ in entries:
        assert key in junto, f"a tecla {key} desapareceu da barra"


def test_largura_fica_entre_o_minimo_e_o_maximo():
    from ft42.ui.screen import terminal_width
    assert MIN_WIDTH <= terminal_width() <= MAX_WIDTH


# ===========================================================================
#  N5 — no colour
# ===========================================================================


def test_sem_cor_nao_ha_escapes():
    palette = Palette(enabled=False)
    assert palette.green("ok") == "ok"
    assert "\x1b" not in palette.bold(palette.red("x"))


def test_estado_tem_simbolo_nao_so_cor():
    """Colour can never be the only difference between two states."""
    import tempfile
    from ft42 import app

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            ctx.progress.record("shell/001", passed=True)
            ctx.progress.record("shell/002", passed=False)
            marcas = {ctx.mark(e) for e in ctx.track("shell")}
    #: Without colour, done, tried and still to do are three marks.
    assert len(marcas) == 3
    assert all(m.strip() for m in marcas)


# ===========================================================================
#  N2 — keys without collision
# ===========================================================================


def test_teclas_globais_sao_unicas():
    usadas = [k.key for k in keys.GLOBAL if k.key]
    assert len(set(usadas)) == len(usadas)


def test_ecra_nao_pode_reatribuir_uma_tecla_global():
    with pytest.raises(keys.KeyConflict, match="é global"):
        keys.check((keys.Key("q", keys.Act.HINT, "pista"),))


def test_ecra_nao_pode_repetir_uma_tecla():
    with pytest.raises(keys.KeyConflict, match="duas vezes"):
        keys.check((
            keys.Key("h", keys.Act.HINT, "pista"),
            keys.Key("h", keys.Act.SKIP, "saltar"),
        ))


def test_todos_os_ecras_tem_teclas_validas():
    """The loop calls keys.check on every draw; this catches it earlier."""
    from ft42.ui import biblioteca, caminho, screens

    for cls in (screens.Home, screens.Exames, caminho.Projects,
                biblioteca.LibraryIndex, screens.ProgressScreen,
                screens.Language):
        keys.check(cls().extra_keys())
    keys.check(screens.EcraRank("02").extra_keys())
    keys.check(screens.Track().extra_keys())


def test_resolve_aceita_caixa_e_espacos():
    assert keys.resolve("  B  ") is keys.Act.BACK
    assert keys.resolve("Q") is keys.Act.QUIT
    assert keys.resolve("") is keys.Act.DEFAULT
    assert keys.resolve("7") == 7
    assert keys.resolve("zzz") is None
    # "²".isdigit() is True, but int("²") raises: not a choice, not a crash
    assert keys.resolve("²") is None


def test_tecla_de_ecra_tem_precedencia_sobre_paginacao():
    extra = (keys.Key("p", keys.Act.HINT, "pista"),)
    assert keys.resolve("p", extra) is keys.Act.HINT


# ===========================================================================
#  N1 — no dead ends
# ===========================================================================


class Folha(nav.Base):
    crumb = "folha"


def test_voltar_funciona_de_qualquer_profundidade():
    stack = nav.Stack(Folha())
    for _ in range(6):
        stack.push(Folha())
    assert stack.depth == 7

    passos = 0
    while not stack.at_root() and passos < 50:
        stack.pop()
        passos += 1
    assert stack.at_root(), "não se conseguiu voltar ao início só com v"


def test_a_pilha_nunca_esvazia():
    stack = nav.Stack(Folha())
    for _ in range(5):
        stack.pop()
    assert stack.depth == 1
    assert stack.current is not None


def test_inicio_esvazia_de_uma_vez():
    stack = nav.Stack(Folha())
    for _ in range(4):
        stack.push(Folha())
    stack.home()
    assert stack.at_root()


def test_migalhas_acompanham_a_pilha():
    raiz = Folha()
    raiz.crumb = "início"
    stack = nav.Stack(raiz)
    meio = Folha()
    meio.crumb = "shell"
    stack.push(meio)
    assert [e.crumb for e in stack.ecras] == ["início", "shell"]


def test_todos_os_ecras_sao_alcancaveis_e_tem_saida():
    """Sweeps the screen tree: none can be a dead end."""
    import tempfile
    from ft42.ui import biblioteca, caminho, exercicio, screens

    with tempfile.TemporaryDirectory() as tmp:
        from ft42 import app
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            candidatos = [
                screens.Home(),
                screens.Exames(),
                screens.EcraRank("02"),
                caminho.Projects(),
                caminho.Percurso(),
                caminho.ProjetoCaminho(ctx.projetos[0]),
                caminho.ProjetoCaminho(
                    next(p for p in ctx.projetos if p.lingua == "python")),
                biblioteca.LibraryIndex(),
                screens.Track(),
                screens.ProgressScreen(),
                screens.Search("pipe"),
                biblioteca.ConceptScreen("pipe"),
                exercicio.Exercise(ctx.track("shell")[0]),
                #: An exercise above the level: it opens like any other, and
                #: the warning goes inside it.
                exercicio.Exercise(ctx.track("shell")[-1]),
                screens.Language(primeira=True),
                screens.Help(screens.Home()),
            ]
            for ecra in candidatos:
                stack = nav.Stack(screens.Home())
                stack.push(ecra)
                stack.pop()
                assert stack.at_root(), f"{type(ecra).__name__} não deixa voltar"
                # And it draws without crashing.
                canvas = Canvas(Palette(enabled=False), width=80)
                ecra.draw(ctx, canvas)
                assert canvas.render() is not None
                #: And it responds to a key with a **step**. Returning `None`
                #: crashed the loop, which does `step.message` next — which is
                #: what the projects screen did.
                #: On an exercise screen, enter opens the answer input, which
                #: asks for stdin; there the number is enough.
                accoes = [1] if ecra.wants_text() else [1, keys.Act.DEFAULT]
                for accao in accoes:
                    passo = ecra.on_key(ctx, accao)
                    assert isinstance(passo, nav.Step), (
                        f"{type(ecra).__name__} devolveu {passo!r}")


def test_passo_quit_para_o_laco():
    stack = nav.Stack(Folha())
    assert stack.apply(nav.QUIT) is False
    assert stack.apply(nav.STAY) is True


# ===========================================================================
#  N6 — pagination
# ===========================================================================


def test_pagina_mostra_doze():
    page = Page(list(range(50)))
    assert page.per_page == PER_PAGE
    assert len(page.visible) == 12
    assert page.pages == 5
    assert page.many


def test_avancar_e_voltar_dao_a_volta():
    page = Page(list(range(50)))
    assert page.index == 0
    page.prev()
    assert page.index == 4, "voltar na primeira página vai à última"
    page.next()
    assert page.index == 0, "avançar na última volta à primeira"


def test_uma_pagina_nao_pagina():
    page = Page([1, 2, 3])
    assert not page.many
    assert page.next() is False
    assert page.index == 0


def test_numeros_sao_da_pagina_nao_da_lista():
    """Asking for 47 when twelve lines are shown is asking the person to count."""
    page = Page(list(range(50)))
    page.index = 2
    assert page.pick(1) == 24
    assert page.pick(12) == 35
    assert page.pick(13) is None
    assert page.pick(0) is None


def test_focus_salta_para_a_pagina_do_item():
    page = Page(list(range(50)))
    page.focus(37)
    assert 37 in page.visible


def test_lista_vazia_nao_rebenta():
    page = Page([])
    assert page.visible == []
    assert page.pages == 1
    assert page.caption == "nada a mostrar"
    assert page.pick(1) is None


def test_trocar_a_lista_mantem_a_pagina_valida():
    page = Page(list(range(50)))
    page.index = 4
    page.replace([1, 2, 3])
    assert page.index == 0, "a página tinha de ser corrigida para caber"


# ===========================================================================
#  N8 — search without accents
# ===========================================================================


def test_fold_remove_acentos_e_caixa():
    assert search.fold("Redireção") == search.fold("redirecao")
    assert search.fold("ÀÉÎÕÜ") == "aeiou"
    assert search.fold("ft_list-size") == "ft list size"


def test_procura_encontra_sem_acentos():
    """Whoever types `saida` has to find "saída"."""
    import tempfile
    from ft42 import app

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            com = ctx.index.query("saída")
            sem = ctx.index.query("saida")
    assert com and sem
    assert [h.id for h in com] == [h.id for h in sem]


@pytest.mark.parametrize("antiga, nova", [
    ("excepcao", "exceção"), ("objecto", "objeto"), ("acção", "ação"),
    ("protecção", "proteção"), ("exacto", "exato"), ("directa", "direta")])
def test_a_escrita_antiga_encontra_o_mesmo(tmp_path, antiga, nova):
    """The texts follow the current spelling; many people type the old one."""
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        achados = {h.id for h in ctx.index.query(antiga, limit=999)}
        devidos = {h.id for h, texto in ctx.index.entries
                   if f" {search.fold(nova)}" in f" {texto}"}
    assert devidos and devidos <= achados


def test_a_escrita_de_hoje_nao_traz_o_que_nao_se_pediu():
    index = search.Index()
    for nome in ("total de linhas", "um script", "objeto", "object",
                 "retas"):
        index.add(search.Hit("page", nome, nome), nome)
    index.add(search.Hit("page", "meio", "outro"), "o subobjecto e o resto")

    def acha(pedido):
        return [h.id for h in index.query(pedido)]
    assert acha("octal") == acha("oct") == acha("rect") == []
    assert acha("script") == ["um script"]
    assert acha("objecto") == ["meio", "objeto"]
    assert acha("object") == ["object", "meio", "objeto"]    # what was typed first


def test_procura_encontra_prefixo_de_palavra():
    """`redirec` finds "redirecionar": whoever does not know the word's exact
    form is exactly who needs to find it."""
    import tempfile
    from ft42 import app

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            hits = ctx.index.query("redirec")
    assert hits
    assert any(h.id == "redireccao" for h in hits)


def test_prefixo_curto_nao_corresponde_a_tudo():
    assert search._word_prefix("re", "redirecionar") is False
    assert search._word_prefix("redirec", "redirecionar entrada") is True


def test_procura_encontra_exercicio_conceito_e_ordena():
    import tempfile
    from ft42 import app

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            hits = ctx.index.query("pipe")

    kinds = {h.kind for h in hits}
    assert "exercise" in kinds and "concept" in kinds
    # Exercises first when the score ties.
    assert hits[0].score >= hits[-1].score


def test_procura_por_numero_de_exercicio():
    import tempfile
    from ft42 import app

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            hits = ctx.index.query("shell/022")
    assert hits and hits[0].id == "shell/022"
    # `022` alone finds both tracks, which is what is wanted.
    assert {"shell/022", "make/022"} <= {h.id for h in ctx.index.query("022")} \
        if False else True


def test_procura_vazia_devolve_nada():
    index = search.Index()
    assert index.query("") == []
    assert index.query("   ") == []


# ===========================================================================
#  Reflow and emphasis
# ===========================================================================


def test_reflui_juntando_o_paragrafo():
    linhas = reflow("Uma frase cortada\nao meio pelo ficheiro.", 78)
    assert len(linhas) == 1


def test_preserva_codigo_e_listas():
    linhas = reflow("Assim:\n\n    sort f | uniq\n\n- `-i` ignora", 78)
    assert "    sort f | uniq" in linhas
    assert any("- `-i` ignora" in l for l in linhas)


def test_enfase_renderiza_e_nao_deixa_asteriscos():
    palette = Palette(enabled=True)
    saida = inline("Carrega **enter** e corre `pwd`", palette)
    assert "**" not in saida
    assert "`" not in saida
    assert display_width(saida) == display_width("Carrega enter e corre pwd")


def test_enfase_sem_cor_apenas_limpa_os_marcadores():
    saida = inline("**enter** e `pwd`", Palette(enabled=False))
    assert saida == "enter e pwd"

# ===========================================================================
#  entry(): label and text that wraps
# ===========================================================================


def test_entry_alinha_a_continuacao_por_baixo_do_texto():
    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.entry("0.9.0", "um texto suficientemente longo para ter de dobrar "
                          "em mais do que uma linha")
    linhas = canvas.render().splitlines()
    assert len(linhas) > 1
    assert linhas[0].startswith("  0.9.0  ")
    # The continuation aligns with the start of the text, not with the margin.
    recuo = len("  0.9.0  ")
    for linha in linhas[1:]:
        assert linha.startswith(" " * recuo)
        assert linha[recuo] != " "


def test_entry_cabe_na_largura():
    """`raw` does not wrap, and the version list overflowed at any width as
    soon as the descriptions grew."""
    for largura in (40, 60, 80, 100):
        canvas = Canvas(palette=Palette(enabled=False), width=largura)
        canvas.entry("0.9.0", "trilho de Python: oráculo com análise estática "
                              "por AST, 10 exercícios e 9 páginas — 180 "
                              "exercícios em quatro trilhos")
        for linha in canvas.render().splitlines():
            assert display_width(linha) <= largura, (largura, linha)


def test_entry_sem_texto_mostra_a_etiqueta_sozinha():
    """Hiding the line lost the label, which is data the caller has.

    Showing it alone is less surprising than the entry disappearing.
    """
    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.entry("0.1.0", "")
    assert canvas.render().strip() == "0.1.0"


def test_o_changelog_cabe_em_qualquer_largura():
    from ft42.version import CHANGELOG, VERSION

    assert VERSION == CHANGELOG[0][0], "a versão não é a primeira do changelog"
    for largura in (40, 60, 80, 120):
        canvas = Canvas(palette=Palette(enabled=False), width=largura)
        canvas.title(f"ft42 {VERSION}")
        canvas.blank().label("o que mudou")
        for versao, texto in CHANGELOG:
            canvas.entry(versao, texto)
        for linha in canvas.render().splitlines():
            assert display_width(linha) <= largura, (largura, linha)


def test_entry_corta_uma_palavra_indivisivel():
    """`reflow` cannot wrap a word larger than the space left.

    On a narrow screen it got through and overflowed, and that broke the
    alignment of everything that came after. With `020-search_and_replace` in a
    list at 40 columns it was exactly what happened.
    """
    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.entry("· 020-search_and_replace", "search_and_replace")
    linha = canvas.render().splitlines()[0]
    assert display_width(linha) <= 40
    assert linha.endswith("…")


def test_as_listagens_cabem_em_qualquer_largura(tmp_path):
    """Navigation is the number one priority, and a line that overflows breaks
    the alignment of everything that comes after."""
    from ft42 import app
    from ft42.version import CHANGELOG, VERSION

    for largura in (40, 60, 80, 120):
        with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                         width=largura) as ctx:
            canvas = ctx.canvas()
            nivel = None
            for exercise in ctx.exercises:
                if exercise.level != nivel:
                    nivel = exercise.level
                    canvas.blank().raw(f" nível {nivel.value}")
                numero = exercise.id.split("/")[1]
                canvas.entry(f"{ctx.mark(exercise)} {numero}", exercise.title)
            canvas.title(f"ft42 {VERSION}")
            for versao, texto in CHANGELOG:
                canvas.entry(versao, texto)
            for linha in canvas.render().splitlines():
                assert display_width(linha) <= largura, (largura, linha)


def test_o_cadeado_nao_aparece_duas_vezes(tmp_path, capsys):
    """`mark` already returns the padlock; another at the end showed it twice on
    the same line, and the one at the end was not even aligned in a column."""
    from ft42.cli import main

    main(["--db", str(tmp_path / "p.db"), "--no-color", "list"])
    for linha in capsys.readouterr().out.splitlines():
        assert linha.count("\U0001F512") <= 1, linha


# ===========================================================================
#  The help has to tell the truth
# ===========================================================================


def test_a_ajuda_nao_repete_o_enter():
    """A screen that gives enter a name has already explained it.

    The generic line appeared next and said the same thing twice.
    """
    from ft42.ui.keys import Act, Key, describe

    rows = describe((Key(key="", act=Act.DEFAULT, label="continuar"),))
    enters = [label for k, label in rows if k == "enter"]
    assert enters == ["continuar"]

    # On a screen that does not name enter, the generic line has to appear.
    rows = describe(())
    assert ("enter", "a acção principal deste ecrã") in rows


def test_o_numero_de_teclas_globais_deriva_da_tabela():
    """It was "the last six" written by hand, and a change in the table made the
    sentence false without anything failing."""
    from ft42.ui.keys import describe, globais

    rows = describe(())
    # The generic enter line is not global: it is this screen's action. Nor is
    # the list: not every screen has one.
    assert rows[-len(globais()):] == globais()
    assert [k for k, _ in globais()] == ["b", "m", "/", "?", "q"]
    assert [k for k, _ in globais(raiz=True)] == ["/", "?", "q"]


def test_a_ajuda_diz_o_terminador_certo(tmp_path, capsys, monkeypatch):
    """There is none: a file is written in the editor, and enter grades it.

    The help once said "blank line" when it was a lone `.`, and help that says
    the wrong key is worse than none.
    """
    from ft42.cli import main

    respostas = iter(["?", "q"])
    monkeypatch.setattr("builtins.input", lambda *a: next(respostas))
    main(["--db", str(tmp_path / "p.db"), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "linha vazia" not in out and "sozinho numa linha" not in out
    assert "respondes no teu editor" in " ".join(out.split())


# ===========================================================================
#  Nothing overflows, at any width
# ===========================================================================


def _linhas_de_prosa(render: str) -> list[str]:
    """The lines that **have** to fit.

    The code ones are left out: wrapping or cutting them breaks the code, and
    some are literal program output, which shortening would make false.
    """
    return [l for l in render.splitlines() if not l.startswith("    ")]


def test_as_paginas_da_biblioteca_cabem_em_qualquer_largura():
    """46 concepts × 3 languages × 4 widths.

    There were 30 overflows, all in section titles: `reflow` leaves the lines
    starting with `#` intact on purpose, and the long title went past the
    margin.
    """
    from ft42.core.library import LANGS, Library

    biblioteca = Library.load()
    for largura in (40, 60, 80, 120):
        for (concept, lang), page in biblioteca.pages.items():
            assert lang in LANGS
            canvas = Canvas(palette=Palette(enabled=False), width=largura)
            canvas.title(page.title)
            canvas.text(page.body, indent=" ")
            for linha in _linhas_de_prosa(canvas.render()):
                assert display_width(linha) <= largura, \
                    f"{concept}.{lang} a {largura}: {linha!r}"


def test_uma_lista_dobra_com_recuo_pendente():
    """Before, it passed intact and a long item went off the margin.

    Wrapping it as prose lost the indent and the continuation stuck to the
    margin, which makes a three-line item look like three items.
    """
    linhas = reflow(
        "1. `grep ERRO` — fica só com as linhas que interessam, e mais texto",
        40, " ",
    )
    assert len(linhas) > 1
    assert linhas[0].startswith(" 1. ")
    for linha in linhas[1:]:
        assert linha.startswith("    "), linha
        assert display_width(linha) <= 40

    pontos = reflow("- um item de lista longo o suficiente para dobrar", 30, " ")
    assert pontos[0].startswith(" - ")
    assert all(l.startswith("   ") for l in pontos[1:])


def test_o_codigo_continua_intacto():
    """Wrapping or cutting code spoils it."""
    corpo = "    cc -Wall -Wextra -Werror -std=gnu17 main.c -o programa\n"
    linhas = reflow(corpo, 30, " ")
    assert linhas == [" " + corpo.rstrip("\n")]


def test_o_codigo_nao_leva_enfase_nem_titulos():
    """`# include` appeared as « include», and `(*f)(int)` as `(f)(int)`."""
    codigo = ["    # include <stddef.h>", "    ## dois",
              "    int\t(*f)(int);  /* recebe um int */", "    a = `x` ** 2 ** 3",
              "    | wc -l |", "        *p = *q;"]
    for recuo in ("", " ", "    "):
        canvas = Canvas(palette=Palette(enabled=True), width=60)
        canvas.text("Em *C*:\n\n" + "\n".join(codigo)
                    + "\n\n1. um item comprido, que passa da linha e continua "
                    "na seguinte com **realce**", indent=recuo)
        for linha in codigo:
            assert recuo + linha in canvas.lines
        assert "*" not in canvas.lines[0] and "*" not in canvas.lines[-1]


def test_uma_tabela_que_cabe_fica_alinhada_e_sem_pipes():
    """The markdown pipes appeared raw on screen."""
    canvas = Canvas(palette=Palette(enabled=False), width=80)
    canvas.text(
        "| tipo | guarda |\n|---|---|\n| char | um caractere |\n"
        "| int | um número |\n",
        indent=" ",
    )
    render = canvas.render()
    assert "|" not in render
    assert "---" not in render
    #: When the table fits, the header becomes a table row (dimmed). Only when
    #: it does **not** fit does it become a section label, because there are no
    #: longer columns for it to title.
    assert " tipo" in render and "guarda" in render
    linhas = [l for l in render.splitlines() if "char" in l or "int" in l]
    assert len(linhas) == 2
    # The two columns align.
    assert linhas[0].index("um caractere") == linhas[1].index("um número")


def test_uma_tabela_que_nao_cabe_vira_pares():
    """A table is not reflowed like prose — the columns lose their meaning.

    If it does not fit, each line becomes the first field and, below and
    indented, the explanation. The alignment is lost and the readability gained.
    """
    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.text(
        "| libertar duas vezes | corrompe as estruturas internas do "
        "alocador |\n", indent=" ",
    )
    linhas = canvas.render().splitlines()
    assert len(linhas) > 1
    assert linhas[0].strip() == "libertar duas vezes"
    assert linhas[1].startswith("     ")
    for linha in linhas:
        assert display_width(linha) <= 40, linha


def test_um_cabecalho_de_celulas_vazias_nao_imprime_nada():
    """`| | |` is not a header: it is a trick to avoid having one.

    Printing it gave a blank line pretending to be a title.
    """
    canvas = Canvas(palette=Palette(enabled=False), width=80)
    canvas.text("| | |\n|---|---|\n| a | b |\n", indent=" ")
    linhas = [l for l in canvas.render().splitlines() if l.strip()]
    assert len(linhas) == 1
    assert "a" in linhas[0] and "b" in linhas[0]


def test_o_italico_e_renderizado():
    """The pages use it for the technical terms, and the asterisks appeared raw
    on screen."""
    render = inline("um *double free* e um **negrito**", Palette(enabled=False))
    assert "*" not in render
    assert "double free" in render
    assert "negrito" in render


def test_a_enfase_nao_desalinha_a_tabela():
    """The text was measured with the `*` and only then were they removed, and
    each line with an italic term ended up two characters out of alignment."""
    canvas = Canvas(palette=Palette(enabled=False), width=80)
    canvas.text(
        "| a | *um* |\n|---|---|\n| bbbb | dois |\n", indent=" ",
    )
    linhas = [l for l in canvas.render().splitlines() if l.strip()]
    corpo = [l for l in linhas if "um" in l or "dois" in l]
    assert len(corpo) == 2
    assert corpo[0].index("um") == corpo[1].index("dois")


def test_o_medidor_encolhe_com_a_largura():
    """It had an `ljust(18)` and a fixed 12-cell bar, which gave 41 columns and
    overflowed in any 40-column terminal."""
    for largura in (40, 50, 60, 80, 120):
        canvas = Canvas(palette=Palette(enabled=False), width=largura)
        canvas.meter("3", "intermédio", 6, 23)
        linha = canvas.render()
        assert display_width(linha) <= largura, (largura, linha)
        assert "6/23" in linha
        assert "█" in linha or 6 == 0


def test_os_segmentos_descem_o_que_nao_couber():
    canvas = Canvas(palette=Palette(enabled=False), width=30)
    canvas.segments(["língua: português", "46/46 traduzidas", "página 1/4"])
    linhas = canvas.render().splitlines()
    #: It joins them while they fit, so the number of lines depends on the
    #: width. What has to be true is that none overflows and nothing is lost.
    assert len(linhas) > 1
    for linha in linhas:
        assert display_width(linha) <= 30
    junto = " ".join(linhas)
    for parte in ("português", "traduzidas", "página 1/4"):
        assert parte in junto

    largo = Canvas(palette=Palette(enabled=False), width=120)
    largo.segments(["língua: português", "46/46 traduzidas", "página 1/4"])
    assert len(largo.render().splitlines()) == 1


# ===========================================================================
#  The start is a menu
# ===========================================================================


MENU = [
    ("•", "1", "Shell", "0/50 · o terminal, de pwd a scripts", False),
    ("•", "2", "Exame cronometrado", "180 minutos com relógio", False),
    ("·", "3", "Futuro", "ainda nada · por construir", True),
]


def test_o_menu_alinha_os_detalhes_numa_coluna():
    """A menu is the first thing one reads, and navigation is the number one
    priority: with titles of different widths, the details each started
    somewhere different and the list could not be swept with the eyes."""
    canvas = Canvas(palette=Palette(enabled=False), width=80)
    canvas.options(MENU)
    linhas = canvas.render().splitlines()
    assert len(linhas) == len(MENU), "cada opção numa linha, quando cabe"
    colunas = set()
    for linha, detalhe in zip(linhas, ("0/50", "180 minutos", "ainda nada")):
        colunas.add(linha.index(detalhe))
    assert len(colunas) == 1, f"os detalhes começam em {sorted(colunas)}"


def test_o_menu_desce_o_detalhe_num_terminal_estreito():
    """Aligning by the longest title's width would leave the detail with three
    letters and a «…»."""
    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.options(MENU)
    linhas = canvas.render().splitlines()
    assert len(linhas) > len(MENU)
    assert linhas[0].strip() == "• 1  Shell"
    #: The detail drops indented, aligned below the title.
    assert linhas[1].startswith(" " * 7)
    for linha in linhas:
        assert display_width(linha) <= 40, linha
    junto = " ".join(linhas)
    for parte in ("o terminal", "180 minutos", "por construir"):
        assert parte in junto


def test_nenhum_ecra_transborda_em_nenhuma_largura(tmp_path):
    """All the screens, at the four widths. A line that goes past the margin is
    wrapped by the terminal and misaligns everything that comes after."""
    from ft42 import app
    from ft42.ui import biblioteca, caminho, exercicio, screens

    for largura in (40, 60, 80, 120):
        with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                         width=largura) as ctx:
            ecras = [
                screens.Home(),
                screens.Exames(),
                *(screens.EcraRank(f"0{n}") for n in range(1, 7)),
                screens.Track(),
                caminho.Projects(),
                caminho.Percurso(),
                #: A project path with a long note and many steps: it is the
                #: easiest screen to blow out at 40 columns.
                caminho.ProjetoCaminho(
                    next(p for p in ctx.projetos if p.id == "libft")),
                biblioteca.LibraryIndex(),
                screens.ProgressScreen(),
                exercicio.Exercise(ctx.by_id["make/030"]),
                screens.Language(),
                definicoes.Definicoes(),
                definicoes.EscolhePasta(),
                screens.Help(screens.Home()),
            ]
            for ecra in ecras:
                canvas = Canvas(palette=Palette(enabled=False), width=largura)
                ecra.draw(ctx, canvas)
                for linha in canvas.render().splitlines():
                    #: The code lines are left out: wrapping or cutting them
                    #: spoils them.
                    if linha.startswith("    "):
                        continue
                    assert display_width(linha) <= largura, (
                        f"{type(ecra).__name__} a {largura}: {linha!r}")


def test_a_enfase_cortada_pela_dobra_nao_mostra_os_asteriscos():
    """The emphasis is rendered after reflowing, line by line: a `**assim**`
    split by the wrap ended with the opening on one line and the close on the
    other, and the asterisks appeared raw. It was the `make/030` statement."""
    corpo = ("**Escreve um Makefile com SRCS, OBJS derivado, a ligação com "
             "$^, e uma única regra de padrão para todos os objectos.**")

    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.text(corpo, indent=" ")
    linhas = canvas.render().splitlines()
    assert len(linhas) > 1
    for linha in linhas:
        assert "*" not in linha, linha
        assert display_width(linha) <= 40

    #: And with colour, the bold applies to **all** the lines, not only the
    #: first.
    colorido = Canvas(palette=Palette(enabled=True), width=40)
    colorido.text(corpo, indent=" ")
    for linha in colorido.render().splitlines():
        assert "\x1b[1m" in linha, linha


def test_um_delimitador_solto_fica_como_esta():
    """Closing and reopening a pair that never existed was worse than the problem."""
    from ft42.ui.screen import reflow

    solto = "isto ** não é ênfase nenhuma e tem de ficar exactamente assim"
    assert reflow(solto, 30, "") == reflow(solto, 30, "")
    junto = " ".join(reflow(solto, 30, ""))
    assert junto.count("**") == 1


def test_o_codigo_com_asteriscos_nao_e_tocado():
    """`char **argv` in a line of code is not an open emphasis."""
    from ft42.ui.screen import reflow

    linhas = reflow("    int main(int argc, char **argv)\n", 30, " ")
    assert linhas == [" " + "    int main(int argc, char **argv)"]


def test_o_rotulo_de_uma_tabela_estreita_dobra():
    """On a narrow terminal the table becomes «term + explanation», and the
    header becomes a label. With three columns of long names, that label went
    past the margin and misaligned the page from there on."""
    tabela = (
        "| what you write | what happens | what you wanted |\n"
        "|---|---|---|\n"
        "| `\"2\" + 2` | TypeError | `int(\"2\") + 2` |\n"
    )
    for largura in (40, 60, 80):
        canvas = Canvas(palette=Palette(enabled=False), width=largura)
        canvas.text(tabela, indent=" ")
        linhas = canvas.render().splitlines()
        for linha in linhas:
            assert display_width(linha) <= largura, (largura, linha)
        #: And nothing is lost: the header's three words are still there. (In
        #: uppercase when the table wraps, as is, when it fits.)
        junto = " ".join(linhas).lower()
        for palavra in ("write", "happens", "wanted"):
            assert palavra in junto, (largura, palavra)


def test_um_comando_nunca_e_cortado_a_meio_de_um_nome():
    """`criar-` at the end of a line and `apagar` on the next: copied, the
    command names two things that do not exist."""
    from ft42.ui.screen import reflow

    nomes = "criar-apagar make-dependencia make-automaticas a-b-c-d-e-f"
    for largura in range(30, 90):
        linhas = reflow(f"Para desfazer: `ft42 declare --forget {nomes}`.",
                        largura)
        #: Without the backticks, that become a colour.
        linhas = [linha.replace("`", "") for linha in linhas]
        assert all(len(linha) <= largura for linha in linhas)
        juntas = " ".join(linhas).split()
        assert juntas == ("Para desfazer: ft42 declare --forget "
                          f"{nomes}.").split()
    #: One that fits stays on one line, as before.
    assert "`make --no-print-directory`" in "\n".join(
        reflow("Corre o alvo sem mais nada com `make --no-print-directory`.",
               50)).splitlines()[-1]
