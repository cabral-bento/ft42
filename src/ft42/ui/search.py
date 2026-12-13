"""Procura em tudo: exercícios, conceitos e páginas da biblioteca.

Um índice só, para `/pipe` encontrar o exercício de pipes, o conceito de pipes e
a página que o explica — sem a pessoa ter de saber em que trilho procurar.

A parte que importa para ser fácil: **acentos não contam**. Quem escreve
`redirecao` tem de encontrar "redireção". Exigir acentos certos numa caixa de
procura é uma forma gratuita de não encontrar nada. É o risco N8.
"""

from __future__ import annotations

import unicodedata

from ..core.idioma import L
from dataclasses import dataclass, field


def fold(text: str) -> str:
    """Normaliza para comparar: sem acentos, sem caixa, sem pontuação a mais."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(stripped.replace("_", " ").replace("-", " ").split())


def _word_prefix(needle: str, haystack: str, minimum: int = 4) -> bool:
    """Se `needle` é o começo de alguma palavra de `haystack`.

    Exige pelo menos quatro letras, senão "a" corresponderia a tudo.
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
    """Índice de procura. Construído uma vez ao arrancar."""

    entries: list[tuple[Hit, str]] = field(default_factory=list)
    """Pares (resultado, texto já normalizado onde se procura)."""

    def add(self, hit: Hit, *haystacks: str) -> None:
        self.entries.append((hit, fold(" ".join(h for h in haystacks if h))))

    def query(self, text: str, limit: int = 20) -> list[Hit]:
        """Resultados ordenados por relevância.

        Pontuação simples e previsível, que é melhor do que uma esperta e
        surpreendente: identificador exacto primeiro, depois começo do título,
        depois palavra inteira, depois qualquer sítio.
        """
        needle = fold(text)
        if not needle:
            return []

        found: list[Hit] = []
        for hit, haystack in self.entries:
            score = 0
            folded_id = fold(hit.id)
            folded_title = fold(hit.title)

            if needle == folded_id or needle == folded_title:
                score = 100
            elif folded_id.endswith("/" + needle) or folded_id.endswith(needle):
                score = 90
            elif folded_title.startswith(needle):
                score = 70
            elif f" {needle} " in f" {folded_title} ":
                score = 55
            elif needle in folded_title:
                score = 40
            elif _word_prefix(needle, folded_title):
                # "redirec" encontra "redirecionar". Sem isto, quem não sabe a
                # forma exacta da palavra não encontra nada — e saber a forma
                # exacta é precisamente o que ainda não sabe.
                score = 35
            elif f" {needle} " in f" {haystack} ":
                score = 25
            elif needle in haystack:
                score = 10
            elif _word_prefix(needle, haystack):
                score = 5

            if score:
                found.append(
                    Hit(hit.kind, hit.id, hit.title, hit.detail, score)
                )

        # Desempate estável: pontuação, depois tipo, depois id.
        order = {"exercise": 0, "concept": 1, "page": 2}
        found.sort(key=lambda h: (-h.score, order.get(h.kind, 9), h.id))
        return found[:limit]


def build(exercises, concepts, pages=()) -> Index:
    """Monta o índice a partir do conteúdo carregado."""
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
