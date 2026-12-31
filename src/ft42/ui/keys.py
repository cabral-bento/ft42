"""Single key table.

The same keys mean the same thing on every screen, and in the three languages:
the letter is the initial of the **English** word, and only what is written next
to it is translated. That seems obvious and is exactly what the old CLI did not
do: inside an exercise you used `:pista`, in the menu you used numbers, and
those were two grammars for the same tool.

The rule is mechanical: a key can only have one meaning, and a screen cannot
reassign a global key. A test checks both, so a conflict fails the suite instead
of confusing someone in the middle of an exercise.

`LETRAS` is the only place where a letter is written. A screen, a sentence or a
help line that names a key asks for it here, by what it does.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ..core.idioma import L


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
    HINT = "hint"
    LIBRARY = "library"
    SKIP = "skip"
    EDIT = "edit"
    FILTER = "filter"
    TEST = "test"
    FINISH = "finish"
    CONFIRM = "confirm"
    """Yes to the question just asked. Nothing that ends or marks something
    happens without it, and it is only a key while the question is in sight."""
    DECLARE = "declare"
    """Declare that you already know a concept.

    It no longer unlocks anything — nothing is locked. It adjusts the ladder,
    removes the warning from the exercise and changes what `enter` proposes next.
    """


#: The examshell's words, whole, on the screen of an exercise. Its keys do the
#: same; `finish` is one of them.
CORRIGE = ("grademe", "grade")
SALTA = ("next", "skip", "seguinte", "suivant")
ENUNCIADO = ("subject", "enunciado", "sujet", "énoncé")
ESTADO = ("status",)
SAI = ("quit", "exit", "sair", "quitter")
#: One letter graded too, until the screens took the place of that prompt.
CORRIGIA = "g"

#: What is typed for each action. All of them end with enter, so ending an exam
#: can be a whole word: one letter alone never ends it.
LETRAS: dict[Act, str] = {
    Act.DEFAULT: "",
    Act.BACK: "b",
    Act.HOME: "m",
    Act.SEARCH: "/",
    Act.HELP: "?",
    Act.QUIT: "q",
    Act.NEXT_PAGE: "n",
    Act.PREV_PAGE: "p",
    Act.HINT: "h",
    Act.SKIP: "s",
    Act.LIBRARY: "l",
    Act.EDIT: "e",
    Act.DECLARE: "k",
    Act.FILTER: "f",
    Act.TEST: "t",
    Act.FINISH: "finish",
    Act.CONFIRM: "y",
}

#: The same, for the sentences of the catalog: `{k_back}` is the letter.
NAS_FRASES = {f"k_{act.value}": letra for act, letra in LETRAS.items()}

#: The keys until version 2.0.0, which were Portuguese initials. The ones that
#: got another meaning (`b`, `l`, `s`) do that one, and none of those throws
#: anything away; these do nothing, and the screen says which one it is now.
ANTIGAS: dict[str, Act] = {
    "v": Act.BACK,
    "i": Act.HOME,
    "a": Act.PREV_PAGE,
    "j": Act.DECLARE,
    "t": Act.FINISH,
    "p": Act.HINT,
}


@dataclass(frozen=True, slots=True)
class Key:
    key: str
    act: Act
    label: str
    """What appears on the bar. Empty hides the key from the bar without disabling it."""

    @property
    def shown(self) -> bool:
        return bool(self.label)


def tecla(act: Act, label: str) -> Key:
    """The key of an action, with the name this screen gives it."""
    return Key(LETRAS[act], act, label)


#: Keys that work on any screen. The order is the bar's.
#: The labels are **catalog keys**, not words. The key bar appears on every
#: screen; leaving it in Portuguese made the language choice a half-choice.
#: Whoever draws translates at draw time.
GLOBAL: tuple[Key, ...] = (
    tecla(Act.DEFAULT, ""),          # Enter alone: the screen's obvious action
    tecla(Act.BACK, "tecla.voltar"),
    tecla(Act.HOME, "tecla.menu"),
    tecla(Act.SEARCH, "tecla.procurar"),
    tecla(Act.HELP, "tecla.ajuda"),
    tecla(Act.QUIT, "tecla.sair"),
)

#: Pagination keys, added only when there is more than one page.
PAGING: tuple[Key, ...] = (
    tecla(Act.NEXT_PAGE, "tecla.proxima"),
    tecla(Act.PREV_PAGE, "tecla.anterior"),
)

#: The same two keys when what is out of sight is text and not a list: «next»
#: read as «next exercise».
ROLAR: tuple[Key, ...] = (
    tecla(Act.NEXT_PAGE, "tecla.mais_texto"),
    tecla(Act.PREV_PAGE, "tecla.texto_acima"),
)

GLOBAL_KEYS = frozenset(k.key for k in GLOBAL if k.key)
RESERVED = GLOBAL_KEYS | frozenset(k.key for k in PAGING)

#: The two that lead nowhere from the first screen, and are not shown there.
SO_ACIMA_DO_PRIMEIRO = frozenset({Act.BACK, Act.HOME})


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
    if token.isdecimal():
        return int(token)
    for candidate in (*extra, *GLOBAL, *PAGING):
        if candidate.key and candidate.key == token:
            return candidate.act
    return None


def _globais(raiz: bool) -> list[Key]:
    return [k for k in GLOBAL if k.shown
            and not (raiz and k.act in SO_ACIMA_DO_PRIMEIRO)]


def bar(
    extra: tuple[Key, ...] = (),
    paging: bool = False,
    traduz=None,
    rolar: tuple[Key, ...] = (),
    raiz: bool = False,
) -> list[tuple[str, str]]:
    """What the bar shows on this screen: the specific keys first, then the global ones.

    `traduz` is a label -> text function. Without it, the labels come out as they
    are — which is what the key tests want, and what keeps this module knowing
    nothing about languages.

    `rolar` are the keys that scroll a screen taller than the terminal. A
    paginated list always shows its own instead. `raiz` is the first screen,
    with none behind it.
    """
    if traduz is None:
        def traduz(etiqueta: str) -> str:
            return etiqueta

    entries: list[tuple[str, str]] = []
    for candidate in extra:
        if candidate.shown:
            entries.append((candidate.key or "enter", traduz(candidate.label)))
    entries += [(k.key, traduz(k.label)) for k in (PAGING if paging else rolar)]
    entries += [(k.key, traduz(k.label)) for k in _globais(raiz)]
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


def _o_que_faz(act: Act) -> str:
    """What a global key does, in a whole sentence, for the help."""
    return {
        Act.BACK: L("voltar um nível", "go back one level",
                    "revenir d'un niveau"),
        Act.HOME: L("voltar ao menu", "back to the menu",
                    "retour au menu"),
        Act.SEARCH: L("procurar exercícios, conceitos e páginas",
                      "search exercises, concepts and pages",
                      "chercher exercices, concepts et pages"),
        Act.HELP: L("esta ajuda", "this help", "cette aide"),
        Act.QUIT: L("sair do ft42", "quit ft42", "quitter ft42"),
    }[act]


def globais(raiz: bool = False) -> list[tuple[str, str]]:
    """The help rows that hold on every screen; on the first one, all but the
    two that go back."""
    return [(k.key, _o_que_faz(k.act)) for k in _globais(raiz)]


def describe(extra: tuple[Key, ...] = (), paging: bool = False,
             rolar: tuple[Key, ...] = (), raiz: bool = False,
             lista: bool = True) -> list[tuple[str, str]]:
    """Contextual help: only the keys valid here, with Enter explained.

    `rolar` and `raiz` are the ones of `bar`; `lista` is whether the screen has
    numbers to choose. The last rows are the ones of `globais`.
    """
    rows: list[tuple[str, str]] = []
    for candidate in extra:
        rows.append((candidate.key or "enter", candidate.label or candidate.act.value))
    rows += [(k.key, k.label) for k in (PAGING if paging else rolar)]
    #: A screen that gives enter a name (`continue`, `write`) has already explained
    #: it; the generic line came next and said the same thing twice.
    if not any(k == "enter" for k, _ in rows):
        rows.append(("enter", L(
            "a acção principal deste ecrã", "this screen's main action",
            "l'action principale de cet écran")))
    if lista:
        rows.append(("1-9", L("escolher da lista", "pick from the list",
                              "choisir dans la liste")))
    return rows + globais(raiz)
