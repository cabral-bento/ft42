"""Tests for the library.

The plan's criterion: **any failed exercise has a page that explains it**, and
the person does not need to open a browser. That is what these tests pin down.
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
from ft42.core.percurso import load_projetos  # noqa: E402
from ft42.core.cpack import load_c_pack  # noqa: E402
from ft42.core.pyex import load_py_pack  # noqa: E402
from ft42.core.shellpack import load_shell_pack  # noqa: E402
from ft42.ui.screen import Palette  # noqa: E402


@pytest.fixture(scope="module")
def library() -> Library:
    return Library.load()


#: No exercise teaches it, so none may require it: it is read on the path of a
#: project (The Codex).
SO_DE_UM_PROJETO = {"python-ambiente"}


@pytest.fixture(scope="module")
def pulled() -> set[str]:
    """The concepts the exercises reference, with the prerequisites."""
    curriculum = load_curriculum()
    wanted = SO_DE_UM_PROJETO & {c for p in load_projetos()
                                 for c in p.conceitos}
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


#: Taught by exercises of ranks 02 to 06, and still without a page. They came in
#: when those exercises stopped saying they teach the basics. This list can only
#: shrink: the test fails for a new one, and for one that got its page.
SEM_PAGINA_AINDA = {
    "bases-numericas", "exec", "multiplexing", "ordenacao", "pipe-sistema",
    "processo", "sinal", "socket", "wait"}


# ===========================================================================
#  The plan's criterion
# ===========================================================================


def test_toda_a_pagina_puxada_existe(library, pulled):
    falta = library.missing(sorted(pulled), "pt")
    assert set(falta) == SEM_PAGINA_AINDA, \
        f"sem página em português: {falta}"


def test_nao_ha_paginas_que_ninguem_puxa(library, pulled):
    """Writing theory that no exercise references is how a library never gets
    finished."""
    extra = [c for c in library.concepts if c not in pulled]
    assert extra == [], f"páginas sem exercício que as puxe: {extra}"


def test_cada_exercicio_tem_uma_pagina_para_oferecer(tmp_path):
    """The `b` key always has to have somewhere to go."""
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        sem = [e.id for e in ctx.exercises if ctx.page_concept(e) is None]
    assert sem == [], f"exercícios sem página associada: {sem}"


def test_paginas_cobrem_tudo_o_que_e_puxado(library, pulled):
    """The number grows with the new packs; what has to be exact is the match
    with what the exercises pull."""
    assert len(library.for_lang("pt")) == len(pulled - SEM_PAGINA_AINDA)


# ===========================================================================
#  The pages are well formed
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
#  Languages and fallback
# ===========================================================================


def test_recuo_para_portugues(tmp_path):
    """A missing translation shows the Portuguese one, not an empty screen.

    The 43 pages are translated into the three languages, so this test builds a
    library with a hole: the mechanism has to keep working for the next
    language that is added.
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
    cobertura = library.coverage(sorted(pulled - SEM_PAGINA_AINDA))
    assert set(cobertura) == set(LANGS)
    # The three languages are complete: everything pulled has a page.
    for lang in LANGS:
        feitas, puxadas = cobertura[lang]
        assert feitas == puxadas, f"{lang}: {feitas}/{puxadas}"


def test_lingua_guardada_e_relida(tmp_path, monkeypatch):
    from ft42 import contexto

    monkeypatch.setattr(contexto, "CONFIG", tmp_path / "lang")
    assert contexto.saved_lang() == "en", "sem escolha, a interface é em inglês"
    contexto.save_lang("fr")
    assert contexto.saved_lang() == "fr"


def test_lingua_invalida_e_recusada(tmp_path, monkeypatch):
    from ft42 import contexto

    monkeypatch.setattr(contexto, "CONFIG", tmp_path / "lang")
    with pytest.raises(ValueError):
        contexto.save_lang("de")


def test_ficheiro_de_lingua_corrompido_recua(tmp_path, monkeypatch):
    from ft42 import contexto

    config = tmp_path / "lang"
    config.write_text("klingon\n")
    monkeypatch.setattr(contexto, "CONFIG", config)
    assert contexto.saved_lang() == "en"


# ===========================================================================
#  Content errors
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
#  The three languages
# ===========================================================================


def test_as_tres_linguas_estao_completas(library):
    from ft42.core.library import LANGS

    #: Derived from the number of concepts with a page, and not hand-written:
    #: the number grows whenever a new track pulls a new concept, and a fixed 43
    #: here forced editing the test instead of checking the invariant.
    total = len(library.concepts)
    assert total >= 43
    for lang in LANGS:
        paginas = [c for c in library.concepts if (c, lang) in library.pages]
        assert len(paginas) == total, f"{lang}: só {len(paginas)} de {total}"


def test_cada_pagina_tem_substancia(library):
    """A two-line translation passes the parity check and teaches nothing."""
    for (concept, lang), page in library.pages.items():
        palavras = len(page.body.split())
        assert palavras >= 180, f"{concept}.{lang}: só {palavras} palavras"


def test_as_traducoes_nao_sao_a_pagina_portuguesa(library):
    """A copy of the Portuguese one passes all the other tests.

    It is the **body** that has to be different. The title may coincide —
    "Arrays" is "Arrays" in English, "Makefile" is "Makefile" in every language
    — and requiring it to be different only forced worse translations.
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
    # Some coincidences are real; 86 identical ones would be 86 copies.
    assert iguais < 10, f"{iguais} títulos idênticos ao português"


def test_os_titulos_das_seccoes_sao_traduzidos(library):
    """If the titles are the same as the Portuguese ones, there was no translation."""
    from ft42.core.library import LANGS

    for concept in library.concepts:
        pt = library.pages.get((concept, "pt"))
        for lang in LANGS[1:]:
            outra = library.pages.get((concept, lang))
            if pt is None or outra is None:
                continue
            #: `a.title == b.title` compared two **methods** of `str` —
            #: `str.title` exists — and two methods are never equal, so the
            #: count was always zero and the test passed without testing anything.
            iguais = sum(
                1 for a, b in zip(pt.sections, outra.sections) if a == b
            )
            # Some titles are command names (`cat`, `## clean`) and are equal
            # on purpose. More than half equal is what is suspicious.
            assert iguais <= len(pt.sections) // 2, \
                f"{concept}.{lang}: {iguais}/{len(pt.sections)} títulos iguais"


def test_os_exemplos_de_codigo_sobrevivem_a_traducao(library):
    """Code is not translated, and the pages that have it have to keep it."""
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


def test_o_codigo_aparece_como_foi_escrito(library, tmp_path):
    """In every page and every exercise: it is there to be copied."""
    from ft42 import app
    from ft42.core.library import LANGS
    from ft42.ui.screen import Canvas, Palette

    textos = {page.body for page in library.pages.values()}
    for lang in LANGS:
        with app.Context(tmp_path / f"{lang}.db", lang=lang) as ctx:
            for e in ctx.exercises:
                textos |= {e.statement, e.explanation}
    com_codigo = 0
    for texto in textos:
        codigo = [l for l in texto.split("\n") if l.startswith("    ")]
        if not codigo:
            continue
        com_codigo += 1
        canvas = Canvas(palette=Palette(enabled=False), width=80)
        canvas.text(texto)
        assert not {" " + l for l in codigo} - set(canvas.lines)
    assert com_codigo > 500


# ===========================================================================
#  The man format (docs/CONTENT.md)
# ===========================================================================

#: The sections of a man-format page, by language and in order. A man page is
#: the best way yet invented to answer «what is this and how do you use it» —
#: and the worst for teaching. The structure is kept (always knowing where the
#: answer is) and the rest is fixed.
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
    """Half the format is worse than none: whoever learns to look for the
    «common mistakes» section has to find it on every page that promises the format."""
    for (concept, lang), page in library.pages.items():
        if not page.sections or page.sections[0] != MAN[lang][0]:
            continue  # page in the old format, not yet converted
        assert page.sections == MAN[lang], (
            f"{concept}.{lang}: {list(page.sections)}"
        )


def test_o_formato_man_vale_para_as_tres_linguas(library):
    """A page in man format in Portuguese and free prose in French would give
    two different libraries."""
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
    """A floor, not a target: retrofitting the 138 old pages is the last step
    of the plan, and this number rises with each batch."""
    em_man = sum(1 for page in library.pages.values() if _em_man(page))
    assert em_man >= 3, f"só {em_man} páginas em formato man"
