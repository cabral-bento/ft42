"""Persistent progress: attempts, times and failure rate.

It is this that enables three things neither source tool had:

1. **Show the solution after N failed attempts.** The counter lives here, not in
   the exercise, so it holds for the exam, shell and Makefile exercises without a
   new line in each one.
2. **Train the weak spots**: pick exercises by highest failure rate.
3. **Know where you are**: examshell deleted the `rendu` on exit and kept nothing.

Stored in SQLite at `~/.ft42/progress.db`. SQLite because it comes in the
standard library, handles concurrent writes and does not corrupt on a Ctrl-C partway.
"""

from __future__ import annotations

import errno
import math
import os
import shlex
import sqlite3
import time
from contextlib import closing, contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

from . import migra

#: `FT42_DIR` changes the folder: for whoever has a read-only HOME, or wants
#: progress on a USB stick.
DEFAULT_DB = (Path(os.environ["FT42_DIR"]).expanduser()
              if os.environ.get("FT42_DIR") else Path.home() / ".ft42"
              ) / "progress.db"


#: The folder for everything ft42 stores: the progress, the language, the theme,
#: the history. A single one, so `FT42_DIR` changes it all at once.
PASTA = DEFAULT_DB.parent


class ProgressoIndisponivel(Exception):
    """There is nowhere to store progress. The message says where and what to do."""


SOLUCAO = -1
"""In `help`: the solution. From 0 up, the highest hint."""


@dataclass(frozen=True, slots=True)
class Stats:
    exercise: str
    attempts: int
    failures: int
    passes: int
    best_seconds: float | None
    last_passed: bool | None

    @property
    def failure_rate(self) -> float:
        return self.failures / self.attempts if self.attempts else 0.0

    @property
    def solved(self) -> bool:
        return self.passes > 0


class NumeroImpossivel(ValueError):
    """In an export: a date or a count that no ft42 writes."""

    def __init__(self, valor) -> None:
        from .idioma import L

        visto = f"{valor!r:.40}"
        super().__init__(L(
            f"tem um número impossível, {visto}. Não importei nada",
            f"it has an impossible number, {visto}. Nothing was imported",
            f"il contient un nombre impossible, {visto}. Rien n'a été "
            "importé"))


#: The year 2286, in seconds. A date further on would be the last one for ever.
_MAIOR = 1e10


def _segundos(valor) -> float:
    try:
        numero = float(valor)
    except OverflowError:
        raise NumeroImpossivel(valor) from None
    if not math.isfinite(numero) or not 0 <= numero <= _MAIOR:
        raise NumeroImpossivel(valor)
    return numero


def _pista(valor) -> int:
    if not SOLUCAO <= (numero := _segundos(valor + 1) - 1) <= 1000 \
            or numero != int(numero):
        raise NumeroImpossivel(valor)
    return int(numero)


def _ou_nada(tipo, valor):
    return None if valor is None else tipo(valor)


def estragada(exc: sqlite3.Error) -> bool:
    """Whether the file is not a database, or is corrupted. Anything else, and
    the progress is fine: in use, full, read-only, or of another version.

    By what SQLite says, which is always in English: other errors also come as
    `DatabaseError`, and `sqlite_errorcode` only exists from Python 3.11 on.
    """
    return "not a database" in str(exc) or "malformed" in str(exc)


#: The first time stays, and the last one moves on.
_VIU = ("INSERT INTO revealed (exercise, at, last_at) VALUES (?, ?, ?)"
        " ON CONFLICT(exercise) DO UPDATE"
        " SET last_at = COALESCE(excluded.last_at, excluded.at)"
        " WHERE COALESCE(excluded.last_at, excluded.at)"
        " > COALESCE(last_at, at)")


ESPERA = 5.0
"""Seconds waiting for another ft42 to let go: what SQLite waits, too."""


@contextmanager
def _um_de_cada_vez(pasta: Path):
    """Holds the folder, without leaving a file in it. Never goes on without:
    it raises what SQLite says of a database in use, or what the system said."""
    import fcntl

    fd, fim = os.open(pasta, os.O_RDONLY), time.monotonic() + ESPERA
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= fim:
                    raise sqlite3.OperationalError(
                        "database is locked") from None
                time.sleep(0.05)
        yield
    finally:
        os.close(fd)


def explica_estragada(path: Path, exc: sqlite3.Error) -> str:
    """For a file that opened, and is damaged further in. It stays where it
    is: what can still be read in it is the learner's."""
    from .idioma import L

    copias, copia = [], None
    with suppress(OSError):
        copias, copia = migra.copias(path), migra.copia_boa(path)
    inicio = L(
        f"o ficheiro do progresso está danificado: {path} ({exc}).\n"
        "   Não lhe mexi. Fecha o ft42 e muda-lhe o nome, sem o apagares: ",
        f"the progress file is damaged: {path} ({exc}).\n"
        "   I did not touch it. Close ft42 and rename it, without deleting "
        "it: ",
        f"le fichier de progression est abîmé : {path} ({exc}).\n"
        "   Je n'y ai pas touché. Ferme ft42 et renomme-le, sans le "
        "supprimer : ")
    if copia:
        return inicio + L(
            "pode ainda ter conserto. A cópia inteira mais recente, de antes "
            f"de uma atualização, é\n   {copia}\n   Copia-a para {path} e tens o "
            "progresso até essa altura.",
            "it may still be repaired. The newest whole copy, from before "
            f"an update, is\n   {copia}\n   Copy it to {path} and you have "
            "your progress up to then.",
            "il est peut-être réparable. La copie intacte la plus récente, "
            f"d'avant une mise à jour, est\n   {copia}\n   Copie-la vers {path} et "
            "tu retrouves ta progression jusque-là.")
    if copias:
        return inicio + L(
            "pode ainda ter conserto. As cópias ao lado também estão "
            "danificadas; o ft42 começa um novo, e `ft42 progress --import` "
            "traz o que tenhas exportado.",
            "it may still be repaired. The copies beside it are damaged too; "
            "ft42 starts a new one, and `ft42 progress --import` brings back "
            "what you exported.",
            "il est peut-être réparable. Les copies à côté sont abîmées "
            "aussi ; ft42 en commence un nouveau, et `ft42 progress --import` "
            "ramène ce que tu as exporté.")
    return inicio + L(
        "pode ainda ter conserto. Não há nenhuma cópia ao lado; o ft42 começa "
        "um novo, e `ft42 progress --import` traz o que tenhas exportado.",
        "it may still be repaired. There is no copy beside it; ft42 starts a "
        "new one, and `ft42 progress --import` brings back what you exported.",
        "il est peut-être réparable. Il n'y a pas de copie à côté ; ft42 en "
        "commence un nouveau, et `ft42 progress --import` ramène ce que tu as "
        "exporté.")


class Progress:
    """Access to the history. Safe to use with `with`."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else DEFAULT_DB
        self.aviso = ""
        """What to tell the learner on the first screen: it covers `stderr`."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            try:
                self._conn = migra.abre(self.path)
            except sqlite3.DatabaseError as exc:
                if not estragada(exc):
                    raise
                self._conn = self._recomeca()
        except (OSError, sqlite3.Error) as exc:
            raise self._indisponivel(exc) from exc

    def _recomeca(self) -> sqlite3.Connection:
        """A file that is not a database (corrupted, or written by something
        else). Without this, **every** command failed until someone found it
        and deleted it by hand. It is kept aside — it may be repairable — and
        another is started.
        """
        with _um_de_cada_vez(self.path.parent):
            try:
                #: Another ft42 may have done it while this one waited: what is
                #: there now is the new one, and somebody is writing to it.
                return migra.abre(self.path)
            except sqlite3.DatabaseError as exc:
                if not estragada(exc):
                    raise
            self._guarda_danificada()
            return migra.abre(self.path)

    def _guarda_danificada(self) -> None:
        import sys

        from .idioma import L

        for copia in migra.nomes(self.path, "danificada"):
            #: Taken first, and only then written over: `rename` alone would
            #: erase what somebody else had kept under that name.
            with suppress(FileExistsError):
                copia.touch(exist_ok=False)
                break
        try:
            self.path.replace(copia)
        except OSError:
            copia.unlink(missing_ok=True)
            raise
        print(" ft42: " + L(
            f"o ficheiro do progresso estava danificado; guardei-o em "
            f"{copia} e comecei um novo.",
            f"the progress file was damaged; I kept it as {copia} and "
            f"started a new one.",
            f"le fichier de progression était abîmé ; je l'ai gardé dans "
            f"{copia} et j'en ai commencé un nouveau."), file=sys.stderr)
        self.aviso = L(
            "O ficheiro do teu progresso estava estragado, por isso a conta "
            f"recomeça em 0. Não o apaguei: está em {copia}.",
            "Your progress file was damaged, so the count starts again at 0. "
            f"I did not delete it: it is at {copia}.",
            "Ton fichier de progression était abîmé, donc le compte repart à "
            f"0. Je ne l'ai pas supprimé : il est dans {copia}.")

    def _indisponivel(self, exc: Exception) -> "ProgressoIndisponivel":
        """What is wrong and what to do, by what SQLite says: its messages are
        always in English, and Python 3.10 gives nothing else."""
        from .idioma import L

        disse, pasta = str(exc), self.path.parent
        ficou = L("O teu progresso continua lá, como estava.",
                  "Your progress is still there, as it was.",
                  "Ta progression est toujours là, telle quelle.")
        if "locked" in disse:
            return ProgressoIndisponivel(L(
                f"outro programa está a usar o progresso, em {self.path} "
                f"({exc}).\n   {ficou} Fecha o outro ft42, ou espera que "
                "acabe, e tenta outra vez.",
                f"another program is using the progress, in {self.path} "
                f"({exc}).\n   {ficou} Close the other ft42, or wait for it "
                "to finish, and try again.",
                f"un autre programme utilise la progression, dans {self.path} "
                f"({exc}).\n   {ficou} Ferme l'autre ft42, ou attends qu'il "
                "finisse, et réessaie."))
        if "disk is full" in disse or getattr(exc, "errno", None) in (
                errno.ENOSPC, errno.EDQUOT):
            return ProgressoIndisponivel(L(
                f"o disco está cheio: não consigo escrever em {self.path} "
                f"({exc}).\n   {ficou} Liberta espaço e tenta outra vez.",
                f"the disk is full: I cannot write to {self.path} ({exc}).\n"
                f"   {ficou} Free some space and try again.",
                f"le disque est plein : impossible d'écrire dans {self.path} "
                f"({exc}).\n   {ficou} Libère de la place et réessaie."))
        if "readonly" in disse:
            #: `cp` keeps the folder closed too, so the copy has to be opened.
            de = shlex.quote(str(pasta))
            copiar = (f"cp -r {de} ~/ft42-progress && "
                      "chmod -R u+w ~/ft42-progress\n"
                      "   FT42_DIR=~/ft42-progress ft42")
            return ProgressoIndisponivel(L(
                f"não tenho licença para escrever em {self.path} ({exc}).\n"
                f"   {ficou} Dá escrita ao ficheiro e à pasta dele (chmod u+w) "
                "e tenta outra vez. Se não puderes, copia a pasta e abre "
                f"a cópia:\n   {copiar}",
                f"I am not allowed to write to {self.path} ({exc}).\n"
                f"   {ficou} Make the file and its folder writable (chmod u+w) "
                "and try again. If you cannot, copy the folder and open the "
                f"copy:\n   {copiar}",
                f"je n'ai pas le droit d'écrire dans {self.path} ({exc}).\n"
                f"   {ficou} Rends le fichier et son dossier accessibles en "
                "écriture (chmod u+w) et réessaie. Si tu ne peux pas, copie "
                f"le dossier et ouvre la copie :\n   {copiar}"))
        if "I/O error" in disse:
            #: A home with its quota used up says this, and not «full».
            return ProgressoIndisponivel(L(
                f"o disco falhou ao ler ou escrever {self.path} ({exc}).\n"
                "   Não mudei o ficheiro. Confirma que o disco está ligado e "
                "que ainda tens espaço, e tenta outra vez.",
                f"the disk failed to read or write {self.path} ({exc}).\n"
                "   I did not change the file. Check the disk is connected and "
                "you still have space, and try again.",
                f"le disque n'a pas pu lire ou écrire {self.path} ({exc}).\n"
                "   Je n'ai pas modifié le fichier. Vérifie que le disque est "
                "branché et qu'il te reste de la place, et réessaie."))
        if isinstance(exc, sqlite3.Error) and "unable to open" not in disse:
            return ProgressoIndisponivel(L(
                f"não consigo usar {self.path}: parece ser de outra versão do "
                f"ft42 ({exc}).\n   {ficou} Atualiza o ft42, ou escolhe outra "
                "pasta: FT42_DIR=~/outra/pasta ft42",
                f"I cannot use {self.path}: it seems to be from another "
                f"version of ft42 ({exc}).\n   {ficou} Update ft42, or pick "
                "another folder: FT42_DIR=~/other/folder ft42",
                f"impossible d'utiliser {self.path} : il semble venir d'une "
                f"autre version de ft42 ({exc}).\n   {ficou} Mets ft42 à "
                "jour, ou choisis un autre dossier : "
                "FT42_DIR=~/autre/dossier ft42"))
        return ProgressoIndisponivel(L(
            f"não consigo guardar o progresso em {pasta} ({exc}).\n"
            f"   Confirma que a pasta existe e tem escrita, ou escolhe outra: "
            f"FT42_DIR=~/outra/pasta ft42",
            f"I cannot store progress in {pasta} ({exc}).\n"
            f"   Check the folder exists and is writable, or pick another: "
            f"FT42_DIR=~/other/folder ft42",
            f"impossible d'enregistrer la progression dans {pasta} ({exc}).\n"
            f"   Vérifie que le dossier existe et qu'on peut y écrire, ou "
            f"choisis-en un autre : FT42_DIR=~/autre/dossier ft42"))

    # -- lifecycle ---------------------------------------------------------

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Progress":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    # -- writing -----------------------------------------------------------

    def record(
        self,
        exercise: str,
        *,
        passed: bool,
        seconds: float = 0.0,
        detail: str = "",
        origin: str | None = None,
        help: int | None = None,
    ) -> None:
        """`origin` is `training`, `review` or `exam`. `help` is what had been
        seen of this exercise since it was last solved: the highest hint,
        or `SOLUCAO`. `None`, in either, is «not known»."""
        with closing(self._conn.cursor()) as cur:
            cur.execute(
                "INSERT INTO attempts (exercise, passed, seconds, at, detail,"
                " origin, help) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (exercise, int(passed), seconds, time.time(), detail, origin,
                 help),
            )
        self._conn.commit()

    def mark_revealed(self, exercise: str) -> None:
        agora = time.time()
        with closing(self._conn.cursor()) as cur:
            cur.execute(_VIU, (exercise, agora, agora))
        self._conn.commit()

    def mark_hint(self, exercise: str, level: int) -> None:
        """Hint number `level` was shown."""
        with closing(self._conn.cursor()) as cur:
            self._junta_pista(cur, exercise, level, time.time())
        self._conn.commit()

    def _junta_pista(self, cur, exercise: str, level: int, at: float) -> None:
        """The highest since the exercise was last solved: what was seen
        before that no longer counts, here or in what is imported."""
        cur.execute("SELECT level, at FROM hints WHERE exercise = ?",
                    (exercise,))
        if tinha := cur.fetchone():
            passou = self.last_pass(exercise) or 0
            if min(at, tinha["at"]) > passou:
                level = max(level, tinha["level"])
                at = max(at, tinha["at"])
            elif at <= tinha["at"]:
                return
        cur.execute("INSERT OR REPLACE INTO hints (exercise, level, at)"
                    " VALUES (?, ?, ?)", (exercise, level, at))

    def viu_ajuda(self, exercise: str) -> bool:
        """Whether a hint or the solution of it is on record."""
        with closing(self._conn.cursor()) as cur:
            cur.execute("SELECT 1 FROM hints WHERE exercise = :e UNION "
                        "SELECT 1 FROM revealed WHERE exercise = :e",
                        {"e": exercise})
            return cur.fetchone() is not None

    def reset(self, exercise: str) -> None:
        with closing(self._conn.cursor()) as cur:
            cur.execute("DELETE FROM attempts WHERE exercise = ?", (exercise,))
            cur.execute("DELETE FROM revealed WHERE exercise = ?", (exercise,))
            cur.execute("DELETE FROM hints WHERE exercise = ?", (exercise,))
        self._conn.commit()

    # -- reading -----------------------------------------------------------

    def failed_attempts(self, exercise: str) -> int:
        """Failed attempts since the last time it passed.

        Counts from the last pass on purpose: whoever solves it and then breaks
        it gets their three attempts back before seeing the solution.
        """
        with closing(self._conn.cursor()) as cur:
            cur.execute(
                "SELECT COALESCE(MAX(id), 0) FROM attempts"
                " WHERE exercise = ? AND passed = 1",
                (exercise,),
            )
            last_pass = cur.fetchone()[0]
            cur.execute(
                "SELECT COUNT(*) FROM attempts"
                " WHERE exercise = ? AND passed = 0 AND id > ?",
                (exercise, last_pass),
            )
            return int(cur.fetchone()[0])

    def may_reveal_solution(self, exercise: str, reveal_after: int = 3) -> bool:
        """The solution only appears after the person tries for real.

        `reveal_after <= 0` turns off revealing for that exercise. One that was
        seen stays within reach until the exercise is solved, and then closes:
        whoever comes back to it later tries on their own first.
        """
        if reveal_after <= 0:
            return False
        if self.failed_attempts(exercise) >= reveal_after:
            return True
        return self.seen_since_last_pass(exercise)

    def seen_since_last_pass(self, exercise: str) -> bool:
        """Whether the solution was seen, and it was not solved since."""
        with closing(self._conn.cursor()) as cur:
            cur.execute("SELECT COALESCE(last_at, at) FROM revealed"
                        " WHERE exercise = ?", (exercise,))
            row = cur.fetchone()
        return row is not None and row[0] > (self.last_pass(exercise) or 0)

    def help_since_last_pass(self, exercise: str) -> int | None:
        """For `record`: `SOLUCAO`, or the highest hint seen. `None` when an
        ft42 that did not note the hints down had attempts here since."""
        if self.seen_since_last_pass(exercise):
            return SOLUCAO
        passou = self.last_pass(exercise) or 0
        with closing(self._conn.cursor()) as cur:
            cur.execute("SELECT level FROM hints WHERE exercise = ? AND at > ?",
                        (exercise, passou))
            if linha := cur.fetchone():
                return linha["level"]
            cur.execute("SELECT 1 FROM attempts WHERE exercise = ? AND at > ?"
                        " AND origin IS NULL LIMIT 1", (exercise, passou))
            return None if cur.fetchone() else 0

    # -- declared concepts -------------------------------------------------

    def declare(self, *concepts: str) -> int:
        """Saves concepts as declared. Returns how many were new."""
        agora = time.time()
        novos = [c for c in concepts if c not in self.declarations()]
        with closing(self._conn.cursor()) as cur:
            cur.executemany(
                "INSERT OR IGNORE INTO declared (concept, at) VALUES (?, ?)",
                [(c, agora) for c in concepts],
            )
        self._conn.commit()
        return len(novos)

    def forget(self, *concepts: str) -> int:
        """Removes declarations. Returns how many existed."""
        existentes = [c for c in concepts if c in self.declarations()]
        with closing(self._conn.cursor()) as cur:
            cur.executemany(
                "DELETE FROM declared WHERE concept = ?",
                [(c,) for c in concepts],
            )
        self._conn.commit()
        return len(existentes)

    def forget_all(self) -> int:
        quantas = len(self.declarations())
        with closing(self._conn.cursor()) as cur:
            cur.execute("DELETE FROM declared")
        self._conn.commit()
        return quantas

    def declarations(self) -> set[str]:
        with closing(self._conn.cursor()) as cur:
            rows = cur.execute("SELECT concept FROM declared").fetchall()
        return {row["concept"] for row in rows}

    def attempts_until_reveal(self, exercise: str, reveal_after: int = 3) -> int:
        if reveal_after <= 0:
            return -1
        return max(0, reveal_after - self.failed_attempts(exercise))

    def was_revealed(self, exercise: str) -> bool:
        with closing(self._conn.cursor()) as cur:
            cur.execute("SELECT 1 FROM revealed WHERE exercise = ?", (exercise,))
            return cur.fetchone() is not None

    def stats(self, exercise: str) -> Stats:
        with closing(self._conn.cursor()) as cur:
            cur.execute(
                "SELECT COUNT(*) AS n,"
                "       SUM(passed) AS passes,"
                "       MIN(CASE WHEN passed = 1 AND seconds > 0 THEN seconds END) AS best"
                " FROM attempts WHERE exercise = ?",
                (exercise,),
            )
            row = cur.fetchone()
            cur.execute(
                "SELECT passed FROM attempts WHERE exercise = ?"
                " ORDER BY id DESC LIMIT 1",
                (exercise,),
            )
            last = cur.fetchone()

        total = int(row["n"] or 0)
        passes = int(row["passes"] or 0)
        return Stats(
            exercise=exercise,
            attempts=total,
            failures=total - passes,
            passes=passes,
            best_seconds=row["best"],
            last_passed=bool(last["passed"]) if last else None,
        )

    def weakest(self, limit: int = 10, candidates: list[str] | None = None) -> list[Stats]:
        """Exercises by greatest difficulty, for the "train the weak" mode.

        Orders by never-solved first, then by failure rate, then by number of
        failures. Never-attempted exercises do not enter: there is no data
        saying they are weak.
        """
        with closing(self._conn.cursor()) as cur:
            cur.execute("SELECT DISTINCT exercise FROM attempts")
            names = [r["exercise"] for r in cur.fetchall()]
        if candidates is not None:
            allowed = set(candidates)
            names = [n for n in names if n in allowed]

        collected = [self.stats(n) for n in names]
        collected = [s for s in collected if s.failures > 0]
        collected.sort(key=lambda s: (s.solved, -s.failure_rate, -s.failures))
        return collected[:limit]

    def tried(self, solved: bool = False) -> set[str]:
        """The exercises with an attempt; with `solved`, with one that passed."""
        with closing(self._conn.cursor()) as cur:
            cur.execute("SELECT DISTINCT exercise FROM attempts"
                        + " WHERE passed = 1" * solved)
            return {row["exercise"] for row in cur.fetchall()}

    def summary(self) -> dict[str, int]:
        with closing(self._conn.cursor()) as cur:
            cur.execute(
                "SELECT COUNT(DISTINCT exercise) AS tried,"
                "       COUNT(*) AS attempts,"
                "       SUM(passed) AS passes"
                " FROM attempts"
            )
            row = cur.fetchone()
            cur.execute(
                "SELECT COUNT(DISTINCT exercise) FROM attempts WHERE passed = 1"
            )
            solved = int(cur.fetchone()[0])
        return {
            "exercises_tried": int(row["tried"] or 0),
            "exercises_solved": solved,
            "total_attempts": int(row["attempts"] or 0),
            "total_passes": int(row["passes"] or 0),
        }

    # -- taking the progress to another machine ----------------------------

    #: The export format version, so a future import knows what it reads.
    #: The 1 had no `origin`, no `help`, no `last_at` and no `hints`.
    FORMATO = 2

    def export(self) -> dict:
        """Everything in the database, in a dictionary saved as JSON.

        Whoever practises at the cluster and at home had two databases with no
        way to merge them. You export from one, import into the other.
        """
        with closing(self._conn.cursor()) as cur:
            cur.execute("SELECT exercise, passed, seconds, at, detail,"
                        " origin, help FROM attempts ORDER BY at")
            tentativas = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT exercise, at, last_at FROM revealed")
            reveladas = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT concept, at FROM declared")
            declarados = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT exercise, level, at FROM hints")
            pistas = [dict(r) for r in cur.fetchall()]
        return {"ft42": self.FORMATO, "attempts": tentativas,
                "revealed": reveladas, "declared": declarados,
                "hints": pistas}

    def import_(self, dados: dict) -> int:
        """Merges an export into this database. Returns the new attempts.

        Merges and does not replace: importing the same export twice duplicates
        nothing, because an attempt is the same if it has the same exercise, the
        same instant and the same result.
        """
        formato = dados.get("ft42") if isinstance(dados, dict) else None
        if type(formato) is not int or formato < 1:
            raise ValueError("not an ft42 progress export")
        if formato > self.FORMATO:
            from .idioma import L

            raise ValueError(L(
                "foi exportado por um ft42 mais recente do que este. "
                "Atualiza este e importa outra vez",
                "it was exported by an ft42 newer than this one. Update this "
                "one and import it again",
                "il a été exporté par un ft42 plus récent que celui-ci. Mets "
                "celui-ci à jour et réimporte-le"))
        #: Validate everything before writing: a file broken partway cannot
        #: leave half of it imported.
        try:
            tentativas = [(str(t["exercise"]), int(bool(t["passed"])),
                           _segundos(t.get("seconds", 0)), _segundos(t["at"]),
                           str(t.get("detail", "")),
                           _ou_nada(str, t.get("origin")),
                           _ou_nada(_pista, t.get("help")))
                          for t in dados.get("attempts", [])]
            reveladas = [(str(r["exercise"]), _segundos(r["at"]),
                          _ou_nada(_segundos, r.get("last_at")))
                         for r in dados.get("revealed", [])]
            declarados = [(str(d["concept"]), _segundos(d["at"]))
                          for d in dados.get("declared", [])]
            pistas = [(str(p["exercise"]), max(_pista(p["level"]), 1),
                       _segundos(p["at"])) for p in dados.get("hints", [])]
        except NumeroImpossivel:
            raise
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f"damaged ft42 progress export ({exc!r})") from exc
        try:
            novas = self._junta(tentativas, reveladas, declarados, pistas)
            self._conn.commit()
        except Exception as exc:
            #: All of it or none, here too: what was left open went in with
            #: the next thing written.
            with suppress(sqlite3.Error):
                self._conn.rollback()
            if isinstance(exc, sqlite3.OperationalError):
                raise self._indisponivel(exc) from exc
            raise
        return novas

    def _junta(self, tentativas: list, reveladas: list,
               declarados: list, pistas: list) -> int:
        """What `import_` writes, still to be confirmed."""
        novas = 0
        with closing(self._conn.cursor()) as cur:
            for tentativa in tentativas:
                exercicio, passou, _, quando, *_ = tentativa
                cur.execute(
                    "SELECT 1 FROM attempts WHERE exercise = ? AND at = ?"
                    " AND passed = ?", (exercicio, quando, passou))
                if cur.fetchone():
                    continue
                cur.execute(
                    "INSERT INTO attempts (exercise, passed, seconds, at,"
                    " detail, origin, help) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    tentativa)
                novas += 1
            cur.executemany(_VIU, reveladas)
            cur.executemany("INSERT OR IGNORE INTO declared (concept, at)"
                            " VALUES (?, ?)", declarados)
            #: After the attempts: which hints still count depends on them.
            for pista in pistas:
                self._junta_pista(cur, *pista)
        return novas

    def last_attempt(self) -> tuple[str, float] | None:
        """The last exercise answered, in any track, and when (epoch)."""
        with closing(self._conn.cursor()) as cur:
            #: By the hour and not by the `id`: an import adds old attempts.
            cur.execute("SELECT exercise, at FROM attempts"
                        " ORDER BY at DESC, id DESC LIMIT 1")
            linha = cur.fetchone()
        return (linha["exercise"], float(linha["at"])) if linha else None

    def failed_the_same(self, exercise: str, detail: str) -> bool:
        """Whether the last attempt failed, and with this same `detail`."""
        with closing(self._conn.cursor()) as cur:
            cur.execute("SELECT passed, detail FROM attempts WHERE exercise = ?"
                        " ORDER BY id DESC LIMIT 1", (exercise,))
            linha = cur.fetchone()
        return linha is not None and not linha["passed"] \
            and linha["detail"] == detail

    def last_pass(self, exercise: str) -> float | None:
        """When it was last solved (epoch), for review."""
        with closing(self._conn.cursor()) as cur:
            cur.execute("SELECT MAX(at) FROM attempts"
                        " WHERE exercise = ? AND passed = 1", (exercise,))
            valor = cur.fetchone()[0]
        return float(valor) if valor is not None else None
