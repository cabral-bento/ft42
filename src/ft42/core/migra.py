"""Opens the progress database, and brings an older one up to date.

`PRAGMA user_version` says how many of the `PASSOS` a database has had; 0 is
one from before they existed, or a new one. Three rules, and the tests hold
them:

- **All or nothing.** One transaction, with the lock taken before the version
  is read again: of two ft42 opened together, one migrates and the other finds
  it done. Never `executescript`, which confirms what was open.
- **A copy first**, with the state from before, in the same folder.
- **A step only adds**: tables, and columns that are null or have a `DEFAULT`.
  An older ft42 opens the new database and writes to it, and this one opens
  one that is newer, without touching what it does not know.
"""

from __future__ import annotations

import itertools
import os
import re
import sqlite3
import tempfile
import time
from collections.abc import Iterator
from contextlib import closing, suppress
from pathlib import Path

COPIAS = 3
"""How many copies are kept: the newest ones."""

#: What the first ft42 created, and what all of them read.
_DE_INICIO = (
    """CREATE TABLE IF NOT EXISTS attempts (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        exercise    TEXT    NOT NULL,
        passed      INTEGER NOT NULL,
        seconds     REAL    NOT NULL DEFAULT 0,
        at          REAL    NOT NULL,
        detail      TEXT    NOT NULL DEFAULT ''
    )""",
    "CREATE INDEX IF NOT EXISTS idx_attempts_exercise ON attempts(exercise)",
    """CREATE TABLE IF NOT EXISTS revealed (
        exercise    TEXT PRIMARY KEY,
        at          REAL NOT NULL
    )""",
    #: Concepts the person declared they know, without having earned them in
    #: an exercise. Nothing saved them once, and the ladder, which exists to
    #: guide the newcomer, became a cage for whoever already knows.
    """CREATE TABLE IF NOT EXISTS declared (
        concept     TEXT PRIMARY KEY,
        at          REAL NOT NULL
    )""",
)

_COLUNAS = {
    "attempts": "id, exercise, passed, seconds, at, detail",
    "revealed": "exercise, at",
    "declared": "concept, at",
}


#: The highest hint shown since the exercise was last solved, and when. It came
#: into step 1 after some databases had already had that step.
_PISTAS = """CREATE TABLE IF NOT EXISTS hints (
    exercise    TEXT PRIMARY KEY,
    level       INTEGER NOT NULL,
    at          REAL NOT NULL
)"""


def _passo_1(cur: sqlite3.Cursor) -> None:
    """Where an attempt came from and the help there was; the hints, and the
    last time a solution was seen; and where the phases and the project gradings will go."""
    for comando in _DE_INICIO:
        cur.execute(comando)
    #: Null is «not known»: what an older ft42 wrote, before or after this.
    _acrescenta(cur, "attempts", "origin", "TEXT")
    _acrescenta(cur, "attempts", "help", "INTEGER")
    cur.execute(_PISTAS)
    #: `at` is still the first time. An older ft42 only knows that one.
    _acrescenta(cur, "revealed", "last_at", "REAL")
    cur.execute("""CREATE TABLE IF NOT EXISTS fases (
        track       TEXT NOT NULL,
        phase       TEXT NOT NULL,
        at          REAL NOT NULL,
        how         TEXT NOT NULL DEFAULT '',
        PRIMARY KEY (track, phase)
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS avaliacoes (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        project     TEXT    NOT NULL,
        passed      INTEGER NOT NULL,
        at          REAL    NOT NULL,
        detail      TEXT    NOT NULL DEFAULT ''
    )""")


#: In order, and never changed after a version went out with them: a new one
#: goes at the end.
PASSOS = (_passo_1,)


def _acrescenta(cur: sqlite3.Cursor, tabela: str, coluna: str,
                tipo: str) -> None:
    """Unless it is there: a database rebuilt from a `.dump` has the columns
    and lost the version."""
    if coluna not in {c["name"] for c in cur.execute(
            f"PRAGMA table_info({tabela})")}:
        cur.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")


def abre(path: Path) -> sqlite3.Connection:
    """The database, up to date. When it cannot, it raises what SQLite or the
    system said, and the file is as it was."""
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    try:
        if _versao(conn) < len(PASSOS):
            _migra(conn, path)
        if "hints" not in _confirma(conn):
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(_PISTAS)
            conn.commit()
    except BaseException:
        #: Closing undoes what was not confirmed, on a Ctrl-C too.
        conn.close()
        raise
    return conn


def _versao(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _confirma(conn: sqlite3.Connection) -> set[str]:
    """The tables there are. Raises if one of ours is of another shape, or if
    the file is not a database."""
    ha = {linha["name"] for linha in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    for tabela in _COLUNAS.keys() & ha:
        conn.execute(f"SELECT {_COLUNAS[tabela]} FROM {tabela} LIMIT 0")
    return ha


def _migra(conn: sqlite3.Connection, path: Path) -> None:
    conn.execute("BEGIN IMMEDIATE")
    versao = _versao(conn)
    if versao >= len(PASSOS):
        conn.rollback()  # another ft42 did it while this one waited
        return
    if _confirma(conn):
        #: The same number: only to find out now, and not after the copy, that
        #: nothing can be written here.
        conn.execute(f"PRAGMA user_version = {versao}")
        _copia(path, versao)
    with closing(conn.cursor()) as cur:
        for passo in PASSOS[versao:]:
            passo(cur)
        cur.execute(f"PRAGMA user_version = {len(PASSOS)}")
    conn.commit()


def _copia(path: Path, versao: int) -> None:
    """The database as it is, beside it, in `progress.db.v0-<when>`.

    With the lock taken, so it is exactly what is about to change; and through
    another connection, because `backup` does not read from one that is
    writing. It only gets its name when it is whole.
    """
    for resto in _restos(path):
        #: Of one that was killed here: with the lock taken, nobody else is.
        with suppress(OSError):
            resto.unlink()
    fd, nome = tempfile.mkstemp(prefix=f"{path.name}.copy-", dir=path.parent)
    os.close(fd)
    parte = Path(nome)
    try:
        with closing(sqlite3.connect(str(path))) as de, \
                closing(sqlite3.connect(nome)) as para:
            de.backup(para)
        antigas = copias(path)
        if any(_iguais(antiga, parte) for antiga in antigas):
            return  # a step that fails every time does not leave one each time
        for nome in nomes(path, f"v{versao}"):
            if not os.path.lexists(nome):
                parte.replace(nome)
                break
    finally:
        parte.unlink(missing_ok=True)
    #: The one just made is not in `antigas`: a clock that is behind puts it
    #: first in the order, and it would be the one to go.
    for velha in antigas[:len(antigas) + 1 - COPIAS]:
        with suppress(OSError):
            velha.unlink()


def _iguais(uma: Path, outra: Path) -> bool:
    try:
        return uma.read_bytes() == outra.read_bytes()
    except OSError:
        return False  # one that cannot be read is no reason to stop here


def copia_boa(path: Path) -> Path | None:
    """The newest copy that is whole. Nothing is written, not even beside it."""
    for copia in reversed(copias(path)):
        with suppress(OSError, sqlite3.Error), closing(sqlite3.connect(
                copia.resolve().as_uri() + "?mode=ro&immutable=1",
                uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            #: An empty file passes the check too, and has nothing in it.
            if "attempts" in _confirma(conn) and [tuple(linha) for linha in \
                    conn.execute("PRAGMA integrity_check")] == [("ok",)]:
                return copia
    return None


def _restos(path: Path) -> list[Path]:
    nome = re.compile(re.escape(path.name) + r"\.copy-\w{8}(-journal)?")
    return [f for f in path.parent.iterdir() if nome.fullmatch(f.name)]


def nomes(path: Path, o_que: str) -> Iterator[Path]:
    """`progress.db.<o_que>-<now>`, and then the same with `-2`, `-3`..."""
    base = f"{path.name}.{o_que}-{time.strftime('%Y%m%d-%H%M%S')}"
    yield path.with_name(base)
    for n in itertools.count(2):
        yield path.with_name(f"{base}-{n}")


def copias(path: Path) -> list[Path]:
    """The copies made before migrating, from the oldest to the newest."""
    nome = re.compile(re.escape(path.name) + r"\.v\d+-(\d{8}-\d{6})(-\d+)?")
    achadas = [(m[1], -int(m[2] or -1), f) for f in path.parent.iterdir()
               if (m := nome.fullmatch(f.name)) and f.is_file()]
    return [f for *_, f in sorted(achadas)]
