"""Makefile exercises, evaluated by the effect of running `make`.

The person writes a Makefile; we run a **sequence** of commands against it and
against the reference, and compare what happened at each step.

Comparing `make`'s output does not work: the compile lines depend on the flags
and the order, and two correct solutions print different things. What matters is
the effect — and it is also what the subject evaluates.

So what is compared is a **transcript**: for each step, the exit code and which
files were born, changed or vanished. That covers at once everything the plan
asked for:

- `make` builds what it should build;
- `make` again rebuilds **nothing** (the dreaded *relink*);
- touching a `.c` rebuilds only its `.o`, and not the whole library;
- `clean` removes the objects, `fclean` removes the target too, `re` rebuilds.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import jail, runner
from .idioma import L
from .verdict import Fault, Finding, Report, Severity

COMPARABLE = ("effect", "status", "stdout", "tree")

#: Files that never enter the comparison: they are build-system noise.
_NOISE = {".DS_Store"}


@dataclass(frozen=True, slots=True)
class MakeCase:
    """A scenario: starting files and the sequence of commands to run."""

    setup: str = ""
    """Shell that creates the starting files. The same on both sides."""
    steps: tuple[str, ...] = ("make",)
    """Commands to run, in order. Usually `make`, `make`, `make clean`…"""
    compare: tuple[str, ...] = ("effect", "status")
    name: str = ""
    timeout: float = 30.0

    def __post_init__(self) -> None:
        unknown = [c for c in self.compare if c not in COMPARABLE]
        if unknown:
            raise ValueError(L(f"não sei comparar {unknown}; use {COMPARABLE}",
                f"I do not know how to compare {unknown}; use {COMPARABLE}"))
        if not self.steps:
            raise ValueError(L("um caso precisa de pelo menos um passo",
                "a case needs at least one step"))


@dataclass(frozen=True, slots=True)
class MakeExercise:
    id: str
    title: str
    level: int
    statement: str
    solution: str
    """The reference Makefile."""
    explanation: str = ""
    cases: tuple[MakeCase, ...] = ()
    teaches: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()
    reveal_after: int = 3
    filename: str = "Makefile"
    """What the file the answer is called.

    In a Makefile exercise it is always `Makefile` — make does not accept
    another name without `-f`. It is declared because it is what tells the
    screens the answer is a whole file and not a one-line command.
    """

    def __post_init__(self) -> None:
        if not self.cases:
            raise ValueError(L(f"{self.id}: precisa de pelo menos um caso",
                f"{self.id}: needs at least one case"))
        if not self.solution.strip():
            raise ValueError(L(f"{self.id}: falta o Makefile de referência",
                f"{self.id}: the reference Makefile is missing"))


# ---------------------------------------------------------------------------
#  Snapshot and transcript
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Snapshot:
    """The folder's state: path -> (content fingerprint, mtime in ns)."""

    entries: dict[str, tuple[str, int]]

    @classmethod
    def take(cls, root: Path) -> "Snapshot":
        found: dict[str, tuple[str, int]] = {}
        for path in sorted(root.rglob("*")):
            name = path.name
            if name in _NOISE or name == "Makefile":
                continue
            relative = str(path.relative_to(root))
            try:
                if path.is_dir():
                    found[relative] = (L("<pasta>",
                        "<folder>"), 0)
                else:
                    data = path.read_bytes()
                    found[relative] = (
                        hashlib.sha256(data).hexdigest()[:16],
                        path.stat().st_mtime_ns,
                    )
            except OSError:
                found[relative] = (L("<ilegível>",
                    "<unreadable>"), 0)
        return cls(found)

    @property
    def names(self) -> set[str]:
        return set(self.entries)


@dataclass(frozen=True, slots=True)
class StepResult:
    """What a step did. It is this that is compared, not the output."""

    command: str
    status: int
    created: tuple[str, ...]
    changed: tuple[str, ...]
    removed: tuple[str, ...]
    stdout: str = ""
    signal: str | None = None
    stderr: str = ""

    @property
    def motivo(self) -> tuple[str, ...]:
        """Why make stopped, without what changes from Makefile to Makefile.

        An exercise that asks make to **fail** compared only the exit code and
        the effect — and a broken Makefile (`all` without the colon) also fails
        with 2 without creating anything: it passed. What distinguishes the two
        failures is the message. The line numbers (`Makefile:5:`) are stripped,
        since they depend on where each one wrote the rule, and the `[N]` of the
        sub-makes.
        """
        linhas = []
        for linha in self.stderr.splitlines():
            linha = re.sub(r"\bmake(\[\d+\])?:", "make:", linha)
            linha = re.sub(r"\[Makefile:\d+: ", "[", linha)
            linha = re.sub(r"^Makefile:\d+: ", "", linha)
            if linha.strip():
                linhas.append(linha.strip())
        return tuple(linhas)

    @property
    def effect(self) -> tuple:
        """The effect's signature, without the output or the time."""
        return (self.status, self.created, self.changed, self.removed)

    @property
    def touched_nothing(self) -> bool:
        return not (self.created or self.changed or self.removed)

    def describe(self) -> str:
        parts = []
        if self.created:
            parts.append(L("criou ", "created ", "a créé ")
                         + ", ".join(self.created))
        if self.changed:
            parts.append(L("refez ", "rebuilt ", "a refait ")
                         + ", ".join(self.changed))
        if self.removed:
            parts.append(L("apagou ", "removed ", "a supprimé ")
                         + ", ".join(self.removed))
        if not parts:
            parts.append(L("não mexeu em nada",
                "touched nothing"))
        if self.status != 0:
            parts.append(L(f"saiu com {self.status}",
                f"exited with {self.status}"))
        return "; ".join(parts)


def _diff(before: Snapshot, after: Snapshot) -> tuple[tuple, tuple, tuple]:
    created = tuple(sorted(after.names - before.names))
    removed = tuple(sorted(before.names - after.names))
    changed = tuple(sorted(
        name for name in before.names & after.names
        if before.entries[name] != after.entries[name]
    ))
    return created, changed, removed


# ---------------------------------------------------------------------------
#  Execution
# ---------------------------------------------------------------------------


def _run_steps(
    makefile: str,
    case: MakeCase,
    workdir: Path,
) -> list[StepResult]:
    """Prepares the folder, writes the Makefile, runs the steps and records the effect."""
    if case.setup.strip():
        prep = runner.run(["bash", "-c", case.setup], cwd=workdir,
                          timeout=case.timeout)
        if not prep.ok:
            raise RuntimeError(
                L(f"o setup falhou (status {prep.status}): {prep.stderr.strip()}",
                    f"the setup failed (status {prep.status}): {prep.stderr.strip()}")
            )

    (workdir / "Makefile").write_text(
        makefile if makefile.endswith("\n") else makefile + "\n"
    )

    transcript: list[StepResult] = []
    for command in case.steps:
        before = Snapshot.take(workdir)
        script = workdir.parent / "passo.sh"
        script.write_text(command + "\n")
        argv, env = jail.build_command(script, workdir)
        result = runner.run(argv, cwd=workdir, timeout=case.timeout,
                            env=env, limpo=True)
        after = Snapshot.take(workdir)
        created, changed, removed = _diff(before, after)
        transcript.append(
            StepResult(
                command=command,
                status=result.status,
                created=created,
                changed=changed,
                removed=removed,
                stdout=result.stdout,
                signal=result.signal_name,
                stderr=result.stderr,
            )
        )
    return transcript


class MakeRunner:
    """Evaluates a student's Makefile."""

    def __init__(self, exercise: MakeExercise) -> None:
        self.exercise = exercise

    def check(self, answer: str) -> Report:
        report = Report(target=self.exercise.id)
        if not answer.strip():
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L("Makefile vazio", "empty Makefile", "Makefile vide"),
                why=L("Não escreveste nada.",
                    "You did not write anything."),
                fix=L("Escreve as regras que o enunciado pede.",
                    "Write the rules the statement asks for."),
            ))
            return report

        if _uses_spaces_for_indent(answer):
            # The number-one mistake for beginners, and make's message is one of
            # the most confusing there is. It is worth spelling it out.
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L("Indentação com espaços",
                    "Indentation with spaces"),
                why=(
                    L("As receitas de um Makefile têm de começar por um TAB, não "
                    "por espaços. É a regra mais antiga e mais surpreendente do "
                    "make, e a mensagem dele — "
                    "'missing separator' — não ajuda nada.",
                        "The recipes of a Makefile must start with a TAB, not with "
                        "spaces. It is make's oldest and most surprising rule, and its "
                        "message — 'missing separator' — does not help at all.")
                ),
                fix=L("Troca os espaços do início das receitas por um tab.",
                    "Replace the spaces at the start of the recipes with a tab."),
            ))
            return report

        if not jail.available().is_real:
            refusal = jail.screen(answer)
            if refusal is not None:
                report.add(Finding(
                    severity=Severity.BLOCKER,
                    title=L("Makefile recusado por segurança",
                        "Makefile refused for safety"),
                    fault=Fault.ENVIRONMENT,
                    why=refusal.reason,
                    fix=refusal.fix,
                ))
                return report

        report.total_cases = len(self.exercise.cases)
        for index, case in enumerate(self.exercise.cases, start=1):
            label = case.name or L(f"caso {index}",
                f"case {index}")
            finding = self._check_case(answer, case, label)
            if finding is None:
                report.passed_cases += 1
            else:
                report.add(finding)
                break
        return report

    def _check_case(self, answer: str, case: MakeCase, label: str) -> Finding | None:
        root = Path(tempfile.mkdtemp(prefix="ft42-make-"))
        try:
            workdir = root / "trabalho"

            workdir.mkdir(parents=True)
            try:
                reference = _run_steps(self.exercise.solution, case, workdir)
            except RuntimeError as exc:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{label}: o exercício está mal configurado",
                        f"{label}: the exercise is misconfigured"),
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix=L("Isto é um bug do ft42. O teu Makefile não foi avaliado.",
                        "This is a bug in ft42. Your Makefile was not evaluated."),
                )

            broken = next(
                (s for s in reference if s.signal is not None), None
            )
            if broken is not None:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{label}: a referência rebentou em `{broken.command}`",
                        f"{label}: the reference crashed on `{broken.command}`"),
                    fault=Fault.EXERCISE,
                    why=L(f"sinal {broken.signal}", f"signal {broken.signal}",
                          f"signal {broken.signal}"),
                    fix=L("Isto é um bug do ft42.",
                        "This is a bug in ft42."),
                )

            shutil.rmtree(workdir, ignore_errors=True)
            workdir.mkdir(parents=True)
            try:
                student = _run_steps(answer, case, workdir)
            except RuntimeError as exc:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{label}: o exercício está mal configurado",
                        f"{label}: the exercise is misconfigured"),
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix=L("Isto é um bug do ft42.",
                        "This is a bug in ft42."),
                )

            return self._compare(case, label, reference, student)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def _compare(
        self,
        case: MakeCase,
        label: str,
        reference: list[StepResult],
        student: list[StepResult],
    ) -> Finding | None:
        for step, (want, got) in enumerate(zip(reference, student), start=1):
            where = L(f"{label}, passo {step} (`{got.command}`)",
                      f"{label}, step {step} (`{got.command}`)",
                      f"{label}, étape {step} (`{got.command}`)")

            if got.signal is not None:
                return Finding(
                    severity=Severity.FAIL,
                    title=L(f"{where}: o make não terminou bem",
                        f"{where}: make did not end cleanly"),
                    why=(
                        L("Não terminou dentro do tempo limite — um alvo que "
                        "depende de si próprio costuma ser a causa.",
                            "It did not finish within the time limit — a target that "
                            "depends on itself is the usual cause.")
                        if got.signal == "TIMEOUT"
                        else L(f"Terminou pelo sinal SIG{got.signal}.",
                            f"It ended by signal SIG{got.signal}.")
                    ),
                    fix=L("Procura dependências circulares entre os teus alvos.",
                        "Look for circular dependencies between your targets."),
                )

            if "status" in case.compare and got.status != want.status:
                return Finding(
                    severity=Severity.FAIL,
                    title=L(f"{where}: código de saída errado",
                        f"{where}: wrong exit code"),
                    why=(
                        L(f"Esperava {want.status}, veio {got.status}. "
                        + ("O make falhou." if got.status else
                           "O make devia ter falhado e não falhou."),
                            f"Expected {want.status}, got {got.status}. "
                            + ("make failed." if got.status else
                            "make should have failed and did not."))
                    ),
                    fix=L("Lê a mensagem do make; ela diz qual a regra em falta.",
                        "Read make's message; it says which rule is missing."),
                    evidence=got.stdout.strip()[:800],
                )

            if ("status" in case.compare and want.status != 0
                    and got.motivo != want.motivo):
                return Finding(
                    severity=Severity.FAIL,
                    title=L(f"{where}: o make falhou, mas por outra razão",
                            f"{where}: make failed, but for another reason",
                            f"{where}: make a échoué, mais pour une autre "
                            "raison"),
                    why=L("O enunciado pede que o make pare, e parou — mas a "
                          "mensagem não é a que se espera. Um Makefile com "
                          "um erro de sintaxe também pára.",
                          "The statement asks make to stop, and it did — but "
                          "not with the message expected. A Makefile with a "
                          "syntax error stops too.",
                          "L'énoncé demande que make s'arrête, et il s'est "
                          "arrêté — mais pas avec le message attendu. Un "
                          "Makefile avec une erreur de syntaxe s'arrête "
                          "aussi."),
                    fix=L("Compara a mensagem do make com a que o enunciado "
                          "pede.",
                          "Compare make's message with the one the statement "
                          "asks for.",
                          "Compare le message de make avec celui que "
                          "l'énoncé demande."),
                    evidence=("esperado:\n" + "\n".join(want.motivo)
                              + "\n--- obtido:\n" + "\n".join(got.motivo)),
                )

            if "effect" in case.compare and got.effect != want.effect:
                return Finding(
                    severity=Severity.FAIL,
                    title=f"{where}: {_headline(want, got)}",
                    why=(
                        L(f"Esperava que {want.describe()}.\n"
                        f"O teu Makefile {got.describe()}.",
                            f"Expected that it {want.describe()}.\n"
                            f"Your Makefile {got.describe()}.")
                    ),
                    fix=_advice(want, got),
                    evidence=got.stdout.strip()[:800],
                )

            if "stdout" in case.compare and got.stdout != want.stdout:
                return Finding(
                    severity=Severity.FAIL,
                    title=L(f"{where}: output diferente",
                            f"{where}: different output",
                            f"{where}: sortie différente"),
                    why=L("O enunciado pede um output específico.",
                        "The statement asks for a specific output."),
                    fix=L("Compara linha a linha.",
                        "Compare line by line."),
                    evidence=(f"esperado:\n{want.stdout}\n"
                              f"--- obtido:\n{got.stdout}"),
                )

            if "tree" in case.compare:
                missing = sorted(set(want.created) - set(got.created))
                if missing:
                    return Finding(
                        severity=Severity.FAIL,
                        title=L(f"{where}: faltam ficheiros",
                                f"{where}: files are missing",
                                f"{where}: il manque des fichiers"),
                        why=L("Não foi criado: " + ", ".join(missing),
                            "Not created: " + ", ".join(missing)),
                        fix=L("Verifica os nomes dos alvos e das dependências.",
                            "Check the names of the targets and the dependencies."),
                    )
        return None


def _headline(want: StepResult, got: StepResult) -> str:
    """A title that says right away what the problem is, instead of 'different effect'."""
    if want.touched_nothing and not got.touched_nothing:
        return L("refez trabalho que já estava feito (relink)",
            "redid work that was already done (relink)")
    if got.touched_nothing and not want.touched_nothing:
        return L("não fez nada quando devia ter construído",
            "did nothing when it should have built")
    if set(got.changed) > set(want.changed):
        return L("recompilou mais do que era preciso",
            "recompiled more than was needed")
    if set(want.removed) - set(got.removed):
        return L("não apagou tudo o que devia",
            "did not remove everything it should")
    if set(got.removed) - set(want.removed):
        return L("apagou mais do que devia",
            "removed more than it should")
    return L("o efeito não é o esperado",
        "the effect is not the expected one")


def _advice(want: StepResult, got: StepResult) -> str:
    """The right advice for each kind of divergence."""
    if want.touched_nothing and not got.touched_nothing:
        return (
            L("Correr `make` duas vezes seguidas não deve refazer nada. Se refaz, "
            "falta uma dependência: o alvo tem de depender dos ficheiros de que "
            "é feito, para o make poder comparar as datas.",
                "Running `make` twice in a row must not redo anything. If it does, "
                "a dependency is missing: the target must depend on the files it "
                "is made from, so make can compare the dates.")
        )
    if got.touched_nothing and not want.touched_nothing:
        if want.changed and not want.created:
            # The reference **rebuilt** something and the student did not: the
            # source changed and the target did not react. It is always a missing
            # dependency — and it is a silent error, because it compiles the first
            # time and then ignores everything.
            return (
                L("A fonte mudou e o teu alvo não reagiu. Falta declará-la como "
                "dependência, depois dos dois pontos: sem isso o make só "
                "constrói o alvo quando o ficheiro não existe, e nunca mais o "
                "actualiza.",
                    "The source changed and your target did not react. It is missing "
                    "as a dependency, after the colon: without that, make only builds "
                    "the target when the file does not exist, and never updates it.")
            )
        return (
            L("O make não encontrou nada para fazer. Confirma que o primeiro alvo "
            "do ficheiro é o que querias, e que os nomes batem.",
                "make found nothing to do. Check that the file's first target is "
                "the one you wanted, and that the names match.")
        )
    if set(got.changed) > set(want.changed):
        return (
            L("Recompilaste ficheiros que não mudaram. Cada `.o` deve depender "
            "apenas do seu `.c`, não de todos.",
                "You recompiled files that did not change. Each `.o` must depend "
                "only on its own `.c`, not on all of them.")
        )
    if set(want.removed) - set(got.removed):
        return L("Confirma o que cada regra de limpeza tem de apagar.",
            "Check what each clean rule has to remove.")
    return L("Compara o que cada regra tem de produzir.",
        "Compare what each rule has to produce.")


def _uses_spaces_for_indent(makefile: str) -> bool:
    """A recipe indented with spaces — make's classic mistake.

    It only counts as an error if **no** recipe line uses a tab: a Makefile that
    mixes them (for example in an aligned continuation) still works.
    """
    suspicious = False
    for line in makefile.splitlines():
        if line.startswith("\t"):
            return False
        if line.startswith("    ") and line.strip() and not line.lstrip().startswith("#"):
            suspicious = True
    return suspicious
