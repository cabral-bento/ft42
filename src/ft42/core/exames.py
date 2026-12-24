"""The exercises of the exam track: the C ones, and the Python ones.

The Python ones are in `packs/exames-py/`, one file per rank, in the format of
`packs/python/`. Their id says the rank and the level, as in C:
`exame-py/031-nome` is of level 1 of rank 03, and asks for `nome.py`.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import cpack, ordem, pyex, ranks
from .content import DEFAULT_PACKS
from .curriculum import Item
from .idioma import L

PASTA_PY = DEFAULT_PACKS / "exames-py"

_ID = re.compile(rf"{ranks.PY}/(0[0-9])([1-9])-([a-z_][a-z0-9_]*)")


def load_exames_py(pasta: Path | None = None) -> list[pyex.PyExercise]:
    """The Python ones. None at all while nobody has written them."""
    pasta = PASTA_PY if pasta is None else pasta
    achados: dict[str, pyex.PyExercise] = {}
    for ficheiro in sorted(pasta.glob("*.toml")):
        for exercicio in pyex.load_exercises(ficheiro):
            if exercicio.id in achados:
                raise pyex.PyPackError(L(
                    f"id repetido: {exercicio.id}",
                    f"repeated id: {exercicio.id}"))
            _confere(exercicio)
            achados[exercicio.id] = exercicio
    return list(achados.values())


def _confere(exercicio) -> None:
    """The screens cut the id, and name the answer's folder after the file."""
    forma = _ID.fullmatch(exercicio.id)
    rank = ranks.do(forma[1]) if forma else None
    if rank is None or rank.lingua != "python":
        raise pyex.PyPackError(L(
            f"{exercicio.id}: o id tem de ser exame-py/<rank><nível>-<nome>, "
            "de um rank em Python",
            f"{exercicio.id}: the id must be exame-py/<rank><level>-<name>, "
            "of a Python rank"))
    if exercicio.filename != f"{forma[3]}.py":
        raise pyex.PyPackError(L(
            f"{exercicio.id}: o 'filename' tem de ser {forma[3]}.py",
            f"{exercicio.id}: the 'filename' must be {forma[3]}.py"))
    if not exercicio.signature.strip():
        raise pyex.PyPackError(L(
            f"{exercicio.id}: falta 'signature': o exame pede uma função",
            f"{exercicio.id}: 'signature' is missing: the exam asks for a "
            "function"))


def load_exames() -> list:
    return [*cpack.load_c_pack(),
            *ordem.arruma(load_exames_py(), DEFAULT_PACKS, "exame")]


def as_items(exercicios: list) -> list[Item]:
    """In the order they were given."""
    return [item for e in exercicios for item in (
        pyex if ranks.em_python(e.id) else cpack).as_items([e])]
