"""What to do again today: the one rule, from the attempts already on record.

What comes back is a subject and not an exercise: a theme (`core/ordem.py`), or
what an exercise teaches first when it is in none. It is learned with three
exercises solved, and comes back three times, further and further apart.

Nothing here reads the clock, the database or the screen, and nothing is kept:
the queue is worked out again from the history each time.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import chain

from . import trilhos
from .a_seguir import por_ordem
from .ordem import Tema
from .progress import SOLUCAO

#: Days until each return. After the last one, the subject is out for good.
INTERVALOS = (2, 7, 21)
#: Different exercises solved, for a subject to be learned.
APRENDIDA = 3
#: How many a day, for whoever chose nothing.
LIMITE = 3


@dataclass(frozen=True, slots=True)
class Materia:
    niveis: Mapping[str, int]
    """Its exercises, in order, and the level of each."""
    novos: tuple[str, ...] = ()
    """The ones that may come still unsolved. None of an exam: they are kept
    for the rehearsal."""


def materias(exercicios: Sequence, temas: Sequence[Tema]) -> list[Materia]:
    """The subjects of a track, given what is in its lists: an archived one is
    not, and counts for nothing here."""
    niveis = {e.id: e.level for e in exercicios}
    com_tema = {i for t in temas for i in t.ids}
    ensinam: dict[str, dict[str, int]] = defaultdict(dict)
    for e in exercicios:
        if e.id not in com_tema:
            #: One that teaches nothing is a subject of its own.
            ensinam[(*e.teaches, e.id)[0]][e.id] = e.level
    return [m for m in (
        *(Materia({i: niveis[i] for i in t.ids if i in niveis},
                  tuple(i for i in t.base if i in niveis
                        and trilhos.do_id(i).nome != "exame"))
          for t in temas), *map(Materia, ensinam.values())) if m.niveis]


def fila(tentativas: Iterable[Mapping], reveladas: Iterable[Mapping],
         materias: Sequence[Materia], dia: date, limite: int = LIMITE,
         dias_ate_exame: int | None = None) -> list[str]:
    """The exercises to do again on `dia`, in order; empty when there are none.

    `tentativas` and `reveladas` are the rows of `attempts` and `revealed`, as
    `Progress.export` gives them. A day is the learner's, on this computer's
    clock. What is dated after `dia` was written by a clock that was wrong.
    """
    exame = None if dias_ate_exame is None \
        else dia + timedelta(days=dias_ate_exame)
    de = {i: n for n, m in enumerate(materias) for i in m.niveis}
    vistas = {r["exercise"]: em for r in reveladas if (em := [
        v for v in (r["at"], r["last_at"])
        if v is not None and date.fromtimestamp(v) <= dia])}

    dias: dict[int, dict[date, set[str]]] = defaultdict(dict)
    passou: dict[str, float] = {}
    certos: dict[str, float] = {}
    hoje, revistos = set(), set()
    #: By the hour and not as they were written: an import adds old ones.
    for t in sorted(tentativas, key=lambda t: t["at"]):
        quando, eid = date.fromtimestamp(t["at"]), t["exercise"]
        if quando > dia:
            break
        rever = t["origin"] == "review"
        if quando == dia:
            hoje.add(eid)
            if rever:
                revistos.add(eid)
        if eid not in de:
            continue
        sozinho = t["passed"] and _sozinho(
            t, quando, vistas.get(eid, ()), passou.get(eid, 0))
        if t["passed"]:
            passou[eid] = t["at"]
        if sozinho or rever:
            #: A day with nothing right in it is one when the review failed.
            certos_do_dia = dias[de[eid]].setdefault(quando, set())
            if sozinho:
                certos[eid] = t["at"]
                certos_do_dia.add(eid)

    refazer = {i: max(vistas[i]) for i in de if i in vistas
               and certos.get(i, 0) <= max(vistas[i])}
    voltas = {n: volta for n, dela in dias.items() if (volta := _volta(
        dela, len(materias[n].niveis), exame)) and volta <= dia}
    escolhidos: dict[int, str] = {}
    for n, ids in chain(
            ((de[i], (i,)) for i in sorted(refazer, key=refazer.get)
             if date.fromtimestamp(refazer[i]) < dia),
            ((n, _da_materia(materias[n], passou, certos, vistas))
             for n in sorted(voltas, key=lambda n: (voltas[n], n)))):
        livres = [i for i in ids if i not in hoje]
        if livres:
            escolhidos.setdefault(n, livres[0])
    return list(escolhidos.values())[:max(0, limite - len(revistos))]


def _sozinho(tentativa: Mapping, quando: date, vistas: Iterable[float],
             antes: float) -> bool:
    """Whether it was solved without the solution seen that same day. `antes`
    is when it was solved before.

    shortcut: only the first and the last time it was seen are on record. In
    between, `help` says it was seen and not when, and that one does not count.
    """
    if not vistas:
        return tentativa["help"] != SOLUCAO
    ate = [v for v in vistas if v <= tentativa["at"]]
    if any(date.fromtimestamp(v) == quando for v in ate):
        return False
    return tentativa["help"] != SOLUCAO or any(v > antes for v in ate)


def _volta(dias: Mapping[date, set[str]], quantos: int,
           exame: date | None) -> date | None:
    """When a subject comes back. `None` before it is learned, and after the
    last return. `dias` has, in order, what was solved in each day; nothing,
    in one when the review only failed."""
    primeiros: set[str] = set()
    regressos, volta = 0, None
    for dia, certos in dias.items():
        if volta is None:
            primeiros |= certos
            if len(primeiros) < min(APRENDIDA, quantos):
                continue
        elif dia < volta:
            continue
        elif not certos:
            volta = dia + timedelta(days=1)
            continue
        else:
            regressos += 1
            if regressos == len(INTERVALOS):
                return None
        espera = INTERVALOS[regressos]
        if exame is not None and dia < exame:
            #: A fifth of what is left. Once the exam is over, as without one.
            espera = max(1, min(espera, (exame - dia).days // 5))
        volta = dia + timedelta(days=espera)
    return volta


def _da_materia(materia: Materia, passou: Mapping[str, float],
                certos: Mapping[str, float],
                vistas: Mapping[str, list[float]]) -> list[str]:
    """What to do of a subject, the best first: a new one, no harder than what
    was solved there; or else the one solved the longest ago."""
    dela = [i for i in materia.niveis if i in certos]
    topo = max(materia.niveis[i] for i in dela)
    return [*por_ordem([[i for i in materia.novos
                         if materia.niveis[i] <= topo]],
                       feito=passou, nunca=vistas),
            *sorted(dela, key=certos.get)]
