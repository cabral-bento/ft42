"""Grading an answer, and what is said of it: the same for the exercise's
screen and for `ft42 drill --grade`.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import sqlite3
import threading
from contextlib import contextmanager, suppress
from enum import Enum, auto
from pathlib import Path
from typing import NamedTuple

from . import respostas
from .core import corretor, jail
from .core.gravar import NaoSeLe
from .core.idioma import L
from .core.shellex import Guidance, all_guidance, guidance_for
from .core.trilhos import em_ficheiro
from .core.varios import Resposta, SaiDaPasta, le_resposta, limpa
from .core.verdict import Report
from .ui.keys import LETRAS, Act
from .ui.screen import _curto, torna_visivel


class Estado(Enum):
    """What was found where the answer goes. Only the first is graded."""

    PRONTA = auto()
    COMO_VEIO = auto()
    FALTA = auto()
    ILEGIVEL = auto()


class Entrega(NamedTuple):
    """What is in the student's files."""

    estado: Estado
    resposta: Resposta | None = None
    de_fora: tuple[str, ...] = ()
    """The files at the side that nobody asked for."""
    erro: OSError | None = None
    """Why it was not read."""

    @property
    def sem_caminho(self) -> bool:
        """There is no such path: the file, or a folder on the way to it."""
        return isinstance(self.erro, (FileNotFoundError, NotADirectoryError))


class Correcao(NamedTuple):
    """What grading it gave."""

    relatorio: Report
    gravado: bool
    igual: bool
    """The same answer that failed the last time."""


class Parada(KeyboardInterrupt):
    """Ctrl-C while an answer was being graded: nothing was recorded. A door
    that does not catch it closes, as with any other Ctrl-C."""


def le(exercicio, alvo: Path) -> Entrega:
    """Reads the answer whose main file goes in `alvo`. Of several files, one
    is enough to grade: which one is missing comes in the verdict."""
    try:
        lida = le_resposta(exercicio, alvo)
    except OSError as erro:
        return Entrega(Estado.FALTA if isinstance(erro, FileNotFoundError)
                       else Estado.ILEGIVEL, erro=erro)
    #: `{}`, and not an empty file: that one is an answer, and is graded.
    estado = Estado.FALTA if lida.resposta == {} \
        else Estado.COMO_VEIO if respostas.intacto(exercicio, alvo) \
        else Estado.PRONTA
    return Entrega(estado, lida.resposta, lida.de_fora)


def frase(entrega: Entrega, exercicio, alvo: Path, no_ecra: bool) -> str:
    """Why there was nothing to grade, and what to do. On the screen, enter
    grades; on the command, one runs it again."""
    varios, erro = respostas.tem_varios(exercicio), entrega.erro
    if entrega.estado is Estado.COMO_VEIO:
        if varios:
            return como_vieram()
        if no_ecra:
            return L(
                "O ficheiro ainda está como veio, por isso não conta como "
                "tentativa. Muda-o, grava e carrega enter.",
                "The file is still as it came, so it does not count as an "
                "attempt. Change it, save and press enter.",
                "Le fichier est encore tel quel : cela ne compte pas comme "
                "tentative. Modifie-le, enregistre et appuie sur entrée.")
        return L(
            f"`{alvo.name}` ainda está como veio, por isso não conta como "
            "tentativa. Muda-o, grava e corrige outra vez.",
            f"`{alvo.name}` is still as it came, so it does not count as an "
            "attempt. Change it, save and grade it again.",
            f"`{alvo.name}` est encore tel quel : cela ne compte pas comme "
            "tentative. Modifie-le, enregistre et corrige encore.")
    #: A folder on the way that is a file: only the screen says so.
    if entrega.estado is Estado.FALTA \
            or not no_ecra and entrega.sem_caminho:
        if no_ecra:
            return L(
                "Ainda não há resposta: não há nenhum destes ficheiros. "
                "Grava-os no teu editor e carrega enter outra vez.",
                "There is no answer yet: none of these files is there. Save "
                "them in your editor and press enter again.",
                "Pas encore de réponse : aucun de ces fichiers n'est là. "
                "Enregistre-les dans ton éditeur et appuie encore sur "
                "entrée.") if varios else L(
                "Ainda não há resposta: esse ficheiro não existe. Grava-o no "
                "teu editor e carrega enter outra vez.",
                "There is no answer yet: that file does not exist. Save it in "
                "your editor and press enter again.",
                "Pas encore de réponse : ce fichier n'existe pas. "
                "Enregistre-le dans ton éditeur et appuie encore sur entrée.")
        onde = shlex.quote(str(alvo.parent if varios else alvo))
        return L(f"Ainda não há resposta: cria os ficheiros em {onde}",
                 f"There is no answer yet: create the files in {onde}",
                 f"Pas encore de réponse : crée les fichiers dans {onde}") \
            if varios else L(f"Ainda não há resposta: cria {onde}",
                             f"There is no answer yet: create {onde}",
                             f"Pas encore de réponse : crée {onde}")
    if isinstance(erro, NaoSeLe):
        return nao_li(erro)
    #: A link that goes round in circles, a locked folder: there was no answer
    #: to grade, and that is not the same as failing.
    qual = Path(os.fsdecode(erro.filename or alvo))
    return nao_abri(erro, _curto(qual) if no_ecra else qual)


#: `/word`, or a few: a search typed where the answer goes. Neither a path
#: with more in it nor anything the shell would expand (`/bin/ls`, `/bin/l?`).
_PROCURA = re.compile(r"/[\w.+-]+(?: +[\w.+-]+)*")


def engano(exercicio, resposta: Resposta) -> str:
    """What to say of a line that is not an answer: a search, or the number of
    a list. Empty for an answer, and for whatever is in a file.

    What the grader can run is always an answer, whatever its name.
    """
    if em_ficheiro(exercicio) or not isinstance(resposta, str):
        return ""
    linha = resposta.strip()
    procura = _PROCURA.fullmatch(linha) is not None
    if not (procura or linha.isdecimal()) \
            or shutil.which(linha.split()[0], path=jail.CAMINHO):
        return ""
    dito = L(f"`{linha}` não é um comando, por isso não conta como tentativa.",
             f"`{linha}` is not a command, so it does not count as an "
             "attempt.",
             f"`{linha}` n'est pas une commande : cela ne compte pas comme "
             "tentative.")
    if not procura:
        return dito
    tecla = LETRAS[Act.SEARCH]
    return dito + L(f" Para procurar, escreve só **{tecla}** e carrega enter.",
                    f" To search, type only **{tecla}** and press enter.",
                    f" Pour chercher, écris juste **{tecla}** et appuie sur "
                    "entrée.")


def por_avaliar(relatorio: Report) -> bool:
    """Whether the answer was not graded: a program is missing on this
    machine, or the exercise is broken. It neither passed nor failed."""
    return relatorio.ok and not relatorio.resolvido


def _resumo(exercicio, codigo: Resposta) -> str:
    """The `detail` of an attempt with a file: which answer it was. Nothing for
    a command, which whoever answers has typed again."""
    if not em_ficheiro(exercicio):
        return ""
    if not isinstance(codigo, str):
        #: The names count, and the order does not.
        codigo = json.dumps(sorted(codigo.items()))
    return "sha256:" + hashlib.sha256(
        codigo.encode("utf-8", "surrogateescape")).hexdigest()


def repetida(ctx, exercicio, codigo: Resposta) -> bool:
    """Whether this file is the one that failed the last time."""
    resumo = _resumo(exercicio, codigo)
    try:
        return bool(resumo) and ctx.progress.failed_the_same(
            exercicio.id, resumo)
    except sqlite3.Error:
        return False


def nao_mudou(exercicio) -> str:
    if respostas.tem_varios(exercicio):
        return L("Os ficheiros são os mesmos da última correção, por isso não "
                 "contou como outra tentativa. Muda-os, grava e corrige.",
                 "The files are the same as the last time they were graded, so "
                 "it did not count as another attempt. Change them, save and "
                 "grade.",
                 "Les fichiers sont les mêmes qu'à la dernière correction : "
                 "cela n'a pas compté comme une autre tentative. Modifie-les, "
                 "enregistre et corrige.")
    return L("O ficheiro é o mesmo da última correção, por isso não contou "
             "como outra tentativa. Muda-o, grava e corrige.",
             "The file is the same as the last time it was graded, so it did "
             "not count as another attempt. Change it, save and grade it.",
             "Le fichier est le même qu'à la dernière correction : cela n'a "
             "pas compté comme une autre tentative. Modifie-le, enregistre et "
             "corrige.")


def como_vieram() -> str:
    """Nothing was written in any of the several files."""
    return L("Os ficheiros ainda estão como vieram, por isso não conta como "
             "tentativa. Muda-os, grava e corrige.",
             "The files are still as they came, so it does not count as an "
             "attempt. Change them, save and grade.",
             "Les fichiers sont encore tels quels : cela ne compte pas comme "
             "tentative. Modifie-les, enregistre et corrige.")


def nao_pedidos(de_fora: tuple[str, ...]) -> str:
    """The files at the side that nobody asked for: a name with a mistake, or a
    `.c` whose functions belong in another. Empty without any."""
    if not de_fora:
        return ""
    quais = ", ".join(f"`{torna_visivel(n).replace('`', '?')}`"
                      for n in de_fora[:3])
    mais = len(de_fora) - 3
    if mais > 0:
        quais += L(f" e mais {mais}", f" and {mais} more", f" et {mais} de plus")
    if len(de_fora) == 1:
        return L(f"Não é pedido, não foi usado: {quais}.",
                 f"Not asked for, not used: {quais}.",
                 f"Pas demandé, pas utilisé : {quais}.")
    return L(f"Não são pedidos, não foram usados: {quais}.",
             f"Not asked for, not used: {quais}.",
             f"Pas demandés, pas utilisés : {quais}.")


@contextmanager
def _para_com_ctrl_c():
    """A Ctrl-C in here is a `Parada`, and only the first one counts: a second
    would cut short what stops the answer and deletes its folder."""
    antes = signal.getsignal(signal.SIGINT)
    #: Only the main thread gets signals, and what is ignored stays ignored.
    if not callable(antes) \
            or threading.current_thread() is not threading.main_thread():
        yield
        return
    parou = False

    def para(*_sinal) -> None:
        nonlocal parou
        if not parou:
            parou = True
            raise Parada

    signal.signal(signal.SIGINT, para)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, antes)
    if parou:
        #: Python swallows what is raised inside a `__del__`.
        raise Parada


def avalia(ctx, exercicio, codigo: Resposta, segundos: float,
           no_exame: bool = False) -> tuple[Report, bool]:
    """Grades and records the attempt: the only place that does both.

    Returns the report and whether what there was to record was recorded. A
    full disk does not take the verdict away; whoever called says it was not
    stored.

    What was not graded is no attempt: three of them showed the solution, and
    one took the pass away from an exercise already solved. Neither is the same
    file failing again: three enters in a row showed it too.
    """
    #: Typed on a terminal that is not in UTF-8, it can have half letters that
    #: cannot be written to a file. As in `le_texto`, they do not stay.
    codigo = limpa(codigo)
    with _para_com_ctrl_c():
        relatorio = corretor.corrige(
            ctx.runner_for(exercicio), codigo, exercicio.id)
    if por_avaliar(relatorio):
        ctx.por_avaliar.add(exercicio.id)
        return relatorio, True
    ctx.por_avaliar.discard(exercicio.id)
    #: `resolvido` and not `ok`: `ok` says «nothing blames you», and a
    #: misconfigured exercise also blames no one. Solving is passing all the
    #: cases -- otherwise, a broken exercise counted as done and the automatic
    #: advance carried the person to the next one.
    passou = relatorio.resolvido
    #: Graded all the same, and not only said: this time it may pass, if what
    #: was missing was on the machine.
    if not passou and repetida(ctx, exercicio, codigo):
        return relatorio, True
    try:
        ctx.progress.record(
            exercicio.id, passed=passou, seconds=segundos,
            detail=_resumo(exercicio, codigo),
            origin="exam" if no_exame
            else "review" if respostas.a_rever(ctx, exercicio) else "training",
            help=ctx.progress.help_since_last_pass(exercicio.id))
    except sqlite3.Error:
        _larga_a_base(ctx)
        return relatorio, False
    if passou:
        ctx.learner.record_pass(exercicio.id)
    return relatorio, True


def corrige(ctx, exercicio, resposta: Resposta, segundos: float,
            no_exame: bool = False) -> Correcao:
    """Grades an answer, for the two doors.

    `Parada` with a Ctrl-C, and `OSError` when there was no way to grade it
    (`nao_corrigi`): neither leaves an attempt.
    """
    #: Before: once it is recorded, it is always the same as the last one.
    igual = repetida(ctx, exercicio, resposta)
    relatorio, gravado = avalia(ctx, exercicio, resposta, segundos, no_exame)
    return Correcao(relatorio, gravado, igual)


def viu_a_pista(ctx, exercicio, guia: Guidance) -> None:
    """Notes down the highest hint in `guia.hint`, which was shown; with the
    solution, it is several in one."""
    nivel = max((n for n, pista in enumerate(exercicio.hints, 1)
                 if pista in guia.hint), default=0)
    if not nivel:
        return
    try:
        ctx.progress.mark_hint(exercicio.id, nivel)
    except sqlite3.Error:
        _larga_a_base(ctx)


def orienta(ctx, exercicio) -> Guidance:
    """The hint of now, and whether the solution can be asked for.

    `guidance_for` notes down that the solution was seen as soon as it is
    within reach; here that is only true for who asks for it (`viu_a_solucao`).
    """
    try:
        if ctx.progress.may_reveal_solution(exercicio.id,
                                            exercicio.reveal_after):
            return all_guidance(exercicio)
        return guidance_for(exercicio, ctx.progress)
    except sqlite3.Error:
        _larga_a_base(ctx)
        return all_guidance(exercicio)


def viu_a_solucao(ctx, exercicio) -> None:
    """Notes it down. With a database that cannot be written it is shown all
    the same: failing here closed the application on whoever asked for it."""
    try:
        ctx.progress.mark_revealed(exercicio.id)
    except sqlite3.Error:
        _larga_a_base(ctx)


def _larga_a_base(ctx) -> None:
    """Undoes the write that failed: left open, it locked the other ft42 out."""
    with suppress(sqlite3.Error):
        ctx.progress._conn.rollback()


def nao_gravou(onde: Path | str) -> str:
    return L(f"Mas o resultado não ficou registado: não consegui escrever em "
             f"`{onde}`. Liberta espaço e corrige outra vez.",
             f"But the result was not recorded: I could not write to "
             f"`{onde}`. Free some space and grade it again.",
             f"Mais le résultat n'est pas enregistré : impossible d'écrire "
             f"dans `{onde}`. Libère de la place et corrige "
             f"encore.")


def parou() -> str:
    return L("Paraste a correção: não conta como tentativa.",
             "You stopped the grading: it does not count as an attempt.",
             "Tu as arrêté la correction : cela ne compte pas comme "
             "tentative.")


def nao_corrigi(erro: OSError) -> str:
    """The answer was read, and the system did not let it be graded."""
    motivo = erro.strerror or erro
    return L(f"Não consegui corrigir: {motivo}. Não conta como tentativa.",
             f"Could not grade it: {motivo}. It does not count as an attempt.",
             f"Impossible de corriger : {motivo}. Cela ne compte pas comme "
             "tentative.")


def ja_podes_ver(como: str) -> str:
    """That the solution can be seen, and `como`: a key, or a command."""
    return L(f"Já podes ver a solução: {como}.",
             f"You can see the solution now: {como}.",
             f"Tu peux maintenant voir la solution : {como}.")


def nao_li(erro: NaoSeLe) -> str:
    """Why an answer was not read, and what to do. No attempt was recorded.

    Never «delete it»: it may be a folder with work inside.
    """
    nome = Path(erro.filename).name
    if isinstance(erro, SaiDaPasta):
        return L(f"`{nome}` é uma ligação para fora da pasta do exercício, por "
                 "isso não o li nem conta como tentativa. Põe lá o ficheiro "
                 "mesmo e corrige outra vez.",
                 f"`{nome}` is a link that leads out of the exercise's folder, "
                 "so I did not read it and it does not count as an attempt. "
                 "Put the file itself there and grade it again.",
                 f"`{nome}` est un lien qui sort du dossier de l'exercice : je "
                 "ne l'ai pas lu et cela ne compte pas comme tentative. Mets-y "
                 "le fichier lui-même et corrige encore.")
    if erro.grande:
        return L(f"`{nome}` tem mais de 1 MB, por isso não o li nem conta "
                 "como tentativa. Deixa lá só a tua resposta, grava e corrige "
                 "outra vez.",
                 f"`{nome}` is over 1 MB, so I did not read it and it does not "
                 "count as an attempt. Leave only your answer in it, save and "
                 "grade it again.",
                 f"`{nome}` dépasse 1 Mo : je ne l'ai pas lu et cela ne compte "
                 "pas comme tentative. N'y laisse que ta réponse, enregistre "
                 "et corrige encore.")
    return L(f"`{nome}` não é um ficheiro normal, por isso não o li nem conta "
             "como tentativa. Muda-lhe o nome, cria um ficheiro novo com o "
             "nome de antes e corrige outra vez.",
             f"`{nome}` is not a regular file, so I did not read it and it "
             "does not count as an attempt. Rename it, create a new file with "
             "the old name and grade it again.",
             f"`{nome}` n'est pas un fichier normal : je ne l'ai pas lu et "
             "cela ne compte pas comme tentative. Renomme-le, crée un nouveau "
             "fichier avec l'ancien nom et corrige encore.")


def nao_abri(erro: OSError, alvo: Path) -> str:
    """The same, when the system says no."""
    motivo = erro.strerror or erro
    return L(f"Não consegui ler `{alvo}`: {motivo}. Não conta como tentativa.",
             f"Could not read `{alvo}`: {motivo}. It does not count as an "
             "attempt.",
             f"Impossible de lire `{alvo}` : {motivo}. Cela ne compte pas "
             "comme tentative.")
