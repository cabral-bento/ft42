"""Carregamento dos exercícios de shell a partir de TOML.

Um erro no conteúdo tem de estourar aqui, com o id do exercício na mensagem, e
nunca quando alguém o está a tentar resolver.
"""

from __future__ import annotations

from .idioma import L

import tomllib
from pathlib import Path

from .curriculum import Item, Level
from .shellex import Case, ShellExercise

DEFAULT_SHELL_PACK = Path(__file__).resolve().parents[3] / "packs" / "shell"


class ShellPackError(ValueError):
    """Erro de definição de um exercício, não do utilizador."""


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
        )
    except ValueError as exc:
        raise ShellPackError(f"{place}: {exc}") from exc


def load_exercises(path: Path) -> list[ShellExercise]:
    with open(path, "rb") as handle:
        data = tomllib.load(handle)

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
                )
            )
        except ValueError as exc:
            raise ShellPackError(f"{where}: {exc}") from exc
    return exercises


def load_shell_pack(root: Path | None = None) -> list[ShellExercise]:
    """Todos os exercícios de shell, ordenados pelo id.

    Os ficheiros são temáticos (`01-navegacao.toml`, ...) para serem editáveis, mas
    os ids dão a ordem real de estudo.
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
    return sorted(exercises, key=lambda e: e.id)


def as_items(exercises: list[ShellExercise]) -> list[Item]:
    """Converte para itens do currículo, para entrarem na escada de progressão."""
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
