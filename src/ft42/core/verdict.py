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


#: The `error` of a finding whose `names` are what the student did not write.
MISSING = "missing"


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
    error: str = ""
    """What went wrong, exactly, when the same error can hit several files,
    functions or examples. Empty: this finding is never merged with another."""
    names: tuple[str, ...] = ()
    """Which of them it hit here."""

    def __post_init__(self) -> None:
        if not self.title:
            raise ValueError(L("um Finding precisa de título",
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


class Outcome(enum.Enum):
    """What the evaluation of a project is able to say.

    There is no «would pass»: nothing here sees everything an evaluation sees.
    """

    FAILS = "fails"
    CLEAN = "clean"
    """No failures in what was checked. What was not is in `Report.unchecked`."""
    UNKNOWN = "unknown"
    """Nothing wrong found, and what matters was not seen either."""


class _NotAsked(enum.Enum):
    NOT_ASKED = "not asked"


#: What a phase returns when the contract asks nothing of it. A phase that had
#: something to check and could not returns `None`: neither one gets a tick.
NOT_ASKED = _NotAsked.NOT_ASKED


@dataclass(frozen=True, slots=True)
class Unchecked:
    """Something an evaluation looks at, and this one did not."""

    phase: str
    what: str
    why: str = ""
    fix: str = ""
    """How to have it checked: what to install, or what to run by hand."""


#: The order of what was left out: what costs most in an evaluation first.
_PESO = ("examples", "functions", "program", "audit", "compose", "memory",
         "forbidden", "authorized", "build", "project", "prototypes", "norm",
         "lint")


@dataclass(slots=True)
class Report:
    """The set of findings from one run, with the aggregated verdict."""

    target: str
    """What was evaluated: the project name or the exercise id."""
    findings: list[Finding] = field(default_factory=list)
    passed_cases: int = 0
    total_cases: int = 0
    only_ran: int = 0
    """Runs that ended well and whose output was compared with nothing. They
    are not cases that passed."""
    unchecked: list[Unchecked] = field(default_factory=list)
    inconclusive: bool = False
    """The evaluation of a project saw nothing of what matters."""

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

    def leave_out(self, phase: str, what: str, why: str = "",
                  fix: str = "") -> None:
        """Records what `phase` did not check."""
        self.unchecked.append(Unchecked(phase, what, why, fix))

    def saw(self, phase: str) -> None:
        """Another phase ended up checking what `phase` had left out."""
        self.unchecked = [u for u in self.unchecked if u.phase != phase]

    def sorted_unchecked(self) -> list[Unchecked]:
        return sorted(self.unchecked, key=lambda u: (
            _PESO.index(u.phase) if u.phase in _PESO else len(_PESO)))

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
    def outcome(self) -> Outcome:
        if self.student_failures:
            return Outcome.FAILS
        if self.inconclusive or self.not_student_fault:
            return Outcome.UNKNOWN
        return Outcome.CLEAN

    @property
    def exit_code(self) -> int:
        """0 no failures, 1 a student failure, 2 a problem that is not the
        student's, 3 a project that could not be evaluated.

        A project never gives 2, which on the command line is a wrong command.
        """
        if self.student_failures:
            return 1
        if self.inconclusive:
            return 3
        if self.not_student_fault:
            return 2
        return 0

    def sorted_findings(self) -> list[Finding]:
        """Most severe first; within the same severity, the student's fault first."""
        return sorted(
            self.findings,
            key=lambda f: (-f.severity, not f.fault.blames_student, f.title),
        )


def agrupa(findings: list[Finding]) -> list[tuple[Finding, list[str]]]:
    """Each different error once, with the names of what else it hit.

    Only for showing: the counts and the verdict use all the findings. Two are
    the same error when whoever made them wrote the same `error`, never because
    the texts look alike: when in doubt, both are shown.
    """
    faltam = {n for f in findings if f.error == MISSING for n in f.names}
    grupos: list[tuple[Finding, list[str]]] = []
    for finding in findings:
        if finding.error != MISSING and finding.names \
                and faltam.issuperset(finding.names):
            continue  # another one says that these do not exist
        for primeiro, outros in grupos:
            if finding.error and (
                    finding.severity, finding.fault, finding.error) == (
                    primeiro.severity, primeiro.fault, primeiro.error):
                outros += finding.names
                break
        else:
            grupos.append((finding, []))
    return grupos


# ---------------------------------------------------------------------------
#  The evidence of two outputs that differ
# ---------------------------------------------------------------------------

#: What is kept of each output, to show it. The comparison always uses all of
#: it: this is only what the person sees.
LINHAS_DA_PROVA = 5
COLUNAS_DA_PROVA = 160

#: What is left before a difference far into a long line. It is less than half
#: a terminal, so the difference falls on the first row of the screen.
_ANTES = 40


#: Over the call that failed. The title may have it too, but only the screen
#: knows whether the title fits. The call ends at the first empty line.
CHAMADA = "--- chamada:\n"


def separa_chamada(evidence: str) -> tuple[str, str]:
    """The call, in one line whatever its length, and the rest."""
    antes, marca, resto = evidence.partition(CHAMADA)
    if not marca:
        return "", evidence
    call, _, resto = resto.partition("\n\n")
    return call, antes + resto


def comparacao(expected: str, got: str, contexto: str = "",
               crua: bool = True) -> str:
    """The evidence of two outputs that differ, cut around the first difference.

    Cut from the start, a mistake on line 100 showed two equal blocks. Both
    sides show the same lines and columns, under the marks `esperado:` and
    `--- obtido:`, which the screens read. `contexto` goes before them: how the
    case was run.

    With `crua`, the text is shown as it is, unless the difference cannot be
    seen that way (a space at the end, a tab, a missing newline): then each line
    is shown as Python writes it, `'ab \\n'`. Without `crua`, always.
    """
    i, fim = 0, min(len(expected), len(got))
    while i < fim and expected[i] == got[i]:
        i += 1
    crua = crua and _ve_se(expected, got, i)
    cabeca = f"{contexto}\n" if contexto else ""
    return (f"{cabeca}esperado:\n{_janela(expected, i, crua)}\n"
            f"--- obtido:\n{_janela(got, i, crua)}")


def _ve_se(expected: str, got: str, i: int) -> bool:
    """Whether the difference at `i` is seen in the text shown as it is."""
    def tem_forma(c: str) -> bool:
        return bool(c.strip()) and c.isprintable()

    a, b = expected[i:i + 1], got[i:i + 1]
    #: Of the invisible ones, only the end of a line is noticed: what comes
    #: after it is somewhere else.
    if not (tem_forma(a) and (tem_forma(b) or b in ("", "\n"))
            or tem_forma(b) and a in ("", "\n")):
        return False
    #: The screens strip each block: the spaces of the first line would go.
    return not (expected[:1].isspace() or got[:1].isspace())


def _janela(texto: str, i: int, crua: bool) -> str:
    """Up to `LINHAS_DA_PROVA` lines of `texto`, with the one of position `i`."""
    if not texto:
        return L("(nada)", "(nothing)", "(rien)")
    linha = texto.count("\n", 0, i)
    da_diferenca = texto.rfind("\n", 0, i) + 1
    inicio, saida = 0, []
    if linha >= LINHAS_DA_PROVA:
        inicio = da_diferenca
        for _ in range(2):
            inicio = texto.rfind("\n", 0, inicio - 1) + 1
        saida.append(L(f"… (a partir da linha {linha - 1})",
                       f"… (from line {linha - 1})",
                       f"… (à partir de la ligne {linha - 1})"))
    while len(saida) < LINHAS_DA_PROVA and inicio < len(texto):
        fecha = texto.find("\n", inicio) + 1 or len(texto)
        saida.append(_corta(texto, inicio, fecha,
                            i if inicio == da_diferenca else inicio, crua))
        inicio = fecha
    return "\n".join(saida)


def _corta(texto: str, inicio: int, fecha: int, i: int, crua: bool) -> str:
    """One line, `texto[inicio:fecha]`, in `COLUNAS_DA_PROVA` columns with `i`."""
    cabe = COLUNAS_DA_PROVA - 2  # the two `…`
    a = inicio if i - inicio <= cabe // 2 else i - _ANTES
    b = min(fecha, a + cabe)
    if crua:
        visto = texto[a:b].rstrip("\n")
        corta = bool(texto[b:fecha].rstrip("\n"))
    else:
        #: `\x00` takes four columns: the difference has to stay inside.
        while a < i and len(repr(texto[a:i])) > cabe // 2 + 2:
            a += 1
        while b > a + 1 and len(repr(texto[a:b])) > cabe:
            b -= 1
        visto, corta = repr(texto[a:b]), b < fecha
    return ("…" if a > inicio else "") + visto + ("…" if corta else "")
