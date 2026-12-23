"""The exercise tracks. The only table of them: a new track is a line here.

A track is not the first part of an exercise's id. The id never changes, because
progress is stored by it, and one track can take ids of more than one prefix.
What needs to know an exercise's track asks `do_id`, and never cuts the id.

An id of no track is an error. It used to go, in silence, to the shell grader.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from pathlib import Path

from . import ordem
from .idioma import L

#: The same as `content.DEFAULT_PACKS`: `content` asks for the curriculum, which
#: asks for this table.
PACKS = Path(__file__).resolve().parents[1] / "packs"


class TrilhoDesconhecido(ValueError):
    """An error in the content or in the code, not a user error."""


@dataclass(frozen=True, slots=True)
class Trilho:
    nome: str
    """Of the track, in the menu, in `--track` and in the saved session."""
    prefixos: tuple[str, ...]
    """What its ids start with, before the `/`."""
    carregador: str
    """`module:function`, inside `core/`. As text because the packs' modules
    may ask for this table, and because no track should cost what another needs."""
    corretor: str
    """`module:class`, inside `core/`."""
    lingua: str
    """The one a project's path matches against the project's."""
    icone: str
    """The mark of its line in the menu, in the theme that has them."""
    em_ficheiro: bool = True
    """Answered in a file, in the learner's editor. The others are answered on
    the exercise's screen, with a command."""

    @property
    def titulo(self) -> str:
        """Catalogue key, and not a word: the menu follows the language."""
        return f"menu.{self.nome}"

    @property
    def detalhe(self) -> str:
        return f"menu.detalhe.{self.nome}"

    def carrega(self) -> list:
        """The exercises, in the order of study."""
        return _de(self.carregador)()

    def arquivados(self) -> frozenset[str]:
        """The ids taken out of the lists (`core/ordem.py`)."""
        return frozenset(ordem.le(PACKS, self.nome).arquivados)

    def itens(self, exercicios: list) -> list:
        """The same as items of the curriculum."""
        return _de(self.carregador.partition(":")[0] + ":as_items")(exercicios)

    def corrige(self, exercicio):
        """The grader of one of its exercises."""
        return _de(self.corretor)(exercicio)


TRILHOS = (
    Trilho("shell", ("shell",), "shellpack:load_shell_pack",
           "shellex:ShellRunner", "shell", "$_", em_ficheiro=False),
    Trilho("make", ("make",), "makepack:load_make_pack",
           "makeex:MakeRunner", "make", "=>"),
    Trilho("exame", ("exame",), "cpack:load_c_pack",
           "cex:CRunner", "c", "{}"),
    Trilho("python", ("python",), "pyex:load_py_pack",
           "pyex:PyRunner", "python", ">>"),
)

_POR_NOME = {t.nome: t for t in TRILHOS}
_POR_PREFIXO = {p: t for t in TRILHOS for p in t.prefixos}


def _de(sitio: str):
    modulo, _, nome = sitio.partition(":")
    return getattr(import_module(f".{modulo}", __package__), nome)


def _desconhecido(que: str) -> TrilhoDesconhecido:
    ha = ", ".join(_POR_NOME)
    return TrilhoDesconhecido(L(
        f"'{que}' não é de nenhum trilho ({ha})",
        f"'{que}' belongs to no track ({ha})",
        f"'{que}' n'appartient à aucune piste ({ha})"))


def do_nome(nome: str) -> Trilho:
    """The track with this name."""
    if nome not in _POR_NOME:
        raise _desconhecido(nome)
    return _POR_NOME[nome]


def procura(ident: str) -> Trilho | None:
    """The track an exercise is from, or `None`: for what is not always one."""
    prefixo, barra, _ = ident.partition("/")
    return _POR_PREFIXO.get(prefixo) if barra else None


def chave(ident: str) -> str:
    """For a list that mixes tracks: sorts by track, and leaves each one in the
    order it already had. What is of no track, a concept, goes by its id."""
    trilho = procura(ident)
    return trilho.nome if trilho else ident


def do_id(ident: str) -> Trilho:
    """The track an exercise is from."""
    trilho = procura(ident)
    if trilho is None:
        raise _desconhecido(ident)
    return trilho
