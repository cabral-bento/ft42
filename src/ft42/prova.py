"""The exam in progress: one file, `.exame.json`, and one owner. Prints nothing.

It used to share `.sessao.json` with the training, and training erased it.

The exercises of every level are drawn at the start. Going up is then the same
gesture whoever makes it: two processes that pass the same exercise write the
same level, so nobody skips one and nobody needs a lock (a forgotten lock would
keep the person out of their own exam).

Everything that writes raises `OSError` and leaves the file that was there.
"""

from __future__ import annotations

import json
import random
import re
import time
from contextlib import suppress
from pathlib import Path

from . import trabalho
from .core import ranks
from .core.gravar import grava, le
from .core.idioma import L
from .core.ranks import nivel as nivel_do_exame

FICHEIRO = ".exame.json"

#: The length of an exam, when nobody says another.
MINUTOS_EXAME = ranks.do("02").minutos


class Prova:
    """An exam: what was drawn, how far it got, and when the time runs out."""

    def __init__(self, pasta: Path, *, rank: str, inicio: float, fim: float,
                 respostas: str, exercicios: list[str], nivel: int = 0,
                 acabou: float = 0, retirado: bool = False) -> None:
        self.pasta = pasta
        self.rank = rank
        self.inicio = inicio
        self.fim = fim
        self.respostas = respostas
        """The name of the folder of this exam's answers: `exam-1`."""
        self.exercicios = exercicios
        self.nivel = nivel
        """Which one it is at (index), and so how many have passed."""
        self.acabou = acabou
        """When it ended; 0 while it goes on, `fim` if the time ran out."""
        self.retirado = retirado
        """An update left its level with no exercise: it cannot go on, and it
        is nobody's doing. `em_curso` finds it out."""

    # -- reading -----------------------------------------------------------

    @classmethod
    def le(cls, pasta: Path) -> Prova | None:
        """The exam in the folder. `None` if there is none that can be read."""
        try:
            dados = json.loads(le(pasta / FICHEIRO))
        except (OSError, ValueError, RecursionError):
            return None
        if not isinstance(dados, dict):
            return None
        horas = [dados.get(campo) for campo in ("inicio", "fim", "acabou")]
        ids, nivel = dados.get("exercicios"), dados.get("nivel")
        respostas, rank = dados.get("respostas"), dados.get("rank")
        #: The whole shape, or nothing. `respostas` becomes a path where files
        #: are written: only the names given here are accepted. And the limit
        #: of the hours leaves out `NaN` and `Infinity`, which JSON reads.
        if not (all(type(h) in (int, float) and 0 <= h < 1e18 for h in horas)
                and isinstance(ids, list) and ids
                and all(isinstance(i, str) for i in ids)
                and type(nivel) is int and 0 <= nivel <= len(ids)
                and isinstance(respostas, str)
                and re.fullmatch(r"exam-[0-9]+", respostas)
                and isinstance(rank, str)):
            return None
        inicio, fim, acabou = horas
        return cls(pasta, rank=rank, inicio=inicio, fim=fim, acabou=acabou,
                   respostas=respostas, exercicios=ids, nivel=nivel,
                   retirado=dados.get("retirado") is True)

    @property
    def total(self) -> int:
        return len(self.exercicios)

    @property
    def completo(self) -> bool:
        return self.nivel >= self.total

    @property
    def actual(self) -> str:
        """The id it is at; empty when all have passed."""
        return "" if self.completo else self.exercicios[self.nivel]

    @property
    def a_decorrer(self) -> bool:
        """Nobody has ended it. The time may be over with nobody noticing."""
        return not self.acabou and not self.completo

    @property
    def restam(self) -> float:
        """Seconds until the time runs out."""
        return max(0.0, self.fim - time.time())

    @property
    def expirou(self) -> bool:
        """The time ran out before the levels did, noted down or not."""
        if self.completo or self.retirado:
            return False
        return self.acabou == self.fim if self.acabou else self.restam <= 0

    @property
    def parou(self) -> bool:
        """Over without the person ending it, noted down or not."""
        return self.expirou or self.retirado

    def a_tempo(self, quando: float) -> bool:
        """Whether an answer handed in at this hour counts.

        Another process may have given the time as over since then. After an
        exam is ended, nothing counts.
        """
        return quando < self.fim and self.acabou in (0, self.fim) \
            and not self.completo

    # -- writing -----------------------------------------------------------

    @classmethod
    def comeca(cls, ctx, pasta: Path, rank: str, minutos: float) -> Prova:
        """Draws the exercises and starts the clock.

        It takes the place of the one that was there: whoever calls has already
        seen that it is over. Its answers stay, because each exam has a folder.
        """
        niveis = por_nivel(ctx, rank)
        if not niveis:
            raise ValueError(f"no exercises for rank {rank}")
        trabalho.cria(pasta)
        respostas = _pasta_nova(pasta)
        agora = time.time()
        prova = cls(pasta, rank=rank, inicio=agora, fim=agora + minutos * 60,
                    respostas=respostas.name,
                    exercicios=[_sorteia(deste) for deste in niveis])
        try:
            prova._guarda()
        except BaseException:
            #: Just created, and empty: the next one gets the same number.
            with suppress(OSError):
                respostas.rmdir()
            raise
        return prova

    def passa(self, eid: str) -> bool:
        """`eid` was solved in time: up one level, if it is still at `eid`.

        Also with the time given as over meanwhile, like `a_tempo`: grading may
        take longer than what was left.
        """
        if not self._rele() or self.acabou not in (0, self.fim) \
                or self.actual != eid:
            return False
        antes = self.nivel, self.acabou
        self.nivel += 1
        if self.completo and not self.acabou:
            self.acabou = min(time.time(), self.fim)
        self._guarda(antes)
        return True

    def termina(self) -> None:
        """Ended by the person, before the time and the levels were over."""
        self._acaba(min(time.time(), self.fim))

    def esgota(self) -> None:
        """The time ran out; or there is nothing left to go on with."""
        self._acaba(min(time.time(), self.fim) if self.retirado else self.fim)

    def _acaba(self, quando: float) -> None:
        if self._rele() and self.a_decorrer:
            antes = self.nivel, self.acabou
            self.acabou = quando
            self._guarda(antes)

    def _rele(self) -> bool:
        """Takes how far it got from the disk, where another process may have
        moved it on. False if the exam there is another one.

        The rest does not change during an exam. With the file deleted or
        broken, the exam is the one in memory, and it is written again.
        """
        disco = Prova.le(self.pasta)
        if disco is None:
            return True
        if (disco.respostas, disco.inicio) != (self.respostas, self.inicio):
            return False
        self.nivel, self.acabou = disco.nivel, disco.acabou
        return True

    def _guarda(self, antes: tuple[int, float] | None = None) -> None:
        """Writes it whole. If it cannot, goes back to `antes` and says so."""
        try:
            grava(self.pasta / FICHEIRO, json.dumps({
                "rank": self.rank, "inicio": self.inicio, "fim": self.fim,
                "respostas": self.respostas, "exercicios": self.exercicios,
                "nivel": self.nivel, "acabou": self.acabou,
                **({"retirado": True} if self.retirado else {}),
            }, indent=1) + "\n")
        except BaseException:
            if antes is not None:
                self.nivel, self.acabou = antes
            raise


def em_curso(ctx, pasta: Path, quando: float | None = None) -> Prova | None:
    """The exam nobody has ended yet, with an exercise that exists.

    It may be over all the same: `parou` says so, and `esgota` notes it down.
    Only then can the exercise it is at be missing. With
    `quando`, also one just given as over, if by that hour it was not.
    """
    prova = Prova.le(pasta)
    if prova is None or not (
            prova.a_decorrer
            or quando is not None and prova.a_tempo(quando)):
        return None
    if prova.actual not in ctx.by_id:
        #: ft42 was updated in the middle, and the exercise is gone: another
        #: one of the same level.
        ha = _do_mesmo_nivel(ctx, prova)
        if not ha:
            prova.retirado = not prova.expirou
            return prova
        prova.exercicios[prova.nivel] = _sorteia(ha)
        #: Not stored, it is still the one this process shows, and it counts.
        with suppress(OSError):
            prova._guarda()
    return prova


def _do_mesmo_nivel(ctx, prova: Prova) -> list:
    """What can take the place of the one it is at, which is gone.

    By the level in the id, as a whole level may be gone too. A rank that
    closed meanwhile still gives what it has: an exam that began is finished.
    """
    eid = prova.actual
    lista = ranks.lista_de(eid)
    if not lista or not eid[len(lista):len(lista) + 1].isdecimal():
        niveis = por_nivel(ctx, prova.rank)
        return niveis[prova.nivel] if prova.nivel < len(niveis) else []
    comeco = eid[:len(lista) + 1]
    return [e for e in ctx.by_id.values() if e.id.startswith(comeco)
            and (e.id not in ctx.arquivados or e.id in ctx.fechados)]


def por_nivel(ctx, rank: str) -> list[list]:
    """What the rank's exam draws from, one list for each level, in order.

    With the number of levels in the table, one over it is for training only.
    """
    na_tabela = getattr(ranks.do(rank), "niveis", 0)
    niveis: dict[int, list] = {}
    for exercicio in ctx.track(ranks.lista(rank)):
        nivel = nivel_do_exame(exercicio.id)
        if not na_tabela or nivel <= na_tabela:
            niveis.setdefault(nivel, []).append(exercicio)
    return [deste for _, deste in sorted(niveis.items())]


def _sorteia(deste: list) -> str:
    """Any of this level, solved or not. Choosing the unsolved ones first ended
    up giving the last of them every time, and that is not a draw."""
    return random.choice(deste).id


def _pasta_nova(pasta: Path) -> Path:
    """`exam-1`, or the first number nobody has. Never one that was there."""
    n = 1
    while True:
        nova = pasta / f"exam-{n}"
        try:
            nova.mkdir()
            return nova
        except FileExistsError:
            n += 1


def hora(quando: float) -> str:
    try:
        return time.strftime("%H:%M", time.localtime(quando))
    except (OverflowError, OSError, ValueError):
        return "?"  # `--minutes` with a dozen digits


def tempo(segundos: float) -> str:
    """`2h05`, `40 min`: the same in the three languages. Never zero."""
    minutos = max(1, int(segundos) // 60)
    horas, resto = divmod(minutos, 60)
    return f"{horas}h{resto:02d}" if horas else f"{minutos} min"


def _onde_e_falta(prova: Prova) -> tuple[str, str]:
    return f"{prova.nivel + 1}/{prova.total}", tempo(prova.restam)


def quanto_falta(prova: Prova) -> str:
    onde, falta = _onde_e_falta(prova)
    return L(f"nível {onde}, faltam {falta}", f"level {onde}, {falta} left",
             f"niveau {onde}, reste {falta}")


def nome_do_exame(rank: str) -> str:
    return L(f"Exame do rank {rank}", f"Rank {rank} exam",
             f"Examen du rank {rank}")


def relogio(prova: Prova, no_exame: bool = True) -> tuple[str, ...]:
    """The exam on one line, from the longest form to the shortest: first the
    words go, and never one of the three things. The hour it ends is one of
    them: the time left on a screen goes stale.

    Out of the exam (`no_exame`), where the path does not say it, every form
    says whose clock it is, and the shortest keeps only the hour."""
    meio, fim = quanto_falta(prova), hora(prova.fim)
    nivel, falta = f"{prova.nivel + 1}/{prova.total}", tempo(prova.restam)
    ate = L("até ", "until ", "fin ") + fim
    de_quem = "" if no_exame else L("exame: ", "exam: ", "examen : ")
    return (f"{nome_do_exame(prova.rank)}, {meio}, {ate}", *(
        de_quem + forma for forma in (
            f"{meio}, {ate}", f"{nivel}, {meio.partition(', ')[2]}, {ate}",
            f"{nivel}, {falta}, {fim}", *([] if no_exame else [ate]))))


def resultado(prova: Prova) -> tuple[str, str]:
    """How the exam ended: the kind of band, and the words."""
    if prova.retirado:
        return "avisa", L("O exame não pode continuar, e a culpa não é tua",
                          "The exam cannot go on, and it is not your fault",
                          "L'examen ne peut pas continuer, et ce n'est pas ta "
                          "faute")
    if prova.completo:
        return "certo", L("Exame completo", "Exam complete", "Examen terminé")
    if prova.expirou:
        return "errado", L("O tempo acabou", "Time is up",
                           "Le temps est écoulé")
    return "informa", L("Terminaste o exame", "You ended the exam",
                        "Tu as mis fin à l'examen")


def _titulo(ctx, eid: str) -> str:
    return ctx.by_id[eid].title if eid in ctx.by_id else eid


def escreve_o_resultado(ctx, canvas, prova: Prova) -> None:
    """How far the exam went. No mark: nobody outside 42 knows how it is
    counted."""
    feitos = f"{prova.nivel}/{prova.total}"
    if prova.retirado:
        n = prova.nivel + 1
        canvas.text(L(
            f"O ft42 mudou, e já não tem exercícios do nível {n}.",
            f"ft42 changed, and has no level {n} exercises any more.",
            f"ft42 a changé, et n'a plus d'exercices de niveau {n}."),
            indent="  ")
    demorou = tempo((prova.acabou or prova.fim) - prova.inicio)
    canvas.text(L(f"Níveis passados: {feitos}, em {demorou}.",
                  f"Levels passed: {feitos}, in {demorou}.",
                  f"Niveaux réussis : {feitos}, en {demorou}."), indent="  ")
    if not prova.completo and not prova.retirado:
        onde = _titulo(ctx, prova.actual)
        canvas.text(L(f"Ficaste no nível {prova.nivel + 1}, em `{onde}`.",
                      f"You stopped at level {prova.nivel + 1}, at `{onde}`.",
                      f"Arrêt au niveau {prova.nivel + 1}, sur `{onde}`."),
                    indent="  ")
