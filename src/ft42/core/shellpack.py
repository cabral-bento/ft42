"""Loading the shell exercises from TOML.

A content error has to blow up here, with the exercise id in the message, and
never while someone is trying to solve it.
"""

from __future__ import annotations

from .idioma import L

from pathlib import Path

from . import ordem, packsnative
from .curriculum import Item, Level
from .shellex import Case, ShellExercise
from .toml import tomllib

DEFAULT_SHELL_PACK = Path(__file__).resolve().parents[1] / "packs" / "shell"


#: Only in a file that says `format = "shell-2"`.
NOVOS = ("precisa", "filename", "starter")


class ShellPackError(ValueError):
    """An exercise-definition error, not a user error."""


def _text(entry: dict, key: str, where: str, required: bool = True) -> str:
    value = entry.get(key, "")
    if not isinstance(value, str):
        raise ShellPackError(L(f"{where}: '{key}' tem de ser texto",
            f"{where}: '{key}' must be text"))
    if required and not value.strip():
        raise ShellPackError(L(f"{where}: falta '{key}'",
            f"{where}: '{key}' is missing"))
    return value


def _tuple(entry: dict, key: str, where: str, default: tuple = ()) -> tuple[str, ...]:
    value = entry.get(key)
    if value is None:
        return default
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise ShellPackError(L(f"{where}: '{key}' tem de ser uma lista de texto",
            f"{where}: '{key}' must be a list of text"))
    return tuple(value)


def _case(entry: dict, where: str, index: int) -> Case:
    place = L(f"{where}, caso #{index}",
        f"{where}, case #{index}")
    try:
        return Case(
            setup=_text(entry, "setup", place, required=False),
            args=_tuple(entry, "args", place),
            stdin=_text(entry, "stdin", place, required=False),
            compare=_tuple(entry, "compare", place, ("stdout", "status")),
            name=_text(entry, "name", place, required=False),
            timeout=float(entry.get("timeout", 10.0)),
            verifica=_tuple(entry, "verifica", place),
            cena=_text(entry, "cena", place, required=False),
        )
    except ValueError as exc:
        raise ShellPackError(f"{place}: {exc}") from exc


def _from_native(entries: list) -> list[ShellExercise]:
    """Build the exercises from the native parser's JSON. The dataclasses
    re-validate in `__post_init__`, so a malformed payload raises and the caller
    falls back to the `tomllib` path."""
    return [
        ShellExercise(
            id=e["id"],
            title=e["title"],
            level=Level(e["level"]),
            statement=e["statement"],
            solution=e["solution"],
            explanation=e["explanation"],
            cases=tuple(
                Case(
                    setup=c["setup"],
                    args=tuple(c["args"]),
                    stdin=c["stdin"],
                    compare=tuple(c["compare"]),
                    name=c["name"],
                    timeout=float(c["timeout"]),
                    verifica=tuple(c.get("verifica", ())),
                    cena=c.get("cena", ""),
                )
                for c in e["cases"]
            ),
            teaches=tuple(e["teaches"]),
            requires=tuple(e["requires"]),
            hints=tuple(e["hints"]),
            reveal_after=int(e["reveal_after"]),
            precisa=tuple(e.get("precisa", ())),
            filename=e.get("filename", ""),
            starter=e.get("starter", ""),
        )
        for e in entries
    ]


def load_exercises(path: Path) -> list[ShellExercise]:
    kind = packsnative.formato("shell", path)
    entries = packsnative.parse(kind, path) if kind else None
    if entries is not None:
        try:
            return _from_native(entries)
        except (ValueError, KeyError, TypeError):
            pass  # fall back to the tomllib path, which reports the real error

    with open(path, "rb") as handle:
        data = tomllib.load(handle)
    try:
        packsnative.confere_o_formato("shell", data, NOVOS, ("verifica", "cena"))
    except ValueError as exc:
        raise ShellPackError(f"{path.name}: {exc}") from exc

    entries = data.get("exercise", [])
    if not isinstance(entries, list):
        raise ShellPackError(L(f"{path.name}: 'exercise' tem de ser uma lista de tabelas",
            f"{path.name}: 'exercise' must be a list of tables"))

    exercises: list[ShellExercise] = []
    for position, entry in enumerate(entries, start=1):
        where = L(f"{path.name}, exercício #{position}",
            f"{path.name}, exercise #{position}")
        identifier = entry.get("id")
        if not isinstance(identifier, str) or not identifier:
            raise ShellPackError(L(f"{where}: falta o 'id'",
                f"{where}: 'id' is missing"))
        where = L(f"{path.name}, exercício '{identifier}'",
            f"{path.name}, exercise '{identifier}'")

        raw_level = entry.get("level")
        if isinstance(raw_level, bool) or not isinstance(raw_level, int):
            raise ShellPackError(L(f"{where}: 'level' tem de ser um inteiro 0..5",
                f"{where}: 'level' must be an integer 0..5"))
        try:
            level = Level(raw_level)
        except ValueError as exc:
            raise ShellPackError(L(f"{where}: nível {raw_level} não existe",
                f"{where}: level {raw_level} does not exist")) from exc

        raw_cases = entry.get("case", [])
        if not isinstance(raw_cases, list) or not raw_cases:
            raise ShellPackError(L(f"{where}: precisa de pelo menos um [[exercise.case]]",
                f"{where}: needs at least one [[exercise.case]]"))

        try:
            exercises.append(
                ShellExercise(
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
                    filename=_text(entry, "filename", where, required=False),
                    starter=_text(entry, "starter", where, required=False),
                )
            )
        except ValueError as exc:
            raise ShellPackError(f"{where}: {exc}") from exc
    return exercises


def load_shell_pack(root: Path | None = None) -> list[ShellExercise]:
    """All the shell exercises, in the order of study.

    The files are thematic (`01-navegacao.toml`, ...) to be editable; the order
    is the one of `packs/ordem/shell.toml`.
    """
    directory = Path(root) if root else DEFAULT_SHELL_PACK
    if not directory.is_dir():
        raise ShellPackError(L(f"não encontrei a pasta {directory}",
            f"I did not find the folder {directory}"))

    exercises: list[ShellExercise] = []
    seen: set[str] = set()
    for toml_file in sorted(directory.glob("*.toml")):
        for exercise in load_exercises(toml_file):
            if exercise.id in seen:
                raise ShellPackError(L(f"exercício duplicado: {exercise.id}",
                    f"duplicate exercise: {exercise.id}"))
            seen.add(exercise.id)
            exercises.append(exercise)
    return ordem.arruma(exercises, directory.parent, "shell")


def as_items(exercises: list[ShellExercise]) -> list[Item]:
    """Converts to curriculum items, so they enter the progression ladder."""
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
