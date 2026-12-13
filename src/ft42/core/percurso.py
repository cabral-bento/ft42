"""O percurso: o Common Core por milestone e por projeto.

Os exercícios estão organizados por trilho (shell, make, C, Python) porque é
assim que se escreve conteúdo. Quem está a aprender não entra por trilho: entra
por onde está — «estou no milestone 02, no Growing Code». Este módulo faz a
ponte.

O caminho de cada projeto **não é escrito à mão**: é derivado do índice
(`packs/projetos/indice.toml`, que diz quais conceitos o projeto pressupõe), da
escada (que os ordena) e dos próprios exercícios (que declaram o que ensinam).
Acrescentar exercícios a um conceito melhora o caminho de todos os projetos que
o pedem, sem tocar em nada. Foi por isso que se escolheu derivar em vez de
listar: um plano escrito à mão fica velho na primeira semana.
"""

from __future__ import annotations

from .idioma import L

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .content import DEFAULT_PACKS
from .curriculum import Curriculum, Level

DEFAULT_INDICE = DEFAULT_PACKS / "projetos" / "indice.toml"

#: A que língua pertence cada trilho de exercícios. Serve para o caminho de um
#: projeto de Python propor exercícios de Python quando há escolha: a `recursao`
#: é ensinada em C e em Python, e quem está no py00 não quer `ft_putnbr`.
LINGUA_DO_TRILHO = {
    "shell": "shell",
    "make": "make",
    "exame": "c",
    "python": "python",
}


def lingua_de(ident: str) -> str:
    """A língua de um exercício, pelo trilho de onde vem."""
    return LINGUA_DO_TRILHO.get(ident.split("/")[0], "")


class PercursoError(ValueError):
    """Erro no índice dos projetos, não do utilizador."""


# ---------------------------------------------------------------------------
#  Os projetos
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Projeto:
    """Um projeto do Common Core, como o índice o descreve."""

    id: str
    nome: str
    versao: str
    milestone: int
    lingua: str = ""
    produz: str = ""
    contrato: bool = False
    """Há um `subject.toml` e o motor sabe avaliar este projeto."""
    conceitos: tuple[str, ...] = ()
    pasta: str = ""
    """Como o subject chama a pasta, quando é diferente do nome (`py00`)."""
    exercicios: int = 0
    """Quantos exercícios o próprio subject tem, quando os declara."""
    nota: str = ""
    nota_en: str = ""
    variantes: tuple[str, ...] = ()
    """Contratos de outras versões do mesmo subject (`code_nexus_abstract`,
    a 1.0 do Code Nexus): avaliam-se com `--subject`, não são outro projeto."""

    @property
    def nota_lida(self) -> str:
        """A nota na língua actual; o português é o original."""
        from .idioma import L

        return L(self.nota, self.nota_en or self.nota)

    @property
    def etiqueta(self) -> str:
        """`Growing Code (py00)` — o nome como a pessoa o reconhece."""
        if self.pasta:
            return f"{self.nome} ({self.pasta})"
        return self.nome


def load_projetos(path: Path | None = None) -> tuple[Projeto, ...]:
    """Lê o índice. Valida à leitura: um índice errado é um erro de conteúdo."""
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
    """Os projetos agrupados, pela ordem em que o índice os escreve."""
    grupos: dict[int, list[Projeto]] = {}
    for projeto in projetos:
        grupos.setdefault(projeto.milestone, []).append(projeto)
    return {m: tuple(ps) for m, ps in sorted(grupos.items())}


# ---------------------------------------------------------------------------
#  O caminho de um projeto
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Etapa:
    """Um conceito do projeto, com a página e os exercícios que o treinam."""

    conceito: str
    nome: str
    nivel: Level
    pagina: bool
    """Há página de biblioteca para este conceito, na língua escolhida."""
    exercicios: tuple[str, ...] = ()

    @property
    def vazia(self) -> bool:
        """Sem página nem exercícios: o conceito está mapeado e não coberto."""
        return not self.pagina and not self.exercicios


@dataclass(frozen=True, slots=True)
class Caminho:
    """O que fazer antes e durante um projeto, por ordem."""

    projeto: Projeto
    etapas: tuple[Etapa, ...] = ()
    desconhecidos: tuple[str, ...] = field(default=())
    """Conceitos que o índice cita e a escada não conhece."""

    @property
    def ids(self) -> tuple[str, ...]:
        """Os exercícios do caminho, **sem repetições**, pela ordem das etapas.

        Um exercício pode ensinar dois conceitos do mesmo projeto — o
        `ft_strlen` ensina `string` e `array` — e aparecer nas duas etapas. Isso
        é certo na lista de cada etapa e errado nos totais: contava duas vezes,
        e o caminho do libft dizia 276 exercícios quando eram 236. Apanhado por
        um teste que gravou um exercício e viu o contador subir dois.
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
        """Quantos dos exercícios do caminho já estão resolvidos."""
        return sum(1 for ident in self.ids if progress.stats(ident).solved)

    def proximo(self, progress) -> str | None:
        """O primeiro exercício não resolvido, pela ordem do caminho."""
        for ident in self.ids:
            if not progress.stats(ident).solved:
                return ident
        return None


def caminho(
    projeto: Projeto,
    curriculum: Curriculum,
    tem_pagina=None,
) -> Caminho:
    """Deriva o caminho de um projeto.

    `tem_pagina` é uma função `conceito -> bool` (normalmente
    `library.has`), para o caminho saber o que está explicado e o que não.

    Os conceitos vêm ordenados por nível e, dentro do nível, pela ordem em que
    o índice os escreveu: quem escreve o índice está a dizer por onde começar,
    e a escada diz o que depende de quê.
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
        #: Na língua do projeto primeiro, e dentro disso por id. O projeto
        #: manda: um conceito partilhado treina-se na linguagem em que se vai
        #: usar.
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
