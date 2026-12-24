"""What comes next: the one rule, for every door that proposes an exercise.

Who asks only picks the lists, from the narrowest to the widest: what is left of
a theme, a project's, a rank's, the track, everything. Nothing here reads the
progress, the clock or the screen. A test does not let another «first one to
solve» show up anywhere else.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence


class Troco(tuple):
    """A stretch of the list that comes after it: what its themes start with,
    or what is left of one. Solving goes on in the stretch; skipping goes on in
    the whole list, or it would go round and round in a few."""


def por_ordem(listas: Iterable[Sequence[str]], depois_de: str = "", *,
              feito: Collection[str], nunca: Collection[str] = (),
              evita: Collection[str] = (),
              repete: Mapping[str, str] | None = None) -> list[str]:
    """Everything still to solve, in the order it is to be proposed.

    In the narrowest list that has `depois_de`, from there on and then from the
    start: whoever skips 003 and solves 004 is not sent back at once, and is
    not left without 003 either. The other lists go from the start, for what is
    simpler and still to do.

    When `depois_de` was skipped and not solved, its list goes first, the others
    go on from it too, and no `Troco` counts.

    `nunca` never comes: it is where the exam is. `evita` only when nothing else
    is left in any of the lists. What repeats one already solved, at the end of
    its list: whoever goes through a project gets to the end of it.
    """
    listas = [lista for lista in listas if lista]
    saltado = depois_de not in feito and any(depois_de in lista
                                             for lista in listas)
    if saltado:
        listas = [lista for lista in listas if not isinstance(lista, Troco)]
    perto = next((n for n, lista in enumerate(listas) if depois_de in lista),
                 None)
    repetidos = {i for i, outro in (repete or {}).items() if outro in feito}
    if saltado:
        #: Going on from it is the last thing: the order that is gone through
        #: is the same at every skip, or it would come back to the first one.
        listas = [_em_volta(_no_fim(lista, repetidos), depois_de) for lista in (
            listas[perto], *listas[:perto], *listas[perto + 1:])]
    else:
        if perto is not None:
            listas[perto] = _em_volta(listas[perto], depois_de)
        #: In a stretch they are left for the end of the whole list.
        listas = [[i for i in lista if i not in repetidos]
                  if isinstance(lista, Troco) else _no_fim(lista, repetidos)
                  for lista in listas]
    fora = {depois_de, *nunca, *feito}
    return _no_fim([i for i in dict.fromkeys(i for lista in listas
                                             for i in lista)
                    if i not in fora], evita)


def a_seguir(listas: Iterable[Sequence[str]], depois_de: str = "",
             **regras) -> str | None:
    """The first one of `por_ordem`; `None` when everything is solved."""
    return next(iter(por_ordem(listas, depois_de, **regras)), None)


def _no_fim(lista: Sequence[str], estes: Collection[str]) -> list[str]:
    """`sorted` keeps the order inside each half."""
    return sorted(lista, key=estes.__contains__)


def _em_volta(lista: Sequence[str], ident: str) -> Sequence[str]:
    """What is after it, and then what is before."""
    if ident not in lista:
        return lista
    onde = lista.index(ident)
    volta = (*lista[onde + 1:], *lista[:onde])
    return Troco(volta) if isinstance(lista, Troco) else volta
