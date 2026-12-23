"""Single key table.

The same keys mean the same thing on every screen. That seems obvious and is
exactly what the old CLI did not do: inside an exercise you used `:pista`, in the
menu you used numbers, and those were two grammars for the same tool.

The rule is mechanical: a key can only have one meaning, and a screen cannot
reassign a global key. A test checks both, so a conflict fails the suite instead
of confusing someone in the middle of an exercise.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..core.idioma import L
from enum import Enum


class Act(Enum):
    """What a key does. Names, not functions, so the table is data."""

    DEFAULT = "default"
    BACK = "back"
    HOME = "home"
    SEARCH = "search"
    HELP = "help"
    QUIT = "quit"
    NEXT_PAGE = "next_page"
    PREV_PAGE = "prev_page"
    PICK = "pick"
    HINT = "hint"
    SOLUTION = "solution"
    LIBRARY = "library"
    SKIP = "skip"
    EDIT = "edit"
    FINISH = "finish"
    SETTINGS = "settings"
    DECLARE = "declare"
    """Declare that you already know a concept.

    It no longer unlocks anything — nothing is locked. It adjusts the ladder,
    removes the warning from the exercise and changes what `enter` proposes next.
    """


@dataclass(frozen=True, slots=True)
class Key:
    key: str
    act: Act
    label: str
    """What appears on the bar. Empty hides the key from the bar without disabling it."""

    @property
    def shown(self) -> bool:
        return bool(self.label)


#: Keys that work on any screen. The order is the bar's.
#: The labels are **catalog keys**, not words. The key bar appears on every
#: screen; leaving it in Portuguese made the language choice a half-choice.
#: Whoever draws translates at draw time.
GLOBAL: tuple[Key, ...] = (
    Key("", Act.DEFAULT, ""),          # Enter alone: the screen's obvious action
    Key("v", Act.BACK, "tecla.voltar"),
    Key("i", Act.HOME, "tecla.inicio"),
    Key("/", Act.SEARCH, "tecla.procurar"),
    Key("?", Act.HELP, "tecla.ajuda"),
    Key("q", Act.QUIT, "tecla.sair"),
)

#: Pagination keys, added only when there is more than one page.
PAGING: tuple[Key, ...] = (
    Key("n", Act.NEXT_PAGE, "tecla.proxima"),
    Key("a", Act.PREV_PAGE, "tecla.anterior"),
)

#: The same two keys when what is out of sight is text and not a list: «next»
#: read as «next exercise».
ROLAR: tuple[Key, ...] = (
    Key("n", Act.NEXT_PAGE, "tecla.mais_texto"),
    Key("a", Act.PREV_PAGE, "tecla.texto_acima"),
)

GLOBAL_KEYS = frozenset(k.key for k in GLOBAL if k.key)
RESERVED = GLOBAL_KEYS | frozenset(k.key for k in PAGING)


class KeyConflict(ValueError):
    """Two actions fighting over the same key. A programming error, not a usage one."""


def resolve(key: str, extra: tuple[Key, ...] = ()) -> Act | int | None:
    """Translates what the person typed into an action.

    Returns an `Act`, or an integer when it is a choice from the list, or `None`
    when it is not recognized. Accepts the key with or without spaces and in any
    case, because requiring typing precision is a gratuitous way to frustrate.
    """
    token = key.strip().lower()
    if token == "":
        return Act.DEFAULT
    if token.isdigit():
        return int(token)
    for candidate in (*extra, *GLOBAL, *PAGING):
        if candidate.key and candidate.key == token:
            return candidate.act
    return None


def bar(
    extra: tuple[Key, ...] = (),
    paging: bool = False,
    traduz=None,
    rolar: tuple[Key, ...] = (),
) -> list[tuple[str, str]]:
    """What the bar shows on this screen: the specific keys first, then the global ones.

    `traduz` is a label -> text function. Without it, the labels come out as they
    are — which is what the key tests want, and what keeps this module knowing
    nothing about languages.

    `rolar` are the keys that scroll a screen taller than the terminal. A
    paginated list always shows its own instead.
    """
    if traduz is None:
        def traduz(etiqueta: str) -> str:
            return etiqueta

    entries: list[tuple[str, str]] = []
    for candidate in extra:
        if candidate.shown:
            entries.append((candidate.key or "enter", traduz(candidate.label)))
    entries += [(k.key, traduz(k.label)) for k in (PAGING if paging else rolar)]
    for candidate in GLOBAL:
        if candidate.shown:
            entries.append((candidate.key, traduz(candidate.label)))
    return entries


def check(extra: tuple[Key, ...]) -> None:
    """Raises if a screen's keys collide with each other or with the globals."""
    seen: set[str] = set()
    for candidate in extra:
        if not candidate.key:
            continue
        if candidate.key in seen:
            raise KeyConflict(
                f"a tecla {candidate.key!r} está atribuída duas vezes no mesmo ecrã"
            )
        if candidate.key in RESERVED:
            raise KeyConflict(
                f"a tecla {candidate.key!r} é global ({candidate.act.value}) "
                "e não pode ser reatribuída por um ecrã"
            )
        seen.add(candidate.key)


#: How many help rows are valid on any screen. The sentence that counts them
#: derives from here, instead of having the number written by hand.
GLOBAL_ROWS = 6


def describe(extra: tuple[Key, ...] = (), paging: bool = False) -> list[tuple[str, str]]:
    """Contextual help: only the keys valid here, with Enter explained."""
    rows: list[tuple[str, str]] = []
    for candidate in extra:
        rows.append((candidate.key or "enter", candidate.label or candidate.act.value))
    if paging:
        rows += [(k.key, k.label) for k in PAGING]
    #: A screen that gives enter a name (`continue`, `write`) has already explained
    #: it; the generic line came next and said the same thing twice.
    ja_explicado = any(k == "enter" for k, _ in rows)
    rows += [
        *([] if ja_explicado else [("enter", L(
            "a acção principal deste ecrã", "this screen's main action",
            "l'action principale de cet écran"))]),
        ("v", L("voltar um nível", "go back one level",
                "revenir d'un niveau")),
        ("i", L("voltar ao início", "back to the home screen",
                "retour à l'accueil")),
        ("/", L("procurar exercícios, conceitos e páginas",
                "search exercises, concepts and pages",
                "chercher exercices, concepts et pages")),
        ("?", L("esta ajuda", "this help", "cette aide")),
        ("q", L("sair do ft42", "quit ft42", "quitter ft42")),
        ("1-9", L("escolher da lista", "pick from the list",
                  "choisir dans la liste")),
    ]
    return rows
