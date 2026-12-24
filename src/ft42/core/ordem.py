"""The order of study of each track, and what was taken out of it.

`packs/ordem/<track>.toml` has the ids, one by one. The order used to be the id
itself, and moving an exercise meant another id: whoever had solved it would
lose it. An id never changes and is never used again.

`arquivados` are the ones that left the lists and the totals. They are still
loaded, because having solved one still counts for what the learner knows.

`[[tema]]` cuts a track in themes, each with what to start with (`base`) and what
goes deeper (`fundo`). The order comes from them: the `base` of every theme, then
the `fundo` of every theme, and at last `ordem`, for what is in no theme.

`[repete]` pairs an exercise with an earlier one that trains the same: with that
one solved, it is only proposed when nothing else is left (`core/a_seguir.py`).

What else the file has is not read here.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .idioma import L
from .toml import tomllib


#: What fits on one screen of 24x80, numbers and all.
MAX_TEMAS = 12
MAX_NOME = 40
#: The subjects of the library (`biblioteca.toml`): a theme points to one.
MAX_ASSUNTOS = 11


class OrdemError(ValueError):
    """An error in the content, not a user error."""


@dataclass(frozen=True, slots=True)
class Tema:
    pt: str
    en: str
    fr: str
    grupo: int
    """The library subject it belongs to, 1 to 11."""
    base: tuple[str, ...]
    fundo: tuple[str, ...] = ()

    @property
    def nome(self) -> str:
        return L(self.pt, self.en, self.fr)

    @property
    def ids(self) -> tuple[str, ...]:
        return (*self.base, *self.fundo)

    def parte_de(self, ident: str) -> tuple[str, ...]:
        """The part this exercise is in; empty when it is of another theme."""
        return next((p for p in (self.base, self.fundo) if ident in p), ())


@dataclass(frozen=True, slots=True)
class Ordem:
    ids: tuple[str, ...] = ()
    arquivados: tuple[str, ...] = ()
    temas: tuple[Tema, ...] = ()
    repete: dict[str, str] = field(default_factory=dict)
    """Not proposed, and the one that has to be solved for that."""


def le(packs: Path, trilho: str) -> Ordem:
    """A track's order. Empty when these packs do not have one: the tests' do
    not, and then it is the one of the ids."""
    ficheiro = packs / "ordem" / f"{trilho}.toml"
    try:
        visto = ficheiro.stat()
    except OSError:
        return Ordem()
    return _lida(ficheiro, visto.st_mtime_ns, visto.st_size)


@lru_cache(maxsize=16)
def _lida(ficheiro: Path, *_visto: int) -> Ordem:
    """Read once while it is the same file: opening ft42 asks for it at each
    list it builds."""
    try:
        dados = tomllib.loads(ficheiro.read_text(encoding="utf-8"))
        temas = _temas(dados.get("tema", []))
        ordem = Ordem((*(i for t in temas for i in t.base),
                       *(i for t in temas for i in t.fundo),
                       *_ids(dados, "ordem")), _ids(dados, "arquivados"), temas,
                      _repete(dados.get("repete", {})))
    except ValueError as erro:
        raise OrdemError(f"{ficheiro.name}: {erro}") from erro
    vezes = Counter((*ordem.ids, *ordem.arquivados))
    repetidos = [ident for ident, n in vezes.items() if n > 1]
    if repetidos:
        lista = ", ".join(repetidos)
        raise OrdemError(L(
            f"{ficheiro.name}: mais de uma vez: {lista}",
            f"{ficheiro.name}: more than once: {lista}",
            f"{ficheiro.name} : plus d'une fois : {lista}"))
    soltos = {*ordem.repete, *ordem.repete.values()} - set(ordem.ids)
    if soltos:
        lista = ", ".join(sorted(soltos))
        raise OrdemError(L(
            f"{ficheiro.name}: em 'repete' e fora da ordem: {lista}",
            f"{ficheiro.name}: in 'repete' and not in the order: {lista}",
            f"{ficheiro.name} : dans 'repete' et hors de l'ordre : {lista}"))
    return ordem


def _repete(dados: dict) -> dict[str, str]:
    """One that is repeated cannot repeat another: with a chain, or a circle,
    which one is left to propose would depend on what was solved first."""
    if not isinstance(dados, dict) \
            or not all(isinstance(v, str) for v in dados.values()) \
            or set(dados) & set(dados.values()):
        raise ValueError(L(
            "'repete' tem de ligar cada id a um que não repita outro",
            "'repete' must link each id to one that repeats no other",
            "'repete' doit lier chaque id à un qui n'en répète aucun autre"))
    return dados


def _ids(dados: dict, campo: str) -> tuple[str, ...]:
    valor = dados.get(campo)
    if not isinstance(valor, list) \
            or not all(isinstance(v, str) for v in valor):
        raise ValueError(L(f"'{campo}' tem de ser uma lista de ids",
                           f"'{campo}' must be a list of ids",
                           f"'{campo}' doit être une liste d'ids"))
    return tuple(valor)


def _temas(dados: list[dict]) -> tuple[Tema, ...]:
    if len(dados) > MAX_TEMAS:
        raise ValueError(L(f"mais de {MAX_TEMAS} temas",
                           f"more than {MAX_TEMAS} themes",
                           f"plus de {MAX_TEMAS} thèmes"))
    temas = []
    for n, tema in enumerate(dados, 1):
        nomes = [tema.get(lingua) for lingua in ("pt", "en", "fr")]
        if not all(isinstance(nome, str) and 0 < len(nome) <= MAX_NOME
                   for nome in nomes):
            raise ValueError(L(
                f"tema {n}: pt, en e fr pedem um nome, até {MAX_NOME} letras",
                f"theme {n}: pt, en and fr need a name, {MAX_NOME} letters "
                "at most",
                f"thème {n} : pt, en et fr demandent un nom, {MAX_NOME} "
                "lettres au plus"))
        grupo = tema.get("grupo")
        if type(grupo) is not int or not 1 <= grupo <= MAX_ASSUNTOS:
            raise ValueError(L(f"tema {n}: 'grupo' vai de 1 a {MAX_ASSUNTOS}",
                               f"theme {n}: 'grupo' goes from 1 to "
                               f"{MAX_ASSUNTOS}",
                               f"thème {n} : 'grupo' va de 1 à {MAX_ASSUNTOS}"))
        base = _ids(tema, "base")
        if not base:
            raise ValueError(L(f"tema {n}: 'base' está vazia",
                               f"theme {n}: 'base' is empty",
                               f"thème {n} : 'base' est vide"))
        temas.append(Tema(*nomes, grupo, base,
                          _ids(tema, "fundo") if "fundo" in tema else ()))
    return tuple(temas)


def arruma(exercicios: list, packs: Path, trilho: str) -> list:
    """The exercises in the order of study, and the archived ones after them.

    One that is in neither list goes last, by id. A test does not let that be
    released, and an exercise out of place is better than an ft42 that does not
    open.
    """
    ordem = le(packs, trilho)
    lugar = {ident: n for n, ident in enumerate(ordem.ids)}
    arquivo = {ident: n for n, ident in enumerate(ordem.arquivados)}

    def chave(exercicio) -> tuple[int, int, str]:
        ident = exercicio.id
        if ident in arquivo:
            return (2, arquivo[ident], ident)
        return (0, lugar[ident], ident) if ident in lugar else (1, 0, ident)

    return sorted(exercicios, key=chave)
