"""Progressão: de quem nunca tocou num terminal a quem já sabe muito.

O requisito é que a ferramenta sirva os dois extremos e **suba** com a pessoa.
Isso não se resolve com uma etiqueta de dificuldade em cada exercício. Resolve-se
com um grafo de conceitos:

- cada **conceito** (um ponteiro, um pipe, um alvo de Makefile) tem pré-requisitos;
- cada **item** (exercício, projeto, página da biblioteca) exercita conceitos;
- um conceito fica **dominado** quando passas um item que o ensina, ou quando o
  declaras dominado (para quem já sabe não ter de repetir o básico);
- o que te é mostrado são só os itens cujos pré-requisitos já dominas.

Daí saem de graça as três coisas que interessam: nunca aparece algo que não podes
entender ainda, nunca te obrigam a repetir o que já sabes, e a ferramenta consegue
dizer *porque* é que algo está trancado e o que estudar para o destrancar.
"""

from __future__ import annotations

from .idioma import L

import enum
import heapq
from collections import defaultdict
from dataclasses import dataclass, field


class Level(enum.IntEnum):
    """Degraus da escada. Ordenada, logo comparável."""

    ZERO = 0
    """Nunca programou. O que é um terminal, um ficheiro, um comando."""
    INICIANTE = 1
    """Sintaxe básica: variáveis, condições, ciclos, imprimir no ecrã."""
    BASE = 2
    """Funções, arrays, strings, primeiros ponteiros. Nível Piscine."""
    INTERMEDIO = 3
    """Ponteiros a sério, memória dinâmica, structs, Makefile. Libft, ft_printf."""
    AVANCADO = 4
    """Processos, descritores, concorrência, redes. Pipex, Philosophers, minishell."""
    PERITO = 5
    """Arquitetura, desempenho, C++ avançado, sistemas. Webserv, transcendence."""

    @property
    def label(self) -> str:
        """O nome do nível na língua actual (as traduções estão no catálogo)."""
        from .idioma import ATUAL, t

        return t(f"nivel.{int(self)}", ATUAL)


@dataclass(frozen=True, slots=True)
class Concept:
    """Uma ideia que se pode dominar."""

    id: str
    name: str
    level: Level
    requires: tuple[str, ...] = ()
    """Conceitos que têm de estar dominados antes deste fazer sentido."""
    pages: tuple[str, ...] = ()
    """Páginas da biblioteca que o explicam, por língua resolvida mais tarde."""

    def __post_init__(self) -> None:
        if not self.id:
            raise ValueError(L("um conceito precisa de id",
                "a concept needs an id"))


@dataclass(frozen=True, slots=True)
class Item:
    """Algo que se faz: exercício, projeto, ou capítulo da biblioteca."""

    id: str
    title: str
    level: Level
    teaches: tuple[str, ...] = ()
    """Conceitos que passar este item dá por dominados."""
    requires: tuple[str, ...] = ()
    """Conceitos exigidos para o item fazer sentido."""
    kind: str = "exercise"
    """exercise | project | page"""
    reveal_after: int = 3

    def __post_init__(self) -> None:
        if not self.id:
            raise ValueError(L("um item precisa de id",
                "an item needs an id"))


class CurriculumError(ValueError):
    """Erro de definição do currículo, não do utilizador."""


@dataclass(slots=True)
class Curriculum:
    """O grafo completo. Validado à construção, para um erro de conteúdo não
    aparecer só quando um aluno tropeça nele."""

    concepts: dict[str, Concept] = field(default_factory=dict)
    items: dict[str, Item] = field(default_factory=dict)

    # -- construção --------------------------------------------------------

    def add_concept(self, concept: Concept) -> None:
        if concept.id in self.concepts:
            raise CurriculumError(f"conceito duplicado: {concept.id}")
        self.concepts[concept.id] = concept

    def add_item(self, item: Item) -> None:
        if item.id in self.items:
            raise CurriculumError(f"item duplicado: {item.id}")
        self.items[item.id] = item

    @classmethod
    def build(cls, concepts: list[Concept], items: list[Item]) -> "Curriculum":
        curriculum = cls()
        for concept in concepts:
            curriculum.add_concept(concept)
        for item in items:
            curriculum.add_item(item)
        curriculum.validate()
        return curriculum

    def validate(self) -> None:
        """Referências existem, não há ciclos, e os níveis não andam para trás."""
        for concept in self.concepts.values():
            for required in concept.requires:
                if required not in self.concepts:
                    raise CurriculumError(
                        L(f"conceito '{concept.id}' exige '{required}', que não existe",
                            f"concept '{concept.id}' requires '{required}', which does not exist")
                    )
                if self.concepts[required].level > concept.level:
                    raise CurriculumError(
                        L(f"conceito '{concept.id}' ({concept.level.name}) exige "
                        f"'{required}' ({self.concepts[required].level.name}), "
                        "que é de nível mais alto",
                            f"concept '{concept.id}' ({concept.level.name}) requires "
                            f"'{required}' ({self.concepts[required].level.name}), "
                            "which is a higher level")
                    )
        for item in self.items.values():
            for ref in (*item.requires, *item.teaches):
                if ref not in self.concepts:
                    raise CurriculumError(
                        L(f"item '{item.id}' refere o conceito '{ref}', que não existe",
                            f"item '{item.id}' refers to the concept '{ref}', which does not exist")
                    )
        self.concept_order()  # levanta se houver ciclo

    # -- ordenação ---------------------------------------------------------

    def concept_order(self) -> list[str]:
        """Ordem topológica dos conceitos. Levanta se houver dependência circular.

        Desempata por (nível, id) para a ordem ser estável entre execuções — um
        currículo que muda de ordem a cada arranque é impossível de depurar.
        """
        incoming: dict[str, int] = {cid: 0 for cid in self.concepts}
        dependents: dict[str, list[str]] = defaultdict(list)
        for concept in self.concepts.values():
            for required in concept.requires:
                dependents[required].append(concept.id)
                incoming[concept.id] += 1

        def sort_key(cid: str) -> tuple[int, str]:
            return (int(self.concepts[cid].level), cid)

        # Fila de PRIORIDADE, não FIFO. Com uma fila FIFO a ordem continuava
        # topologicamente válida, mas um conceito de nível 5 que ficasse
        # destrancado cedo saía à frente de conceitos de nível 3 ainda na fila —
        # e então "dominar até malloc" aparecia como nível perito. Apanhado numa
        # demonstração. Com heap, a cada passo sai sempre o mais baixo possível.
        heap = [sort_key(c) + (c,) for c, n in incoming.items() if n == 0]
        heapq.heapify(heap)
        order: list[str] = []
        while heap:
            *_, current = heapq.heappop(heap)
            order.append(current)
            for dependent in dependents[current]:
                incoming[dependent] -= 1
                if incoming[dependent] == 0:
                    heapq.heappush(heap, sort_key(dependent) + (dependent,))

        if len(order) != len(self.concepts):
            stuck = sorted(set(self.concepts) - set(order))
            raise CurriculumError(L(f"dependência circular entre conceitos: {stuck}",
                f"circular dependency between concepts: {stuck}"))
        return order

    # -- travamento --------------------------------------------------------

    def missing_for(self, item_id: str, mastered: set[str]) -> list[str]:
        """Conceitos que faltam para o item estar disponível."""
        item = self.items[item_id]
        return [c for c in item.requires if c not in mastered]

    def is_ready(self, item_id: str, mastered: set[str]) -> bool:
        return not self.missing_for(item_id, mastered)

    def locked_reason(self, item_id: str, mastered: set[str]) -> str:
        """Explicação do porquê, com o que estudar. Nunca um 'não podes' seco."""
        missing = self.missing_for(item_id, mastered)
        if not missing:
            return ""
        names = [self.concepts[c].name for c in missing]
        if len(names) == 1:
            return L(f"Falta dominar: {names[0]}.",
                f"Still to master: {names[0]}.")
        return L("Falta dominar: " + ", ".join(names[:-1]) + f" e {names[-1]}.",
            "Still to master: " + ", ".join(names[:-1]) + f" and {names[-1]}.")

    def prerequisite_path_for_concept(
        self, concept_id: str, mastered: set[str]
    ) -> list[str]:
        """Caminho de estudo até um conceito, em ordem de aprendizagem.

        Responde a "como chego a HTTP?" sem precisar de um exercício associado.
        Inclui o próprio conceito no fim.
        """
        if concept_id not in self.concepts:
            raise KeyError(concept_id)
        needed: set[str] = set()
        stack = [concept_id]
        while stack:
            current = stack.pop()
            if current in mastered or current in needed:
                continue
            needed.add(current)
            stack.extend(
                r for r in self.concepts[current].requires if r not in mastered
            )
        return [cid for cid in self.concept_order() if cid in needed]

    def prerequisite_path(self, item_id: str, mastered: set[str]) -> list[str]:
        """Caminho mínimo de conceitos a dominar, já em ordem de estudo.

        Expande recursivamente: se falta 'ponteiros' e 'ponteiros' exige
        'variáveis', ambos entram, e 'variáveis' vem primeiro.
        """
        needed: set[str] = set()
        stack = list(self.missing_for(item_id, mastered))
        while stack:
            current = stack.pop()
            if current in mastered or current in needed:
                continue
            needed.add(current)
            stack.extend(
                r for r in self.concepts[current].requires if r not in mastered
            )
        order = self.concept_order()
        return [cid for cid in order if cid in needed]

    # -- recomendação ------------------------------------------------------

    def available(self, mastered: set[str], kind: str | None = None) -> list[Item]:
        """Itens que a pessoa pode fazer agora, do mais fácil ao mais difícil."""
        found = [
            item
            for item in self.items.values()
            if self.is_ready(item.id, mastered)
            and (kind is None or item.kind == kind)
        ]
        return sorted(found, key=lambda i: (int(i.level), i.id))

    def next_steps(
        self,
        mastered: set[str],
        limit: int = 5,
        kind: str | None = None,
    ) -> list[Item]:
        """O que fazer a seguir: disponível e que ainda ensina algo novo.

        Um item cujos conceitos já estão todos dominados não é um passo seguinte —
        é revisão. É isto que impede quem já sabe muito de ser arrastado pelo básico.
        """
        fresh = [
            item
            for item in self.available(mastered, kind)
            if any(c not in mastered for c in item.teaches)
        ]
        return fresh[:limit]

    def frontier(self, mastered: set[str]) -> list[Concept]:
        """Conceitos destrancados e ainda não dominados: a fronteira de estudo."""
        found = [
            concept
            for concept in self.concepts.values()
            if concept.id not in mastered
            and all(r in mastered for r in concept.requires)
        ]
        return sorted(found, key=lambda c: (int(c.level), c.id))

    # -- onde a pessoa está ------------------------------------------------

    def level_reached(self, mastered: set[str]) -> Level:
        """Até onde a pessoa chegou: nível mais alto com algum conceito dominado.

        É este o número que se mostra. A primeira versão deste método exigia o
        nível completo e andava para trás de forma absurda: quem dominava
        ponteiros e memória dinâmica aparecia como nível ZERO só por nunca ter
        feito o exercício de "ficheiros e pastas". Um teste apanhou-o.

        Mostrar "até onde chegou" não engana ninguém porque vem sempre acompanhado
        do `progress_by_level`, que expõe os buracos.
        """
        levels = [
            self.concepts[cid].level for cid in mastered if cid in self.concepts
        ]
        return max(levels, default=Level.ZERO)

    def level_completed(self, mastered: set[str]) -> Level | None:
        """O degrau sólido: nível mais alto totalmente dominado, sem buracos abaixo.

        `None` quando nem o primeiro nível está completo. É a medida estrita, para
        decidir se vale a pena propor um projeto grande.
        """
        best: Level | None = None
        for level in Level:
            at_level = [c.id for c in self.concepts.values() if c.level == level]
            if not at_level:
                continue
            if all(cid in mastered for cid in at_level):
                best = level
            else:
                break
        return best

    # Mantido como nome antigo para não quebrar chamadas existentes.
    def gaps(self, mastered: set[str]) -> list[Concept]:
        """Conceitos não dominados abaixo do nível já alcançado.

        Lacunas que a pessoa saltou. Não trancam nada, mas vale a pena apontá-las:
        é normal chegar aos ponteiros com um buraco em ciclos.
        """
        reached = self.level_reached(mastered)
        found = [
            concept
            for concept in self.concepts.values()
            if concept.id not in mastered and concept.level < reached
        ]
        return sorted(found, key=lambda c: (int(c.level), c.id))

    def progress_by_level(self, mastered: set[str]) -> dict[Level, tuple[int, int]]:
        """Por nível: (dominados, total). Para mostrar a escada toda."""
        result: dict[Level, tuple[int, int]] = {}
        for level in Level:
            at_level = [c.id for c in self.concepts.values() if c.level == level]
            if not at_level:
                continue
            done = sum(1 for cid in at_level if cid in mastered)
            result[level] = (done, len(at_level))
        return result


# ---------------------------------------------------------------------------
#  Estado do aprendiz
# ---------------------------------------------------------------------------


class Learner:
    """O que esta pessoa domina.

    Duas origens de domínio, de propósito:

    - **conquistado**: passou um item que ensina o conceito;
    - **declarado**: disse que já sabe, ou passou um teste de colocação.

    A segunda existe porque o requisito é servir também quem já sabe muito. Sem
    ela, quem chega a meio do percurso teria de passar por exercícios de nível
    ZERO para destrancar o que já domina há anos.
    """

    def __init__(self, curriculum: Curriculum) -> None:
        self.curriculum = curriculum
        self._earned: set[str] = set()
        self._declared: set[str] = set()

    # -- domínio -----------------------------------------------------------

    @property
    def mastered(self) -> set[str]:
        return self._earned | self._declared

    def record_pass(self, item_id: str) -> set[str]:
        """Passou um item. Devolve os conceitos novos que isso destrancou."""
        item = self.curriculum.items.get(item_id)
        if item is None:
            raise KeyError(item_id)
        new = {c for c in item.teaches if c not in self.mastered}
        self._earned |= set(item.teaches)
        return new

    def declare(self, *concept_ids: str, with_prerequisites: bool = True) -> set[str]:
        """Declara conceitos como dominados.

        Por omissão arrasta os pré-requisitos: quem diz saber ponteiros sabe
        variáveis, e obrigá-lo a declarar as duas coisas é burocracia.
        """
        added: set[str] = set()
        stack = list(concept_ids)
        while stack:
            current = stack.pop()
            if current not in self.curriculum.concepts:
                raise KeyError(current)
            if current in self._declared:
                continue
            self._declared.add(current)
            added.add(current)
            if with_prerequisites:
                stack.extend(self.curriculum.concepts[current].requires)
        return added

    def declare_level(self, level: Level) -> set[str]:
        """Atalho honesto para quem já sabe: domina tudo até este nível."""
        ids = [
            c.id for c in self.curriculum.concepts.values() if c.level <= level
        ]
        return self.declare(*ids, with_prerequisites=False)

    def forget(self, *concept_ids: str) -> None:
        for cid in concept_ids:
            self._earned.discard(cid)
            self._declared.discard(cid)

    # -- leitura -----------------------------------------------------------

    @property
    def level(self) -> Level:
        """Até onde chegou. Para a medida estrita, ver `level_completed`."""
        return self.curriculum.level_reached(self.mastered)

    @property
    def level_completed(self) -> Level | None:
        return self.curriculum.level_completed(self.mastered)

    def gaps(self) -> list[Concept]:
        return self.curriculum.gaps(self.mastered)

    def next_steps(self, limit: int = 5, kind: str | None = None) -> list[Item]:
        return self.curriculum.next_steps(self.mastered, limit, kind)

    def frontier(self) -> list[Concept]:
        return self.curriculum.frontier(self.mastered)

    def can_do(self, item_id: str) -> bool:
        return self.curriculum.is_ready(item_id, self.mastered)

    def why_locked(self, item_id: str) -> str:
        return self.curriculum.locked_reason(item_id, self.mastered)

    def study_path(self, item_id: str) -> list[Concept]:
        """Por onde começar para chegar a um item trancado."""
        return [
            self.curriculum.concepts[cid]
            for cid in self.curriculum.prerequisite_path(item_id, self.mastered)
        ]

    @classmethod
    def from_progress(
        cls,
        curriculum: Curriculum,
        progress,
        declared: set[str] | None = None,
    ) -> "Learner":
        """Reconstrói o estado a partir do histórico em disco.

        O domínio não é guardado: é derivado dos itens passados. Assim nunca fica
        dessincronizado do que a pessoa realmente fez.
        """
        learner = cls(curriculum)
        for item_id in curriculum.items:
            if progress.stats(item_id).solved:
                learner._earned |= set(curriculum.items[item_id].teaches)
        if declared:
            learner.declare(*declared)
        return learner
