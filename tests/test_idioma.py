"""A língua escolhida vale para a interface, não só para a biblioteca.

A escolha era uma meia-escolha: a biblioteca vinha em três línguas e os menus,
as teclas e as mensagens vinham em português. Estes testes prendem as duas
coisas que mantêm isso corrigido — o catálogo completo nas três línguas, e os
ecrãs sem palavras portuguesas quando a língua é outra.
"""

from __future__ import annotations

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
    t,
    talvez,
)
from ft42.ui import keys, screens  # noqa: E402
from ft42.ui.screen import Canvas, Palette  # noqa: E402
from ft42.ui.tema import NOMES, SIMPLES, TEMAS, carrega  # noqa: E402


# ===========================================================================
#  O catálogo
# ===========================================================================


def test_tres_linguas_em_todas_as_chaves():
    """Uma chave nova sem tradução não passa. É o que impede isto de apodrecer."""
    incompletas = [
        chave for chave, valores in TEXTOS.items()
        if len(valores) != len(IDIOMAS)
    ]
    assert incompletas == []


def test_nenhuma_traducao_vazia():
    """Excepto o aviso que só existe para quem não lê português."""
    vazias = [
        f"{chave}[{IDIOMAS[i]}]"
        for chave, valores in TEXTOS.items()
        for i, valor in enumerate(valores)
        if not valor.strip() and chave != "aviso.so_portugues"
    ]
    assert vazias == []


def test_as_chaves_com_parametros_tem_os_mesmos_nos_tres():
    """`{minutos}` em português e `{minutes}` em inglês rebentava ao formatar."""
    import re

    for chave, valores in TEXTOS.items():
        conjuntos = [set(re.findall(r"\{(\w+)\}", v)) for v in valores if v]
        assert len(set(map(frozenset, conjuntos))) == 1, chave


def test_uma_chave_que_nao_existe_levanta():
    """Mostrar `menu.titulo` a alguém é pior do que falhar um teste."""
    with pytest.raises(IdiomaError):
        t("nao.existe")


def test_lingua_desconhecida_cai_no_ingles():
    """O inglês é a língua de omissão da interface."""
    assert t("tecla.sair", "xx") == t("tecla.sair", "en") == "quit"
    assert t("tecla.sair") == "quit"


def test_talvez_deixa_passar_o_que_nao_e_chave():
    assert talvez("tecla.sair", "en") == "quit"
    assert talvez("uma frase qualquer", "en") == "uma frase qualquer"


def test_campo_traduzido_diz_quando_nao_esta_traduzido():
    dados = {"statement": "em português", "statement_en": "in English"}
    assert campo_traduzido(dados, "statement", "en") == ("in English", True)
    assert campo_traduzido(dados, "statement", "fr") == ("em português", False)
    assert campo_traduzido(dados, "statement", "pt") == ("em português", True)


# ===========================================================================
#  Os ecrãs
# ===========================================================================


PALAVRAS_PORTUGUESAS = (
    "o que queres fazer", "voltar", "início", "procurar", "ajuda", "sair",
    "exercícios resolvidos", "conceitos dominados", "página", "avaliável",
    "escolhe o aspecto", "continuar onde ficaste",
)


@pytest.fixture
def contextos(tmp_path):
    """Um contexto por língua, com o mesmo progresso."""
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
    canvas = Canvas(palette=Palette(enabled=False), width=80, tema=ctx.tema)
    canvas.header(ctx.status(), [ctx.etiqueta(ecra.crumb)])
    ecra.draw(ctx, canvas)
    canvas.keybar(keys.bar(ecra.extra_keys(), False, ctx.etiqueta))
    return canvas.render()


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_o_inicio_nao_tem_portugues(contextos, lang):
    saida = _desenha(contextos[lang], screens.Home()).lower()
    encontradas = [p for p in PALAVRAS_PORTUGUESAS if p in saida]
    assert encontradas == [], encontradas


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_o_percurso_nao_tem_portugues(contextos, lang):
    saida = _desenha(contextos[lang], screens.Percurso()).lower()
    #: Os nomes dos projetos ficam como são — `Push_swap` não se traduz.
    for palavra in ("o que queres fazer", "avaliável", "exercícios"):
        assert palavra not in saida, palavra


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_o_aspecto_nao_tem_portugues(contextos, lang):
    saida = _desenha(contextos[lang], screens.Aspecto()).lower()
    assert "escolhe o aspecto" not in saida


def test_o_estado_muda_de_lingua(contextos):
    assert "nível" in contextos["pt"].status()
    assert "level" in contextos["en"].status()
    assert "niveau" in contextos["fr"].status()


def test_a_barra_de_teclas_muda_de_lingua(contextos):
    for lang, esperado in (("pt", "voltar"), ("en", "back"), ("fr", "retour")):
        barra = keys.bar((), False, contextos[lang].etiqueta)
        assert ("v", esperado) in barra


def test_as_teclas_dos_ecras_sao_chaves_do_catalogo():
    """Uma etiqueta escrita à mão aparece em português em qualquer língua.

    Este teste é a rede: quem acrescentar uma tecla nova com uma palavra em
    vez de uma chave falha aqui, e não num ecrã em inglês a dizer «dica».
    """
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        with app.Context(Path(tmp) / "p.db",
                         palette=Palette(enabled=False)) as ctx:
            candidatos = [
                screens.Home(), screens.Percurso(), screens.Aspecto(),
                screens.ProjetoCaminho(ctx.projetos[0]),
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
#  O aspecto
# ===========================================================================


def test_os_dois_temas_existem():
    assert set(TEMAS) == set(NOMES)
    assert carrega("nao-existe") is SIMPLES


def test_o_logotipo_cabe_a_quarenta_colunas():
    from ft42.ui.screen import display_width

    for linha in TEMAS["nerd"].logo:
        assert display_width(linha) <= 38, linha


def test_o_logotipo_nao_se_desenha_num_terminal_estreito():
    canvas = Canvas(palette=Palette(enabled=False), width=10,
                    tema=TEMAS["nerd"])
    canvas.logo()
    assert canvas.lines == [], "um logótipo cortado é pior do que nenhum"


def test_o_tema_muda_as_reguas_e_as_marcas():
    simples, nerd = TEMAS["simples"], TEMAS["nerd"]
    assert simples.regua != nerd.regua
    assert simples.seta != nerd.seta
    assert simples.marca_tentado != nerd.marca_tentado
    assert not simples.tem_logo and nerd.tem_logo


def test_o_tema_nerd_nao_usa_glifos_de_nerd_font():
    """Os glifos das Nerd Fonts estão na Zona de Uso Privado do Unicode.

    Sem a fonte instalada aparecem caixas vazias, e um ecrã de caixas é pior
    do que um ecrã sóbrio. Tudo o que o tema desenha tem de ser Unicode normal.
    """
    nerd = TEMAS["nerd"]
    desenhado = "".join(nerd.logo) + "".join(nerd.icones.values()) + (
        nerd.regua + nerd.regua_fina + nerd.seta + nerd.marca_feito
        + nerd.marca_tentado + nerd.marca_acima + nerd.marca_por_fazer
    )
    privados = [c for c in desenhado if 0xE000 <= ord(c) <= 0xF8FF
                or 0xF0000 <= ord(c) <= 0xFFFFD]
    assert privados == [], privados


def test_os_icones_tem_todos_a_mesma_largura():
    """Larguras diferentes desalinhavam a coluna dos números."""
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
