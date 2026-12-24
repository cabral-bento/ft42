"""`ft42 drill`: practise like the examshell, with the files in a folder.

Writing a C program inside ft42's screen is not practical: there is no editor,
and each attempt starts over from scratch. The examshell solves this with two
folders, and that is what this mode does:

    ft42/work/                   or `~/ft42-rendu`: `trabalho.py` decides
        subject/                 the current exercise: subject.txt and the files
                                 the statement gives (main.c, headers)
        subject-<exercício>/     a previous one where something was changed
        rendu/<exercício>/       where the answer is written — in vim, in VS Code,
                                 whatever
        exam-1/<exercício>/      the same, for the answers of the first exam
        .sessao.json             where the training is, to resume
        .exame.json              the exam in progress (`prova.py`)

The folder is **permanent**: what is written in it is never deleted, not even in
`subject/`. ft42 notes down there what it wrote (`.ft42.json`), and only removes
that, if it is still the same; otherwise the folder just changes name. Whoever
fails fixes what is missing, instead of rewriting everything; whoever
leaves and comes back tomorrow carries on where they were.

The exercise opens on the menu's screen (`ui/screens.py`), where enter, or
`grademe`, compiles and runs the answer against the reference, like the rest of
ft42 — cases, allowed functions, sanitizer. Pass: the explanation, and the next
exercise appears in `subject/`. Fail: what was expected and what came, and the
same exercise stays waiting. Here there is the session that decides which one
is next, and what runs once and exits.

The modes say **which** exercise comes next:

- in order (default), or at random with `--random`;
- `--review`: the ones already solved some days ago, starting with the ones
  that cost most — it is what fixes what was learned;
- `--weak`: undone exercises from the concepts you fail most.

`--exam` is not one of them: it is an exam apart, that training does not touch —
one exercise drawn per level, you only go up when you pass, with a clock
(`--minutes`, 180 by default) and no hints. Its screens are in `ui/screens.py`;
here there is what is done from outside them: `--status`, `--grade`, `--watch`.

`--watch` grades by itself every time the file is saved in the editor, and
`--grade` grades once and exits (`:!ft42 drill --grade` in vim).
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import itertools
import json
import os
import random
import shlex
import shutil
import sqlite3
import time
from contextlib import suppress
from pathlib import Path

from . import trabalho
from .core import ranks, repositorio
from .core.a_seguir import Troco
from .core.gravar import NaoSeLe, grava, le
from .core.idioma import L
from .core.shellex import Guidance, all_guidance, guidance_for
from .core.trilhos import TRILHOS, e_para_consertar, em_ficheiro
from .core.varios import (Lida, Resposta, SaiDaPasta, le_resposta, limpa,
                          pedidos)
from .core.verdict import Report
from .prova import Prova, em_curso
from .ui import keys
from .ui.screen import (linhas_de_aviso, linhas_por_verificar,
                        torna_visivel)

#: The tracks a session can go through. It only takes what is answered in a
#: file (`_conjunto`): a shell command is typed on the exercise's screen.
DA_SESSAO = tuple(sorted(t.nome for t in TRILHOS))

#: In `subject/`: which exercise it is, where its answer goes, and what ft42
#: wrote there. The menu and `ft42 drill` share the folder, and this is how
#: `--grade` grades the exercise the person is looking at.
MARCADOR = ".ft42.json"

#: The examshell's words, whole, on the screen of an exercise. Its keys do the
#: same; `finish` is one of them.
CORRIGE = ("grademe", "grade")
SALTA = ("next", "skip", "seguinte", "suivant")
ENUNCIADO = ("subject", "enunciado", "sujet", "énoncé")
ESTADO = ("status",)
SAI = ("quit", "exit", "sair", "quitter")
#: One letter graded too, until the screens took the place of that prompt.
CORRIGIA = "g"

#: After how many days a solved exercise comes back in review.
DIAS_REVISAO = 3

#: The length of an exam, when nobody says another.
MINUTOS_EXAME = ranks.do("02").minutos


def duracao(texto: str) -> int:
    """The value of `--minutes`. Zero meant 180 and a negative one started an
    exam already out of time: neither is a length."""
    minutos = int(texto)
    if minutos < 1:
        raise argparse.ArgumentTypeError(L(
            f"'{texto}' não serve: tem de ser pelo menos 1 minuto",
            f"'{texto}' does not work: it has to be at least 1 minute",
            f"'{texto}' ne convient pas : il faut au moins 1 minute"))
    return minutos


def add_parser(subparsers) -> argparse.ArgumentParser:
    p = subparsers.add_parser(
        "drill",
        help=L("praticar como no examshell: o exercício numa pasta, a "
               "resposta no teu editor",
               "practise like the examshell: the exercise in a folder, the "
               "answer in your editor",
               "s'entraîner comme dans l'examshell : l'exercice dans un "
               "dossier, la réponse dans ton éditeur"),
    )
    p.add_argument("--rank", default=None,
                   help=L("o rank do exame (01 a 06; por omissão 02)",
                          "the exam rank (01 to 06; 02 by default)",
                          "le rank d'examen (01 à 06 ; 02 par défaut)"))
    p.add_argument("--track", choices=DA_SESSAO, default=None,
                   help=L("o trilho: exame (por omissão), make, python ou "
                          "shell (só o que se responde num ficheiro)",
                          "the track: exame (default), make, python or shell "
                          "(only what is answered in a file)",
                          "la piste : exame (par défaut), make, python ou "
                          "shell (seulement ce qui se répond dans un "
                          "fichier)"))
    usual = str(trabalho.usual()).replace("%", "%%")  # argparse formats it
    p.add_argument("--dir", type=Path, default=None,
                   help=L(f"a pasta da sessão (por omissão {usual})",
                          f"the session folder (default {usual})",
                          f"le dossier de la session (par défaut {usual})"))
    modo = p.add_mutually_exclusive_group()
    modo.add_argument("--in-order", action="store_true",
                      help=L("volta à ordem normal, depois de --random, "
                             "--review ou --weak",
                             "back to the normal order, after --random, "
                             "--review or --weak",
                             "revient à l'ordre normal, après --random, "
                             "--review ou --weak"))
    modo.add_argument("--random", action="store_true",
                      help=L("o próximo exercício ao acaso",
                             "pick the next exercise at random",
                             "l'exercice suivant au hasard"))
    modo.add_argument("--exam", action="store_true",
                      help=L("como o exame real: um sorteado por nível, só "
                             "sobe quando passa, com relógio",
                             "like the real exam: one drawn per level, you "
                             "only go up when you pass, with a clock",
                             "comme le vrai examen : un tiré par niveau, on "
                             "ne monte qu'en réussissant, avec chrono"))
    modo.add_argument("--review", action="store_true",
                      help=L(f"rever o que resolveste há mais de "
                             f"{DIAS_REVISAO} dias",
                             f"review what you solved more than "
                             f"{DIAS_REVISAO} days ago",
                             f"revoir ce que tu as résolu il y a plus de "
                             f"{DIAS_REVISAO} jours"))
    modo.add_argument("--weak", action="store_true",
                      help=L("exercícios dos conceitos onde mais falhas",
                             "exercises from the concepts you fail most",
                             "des exercices des notions où tu échoues le "
                             "plus"))
    p.add_argument("--minutes", type=duracao, default=None,
                   help=L(f"a duração no modo --exam (por omissão "
                          f"{MINUTOS_EXAME})",
                          f"the length in --exam mode (default "
                          f"{MINUTOS_EXAME})",
                          f"la durée en mode --exam (par défaut "
                          f"{MINUTOS_EXAME})"))
    accao = p.add_mutually_exclusive_group()
    accao.add_argument("--grade", action="store_true",
                       help=L("corrige uma vez e sai (0 passou, 1 falhou)",
                              "grade once and exit (0 passed, 1 failed)",
                              "corrige une fois et quitte (0 réussi, 1 "
                              "échoué)"))
    accao.add_argument("--watch", action="store_true",
                       help=L("corrige sozinho cada vez que gravas o ficheiro",
                              "grade by itself every time you save the file",
                              "corrige tout seul à chaque enregistrement"))
    accao.add_argument("--next", action="store_true",
                       help=L("salta para o exercício seguinte e sai",
                              "skip to the next exercise and exit",
                              "passe à l'exercice suivant et quitte"))
    accao.add_argument("--status", action="store_true",
                       help=L("onde está a sessão, e sai",
                              "where the session is, and exit",
                              "où en est la session, et quitte"))
    return p


# ---------------------------------------------------------------------------
#  The session
# ---------------------------------------------------------------------------


class Sessao:
    """What is in `.sessao.json`: the training's track, mode and exercise."""

    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        self.ficheiro = pasta / ".sessao.json"
        dados = {}
        if self.ficheiro.exists():
            try:
                dados = json.loads(le(self.ficheiro))
            except (OSError, ValueError):
                dados = {}
        #: A hand-edited file (or one from another version) can be valid JSON
        #: with the wrong shape: what is not understood goes back to the start.
        if not isinstance(dados, dict):
            dados = {}

        def texto(chave: str, omissao: str = "") -> str:
            valor = dados.get(chave, omissao)
            return valor if isinstance(valor, str) else omissao

        self.trilho: str = texto("trilho")
        if self.trilho not in DA_SESSAO:
            self.trilho = ""
        self.rank: str = texto("rank")
        self.actual: str = texto("actual")
        self.modo: str = texto("modo", "ordem")
        self.revista: str = texto("revista")
        """The exercise that review opened with an empty file."""
        desde = dados.get("desde")
        #: In the future, by a clock that was wrong, the review would never end.
        self.desde: float = (desde if type(desde) in (int, float)
                             and desde <= time.time() else 0)
        """And when: solved after that, its review is over."""
        self.era_exame: bool = self.modo == "exame"
        """It was an exam of the version before, which kept it here. It is read
        as training at the same exercise: its answers are all in `rendu/`."""
        if self.era_exame:
            self.modo = "ordem"

    def guarda(self) -> None:
        trabalho.cria(self.pasta)
        grava(self.ficheiro, json.dumps({
            "trilho": self.trilho, "rank": self.rank, "actual": self.actual,
            "modo": self.modo,
            **({"revista": self.revista, "desde": self.desde}
               if self.revista else {}),
        }, indent=1) + "\n")

    def deixa_o_exame(self) -> str:
        """Stores as training what was an exam of the version before, and
        returns the line that says so. Once: with it stored, it is not one."""
        if not self.era_exame:
            return ""
        try:
            self.guarda()
        except OSError:
            return ""  # it is said the next time, when there is space
        self.era_exame = False
        return L("O exame da versão anterior acabou; o exercício e as "
                 "respostas estão em `rendu/`.",
                 "The exam from the previous version is over; the exercise and "
                 "your answers are in `rendu/`.",
                 "L'examen de la version précédente est terminé ; l'exercice "
                 "et tes réponses sont dans `rendu/`.")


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


def _acaba_em_c(ctx, sessao: Sessao, rank: str) -> bool:
    """Whether the session is in the C exercises of this rank, and still has
    something to do there."""
    if sessao.trilho not in ("", "exame") \
            or _normaliza_rank(sessao.rank) != rank \
            or not ranks.antigo(sessao.actual) \
            or ranks.lista_de(sessao.actual) != f"exame/{rank}":
        return False
    actual = ctx.by_id.get(sessao.actual)
    return actual is not None and _ja_a_rever(ctx, sessao, actual) \
        or any(not _resolvido(ctx, e) for e in ctx.track(f"exame/{rank}"))


def _lista(trilho: str, rank: str) -> str:
    return f"exame/{rank}" if trilho == "exame" else trilho


def _e_da_sessao(ctx, sessao: Sessao, conjunto: list, exercicio) -> bool:
    """Whether the session can be at this one: it is in its list, or was
    there until it was archived."""
    return exercicio is not None and (
        exercicio in conjunto or ctx.arquivado_de(
            _lista(sessao.trilho or "exame", _normaliza_rank(sessao.rank)),
            exercicio))


def _nome(exercicio) -> str:
    """The folder's name in `rendu/`: the exam's, as in the examshell."""
    if ranks.em_python(exercicio.id):
        return Path(exercicio.filename).stem  # a title may be translated
    if ranks.lista_de(exercicio.id):
        return exercicio.title
    return exercicio.id.replace("/", "-")


def _resolvido(ctx, exercicio) -> bool:
    return ctx.progress.stats(exercicio.id).solved


def proximo(ctx, sessao: Sessao, conjunto: list, depois_de=None):
    """The next exercise, according to the mode. `None` when there are no more.

    Never the one the exam is at: that one is done in the exam. What could not
    be graded here only comes when nothing else is left.
    """
    if sessao.modo not in ("revisao", "fraquezas", "aleatorio"):
        depois = depois_de.id if depois_de else ""
        ids = [e.id for e in conjunto]
        do_rank = [i for i in ids if ranks.em_python(i)]
        #: As in the menu: what prepares for the rank, and then its own; or
        #: what is left of the theme, and then the track.
        antes = [i for i in ids if i not in do_rank] if do_rank \
            else [i for i in ctx.parte(depois) if i in ids]
        return ctx.propoe((Troco(antes), ids), depois)
    fora = {ctx.no_exame()} | ({depois_de.id} if depois_de else set())
    return _escolhe(ctx, sessao, conjunto, fora | ctx.por_avaliar) \
        or _escolhe(ctx, sessao, conjunto, fora)


def _escolhe(ctx, sessao: Sessao, conjunto: list, fora: set[str]):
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


# ---------------------------------------------------------------------------
#  The folders
# ---------------------------------------------------------------------------


def resposta(pasta: Path, exercicio, respostas: str = "rendu") -> Path:
    return pasta / respostas / _nome(exercicio) / exercicio.filename


def tem_varios(exercicio) -> bool:
    """Whether the answer is several files. With one, nothing here changes."""
    return bool(getattr(exercicio, "asked", None))


def onde_escrever(exercicio, alvo: Path) -> Path:
    """What to show as the place of the answer: the file, or the folder of the
    several."""
    return alvo.parent if tem_varios(exercicio) else alvo


def como_estao(exercicio, alvo: Path) -> list[tuple[str, bool]]:
    """Each file asked for, and whether it is there."""
    return [(nome, (alvo.parent / nome).exists())
            for nome in pedidos(exercicio)]


def ha_resposta(exercicio, alvo: Path) -> bool:
    """Whether any of the files is there, even as it came."""
    return any((alvo.parent / nome).is_file() for nome in pedidos(exercicio))


def esta(ha: bool) -> str:
    """Beside the name of a file, in the list of the ones asked for."""
    return L("está", "there", "présent") if ha else \
        L("falta", "missing", "manque")


def _marcador(subject: Path) -> dict:
    """What ft42 noted down in this folder. Empty if it is missing or broken."""
    try:
        dados = json.loads(le(subject / MARCADOR))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def em_subject(pasta: Path) -> tuple[str, Path] | None:
    """The exercise `subject/` shows: its id and where its answer goes."""
    dados = _marcador(pasta / "subject")
    eid, onde = dados.get("id"), dados.get("resposta")
    if not (isinstance(eid, str) and isinstance(onde, str) and onde):
        return None
    if Path(onde).is_absolute() or ".." in Path(onde).parts:
        return None
    return eid, pasta / onde


def e_do_exame(pasta: Path, prova: Prova) -> bool:
    """Whether `subject/` is this exam's. By where the answer goes, because the
    same exercise is also trained, in `rendu/`."""
    visto = em_subject(pasta)
    return visto is not None \
        and visto[1].parent.parent == pasta / prova.respostas


def aberto_em(pasta: Path) -> float:
    """When the exercise in `subject/` was last opened (epoch), or 0."""
    try:
        return (pasta / "subject" / MARCADOR).stat().st_mtime
    except OSError:
        return 0.0


def abriu_agora(pasta: Path) -> None:
    """Notes the hour, also when `subject/` was already this exercise's.

    With this machine's clock, the one the attempts are stored with: a network
    folder writes files with the server's.
    """
    agora = time.time()
    with suppress(OSError):
        os.utime(pasta / "subject" / MARCADOR, (agora, agora))


def preparado(pasta: Path, exercicio, alvo: Path | None = None) -> bool:
    """Whether `subject/` is this exercise's, with the answer in this place.

    The menu and `ft42 drill` share the folder: opening an exam from the menu in
    the middle of a session changes `subject/`, and resuming has to notice.
    """
    alvo = alvo or resposta(pasta, exercicio)
    return em_subject(pasta) == (exercicio.id, alvo) \
        and (pasta / "subject" / "subject.txt").is_file() \
        and alvo.parent.is_dir() \
        and (not tem_varios(exercicio) or _diz_todos(pasta, exercicio, alvo))


def _diz_todos(pasta: Path, exercicio, alvo: Path) -> bool:
    """Whether the `subject.txt` ft42 left there is today's: an exercise may
    have come to ask for more files since."""
    escritos = _marcador(pasta / "subject").get("escritos")
    texto = _enunciado(exercicio, alvo, pasta)
    return isinstance(escritos, dict) and escritos.get("subject.txt") == \
        hashlib.sha256(texto.encode("utf-8", "surrogateescape")).hexdigest() \
        and all((alvo.parent / nome).parent.is_dir()
                for nome in pedidos(exercicio))


def _comando(resto: str, pasta: Path) -> str:
    """`ft42 drill …` as it works for this folder: with `--dir` if it is not
    the usual one."""
    return f"ft42 drill {resto}".rstrip() + (
        "" if pasta == trabalho.usual() else f" --dir {shlex.quote(str(pasta))}")


def comando_do_exame(rank: str, pasta: Path) -> str:
    """What to type for the timed exam. `ft42 exam` has no `--dir`."""
    return (f"ft42 exam --rank {rank}" if pasta == trabalho.usual()
            else _comando(f"--exam --rank {rank}", pasta))


def _enunciado(exercicio, alvo: Path, pasta: Path) -> str:
    """The text of `subject.txt`."""
    onde = shlex.quote(str(onde_escrever(exercicio, alvo)))
    corrige = _comando("--grade", pasta)
    rodape = [
        "",
        "-" * 80,
        L(f"Escreve estes ficheiros em: {onde}",
          f"Write these files in: {onde}",
          f"Écris ces fichiers dans : {onde}") + "".join(
              f"\n    {nome}" for nome in pedidos(exercicio))
        if tem_varios(exercicio) else
        L(f"Conserta este ficheiro: {onde}", f"Repair this file: {onde}",
          f"Répare ce fichier : {onde}") if e_para_consertar(exercicio) else
        L(f"Escreve a resposta em: {onde}",
          f"Write your answer in: {onde}",
          f"Écris ta réponse dans : {onde}"),
    ]
    importa = o_que_importa(exercicio)
    if importa:
        rodape.append(importa[0].upper() + importa[1:] + ".")
    permitidas = getattr(exercicio, "allowed", None)
    if permitidas:
        rodape.append(L("Funções permitidas: ", "Allowed functions: ",
                        "Fonctions autorisées : ") + ", ".join(permitidas))
    rodape.append(L(f"Para corrigir: enter no ft42, ou `{corrige}`.",
                    f"To grade: enter in ft42, or `{corrige}`.",
                    f"Pour corriger : entrée dans ft42, ou `{corrige}`."))
    return (f"{exercicio.title}\n\n{exercicio.statement.strip()}\n"
            + "\n".join(rodape) + "\n")


def o_que_importa(exercicio) -> str:
    """What a Python exercise lets you import, in a few words; empty where
    there is no such rule, and in the exams, whose statement already says it.

    `typing`, `collections.abc` and `sys` always pass, and are only named when
    the exercise is about them.
    """
    permitidos = getattr(exercicio, "allowed_imports", None)
    if permitidos is None or ranks.em_python(exercicio.id):
        return ""
    if not permitidos:
        return L("sem imports", "no imports", "aucun import")
    return L("podes importar: ", "you can import: ", "tu peux importer : ") \
        + ", ".join(permitidos)


def prepara(ctx, pasta: Path, exercicio,
            respostas: str = "rendu") -> Path | None:
    """Puts the exercise in `subject/` and creates the answer folder.

    Returns where the previous `subject/` was kept, if it had something ft42
    did not write; `None` when there was nothing to keep. On an `OSError`,
    `subject/` stays as it was.

    The new folder is built aside and moved in whole, so that neither a full
    disk nor another ft42 at the same time leaves half of one.
    """
    alvo = resposta(pasta, exercicio, respostas)
    nova = pasta / f".subject.{os.getpid()}"
    try:
        trabalho.cria(pasta)
        #: Of a process that died with this number. ft42 only builds here: no
        #: folder of the person's ever has this name.
        shutil.rmtree(nova, ignore_errors=True)
        nova.mkdir()
        escritos = {}
        for nome, texto in {
            "subject.txt": _enunciado(exercicio, alvo, pasta),
            **(getattr(exercicio, "given", None) or {}),
        }.items():
            dados = texto.encode("utf-8", "surrogateescape")
            destino = nova / nome
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(dados)
            escritos[nome] = hashlib.sha256(dados).hexdigest()
        alvo.parent.mkdir(parents=True, exist_ok=True)
        poe_os_iniciais(exercicio, alvo)
        #: Last: a folder without it is one ft42 does not touch.
        grava(nova / MARCADOR, json.dumps({
            "id": exercicio.id,
            "resposta": alvo.relative_to(pasta).as_posix(),
            "escritos": escritos,
        }, indent=1) + "\n")
        return _troca(pasta, nova)
    except OSError as erro:
        if erro.filename is None:
            erro.filename = str(pasta)
        raise
    finally:
        shutil.rmtree(nova, ignore_errors=True)


def _troca(pasta: Path, nova: Path) -> Path | None:
    """Puts `nova` in the place of `subject/`, without deleting to make room.

    The old one changes name first. Cut in the middle, that leaves a folder in
    sight with everything in it, never a deleted one.
    """
    subject = pasta / "subject"
    afastadas: list[Path] = []
    try:
        for _ in range(20):
            velha = _afasta(pasta)
            if velha is not None:
                afastadas.append(velha)
            try:
                os.rename(nova, subject)
                break
            except OSError as erro:
                #: Another ft42 put its own there in the meantime.
                if erro.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                    raise
        else:
            raise OSError(errno.EBUSY, os.strerror(errno.EBUSY), str(subject))
    except OSError:
        if afastadas and not os.path.lexists(subject):
            with suppress(OSError):
                os.rename(afastadas[-1], subject)
                afastadas.pop()
        raise
    finally:
        guardadas = [p for p in afastadas if not _apaga_o_que_e_nosso(p)]
    return guardadas[0] if guardadas else None


def _afasta(pasta: Path) -> Path | None:
    """Renames `subject/` to `subject-<exercício>`, or to the next free name."""
    visto = em_subject(pasta)
    nome = f"subject-{visto[1].parent.name}" if visto else "subject-old"
    for n in itertools.count(1):
        destino = pasta / (nome if n == 1 else f"{nome}-{n}")
        if os.path.lexists(destino):
            continue
        try:
            os.rename(pasta / "subject", destino)
            return destino
        except FileNotFoundError:
            return None
        except OSError as erro:
            #: Another ft42 took the name between the two lines.
            if erro.errno not in (errno.EEXIST, errno.ENOTEMPTY,
                                  errno.ENOTDIR, errno.EISDIR):
                raise


def _apaga_o_que_e_nosso(velha: Path) -> bool:
    """Deletes a `subject/` that is exactly as ft42 wrote it.

    With one file changed or added, nothing is touched. And it goes file by
    file, never `rmtree`: whatever appears there in the meantime makes the
    last `rmdir` fail, and stays.
    """
    escritos = _marcador(velha).get("escritos")
    if not isinstance(escritos, dict) or velha.is_symlink():
        return False
    ficheiros, pastas = [], []
    for raiz, subpastas, nomes in os.walk(velha):
        for nome in subpastas:
            caminho = Path(raiz, nome)
            dentro = caminho.relative_to(velha).as_posix() + "/"
            if caminho.is_symlink() \
                    or not any(e.startswith(dentro) for e in escritos):
                return False
            pastas.append(caminho)
        for nome in nomes:
            caminho = Path(raiz, nome)
            if caminho != velha / MARCADOR and not _e_igual(
                    caminho, escritos.get(
                        caminho.relative_to(velha).as_posix())):
                return False
            ficheiros.append(caminho)
    with suppress(OSError):
        for caminho in ficheiros:
            caminho.unlink()
        for caminho in reversed(pastas):
            caminho.rmdir()
        velha.rmdir()
    return not velha.exists()


def _e_igual(caminho: Path, soma) -> bool:
    if soma is None or caminho.is_symlink() or not caminho.is_file():
        return False
    try:
        return hashlib.sha256(le(caminho)).hexdigest() == soma
    except OSError:
        return False


def _inicial(exercicio) -> str:
    """The file the exercise starts from (the broken code of `broken_gnl`).
    Also of one of the others in `asked`."""
    partida = getattr(exercicio, "starter", "")
    return partida if not partida or partida.endswith("\n") else partida + "\n"


def _iniciais(exercicio) -> dict[str, bytes]:
    """The starter of each file that has one, by its name."""
    partidas = {exercicio.filename: _inicial(exercicio),
                **{a.name: _inicial(a)
                   for a in getattr(exercicio, "asked", None) or ()}}
    return {nome: texto.encode() for nome, texto in partidas.items() if texto}


def poe_os_iniciais(exercicio, alvo: Path) -> None:
    """Puts the starter files in the answer, each only if it is not there yet,
    and the folders of the files asked for.

    They appear whole and never over another: `link` refuses if, meanwhile, the
    person or another ft42 created the file.
    """
    partidas = _iniciais(exercicio)
    if not tem_varios(exercicio):
        if partidas:
            _poe_se_nao_houver(alvo, partidas[exercicio.filename])
        return
    for nome in pedidos(exercicio):
        caminho = repositorio.dentro(alvo.parent, nome)
        if caminho is None:
            continue  # a link of the person's: nothing is written out there
        caminho.parent.mkdir(parents=True, exist_ok=True)
        if nome in partidas:
            _poe_se_nao_houver(caminho, partidas[nome])


def _poe_se_nao_houver(alvo: Path, dados: bytes) -> bool:
    """The file whole, and only if there is none there. Whether it was put."""
    if os.path.lexists(alvo):
        return False
    temporario = alvo.with_name(f".{alvo.name}.{os.urandom(4).hex()}")
    try:
        with open(temporario, "xb") as ficheiro:
            ficheiro.write(dados)
            ficheiro.flush()
            os.fsync(ficheiro.fileno())
        try:
            os.link(temporario, alvo)
        except FileExistsError:
            return False
        except OSError:
            #: A filesystem without hard links.
            if os.path.lexists(alvo):
                return False
            os.rename(temporario, alvo)
        return True
    except OSError as erro:
        #: «No space left on device» does not say where.
        erro.filename = str(alvo)
        raise
    finally:
        temporario.unlink(missing_ok=True)


def leva_para_treino(ctx, prova: Prova, eid: str) -> bool:
    """Copies what was written in the exam to `rendu/`, to go on practising.

    Never over an answer that was already there: that one is the person's too.
    `False` also when nothing was written in the exam.
    """
    exercicio = ctx.by_id[eid]
    escrita = resposta(prova.pasta, exercicio, prova.respostas)
    if not ha_resposta(exercicio, escrita) or intacto(exercicio, escrita):
        return False
    alvo = resposta(prova.pasta, exercicio)
    if tem_varios(exercicio):
        return _leva_a_pasta(exercicio, escrita.parent, alvo.parent)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    return _poe_se_nao_houver(alvo, le(escrita))


def _leva_a_pasta(exercicio, de: Path, para: Path) -> bool:
    """The files asked for, all of them or none: half an answer would look like
    the person's own. Not when there is anything in `para`."""
    para.parent.mkdir(parents=True, exist_ok=True)
    nova = para.with_name(f".{para.name}.{os.urandom(4).hex()}")
    try:
        nova.mkdir()
        for nome in pedidos(exercicio):
            caminho = repositorio.dentro(de, nome)
            if caminho is None:
                raise SaiDaPasta(de / nome)
            try:
                dados = le(caminho)
            except (FileNotFoundError, NotADirectoryError):
                continue
            (nova / nome).parent.mkdir(parents=True, exist_ok=True)
            _poe_se_nao_houver(nova / nome, dados)
        try:
            #: The system only does this over nothing, or an empty folder.
            os.rename(nova, para)
        except OSError as erro:
            if erro.errno in (errno.EEXIST, errno.ENOTEMPTY, errno.ENOTDIR):
                return False
            raise
        return True
    finally:
        shutil.rmtree(nova, ignore_errors=True)


def a_mesma(exercicio, uma: Path, outra: Path) -> bool:
    """Whether the files asked for are the same in the two answers."""
    def soma(alvo: Path, nome: str) -> str | None:
        caminho = repositorio.dentro(alvo.parent, nome)
        try:
            return caminho and hashlib.sha256(le(caminho)).hexdigest()
        except (FileNotFoundError, NotADirectoryError):
            return None
    return all(soma(uma, nome) == soma(outra, nome)
               for nome in pedidos(exercicio))


def _comeca_do_zero(exercicio, alvo: Path) -> Path | None:
    """Puts the answer aside, to review without it. Where it went; `None` if
    nothing was written in it. Of several files, all that is in the folder."""
    if tem_varios(exercicio):
        partidas, pasta = _iniciais(exercicio), alvo.parent
        if trabalho.mudanca_a_meio(pasta) is None and (
                intacto(exercicio, alvo) or not any(
                    (pasta / nome).is_file() and (pasta / nome).stat().st_size
                    for nome in pedidos(exercicio))):
            return None

        def nosso(caminho: Path) -> bool:
            try:
                return le(caminho) == partidas.get(caminho.name)
            except OSError:
                return False
        return trabalho.poe_a_pasta_de_lado(pasta, nosso)
    if not os.path.lexists(alvo) or intacto(exercicio, alvo) \
            or alvo.is_file() and not alvo.stat().st_size:
        return None
    return trabalho.poe_de_lado(alvo)


def _ja_a_rever(ctx, sessao: Sessao, exercicio) -> bool:
    """Whether the review of this one began and it was not solved since. A
    session of the version before did not note it: see `_mexida`."""
    return sessao.revista == exercicio.id \
        and (ctx.progress.last_pass(exercicio.id) or 0) <= sessao.desde


def _mexida(ctx, sessao: Sessao, exercicio) -> bool:
    """Whether the answer was touched since it passed."""
    alvo, datas = resposta(sessao.pasta, exercicio), []
    for nome in pedidos(exercicio):
        with suppress(OSError):
            datas.append((alvo.parent / nome).stat().st_mtime)
    if not datas:
        return False
    return max(datas) > (ctx.progress.last_pass(exercicio.id) or 0)


def intacto(exercicio, alvo: Path) -> bool:
    """Whether the answer is still the starter file, with nothing written. Of
    several files, whether every one that is there is as it came."""
    partidas = _iniciais(exercicio)
    vistos = 0
    for nome in pedidos(exercicio):
        caminho = repositorio.dentro(alvo.parent, nome) \
            if tem_varios(exercicio) else alvo
        if caminho is None:
            return False
        try:
            if le(caminho) != partidas.get(nome):
                return False
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return False
        vistos += 1
    return vistos > 0


def guardada(onde: Path | str) -> str:
    """The line that says where the previous `subject/` is."""
    return L(f"O `subject/` anterior está em `{onde}`.",
             f"The previous `subject/` is in `{onde}`.",
             f"L'ancien `subject/` est dans `{onde}`.")


# ---------------------------------------------------------------------------
#  Grading
# ---------------------------------------------------------------------------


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
    if tem_varios(exercicio):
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
    relatorio = ctx.runner_for(exercicio).check(codigo)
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
            else "review" if a_rever(ctx, exercicio) else "training",
            help=ctx.progress.help_since_last_pass(exercicio.id))
    except sqlite3.Error:
        _larga_a_base(ctx)
        return relatorio, False
    if passou:
        ctx.learner.record_pass(exercicio.id)
    return relatorio, True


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


def _le_para_corrigir(ctx, alvo: Path, exercicio) -> Lida | None:
    """The answer that is in `alvo`; `None`, and it says why, without one."""
    if tem_varios(exercicio):
        return _le_os_varios(ctx, alvo, exercicio)
    if intacto(exercicio, alvo):
        ctx.canvas().text(ctx.palette.amber(L(
            f"`{alvo.name}` ainda está como veio, por isso não conta como "
            "tentativa. Muda-o, grava e corrige outra vez.",
            f"`{alvo.name}` is still as it came, so it does not count as an "
            "attempt. Change it, save and grade it again.",
            f"`{alvo.name}` est encore tel quel : cela ne compte pas comme "
            "tentative. Modifie-le, enregistre et corrige encore."))).show(
            clear=False)
        return None
    try:
        return le_resposta(exercicio, alvo)
    except NaoSeLe as erro:
        ctx.canvas().text(ctx.palette.amber(nao_li(erro))).show(clear=False)
        return None
    except (FileNotFoundError, NotADirectoryError):
        onde = shlex.quote(str(alvo))
        print(" " + ctx.palette.amber(L(
            f"Ainda não há resposta: cria {onde}",
            f"There is no answer yet: create {onde}",
            f"Pas encore de réponse : crée {onde}")))
    except OSError as erro:
        #: A link that goes round in circles, a locked folder: there was no
        #: answer to grade, and that is not the same as failing.
        ctx.canvas().text(ctx.palette.amber(nao_abri(erro, alvo))).show(
            clear=False)
    return None


def _le_os_varios(ctx, alvo: Path, exercicio) -> Lida | None:
    """The same, with several files: one of them is enough to grade."""
    try:
        lida = le_resposta(exercicio, alvo)
    except NaoSeLe as erro:
        ditos = [nao_li(erro)]
    except OSError as erro:
        ditos = [nao_abri(erro, Path(os.fsdecode(erro.filename or alvo)))]
    else:
        if lida.resposta and not intacto(exercicio, alvo):
            return lida
        onde = shlex.quote(str(alvo.parent))
        ditos = [como_vieram() if lida.resposta else L(
            f"Ainda não há resposta: cria os ficheiros em {onde}",
            f"There is no answer yet: create the files in {onde}",
            f"Pas encore de réponse : crée les fichiers dans {onde}"),
            nao_pedidos(lida.de_fora)]
    canvas = ctx.canvas()
    for dito in filter(None, ditos):
        canvas.text(ctx.palette.amber(dito))
    canvas.show(clear=False)
    return None


def corrige(ctx, alvo: Path, exercicio, inicio: float,
            ajuda: bool = True) -> bool | None:
    """Grades the answer that is in `alvo`. `None` if there is none to read,
    or if this machine cannot grade it.

    Without `ajuda`, as in an exam, only the verdict: no hint, no explanation,
    and nothing noted down as shown.
    """
    from .ui import screens

    lida = _le_para_corrigir(ctx, alvo, exercicio)
    if lida is None:
        return None
    codigo, de_fora = lida.resposta, nao_pedidos(lida.de_fora)
    igual = repetida(ctx, exercicio, codigo)
    relatorio, gravado = avalia(ctx, exercicio, codigo,
                                time.monotonic() - inicio,
                                no_exame=not ajuda)
    passou = relatorio.resolvido
    canvas = ctx.canvas()
    if por_avaliar(relatorio):
        screens._draw_report(ctx, canvas, relatorio)
        canvas.blank().text(nao_conta(
            f"`{_comando('--next', ctx.pasta)}`" if ajuda else ""),
            indent="  ")
        if de_fora:
            canvas.blank().text(de_fora, indent="  ")
        canvas.blank().show(clear=False)
        return None
    if passou:
        canvas.raw(" " + ctx.palette.green(ctx.palette.bold(L(
            f"✔ Parabéns — {exercicio.title} passou "
            f"{relatorio.passed_cases}/{relatorio.total_cases} casos.",
            f"✔ Well done — {exercicio.title} passed "
            f"{relatorio.passed_cases}/{relatorio.total_cases} cases.",
            f"✔ Bravo — {exercicio.title} a passé "
            f"{relatorio.passed_cases}/{relatorio.total_cases} cas."))))
        #: Not in an exam: there it is only the verdict, and the clock runs.
        for linha in linhas_de_aviso(
                exercicio.title, relatorio.sorted_findings(), canvas.width):
            canvas.raw(ctx.palette.amber(linha))
        por_ver = linhas_por_verificar(
            relatorio.sorted_unchecked(), canvas.width) if ajuda else []
        if por_ver:
            canvas.blank()
        for linha in por_ver:
            canvas.raw(ctx.palette.grey(linha))
        primeiro = (exercicio.explanation or "").strip().split("\n\n")[0]
        if primeiro and ajuda:
            canvas.blank().text(" ".join(primeiro.split()), indent="  ")
    else:
        screens._draw_report(ctx, canvas, relatorio)
        fechada = ctx.fecha_a_ajuda if ajuda else None
        guia = orienta(ctx, exercicio) if ajuda and not fechada else None
        if fechada:
            canvas.blank().text(sem_pistas(fechada), indent="  ")
        if guia and guia.hint:
            viu_a_pista(ctx, exercicio, guia)
            canvas.blank().text(L("**pista:** ", "**hint:** ",
                                  "**indice :** ") + guia.hint, indent="  ")
        canvas.blank().text(nao_mudou(exercicio) if igual else L(
            "Corrige os ficheiros e corrige outra vez.",
            "Fix the files and grade them again.",
            "Corrige les fichiers et corrige encore.")
            if tem_varios(exercicio) else L(
            f"Corrige `{alvo.name}` e corrige outra vez.",
            f"Fix `{alvo.name}` and grade it again.",
            f"Corrige `{alvo.name}` et corrige encore."), indent="  ")
    if de_fora:
        canvas.blank().text(de_fora, indent="  ")
    if not gravado:
        canvas.blank().text(nao_gravou(ctx.progress.path), indent="  ")
    canvas.blank()
    canvas.show(clear=False)
    return passou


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


def _anuncia(ctx, sessao: Sessao, exercicio, conjunto: list,
             prova: Prova | None = None) -> None:
    canvas = ctx.canvas()
    da_sessao = prova is not None or exercicio.id == sessao.actual
    if prova is not None:
        restam, onde = int(prova.restam), f"{prova.nivel + 1}/{prova.total}"
        #: The end too: the line stays there, and the time left goes stale.
        cabeca = L(f"nível {onde}", f"level {onde}", f"niveau {onde}") \
            + f"  ·  ⏱ {restam // 60}:{restam % 60:02d}  ·  " \
            + L("acaba às ", "ends at ", "fin à ") + hora(prova.fim)
    elif not da_sessao:
        cabeca = exercicio.id
    else:
        feitos = sum(1 for e in conjunto if _resolvido(ctx, e))
        cabeca = f"{feitos}/{len(conjunto)}"
    canvas.title(f"{exercicio.title}  ·  {cabeca}")
    alvo = resposta(sessao.pasta, exercicio,
                    prova.respostas if prova else "rendu")
    #: Each path whole, on its own line: `entry` broke them at the hyphen of
    #: `ft42-rendu`, and half a path opens nothing in the other terminal.
    for nome, caminho in (
            (L("enunciado", "subject", "sujet"),
             sessao.pasta / "subject" / "subject.txt"),
            (L("resposta", "answer", "réponse"),
             onde_escrever(exercicio, alvo))):
        canvas.raw(f"  {ctx.palette.amber(nome)}  {shlex.quote(str(caminho))}")
    for nome, ha in como_estao(exercicio, alvo) \
            if tem_varios(exercicio) else ():
        canvas.raw(f"    {nome}  " + ctx.palette.grey(esta(ha)))
    if not da_sessao and sessao.actual:
        canvas.blank().text(_continua(sessao), indent="  ")
    canvas.blank()
    canvas.show(clear=False)


def _continua(sessao: Sessao) -> str:
    return L(f"A sessão de `ft42 drill` continua em `{sessao.actual}`.",
             f"The `ft42 drill` session is still at `{sessao.actual}`.",
             f"La session `ft42 drill` en est toujours à `{sessao.actual}`.")


def _do_rank(ctx, pasta: Path, rank: ranks.Rank) -> tuple[list[str], str]:
    """What this rank does not have here, and the command to go instead."""
    linhas = ranks.aviso(rank, ctx.lang).splitlines()
    if rank.lingua == "python":
        return [*linhas, ctx.t("rank.treina_python")], \
            _comando("--track python", pasta)
    if rank.lingua:
        return linhas, _comando(f"--rank {rank.numero}", pasta)
    return [*linhas, ctx.t("rank.so_o_mini_serv")], \
        f"ft42 shell {ranks.MINI_SERV}"


def _avisa_do_rank(ctx, pasta: Path, rank: ranks.Rank) -> None:
    canvas = ctx.canvas()
    canvas.blank()
    linhas, comando = _do_rank(ctx, pasta, rank)
    for linha in linhas:
        canvas.text(linha, indent="  ")
    #: Whole, on its own line: it is to be copied.
    canvas.raw("    " + ctx.palette.amber(comando))
    canvas.blank().show(clear=False)


def resolvidos(feitos: int, total: int) -> str:
    return f"{feitos}/{total} " + L("resolvidos", "solved", "résolus")


def completa() -> str:
    return L("Não há mais exercícios nesta sessão: está completa.",
             "There are no more exercises in this session: it is complete.",
             "Il n'y a plus d'exercices dans cette session : elle est "
             "complète.")


def _acabou(ctx) -> None:
    print(" " + ctx.palette.green(completa()))


# ---------------------------------------------------------------------------
#  The exam's words
# ---------------------------------------------------------------------------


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
    return L(f"nível {onde} · faltam {falta}", f"level {onde} · {falta} left",
             f"niveau {onde} · reste {falta}")


def estado(prova: Prova, largura: int) -> str:
    """The exam on one line: as much as fits, and always the level, the time
    left and the hour it ends, because the time left on a screen goes stale."""
    onde, falta, meio = *_onde_e_falta(prova), quanto_falta(prova)
    rank = L(f"exame do rank {prova.rank}", f"rank {prova.rank} exam",
             f"examen du rank {prova.rank}")
    fim = L("acaba às ", "ends at ", "fin à ") + hora(prova.fim)
    formas = [f"⏱ {rank} · {meio} · {fim}", f"⏱ {meio} · {fim}",
              f"⏱ {onde} · {falta} · {fim}"]
    return next((f for f in formas if len(f) <= largura), formas[-1])


def _titulo(ctx, eid: str) -> str:
    return ctx.by_id[eid].title if eid in ctx.by_id else eid


def _linhas(ctx, canvas, linhas) -> None:
    """A name and a path or a command, whole: it is to be copied."""
    largura = max(len(nome) for nome, _ in linhas)
    for nome, valor in linhas:
        canvas.raw(f"  {ctx.palette.amber(nome.ljust(largura))}  {valor}")


def escreve_o_resultado(ctx, canvas, prova: Prova) -> None:
    """How the exam went. No mark: nobody outside 42 knows how it is counted."""
    cor, feitos = ctx.palette, f"{prova.nivel}/{prova.total}"
    if prova.retirado:
        n = prova.nivel + 1
        canvas.raw(" " + cor.amber(cor.bold(L(
            "O exame não pode continuar, e a culpa não é tua.",
            "The exam cannot go on, and it is not your fault.",
            "L'examen ne peut pas continuer, et ce n'est pas ta faute."))))
        canvas.text(L(
            f"O ft42 mudou, e já não tem exercícios do nível {n}.",
            f"ft42 changed, and has no level {n} exercises any more.",
            f"ft42 a changé, et n'a plus d'exercices de niveau {n}."),
            indent="  ")
    elif prova.completo:
        canvas.raw(" " + cor.green(cor.bold(L(
            "✔ Exame completo.", "✔ Exam complete.", "✔ Examen terminé."))))
    elif prova.expirou:
        canvas.raw(" " + cor.red(cor.bold(L(
            "⏱ O tempo acabou.", "⏱ Time is up.",
            "⏱ Le temps est écoulé."))))
    else:
        canvas.raw(" " + cor.bold(L(
            "Terminaste o exame.", "You ended the exam.",
            "Tu as mis fin à l'examen.")))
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


def _resultado(ctx, prova: Prova) -> int:
    """The same on the terminal, with what there is to do now. The exit code."""
    canvas = ctx.canvas()
    escreve_o_resultado(ctx, canvas, prova)
    outro = ((L("outro exame", "another exam", "autre examen"),
              comando_do_exame(prova.rank, prova.pasta)),) \
        if prova.rank in ctx.com_exame else ()
    _linhas(ctx, canvas, (
        (L("respostas", "answers", "réponses"),
         shlex.quote(str(prova.pasta / prova.respostas))),
        *outro,
        (L("treinar", "practise", "s'entraîner"),
         _comando("", prova.pasta))))
    canvas.blank().show(clear=False)
    return _codigo(prova)


def _codigo(prova: Prova) -> int:
    """The exit code of an exam that is over. 1 is that the person failed."""
    return 0 if prova.completo else 2 if prova.retirado else 1


def para_voltar(pasta: Path) -> str:
    """What brings the person back to where they were, on closing ft42."""
    if pasta == trabalho.usual():
        return L("Para voltares: ft42, e enter.",
                 "To come back: ft42, and enter.",
                 "Pour revenir : ft42, puis entrée.")
    return L("Para voltares:", "To come back:", "Pour revenir :") \
        + "\n  " + _comando("", pasta)


def despede(ctx) -> None:
    """What stays on the terminal after the screens close.

    An exam goes on with ft42 closed: it says how long is left, until when, and
    how to go back to it. If the time ran out and nobody saw it, how it ended.
    """
    prova = em_curso(ctx, ctx.pasta)
    if prova is not None and prova.parou:
        with suppress(OSError):
            prova.esgota()
        _resultado(ctx, prova)
        return
    ditos = [ctx.ao_sair, ctx.volta_com]
    if prova is not None:
        falta, fim = tempo(prova.restam), hora(prova.fim)
        #: Enter goes to the exam, and not to what was being practised.
        ditos[1:] = [
            L(f"O exame continua a contar: faltam {falta}, acaba às {fim}.",
              f"The exam is still running: {falta} left, it ends at {fim}.",
              f"L'examen continue : il reste {falta}, fin à {fim}."),
            L("Para voltares a ele: ft42, e enter.",
              "To go back to it: ft42, and enter.",
              "Pour y revenir : ft42, puis entrée.")
            if prova.pasta == trabalho.usual() else
            L("Para voltares a ele:", "To go back to it:", "Pour y revenir :")
            + "\n  " + comando_do_exame(prova.rank, prova.pasta)]
    for dito in filter(None, ditos):
        print(dito)


def _exame_continua(prova: Prova) -> str:
    falta, fim = tempo(prova.restam), hora(prova.fim)
    return L(
        f"O exame continua, e acaba às {fim}, daqui a {falta}. Para voltar:",
        f"The exam goes on, and ends at {fim}, {falta} from now. To come back:",
        f"L'examen continue, et finit à {fim}, dans {falta}. Pour y "
        "revenir :")


def _o_exame_continua(ctx, prova: Prova) -> None:
    """For whoever leaves it, or trains in the middle of it."""
    canvas = ctx.canvas()
    canvas.text(_exame_continua(prova), indent="  ")
    canvas.raw("    " + ctx.palette.amber(
        comando_do_exame(prova.rank, prova.pasta)))
    canvas.blank().show(clear=False)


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
    vai = comando_do_exame(prova.rank, prova.pasta)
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


# ---------------------------------------------------------------------------
#  The command
# ---------------------------------------------------------------------------


def _modo_pedido(args) -> str | None:
    if getattr(args, "in_order", False):
        return "ordem"
    if args.exam:
        return "exame"
    if args.review:
        return "revisao"
    if args.weak:
        return "fraquezas"
    if args.random:
        return "aleatorio"
    return None


class _Corrida:
    """The running session: the current exercise and how you move to the next.

    `actual` can be one the session did not choose: `--grade` and `--watch`
    follow what is in `subject/`, which the menu also changes. That one is
    graded like the others, and does not move the session.

    With `prova`, it is the exam's: its folder, its levels, and no help. The
    session of the training is not touched.
    """

    def __init__(self, ctx, sessao: Sessao, conjunto: list, actual,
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
            return resposta(self.sessao.pasta, self.actual,
                            self.prova.respostas)
        visto = em_subject(self.sessao.pasta)
        if visto is not None and visto[0] == self.actual.id:
            return visto[1]
        return resposta(self.sessao.pasta, self.actual)

    def muda_para(self, exercicio) -> None:
        """The session moves to this exercise."""
        alvo = resposta(self.sessao.pasta, exercicio)
        if self.sessao.modo == "revisao" \
                and not _ja_a_rever(self.ctx, self.sessao, exercicio):
            #: Before noting it down: cut in between, the next time finds no
            #: answer to put aside, instead of one that passes by itself.
            lado = _comeca_do_zero(exercicio, alvo)
            if lado is not None:
                #: At once: what comes next writes, and the disk may be full.
                self._diz_onde_ficou(lado)
            if alvo.parent.is_dir():
                poe_os_iniciais(exercicio, alvo)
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
        respostas = self.prova.respostas if self.prova else "rendu"
        if not preparado(pasta, exercicio,
                         resposta(pasta, exercicio, respostas)):
            onde = prepara(self.ctx, pasta, exercicio, respostas)
            if onde is not None and self.ditos is not None:
                self.ditos.append(guardada(onde))
            elif onde is not None:
                print(" " + self.ctx.palette.amber(guardada(onde)))

    def _muda_de_pasta(self) -> bool:
        """The answers may have changed folder in another terminal, and what
        was written from then on in the old one would not be seen again. Not
        with an exam running: then it does not change."""
        nova = getattr(self.ctx, "pasta", self.pasta)
        if nova == self.pasta:
            return False
        self.pasta = nova
        actual, self.sessao = self.sessao.actual, Sessao(nova)
        self.sessao.actual = self.sessao.actual or actual
        return True

    def segue_a_pasta(self) -> None:
        if self._muda_de_pasta():
            self.anuncia()

    def _rele(self) -> None:
        """The session may have moved on in another terminal (`--grade` in vim)."""
        disco, minha = Sessao(self.sessao.pasta), self.sessao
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

    def anuncia(self) -> None:
        _anuncia(self.ctx, self.sessao, self.actual, self.conjunto, self.prova)

    def segue_o_exame(self, quando: float) -> bool:
        """The same, in the exam, which may also be over: then it says how it
        went, and returns False.

        `quando` is the hour of the gesture. That one counts, and not the hour
        at which ft42 gets to it.
        """
        pasta = self.sessao.pasta
        #: With the file deleted or broken, the exam is the one in memory.
        self.prova = em_curso(self.ctx, pasta) or Prova.le(pasta) or self.prova
        if not self.prova.a_tempo(quando) \
                or self.prova.actual not in self.ctx.by_id:
            #: With no space the result is shown all the same.
            with suppress(OSError):
                self.prova.esgota()
            _resultado(self.ctx, self.prova)
            return False
        antes = self.actual
        self.abre(self.ctx.by_id[self.prova.actual])
        if self.actual is not antes:
            self.anuncia()
        return True

    def segue_o_subject(self) -> bool:
        """Goes to the exercise in `subject/`. Whether it was another one."""
        pasta = self.sessao.pasta
        visto, prova = em_subject(pasta), Prova.le(pasta)
        if visto is None or visto[0] not in self.ctx.by_id:
            return False
        if prova is not None and not e_do_exame(pasta, prova):
            prova = None
        #: The same exercise can be open on both sides, with two answers.
        if visto[0] == self.actual.id and (prova and prova.respostas) == (
                self.prova and self.prova.respostas):
            return False
        self.prova = prova
        self._rele()
        self.actual = self.ctx.by_id[visto[0]]
        self.inicio = time.monotonic()
        return True

    def seguinte(self):
        """The one after this. `None` when there are no more."""
        if self.da_sessao:
            return proximo(self.ctx, self.sessao, self.conjunto,
                           depois_de=self.actual)
        return self.ctx.next_after(self.actual, so_em_ficheiro=True)

    def avanca(self, passou: bool) -> bool:
        """After grading: move to the next if it passed. False at the end."""
        if self.prova is not None:
            if passou:
                self.por_gravar = True
                self.prova.passa(self.actual.id)
                self.por_gravar = False
            #: Also when it failed: the time may have run out meanwhile.
            return self.segue_o_exame(time.time())
        if not passou:
            return True
        if not self.da_sessao:
            if self.sessao.actual:
                print(" " + _continua(self.sessao))
            return True
        seguinte = self.seguinte()
        if seguinte is None:
            self.sessao.guarda()
            _acabou(self.ctx)
            return False
        self.muda_para(seguinte)
        self.anuncia()
        return True

    def corrige(self) -> bool | None:
        return corrige(self.ctx, self.alvo, self.actual, self.inicio,
                       ajuda=self.prova is None)

    def queixa(self, erro: OSError) -> None:
        """A full disk, a folder that is not writable: the session stays, and
        the same command works again when there is space."""
        onde, porque = erro.filename, erro.strerror or erro
        self.ctx.canvas().text(self.ctx.palette.amber(L(
            f"Passou, mas não consegui gravar o exame em `{onde}`: {porque}. "
            "Liberta espaço e corrige outra vez.",
            f"It passed, but I could not save the exam in `{onde}`: {porque}. "
            "Free some space and grade it again.",
            f"C'est réussi, mais impossible d'enregistrer l'examen dans "
            f"`{onde}` : {porque}. Libère de la place et corrige encore.")
            if self.por_gravar else L(
            f"Não consegui usar {onde}: {porque}.",
            f"Could not use {onde}: {porque}.",
            f"Impossible d'utiliser {onde} : {porque}."))).show(clear=False)


def corrige_subject(ctx, pasta: Path, sessao: Sessao, conjunto: list) -> int:
    """`--grade`: grades the exercise that `subject/` shows.

    It is what its `subject.txt` promises, whoever opened it. The session only
    moves on if the exercise is its own.
    """
    visto = em_subject(pasta)
    actual = ctx.by_id.get(visto[0] if visto else sessao.actual)
    if actual is None:
        print(" " + ctx.palette.amber(L(
            f"Não há nenhum exercício em {pasta / 'subject'}: `ft42 drill` "
            "abre um.",
            f"There is no exercise in {pasta / 'subject'}: `ft42 drill` opens "
            "one.",
            f"Il n'y a pas d'exercice dans {pasta / 'subject'} : `ft42 drill` "
            "en ouvre un.")))
        return 2
    corrida = _Corrida(ctx, sessao, conjunto, actual)
    passou = corrida.corrige()
    if passou:
        corrida.avanca(True)
    return 0 if passou else (2 if passou is None else 1)


def corrige_no_exame(corrida: _Corrida, chegou: float) -> int:
    """`--grade` in the exam. `chegou` is when it was asked."""
    if not corrida.segue_o_exame(chegou):
        return _codigo(corrida.prova)
    passou = corrida.corrige()
    if passou:
        try:
            corrida.avanca(True)
        except OSError as erro:
            corrida.queixa(erro)
            return 2  # it did not fail: it was not noted down
    return 0 if passou else (2 if passou is None else 1)


def _assinatura(exercicio, alvo: Path) -> tuple | None:
    """What changes when the answer is saved: the time of the last file saved,
    first. `None` while one of them is missing."""
    try:
        infos = [(alvo.parent / nome).stat() for nome in pedidos(exercicio)]
    except OSError:
        return None
    return (max(i.st_mtime_ns for i in infos),
            *((i.st_mtime_ns, i.st_size) for i in infos))


def _diz_o_que_falta(corrida: _Corrida, ditos: tuple) -> tuple:
    """With several files, `vigia` waits for all of them: it says which are
    missing, once for each change. Saving the first of three is no attempt."""
    if not tem_varios(corrida.actual):
        return ()
    faltam = tuple(nome for nome, ha in como_estao(
        corrida.actual, corrida.alvo) if not ha)
    if faltam and faltam != ditos:
        quais = ", ".join(faltam)
        print("  " + corrida.ctx.palette.grey(L(
            f"falta: {quais}. Corrijo quando houver todos.",
            f"missing: {quais}. I grade when they are all there.",
            f"manque : {quais}. Je corrige quand ils y sont tous.")),
            flush=True)
    return faltam


def vigia(corrida: _Corrida, pausa: float = 1.0,
          voltas: int | None = None) -> int:
    """Grades each time the answer changes. Ctrl-C exits.

    Only the modification time is looked at, with `stat`: no dependencies and no
    system services. It follows `subject/`: with another exercise opened there,
    that one's file is the one to watch.
    """
    ctx = corrida.ctx

    def assinatura():
        return _assinatura(corrida.actual, corrida.alvo)

    print("  " + ctx.palette.grey(L(
        "à espera que graves os ficheiros… (Ctrl-C para sair)",
        "waiting for you to save the files… (Ctrl-C to exit)",
        "en attente de l'enregistrement des fichiers… (Ctrl-C pour quitter)")
        if tem_varios(corrida.actual) else L(
        "à espera que graves o ficheiro… (Ctrl-C para sair)",
        "waiting for you to save the file… (Ctrl-C to exit)",
        "en attente de l'enregistrement du fichier… (Ctrl-C pour quitter)")))
    vista = assinatura()
    ditos, volta = _diz_o_que_falta(corrida, ()), 0
    try:
        while voltas is None or volta < voltas:
            volta += 1
            time.sleep(pausa)
            if corrida.por_gravar:
                #: Only the exam's file is missing. It was already said.
                with suppress(OSError):
                    if not corrida.avanca(True):
                        return 0
                    vista = assinatura()
                continue
            corrida.segue_a_pasta()
            if corrida.segue_o_subject():
                #: Another exercise is not a save: its file may be from
                #: yesterday. The wait starts again from what is there.
                vista = assinatura()
                corrida.anuncia()
                continue
            ditos = _diz_o_que_falta(corrida, ditos)
            alvo, agora = corrida.alvo, assinatura()
            gravou = agora is not None and agora != vista
            quando = time.time()
            if gravou:
                #: The hour of the save, and not the one at which it is seen;
                #: unless it is still to come, by the clock of a network folder.
                quando = min(quando, agora[0] / 1e9)
                vista = agora
            try:
                if corrida.prova is not None \
                        and not corrida.segue_o_exame(quando):
                    return 0
                if gravou and corrida.alvo == alvo \
                        and not corrida.avanca(bool(corrida.corrige())):
                    return 0
            except OSError as erro:
                corrida.queixa(erro)
            #: Only for another file: what was saved during the grading is
            #: still to be graded.
            if corrida.alvo != alvo:
                vista = assinatura()
    except KeyboardInterrupt:
        print()
        if corrida.prova is not None:
            _o_exame_continua(ctx, corrida.prova)
    return 0


def cmd_rendu(ctx, args) -> int:
    """`ft42 drill`. With `--grade`, 1 is «it failed»: what the system did not
    let ft42 read or write is 2, as when there is nothing to grade."""
    ctx.message = ""
    try:
        return _drill(ctx, args)
    except OSError as erro:
        if not args.grade or erro.filename is None:
            raise
        ctx.canvas().text(ctx.palette.amber(nao_abri(
            erro, Path(os.fsdecode(erro.filename))))).show(clear=False)
        return 2
    finally:
        #: It was for a screen, and none opened.
        if ctx.message:
            ctx.canvas().text(ctx.message, indent="  ").blank().show(
                clear=False)
            ctx.message = ""


def _para_o_ecra(ctx, *ditos: str) -> None:
    """Said under the first screen: printed, that screen would cover it."""
    ctx.message = "\n\n".join(filter(None, (ctx.message, *ditos)))


def _diz_do_rank(ctx, args, sessao: Sessao, nova: bool, em_c: bool,
                 do_rank: ranks.Rank | None) -> bool:
    """What there is to know of a rank whose exam is not in C. Whether there
    is nothing to practise in it."""
    if do_rank is None or do_rank.lingua == "c":
        return False
    uma_vez = args.grade or args.watch or args.status or args.next
    if do_rank.numero in ctx.com_exame:
        if not em_c or uma_vez and not args.status:
            return False
        rank = do_rank.numero
        dito = L(
            f"Este treino do rank {rank} começou em C, e acaba em C. Hoje o "
            f"exame é em Python: menu, Exames, Rank {rank}.",
            f"This rank {rank} practice began in C, and ends in C. The exam "
            f"is in Python today: menu, Exams, Rank {rank}.",
            f"Cet entraînement du rank {rank} a commencé en C, et finit en C. "
            f"L'examen est en Python aujourd'hui : menu, Examens, Rank {rank}.")
        if uma_vez:
            ctx.canvas().text(dito, indent="  ").blank().show(clear=False)
        else:
            _para_o_ecra(ctx, dito)
        return False
    #: With no language there is nothing to prepare: it does not start one. A
    #: session that already exists goes on.
    parado = nova and not do_rank.lingua
    if parado or args.status:
        _avisa_do_rank(ctx, sessao.pasta, do_rank)
    elif not uma_vez:
        linhas, comando = _do_rank(ctx, sessao.pasta, do_rank)
        _para_o_ecra(ctx, " ".join((*linhas, f"`{comando}`")))
    return parado


def _drill(ctx, args) -> int:
    ctx.dir = args.dir
    pasta = ctx.pasta
    if args.dir is None \
            and not (args.grade or args.watch or args.status or args.next):
        from .ui.definicoes import dois_sitios

        _para_o_ecra(ctx, dois_sitios())
    sessao = Sessao(pasta)
    escolheu = bool(args.track or args.rank or _modo_pedido(args))
    uma_vez = args.grade or args.watch or args.status or args.next
    prova = Prova.le(pasta)
    no_exame = args.exam or (
        not escolheu and prova is not None and e_do_exame(pasta, prova)
        #: After it is over, plain `ft42 drill` goes back to the training.
        and (prova.a_decorrer or uma_vez))
    #: The exam's own screen says it, and what is printed here goes under it.
    acabou = "" if no_exame and not uma_vez else sessao.deixa_o_exame()
    if acabou and not uma_vez:
        _para_o_ecra(ctx, acabou)
    elif acabou:
        ctx.canvas().text(acabou, indent="  ").blank().show(clear=False)
    if no_exame:
        return _exame(ctx, args, sessao)

    trilho = args.track or sessao.trilho or "exame"
    rank = _normaliza_rank(args.rank or (sessao.rank if trilho == "exame"
                                         else "") or "02")
    if trilho != "exame":
        rank = ""
    em_c = trilho == "exame" and _acaba_em_c(ctx, sessao, rank)
    conjunto = _conjunto(ctx, trilho, rank, sessao.actual if em_c else "")

    visto = em_subject(pasta)
    if uma_vez and not escolheu \
            and visto is not None and visto[0] in ctx.by_id \
            and visto[0] != sessao.actual:
        #: Nobody asked for a track or a mode, and what is in `subject/` was
        #: opened from the menu: it is what the person has in front of them.
        return _faz(ctx, args, _Corrida(ctx, sessao, conjunto,
                                        ctx.by_id[visto[0]]))
    if not conjunto:
        codigo = _nao_ha(ctx, trilho, rank)
        return 2 if args.grade else codigo

    pedido = _modo_pedido(args)
    nova = (trilho, rank) != (sessao.trilho, sessao.rank) \
        or (pedido is not None and pedido != sessao.modo)
    do_rank = ranks.do(rank)
    if rank in ctx.com_exame and ranks.antigo(sessao.actual) and not em_c:
        nova = True  # the C of this rank is all done: Python, in order
    if _diz_do_rank(ctx, args, sessao, nova, em_c, do_rank):
        return 2 if args.grade else 1
    sessao.trilho, sessao.rank = trilho, rank
    if args.minutes is not None:
        #: Without `--exam` the clock does not exist: ignoring it silently made
        #: one believe they were practising against the clock.
        dito = L(
            "--minutes só conta com --exam; esta sessão não tem relógio.",
            "--minutes only counts with --exam; this session has no clock.",
            "--minutes ne compte qu'avec --exam ; cette session n'a pas de "
            "chrono.")
        if uma_vez:
            print("  " + ctx.palette.amber(dito))
        else:
            _para_o_ecra(ctx, dito)
    if nova:
        sessao.modo = pedido or "ordem"
        sessao.revista, sessao.desde = "", 0

    actual = None if nova else ctx.by_id.get(sessao.actual)
    #: `--grade` alone grades what is there, and opens nothing.
    revendo = sessao.modo == "revisao" and (escolheu or not uma_vez)
    if actual is not None and revendo:
        if not sessao.revista and _mexida(ctx, sessao, actual):
            sessao.revista, sessao.desde = actual.id, time.time()
        #: What passed is not under review: another one, from scratch.
        if not _ja_a_rever(ctx, sessao, actual):
            actual = None
    if not _e_da_sessao(ctx, sessao, conjunto, actual) \
            or not uma_vez and actual.id == ctx.no_exame():
        actual = proximo(ctx, sessao, conjunto)
    elif not uma_vez and not revendo and _resolvido(ctx, actual):
        #: Solved from the menu. With nothing after it, it opens all the same.
        seguinte = proximo(ctx, sessao, conjunto, depois_de=actual)
        if seguinte is None:
            _para_o_ecra(ctx, completa())
        actual = seguinte or actual
    if actual is None:
        if sessao.modo == "revisao":
            print(" " + L(
                f"Nada para rever: volta depois de resolveres exercícios há "
                f"mais de {DIAS_REVISAO} dias.",
                f"Nothing to review: come back once you have exercises "
                f"solved more than {DIAS_REVISAO} days ago.",
                f"Rien à revoir : reviens quand tu auras des exercices "
                f"résolus il y a plus de {DIAS_REVISAO} jours."))
        elif sessao.modo == "fraquezas":
            print(" " + L(
                "Ainda não há falhas suficientes para saber onde custa mais.",
                "There are not enough failures yet to know what is hardest.",
                "Pas encore assez d'échecs pour savoir ce qui coûte le "
                "plus."))
        else:
            _acabou(ctx)
        #: With `--grade`, 0 is «it passed», and nothing was graded.
        return 2 if args.grade else 0

    corrida = _Corrida(ctx, sessao, conjunto, actual)
    if not uma_vez:
        corrida.ditos = []
    if nova or sessao.actual != actual.id \
            or not preparado(pasta, actual) \
            or revendo and not _ja_a_rever(ctx, sessao, actual):
        corrida.muda_para(actual)
    else:
        sessao.guarda()

    prova = ctx.prova
    a_meio = prova is not None
    if uma_vez:
        if a_meio and args.status:
            _o_exame_continua(ctx, prova)
        return _faz(ctx, args, corrida)
    if a_meio:
        _para_o_ecra(ctx, f"{_exame_continua(prova)} "
                          f"`{comando_do_exame(prova.rank, prova.pasta)}`")
    _para_o_ecra(ctx, corrida.diz())
    return _abre_a_sessao(ctx, corrida, not getattr(args, "no_clear", False))


def _abre_a_sessao(ctx, corrida: _Corrida, clear: bool) -> int:
    """The session's exercise, where the menu would open it: going back leads
    to its rank or its track, and to the menu."""
    from . import app
    from .ui import screens
    from .ui.temas import do_trilho

    trilho, rank = corrida.sessao.trilho, corrida.sessao.rank
    titulo = {nome: titulo for nome, titulo, _ in app.TRACK_SPECS}
    return app.run(ctx, screens.Home(), clear, (
        screens.EcraRank(rank) if ranks.do(rank)
        else do_trilho(ctx, trilho, titulo.get(trilho, trilho)),
        screens.ExercicioDaSessao(corrida)))


def da_sessao(ctx, exercicio) -> _Corrida | None:
    """The session, if this is the exercise it is at: carrying on with it is
    carrying on with what `--review` or `--random` asked for."""
    sessao = Sessao(ctx.pasta)
    if sessao.era_exame or sessao.actual != exercicio.id \
            or exercicio.id == ctx.no_exame():
        return None
    conjunto = _conjunto(ctx, sessao.trilho or "exame",
                         _normaliza_rank(sessao.rank), sessao.actual)
    if not _e_da_sessao(ctx, sessao, conjunto, exercicio):
        return None
    corrida = _Corrida(ctx, sessao, conjunto, exercicio)
    corrida.ditos = []
    return corrida


def a_rever(ctx, exercicio) -> bool:
    """Whether this one is solved, and being done again for the review."""
    sessao = Sessao(ctx.pasta)
    return sessao.modo == "revisao" and sessao.actual == exercicio.id \
        and _ja_a_rever(ctx, sessao, exercicio)


def _nao_ha(ctx, trilho: str, rank: str) -> int:
    if trilho != "exame":
        ctx.canvas().text(ctx.palette.amber(L(
            f"O trilho {trilho} ainda não tem exercícios que se respondam num "
            f"ficheiro. Os outros fazem-se em `ft42 {trilho}`.",
            f"The {trilho} track has no exercises answered in a file yet. The "
            f"others are in `ft42 {trilho}`.",
            f"La piste {trilho} n'a pas encore d'exercices qui se répondent "
            f"dans un fichier. Les autres sont dans `ft42 {trilho}`."))).show(
            clear=False)
        return 1
    print(" " + ctx.palette.red(L(
        f"não há exercícios do rank {rank}",
        f"there are no rank {rank} exercises",
        f"il n'y a pas d'exercices du rank {rank}")))
    return 1


def _exame(ctx, args, sessao: Sessao) -> int:
    """`--exam`, and whatever is asked while `subject/` is the exam's."""
    pasta = sessao.pasta
    #: When it was asked: loading ft42 may take longer than what is left.
    chegou = getattr(args, "chegou", None) or time.time()
    if args.exam and args.track not in (None, "exame"):
        quais = ", ".join(sorted(ctx.com_exame))
        print(" " + ctx.palette.red(L(
            f"não há exame de {args.track}: só do rank {quais}",
            f"there is no {args.track} exam: only the rank {quais} one",
            f"il n'y a pas d'examen de {args.track} : seulement celui du "
            f"rank {quais}")))
        return 2 if args.grade else 1
    prova = em_curso(ctx, pasta, chegou if args.grade else None)
    if prova is None and not args.exam:
        return _resultado(ctx, Prova.le(pasta))
    uma_vez = args.grade or args.watch or args.status or args.next
    if prova is not None and prova.retirado and (uma_vez or not args.exam):
        with suppress(OSError):
            prova.esgota()
        return _resultado(ctx, prova)
    rank = _normaliza_rank(args.rank or (prova.rank if prova else None))
    do_rank = ranks.do(rank)
    if prova is None or prova.rank != rank:
        if do_rank is None:
            codigo = _nao_ha(ctx, "exame", rank)
            return 2 if args.grade else codigo
        if rank not in ctx.com_exame:
            _avisa_do_rank(ctx, pasta, do_rank)
            return 2 if args.grade else 1
    if args.next:
        ctx.canvas().text(nao_se_salta(), indent="  ").blank().show(
            clear=False)
        return 1
    if not (args.grade or args.watch or args.status) \
            and (args.exam or not prova.expirou):
        return abre_o_exame(ctx, rank, args.minutes,
                            clear=not getattr(args, "no_clear", False),
                            pergunta=args.exam)
    if prova is None and not args.watch:
        #: Asking how it is going must not start a clock.
        canvas = ctx.canvas().text(L(
            "Não há nenhum exame a decorrer. Para começares um:",
            "There is no exam running. To start one:",
            "Aucun examen en cours. Pour en commencer un :"), indent="  ")
        canvas.raw("    " + ctx.palette.amber(comando_do_exame(rank, pasta)))
        canvas.blank().show(clear=False)
        return 2 if args.grade else 1
    if prova is None:
        prova = Prova.comeca(ctx, pasta, rank,
                             args.minutes or do_rank.minutos)
    elif args.minutes is not None and not prova.expirou:
        #: Resuming keeps the clock, as leaving and coming back must not buy
        #: time. What was wrong was not saying so.
        ctx.canvas().text(ctx.palette.amber(L(
            "Já tens um exame a decorrer: --minutes não muda o tempo dele.",
            "You already have an exam running: --minutes does not change its "
            "time.",
            "Tu as déjà un examen en cours : --minutes ne change pas son "
            "temps.")), indent="  ").blank().show(clear=False)
    corrida = _Corrida(
        ctx, sessao, _conjunto(ctx, sessao.trilho or "exame",
                               _normaliza_rank(sessao.rank), sessao.actual),
        ctx.by_id[prova.actual], prova)
    if args.grade:
        return corrige_no_exame(corrida, chegou)
    if not corrida.segue_o_exame(time.time()):
        return _codigo(corrida.prova)
    corrida.anuncia()
    return vigia(corrida) if args.watch else 0


def abre_o_exame(ctx, rank: str, minutos: int | None, clear: bool,
                 pergunta: bool = True) -> int:
    """Opens the exam's screens, where the menu would: going back and to the
    menu lead somewhere. Without `pergunta`, straight to the exercise it is at."""
    from . import app
    from .ui import screens

    prova = ctx.prova
    return app.run(ctx, screens.Home(), clear, (
        *((screens.EcraRank(rank),) if ranks.do(rank) else ()),
        screens.AntesDoExame(rank, minutos) if pergunta or prova is None
        else screens.abre(ctx, ctx.by_id[prova.actual])))


def _faz(ctx, args, corrida: _Corrida) -> int:
    """What is done once and exits: `--status`, `--next`, `--grade`, `--watch`."""
    sessao, conjunto = corrida.sessao, corrida.conjunto
    if args.next:
        seguinte = corrida.seguinte()
        if seguinte is None:
            print(" " + L("Não há outro por resolver.",
                          "There is no other one left to solve.",
                          "Il n'en reste pas d'autre à résoudre."))
            return 0
        (corrida.muda_para if corrida.da_sessao else corrida.abre)(seguinte)
    if args.grade:
        return corrige_subject(ctx, sessao.pasta, sessao, conjunto)
    corrida.anuncia()
    return vigia(corrida) if args.watch else 0
