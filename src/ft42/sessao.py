"""The session: which exercises it goes through, where it is, and what is next.

One session for the menu and for `ft42 drill`. `.sessao.json`, where it is kept,
is `respostas.Sessao`; the exam in progress is `prova.py`.
"""

from __future__ import annotations

import random
import shlex
import time
from pathlib import Path

from . import respostas
from .core import ranks
from .core.idioma import L
from .core.trilhos import em_ficheiro
from .prova import Prova
from .ui import keys

#: After how many days a solved exercise comes back in review.
DIAS_REVISAO = 3


def _normaliza_rank(rank: str | None) -> str:
    rank = (rank or "02").strip()
    return f"{int(rank):02d}" if rank.isdecimal() else rank


def _conjunto(ctx, trilho: str, rank: str, actual: str = "") -> list:
    """What a session goes through. `actual` is where it is: one that is at a
    C exercise of a rank that is in Python now goes on in C."""
    do_rank = ranks.do(rank)
    if trilho == "exame" and do_rank is not None and do_rank.fila \
            and rank in ctx.com_exame and not ranks.antigo(actual):
        return [ctx.by_id[i] for i in ctx.filas(do_rank)[-1]]
    return [e for e in ctx.track(_lista(trilho, rank)) if em_ficheiro(e)]


def _lista(trilho: str, rank: str) -> str:
    return f"exame/{rank}" if trilho == "exame" else trilho


def _e_da_sessao(ctx, sessao: respostas.Sessao, conjunto: list,
                 exercicio) -> bool:
    """Whether the session can be at this one: it is in its list, or was
    there until it was archived."""
    return exercicio is not None and (
        exercicio in conjunto or ctx.arquivado_de(
            _lista(sessao.trilho or "exame", _normaliza_rank(sessao.rank)),
            exercicio))


def _resolvido(ctx, exercicio) -> bool:
    return ctx.progress.stats(exercicio.id).solved


def proximo(ctx, sessao: respostas.Sessao, conjunto: list, depois_de=None):
    """The next exercise, according to the mode. `None` when there are no more.

    Never the one the exam is at: that one is done in the exam. What could not
    be graded here only comes when nothing else is left.
    """
    if sessao.modo not in ("revisao", "fraquezas", "aleatorio"):
        depois = depois_de.id if depois_de else ""
        ids = [e.id for e in conjunto]
        #: As in the menu, without leaving what the session goes through.
        #: The rank is the list's: the session of another folder has its own,
        #: or none.
        return ctx.propoe(
            ctx.filas(ranks.do(ranks.lista_de(ids[-1]).partition("/")[2]))
            if ids and ranks.em_python(ids[-1])
            else (ctx.parte(depois), ids), depois)
    fora = {ctx.no_exame()} | ({depois_de.id} if depois_de else set())
    return _escolhe(ctx, sessao, conjunto, fora | ctx.por_avaliar) \
        or _escolhe(ctx, sessao, conjunto, fora)


def _escolhe(ctx, sessao: respostas.Sessao, conjunto: list, fora: set[str]):
    """The modes that answer something else: what to do again, what is weak,
    and any one."""
    if sessao.modo == "revisao":
        limite = time.time() - DIAS_REVISAO * 86400
        candidatos = []
        for lugar, e in enumerate(conjunto):
            quando = ctx.progress.last_pass(e.id)
            if quando is not None and quando < limite and e.id not in fora:
                stats = ctx.progress.stats(e.id)
                candidatos.append((-stats.failures, quando, lugar, e))
        return min(candidatos)[3] if candidatos else None

    if sessao.modo == "fraquezas":
        ids = [e.id for e in conjunto]
        fracos = {s.exercise for s in ctx.progress.weakest(10, ids)}
        conceitos = {c for e in conjunto if e.id in fracos for c in e.teaches}
        candidatos = [e for e in conjunto
                      if set(e.teaches) & conceitos
                      and not _resolvido(ctx, e) and e.id not in fora]
        return candidatos[0] if candidatos else None

    por_fazer = [e for e in conjunto
                 if not _resolvido(ctx, e) and e.id not in fora]
    return random.choice(por_fazer) if por_fazer else None


class Corrida:
    """The running session: the current exercise and how you move to the next.

    `actual` can be one the session did not choose: `--grade` and `--watch`
    follow what is in `subject/`, which the menu also changes. That one is
    graded like the others, and does not move the session.

    With `prova`, it is the exam's: its folder, its levels, and no help. The
    session of the training is not touched.
    """

    def __init__(self, ctx, sessao: respostas.Sessao, conjunto: list, actual,
                 prova: Prova | None = None) -> None:
        self.ctx = ctx
        self.sessao = sessao
        self.conjunto = conjunto
        self.actual = actual
        self.prova = prova
        self.inicio = time.monotonic()
        self.pasta = getattr(ctx, "pasta", sessao.pasta)
        """ft42's folder when this began: `segue_a_pasta` compares."""
        self.por_gravar = False
        """This one passed in the exam, and only writing it down is missing."""
        self.ditos: list[str] | None = None
        """What there is to say, for a screen to show. Without it, printed."""

    @property
    def da_sessao(self) -> bool:
        return self.prova is None and self.actual.id == self.sessao.actual

    @property
    def alvo(self) -> Path:
        """Where the answer is: where the `subject.txt` in sight says."""
        if self.prova is not None:
            return respostas.resposta(self.sessao.pasta, self.actual,
                                      self.prova.respostas)
        visto = respostas.em_subject(self.sessao.pasta)
        if visto is not None and visto[0] == self.actual.id:
            return visto[1]
        return respostas.resposta(self.sessao.pasta, self.actual)

    def muda_para(self, exercicio) -> None:
        """The session moves to this exercise."""
        alvo = respostas.resposta(self.sessao.pasta, exercicio)
        if self.sessao.modo == "revisao" \
                and not respostas._ja_a_rever(self.ctx, self.sessao, exercicio):
            #: Before noting it down: cut in between, the next time finds no
            #: answer to put aside, instead of one that passes by itself.
            lado = respostas._comeca_do_zero(exercicio, alvo)
            if lado is not None:
                #: At once: what comes next writes, and the disk may be full.
                self._diz_onde_ficou(lado)
            if alvo.parent.is_dir():
                respostas.poe_os_iniciais(exercicio, alvo)
            self.sessao.revista, self.sessao.desde = exercicio.id, time.time()
        self.sessao.actual = exercicio.id
        self.sessao.guarda()
        self.abre(exercicio)

    def diz(self) -> str:
        """What was left to say, once."""
        ditos, self.ditos = self.ditos, []
        return "\n\n".join(ditos or ())

    def _diz_onde_ficou(self, lado: Path) -> None:
        if self.ditos is not None:
            self.ditos.append(L(
                f"Rever é fazer de novo. A tua resposta antiga está em `{lado}`.",
                f"Reviewing is doing it again. Your old answer is in `{lado}`.",
                f"Réviser, c'est refaire. Ton ancienne réponse est dans "
                f"`{lado}`."))
            return
        onde = shlex.quote(str(lado))
        print(" " + self.ctx.palette.amber(L(
            f"Rever é fazer de novo. A tua resposta antiga está em\n   {onde}",
            f"Reviewing is doing it again. Your old answer is in\n   {onde}",
            f"Réviser, c'est refaire. Ton ancienne réponse est dans\n   "
            f"{onde}")))

    def abre(self, exercicio) -> None:
        """Puts the exercise in `subject/`, if it is not there already."""
        if exercicio is not self.actual:
            self.actual = exercicio
            self.inicio = time.monotonic()
        pasta = self.sessao.pasta
        de = self.prova.respostas if self.prova else "rendu"
        if not respostas.preparado(pasta, exercicio,
                         respostas.resposta(pasta, exercicio, de)):
            onde = respostas.prepara(self.ctx, pasta, exercicio, de)
            if onde is not None and self.ditos is not None:
                self.ditos.append(respostas.guardada(onde))
            elif onde is not None:
                print(" " + self.ctx.palette.amber(respostas.guardada(onde)))

    def _muda_de_pasta(self) -> bool:
        """The answers may have changed folder in another terminal, and what
        was written from then on in the old one would not be seen again. Not
        with an exam running: then it does not change."""
        nova = getattr(self.ctx, "pasta", self.pasta)
        if nova == self.pasta:
            return False
        self.pasta = nova
        actual, self.sessao = self.sessao.actual, respostas.Sessao(nova)
        self.sessao.actual = self.sessao.actual or actual
        return True

    def _rele(self) -> None:
        """The session may have moved on in another terminal (`--grade` in vim)."""
        disco, minha = respostas.Sessao(self.sessao.pasta), self.sessao
        if (disco.trilho, disco.rank, disco.modo) == (
                minha.trilho, minha.rank, minha.modo) \
                and _e_da_sessao(self.ctx, minha, self.conjunto,
                                 self.ctx.by_id.get(disco.actual)):
            minha.actual = disco.actual

    def segue_a_sessao(self):
        """The exercise the session is at, for a screen that is open on this
        one: `--grade` in vim may have moved it on."""
        self._muda_de_pasta()
        self._rele()
        onde = self.ctx.by_id.get(self.sessao.actual)
        if not _e_da_sessao(self.ctx, self.sessao, self.conjunto, onde):
            #: The session of another folder. This screen's goes on by itself.
            self.sessao.actual = self.actual.id
            return self.actual
        return onde

    def situacao(self) -> str:
        """`status`: how far the session is, on one line."""
        feitos = sum(1 for e in self.conjunto if _resolvido(self.ctx, e))
        rank = f" {self.sessao.rank}" if self.sessao.rank else ""
        modo = {"revisao": " · --review", "fraquezas": " · --weak",
                "aleatorio": " · --random"}.get(self.sessao.modo, "")
        return f"{self.sessao.trilho}{rank} · " \
            + resolvidos(feitos, len(self.conjunto)) + modo

    def seguinte(self):
        """The one after this. `None` when there are no more."""
        if self.da_sessao:
            return proximo(self.ctx, self.sessao, self.conjunto,
                           depois_de=self.actual)
        return self.ctx.next_after(self.actual, so_em_ficheiro=True)


def da_sessao(ctx, exercicio) -> Corrida | None:
    """The session, if this is the exercise it is at: carrying on with it is
    carrying on with what `--review` or `--random` asked for."""
    sessao = respostas.Sessao(ctx.pasta)
    if sessao.era_exame or sessao.actual != exercicio.id \
            or exercicio.id == ctx.no_exame():
        return None
    conjunto = _conjunto(ctx, sessao.trilho or "exame",
                         _normaliza_rank(sessao.rank), sessao.actual)
    if not _e_da_sessao(ctx, sessao, conjunto, exercicio):
        return None
    corrida = Corrida(ctx, sessao, conjunto, exercicio)
    corrida.ditos = []
    return corrida


def resolvidos(feitos: int, total: int) -> str:
    return f"{feitos}/{total} " + L("resolvidos", "solved", "résolus")


def completa() -> str:
    return L("Não há mais exercícios nesta sessão: está completa.",
             "There are no more exercises in this session: it is complete.",
             "Il n'y a plus d'exercices dans cette session : elle est "
             "complète.")


def nao_conta(salta: str) -> str:
    """Under an answer that was not graded. `salta` is what skips it; an exam
    has no such thing."""
    dito = L("Não conta como tentativa.", "It does not count as an attempt.",
             "Cela ne compte pas comme tentative.")
    if not salta:
        return dito
    return dito + L(f" Podes saltar este exercício: {salta}.",
                    f" You can skip this exercise: {salta}.",
                    f" Tu peux passer cet exercice : {salta}.")


def nao_se_salta() -> str:
    acaba = keys.LETRAS[keys.Act.FINISH]
    return L(
        "No exame não se salta: só passas ao nível seguinte quando este "
        f"passa. Para o terminar, escreve **{acaba}** no ecrã do exame.",
        "There is no skipping in an exam: you only reach the next level when "
        f"this one passes. To end it, type **{acaba}** on the exam's screen.",
        "On ne saute rien à l'examen : tu n'atteins le niveau suivant que si "
        f"celui-ci passe. Pour le terminer, écris **{acaba}** sur l'écran de "
        "l'examen.")


def sem_pistas(prova: Prova) -> str:
    """Why the training has no hints now, when they come back, and how to get
    to the exam: it may be in the other folder, where no menu here leads."""
    acaba = keys.LETRAS[keys.Act.FINISH]
    vai = respostas.comando_do_exame(prova.rank, prova.pasta)
    return L(
        "Tens um exame a decorrer: até ele acabar não há pistas nem soluções, "
        "nem no treino, para o ensaio valer. Voltam no fim do exame, ou se "
        f"escreveres **{acaba}** no ecrã dele, que `{vai}` abre. Treinar e "
        "corrigir continua a dar.",
        "You have an exam running: until it is over there are no hints or "
        "solutions, not even in practice, so that it is a real rehearsal. They "
        f"come back when the exam ends, or if you type **{acaba}** on its "
        f"screen, which `{vai}` opens. Practising and grading still work.",
        "Tu as un examen en cours : jusqu'à la fin, ni indices ni solutions, "
        "même à l'entraînement, pour que l'essai compte. Ils reviennent à la "
        f"fin de l'examen, ou si tu écris **{acaba}** sur son écran, "
        f"que `{vai}` ouvre. S'entraîner et corriger marche toujours.")
