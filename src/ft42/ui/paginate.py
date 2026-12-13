"""Paginação.

Cinquenta itens não cabem num ecrã, e com os packs de Makefile, exames e
projetos serão centenas. O `ft42 list` antigo imprimia os 50 de uma vez e
perdia-se o início.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

from ..core.idioma import L

T = TypeVar("T")

PER_PAGE = 12
"""Doze cabe num terminal de 24 linhas com cabeçalho, barra e folga."""


@dataclass(slots=True)
class Page(Generic[T]):
    """Uma janela sobre uma lista, com a posição guardada.

    A posição vive aqui e não no ecrã, para que voltar a um trilho reabra na
    página onde se estava.
    """

    items: list[T]
    per_page: int = PER_PAGE
    index: int = 0
    """Índice da página actual, a começar em zero."""

    def __post_init__(self) -> None:
        self.per_page = max(1, self.per_page)
        self.clamp()

    # -- estado ------------------------------------------------------------

    @property
    def total(self) -> int:
        return len(self.items)

    @property
    def pages(self) -> int:
        if not self.items:
            return 1
        return (self.total + self.per_page - 1) // self.per_page

    @property
    def many(self) -> bool:
        return self.pages > 1

    @property
    def start(self) -> int:
        return self.index * self.per_page

    @property
    def visible(self) -> list[T]:
        return self.items[self.start:self.start + self.per_page]

    @property
    def caption(self) -> str:
        if not self.items:
            return L("nada a mostrar", "nothing to show", "rien à afficher")
        if not self.many:
            return f"{self.total} " + L("no total", "in total", "au total")
        first = self.start + 1
        last = min(self.start + self.per_page, self.total)
        return (f"{first}–{last} " + L("de", "of", "sur") + f" {self.total} · "
                + L("página", "page", "page")
                + f" {self.index + 1}/{self.pages}")

    # -- movimento ---------------------------------------------------------

    def clamp(self) -> None:
        self.index = max(0, min(self.index, self.pages - 1))

    def next(self) -> bool:
        """Avança. Dá a volta ao fim, para `n` nunca ser uma tecla morta."""
        if not self.many:
            return False
        self.index = (self.index + 1) % self.pages
        return True

    def prev(self) -> bool:
        if not self.many:
            return False
        self.index = (self.index - 1) % self.pages
        return True

    def pick(self, number: int) -> T | None:
        """Traduz um número visível no item correspondente.

        Os números são **da página**, de 1 a 12, não da lista inteira: pedir à
        pessoa para escrever `47` quando vê doze linhas é pedir-lhe que conte.
        """
        if 1 <= number <= len(self.visible):
            return self.visible[number - 1]
        return None

    def focus(self, item: T) -> None:
        """Salta para a página que contém este item."""
        try:
            position = self.items.index(item)
        except ValueError:
            return
        self.index = position // self.per_page

    def replace(self, items: list[T]) -> None:
        """Troca a lista mantendo a página, para um filtro não saltar ao início."""
        self.items = items
        self.clamp()
