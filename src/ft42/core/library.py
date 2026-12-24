"""The library: one page per concept, in Portuguese, English and French.

The pages live in `packs/library/<concept>.<language>.md` and are light markdown
— the same subset the statements use, because it is what `ui/screen.py` knows how
to render.

Two decisions that shape everything:

**Only the page an exercise references is born.** The curriculum has 87 concepts,
but the 100 exercises reference 26 and, with prerequisites, 37. Those are the ones
with a page. Writing the other 50 would be writing theory nobody opens — and that
is how a library never gets done.

**Portuguese is the fallback language.** A missing translation shows the
Portuguese page with a warning, instead of an empty screen. Better a page the
person may not read in their language than no page.
"""

from __future__ import annotations

from .idioma import L

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import packsnative
from .ordem import MAX_NOME, OrdemError
from .toml import tomllib

DEFAULT_LIBRARY = Path(__file__).resolve().parents[1] / "packs" / "library"

#: Supported languages. The first is the fallback.
LANGS = ("pt", "en", "fr")

LANG_NAMES = {
    "pt": "português",
    "en": "English",
    "fr": "français",
}

_FILENAME = re.compile(r"^(?P<concept>[a-z0-9-]+)\.(?P<lang>[a-z]{2})\.md$")


#: What fits on one screen of 24x80.
MAX_ASSUNTOS = 11
MAX_PAGINAS = 10


class LibraryError(ValueError):
    """A content-definition error, not a user error."""


@dataclass(frozen=True, slots=True)
class Assunto:
    """A subject: the pages that are read together."""

    pt: str
    en: str
    fr: str
    paginas: tuple[str, ...]
    """The concepts, in the order they are read."""

    @property
    def nome(self) -> str:
        return L(self.pt, self.en, self.fr)


def le_assuntos(packs: Path) -> tuple[Assunto, ...]:
    """The subjects, in `ordem/biblioteca.toml`. None when these packs do not
    have it: the tests' do not."""
    ficheiro = packs / "ordem" / "biblioteca.toml"
    if not ficheiro.is_file():
        return ()
    try:
        dados = tomllib.loads(ficheiro.read_text(encoding="utf-8"))
        return _assuntos(dados.get("assunto", []))
    except ValueError as erro:
        raise OrdemError(f"{ficheiro.name}: {erro}") from erro


def _assuntos(dados: list[dict]) -> tuple[Assunto, ...]:
    if len(dados) > MAX_ASSUNTOS:
        raise ValueError(L(f"mais de {MAX_ASSUNTOS} assuntos",
                           f"more than {MAX_ASSUNTOS} subjects",
                           f"plus de {MAX_ASSUNTOS} sujets"))
    assuntos, onde = [], {}
    for n, dele in enumerate(dados, 1):
        nomes = [dele.get(lingua) for lingua in LANGS]
        if not all(isinstance(nome, str) and 0 < len(nome) <= MAX_NOME
                   for nome in nomes):
            raise ValueError(L(
                f"assunto {n}: pt, en e fr pedem um nome, até {MAX_NOME} "
                "letras",
                f"subject {n}: pt, en and fr need a name, {MAX_NOME} letters "
                "at most",
                f"sujet {n} : pt, en et fr demandent un nom, {MAX_NOME} "
                "lettres au plus"))
        paginas = dele.get("paginas")
        if not isinstance(paginas, list) \
                or not all(isinstance(p, str) for p in paginas) \
                or not 0 < len(paginas) <= MAX_PAGINAS:
            raise ValueError(L(
                f"assunto {n}: 'paginas' é uma lista de 1 a {MAX_PAGINAS} "
                "conceitos",
                f"subject {n}: 'paginas' is a list of 1 to {MAX_PAGINAS} "
                "concepts",
                f"sujet {n} : 'paginas' est une liste de 1 à {MAX_PAGINAS} "
                "concepts"))
        for pagina in paginas:
            if pagina in onde:
                raise ValueError(L(
                    f"'{pagina}' está nos assuntos {onde[pagina]} e {n}",
                    f"'{pagina}' is in subjects {onde[pagina]} and {n}",
                    f"'{pagina}' est dans les sujets {onde[pagina]} et {n}"))
            onde[pagina] = n
        assuntos.append(Assunto(*nomes, tuple(paginas)))
    return tuple(assuntos)


@dataclass(frozen=True, slots=True)
class Page:
    """A library page."""

    concept: str
    lang: str
    title: str
    body: str
    sections: tuple[str, ...] = ()
    """The level-2 titles, in order. Used in the parity test."""

    @property
    def id(self) -> str:
        return f"{self.concept}.{self.lang}"

    @property
    def words(self) -> int:
        return len(self.body.split())


def parse(text: str, concept: str, lang: str) -> Page:
    """Reads a page. The title is the first `#`; the sections are the `##`."""
    data = packsnative.parse_library(text, concept, lang)
    if data is not None:
        try:
            return Page(
                concept=concept,
                lang=lang,
                title=data["title"],
                body=data["body"],
                sections=tuple(data["sections"]),
            )
        except (KeyError, TypeError, ValueError):
            pass  # fall back to the Python parse, which reports the real error

    lines = text.strip().split("\n")
    if not lines or not lines[0].startswith("# "):
        raise LibraryError(
            L(f"{concept}.{lang}: a primeira linha tem de ser o título, com `# `",
                f"{concept}.{lang}: the first line must be the title, with `# `")
        )
    title = lines[0][2:].strip()
    if not title:
        raise LibraryError(L(f"{concept}.{lang}: o título está vazio",
            f"{concept}.{lang}: the title is empty"))

    body = "\n".join(lines[1:]).strip()
    if not body:
        raise LibraryError(L(f"{concept}.{lang}: a página não tem corpo",
            f"{concept}.{lang}: the page has no body"))

    sections = tuple(
        line[3:].strip()
        for line in lines[1:]
        if line.startswith("## ")
    )
    return Page(concept=concept, lang=lang, title=title, body=body,
                sections=sections)


@dataclass(slots=True)
class Library:
    """Todas as páginas, indexadas por conceito e língua."""

    pages: dict[tuple[str, str], Page] = field(default_factory=dict)
    assuntos: tuple[Assunto, ...] = ()
    """How the pages are cut. The `grupo` of a theme counts them from 1."""

    # -- loading -----------------------------------------------------------

    @classmethod
    def load(cls, root: Path | None = None) -> "Library":
        directory = Path(root) if root else DEFAULT_LIBRARY
        library = cls()
        if not directory.is_dir():
            return library
        library.assuntos = le_assuntos(directory.parent)

        for path in sorted(directory.glob("*.md")):
            match = _FILENAME.match(path.name)
            if match is None:
                raise LibraryError(
                    L(f"{path.name}: o nome tem de ser "
                    "<conceito>.<lingua>.md, em minúsculas",
                        f"{path.name}: the name must be "
                        "<concept>.<language>.md, in lowercase")
                )
            concept = match.group("concept")
            lang = match.group("lang")
            if lang not in LANGS:
                raise LibraryError(
                    L(f"{path.name}: língua {lang!r} desconhecida; "
                    f"use uma de {LANGS}",
                        f"{path.name}: unknown language {lang!r}; "
                        f"use one of {LANGS}")
                )
            library.pages[(concept, lang)] = parse(
                path.read_text(encoding="utf-8"), concept, lang
            )
        return library

    # -- query -------------------------------------------------------------

    def get(self, concept: str, lang: str = "pt") -> Page | None:
        """The page in the requested language, falling back to Portuguese."""
        page = self.pages.get((concept, lang))
        if page is not None:
            return page
        return self.pages.get((concept, LANGS[0]))

    def has(self, concept: str, lang: str | None = None) -> bool:
        if lang is None:
            return any((concept, l) in self.pages for l in LANGS)
        return (concept, lang) in self.pages

    def is_translated(self, concept: str, lang: str) -> bool:
        """Whether it really exists in this language, rather than being a fallback."""
        return (concept, lang) in self.pages

    @property
    def concepts(self) -> list[str]:
        return sorted({concept for concept, _ in self.pages})

    def for_lang(self, lang: str) -> list[Page]:
        return sorted(
            (p for p in self.pages.values() if p.lang == lang),
            key=lambda p: p.concept,
        )

    def missing(self, concepts: list[str], lang: str = "pt") -> list[str]:
        """Concepts with no page in this language. Empty is the goal."""
        return [c for c in concepts if not self.is_translated(c, lang)]

    def coverage(self, concepts: list[str]) -> dict[str, tuple[int, int]]:
        """Per language: (translated, total). For the progress screen."""
        return {
            lang: (
                sum(1 for c in concepts if self.is_translated(c, lang)),
                len(concepts),
            )
            for lang in LANGS
        }

    # -- parity ------------------------------------------------------------

    def parity_problems(self) -> list[str]:
        """Where the translations diverged from the Portuguese page.

        Compares the number of sections and not their titles — the titles are
        translated, so they differ by nature. What has to match is the
        **structure**: the same number of sections, in the same order. If a
        translation loses a section, whoever reads in that language is left
        without part of the explanation and never knows.
        """
        problems: list[str] = []
        for concept in self.concepts:
            reference = self.pages.get((concept, LANGS[0]))
            if reference is None:
                problems.append(
                    L(f"{concept}: existe tradução mas falta a página portuguesa",
                        f"{concept}: a translation exists but the Portuguese page is missing")
                )
                continue
            for lang in LANGS[1:]:
                page = self.pages.get((concept, lang))
                if page is None:
                    continue
                if len(page.sections) != len(reference.sections):
                    problems.append(
                        L(f"{concept}.{lang}: {len(page.sections)} secções, "
                        f"mas a portuguesa tem {len(reference.sections)}",
                            f"{concept}.{lang}: {len(page.sections)} sections, "
                            f"but the Portuguese one has {len(reference.sections)}")
                    )
        return problems
