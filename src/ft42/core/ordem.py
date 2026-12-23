"""The order of study of each track, and what was taken out of it.

`packs/ordem/<track>.toml` has the ids, one by one. The order used to be the id
itself, and moving an exercise meant another id: whoever had solved it would
lose it. An id never changes and is never used again.

`arquivados` are the ones that left the lists and the totals. They are still
loaded, because having solved one still counts for what the learner knows.

What the file has besides `ordem` and `arquivados` is not read here: the phases
of the path go in the same file.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .idioma import L
from .toml import tomllib


class OrdemError(ValueError):
    """An error in the content, not a user error."""


@dataclass(frozen=True, slots=True)
class Ordem:
    ids: tuple[str, ...] = ()
    arquivados: tuple[str, ...] = ()


def le(packs: Path, trilho: str) -> Ordem:
    """A track's order. Empty when these packs do not have one: the tests' do
    not, and then it is the one of the ids."""
    ficheiro = packs / "ordem" / f"{trilho}.toml"
    if not ficheiro.is_file():
        return Ordem()
    try:
        dados = tomllib.loads(ficheiro.read_text(encoding="utf-8"))
        ordem = Ordem(*(_ids(dados, campo) for campo in ("ordem", "arquivados")))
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
    return ordem


def _ids(dados: dict, campo: str) -> tuple[str, ...]:
    valor = dados.get(campo)
    if not isinstance(valor, list) \
            or not all(isinstance(v, str) for v in valor):
        raise ValueError(L(f"'{campo}' tem de ser uma lista de ids",
                           f"'{campo}' must be a list of ids",
                           f"'{campo}' doit être une liste d'ids"))
    return tuple(valor)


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
