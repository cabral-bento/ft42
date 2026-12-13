"""Testes da biblioteca.

O critério do plano: **qualquer exercício falhado tem uma página que o explica**,
e a pessoa não precisa de abrir o navegador. É isso que estes testes prendem.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.content import load_curriculum  # noqa: E402
from ft42.core.library import (  # noqa: E402
    LANGS,
    Library,
    LibraryError,
    parse,
)
from ft42.core.makepack import load_make_pack  # noqa: E402
from ft42.core.cpack import load_c_pack  # noqa: E402
from ft42.core.pyex import load_py_pack  # noqa: E402
from ft42.core.shellpack import load_shell_pack  # noqa: E402
from ft42.ui.screen import Palette  # noqa: E402


@pytest.fixture(scope="module")
def library() -> Library:
    return Library.load()


@pytest.fixture(scope="module")
def pulled() -> set[str]:
    """Os conceitos que os exercícios referenciam, com os pré-requisitos."""
    curriculum = load_curriculum()
    wanted: set[str] = set()
    for exercise in (*load_shell_pack(), *load_make_pack(),
                     *load_c_pack(), *load_py_pack()):
        wanted |= set(exercise.teaches) | set(exercise.requires)

    closure = set(wanted)
    stack = list(wanted)
    while stack:
        current = stack.pop()
        for required in curriculum.concepts[current].requires:
            if required not in closure:
                closure.add(required)
                stack.append(required)
    return closure


# ===========================================================================
#  O critério do plano
# ===========================================================================


def test_toda_a_pagina_puxada_existe(library, pulled):
    falta = library.missing(sorted(pulled), "pt")
    assert falta == [], f"sem página em português: {falta}"


def test_nao_ha_paginas_que_ninguem_puxa(library, pulled):
    """Escrever teoria que nenhum exercício referencia é como uma biblioteca
    nunca fica pronta."""
    extra = [c for c in library.concepts if c not in pulled]
    assert extra == [], f"páginas sem exercício que as puxe: {extra}"


def test_cada_exercicio_tem_uma_pagina_para_oferecer(tmp_path):
    """A tecla `b` tem de ter sempre para onde ir."""
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        sem = [e.id for e in ctx.exercises if ctx.page_concept(e) is None]
    assert sem == [], f"exercícios sem página associada: {sem}"


def test_paginas_cobrem_tudo_o_que_e_puxado(library, pulled):
    """O número cresce com os packs novos; o que tem de ser exacto é a
    correspondência com o que os exercícios puxam."""
    assert len(library.for_lang("pt")) == len(pulled)


# ===========================================================================
#  As páginas estão bem formadas
# ===========================================================================


def test_todas_tem_titulo_secoes_e_substancia(library):
    for page in library.for_lang("pt"):
        assert page.title and not page.title.startswith("#"), page.concept
        assert len(page.sections) >= 3, \
            f"{page.concept}: só {len(page.sections)} secções"
        assert page.words >= 250, \
            f"{page.concept}: {page.words} palavras, é curto para ensinar"


def test_titulos_nao_repetem(library):
    titulos = [p.title for p in library.for_lang("pt")]
    assert len(set(titulos)) == len(titulos)


def test_os_conceitos_existem_no_curriculo(library):
    curriculum = load_curriculum()
    orfas = [c for c in library.concepts if c not in curriculum.concepts]
    assert orfas == [], f"páginas de conceitos inexistentes: {orfas}"


def test_sem_problemas_de_paridade(library):
    assert library.parity_problems() == []


# ===========================================================================
#  Línguas e recuo
# ===========================================================================


def test_recuo_para_portugues(tmp_path):
    """Uma tradução em falta mostra a portuguesa, não um ecrã vazio.

    As 43 páginas estão traduzidas nas três línguas, por isso este teste
    constrói uma biblioteca com um buraco: o mecanismo tem de continuar a
    funcionar para a próxima língua que se acrescente.
    """
    (tmp_path / "x.pt.md").write_text("# T\n\n## S\n\ncorpo\n")
    (tmp_path / "x.en.md").write_text("# T\n\n## S\n\nbody\n")
    biblioteca = Library.load(tmp_path)

    page = biblioteca.get("x", "fr")
    assert page is not None
    assert page.lang == "pt"
    assert not biblioteca.is_translated("x", "fr")

    assert biblioteca.get("x", "en").lang == "en"
    assert biblioteca.is_translated("x", "en")


def test_lingua_pedida_tem_precedencia(library):
    page = library.get("pipe", "pt")
    assert page is not None and page.lang == "pt"


def test_conceito_sem_pagina_devolve_nada(library):
    assert library.get("telepatia") is None
    assert not library.has("telepatia")


def test_cobertura_por_lingua(library, pulled):
    cobertura = library.coverage(sorted(pulled))
    assert set(cobertura) == set(LANGS)
    # As três línguas estão completas: tudo o que é puxado tem página.
    for lang in LANGS:
        feitas, puxadas = cobertura[lang]
        assert feitas == puxadas, f"{lang}: {feitas}/{puxadas}"


def test_lingua_guardada_e_relida(tmp_path, monkeypatch):
    from ft42 import app

    monkeypatch.setattr(app, "CONFIG", tmp_path / "lang")
    assert app.saved_lang() == "en", "sem escolha, a interface é em inglês"
    app.save_lang("fr")
    assert app.saved_lang() == "fr"


def test_lingua_invalida_e_recusada(tmp_path, monkeypatch):
    from ft42 import app

    monkeypatch.setattr(app, "CONFIG", tmp_path / "lang")
    with pytest.raises(ValueError):
        app.save_lang("de")


def test_ficheiro_de_lingua_corrompido_recua(tmp_path, monkeypatch):
    from ft42 import app

    config = tmp_path / "lang"
    config.write_text("klingon\n")
    monkeypatch.setattr(app, "CONFIG", config)
    assert app.saved_lang() == "en"


# ===========================================================================
#  Erros de conteúdo
# ===========================================================================


def test_pagina_sem_titulo():
    with pytest.raises(LibraryError, match="primeira linha"):
        parse("sem titulo\n\ncorpo", "x", "pt")


def test_pagina_sem_corpo():
    with pytest.raises(LibraryError, match="não tem corpo"):
        parse("# Titulo", "x", "pt")


def test_titulo_vazio():
    with pytest.raises(LibraryError, match="título está vazio"):
        parse("# \n\ncorpo", "x", "pt")


def test_nome_de_ficheiro_invalido(tmp_path):
    (tmp_path / "Maiuscula.pt.md").write_text("# T\n\ncorpo")
    with pytest.raises(LibraryError, match="minúsculas"):
        Library.load(tmp_path)


def test_lingua_desconhecida_no_nome(tmp_path):
    (tmp_path / "x.de.md").write_text("# T\n\ncorpo")
    with pytest.raises(LibraryError, match="desconhecida"):
        Library.load(tmp_path)


def test_paridade_apanha_seccao_perdida(tmp_path):
    (tmp_path / "x.pt.md").write_text("# T\n\n## um\na\n\n## dois\nb")
    (tmp_path / "x.en.md").write_text("# T\n\n## one\na")
    problemas = Library.load(tmp_path).parity_problems()
    assert any("x.en" in p for p in problemas)


def test_paridade_apanha_traducao_sem_original(tmp_path):
    (tmp_path / "x.en.md").write_text("# T\n\n## one\na")
    problemas = Library.load(tmp_path).parity_problems()
    assert any("falta a página portuguesa" in p for p in problemas)


def test_pasta_inexistente_devolve_biblioteca_vazia(tmp_path):
    library = Library.load(tmp_path / "nao-existe")
    assert library.pages == {}
    assert library.concepts == []


# ===========================================================================
#  As três línguas
# ===========================================================================


def test_as_tres_linguas_estao_completas(library):
    from ft42.core.library import LANGS

    #: Derivado do número de conceitos com página, e não escrito à mão: o
    #: número cresce sempre que um trilho novo puxa um conceito novo, e um 43
    #: fixo aqui obrigava a editar o teste em vez de verificar a invariante.
    total = len(library.concepts)
    assert total >= 43
    for lang in LANGS:
        paginas = [c for c in library.concepts if (c, lang) in library.pages]
        assert len(paginas) == total, f"{lang}: só {len(paginas)} de {total}"


def test_cada_pagina_tem_substancia(library):
    """Uma tradução de duas linhas passa a paridade e não ensina nada."""
    for (concept, lang), page in library.pages.items():
        palavras = len(page.body.split())
        assert palavras >= 180, f"{concept}.{lang}: só {palavras} palavras"


def test_as_traducoes_nao_sao_a_pagina_portuguesa(library):
    """Uma cópia do português passa todos os outros testes.

    O **corpo** é que tem de ser diferente. O título pode coincidir — "Arrays"
    é "Arrays" em inglês, "Makefile" é "Makefile" em todas as línguas — e exigir
    que fosse diferente só obrigava a traduções piores.
    """
    from ft42.core.library import LANGS

    iguais = 0
    for concept in library.concepts:
        pt = library.pages.get((concept, "pt"))
        for lang in LANGS[1:]:
            outra = library.pages.get((concept, lang))
            if pt is None or outra is None:
                continue
            assert outra.body != pt.body, f"{concept}.{lang} é uma cópia"
            iguais += outra.title == pt.title
    # Algumas coincidências são reais; 86 iguais seriam 86 cópias.
    assert iguais < 10, f"{iguais} títulos idênticos ao português"


def test_os_titulos_das_seccoes_sao_traduzidos(library):
    """Se os títulos forem iguais aos portugueses, não houve tradução."""
    from ft42.core.library import LANGS

    for concept in library.concepts:
        pt = library.pages.get((concept, "pt"))
        for lang in LANGS[1:]:
            outra = library.pages.get((concept, lang))
            if pt is None or outra is None:
                continue
            #: `a.title == b.title` comparava dois **métodos** de `str` —
            #: `str.title` existe — e dois métodos nunca são iguais, por isso
            #: a contagem era sempre zero e o teste passava sem testar nada.
            iguais = sum(
                1 for a, b in zip(pt.sections, outra.sections) if a == b
            )
            # Alguns títulos são nomes de comandos (`cat`, `## clean`) e são
            # iguais de propósito. Mais de metade iguais é que é suspeito.
            assert iguais <= len(pt.sections) // 2, \
                f"{concept}.{lang}: {iguais}/{len(pt.sections)} títulos iguais"


def test_os_exemplos_de_codigo_sobrevivem_a_traducao(library):
    """O código não se traduz, e as páginas que o têm têm de o manter."""
    from ft42.core.library import LANGS

    marcadores = {
        "makefile": ".PHONY",
        "ponteiro": "NULL",
        "malloc": "free(",
        "write": "write(1,",
        "biblioteca-estatica": "ar rcs",
        "make-automaticas": "$@",
        "string": "'\\0'",
    }
    for concept, marcador in marcadores.items():
        for lang in LANGS:
            page = library.pages.get((concept, lang))
            if page is None:
                continue
            assert marcador in page.body, \
                f"{concept}.{lang}: perdeu {marcador!r} na tradução"


# ===========================================================================
#  O formato de man (docs/CONTEUDO.md)
# ===========================================================================

#: As secções de uma página em formato man, por língua e por ordem. Um man é a
#: melhor forma já inventada de responder «o que é isto e como se usa» — e a
#: pior de ensinar. Aproveita-se a estrutura (saber sempre onde está a
#: resposta) e corrige-se o resto.
MAN = {
    "pt": ("o que é", "como se escreve", "como funciona", "exemplos",
           "erros comuns", "ver também"),
    "en": ("what it is", "how you write it", "how it works", "examples",
           "common mistakes", "see also"),
    "fr": ("ce que c'est", "comment on l'écrit", "comment ça marche",
           "exemples", "erreurs fréquentes", "voir aussi"),
}


def _em_man(page) -> bool:
    return page.sections == MAN[page.lang]


def test_uma_pagina_em_formato_man_tem_as_secoes_todas(library):
    """Meio formato é pior que nenhum: quem aprende a procurar a secção «erros
    comuns» tem de a encontrar em todas as páginas que prometem o formato."""
    for (concept, lang), page in library.pages.items():
        if not page.sections or page.sections[0] != MAN[lang][0]:
            continue  # página no formato antigo, ainda por converter
        assert page.sections == MAN[lang], (
            f"{concept}.{lang}: {list(page.sections)}"
        )


def test_o_formato_man_vale_para_as_tres_linguas(library):
    """Uma página em man em português e em prosa livre em francês daria duas
    bibliotecas diferentes."""
    for concept in library.concepts:
        pt = library.pages.get((concept, "pt"))
        if pt is None or not _em_man(pt):
            continue
        for lang in ("en", "fr"):
            outra = library.pages.get((concept, lang))
            assert outra is not None, f"{concept}.{lang} não existe"
            assert _em_man(outra), (
                f"{concept}.{lang} não está em formato man: "
                f"{list(outra.sections)}"
            )


def test_o_formato_man_nao_anda_para_tras(library):
    """Um chão, não um alvo: o retrofit das 138 páginas antigas é o último
    passo do plano, e este número sobe com cada lote."""
    em_man = sum(1 for page in library.pages.values() if _em_man(page))
    assert em_man >= 3, f"só {em_man} páginas em formato man"
