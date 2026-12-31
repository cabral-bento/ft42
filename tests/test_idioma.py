"""The chosen language applies to the interface, not only to the library.

The choice was a half-choice: the library came in three languages and the
menus, keys and messages came in Portuguese. These tests pin down the two
things that keep that fixed — the full catalogue in the three languages, and
the screens with no Portuguese words when the language is another.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42 import app  # noqa: E402
from ft42.core.idioma import (  # noqa: E402
    IDIOMAS,
    TEXTOS,
    IdiomaError,
    campo_traduzido,
    define,
    plural,
    t,
    talvez,
)
from ft42.ui import caminho, definicoes, keys, screens  # noqa: E402
from ft42.ui.screen import Canvas, Faixa, Palette  # noqa: E402
from terminal24 import quadro  # noqa: E402
from ft42.ui.tema import NOMES, SIMPLES, TEMAS, carrega  # noqa: E402


# ===========================================================================
#  The catalogue
# ===========================================================================


def test_tres_linguas_em_todas_as_chaves():
    """A new key with no translation does not pass. It is what stops this from rotting."""
    incompletas = [
        chave for chave, valores in TEXTOS.items()
        if len(valores) != len(IDIOMAS)
    ]
    assert incompletas == []


def test_nenhuma_traducao_vazia():
    """Except the warning that exists only for those who do not read Portuguese."""
    vazias = [
        f"{chave}[{IDIOMAS[i]}]"
        for chave, valores in TEXTOS.items()
        for i, valor in enumerate(valores)
        if not valor.strip() and chave != "aviso.so_portugues"
    ]
    assert vazias == []


def test_as_chaves_com_parametros_tem_os_mesmos_nos_tres():
    """`{minutos}` in Portuguese and `{minutes}` in English crashed when formatting."""
    import re

    for chave, valores in TEXTOS.items():
        conjuntos = [set(re.findall(r"\{(\w+)\}", v)) for v in valores if v]
        assert len(set(map(frozenset, conjuntos))) == 1, chave


def test_uma_chave_que_nao_existe_levanta():
    """Showing someone `menu.titulo` is worse than failing a test."""
    with pytest.raises(IdiomaError):
        t("nao.existe")


def test_lingua_desconhecida_cai_no_ingles():
    """English is the interface's default language."""
    assert t("tecla.sair", "xx") == t("tecla.sair", "en") == "quit"
    assert t("tecla.sair") == "quit"


def test_talvez_deixa_passar_o_que_nao_e_chave():
    assert talvez("tecla.sair", "en") == "quit"
    assert talvez("uma frase qualquer", "en") == "uma frase qualquer"


def test_plural_escolhe_singular_e_plural():
    """`1 attempt(s)` reads badly; 0, 1 and 2 read well in the three languages.

    French keeps the singular for zero, Portuguese and English do not.
    """
    assert plural(0, "tentativa", "tentativas", "pt") == "tentativas"
    assert plural(1, "tentativa", "tentativas", "pt") == "tentativa"
    assert plural(2, "tentativa", "tentativas", "pt") == "tentativas"
    assert plural(0, "attempt", "attempts", "en") == "attempts"
    assert plural(1, "attempt", "attempts", "en") == "attempt"
    assert plural(2, "attempt", "attempts", "en") == "attempts"
    assert plural(0, "tentative", "tentatives", "fr") == "tentative"
    assert plural(1, "tentative", "tentatives", "fr") == "tentative"
    assert plural(2, "tentative", "tentatives", "fr") == "tentatives"
    # Forms that do not pluralise by adding an `s` travel whole.
    assert plural(1, "declaração apagada", "declarações apagadas", "pt") \
        == "declaração apagada"
    assert plural(3, "declaração apagada", "declarações apagadas", "pt") \
        == "declarações apagadas"


def test_cli_nao_volta_a_escrever_s_entre_parenteses():
    """The files already converted stay converted.

    `cli.py` was the first; as each other file follows, it joins this list,
    until the whole of `src/ft42` can be required.
    """
    raiz = Path(__file__).resolve().parents[1]
    for ficheiro in ("src/ft42/cli.py",):
        arvore = ast.parse((raiz / ficheiro).read_text(encoding="utf-8"))
        #: Only what is written: `getsignal(s)` is code, and stays.
        textos = [no.value for no in ast.walk(arvore)
                  if isinstance(no, ast.Constant) and isinstance(no.value, str)]
        maus = [t for t in textos if "(s)" in t or "(ões)" in t]
        assert not maus, f"{caminho}: {maus}"


def test_campo_traduzido_diz_quando_nao_esta_traduzido():
    dados = {"statement": "em português", "statement_en": "in English"}
    assert campo_traduzido(dados, "statement", "en") == ("in English", True)
    assert campo_traduzido(dados, "statement", "fr") == ("em português", False)
    assert campo_traduzido(dados, "statement", "pt") == ("em português", True)


# ===========================================================================
#  The screens
# ===========================================================================


PALAVRAS_PORTUGUESAS = (
    "o que queres fazer", "voltar", "início", "procurar", "ajuda", "sair",
    "exercícios resolvidos", "conceitos dominados", "página", "avaliável",
    "escolhe o aspeto", "continuar onde ficaste",
)


@pytest.fixture
def contextos(tmp_path):
    """One context per language, with the same progress."""
    feitos = {}
    for lang in IDIOMAS:
        feitos[lang] = app.Context(
            tmp_path / "p.db", palette=Palette(enabled=False), width=80,
            lang=lang,
        )
    yield feitos
    for ctx in feitos.values():
        ctx.close()


def _desenha(ctx, ecra) -> str:
    canvas = quadro(ctx, ecra)
    canvas.keybar(keys.bar(ecra.extra_keys(), False, ctx.etiqueta))
    return canvas.render()


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_o_inicio_nao_tem_portugues(contextos, lang):
    saida = _desenha(contextos[lang], screens.Home()).lower()
    encontradas = [p for p in PALAVRAS_PORTUGUESAS if p in saida]
    assert encontradas == [], encontradas


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_o_percurso_nao_tem_portugues(contextos, lang):
    saida = _desenha(contextos[lang], caminho.Percurso()).lower()
    #: The project names stay as they are — `Push_swap` is not translated.
    for palavra in ("o que queres fazer", "avaliável", "exercícios"):
        assert palavra not in saida, palavra


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_o_aspecto_nao_tem_portugues(contextos, lang):
    saida = _desenha(contextos[lang], definicoes.Aspecto()).lower()
    assert "escolhe o aspeto" not in saida


def test_o_estado_muda_de_lingua(contextos):
    menu = screens.Home()
    for lang, dito in (("pt", "0 feitos"), ("en", "0 done"),
                       ("fr", "0 faits")):
        define(lang)
        assert menu.conta(contextos[lang]) == dito


def test_a_barra_de_teclas_muda_de_lingua(contextos):
    for lang, esperado in (("pt", "voltar"), ("en", "back"), ("fr", "retour")):
        barra = keys.bar((), False, contextos[lang].etiqueta)
        assert ("b", esperado) in barra


def test_as_teclas_dos_ecras_sao_chaves_do_catalogo():
    """A hand-written label appears in Portuguese in any language.

    This test is the net: whoever adds a new key with a word instead of a
    catalogue key fails here, and not on an English screen saying «dica».
    """
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db",
                         palette=Palette(enabled=False)) as ctx:
            candidatos = [
                screens.Home(), caminho.Percurso(), definicoes.Aspecto(),
                caminho.ProjetoCaminho(ctx.projetos[0]),
                screens.Track(), screens.Language(),
            ]
            for ecra in candidatos:
                for tecla in ecra.extra_keys():
                    if not tecla.label:
                        continue
                    assert tecla.label in TEXTOS, (
                        f"{type(ecra).__name__}: a etiqueta "
                        f"{tecla.label!r} não é uma chave do catálogo"
                    )


# ===========================================================================
#  The appearance
# ===========================================================================


def test_os_dois_temas_existem():
    assert set(TEMAS) == set(NOMES)
    assert carrega("nao-existe") is SIMPLES


def test_o_logotipo_cabe_a_quarenta_colunas():
    from ft42.ui.screen import display_width

    for linha in TEMAS["nerd"].logo:
        assert display_width(linha) <= 38, linha


def test_o_logotipo_nao_se_desenha_num_terminal_estreito():
    canvas = Canvas(palette=Palette(enabled=False), width=20,
                    tema=TEMAS["nerd"])
    canvas.header([], ("0 feitos",)).faixa(
        Faixa("A seguir"), logo=TEMAS["nerd"].logo)
    assert "┏" not in "".join(canvas.lines[2:]), \
        "um logótipo cortado é pior do que nenhum"


def test_o_tema_muda_as_reguas_e_as_marcas():
    simples, nerd = TEMAS["simples"], TEMAS["nerd"]
    assert simples.regua != nerd.regua
    assert simples.seta != nerd.seta
    assert simples.marca_tentado != nerd.marca_tentado
    assert nerd.logo and not simples.logo


def test_o_tema_nerd_nao_usa_glifos_de_nerd_font():
    """The Nerd Fonts glyphs are in Unicode's Private Use Area.

    Without the font installed they show as empty boxes, and a screen of boxes
    is worse than a plain screen. Everything the theme draws has to be normal Unicode.
    """
    nerd = TEMAS["nerd"]
    desenhado = "".join(nerd.logo) + "".join(nerd.icones.values()) + (
        nerd.regua + nerd.regua_fina + nerd.seta + nerd.marca_feito
        + nerd.marca_tentado + nerd.marca_por_fazer
    )
    privados = [c for c in desenhado if 0xE000 <= ord(c) <= 0xF8FF
                or 0xF0000 <= ord(c) <= 0xFFFFD]
    assert privados == [], privados


def test_os_icones_tem_todos_a_mesma_largura():
    """Different widths misaligned the numbers column."""
    from ft42.ui.screen import display_width

    larguras = {display_width(i) for i in TEMAS["nerd"].icones.values()}
    assert larguras == {2}, larguras


def test_trocar_de_tema_guarda_a_escolha(tmp_path, monkeypatch):
    from ft42.ui import tema as modulo

    monkeypatch.setattr(modulo, "CONFIG", tmp_path / "tema")
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        assert ctx.tema.nome == "simples"
        ctx.set_tema("nerd")
        assert ctx.tema.nome == "nerd"
        assert modulo.tema_guardado() == "nerd"
        ctx.set_tema("nao-existe")
        assert ctx.tema.nome == "nerd", "um nome inválido não muda nada"


@pytest.mark.parametrize("args, diz", [
    (["nada"], "commande inconnue"),
    (["--lang", "pt", "nada"], "não conheço o comando"),
    (["next"], "quelque chose s'est mal passé"),
])
def test_a_lingua_guardada_vale_nos_comandos_e_nos_erros(
        tmp_path, capsys, monkeypatch, args, diz):
    """`ft42 language` keeps it, and `--lang` wins over it."""
    from ft42 import cli

    monkeypatch.setattr(cli, "cmd_next", lambda ctx: 1 / 0)

    def corre(*args):
        try:
            cli.main(["--db", str(tmp_path / "p.db"), "--no-color", *args])
        except SystemExit:
            pass
        return "".join(capsys.readouterr())

    corre("language", "fr")
    assert diz in corre(*args)
