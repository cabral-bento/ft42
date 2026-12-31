"""Progression: from someone who never touched a terminal to someone who already knows a lot.

The requirement is that the tool serve both extremes and **rise** with the
person. That is not solved with a difficulty label on each exercise. It is
solved with a concept graph:

- each **concept** (a pointer, a pipe, a Makefile target) has prerequisites;
- each **item** (exercise, project, library page) exercises concepts;
- a concept becomes **mastered** when you pass an item that teaches it, or when
  you declare it mastered (so whoever already knows does not have to repeat the basics);
- what you are shown are only the items whose prerequisites you already master.

From that the three things that matter come for free: something you cannot
understand yet never shows up, you are never forced to repeat what you already
know, and the tool can say *why* something is locked and what to study to unlock it.
"""

from __future__ import annotations

from .idioma import L

import enum
import heapq
from collections import defaultdict
from dataclasses import dataclass, field

from . import packsnative
from .trilhos import chave


class Level(enum.IntEnum):
    """Rungs of the ladder. Ordered, hence comparable."""

    ZERO = 0
    """Never programmed. What a terminal, a file, a command is."""
    INICIANTE = 1
    """Basic syntax: variables, conditions, loops, printing to the screen."""
    BASE = 2
    """Functions, arrays, strings, first pointers. Piscine level."""
    INTERMEDIO = 3
    """Real pointers, dynamic memory, structs, Makefile. Libft, ft_printf."""
    AVANCADO = 4
    """Processes, descriptors, concurrency, networks. Pipex, Philosophers, minishell."""
    PERITO = 5
    """Architecture, performance, advanced C++, systems. Webserv, transcendence."""

    @property
    def label(self) -> str:
        """The level's name in the active language (the translations are in the catalog)."""
        from .idioma import ATUAL, t

        return t(f"nivel.{int(self)}", ATUAL)


@dataclass(frozen=True, slots=True)
class Concept:
    """An idea that can be mastered."""

    id: str
    name: str
    level: Level
    requires: tuple[str, ...] = ()
    """Concepts that must be mastered before this one makes sense."""
    pages: tuple[str, ...] = ()
    """Library pages that explain it, by language resolved later."""

    def __post_init__(self) -> None:
        if not self.id:
            raise ValueError(L("um conceito precisa de id",
                "a concept needs an id"))


@dataclass(frozen=True, slots=True)
class Item:
    """Something you do: an exercise, a project, or a library chapter."""

    id: str
    title: str
    level: Level
    teaches: tuple[str, ...] = ()
    """Concepts that passing this item marks as mastered."""
    requires: tuple[str, ...] = ()
    """Concepts required for the item to make sense."""
    kind: str = "exercise"
    """exercise | project | page"""
    reveal_after: int = 3
    archived: bool = False
    """Out of the lists: it still gives mastery, and is never proposed."""
    gave: tuple[str, ...] = ()
    """What it taught before its labels were corrected (`core/etiquetas.py`).
    It counts for who solves it, and for nothing else."""

    def __post_init__(self) -> None:
        if not self.id:
            raise ValueError(L("um item precisa de id",
                "an item needs an id"))


class CurriculumError(ValueError):
    """A curriculum-definition error, not a user error."""


@dataclass(slots=True)
class Curriculum:
    """The complete graph. Validated at construction, so a content error does not
    show up only when a student trips over it."""

    concepts: dict[str, Concept] = field(default_factory=dict)
    items: dict[str, Item] = field(default_factory=dict)

    #: The concept order, computed once (natively when available) and kept.
    #: Not part of identity: two curricula with the same graph are equal.
    _order: tuple[str, ...] | None = field(default=None, compare=False, repr=False)

    # -- construction ------------------------------------------------------

    def add_concept(self, concept: Concept) -> None:
        if concept.id in self.concepts:
            raise CurriculumError(f"conceito duplicado: {concept.id}")
        self.concepts[concept.id] = concept
        self._order = None

    def add_item(self, item: Item) -> None:
        if item.id in self.items:
            raise CurriculumError(f"item duplicado: {item.id}")
        self.items[item.id] = item
        self._order = None

    @classmethod
    def build(cls, concepts: list[Concept], items: list[Item]) -> "Curriculum":
        curriculum = cls()
        for concept in concepts:
            curriculum.add_concept(concept)
        for item in items:
            curriculum.add_item(item)
        curriculum.validate()
        return curriculum

    def _payload(self) -> dict:
        """The graph as plain data for the native validator."""
        return {
            "concepts": [
                {"id": c.id, "level": int(c.level), "requires": list(c.requires)}
                for c in self.concepts.values()
            ],
            "items": [
                {"id": i.id, "level": int(i.level),
                 "requires": list(i.requires), "teaches": list(i.teaches)}
                for i in self.items.values()
            ],
        }

    def validate(self) -> None:
        """References exist, there are no cycles, and the levels do not go backwards."""
        native = packsnative.validate_curriculum(self._payload())
        if native is not None:
            order = native.get("order")
            if (isinstance(order, list) and len(order) == len(self.concepts)
                    and set(order) == set(self.concepts)):
                # Rust validated the graph; trust it and keep the order it found.
                self._order = tuple(order)
                return
            # A surprising answer: fall through to the Python path, which both
            # validates and (via concept_order) computes the order itself.

        for concept in self.concepts.values():
            for required in concept.requires:
                if required not in self.concepts:
                    raise CurriculumError(
                        L(f"conceito '{concept.id}' exige '{required}', que não existe",
                            f"concept '{concept.id}' requires '{required}', which does not exist")
                    )
                if self.concepts[required].level > concept.level:
                    raise CurriculumError(
                        L(f"conceito '{concept.id}' ({concept.level.name}) exige "
                        f"'{required}' ({self.concepts[required].level.name}), "
                        "que é de nível mais alto",
                            f"concept '{concept.id}' ({concept.level.name}) requires "
                            f"'{required}' ({self.concepts[required].level.name}), "
                            "which is a higher level")
                    )
        for item in self.items.values():
            for ref in (*item.requires, *item.teaches):
                if ref not in self.concepts:
                    raise CurriculumError(
                        L(f"item '{item.id}' refere o conceito '{ref}', que não existe",
                            f"item '{item.id}' refers to the concept '{ref}', which does not exist")
                    )
        self.concept_order()  # raises if there is a cycle

    # -- ordering ----------------------------------------------------------

    def concept_order(self) -> list[str]:
        """Topological order of the concepts. Raises if there is a circular dependency.

        Ties break by (level, id) so the order is stable across runs — a
        curriculum that changes order on every start is impossible to debug.

        Computed once (natively at validation when available) and kept, because
        it is read repeatedly at runtime — recomputing it each time would be the
        one cost that would make the native round-trip not worth it.
        """
        if self._order is not None:
            return list(self._order)

        incoming: dict[str, int] = {cid: 0 for cid in self.concepts}
        dependents: dict[str, list[str]] = defaultdict(list)
        for concept in self.concepts.values():
            for required in concept.requires:
                dependents[required].append(concept.id)
                incoming[concept.id] += 1

        def sort_key(cid: str) -> tuple[int, str]:
            return (int(self.concepts[cid].level), cid)

        # A PRIORITY queue, not FIFO. With a FIFO queue the order was still
        # topologically valid, but a level-5 concept unlocked early came out
        # ahead of level-3 concepts still in the queue — and then "master up to
        # malloc" appeared as expert level. Caught in a demo. With a heap, at
        # each step the lowest possible one always comes out.
        heap = [sort_key(c) + (c,) for c, n in incoming.items() if n == 0]
        heapq.heapify(heap)
        order: list[str] = []
        while heap:
            *_, current = heapq.heappop(heap)
            order.append(current)
            for dependent in dependents[current]:
                incoming[dependent] -= 1
                if incoming[dependent] == 0:
                    heapq.heappush(heap, sort_key(dependent) + (dependent,))

        if len(order) != len(self.concepts):
            stuck = sorted(set(self.concepts) - set(order))
            raise CurriculumError(L(f"dependência circular entre conceitos: {stuck}",
                f"circular dependency between concepts: {stuck}"))
        self._order = tuple(order)
        return order

    # -- locking -----------------------------------------------------------

    def missing_for(self, item_id: str, mastered: set[str]) -> list[str]:
        """Concepts still missing for the item to be available."""
        item = self.items[item_id]
        return [c for c in item.requires if c not in mastered]

    def is_ready(self, item_id: str, mastered: set[str]) -> bool:
        return not self.missing_for(item_id, mastered)

    def locked_reason(self, item_id: str, mastered: set[str]) -> str:
        """An explanation of why, with what to study. Never a blunt 'you cannot'."""
        missing = self.missing_for(item_id, mastered)
        if not missing:
            return ""
        names = [self.concepts[c].name for c in missing]
        if len(names) == 1:
            return L(f"Falta dominar: {names[0]}.",
                f"Still to master: {names[0]}.")
        return L("Falta dominar: " + ", ".join(names[:-1]) + f" e {names[-1]}.",
            "Still to master: " + ", ".join(names[:-1]) + f" and {names[-1]}.")

    def prerequisite_path_for_concept(
        self, concept_id: str, mastered: set[str]
    ) -> list[str]:
        """Study path to a concept, in learning order.

        Answers "how do I get to HTTP?" without needing an associated exercise.
        Includes the concept itself at the end.
        """
        if concept_id not in self.concepts:
            raise KeyError(concept_id)
        needed: set[str] = set()
        stack = [concept_id]
        while stack:
            current = stack.pop()
            if current in mastered or current in needed:
                continue
            needed.add(current)
            stack.extend(
                r for r in self.concepts[current].requires if r not in mastered
            )
        return [cid for cid in self.concept_order() if cid in needed]

    def prerequisite_path(self, item_id: str, mastered: set[str]) -> list[str]:
        """Minimal path of concepts to master, already in study order.

        Expands recursively: if 'pointers' is missing and 'pointers' requires
        'variables', both enter, and 'variables' comes first.
        """
        needed: set[str] = set()
        stack = list(self.missing_for(item_id, mastered))
        while stack:
            current = stack.pop()
            if current in mastered or current in needed:
                continue
            needed.add(current)
            stack.extend(
                r for r in self.concepts[current].requires if r not in mastered
            )
        order = self.concept_order()
        return [cid for cid in order if cid in needed]

    # -- recommendation ----------------------------------------------------

    def available(self, mastered: set[str], kind: str | None = None) -> list[Item]:
        """Items to propose now, from easiest to hardest."""
        found = [
            item
            for item in self.items.values()
            if not item.archived and self.is_ready(item.id, mastered)
            and (kind is None or item.kind == kind)
        ]
        #: On a tie, the order of study, which is the one they were given in.
        return sorted(found, key=lambda i: (int(i.level), chave(i.id)))

    def frontier(self, mastered: set[str]) -> list[Concept]:
        """Unlocked and not-yet-mastered concepts: the study frontier."""
        found = [
            concept
            for concept in self.concepts.values()
            if concept.id not in mastered
            and all(r in mastered for r in concept.requires)
        ]
        return sorted(found, key=lambda c: (int(c.level), c.id))

    # -- where the person is -----------------------------------------------

    def level_reached(self, mastered: set[str]) -> Level:
        """How far the person has reached: the highest level with any concept mastered.

        This is the number that is shown. The first version of this method
        required the full level and went backwards absurdly: whoever mastered
        pointers and dynamic memory appeared as level ZERO just for never having
        done the "files and folders" exercise. A test caught it.

        Showing "how far they reached" fools nobody because it always comes with
        `progress_by_level`, which exposes the gaps.
        """
        levels = [
            self.concepts[cid].level for cid in mastered if cid in self.concepts
        ]
        return max(levels, default=Level.ZERO)

    def _begun(self, mastered: set[str]) -> list[Concept]:
        """The concepts of the ladders with at least one of them mastered.

        A ladder is what `requires` ties together. Python requires nothing from
        the others, and so it is one of its own. What an exercise of another
        ladder may have given does not begin one: whoever learnt recursion in
        Python has not begun C.
        """
        tied: dict[str, set[str]] = {cid: set() for cid in self.concepts}
        for concept in self.concepts.values():
            for required in concept.requires:
                tied[concept.id].add(required)
                tied[required].add(concept.id)

        def ladder(cid: str) -> set[str]:
            found: set[str] = set()
            stack = [cid]
            while stack:
                if (current := stack.pop()) not in found:
                    found.add(current)
                    stack.extend(tied[current])
            return found

        #: What each exercise whose requirements are met may have given.
        given: dict[str, list[str]] = {}
        for item in self.items.values():
            if item.requires and mastered.issuperset(item.requires):
                for cid in (*item.teaches, *item.gave):
                    given.setdefault(cid, []).append(item.requires[0])
        begun: set[str] = set()
        for cid in mastered & tied.keys():
            if cid not in begun and (own := ladder(cid)).issuperset(
                    given.get(cid, ())):
                begun |= own
        return [c for c in self.concepts.values() if c.id in begun]

    def level_completed(self, mastered: set[str]) -> Level | None:
        """The solid rung: the highest fully-mastered level, with no gaps below.

        `None` when not even the first level is complete. It is the strict
        measure, for deciding whether a big project is worth proposing.
        """
        best: Level | None = None
        begun = self._begun(mastered)
        for level in Level:
            at_level = [c.id for c in begun if c.level == level]
            if not at_level:
                continue
            if all(cid in mastered for cid in at_level):
                best = level
            else:
                break
        return best

    # Kept under the old name so as not to break existing calls.
    def gaps(self, mastered: set[str]) -> list[Concept]:
        """Unmastered concepts below the level already reached.

        Gaps the person skipped. They lock nothing, but they are worth pointing
        out: it is normal to reach pointers with a gap in loops. What was never
        begun is not a gap: whoever is in C left no Python behind.
        """
        reached = self.level_reached(mastered)
        found = [
            concept
            for concept in self._begun(mastered)
            if concept.id not in mastered and concept.level < reached
        ]
        return sorted(found, key=lambda c: (int(c.level), c.id))

    def progress_by_level(self, mastered: set[str]) -> dict[Level, tuple[int, int]]:
        """Per level: (mastered, total). To show the whole ladder."""
        result: dict[Level, tuple[int, int]] = {}
        for level in Level:
            at_level = [c.id for c in self.concepts.values() if c.level == level]
            if not at_level:
                continue
            done = sum(1 for cid in at_level if cid in mastered)
            result[level] = (done, len(at_level))
        return result


# ---------------------------------------------------------------------------
#  Learner state
# ---------------------------------------------------------------------------


class Learner:
    """What this person masters.

    Two sources of mastery, on purpose:

    - **earned**: passed an item that teaches the concept;
    - **declared**: said they already know, or passed a placement test.

    The second exists because the requirement is to also serve whoever already
    knows a lot. Without it, someone arriving mid-path would have to go through
    level-ZERO exercises to unlock what they have mastered for years.
    """

    def __init__(self, curriculum: Curriculum) -> None:
        self.curriculum = curriculum
        self._earned: set[str] = set()
        self._declared: set[str] = set()

    # -- mastery -----------------------------------------------------------

    @property
    def mastered(self) -> set[str]:
        return self._earned | self._declared

    def record_pass(self, item_id: str) -> set[str]:
        """Passed an item. Returns the new concepts that unlocked: the ones it
        teaches, and the ones it gave before its labels were corrected."""
        item = self.curriculum.items.get(item_id)
        if item is None:
            raise KeyError(item_id)
        new = {*item.teaches, *item.gave} - self.mastered
        self._earned |= new
        return new

    def declare(self, *concept_ids: str, with_prerequisites: bool = True) -> set[str]:
        """Declares concepts as mastered.

        By default it pulls in the prerequisites: whoever says they know
        pointers knows variables, and forcing them to declare both is bureaucracy.
        """
        added: set[str] = set()
        stack = list(concept_ids)
        while stack:
            current = stack.pop()
            if current not in self.curriculum.concepts:
                raise KeyError(current)
            if current in self._declared:
                continue
            self._declared.add(current)
            added.add(current)
            if with_prerequisites:
                stack.extend(self.curriculum.concepts[current].requires)
        return added

    def declare_level(self, level: Level) -> set[str]:
        """An honest shortcut for whoever already knows: master everything up to this level."""
        ids = [
            c.id for c in self.curriculum.concepts.values() if c.level <= level
        ]
        return self.declare(*ids, with_prerequisites=False)

    def forget(self, *concept_ids: str) -> None:
        for cid in concept_ids:
            self._earned.discard(cid)
            self._declared.discard(cid)

    # -- reading -----------------------------------------------------------

    @property
    def level(self) -> Level:
        """How far they reached. For the strict measure, see `level_completed`."""
        return self.curriculum.level_reached(self.mastered)

    @property
    def level_completed(self) -> Level | None:
        return self.curriculum.level_completed(self.mastered)

    def gaps(self) -> list[Concept]:
        return self.curriculum.gaps(self.mastered)

    def frontier(self) -> list[Concept]:
        return self.curriculum.frontier(self.mastered)

    def can_do(self, item_id: str) -> bool:
        return self.curriculum.is_ready(item_id, self.mastered)

    def why_locked(self, item_id: str) -> str:
        return self.curriculum.locked_reason(item_id, self.mastered)

    def study_path(self, item_id: str) -> list[Concept]:
        """Where to start to reach a locked item."""
        return [
            self.curriculum.concepts[cid]
            for cid in self.curriculum.prerequisite_path(item_id, self.mastered)
        ]

    @classmethod
    def from_progress(
        cls,
        curriculum: Curriculum,
        progress,
        declared: set[str] | None = None,
    ) -> "Learner":
        """Reconstructs the state from the on-disk history.

        Mastery is not saved: it is derived from the passed items. That way it
        never drifts out of sync with what the person actually did. The labels
        it is derived from do change: `gave` is what keeps the past in place.
        """
        learner = cls(curriculum)
        for item_id, item in curriculum.items.items():
            if progress.stats(item_id).solved:
                learner._earned.update(item.teaches, item.gave)
        #: A concept that left the ladder, or from a newer ft42, stays declared
        #: on disk and counts for nothing here. It used to stop ft42 from
        #: opening at all.
        learner.declare(*(c for c in declared or ()
                          if c in curriculum.concepts))
        return learner
