"""What an exercise teaches, when its own file does not say it.

`packs/etiquetas.toml` has one table per exercise, with two fields:

- `ensina`: what it teaches, instead of the `teaches` of its file. Only for the
  55 of rank 02, imported from 42_examshell, whose file is not to be edited.
- `dava`: what it taught until 2.1.0, when correcting it took a concept away.
  ft42 does not store what a learner knows: it works it out of the solved
  exercises and of today's labels, so correcting one would change the past.
  Who solved the exercise keeps what it gave (`curriculum.Learner`). Nothing
  else looks at it: a path, a page and the `l` key go by what it teaches.

A line of `dava` is never taken out. This is read in Python only, after either
reader of the packs.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

from .idioma import L
from .toml import tomllib

FICHEIRO = "etiquetas.toml"


class EtiquetasError(ValueError):
    """An error in the content, not a user error."""


@dataclass(frozen=True, slots=True)
class Etiquetas:
    ensina: dict[str, tuple[str, ...]] = field(default_factory=dict)
    dava: dict[str, tuple[str, ...]] = field(default_factory=dict)


@lru_cache(maxsize=None)
def le(packs: Path) -> Etiquetas:
    """Empty when these packs do not have the file: the tests' do not."""
    ficheiro = packs / FICHEIRO
    if not ficheiro.is_file():
        return Etiquetas()
    try:
        dados = tomllib.loads(ficheiro.read_text(encoding="utf-8"))
    except ValueError as erro:
        raise EtiquetasError(f"{FICHEIRO}: {erro}") from erro
    lidas = Etiquetas()
    for ident, campos in dados.items():
        if not isinstance(campos, dict) or not campos \
                or not campos.keys() <= {"ensina", "dava"} \
                or not all(_conceitos(v) for v in campos.values()):
            raise EtiquetasError(L(
                f"{FICHEIRO}: {ident}: só 'ensina' e 'dava', e cada um é uma "
                "lista de conceitos",
                f"{FICHEIRO}: {ident}: only 'ensina' and 'dava', and each is "
                "a list of concepts",
                f"{FICHEIRO} : {ident} : seulement 'ensina' et 'dava', et "
                "chacun est une liste de concepts"))
        for campo, conceitos in campos.items():
            getattr(lidas, campo)[ident] = tuple(conceitos)
    return lidas


def _conceitos(valor: object) -> bool:
    return isinstance(valor, list) and bool(valor) \
        and all(isinstance(v, str) for v in valor)


def ensinam(exercicios: list, packs: Path) -> list:
    """The exercises with what they really teach."""
    ensina = le(packs).ensina
    return [replace(e, teaches=ensina[e.id]) if e.id in ensina else e
            for e in exercicios]


def davam(itens: list, packs: Path) -> list:
    """The items with what they gave before."""
    dava = le(packs).dava
    return [replace(i, gave=dava[i.id]) if i.id in dava else i for i in itens]
