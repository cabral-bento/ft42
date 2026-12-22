"""What ft42 has for each exam rank, in one table.

The exams of ranks 03 to 05 are in Python today, and the exercises ft42 has with
those numbers are in C, from the old curriculum. They stay, and they say so
wherever they show up: who trains for rank 03 with them trains the wrong
language.

The words are in `idioma.py`. The levels are not written here: they are counted
from the ids.
"""

from __future__ import annotations

from dataclasses import dataclass

from .idioma import t


@dataclass(frozen=True)
class Rank:
    numero: str
    lingua: str
    """What its exam is in: `c`, `python`, or empty when nobody can say."""
    exame: bool = False
    """Whether ft42 has an exam for it."""
    minutos: int = 180
    fila: tuple[str, ...] = ()
    """What to solve first, in this order, before the rest of the track."""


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
    Rank("03", "python", fila=_PYTHON),
    Rank("04", "python", fila=_PYTHON),
    Rank("05", "python", fila=_PYTHON),
    Rank("06", ""),
)

MINI_SERV = "exame/060-mini_serv"


def do(numero: str) -> Rank | None:
    """The rank with this number, or `None`."""
    return next((r for r in RANKS if r.numero == numero), None)


def antigo(eid: str) -> bool:
    """Whether it is a C exercise of a rank whose exam is not in C any more."""
    trilho, _, resto = eid.partition("/")
    rank = do(resto[:2]) if trilho == "exame" else None
    return rank is not None and rank.lingua != "c"


def marca(eid: str, lang: str) -> str:
    """What an old exercise carries next to its name; empty in the others."""
    return t("rank.antigo", lang) if antigo(eid) else ""


def aviso(rank: Rank, lang: str) -> str:
    """What to know before training for this rank, in two lines. Empty in 02."""
    if rank.exame:
        return ""
    return t("rank.aviso." + ("01" if rank.lingua == "c"
                              else rank.lingua or "nenhuma"), lang)


def ressalva(eid: str, lang: str) -> str:
    """What the grader leaves out, where a ✔ says less than it seems to."""
    return t("rank.mini_serv", lang) if eid == MINI_SERV else ""
