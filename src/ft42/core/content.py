"""Loading the content from TOML files.

The content is data, never code. That is what lets you add an exercise, a
concept or a translation without touching the engine — and it is what was
missing in the two source tools, where the exercise lists were written by hand
inside the scripts (examshell's `level_base.sh` had the arrays duplicated
alongside the directories that already existed on disk).

TOML because Python reads it with nothing to install (`toml.py` says how, on
Python 3.10) and because it is editable by whoever writes content without being
a programmer.
"""

from __future__ import annotations

from .idioma import L

from pathlib import Path

from . import packsnative
from .curriculum import Concept, Curriculum, CurriculumError, Item, Level
from .toml import tomllib

DEFAULT_PACKS = Path(__file__).resolve().parents[1] / "packs"


def _level(raw: object, where: str) -> Level:
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise CurriculumError(L(f"{where}: 'level' tem de ser um inteiro 0..5, não {raw!r}",
            f"{where}: 'level' must be an integer 0..5, not {raw!r}"))
    try:
        return Level(raw)
    except ValueError as exc:
        raise CurriculumError(L(f"{where}: nível {raw} não existe (use 0..5)",
            f"{where}: level {raw} does not exist (use 0..5)")) from exc


def _strings(raw: object, where: str, field: str) -> tuple[str, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
        raise CurriculumError(L(f"{where}: '{field}' tem de ser uma lista de texto",
            f"{where}: '{field}' must be a list of text"))
    return tuple(raw)


def _concepts_from_native(entries: list) -> list[Concept]:
    return [
        Concept(
            id=e["id"],
            name=e["name"],
            level=Level(e["level"]),
            requires=tuple(e["requires"]),
            pages=tuple(e["pages"]),
        )
        for e in entries
    ]


def load_concepts(path: Path) -> list[Concept]:
    """Reads the concepts from a TOML, with errors that say where the problem is."""
    entries = packsnative.parse("concepts", path)
    if entries is not None:
        try:
            return _concepts_from_native(entries)
        except (ValueError, KeyError, TypeError):
            pass  # fall back to the tomllib path, which reports the real error

    with open(path, "rb") as handle:
        data = tomllib.load(handle)

    entries = data.get("concept", [])
    if not isinstance(entries, list):
        raise CurriculumError(L(f"{path.name}: 'concept' tem de ser uma lista de tabelas",
            f"{path.name}: 'concept' must be a list of tables"))

    concepts: list[Concept] = []
    for index, entry in enumerate(entries, start=1):
        where = f"{path.name}, conceito #{index}"
        cid = entry.get("id")
        if not isinstance(cid, str) or not cid:
            raise CurriculumError(L(f"{where}: falta o 'id'",
                f"{where}: 'id' is missing"))
        where = f"{path.name}, conceito '{cid}'"
        name = entry.get("name")
        if not isinstance(name, str) or not name:
            raise CurriculumError(L(f"{where}: falta o 'name'",
                f"{where}: 'name' is missing"))
        concepts.append(
            Concept(
                id=cid,
                name=name,
                level=_level(entry.get("level"), where),
                requires=_strings(entry.get("requires"), where, "requires"),
                pages=_strings(entry.get("pages"), where, "pages"),
            )
        )
    return concepts


def _items_from_native(entries: list) -> list[Item]:
    return [
        Item(
            id=e["id"],
            title=e["title"],
            level=Level(e["level"]),
            teaches=tuple(e["teaches"]),
            requires=tuple(e["requires"]),
            kind=e["kind"],
            reveal_after=e["reveal_after"],
        )
        for e in entries
    ]


def load_items(path: Path) -> list[Item]:
    entries = packsnative.parse("items", path)
    if entries is not None:
        try:
            return _items_from_native(entries)
        except (ValueError, KeyError, TypeError):
            pass  # fall back to the tomllib path, which reports the real error

    with open(path, "rb") as handle:
        data = tomllib.load(handle)

    entries = data.get("item", [])
    if not isinstance(entries, list):
        raise CurriculumError(L(f"{path.name}: 'item' tem de ser uma lista de tabelas",
            f"{path.name}: 'item' must be a list of tables"))

    items: list[Item] = []
    for index, entry in enumerate(entries, start=1):
        where = f"{path.name}, item #{index}"
        iid = entry.get("id")
        if not isinstance(iid, str) or not iid:
            raise CurriculumError(L(f"{where}: falta o 'id'",
                f"{where}: 'id' is missing"))
        where = f"{path.name}, item '{iid}'"
        title = entry.get("title")
        if not isinstance(title, str) or not title:
            raise CurriculumError(L(f"{where}: falta o 'title'",
                f"{where}: 'title' is missing"))

        reveal = entry.get("reveal_after", 3)
        if isinstance(reveal, bool) or not isinstance(reveal, int):
            raise CurriculumError(L(f"{where}: 'reveal_after' tem de ser um inteiro",
                f"{where}: 'reveal_after' must be an integer"))

        items.append(
            Item(
                id=iid,
                title=title,
                level=_level(entry.get("level"), where),
                teaches=_strings(entry.get("teaches"), where, "teaches"),
                requires=_strings(entry.get("requires"), where, "requires"),
                kind=entry.get("kind", "exercise"),
                reveal_after=reveal,
            )
        )
    return items


def load_curriculum(packs: Path | None = None) -> Curriculum:
    """Assembles the full curriculum from `packs/`.

    `curriculum.toml` brings the concepts; any `*/items.toml` brings items, so
    that each pack (exams, shell, make, projects) can be added on its own.
    """
    root = Path(packs) if packs else DEFAULT_PACKS
    concepts_file = root / "curriculum.toml"
    if not concepts_file.exists():
        raise CurriculumError(L(f"não encontrei {concepts_file}",
            f"I did not find {concepts_file}"))

    concepts = load_concepts(concepts_file)
    items: list[Item] = []
    for items_file in sorted(root.glob("*/items.toml")):
        items.extend(load_items(items_file))

    return Curriculum.build(concepts, items)
