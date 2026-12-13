"""Carregamento do conteúdo a partir de ficheiros TOML.

O conteúdo é dados, nunca código. Isso é o que permite acrescentar um exercício,
um conceito ou uma tradução sem tocar no motor — e é o que faltava nas duas
ferramentas de origem, onde as listas de exercícios estavam escritas à mão dentro
dos scripts (o `level_base.sh` do examshell tinha os arrays duplicados a par dos
diretórios que já existiam em disco).

TOML porque `tomllib` vem na biblioteca padrão desde o Python 3.11 e porque é
editável por quem escreve conteúdo sem ser programador.
"""

from __future__ import annotations

from .idioma import L

import tomllib
from pathlib import Path

from .curriculum import Concept, Curriculum, CurriculumError, Item, Level

DEFAULT_PACKS = Path(__file__).resolve().parents[3] / "packs"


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


def load_concepts(path: Path) -> list[Concept]:
    """Lê os conceitos de um TOML, com erros que dizem onde está o problema."""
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


def load_items(path: Path) -> list[Item]:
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
    """Monta o currículo completo a partir de `packs/`.

    `curriculum.toml` traz os conceitos; qualquer `*/items.toml` traz itens, para
    que cada pack (exames, shell, make, projetos) possa ser acrescentado sozinho.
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
