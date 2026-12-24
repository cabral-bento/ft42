"""Loading the Makefile exercises."""

from __future__ import annotations

from .idioma import L

from pathlib import Path

from . import ordem, packsnative
from .curriculum import Item, Level
from .makeex import MakeCase, MakeExercise
from .toml import tomllib

DEFAULT_MAKE_PACK = Path(__file__).resolve().parents[1] / "packs" / "make"


#: Only in a file that says `format = "make-2"`.
NOVOS = ("precisa", "starter")


class MakePackError(ValueError):
    pass


def _text(entry: dict, key: str, where: str, required: bool = True) -> str:
    value = entry.get(key, "")
    if not isinstance(value, str):
        raise MakePackError(L(f"{where}: '{key}' tem de ser texto",
            f"{where}: '{key}' must be text"))
    if required and not value.strip():
        raise MakePackError(L(f"{where}: falta '{key}'",
            f"{where}: '{key}' is missing"))
    return value


def _tuple(entry: dict, key: str, where: str, default: tuple = ()) -> tuple[str, ...]:
    value = entry.get(key)
    if value is None:
        return default
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise MakePackError(L(f"{where}: '{key}' tem de ser uma lista de texto",
            f"{where}: '{key}' must be a list of text"))
    return tuple(value)


def _case(entry: dict, where: str, index: int) -> MakeCase:
    place = L(f"{where}, caso #{index}",
        f"{where}, case #{index}")
    try:
        if "verifica" in entry or "cena" in entry:
            raise ValueError(L("num Makefile, o que corre depois são os `steps`",
                               "in a Makefile, what runs after it are the "
                               "`steps`",
                               "dans un Makefile, ce sont les `steps` qui "
                               "tournent après"))
        return MakeCase(
            setup=_text(entry, "setup", place, required=False),
            steps=_tuple(entry, "steps", place, ("make",)),
            compare=_tuple(entry, "compare", place, ("effect", "status")),
            name=_text(entry, "name", place, required=False),
            timeout=float(entry.get("timeout", 30.0)),
        )
    except ValueError as exc:
        raise MakePackError(f"{place}: {exc}") from exc


def _from_native(entries: list) -> list[MakeExercise]:
    """Build the Makefile exercises from the native parser's JSON; the
    dataclasses re-validate, so a malformed payload falls back."""
    return [
        MakeExercise(
            id=e["id"],
            title=e["title"],
            level=Level(e["level"]),
            statement=e["statement"],
            solution=e["solution"],
            explanation=e["explanation"],
            cases=tuple(
                MakeCase(
                    setup=c["setup"],
                    steps=tuple(c["steps"]),
                    compare=tuple(c["compare"]),
                    name=c["name"],
                    timeout=float(c["timeout"]),
                )
                for c in e["cases"]
            ),
            teaches=tuple(e["teaches"]),
            requires=tuple(e["requires"]),
            hints=tuple(e["hints"]),
            reveal_after=int(e["reveal_after"]),
            precisa=tuple(e.get("precisa", ())),
            starter=e.get("starter", ""),
        )
        for e in entries
    ]


def load_exercises(path: Path) -> list[MakeExercise]:
    kind = packsnative.formato("make", path)
    entries = packsnative.parse(kind, path) if kind else None
    if entries is not None:
        try:
            return _from_native(entries)
        except (ValueError, KeyError, TypeError):
            pass  # fall back to the tomllib path, which reports the real error

    with open(path, "rb") as handle:
        data = tomllib.load(handle)
    try:
        packsnative.confere_o_formato("make", data, NOVOS, ())
    except ValueError as exc:
        raise MakePackError(f"{path.name}: {exc}") from exc

    entries = data.get("exercise", [])
    if not isinstance(entries, list):
        raise MakePackError(L(f"{path.name}: 'exercise' tem de ser uma lista de tabelas",
            f"{path.name}: 'exercise' must be a list of tables"))

    exercises: list[MakeExercise] = []
    for position, entry in enumerate(entries, start=1):
        where = L(f"{path.name}, exercício #{position}",
            f"{path.name}, exercise #{position}")
        identifier = entry.get("id")
        if not isinstance(identifier, str) or not identifier:
            raise MakePackError(L(f"{where}: falta o 'id'",
                f"{where}: 'id' is missing"))
        where = L(f"{path.name}, exercício '{identifier}'",
            f"{path.name}, exercise '{identifier}'")

        raw_level = entry.get("level")
        if isinstance(raw_level, bool) or not isinstance(raw_level, int):
            raise MakePackError(L(f"{where}: 'level' tem de ser um inteiro 0..5",
                f"{where}: 'level' must be an integer 0..5"))
        try:
            level = Level(raw_level)
        except ValueError as exc:
            raise MakePackError(L(f"{where}: nível {raw_level} não existe",
                f"{where}: level {raw_level} does not exist")) from exc

        raw_cases = entry.get("case", [])
        if not isinstance(raw_cases, list) or not raw_cases:
            raise MakePackError(L(f"{where}: precisa de pelo menos um [[exercise.case]]",
                f"{where}: needs at least one [[exercise.case]]"))

        try:
            exercises.append(MakeExercise(
                id=identifier,
                title=_text(entry, "title", where),
                level=level,
                statement=_text(entry, "statement", where),
                solution=_text(entry, "solution", where),
                explanation=_text(entry, "explanation", where, required=False),
                cases=tuple(
                    _case(c, where, i) for i, c in enumerate(raw_cases, start=1)
                ),
                teaches=_tuple(entry, "teaches", where),
                requires=_tuple(entry, "requires", where),
                hints=_tuple(entry, "hints", where),
                reveal_after=int(entry.get("reveal_after", 3)),
                precisa=_tuple(entry, "precisa", where),
                starter=_text(entry, "starter", where, required=False),
            ))
        except ValueError as exc:
            raise MakePackError(f"{where}: {exc}") from exc
    return exercises


def load_make_pack(root: Path | None = None) -> list[MakeExercise]:
    directory = Path(root) if root else DEFAULT_MAKE_PACK
    if not directory.is_dir():
        return []

    exercises: list[MakeExercise] = []
    seen: set[str] = set()
    for toml_file in sorted(directory.glob("*.toml")):
        for exercise in load_exercises(toml_file):
            if exercise.id in seen:
                raise MakePackError(L(f"exercício duplicado: {exercise.id}",
                    f"duplicate exercise: {exercise.id}"))
            seen.add(exercise.id)
            exercises.append(exercise)
    return ordem.arruma(exercises, directory.parent, "make")


def as_items(exercises: list[MakeExercise]) -> list[Item]:
    return [
        Item(
            id=exercise.id,
            title=exercise.title,
            level=Level(exercise.level),
            teaches=exercise.teaches,
            requires=exercise.requires,
            kind="exercise",
            reveal_after=exercise.reveal_after,
        )
        for exercise in exercises
    ]
