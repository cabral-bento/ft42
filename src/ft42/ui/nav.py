"""Navigation stack.

The old CLI had no "back": leaving an exercise ended the session. Here navigation
is a stack, so going back works from any depth, as does going to the menu — and
no screen can be a dead end.

The invariant that matters, and that a test checks from each screen: from
anywhere, going back as many times as needed always reaches home.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING, Callable, Protocol

from . import keys
from .screen import Canvas

if TYPE_CHECKING:  # pragma: no cover
    from ..app import Context


class Outcome(Enum):
    """What to do after a key."""

    STAY = auto()
    """Redraw the same screen."""
    PUSH = auto()
    """Enter a new screen."""
    POP = auto()
    """Go back one level."""
    REPLACE = auto()
    """Replace the current screen with another, without growing the stack.

    It is what the language choice needs: it is the **first** screen for a
    newcomer, and after choosing it should not stay beneath the menu — otherwise
    going home went back to the language choice forever.
    """
    HOME = auto()
    """Go back home, emptying the stack."""
    QUIT = auto()


@dataclass(frozen=True, slots=True)
class Pergunta:
    """What is done only if the very next key is the one that says yes.

    The loop keeps it, and not the screen: with any other key, on any screen,
    it is forgotten, and nothing happens because of a yes given to a question
    that is no longer in sight.
    """

    rotulo: str
    """What saying yes does, for the key bar. A catalog key."""
    sim: "Callable[[Context], Step]"


@dataclass(frozen=True, slots=True)
class Step:
    outcome: Outcome
    screen: "Screen | None" = None
    message: str = ""
    """A line to show on the next screen, to confirm what happened."""
    topo: bool = False
    """Scroll back to the top before drawing: what is new is up there."""
    pergunta: Pergunta | None = None
    """What `message` asks, when it is a question."""
    tecla: str = ""
    """A key of the bar, typed where the screen was reading an answer: the loop
    does with it what it does with any other."""


STAY = Step(Outcome.STAY)
POP = Step(Outcome.POP)
HOME = Step(Outcome.HOME)
QUIT = Step(Outcome.QUIT)


def push(screen: "Screen") -> Step:
    return Step(Outcome.PUSH, screen)


def replace(screen: "Screen", message: str = "") -> Step:
    return Step(Outcome.REPLACE, screen, message)


def stay(message: str = "") -> Step:
    return Step(Outcome.STAY, message=message)


def pergunta(message: str, rotulo: str,
             sim: "Callable[[Context], Step]") -> Step:
    """Stays, and asks. `message` says which key is the yes."""
    return Step(Outcome.STAY, message=message, pergunta=Pergunta(rotulo, sim))


class Screen(Protocol):
    """A screen's contract. They all have the same signature, on purpose."""

    crumb: str
    """This screen's name in the breadcrumbs."""

    def extra_keys(self) -> tuple[keys.Key, ...]:
        """Keys specific to this screen, beyond the global ones."""
        ...

    def paginated(self) -> bool:
        """Whether the bar should show the page keys."""
        ...

    def wants_text(self) -> bool:
        """Whether what you type on this screen is content, not a key."""
        ...

    def draw(self, ctx: "Context", canvas: Canvas) -> None:
        """Writes the screen's body to the canvas."""
        ...

    def on_key(self, ctx: "Context", action: keys.Act | int) -> Step:
        """Responds to an already-translated key."""
        ...

    def on_text(self, ctx: "Context", text: str) -> Step:
        """Receives a word: the answer, or something that is not a key."""
        ...

    def outra_tecla(self, ctx: "Context", letra: str) -> str:
        """What to say about a letter that does nothing here, but does on a
        screen like this one. Empty for the usual answer."""
        ...

    def entra(self, ctx: "Context") -> Step:
        """Runs when the screen comes to the top of the stack.

        On opening and on every return to it, and never on a redraw. What a
        screen changes outside itself goes here: `draw` runs at every key.
        """
        ...


class Base:
    """Common implementation, so a screen only writes what is its own."""

    crumb = "crumb.ecra"
    enter = "tecla.abrir"
    """What enter does to the item the arrows are on."""

    def extra_keys(self) -> tuple[keys.Key, ...]:
        return ()

    def paginated(self) -> bool:
        return False

    def wants_text(self) -> bool:
        return False

    def draw(self, ctx: "Context", canvas: Canvas) -> None:  # pragma: no cover
        raise NotImplementedError

    def on_key(self, ctx: "Context", action: keys.Act | int) -> Step:
        return STAY

    def on_text(self, ctx: "Context", text: str) -> Step:
        return stay(ctx.t("erro.texto_aqui", nome=text.strip()))

    def outra_tecla(self, ctx: "Context", letra: str) -> str:
        return ""

    def entra(self, ctx: "Context") -> Step:
        return STAY

    def marcado(self, ctx: "Context", indice: int | None) -> None:
        """Before each draw: which item the arrows are on, if any."""


class Stack:
    """The stack. The bottom is always home and is never removed."""

    def __init__(self, root: Screen) -> None:
        self._stack: list[Screen] = [root]

    @property
    def current(self) -> Screen:
        return self._stack[-1]

    @property
    def depth(self) -> int:
        return len(self._stack)

    @property
    def crumbs(self) -> list[str]:
        return [screen.crumb for screen in self._stack]

    def push(self, screen: Screen) -> None:
        self._stack.append(screen)

    def pop(self) -> None:
        """Goes back one level. At home, does nothing — never empties the stack."""
        if len(self._stack) > 1:
            self._stack.pop()

    def replace(self, screen: Screen) -> None:
        """Replaces the top screen. The stack neither grows nor empties."""
        self._stack[-1] = screen

    def home(self) -> None:
        del self._stack[1:]

    def at_root(self) -> bool:
        return len(self._stack) == 1

    def apply(self, step: Step) -> bool:
        """Applies a step. Returns False when it is time to quit."""
        if step.outcome is Outcome.QUIT:
            return False
        if step.outcome is Outcome.PUSH and step.screen is not None:
            self.push(step.screen)
        elif step.outcome is Outcome.REPLACE and step.screen is not None:
            self.replace(step.screen)
        elif step.outcome is Outcome.POP:
            self.pop()
        elif step.outcome is Outcome.HOME:
            self.home()
        return True
