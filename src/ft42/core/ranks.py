"""What ft42 has for each exam rank, in one table.

The exams of ranks 03 to 05 are in Python today, and the exercises ft42 has with
those numbers are in C, from the old curriculum. They stay, and they say so
wherever they show up: who trains for rank 03 with them trains the wrong
language. No exam ever draws one of them.

The exercises for the Python exams are the `exame-py/` ones. A rank opens by
itself when each of its levels has enough of them; until then they are in no
list, no total and no exam.

The words are in `idioma.py`. The levels of the C ranks are not written here:
they are counted from the ids.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from .idioma import t

PY = "exame-py"
"""What the id of a Python exam exercise starts with."""


@dataclass(frozen=True)
class Rank:
    numero: str
    lingua: str
    """What its exam is in: `c`, `python`, or empty when nobody can say."""
    exame: bool = False
    """Whether ft42 has an exam for it, whatever the exercises. The Python ones
    open by the count: ask `com_exame`."""
    minutos: int = 180
    fila: tuple[str, ...] = ()
    """What to solve first, in this order, before the rest of the track."""
    niveis: int = 0
    """How many levels its exam has; 0 is as many as the ids say."""
    minimo: int = 3
    """How many exercises each level needs for the exam to open."""


#: Functions, going through a list, splitting and counting, refusing bad values,
#: and at last whole sequences. By id, the track would start at printing.
_PYTHON = tuple(f"python/{n}" for n in (
    "136", "143", "150",
    "079", "067", "085",
    "096", "102", "048", "060", "129",
    "169", "090", "178",
    "146", "135", "212",
))

RANKS: tuple[Rank, ...] = (
    Rank("01", "c"),
    Rank("02", "c", exame=True),
    #: 42 publishes neither the levels nor the time: our best estimate.
    Rank("03", "python", fila=_PYTHON, niveis=6),
    Rank("04", "python", fila=_PYTHON, niveis=4),
    Rank("05", "python", fila=_PYTHON, niveis=3),
    Rank("06", ""),
)

MINI_SERV = "exame/060-mini_serv"


def do(numero: str) -> Rank | None:
    """The rank with this number, or `None`."""
    return next((r for r in RANKS if r.numero == numero), None)


def em_python(eid: str) -> bool:
    """Whether it is one of the Python exam exercises."""
    return eid.startswith(f"{PY}/")


def nivel(eid: str) -> int:
    """The level in the exam: `exame/021-union` is of level 1 of rank 02.

    Not `exercise.level`, which is the rung on the ladder of concepts.
    """
    return int(eid.partition("/")[2][2])


def lista(numero: str) -> str:
    """Where a rank's exam draws from, as `Context.track` takes it."""
    rank = do(numero)
    return f"{PY if rank and rank.lingua == 'python' else 'exame'}/{numero}"


def lista_de(eid: str) -> str:
    """The rank's list this exercise is in: `exame/02`. Empty if in none."""
    trilho, _, resto = eid.partition("/")
    return f"{trilho}/{resto[:2]}" if trilho in ("exame", PY) else ""


def com_exame(ids: Iterable[str]) -> frozenset[str]:
    """The ranks with an exam to take, given the exercises there are."""
    quantos = Counter((lista_de(eid), nivel(eid)) for eid in ids
                      if em_python(eid))
    return frozenset(
        r.numero for r in RANKS if r.exame or r.niveis and all(
            quantos[lista(r.numero), n] >= r.minimo
            for n in range(1, r.niveis + 1)))


def antigo(eid: str) -> bool:
    """Whether it is a C exercise of a rank whose exam is not in C any more."""
    trilho, _, resto = eid.partition("/")
    rank = do(resto[:2]) if trilho == "exame" else None
    return rank is not None and rank.lingua != "c"


def marca(eid: str, lang: str) -> str:
    """What an old exercise carries next to its name; empty in the others."""
    return t("rank.antigo", lang) if antigo(eid) else ""


def aviso(rank: Rank, lang: str, aberto: bool = False) -> str:
    """What to know before training for this rank, in two lines. Empty in 02.

    `aberto`: whether ft42 has its exam (`com_exame`)."""
    if rank.exame:
        return ""
    if aberto:
        return t("rank.aviso.estimativa", lang)
    return t("rank.aviso." + ("01" if rank.lingua == "c"
                              else rank.lingua or "nenhuma"), lang)


def ressalva(eid: str, lang: str) -> str:
    """What the grader leaves out, where a ✔ says less than it seems to."""
    return t("rank.mini_serv", lang) if eid == MINI_SERV else ""
