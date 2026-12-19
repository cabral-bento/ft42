"""ft42's result model.

The central idea: a verdict never just says "failed". It says **whose fault it
is** (`Fault`), **why** it failed and **what to do**. The two tools we started
from went wrong exactly here — examshell gave PASS to code that did not compile,
and a francinette harness gave FAIL to correct code because it leaked memory
itself.
"""

from __future__ import annotations

from .idioma import L

import enum
from dataclasses import dataclass, field
from typing import Callable


class Severity(enum.IntEnum):
    """Ordered on purpose: compare by severity and sort lists."""

    HINT = 10
    """What is left to do or what is expected next. Not a failure."""
    WARN = 20
    """A risk, undefined behaviour, or a divergence outside the subject."""
    LEAK = 30
    """Lost memory or an invalid access."""
    FAIL = 40
    """A functional bug: the result differs from the oracle."""
    BLOCKER = 50
    """The moulinette would give zero: does not compile, norm, forbidden function, a missing file."""

    @property
    def is_failure(self) -> bool:
        return self >= Severity.LEAK


class Fault(enum.Enum):
    """Whose fault it is.

    Without this you cannot tell "your code leaks" from "the harness leaks",
    which was exactly the false FAIL we measured in war-machine/ft_strlcat.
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
        """Whose fault it is, in the active language."""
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
    """A finding. Immutable, so it can be aggregated without surprises."""

    severity: Severity
    title: str
    fault: Fault = Fault.STUDENT
    why: str = ""
    """Why this is wrong, in human language."""
    fix: str = ""
    """What to do next. It is this that turns the tester into a teacher."""
    subject_ref: str = ""
    """A subject quote that justifies the finding, when it exists."""
    file: str | None = None
    line: int | None = None
    evidence: str = ""
    """Raw proof: compiler output, a diff, a stack trace."""

    def __post_init__(self) -> None:
        if not self.title:
            raise ValueError(L("um Finding precisa de titulo",
                "a Finding needs a title"))

    @property
    def counts_against_student(self) -> bool:
        """Only counts as a student failure if it is a failure AND the fault is theirs."""
        return self.severity.is_failure and self.fault.blames_student

    @property
    def location(self) -> str:
        if self.file and self.line:
            return f"{self.file}:{self.line}"
        return self.file or ""


@dataclass(slots=True)
class Report:
    """The set of findings from one run, with the aggregated verdict."""

    target: str
    """What was evaluated: the project name or the exercise id."""
    findings: list[Finding] = field(default_factory=list)
    passed_cases: int = 0
    total_cases: int = 0

    listener: "Callable[..., None] | None" = field(
        default=None, repr=False, compare=False)
    """Whoever wants to know of each thing the moment it happens.

    `ft42 project --verbose` shows the tests coming out as they run. For that
    the report notifies: `listener("finding", finding)` on each finding and
    `listener("case", name, passed, detail, finding)` on each case. Without a
    listener, nothing changes: the report is still just the list at the end.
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
        """A test case that ran, whether it passed or not.

        The findings only say what failed, and merge the repeats; whoever
        watches the tests run wants to see the passing ones too, one by one.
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
        """Findings that are failures but are not the student's fault.

        Shown separately: the person needs to know it is not theirs, otherwise
        they will hunt a bug that does not exist.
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
        """Passed if there is no failure attributed to the student."""
        return not self.student_failures

    @property
    def resolvido(self) -> bool:
        """Passed **and** ran everything: only this counts as solving.

        `ok` answers a different question -- «is there any student failure?» --
        and a misconfigured exercise has none: `ok` gave `True` with half the
        cases not run. That was enough while the screen only showed the verdict;
        with the automatic advance, a broken exercise started counting as solved
        and the person moved on to the next without having done anything.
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
        """0 passed, 1 a student failure, 2 a problem that is not the student's."""
        if self.student_failures:
            return 1
        if self.not_student_fault:
            return 2
        return 0

    def sorted_findings(self) -> list[Finding]:
        """Most severe first; within the same severity, the student's fault first."""
        return sorted(
            self.findings,
            key=lambda f: (-f.severity, not f.fault.blames_student, f.title),
        )
