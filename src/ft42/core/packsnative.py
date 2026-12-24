"""Optional native pack parser (`ft42-packs`).

The compiled parser reads an exercise TOML and prints the parsed entries as
JSON. When it is present it replaces the `tomllib` read **and** the field
mapping/validation of the Python loaders; when it is absent, or on any sign it
could not run, `parse` returns None and the caller uses its own `tomllib` path,
which behaves identically. The binary is optional, like `ft42-jail`.

Resolution order mirrors `runner._helper`: `FT42_PACKS` (an explicit path), a
copy bundled at `ft42/bin/ft42-packs` (`.exe` on Windows), then the PATH.
`FT42_NO_PACKS=1` forces
the Python path.

The subprocess runs **without** a timeout, on purpose. A timeout makes
`subprocess` wait in a busy loop that calls `time.sleep`, and `rendu watch`
replaces `time.sleep` to drive its own loop; the two then fight over it. The
`tomllib` fallback has no timeout either, and the binary only reads a file or
directory and exits, so it cannot hang the way a server would.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .idioma import L

# The compiled parser is ft42-packs on Unix, ft42-packs.exe on Windows.
_EXE = ".exe" if sys.platform == "win32" else ""


def binary() -> Path | None:
    if os.environ.get("FT42_NO_PACKS"):
        return None
    override = os.environ.get("FT42_PACKS")
    if override:
        p = Path(override)
        return p if p.is_file() and os.access(p, os.X_OK) else None
    bundled = Path(__file__).resolve().parents[1] / "bin" / f"ft42-packs{_EXE}"
    if bundled.is_file() and os.access(bundled, os.X_OK):
        return bundled
    found = shutil.which(f"ft42-packs{_EXE}")
    return Path(found) if found else None


def formato(base: str, path: Path) -> str | None:
    """The format an exercise file is in: `base`, or what its first lines say.

    A file with fields that came later says `format = "shell-2"` before its
    first table. A parser copies only the fields it knows, and one from before
    them would drop them in silence; asked for a format it never heard of, it
    refuses, and the file is read in Python. That is why the name is asked for,
    and not the file handed over. `None`: it says something this cannot read,
    and no parser is to be trusted with it.
    """
    try:
        with open(path, encoding="utf-8", errors="replace") as lines:
            for line in lines:
                if line.lstrip().startswith("["):
                    break
                if re.match(r"""\s*["']?format["']?\s*=""", line):
                    said = re.fullmatch(r'''format = "([\w-]+)"\s*''', line)
                    return said[1] if said else None
    except OSError:
        return None
    return base


def confere_o_formato(base: str, data: dict, novos: tuple[str, ...],
                      novos_no_caso: tuple[str, ...]) -> None:
    """The Python reading: `ValueError` if the format is not one of the two, or
    a field of the second is used without saying so."""
    dito = data.get("format", base)
    if dito not in (base, f"{base}-2"):
        raise ValueError(L(f"não conheço o formato {dito!r}",
                           f"I do not know the format {dito!r}",
                           f"je ne connais pas le format {dito!r}"))
    if dito != base:
        return
    exercicios = [e for e in data.get("exercise") or [] if isinstance(e, dict)]
    casos = [c for e in exercicios for c in e.get("case") or []
             if isinstance(c, dict)]
    usados = [k for k in novos if any(k in e for e in exercicios)] \
        + [k for k in novos_no_caso if any(k in c for c in casos)]
    if usados:
        nomes = ", ".join(f"'{k}'" for k in usados)
        raise ValueError(L(
            f"{nomes}: falta `format = \"{base}-2\"` na primeira linha",
            f"{nomes}: `format = \"{base}-2\"` is missing on the first line",
            f"{nomes} : il manque `format = \"{base}-2\"` à la première ligne"))


def parse(kind: str, path: Path) -> list | None:
    """The parsed entries as a list of plain dicts, or None to fall back.

    None means "use the Python path": the binary is absent, could not run, or
    rejected the file (so the Python loader will re-read it and raise the exact
    author-facing error). It never raises.
    """
    exe = binary()
    if exe is None:
        return None
    try:
        proc = subprocess.run(
            [str(exe), kind, str(path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    try:
        data = json.loads(proc.stdout.decode("utf-8", "replace") or "null")
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, list) else None


def parse_library(text: str, concept: str, lang: str) -> dict | None:
    """A library page as a dict (title, body, sections), or None to fall back.

    The page text goes in on stdin; concept and lang are arguments. Never raises.
    """
    exe = binary()
    if exe is None:
        return None
    try:
        proc = subprocess.run(
            [str(exe), "library", concept, lang],
            input=text.encode("utf-8", "replace"),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    try:
        data = json.loads(proc.stdout.decode("utf-8", "replace") or "null")
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def parse_i18n(directory) -> dict | None:
    """A language's exercise translations, by id, or None to fall back.

    `directory` is the language folder (e.g. packs/i18n/en). Never raises; a
    folder that does not exist comes back as an empty dict, as in Python.
    """
    exe = binary()
    if exe is None:
        return None
    try:
        proc = subprocess.run(
            [str(exe), "i18n", str(directory)],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    try:
        data = json.loads(proc.stdout.decode("utf-8", "replace") or "null")
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def validate_curriculum(payload: dict) -> dict | None:
    """Validate a concept/item graph and get the concept order, or None.

    `payload` is {"concepts": [...], "items": [...]} with id/level/requires (and
    teaches for items). None means "use the Python path": binary absent, could
    not run, or it rejected the graph (so the Python validator re-runs and raises
    the exact author-facing error). Never raises.
    """
    exe = binary()
    if exe is None:
        return None
    try:
        proc = subprocess.run(
            [str(exe), "curriculum"],
            input=json.dumps(payload).encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    try:
        data = json.loads(proc.stdout.decode("utf-8", "replace") or "null")
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None
