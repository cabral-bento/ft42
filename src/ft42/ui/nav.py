"""Pilha de navegação.

O CLI antigo não tinha "voltar": sair de um exercício terminava a sessão. Aqui a
navegação é uma pilha, por isso `v` funciona de qualquer profundidade e `i`
volta ao início — e nenhum ecrã pode ser um beco sem saída.

O invariante que importa, e que um teste verifica a partir de cada ecrã: a
partir de qualquer sítio, carregar `v` o número de vezes necessário chega sempre
ao início.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING, Protocol

from . import keys
from .screen import Canvas

if TYPE_CHECKING:  # pragma: no cover
    from ..app import Context


class Outcome(Enum):
    """O que fazer depois de uma tecla."""

    STAY = auto()
    """Redesenhar o mesmo ecrã."""
    PUSH = auto()
    """Entrar num ecrã novo."""
    POP = auto()
    """Voltar um nível."""
    REPLACE = auto()
    """Trocar o ecrã actual por outro, sem crescer a pilha.

    É o que a escolha da língua precisa: ela é o **primeiro** ecrã de quem
    chega, e depois de escolher não deve continuar debaixo do menu — senão o
    `i` (início) voltava à escolha da língua para sempre.
    """
    HOME = auto()
    """Voltar ao início, esvaziando a pilha."""
    QUIT = auto()


@dataclass(frozen=True, slots=True)
class Step:
    outcome: Outcome
    screen: "Screen | None" = None
    message: str = ""
    """Uma linha a mostrar no ecrã seguinte, para confirmar o que aconteceu."""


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


class Screen(Protocol):
    """Contrato de um ecrã. Todos têm a mesma assinatura, de propósito."""

    crumb: str
    """O nome deste ecrã nas migalhas."""

    def extra_keys(self) -> tuple[keys.Key, ...]:
        """Teclas específicas deste ecrã, além das globais."""
        ...

    def paginated(self) -> bool:
        """Se a barra deve mostrar as teclas de página."""
        ...

    def wants_text(self) -> bool:
        """Se o que se escreve neste ecrã é conteúdo, não uma tecla."""
        ...

    def draw(self, ctx: "Context", canvas: Canvas) -> None:
        """Escreve o corpo do ecrã no canvas."""
        ...

    def on_key(self, ctx: "Context", action: keys.Act | int) -> Step:
        """Responde a uma tecla já traduzida."""
        ...

    def on_text(self, ctx: "Context", text: str) -> Step:
        """Recebe texto escrito, quando `wants_text` é verdadeiro."""
        ...


class Base:
    """Implementação comum, para um ecrã só escrever o que lhe é próprio."""

    crumb = "crumb.ecra"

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

    def on_text(self, ctx: "Context", text: str) -> Step:  # pragma: no cover
        return STAY


class Stack:
    """A pilha. O fundo é sempre o início e nunca se remove."""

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
        """Volta um nível. No início, não faz nada — nunca esvazia a pilha."""
        if len(self._stack) > 1:
            self._stack.pop()

    def replace(self, screen: Screen) -> None:
        """Troca o ecrã do topo. A pilha não cresce nem esvazia."""
        self._stack[-1] = screen

    def home(self) -> None:
        del self._stack[1:]

    def at_root(self) -> bool:
        return len(self._stack) == 1

    def apply(self, step: Step) -> bool:
        """Aplica um passo. Devolve False quando é para sair."""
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
