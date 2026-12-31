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
from typing import Any, Callable, Protocol

from ..core.idioma import L
from . import keys
from .screen import Canvas, Faixa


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
    sim: "Callable[[Any], Step]"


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
             sim: "Callable[[Any], Step]") -> Step:
    """Stays, and asks. `message` says which key is the yes."""
    return Step(Outcome.STAY, message=message, pergunta=Pergunta(rotulo, sim))


def faz(act: keys.Act, que: str) -> str:
    """A key and what it does, for the second line of the band."""
    return f"**{keys.LETRAS[act] or 'enter'}**  {que}"


def escolhe_o_numero() -> str:
    return L("escreve o número e carrega **enter**",
             "type the number and press **enter**",
             "écris le numéro et appuie sur **enter**")


class Screen(Protocol):
    """A screen's contract. They all have the same signature, on purpose."""

    crumb: str
    """This screen's name in the breadcrumbs."""

    def faixa(self, ctx) -> Faixa:
        """What lines 3 and 4 say. Asked before `extra_keys`, at every draw."""
        ...

    def conta(self, ctx) -> str:
        """The count on the right of line 1."""
        ...

    def caminho(self, ctx, antes: "list[Screen]") -> list[str]:
        """The names of the path; `antes` are the screens between the first
        one and this."""
        ...

    def extra_keys(self) -> tuple[keys.Key, ...]:
        """Keys specific to this screen, beyond the global ones."""
        ...

    def paginated(self) -> bool:
        """Whether the bar should show the page keys."""
        ...

    def wants_text(self) -> bool:
        """Whether what you type on this screen is content, not a key."""
        ...

    def draw(self, ctx, canvas: Canvas) -> None:
        """Writes the screen's body to the canvas."""
        ...

    def on_key(self, ctx, action: keys.Act | int) -> Step:
        """Responds to an already-translated key."""
        ...

    def on_text(self, ctx, text: str) -> Step:
        """Receives a word: the answer, or something that is not a key."""
        ...

    def outra_tecla(self, ctx, letra: str) -> str:
        """What to say about a letter that does nothing here, but does on a
        screen like this one. Empty for the usual answer."""
        ...

    def entra(self, ctx) -> Step:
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
    logo = False
    """Whether the logo is drawn beside the band."""

    def faixa(self, ctx) -> Faixa:
        return Faixa(L("Escolhe da lista", "Choose from the list",
                       "Choisis dans la liste"), (escolhe_o_numero(),))

    def conta(self, ctx) -> str:
        n = ctx.solved
        s = "s" * (n != 1)
        return L(f"{n} feito{s}", f"{n} done", f"{n} fait{s}")

    def caminho(self, ctx, antes: "list[Screen]") -> list[str]:
        return [ctx.etiqueta(ecra.crumb) for ecra in (*antes, self)]

    def o_enter(self, ctx) -> str:
        """What enter does here, in the same words as the key bar."""
        return next((faz(k.act, ctx.etiqueta(k.label))
                     for k in self.extra_keys() if k.act is keys.Act.DEFAULT),
                    "")

    def a_seguir(self, ctx, exercise, nome: str = "") -> Faixa:
        """What enter opens, on the screens where it goes on with something."""
        if exercise is None:
            return Faixa(L("Já fizeste tudo o que há aqui",
                           "You have done everything there is here",
                           "Tu as déjà fait tout ce qu'il y a ici"),
                         (escolhe_o_numero(),), "certo")
        return Faixa(L("A seguir: ", "Next: ", "Ensuite : ")
                     + (nome or exercise.title), (self.o_enter(ctx),))

    def extra_keys(self) -> tuple[keys.Key, ...]:
        return ()

    def numerados(self, ctx) -> list[str]:
        """The ids of the exercises listed here, in the order of their
        numbers: the first is 1. Another thing in the list is an empty one."""
        return []

    def paginated(self) -> bool:
        return False

    def wants_text(self) -> bool:
        return False

    def draw(self, ctx, canvas: Canvas) -> None:  # pragma: no cover
        raise NotImplementedError

    def on_key(self, ctx, action: keys.Act | int) -> Step:
        return STAY

    def on_text(self, ctx, text: str) -> Step:
        return stay(ctx.t("erro.texto_aqui", nome=text.strip()))

    def outra_tecla(self, ctx, letra: str) -> str:
        return ""

    def entra(self, ctx) -> Step:
        return STAY

    def marcado(self, ctx, indice: int | None) -> None:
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
    def ecras(self) -> list[Screen]:
        return list(self._stack)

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
