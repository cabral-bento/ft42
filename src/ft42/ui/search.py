"""Search over everything: exercises, concepts and library pages.

A single index, so `/pipe` finds the pipes exercise, the pipes concept and the
page that explains it — without the person having to know which track to search.

The part that matters for ease: **accents do not count**. Whoever types
`redirecao` has to find "redireção". Requiring correct accents in a search box
is a gratuitous way to find nothing. It is risk N8.
"""

from __future__ import annotations

import re
import unicodedata

from ..core.idioma import L
from ..core.trilhos import chave
from dataclasses import dataclass, field


def fold(text: str) -> str:
    """Normalizes for comparison: no accents, no case, no extra punctuation."""
    text = text.lower()
    if not text.isascii():
        text = unicodedata.normalize("NFD", text)
        #: Once for each different character, and not for each one of the text.
        text = text.translate(
            {ord(c): None for c in set(text) if unicodedata.combining(c)})
    return " ".join(text.replace("_", " ").replace("-", " ").split())


#: The `c` or `p` that the 1990 spelling dropped: `objecto`, `excepção`.
_MUDA = re.compile("(?<=[aeiou])[cp](?=[ct])")


def na_escrita_de_hoje(typed: str, folded_text: str) -> bool:
    """Whether a text, already folded, has what was typed, put in today's spelling.

    The texts have today's, and many people still type `objecto`. It is a guess
    by the letters, so it only counts from the start of a word and with four
    letters left (`dict` is not "editor", nor `octal` "total"), and whoever asks
    looks first for what was typed.
    """
    folded = fold(typed)
    today = _MUDA.sub("", folded)
    return len(today) >= 4 and today != folded \
        and f" {today}" in f" {folded_text}"


def _word_prefix(needle: str, haystack: str, minimum: int = 4) -> bool:
    """Whether `needle` is the start of some word in `haystack`.

    Requires at least four letters, otherwise "a" would match everything.
    """
    if len(needle) < minimum:
        return False
    return any(word.startswith(needle) for word in haystack.split())


@dataclass(frozen=True, slots=True)
class Hit:
    kind: str
    """exercise | concept | page"""
    id: str
    title: str
    detail: str = ""
    score: int = 0

    @property
    def badge(self) -> str:
        from ..core.idioma import L

        return {
            "exercise": L("exercício", "exercise", "exercice"),
            "concept": L("conceito", "concept", "concept"),
            "page": L("página", "page", "page"),
        }.get(self.kind, self.kind)


@dataclass(slots=True)
class Index:
    """Search index, for one language."""

    entries: list[tuple[Hit, str]] = field(default_factory=list)
    """Pairs of (hit, already-normalized text to search in)."""

    def add(self, hit: Hit, *haystacks: str) -> None:
        self.entries.append((hit, fold(" ".join(h for h in haystacks if h))))

    @staticmethod
    def _score(needle: str, hit: Hit, haystack: str) -> int:
        """A simple, predictable score, which is better than a clever,
        surprising one: exact identifier first, then start of the title, then
        whole word, then anywhere."""
        folded_id = fold(hit.id)
        folded_title = fold(hit.title)

        if needle == folded_id or needle == folded_title:
            return 100
        if folded_id.endswith("/" + needle) or folded_id.endswith(needle):
            return 90
        if folded_title.startswith(needle):
            return 70
        if f" {needle} " in f" {folded_title} ":
            return 55
        if needle in folded_title:
            return 40
        if _word_prefix(needle, folded_title):
            # "redirec" finds "redirecionar". Without this, whoever does
            # not know the exact form of the word finds nothing — and
            # knowing the exact form is precisely what they do not yet know.
            return 35
        if f" {needle} " in f" {haystack} ":
            return 25
        if needle in haystack:
            return 10
        if _word_prefix(needle, haystack):
            return 5
        return 0

    def query(self, text: str, limit: int = 20) -> list[Hit]:
        """Results ordered by relevance."""
        needle = fold(text)
        if not needle:
            return []

        found: list[Hit] = []
        for hit, haystack in self.entries:
            score = self._score(needle, hit, haystack)
            if not score and na_escrita_de_hoje(text, haystack):
                #: After all that has what was typed, the titles first.
                score = -1 if na_escrita_de_hoje(
                    text, fold(hit.title)) else -2
            if score:
                found.append(
                    Hit(hit.kind, hit.id, hit.title, hit.detail, score)
                )

        # Tie-break: score, then kind, then the order of study; the rest, by id.
        order = {"exercise": 0, "concept": 1, "page": 2}
        found.sort(key=lambda h: (-h.score, order.get(h.kind, 9), chave(h.id)))
        return found[:limit]


def build(exercises, concepts, pages=()) -> Index:
    """Builds the index from the loaded content."""
    index = Index()
    for exercise in exercises:
        index.add(
            Hit("exercise", exercise.id, exercise.title,
                L("nível", "level", "niveau") + f" {int(exercise.level)}"),
            exercise.id,
            exercise.title,
            exercise.statement,
            " ".join(exercise.teaches),
        )
    for concept in concepts:
        index.add(
            Hit("concept", concept.id, concept.name,
                L("nível", "level", "niveau") + f" {int(concept.level)}"),
            concept.id,
            concept.name,
        )
    for page in pages:
        index.add(
            Hit("page", page.id, page.title, page.concept),
            page.id,
            page.title,
            page.body,
        )
    return index
