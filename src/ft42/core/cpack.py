"""Loading the C (exam) exercises."""

from __future__ import annotations

from .idioma import L

from pathlib import Path

from . import etiquetas, ordem, packsnative
from .cex import CAsked, CCase, CExercise
from .curriculum import Item, Level
from .toml import tomllib

DEFAULT_C_PACK = Path(__file__).resolve().parents[1] / "packs" / "exames"


#: What came with the `c-2` format, in the exercise and in its cases.
NOVOS = ("hidden_main", "asked", "hidden_helpers", "norm")
NOVOS_NO_CASO = ("hidden", "files", "without", "creates",
                 "permissions", "buffer_size")


class CPackError(ValueError):
    pass


def _text(entry: dict, key: str, where: str, required: bool = True) -> str:
    value = entry.get(key, "")
    if not isinstance(value, str):
        raise CPackError(L(f"{where}: '{key}' tem de ser texto",
            f"{where}: '{key}' must be text"))
    if required and not value.strip():
        raise CPackError(L(f"{where}: falta '{key}'",
            f"{where}: '{key}' is missing"))
    return value


def _tuple(entry: dict, key: str, where: str, default: tuple = ()) -> tuple[str, ...]:
    value = entry.get(key)
    if value is None:
        return default
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise CPackError(L(f"{where}: '{key}' tem de ser uma lista de texto",
            f"{where}: '{key}' must be a list of text"))
    return tuple(value)


def _bool(entry: dict, key: str, where: str) -> bool:
    value = entry.get(key, False)
    if not isinstance(value, bool):
        raise CPackError(L(f"{where}: '{key}' tem de ser true ou false",
            f"{where}: '{key}' must be true or false",
            f"{where} : '{key}' doit être true ou false"))
    return value


def _files(case: dict, where: str) -> dict[str, str]:
    value = case.get("files", {})
    if not isinstance(value, dict) \
            or not all(isinstance(x, str) for x in value.values()):
        raise CPackError(L(f"{where}: 'files' tem de ser uma tabela de texto",
            f"{where}: 'files' must be a table of text",
            f"{where} : 'files' doit être une table de texte"))
    return dict(value)


def _buffer_size(case: dict, where: str) -> int:
    if "buffer_size" not in case:
        return 0
    value = case["buffer_size"]
    #: The limit is the native parser's integer.
    if isinstance(value, bool) or not isinstance(value, int) \
            or not 0 < value < 2 ** 63:
        raise CPackError(L(
            f"{where}: 'buffer_size' tem de ser um inteiro maior do que 0",
            f"{where}: 'buffer_size' must be an integer greater than 0",
            f"{where} : 'buffer_size' doit être un entier plus grand que 0"))
    return value


def _case(c: dict, where: str) -> CCase:
    return CCase(
        args=_tuple(c, "args", where),
        stdin=_text(c, "stdin", where, required=False),
        compare=_tuple(c, "compare", where, ("stdout", "status")),
        name=_text(c, "name", where, required=False),
        timeout=float(c.get("timeout", 10.0)),
        hidden=_bool(c, "hidden", where),
        files=_files(c, where),
        without=_tuple(c, "without", where),
        creates=_tuple(c, "creates", where),
        permissions=_bool(c, "permissions", where),
        buffer_size=_buffer_size(c, where),
    )


def _asked(entry: dict, where: str) -> tuple[CAsked, ...]:
    value = entry.get("asked", [])
    if not isinstance(value, list) \
            or not all(isinstance(x, dict) for x in value):
        raise CPackError(L(f"{where}: 'asked' tem de ser uma lista de tabelas",
            f"{where}: 'asked' must be a list of tables",
            f"{where} : 'asked' doit être une liste de tables"))
    return tuple(CAsked(name=_text(a, "name", where),
                        solution=_text(a, "solution", where),
                        starter=_text(a, "starter", where, required=False))
                 for a in value)


def _from_native(entries: list) -> list[CExercise]:
    """Build the C exercises from the native parser's JSON. The dataclasses
    re-validate (the `.c` filename, `given` defaulting), so a malformed payload
    raises and the caller falls back to the `tomllib` path."""
    return [
        CExercise(
            id=e["id"],
            title=e["title"],
            level=Level(e["level"]),
            statement=e["statement"],
            solution=e["solution"],
            filename=e["filename"],
            given=dict(e["given"]),
            explanation=e["explanation"],
            starter=e["starter"],
            undefined_fails=bool(e["undefined_fails"]),
            leaks_fail=bool(e["leaks_fail"]),
            cases=tuple(
                CCase(
                    args=tuple(c["args"]),
                    stdin=c["stdin"],
                    compare=tuple(c["compare"]),
                    name=c["name"],
                    timeout=float(c["timeout"]),
                    hidden=c.get("hidden", False),
                    files=dict(c.get("files", {})),
                    without=tuple(c.get("without", ())),
                    creates=tuple(c.get("creates", ())),
                    permissions=c.get("permissions", False),
                    buffer_size=int(c.get("buffer_size", 0)),
                )
                for c in e["cases"]
            ),
            teaches=tuple(e["teaches"]),
            requires=tuple(e["requires"]),
            hints=tuple(e["hints"]),
            allowed=None if e["allowed"] is None else tuple(e["allowed"]),
            reveal_after=int(e["reveal_after"]),
            hidden_main=e.get("hidden_main", ""),
            asked=tuple(CAsked(a["name"], a["solution"], a["starter"])
                        for a in e.get("asked", ())),
            hidden_helpers=e.get("hidden_helpers", False),
            norm=e.get("norm", False),
        )
        for e in entries
    ]


def load_exercises(path: Path) -> list[CExercise]:
    kind = packsnative.formato("c", path)
    entries = packsnative.parse(kind, path) if kind else None
    if entries is not None:
        try:
            return _from_native(entries)
        except (ValueError, KeyError, TypeError):
            pass  # fall back to the tomllib path, which reports the real error

    with open(path, "rb") as handle:
        data = tomllib.load(handle)
    try:
        packsnative.confere_o_formato("c", data, NOVOS, NOVOS_NO_CASO)
    except ValueError as exc:
        raise CPackError(f"{path.name}: {exc}") from exc

    entries = data.get("exercise", [])
    if not isinstance(entries, list):
        raise CPackError(L(f"{path.name}: 'exercise' tem de ser uma lista",
            f"{path.name}: 'exercise' must be a list"))

    exercises: list[CExercise] = []
    for position, entry in enumerate(entries, start=1):
        where = L(f"{path.name}, exercício #{position}",
            f"{path.name}, exercise #{position}")
        identifier = entry.get("id")
        if not isinstance(identifier, str) or not identifier:
            raise CPackError(L(f"{where}: falta o 'id'",
                f"{where}: 'id' is missing"))
        where = L(f"{path.name}, exercício '{identifier}'",
            f"{path.name}, exercise '{identifier}'")

        raw_level = entry.get("level")
        if isinstance(raw_level, bool) or not isinstance(raw_level, int):
            raise CPackError(L(f"{where}: 'level' tem de ser um inteiro 0..5",
                f"{where}: 'level' must be an integer 0..5"))
        try:
            level = Level(raw_level)
        except ValueError as exc:
            raise CPackError(L(f"{where}: nível {raw_level} não existe",
                f"{where}: level {raw_level} does not exist")) from exc

        raw_cases = entry.get("case", [])
        if not isinstance(raw_cases, list) or not raw_cases:
            raise CPackError(L(f"{where}: precisa de pelo menos um caso",
                f"{where}: needs at least one case"))

        given = entry.get("given", {})
        if not isinstance(given, dict):
            raise CPackError(L(f"{where}: 'given' tem de ser uma tabela",
                f"{where}: 'given' must be a table"))

        try:
            exercises.append(CExercise(
                id=identifier,
                title=_text(entry, "title", where),
                level=level,
                statement=_text(entry, "statement", where),
                solution=_text(entry, "solution", where),
                filename=_text(entry, "filename", where),
                given=dict(given),
                explanation=_text(entry, "explanation", where, required=False),
                starter=_text(entry, "starter", where, required=False),
                undefined_fails=bool(entry.get("undefined_fails", False)),
                leaks_fail=bool(entry.get("leaks_fail", False)),
                cases=tuple(_case(c, where) for c in raw_cases),
                teaches=_tuple(entry, "teaches", where),
                requires=_tuple(entry, "requires", where),
                hints=_tuple(entry, "hints", where),
                allowed=(
                    _tuple(entry, "allowed", where)
                    if "allowed" in entry else None
                ),
                reveal_after=int(entry.get("reveal_after", 3)),
                hidden_main=_text(entry, "hidden_main", where, required=False),
                asked=_asked(entry, where),
                hidden_helpers=_bool(entry, "hidden_helpers", where),
                norm=_bool(entry, "norm", where),
            ))
        except ValueError as exc:
            raise CPackError(f"{where}: {exc}") from exc
    return exercises


def load_c_pack(root: Path | None = None) -> list[CExercise]:
    directory = Path(root) if root else DEFAULT_C_PACK
    if not directory.is_dir():
        return []

    exercises: list[CExercise] = []
    seen: set[str] = set()
    for toml_file in sorted(directory.glob("*.toml")):
        for exercise in load_exercises(toml_file):
            if exercise.id in seen:
                raise CPackError(L(f"exercício duplicado: {exercise.id}",
                    f"duplicate exercise: {exercise.id}"))
            seen.add(exercise.id)
            exercises.append(exercise)
    exercises = etiquetas.ensinam(exercises, directory.parent)
    return ordem.arruma(exercises, directory.parent, "exame")


def as_items(exercises: list[CExercise]) -> list[Item]:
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
