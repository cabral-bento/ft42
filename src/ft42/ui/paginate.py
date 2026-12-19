"""Pagination.

Fifty items do not fit on a screen, and with the Makefile, exam and project
packs there will be hundreds. The old `ft42 list` printed all 50 at once and
the start was lost.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

from ..core.idioma import L

T = TypeVar("T")

PER_PAGE = 12
"""Twelve fits a 24-line terminal with a header, a bar and some slack."""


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

    def __post_init__(self) -> None:
        self.per_page = max(1, self.per_page)
        self.clamp()

    # -- state -------------------------------------------------------------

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
        self.index = position // self.per_page

    def replace(self, items: list[T]) -> None:
        """Swaps the list keeping the page, so a filter does not jump to the start."""
        self.items = items
        self.clamp()
