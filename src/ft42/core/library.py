"""A biblioteca: uma página por conceito, em português, inglês e francês.

As páginas vivem em `packs/library/<conceito>.<lingua>.md` e são markdown leve —
o mesmo subconjunto que os enunciados usam, porque é o que o `ui/screen.py` sabe
renderizar.

Duas decisões que moldam tudo:

**Só nasce a página que um exercício referencia.** O currículo tem 87 conceitos,
mas os 100 exercícios referenciam 26 e, com os pré-requisitos, 37. São esses que
têm página. Escrever as outras 50 seria escrever teoria que ninguém abre — e é
assim que uma biblioteca nunca fica pronta.

**O português é a língua de recuo.** Uma tradução em falta mostra a página
portuguesa com um aviso, em vez de um ecrã vazio. Melhor uma página que a pessoa
talvez não leia na sua língua do que nenhuma página.
"""

from __future__ import annotations

from .idioma import L

import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_LIBRARY = Path(__file__).resolve().parents[3] / "packs" / "library"

#: Línguas suportadas. A primeira é a de recuo.
LANGS = ("pt", "en", "fr")

LANG_NAMES = {
    "pt": "português",
    "en": "English",
    "fr": "français",
}

_FILENAME = re.compile(r"^(?P<concept>[a-z0-9-]+)\.(?P<lang>[a-z]{2})\.md$")


class LibraryError(ValueError):
    """Erro de definição de conteúdo, não do utilizador."""


@dataclass(frozen=True, slots=True)
class Page:
    """Uma página da biblioteca."""

    concept: str
    lang: str
    title: str
    body: str
    sections: tuple[str, ...] = ()
    """Os títulos de nível 2, por ordem. Usados no teste de paridade."""

    @property
    def id(self) -> str:
        return f"{self.concept}.{self.lang}"

    @property
    def words(self) -> int:
        return len(self.body.split())


def parse(text: str, concept: str, lang: str) -> Page:
    """Lê uma página. O título é o primeiro `#`; as secções são os `##`."""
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

    # -- carregamento ------------------------------------------------------

    @classmethod
    def load(cls, root: Path | None = None) -> "Library":
        directory = Path(root) if root else DEFAULT_LIBRARY
        library = cls()
        if not directory.is_dir():
            return library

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
                path.read_text(), concept, lang
            )
        return library

    # -- consulta ----------------------------------------------------------

    def get(self, concept: str, lang: str = "pt") -> Page | None:
        """A página na língua pedida, recuando para português."""
        page = self.pages.get((concept, lang))
        if page is not None:
            return page
        return self.pages.get((concept, LANGS[0]))

    def has(self, concept: str, lang: str | None = None) -> bool:
        if lang is None:
            return any((concept, l) in self.pages for l in LANGS)
        return (concept, lang) in self.pages

    def is_translated(self, concept: str, lang: str) -> bool:
        """Se existe mesmo nesta língua, em vez de ser um recuo."""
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
        """Conceitos sem página nesta língua. Vazio é o objectivo."""
        return [c for c in concepts if not self.is_translated(c, lang)]

    def coverage(self, concepts: list[str]) -> dict[str, tuple[int, int]]:
        """Por língua: (traduzidos, total). Para o ecrã de progresso."""
        return {
            lang: (
                sum(1 for c in concepts if self.is_translated(c, lang)),
                len(concepts),
            )
            for lang in LANGS
        }

    # -- paridade ----------------------------------------------------------

    def parity_problems(self) -> list[str]:
        """Onde as traduções divergiram da página portuguesa.

        Compara o número de secções e os seus títulos não — os títulos são
        traduzidos, logo diferem por natureza. O que tem de bater é a
        **estrutura**: o mesmo número de secções, pela mesma ordem. Se uma
        tradução perder uma secção, a pessoa que lê nessa língua fica sem uma
        parte da explicação e nunca o sabe.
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
