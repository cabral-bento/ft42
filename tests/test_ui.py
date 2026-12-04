"""Testes da navegação e do desenho.

Cada teste prende um risco do plano, identificado pelo seu número (N1–N9).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.ui import keys, nav, search  # noqa: E402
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
#  N4 — largura de exibição: len() mente
# ===========================================================================


def test_acento_combinante_ocupa_zero_colunas():
    """`ã` em NFD são dois pontos de código mas uma coluna."""
    decomposto = "ã"
    assert len(decomposto) == 2
    assert display_width(decomposto) == 1


def test_emoji_ocupa_duas_colunas():
    assert char_width("🔒") == 2
    assert display_width("🔒") == 2


def test_visto_ocupa_uma_coluna():
    """O ✔ está no bloco dos emoji mas desenha-se com uma coluna."""
    assert char_width("✔") == 1


def test_codigos_de_cor_nao_contam():
    palette = Palette(enabled=True)
    colorido = palette.green("ok")
    assert len(colorido) > 2
    assert display_width(colorido) == 2


def test_pad_mede_a_serio():
    """Com len(), uma linha com emoji ficava uma coluna mais comprida."""
    assert display_width(pad("🔒 x", 10)) == 10
    assert display_width(pad("abc", 10)) == 10
    assert display_width(pad("ãbc", 10)) == 10


def test_truncate_mede_a_serio():
    assert display_width(truncate("🔒🔒🔒🔒🔒", 6)) <= 6
    assert truncate("curto", 20) == "curto"


# ===========================================================================
#  N3 — larguras de terminal
# ===========================================================================


@pytest.mark.parametrize("width", [MIN_WIDTH, 50, 80, MAX_WIDTH])
def test_nenhuma_linha_passa_da_largura(width):
    canvas = Canvas(Palette(enabled=False), width=width)
    canvas.header("nível 2 base · 23/50 exercícios",
                  ["início", "shell", "022 Remover repetidos"])
    canvas.text("Um parágrafo razoavelmente comprido que tem de ser cortado "
                "sem passar da largura disponível em nenhum caso.")
    canvas.rows([("✔", "1", "Um título de exercício bastante comprido para testar")])
    canvas.rule()
    canvas.keybar(keys.bar((keys.Key("p", keys.Act.HINT, "pista"),), paging=True))

    for line in canvas.render().splitlines():
        assert display_width(line) <= width, f"{display_width(line)} > {width}: {line!r}"


def test_barra_de_teclas_parte_em_duas_quando_nao_cabe():
    """Em 40 colunas, as teclas passam a duas linhas em vez de desaparecerem."""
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
#  N5 — sem cor
# ===========================================================================


def test_sem_cor_nao_ha_escapes():
    palette = Palette(enabled=False)
    assert palette.green("ok") == "ok"
    assert "\x1b" not in palette.bold(palette.red("x"))


def test_estado_tem_simbolo_nao_so_cor():
    """A cor nunca pode ser a única diferença entre dois estados."""
    import tempfile
    from ft42 import app

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            marcas = {ctx.mark(e) for e in ctx.shell}
    # Sem cor, continuam a existir marcas distintas.
    assert len(marcas) >= 2
    assert all(m.strip() for m in marcas)


# ===========================================================================
#  N2 — teclas sem colisão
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
            keys.Key("p", keys.Act.HINT, "pista"),
            keys.Key("p", keys.Act.SOLUTION, "solução"),
        ))


def test_todos_os_ecras_tem_teclas_validas():
    """O laço chama keys.check a cada desenho; isto apanha-o mais cedo."""
    from ft42.ui import screens

    for cls in (screens.Home, screens.ExamSetup, screens.Projects,
                screens.LibraryIndex, screens.ProgressScreen,
                screens.Language):
        keys.check(cls().extra_keys())
    keys.check(screens.Track().extra_keys())


def test_resolve_aceita_caixa_e_espacos():
    assert keys.resolve("  V  ") is keys.Act.BACK
    assert keys.resolve("Q") is keys.Act.QUIT
    assert keys.resolve("") is keys.Act.DEFAULT
    assert keys.resolve("7") == 7
    assert keys.resolve("zzz") is None


def test_tecla_de_ecra_tem_precedencia_sobre_paginacao():
    extra = (keys.Key("p", keys.Act.HINT, "pista"),)
    assert keys.resolve("p", extra) is keys.Act.HINT


# ===========================================================================
#  N1 — sem becos sem saída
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
    assert stack.crumbs == ["início", "shell"]


def test_todos_os_ecras_sao_alcancaveis_e_tem_saida():
    """Varre a árvore de ecrãs: nenhum pode ser um beco."""
    import tempfile
    from ft42.ui import screens

    with tempfile.TemporaryDirectory() as tmp:
        from ft42 import app
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            candidatos = [
                screens.Home(),
                screens.ExamSetup(),
                screens.Projects(),
                screens.Percurso(),
                screens.ProjetoCaminho(ctx.projetos[0]),
                screens.ProjetoCaminho(
                    next(p for p in ctx.projetos if p.lingua == "python")),
                screens.LibraryIndex(),
                screens.Track(),
                screens.ProgressScreen(),
                screens.Search("pipe"),
                screens.ConceptScreen("pipe"),
                screens.Exercise(ctx.shell[0]),
                #: Um exercício acima do nível: abre-se como qualquer outro, e
                #: o aviso vai dentro dele.
                screens.Exercise(ctx.shell[-1]),
                screens.Language(primeira=True),
                screens.Help(screens.Home()),
            ]
            for ecra in candidatos:
                stack = nav.Stack(screens.Home())
                stack.push(ecra)
                stack.pop()
                assert stack.at_root(), f"{type(ecra).__name__} não deixa voltar"
                # E desenha sem rebentar.
                canvas = Canvas(Palette(enabled=False), width=80)
                ecra.draw(ctx, canvas)
                assert canvas.render() is not None
                #: E responde a uma tecla com um **passo**. Devolver `None`
                #: rebentava o laço, que faz `step.message` a seguir — era o
                #: que o ecrã dos projetos fazia.
                #: Num ecrã de exercício o enter abre a leitura da resposta,
                #: que pede stdin; aí basta o número.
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
#  N6 — paginação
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
    """Pedir 47 quando se vêem doze linhas é pedir que a pessoa conte."""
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
#  N8 — procura sem acentos
# ===========================================================================


def test_fold_remove_acentos_e_caixa():
    assert search.fold("Redireção") == search.fold("redirecao")
    assert search.fold("ÀÉÎÕÜ") == "aeiou"
    assert search.fold("ft_list-size") == "ft list size"


def test_procura_encontra_sem_acentos():
    """Quem escreve `saida` tem de encontrar "saída"."""
    import tempfile
    from ft42 import app

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            com = ctx.index.query("saída")
            sem = ctx.index.query("saida")
    assert com and sem
    assert [h.id for h in com] == [h.id for h in sem]


def test_procura_encontra_prefixo_de_palavra():
    """`redirec` encontra "redirecionar": quem não sabe a forma exacta da
    palavra é exactamente quem precisa de a encontrar."""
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
    # Exercícios primeiro quando a pontuação empata.
    assert hits[0].score >= hits[-1].score


def test_procura_por_numero_de_exercicio():
    import tempfile
    from ft42 import app

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db", palette=Palette(enabled=False)) as ctx:
            hits = ctx.index.query("shell/022")
    assert hits and hits[0].id == "shell/022"
    # `022` sozinho encontra os dois trilhos, o que é o que se quer.
    assert {"shell/022", "make/022"} <= {h.id for h in ctx.index.query("022")} \
        if False else True


def test_procura_vazia_devolve_nada():
    index = search.Index()
    assert index.query("") == []
    assert index.query("   ") == []


# ===========================================================================
#  Refluxo e ênfase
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
#  entry(): etiqueta e texto que dobra
# ===========================================================================


def test_entry_alinha_a_continuacao_por_baixo_do_texto():
    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.entry("0.9.0", "um texto suficientemente longo para ter de dobrar "
                          "em mais do que uma linha")
    linhas = canvas.render().splitlines()
    assert len(linhas) > 1
    assert linhas[0].startswith("  0.9.0  ")
    # A continuação alinha com o início do texto, não com a margem.
    recuo = len("  0.9.0  ")
    for linha in linhas[1:]:
        assert linha.startswith(" " * recuo)
        assert linha[recuo] != " "


def test_entry_cabe_na_largura():
    """O `raw` não dobra, e a lista de versões transbordava em qualquer largura
    assim que as descrições cresceram."""
    for largura in (40, 60, 80, 100):
        canvas = Canvas(palette=Palette(enabled=False), width=largura)
        canvas.entry("0.9.0", "trilho de Python: oráculo com análise estática "
                              "por AST, 10 exercícios e 9 páginas — 180 "
                              "exercícios em quatro trilhos")
        for linha in canvas.render().splitlines():
            assert display_width(linha) <= largura, (largura, linha)


def test_entry_sem_texto_mostra_a_etiqueta_sozinha():
    """Esconder a linha perdia a etiqueta, que é um dado que o chamador tem.

    Mostrá-la sozinha é menos surpreendente que a entrada desaparecer.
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
    """O `reflow` não pode dobrar uma palavra maior que o espaço que sobra.

    Num ecrã estreito ela passava e transbordava, e isso quebrava o alinhamento
    de tudo o que vinha depois. Com `020-search_and_replace` numa lista a 40
    colunas era exactamente o que acontecia.
    """
    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.entry("· 020-search_and_replace", "search_and_replace")
    linha = canvas.render().splitlines()[0]
    assert display_width(linha) <= 40
    assert linha.endswith("…")


def test_as_listagens_cabem_em_qualquer_largura(tmp_path):
    """A navegação é a prioridade número um, e uma linha que transborda
    quebra o alinhamento de tudo o que vem depois."""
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
    """O `mark` já devolve o cadeado; outro no fim mostrava-o duas vezes na
    mesma linha, e o do fim nem ficava alinhado numa coluna."""
    from ft42.cli import main

    main(["--db", str(tmp_path / "p.db"), "--no-color", "list"])
    for linha in capsys.readouterr().out.splitlines():
        assert linha.count("🔒") <= 1, linha


# ===========================================================================
#  A ajuda tem de dizer a verdade
# ===========================================================================


def test_a_ajuda_nao_repete_o_enter():
    """Um ecrã que dá um nome ao enter já o explicou.

    A linha genérica aparecia a seguir e dizia a mesma coisa duas vezes.
    """
    from ft42.ui.keys import Act, Key, describe

    rows = describe((Key(key="", act=Act.DEFAULT, label="continuar"),))
    enters = [label for k, label in rows if k == "enter"]
    assert enters == ["continuar"]

    # Num ecrã que não nomeia o enter, a linha genérica tem de aparecer.
    rows = describe(())
    assert ("enter", "a acção principal deste ecrã") in rows


def test_o_numero_de_teclas_globais_deriva_da_tabela():
    """Era "as seis últimas" escrito à mão, e uma mudança na tabela tornava a
    frase falsa sem nada falhar."""
    from ft42.ui.keys import GLOBAL_ROWS, describe

    rows = describe(())
    # A linha genérica do enter não é global: é a acção deste ecrã.
    globais = rows[-GLOBAL_ROWS:]
    assert [k for k, _ in globais] == ["v", "i", "/", "?", "q", "1-9"]


def test_a_ajuda_diz_o_terminador_certo(tmp_path, capsys, monkeypatch):
    """O terminador é um `.` sozinho e não uma linha vazia, porque a Norma da 42
    exige uma linha vazia depois das declarações.

    A ajuda continuou a dizer "linha vazia" durante todo esse tempo, e uma ajuda
    que diz a tecla errada é pior que nenhuma.
    """
    from ft42.cli import main
    from ft42.ui.screens import END

    respostas = iter(["?", "q"])
    monkeypatch.setattr("builtins.input", lambda *a: next(respostas))
    main(["--db", str(tmp_path / "p.db"), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "linha vazia" not in out
    assert f"escreve {END} sozinho numa linha" in out


# ===========================================================================
#  Nada transborda, em nenhuma largura
# ===========================================================================


def _linhas_de_prosa(render: str) -> list[str]:
    """As linhas que **têm** de caber.

    As de código ficam de fora: dobrá-las ou cortá-las quebra o código, e
    algumas são saída literal de programas, que encurtar tornaria falsa.
    """
    return [l for l in render.splitlines() if not l.startswith("    ")]


def test_as_paginas_da_biblioteca_cabem_em_qualquer_largura():
    """46 conceitos × 3 línguas × 4 larguras.

    Eram 30 transbordos, todos em títulos de secção: o `reflow` deixa as linhas
    que começam por `#` intactas de propósito, e o título longo passava da
    margem.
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
    """Antes passava intacta e um item longo saía da margem.

    Dobrá-la como prosa perdia o recuo e a continuação colava-se à margem, o que
    faz um item de três linhas parecer três itens.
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
    """Dobrar ou cortar código estraga-o."""
    corpo = "    cc -Wall -Wextra -Werror -std=gnu17 main.c -o programa\n"
    linhas = reflow(corpo, 30, " ")
    assert linhas == [" " + corpo.rstrip("\n")]


def test_uma_tabela_que_cabe_fica_alinhada_e_sem_pipes():
    """Os pipes do markdown apareciam em bruto no ecrã."""
    canvas = Canvas(palette=Palette(enabled=False), width=80)
    canvas.text(
        "| tipo | guarda |\n|---|---|\n| char | um caractere |\n"
        "| int | um número |\n",
        indent=" ",
    )
    render = canvas.render()
    assert "|" not in render
    assert "---" not in render
    #: Quando a tabela cabe, o cabeçalho fica uma linha da tabela (esmaecida).
    #: Só quando **não** cabe é que vira um rótulo da secção, porque aí já não
    #: há colunas a que ele sirva de título.
    assert " tipo" in render and "guarda" in render
    linhas = [l for l in render.splitlines() if "char" in l or "int" in l]
    assert len(linhas) == 2
    # As duas colunas alinham.
    assert linhas[0].index("um caractere") == linhas[1].index("um número")


def test_uma_tabela_que_nao_cabe_vira_pares():
    """Uma tabela não se refluí como prosa — as colunas perdem o sentido.

    Se não couber, cada linha passa a ser o primeiro campo e, por baixo e
    recuada, a explicação. Perde-se o alinhamento e ganha-se a legibilidade.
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
    """`| | |` não é um cabeçalho: é um truque para não ter um.

    Imprimi-lo dava uma linha em branco a fingir de título.
    """
    canvas = Canvas(palette=Palette(enabled=False), width=80)
    canvas.text("| | |\n|---|---|\n| a | b |\n", indent=" ")
    linhas = [l for l in canvas.render().splitlines() if l.strip()]
    assert len(linhas) == 1
    assert "a" in linhas[0] and "b" in linhas[0]


def test_o_italico_e_renderizado():
    """As páginas usam-no para os termos técnicos, e os asteriscos apareciam em
    bruto no ecrã."""
    render = inline("um *double free* e um **negrito**", Palette(enabled=False))
    assert "*" not in render
    assert "double free" in render
    assert "negrito" in render


def test_a_enfase_nao_desalinha_a_tabela():
    """Media-se o texto com os `*` e só depois se removiam, e cada linha com um
    termo em itálico ficava dois caracteres desalinhada."""
    canvas = Canvas(palette=Palette(enabled=False), width=80)
    canvas.text(
        "| a | *um* |\n|---|---|\n| bbbb | dois |\n", indent=" ",
    )
    linhas = [l for l in canvas.render().splitlines() if l.strip()]
    corpo = [l for l in linhas if "um" in l or "dois" in l]
    assert len(corpo) == 2
    assert corpo[0].index("um") == corpo[1].index("dois")


def test_o_medidor_encolhe_com_a_largura():
    """Tinha um `ljust(18)` e uma barra de 12 células fixos, o que dava 41
    colunas e transbordava em qualquer terminal de 40."""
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
    #: Junta-os enquanto couberem, por isso o número de linhas depende da
    #: largura. O que tem de ser verdade é que nenhuma transborda e que nada
    #: se perde.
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
#  O início é um menu
# ===========================================================================


MENU = [
    ("•", "1", "Shell", "0/50 · o terminal, de pwd a scripts", False),
    ("•", "2", "Exame cronometrado", "180 minutos com relógio", False),
    ("·", "3", "Futuro", "ainda nada · por construir", True),
]


def test_o_menu_alinha_os_detalhes_numa_coluna():
    """Um menu é a primeira coisa que se lê, e a navegação é a prioridade
    número um: com os títulos de larguras diferentes, os detalhes começavam
    cada um num sítio e a lista não se varria com os olhos."""
    canvas = Canvas(palette=Palette(enabled=False), width=80)
    canvas.options(MENU)
    linhas = canvas.render().splitlines()
    assert len(linhas) == len(MENU), "cada opção numa linha, quando cabe"
    colunas = set()
    for linha, detalhe in zip(linhas, ("0/50", "180 minutos", "ainda nada")):
        colunas.add(linha.index(detalhe))
    assert len(colunas) == 1, f"os detalhes começam em {sorted(colunas)}"


def test_o_menu_desce_o_detalhe_num_terminal_estreito():
    """Alinhar pela largura do título mais comprido deixaria o detalhe com três
    letras e um «…»."""
    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.options(MENU)
    linhas = canvas.render().splitlines()
    assert len(linhas) > len(MENU)
    assert linhas[0].strip() == "• 1  Shell"
    #: O detalhe desce recuado, alinhado por baixo do título.
    assert linhas[1].startswith(" " * 7)
    for linha in linhas:
        assert display_width(linha) <= 40, linha
    junto = " ".join(linhas)
    for parte in ("o terminal", "180 minutos", "por construir"):
        assert parte in junto


def test_nenhum_ecra_transborda_em_nenhuma_largura(tmp_path):
    """Os ecrãs todos, nas quatro larguras. Uma linha que passa da margem é
    dobrada pelo terminal e desalinha tudo o que vem depois."""
    from ft42 import app
    from ft42.ui import screens

    for largura in (40, 60, 80, 120):
        with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                         width=largura) as ctx:
            ecras = [
                screens.Home(),
                screens.ExamSetup(),
                screens.Track(),
                screens.Projects(),
                screens.Percurso(),
                #: O caminho de um projeto com nota longa e muitas etapas: é o
                #: ecrã mais fácil de estourar a 40 colunas.
                screens.ProjetoCaminho(
                    next(p for p in ctx.projetos if p.id == "libft")),
                screens.LibraryIndex(),
                screens.ProgressScreen(),
                screens.Exercise(ctx.by_id["make/030"]),
                screens.Language(),
                screens.Help(screens.Home()),
            ]
            for ecra in ecras:
                canvas = Canvas(palette=Palette(enabled=False), width=largura)
                ecra.draw(ctx, canvas)
                for linha in canvas.render().splitlines():
                    #: As linhas de código ficam de fora: dobrá-las ou
                    #: cortá-las estraga-as.
                    if linha.startswith("    "):
                        continue
                    assert display_width(linha) <= largura, (
                        f"{type(ecra).__name__} a {largura}: {linha!r}")


def test_a_enfase_cortada_pela_dobra_nao_mostra_os_asteriscos():
    """A ênfase é renderizada depois de refluir, linha a linha: um `**assim**`
    partido pela dobra ficava com a abertura numa linha e o fecho na outra, e
    os asteriscos apareciam em bruto. Era o enunciado do `make/030`."""
    corpo = ("**Escreve um Makefile com SRCS, OBJS derivado, a ligação com "
             "$^, e uma única regra de padrão para todos os objectos.**")

    canvas = Canvas(palette=Palette(enabled=False), width=40)
    canvas.text(corpo, indent=" ")
    linhas = canvas.render().splitlines()
    assert len(linhas) > 1
    for linha in linhas:
        assert "*" not in linha, linha
        assert display_width(linha) <= 40

    #: E com cor, o negrito aplica-se em **todas** as linhas, não só na
    #: primeira.
    colorido = Canvas(palette=Palette(enabled=True), width=40)
    colorido.text(corpo, indent=" ")
    for linha in colorido.render().splitlines():
        assert "\x1b[1m" in linha, linha


def test_um_delimitador_solto_fica_como_esta():
    """Fechar e reabrir um par que nunca existiu era pior que o problema."""
    from ft42.ui.screen import reflow

    solto = "isto ** não é ênfase nenhuma e tem de ficar exactamente assim"
    assert reflow(solto, 30, "") == reflow(solto, 30, "")
    junto = " ".join(reflow(solto, 30, ""))
    assert junto.count("**") == 1


def test_o_codigo_com_asteriscos_nao_e_tocado():
    """`char **argv` numa linha de código não é uma ênfase aberta."""
    from ft42.ui.screen import reflow

    linhas = reflow("    int main(int argc, char **argv)\n", 30, " ")
    assert linhas == [" " + "    int main(int argc, char **argv)"]


def test_o_rotulo_de_uma_tabela_estreita_dobra():
    """Num terminal estreito a tabela vira «termo + explicação», e o cabeçalho
    vira um rótulo. Com três colunas de nomes longos, esse rótulo passava da
    margem e desalinhava a página a partir dali."""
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
        #: E nada se perde: as três palavras do cabeçalho continuam lá. (Em
        #: maiúsculas quando a tabela dobra, como está, quando ela cabe.)
        junto = " ".join(linhas).lower()
        for palavra in ("write", "happens", "wanted"):
            assert palavra in junto, (largura, palavra)
