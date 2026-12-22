"""The path: the Common Core by milestone and by project.

The exercises are organized by track (shell, make, C, Python) because that is
how content is written. A learner does not come in by track: they come in by
where they are — «I am at milestone 02, in Growing Code». This module bridges
that.

Each project's path **is not written by hand**: it is derived from the index
(`packs/projetos/indice.toml`, which says which concepts the project assumes),
the ladder (which orders them) and the exercises themselves (which declare what
they teach). Adding exercises to a concept improves the path of every project
that asks for it, without touching anything. That is why deriving was chosen
over listing: a plan written by hand goes stale in the first week.
"""

from __future__ import annotations

from .idioma import L

from dataclasses import dataclass, field
from pathlib import Path

from .content import DEFAULT_PACKS
from .curriculum import Curriculum, Level
from .toml import tomllib

DEFAULT_INDICE = DEFAULT_PACKS / "projetos" / "indice.toml"

#: Which language each exercise track belongs to. It lets a Python project's
#: path propose Python exercises when there is a choice: `recursao` is taught in
#: C and in Python, and someone in py00 does not want `ft_putnbr`.
LINGUA_DO_TRILHO = {
    "shell": "shell",
    "make": "make",
    "exame": "c",
    "python": "python",
}


def lingua_de(ident: str) -> str:
    """An exercise's language, by the track it comes from."""
    return LINGUA_DO_TRILHO.get(ident.split("/")[0], "")


class PercursoError(ValueError):
    """An error in the projects index, not a user error."""


# ---------------------------------------------------------------------------
#  The projects
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Projeto:
    """A Common Core project, as the index describes it."""

    id: str
    nome: str
    versao: str
    milestone: int
    lingua: str = ""
    produz: str = ""
    contrato: bool = False
    """There is a `subject.toml` and the engine can evaluate this project."""
    conceitos: tuple[str, ...] = ()
    pasta: str = ""
    """What the subject calls the folder, when it differs from the name (`py00`)."""
    exercicios: int = 0
    """How many exercises the subject itself has, when it declares them."""
    nota: str = ""
    nota_en: str = ""
    variantes: tuple[str, ...] = ()
    """Contracts for other versions of the same subject (`code_nexus_abstract`,
    Code Nexus 1.0): evaluated with `--subject`, they are not another project."""

    @property
    def nota_lida(self) -> str:
        """The note in the active language; Portuguese is the original."""
        from .idioma import L

        return L(self.nota, self.nota_en or self.nota)

    @property
    def etiqueta(self) -> str:
        """`Growing Code (py00)` — the name as the person recognizes it."""
        if self.pasta:
            return f"{self.nome} ({self.pasta})"
        return self.nome


def load_projetos(path: Path | None = None) -> tuple[Projeto, ...]:
    """Reads the index. Validates on read: a wrong index is a content error."""
    alvo = Path(path) if path else DEFAULT_INDICE
    if not alvo.is_file():
        return ()
    try:
        dados = tomllib.loads(alvo.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as erro:
        raise PercursoError(f"{alvo.name}: {erro}") from erro

    projetos: list[Projeto] = []
    vistos: set[str] = set()
    for bruto in dados.get("projeto", []):
        ident = str(bruto.get("id", "")).strip()
        if not ident:
            raise PercursoError(L(f"{alvo.name}: um projeto sem id",
                f"{alvo.name}: a project with no id"))
        if ident in vistos:
            raise PercursoError(f"{alvo.name}: projeto duplicado: {ident}")
        vistos.add(ident)
        if "milestone" not in bruto:
            raise PercursoError(L(f"{alvo.name}: {ident} sem milestone",
                f"{alvo.name}: {ident} with no milestone"))
        projetos.append(Projeto(
            id=ident,
            nome=str(bruto.get("nome", ident)),
            versao=str(bruto.get("versao", "")),
            milestone=int(bruto["milestone"]),
            lingua=str(bruto.get("lingua", "")),
            produz=str(bruto.get("produz", "")),
            contrato=bool(bruto.get("contrato", False)),
            conceitos=tuple(bruto.get("conceitos", ())),
            pasta=str(bruto.get("pasta", "")),
            exercicios=int(bruto.get("exercicios", 0)),
            nota=str(bruto.get("nota", "")),
            nota_en=str(bruto.get("nota_en", "")),
            variantes=tuple(bruto.get("variantes", ())),
        ))
    return tuple(projetos)


def por_milestone(
    projetos: tuple[Projeto, ...] | list[Projeto],
) -> dict[int, tuple[Projeto, ...]]:
    """The projects grouped, in the order the index writes them."""
    grupos: dict[int, list[Projeto]] = {}
    for projeto in projetos:
        grupos.setdefault(projeto.milestone, []).append(projeto)
    return {m: tuple(ps) for m, ps in sorted(grupos.items())}


# ---------------------------------------------------------------------------
#  A project's path
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Etapa:
    """A project concept, with the page and the exercises that train it."""

    conceito: str
    nome: str
    nivel: Level
    pagina: bool
    """There is a library page for this concept, in the chosen language."""
    exercicios: tuple[str, ...] = ()

    @property
    def vazia(self) -> bool:
        """No page and no exercises: the concept is mapped but not covered."""
        return not self.pagina and not self.exercicios


@dataclass(frozen=True, slots=True)
class Caminho:
    """What to do before and during a project, in order."""

    projeto: Projeto
    etapas: tuple[Etapa, ...] = ()
    desconhecidos: tuple[str, ...] = field(default=())
    """Concepts the index cites and the ladder does not know."""

    @property
    def ids(self) -> tuple[str, ...]:
        """The path's exercises, **without repeats**, in the order of the steps.

        An exercise can teach two concepts of the same project — `ft_strlen`
        teaches `string` and `array` — and appear in both steps. That is right
        in each step's list and wrong in the totals: it counted twice, and the
        libft path said 276 exercises when it was 236. Caught by a test that
        recorded an exercise and saw the counter go up by two.
        """
        vistos: dict[str, None] = {}
        for etapa in self.etapas:
            for ident in etapa.exercicios:
                vistos.setdefault(ident, None)
        return tuple(vistos)

    @property
    def total_exercicios(self) -> int:
        return len(self.ids)

    @property
    def total_paginas(self) -> int:
        return sum(1 for e in self.etapas if e.pagina)

    def resolvidos(self, progress) -> int:
        """How many of the path's exercises are already solved."""
        return sum(1 for ident in self.ids if progress.stats(ident).solved)

    def proximo(self, progress) -> str | None:
        """The first unsolved exercise, in the order of the path."""
        for ident in self.ids:
            if not progress.stats(ident).solved:
                return ident
        return None


def caminho(
    projeto: Projeto,
    curriculum: Curriculum,
    tem_pagina=None,
) -> Caminho:
    """Derives a project's path.

    `tem_pagina` is a `concept -> bool` function (usually `library.has`), so the
    path knows what is explained and what is not.

    The concepts come ordered by level and, within a level, in the order the
    index wrote them: whoever writes the index is saying where to start, and the
    ladder says what depends on what.
    """
    if tem_pagina is None:
        def tem_pagina(_c: str) -> bool:
            return False

    por_conceito: dict[str, list[str]] = {}
    for item in curriculum.items.values():
        for conceito in item.teaches:
            por_conceito.setdefault(conceito, []).append(item.id)

    etapas: list[Etapa] = []
    desconhecidos: list[str] = []
    for ordem, conceito in enumerate(projeto.conceitos):
        definicao = curriculum.concepts.get(conceito)
        if definicao is None:
            desconhecidos.append(conceito)
            continue
        #: The project's language first, and within that by id. The project
        #: rules: a shared concept is trained in the language it will be used in.
        def prioridade(ident: str) -> tuple[int, str]:
            propria = lingua_de(ident) == projeto.lingua
            return (0 if propria else 1, ident)

        etapas.append(Etapa(
            conceito=conceito,
            nome=definicao.name,
            nivel=definicao.level,
            pagina=bool(tem_pagina(conceito)),
            exercicios=tuple(sorted(por_conceito.get(conceito, ()),
                                    key=prioridade)),
        ))
        del ordem
    etapas.sort(key=lambda e: (int(e.nivel), projeto.conceitos.index(e.conceito)))
    return Caminho(
        projeto=projeto,
        etapas=tuple(etapas),
        desconhecidos=tuple(desconhecidos),
    )
