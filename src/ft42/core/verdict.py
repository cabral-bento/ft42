"""Modelo de resultado do ft42.

A ideia central: um veredito nunca diz apenas "falhou". Diz **de quem e a culpa**
(`Fault`), **porque** falhou e **o que fazer**. As duas ferramentas de que partimos
erravam justamente aqui — o examshell dava PASS a codigo que nao compilava, e um
harness da francinette dava FAIL a codigo correcto por vazar memoria ele proprio.
"""

from __future__ import annotations

from .idioma import L

import enum
from dataclasses import dataclass, field
from typing import Callable


class Severity(enum.IntEnum):
    """Ordenada de propositado: comparar por gravidade e ordenar listas."""

    HINT = 10
    """O que falta fazer ou o que se espera a seguir. Nao e uma falha."""
    WARN = 20
    """Risco, comportamento indefinido, ou divergencia fora do subject."""
    LEAK = 30
    """Memoria perdida ou acesso invalido."""
    FAIL = 40
    """Bug funcional: o resultado difere do oraculo."""
    BLOCKER = 50
    """A moulinette daria zero: nao compila, norma, funcao proibida, ficheiro a faltar."""

    @property
    def is_failure(self) -> bool:
        return self >= Severity.LEAK


class Fault(enum.Enum):
    """De quem e a culpa.

    Sem isto nao se consegue distinguir "o teu codigo vaza" de "o harness vaza",
    que foi exactamente o falso FAIL que medimos no war-machine/ft_strlcat.
    """

    STUDENT = "codigo do aluno"
    HARNESS = "harness de teste"
    EXERCISE = "exercicio"
    ENVIRONMENT = "ambiente"
    UNKNOWN = "indeterminado"

    @property
    def blames_student(self) -> bool:
        return self is Fault.STUDENT

    @property
    def rotulo(self) -> str:
        """De quem é a culpa, na língua actual."""
        from .idioma import L

        return {
            Fault.STUDENT: L("código do aluno", "your code", "ton code"),
            Fault.HARNESS: L("harness de teste", "test harness",
                             "harness de test"),
            Fault.EXERCISE: L("exercício", "the exercise", "l'exercice"),
            Fault.ENVIRONMENT: L("ambiente", "the environment",
                                 "l'environnement"),
            Fault.UNKNOWN: L("indeterminado", "unknown", "indéterminé"),
        }[self]


@dataclass(frozen=True, slots=True)
class Finding:
    """Um achado. Imutavel, para poder ser agregado sem surpresas."""

    severity: Severity
    title: str
    fault: Fault = Fault.STUDENT
    why: str = ""
    """Porque isto esta errado, em linguagem humana."""
    fix: str = ""
    """O que fazer a seguir. E isto que transforma o tester em professor."""
    subject_ref: str = ""
    """Citacao do subject que justifica o achado, quando existe."""
    file: str | None = None
    line: int | None = None
    evidence: str = ""
    """Prova crua: saida do compilador, diff, stack trace."""

    def __post_init__(self) -> None:
        if not self.title:
            raise ValueError(L("um Finding precisa de titulo",
                "a Finding needs a title"))

    @property
    def counts_against_student(self) -> bool:
        """Só conta como falha do aluno se for falha E a culpa for dele."""
        return self.severity.is_failure and self.fault.blames_student

    @property
    def location(self) -> str:
        if self.file and self.line:
            return f"{self.file}:{self.line}"
        return self.file or ""


@dataclass(slots=True)
class Report:
    """Conjunto de achados de uma execucao, com o veredito agregado."""

    target: str
    """O que foi avaliado: nome do projeto ou id do exercicio."""
    findings: list[Finding] = field(default_factory=list)
    passed_cases: int = 0
    total_cases: int = 0

    listener: "Callable[..., None] | None" = field(
        default=None, repr=False, compare=False)
    """Quem quer saber de cada coisa no momento em que acontece.

    O `ft42 project --verbose` mostra os testes a sair à medida que correm. Para
    isso o relatório avisa: `listener("finding", achado)` a cada achado e
    `listener("case", nome, passou, detalhe, achado)` a cada caso. Sem ouvinte, nada
    muda: o relatório continua a ser só a lista do fim.
    """

    def add(self, finding: Finding) -> Finding:
        self.findings.append(finding)
        if self.listener is not None:
            self.listener("finding", finding)
        return finding

    def extend(self, findings: list[Finding]) -> None:
        for finding in findings:
            self.add(finding)

    def case(self, name: str, passed: bool, detail: str = "",
             finding: Finding | None = None) -> None:
        """Um caso de teste que correu, passasse ou não.

        Os achados só dizem o que falhou, e juntam os repetidos; quem vê os
        testes a correr quer ver também os que passam, um a um.
        """
        self.total_cases += 1
        if passed:
            self.passed_cases += 1
        if self.listener is not None:
            self.listener("case", name, passed, detail, finding)

    @property
    def student_failures(self) -> list[Finding]:
        return [f for f in self.findings if f.counts_against_student]

    @property
    def not_student_fault(self) -> list[Finding]:
        """Achados que sao falhas mas nao sao culpa do aluno.

        Mostrados em separado: a pessoa precisa de saber que aquilo nao e dela,
        senao vai caçar um bug que nao existe.
        """
        return [
            f for f in self.findings
            if f.severity.is_failure and not f.fault.blames_student
        ]

    @property
    def hints(self) -> list[Finding]:
        return [f for f in self.findings if f.severity is Severity.HINT]

    @property
    def ok(self) -> bool:
        """Passou se nao ha nenhuma falha atribuida ao aluno."""
        return not self.student_failures

    @property
    def resolvido(self) -> bool:
        """Passou **e** correu tudo: e so isto conta como resolver.

        O `ok` responde a outra pergunta -- «ha alguma falha do aluno?» -- e
        um exercicio mal configurado nao tem nenhuma: o `ok` dava `True` com
        metade dos casos sem correr. Isso bastava enquanto o ecra so mostrava o
        veredito; com o avanco automatico, um exercicio estragado passava a
        contar como resolvido e a pessoa seguia para o seguinte sem ter feito
        nada.
        """
        if not self.ok or self.not_student_fault:
            return False
        if self.total_cases:
            return self.passed_cases == self.total_cases
        return True

    @property
    def worst(self) -> Severity | None:
        failures = self.student_failures
        return max((f.severity for f in failures), default=None)

    @property
    def exit_code(self) -> int:
        """0 passou, 1 falha do aluno, 2 problema que nao e do aluno."""
        if self.student_failures:
            return 1
        if self.not_student_fault:
            return 2
        return 0

    def sorted_findings(self) -> list[Finding]:
        """Mais grave primeiro; dentro da mesma gravidade, culpa do aluno primeiro."""
        return sorted(
            self.findings,
            key=lambda f: (-f.severity, not f.fault.blames_student, f.title),
        )
