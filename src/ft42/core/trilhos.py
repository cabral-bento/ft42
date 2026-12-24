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

from . import etiquetas, ordem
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
    outros: tuple[tuple[str, str, str], ...] = ()
    """Prefixes with another language and grader: `(prefix, lingua, corretor)`.
    An exam track has exercises in C and in Python."""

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

    def temas(self) -> tuple[ordem.Tema, ...]:
        """How its order of study is cut (`core/ordem.py`); empty in none."""
        return ordem.le(PACKS, self.nome).temas

    def repete(self) -> dict[str, str]:
        """The ones that train the same as another (`core/ordem.py`)."""
        return ordem.le(PACKS, self.nome).repete

    def itens(self, exercicios: list) -> list:
        """The same as items of the curriculum, with what they gave before
        their labels were corrected (`core/etiquetas.py`)."""
        como = _de(self.carregador.partition(":")[0] + ":as_items")
        return etiquetas.davam(como(exercicios), PACKS)

    def _especie(self, ident: str) -> tuple[str, str]:
        prefixo = ident.partition("/")[0]
        return next(((lingua, corretor) for p, lingua, corretor in self.outros
                     if p == prefixo), (self.lingua, self.corretor))

    def lingua_de(self, ident: str) -> str:
        """The language of one of its exercises."""
        return self._especie(ident)[0]

    def corrige(self, exercicio):
        """The grader of one of its exercises."""
        return _de(self._especie(exercicio.id)[1])(exercicio)


TRILHOS = (
    Trilho("shell", ("shell",), "shellpack:load_shell_pack",
           "shellex:ShellRunner", "shell", "$_"),
    Trilho("make", ("make",), "makepack:load_make_pack",
           "makeex:MakeRunner", "make", "=>"),
    Trilho("exame", ("exame", "exame-py"), "exames:load_exames",
           "cex:CRunner", "c", "{}",
           outros=(("exame-py", "python", "pyex:PyRunner"),)),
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
    order it already had. What is of no track, a concept, goes by its id.

    A Python exam exercise goes after the Python track, which teaches what it
    asks for."""
    trilho = procura(ident)
    if trilho is None:
        return ident
    lingua = trilho.lingua_de(ident)
    return trilho.nome if lingua == trilho.lingua else f"{lingua}/{trilho.nome}"


def em_ficheiro(exercicio) -> bool:
    """Whether it is answered in a file, in the learner's editor. The others
    are answered on the exercise's screen, with a command.

    Of each exercise and not of its track: the shell has both."""
    return bool(getattr(exercicio, "filename", ""))


def e_para_consertar(exercicio) -> bool:
    """Whether the file already comes with something broken in it. The code a
    C exercise starts from is there to be completed."""
    trilho = procura(exercicio.id)
    return trilho is not None and bool(getattr(exercicio, "starter", "")) \
        and trilho.lingua_de(exercicio.id) in ("shell", "make")


def do_id(ident: str) -> Trilho:
    """The track an exercise is from."""
    trilho = procura(ident)
    if trilho is None:
        raise _desconhecido(ident)
    return trilho
