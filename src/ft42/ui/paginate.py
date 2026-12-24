"""Pagination.

Fifty items do not fit on a screen, and with the Makefile, exam and project
packs there will be hundreds. The old `ft42 list` printed all 50 at once and
the start was lost.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from typing import Callable, Generic, TypeVar

from ..core.idioma import L

T = TypeVar("T")

PER_PAGE = 12
"""The most a page has. A 24-line terminal has room for fewer when headings
come with them, and `Page.cabe_em` ends the page there."""


@dataclass(slots=True)
class Page(Generic[T]):
    """A window over a list, with the position saved.

    The position lives here and not on the screen, so returning to a track
    reopens on the page you were on.
    """

    items: list[T]
    per_page: int = PER_PAGE
    index: int = 0
    """Index of the current page, starting at zero."""
    altura: Callable[[T, T | None], int] | None = None
    """How many lines an item takes, given the one above it on the page: a
    heading comes with the first of its group. With it, a page also ends where
    the terminal does."""
    linhas: int = 0
    """How many lines the items of a page may take; 0 while nobody said."""
    _inicios: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.per_page = max(1, self.per_page)
        self._reparte()
        self.clamp()

    def _reparte(self) -> None:
        """Where each page starts, from the first item on: the pages are the
        same whether one arrives with `n` or with `p`."""
        self._inicios, gasto = [0], 0
        for n, item in enumerate(self.items):
            inicio = self._inicios[-1]
            custo = 0
            if self.linhas and self.altura:
                custo = self.altura(item, self.items[n - 1] if n > inicio
                                    else None)
            if n > inicio and (n - inicio >= self.per_page
                               or custo and gasto + custo > self.linhas):
                self._inicios.append(n)
                gasto = 0
                custo = self.altura(item, None) if custo else 0
            gasto += custo

    def _na_pagina(self, posicao: int) -> int:
        return bisect_right(self._inicios, posicao) - 1

    def cabe_em(self, linhas: int) -> bool:
        """Says how many lines there are for the items. Returns whether what
        is in sight changed; the first one in sight stays in sight."""
        linhas = max(linhas, 3)
        if self.altura is None or linhas == self.linhas:
            return False
        antes, primeiro = (self.start, len(self.visible)), self.start
        self.linhas = linhas
        self._reparte()
        self.index = self._na_pagina(primeiro)
        return antes != (self.start, len(self.visible))

    @property
    def linhas_a_vista(self) -> int:
        """What the items of this page take, by `altura`."""
        vistos = self.visible
        return sum(self.altura(item, vistos[n - 1] if n else None)
                   for n, item in enumerate(vistos)) if self.altura else 0

    # -- state -------------------------------------------------------------

    @property
    def total(self) -> int:
        return len(self.items)

    @property
    def pages(self) -> int:
        return len(self._inicios)

    @property
    def many(self) -> bool:
        return self.pages > 1

    @property
    def start(self) -> int:
        return self._inicios[self.index]

    @property
    def visible(self) -> list[T]:
        fim = (self._inicios[self.index + 1] if self.index + 1 < self.pages
               else self.total)
        return self.items[self.start:fim]

    @property
    def caption(self) -> str:
        if not self.items:
            return L("nada a mostrar", "nothing to show", "rien à afficher")
        if not self.many:
            return f"{self.total} " + L("no total", "in total", "au total")
        first = self.start + 1
        last = self.start + len(self.visible)
        return (f"{first}–{last} " + L("de", "of", "sur") + f" {self.total} · "
                + L("página", "page", "page")
                + f" {self.index + 1}/{self.pages}")

    # -- movement ----------------------------------------------------------

    def clamp(self) -> None:
        self.index = max(0, min(self.index, self.pages - 1))

    def next(self) -> bool:
        """Advances. Wraps around at the end, so `n` is never a dead key."""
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
        """Translates a visible number into the matching item.

        The numbers are **the page's**, 1 to 12, not the whole list's: asking
        someone to type `47` when they see twelve lines is asking them to count.
        """
        if 1 <= number <= len(self.visible):
            return self.visible[number - 1]
        return None

    def focus(self, item: T) -> None:
        """Jumps to the page that contains this item."""
        try:
            position = self.items.index(item)
        except ValueError:
            return
        self.index = self._na_pagina(position)

    def replace(self, items: list[T]) -> None:
        """Swaps the list keeping the page, so a filter does not jump to the start."""
        self.items = items
        self._reparte()
        self.clamp()
