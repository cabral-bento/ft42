"""Shell exercises, evaluated by oracle.

The student's answer and the reference solution run in **two identical,
freshly-created folders**, and what came out of each side is compared. No
expected result is written by hand.

That matters for three reasons:

1. With 50 exercises, hand-written outputs go stale and become silently wrong.
   examshell's testers had exactly that problem: the `ft_strlen` one passed
   arguments copied from `search_and_replace`.
2. Many shell exercises do not have a single right answer. `ls | wc -l` and
   `ls -1 | wc -l` solve the same problem. Comparing with the oracle accepts any
   answer that produces the correct effect.
3. Some exercises have their effect on the filesystem, not on the screen.
   Comparing the two resulting trees handles them with no special code.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import jail, runner
from .idioma import L
from .verdict import Fault, Finding, Report, Severity, comparacao

#: What is compared between the student's side and the reference's side.
#: `modes` are each file's permissions (`-rwxr-xr-x`). They are not part of
#: `tree` on purpose: script exercises accept `bash x.sh` without a `chmod`,
#: and would start requiring it. It is asked where the statement is about that.
COMPARABLE = ("stdout", "stderr", "status", "tree", "modes")


@dataclass(frozen=True, slots=True)
class Case:
    """A test scenario for an exercise."""

    setup: str = ""
    """Shell that prepares the folder before the answer runs. The same on both sides."""
    args: tuple[str, ...] = ()
    stdin: str = ""
    compare: tuple[str, ...] = ("stdout", "status")
    name: str = ""
    timeout: float = 10.0

    def __post_init__(self) -> None:
        unknown = [c for c in self.compare if c not in COMPARABLE]
        if unknown:
            raise ValueError(L(f"não sei comparar {unknown}; use {COMPARABLE}",
                f"I do not know how to compare {unknown}; use {COMPARABLE}"))


@dataclass(frozen=True, slots=True)
class ShellExercise:
    """A shell exercise: statement, reference solution and scenarios."""

    id: str
    title: str
    level: int
    statement: str
    solution: str
    """The reference answer. It is the oracle, never shown before 3 failures."""
    explanation: str = ""
    cases: tuple[Case, ...] = ()
    teaches: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()
    reveal_after: int = 3

    def __post_init__(self) -> None:
        if not self.cases:
            raise ValueError(L(f"{self.id}: um exercício precisa de pelo menos um caso",
                f"{self.id}: an exercise needs at least one case"))
        if not self.solution.strip():
            raise ValueError(L(f"{self.id}: falta a solução de referência",
                f"{self.id}: the reference solution is missing"))


# ---------------------------------------------------------------------------
#  Execution
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _Side:
    """One side of the comparison, already run."""

    result: runner.Result
    tree: dict[str, str]
    modes: dict[str, str] = field(default_factory=dict)


def _modos(root: Path) -> dict[str, str]:
    """The owner permissions of each file and folder, as `ls -l` shows them.

    Without this, `shell/023` («give it execute permission») passed with
    `echo wrong`: the file was the same in name and content, and the tree saw
    nothing more.
    """
    modos: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        try:
            #: Only the type and the owner (`-rwx`): «give it execute
            #: permission» accepts `chmod +x`, `u+x` and `755`. Where the exact
            #: number matters (shell/121, 122), the exercise compares `ls -l` in the output.
            modos[str(path.relative_to(root))] = stat.filemode(
                path.lstat().st_mode)[:4]
        except OSError:
            continue
    return modos


def _snapshot(root: Path) -> dict[str, str]:
    """File tree as a path -> content dictionary.

    Folders appear with the value `"<pasta>"`, so creating an empty folder
    counts. Binaries appear by size, so as not to fill the diff.
    """
    snapshot: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        relative = str(path.relative_to(root))
        if path.is_dir():
            snapshot[relative] = L("<pasta>",
                "<folder>")
            continue
        try:
            snapshot[relative] = path.read_text()
        except (UnicodeDecodeError, OSError):
            try:
                snapshot[relative] = L(f"<binário {path.stat().st_size} bytes>",
                    f"<binary {path.stat().st_size} bytes>")
            except OSError:
                snapshot[relative] = L("<ilegível>",
                    "<unreadable>")
    return snapshot


def _run_side(answer: str, case: Case, workdir: Path) -> _Side:
    """Prepares the folder, runs the answer, and snapshots the result."""
    if case.setup.strip():
        prep = runner.run(
            ["bash", "-c", case.setup],
            cwd=workdir,
            timeout=case.timeout,
        )
        if not prep.ok:
            raise RuntimeError(
                L(f"o setup do caso falhou (status {prep.status}): {prep.stderr.strip()}",
                    f"the case setup failed (status {prep.status}): {prep.stderr.strip()}")
            )

    # The script lives outside the working folder, or it would show in the compared tree.
    script = workdir.parent / "resposta.sh"
    script.write_text(answer if answer.endswith("\n") else answer + "\n")

    command, env = jail.build_command(script, workdir, case.args)
    result = runner.run(
        command,
        cwd=workdir,
        stdin=case.stdin or None,
        timeout=case.timeout,
        env=env, limpo=True,
    )
    return _Side(result=result, tree=_snapshot(workdir),
                 modes=_modos(workdir))


def _conselho_do_codigo(codigo: int, stderr: str) -> str:
    """What the exit code means, and the first line of stderr.

    The report only said «check the command name», and the stderr — which says
    exactly what went wrong — was hidden in the evidence, which the screen does
    not show.
    """
    if codigo == 127:
        texto = L("127 quer dizer «comando não encontrado»: o nome está mal "
                  "escrito, ou o programa não existe aqui.",
                  "127 means \"command not found\": the name is misspelt, or "
                  "the program does not exist here.",
                  "127 veut dire « commande introuvable » : le nom est mal "
                  "écrit, ou le programme n'existe pas ici.")
    elif codigo == 126:
        texto = L("126 quer dizer que o ficheiro existe mas não se pode "
                  "executar: falta o `chmod +x`?",
                  "126 means the file exists but cannot be executed: is "
                  "`chmod +x` missing?",
                  "126 veut dire que le fichier existe mais ne peut pas être "
                  "exécuté : il manque `chmod +x` ?")
    else:
        texto = L("Confirma o nome do comando e as opções que lhe deste.",
                  "Check the command name and the options you gave it.",
                  "Vérifie le nom de la commande et ses options.")
    primeira = next((l.strip() for l in stderr.splitlines() if l.strip()), "")
    if primeira:
        #: The temporary script's path is of no interest to anyone.
        primeira = re.sub(r"^\S*resposta\.sh: (line|linha) \d+: ", "",
                          primeira)
        texto += " " + L("O erro foi: ", "The error was: ",
                         "L'erreur était : ") + f"`{primeira[:120]}`"
    return texto


def _tree_diff(reference: dict[str, str], student: dict[str, str]) -> list[str]:
    """Differences between the two trees, in human language."""
    problems: list[str] = []
    for path in sorted(set(reference) - set(student)):
        problems.append(L(f"falta: {path}",
            f"missing: {path}"))
    for path in sorted(set(student) - set(reference)):
        problems.append(L(f"a mais: {path}", f"extra: {path}",
                          f"en trop : {path}"))
    for path in sorted(set(reference) & set(student)):
        if reference[path] != student[path]:
            problems.append(
                L(f"conteúdo diferente em {path}: "
                f"esperado {reference[path]!r}, obtido {student[path]!r}",
                    f"different content in {path}: "
                    f"expected {reference[path]!r}, got {student[path]!r}")
            )
    return problems


def first_difference(expected: str, got: str) -> str:
    """Where the two texts diverge, with the invisibles made visible.

    With long strings, "expected X, got Y" does not say where the difference is —
    and the difference is usually an extra space or newline.
    """
    limit = min(len(expected), len(got))
    index = 0
    while index < limit and expected[index] == got[index]:
        index += 1

    def visible(text: str, position: int) -> str:
        if position >= len(text):
            return L("fim do texto",
                "end of text")
        char = text[position]
        return {
            " ": L("um espaço",
                "a space"), "\t": L("um tab",
                "a tab"), "\n": L("uma mudança de linha",
                "a newline"),
        }.get(char, repr(char))

    if index == limit and len(expected) == len(got):
        return ""
    return (
        L(f"primeira diferença no caractere {index + 1}: "
        f"esperava {visible(expected, index)}, veio {visible(got, index)}",
            f"first difference at character {index + 1}: "
            f"expected {visible(expected, index)}, got {visible(got, index)}")
    )


class ShellRunner:
    """Evaluates a student's answer to a shell exercise."""

    def __init__(self, exercise: ShellExercise) -> None:
        self.exercise = exercise

    def check(self, answer: str) -> Report:
        report = Report(target=self.exercise.id)
        if not answer.strip():
            report.add(
                Finding(
                    severity=Severity.BLOCKER,
                    title=L("Resposta vazia", "Empty answer", "Réponse vide"),
                    why=L("Não escreveste nada.",
                        "You did not write anything."),
                    fix=L("Escreve o comando que resolve o enunciado.",
                        "Write the command that solves the statement."),
                )
            )
            return report

        # Without kernel isolation, what is obviously destructive is refused
        # before running. With `bwrap`, it is not needed: the answer reaches nothing.
        if not jail.available().is_real:
            refusal = jail.screen(answer)
            if refusal is not None:
                report.add(
                    Finding(
                        severity=Severity.BLOCKER,
                        title=L("Resposta recusada por segurança",
                            "Answer refused for safety"),
                        fault=Fault.ENVIRONMENT,
                        why=refusal.reason,
                        fix=refusal.fix,
                    )
                )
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
                break  # stop at the first error: more errors do not help learning
        return report

    def _check_case(self, answer: str, case: Case, label: str) -> Finding | None:
        root = Path(tempfile.mkdtemp(prefix="ft42-shell-"))
        try:
            # The two sides run SEQUENTIALLY on the same absolute path, not in
            # parallel on different paths. The first version used `ref/` and
            # `usr/` side by side, and then any exercise whose output contained
            # the path — `pwd`, the very first of all — failed always, because
            # "ref" and "usr" differ. Caught while validating the pack.
            workdir = root / "trabalho"

            workdir.mkdir(parents=True)
            try:
                reference = _run_side(self.exercise.solution, case, workdir)
            except RuntimeError as exc:
                # The exercise is badly made. Not the fault of whoever is solving it.
                return Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{label}: o exercício está mal configurado",
                        f"{label}: the exercise is misconfigured"),
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix=L("Isto é um bug do ft42. A tua resposta não foi avaliada.",
                        "This is a bug in ft42. Your answer was not evaluated."),
                )

            # Only crashing counts as a broken exercise. A non-zero exit code
            # is perfectly normal and is often the exercise's very goal:
            # `cat missing-file` exits with 1, and `grep` with no match does
            # too. The first version treated any status != 0 as an exercise bug
            # and invalidated three valid exercises; the tests caught it.
            if reference.result.crashed or reference.result.timed_out \
                    or reference.result.excedeu:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{label}: a solução de referência rebentou",
                        f"{label}: the reference solution crashed"),
                    fault=Fault.EXERCISE,
                    why=reference.result.diagnosis,
                    fix=L("Isto é um bug do ft42. A tua resposta não foi avaliada.",
                        "This is a bug in ft42. Your answer was not evaluated."),
                    evidence=reference.result.stderr.strip(),
                )

            # Deletes and recreates the same folder, so the student starts from
            # exactly the same state and on the same path.
            shutil.rmtree(workdir, ignore_errors=True)
            workdir.mkdir(parents=True)
            try:
                student = _run_side(answer, case, workdir)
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
        self, case: Case, label: str, reference: _Side, student: _Side
    ) -> Finding | None:
        # Before comparing outputs: did the answer burst?
        if student.result.timed_out:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu comando não terminou",
                    f"{label}: your command did not finish"),
                why=student.result.diagnosis,
                fix=L("Verifica se ficaste à espera de entrada, ou se há um ciclo sem fim.",
                    "Check whether it was waiting for input, or whether there is an endless loop."),
            )
        if student.result.crashed:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu comando foi interrompido",
                    f"{label}: your command was interrupted"),
                why=student.result.diagnosis,
                fix=L("Vê o comando com calma; algo o matou a meio.",
                    "Look at the command calmly; something killed it halfway."),
            )

        #: Before the exit code: ft42 stopped it, and «expected 0, got 125»
        #: spoke of a code the command never gave.
        if student.result.excedeu:
            canal = "stdout" if len(student.result.stdout) \
                >= len(student.result.stderr) else "stderr"
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu comando não para de escrever",
                    f"{label}: your command never stops writing",
                    f"{label} : ta commande n'arrête pas d'écrire"),
                why=student.result.diagnosis,
                fix=L("Procura um ciclo sem fim, ou um comando que repete até "
                    "alguém o parar (`yes`).",
                    "Look for an endless loop, or a command that repeats until "
                    "someone stops it (`yes`).",
                    "Cherche une boucle sans fin, ou une commande qui se "
                    "répète jusqu'à ce qu'on l'arrête (`yes`)."),
                evidence=comparacao(getattr(reference.result, canal),
                                    getattr(student.result, canal)),
            )

        if "status" in case.compare and student.result.status != reference.result.status:
            # A different status with equal stdout is almost always a wrong command.
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: código de saída errado",
                    f"{label}: wrong exit code"),
                why=(
                    L(f"Esperava {reference.result.status}, veio {student.result.status}."
                    " Um código diferente de zero significa que o comando falhou.",
                        f"Expected {reference.result.status}, got {student.result.status}."
                        " A non-zero code means the command failed.")
                ),
                fix=_conselho_do_codigo(student.result.status,
                                        student.result.stderr),
                evidence=student.result.stderr.strip(),
            )

        if "stdout" in case.compare and student.result.stdout != reference.result.stdout:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: saída diferente do esperado",
                    f"{label}: output differs from what was expected"),
                why=first_difference(reference.result.stdout, student.result.stdout),
                fix=L("Compara as duas saídas linha a linha.",
                    "Compare the two outputs line by line."),
                evidence=comparacao(reference.result.stdout,
                                    student.result.stdout),
            )

        if "stderr" in case.compare and student.result.stderr != reference.result.stderr:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: mensagens de erro diferentes",
                    f"{label}: different error messages"),
                why=first_difference(reference.result.stderr, student.result.stderr),
                fix=L("O enunciado pede uma mensagem de erro específica.",
                    "The statement asks for a specific error message."),
                evidence=comparacao(reference.result.stderr,
                                    student.result.stderr),
            )

        if "tree" in case.compare:
            problems = _tree_diff(reference.tree, student.tree)
            if problems:
                return Finding(
                    severity=Severity.FAIL,
                    title=L(f"{label}: os ficheiros não ficaram como deviam",
                        f"{label}: the files did not end up as they should"),
                    why="; ".join(problems[:4]),
                    fix=L("O exercício avalia o efeito no disco, não o que escreves no ecrã.",
                        "The exercise checks the effect on disk, not what you print on screen."),
                    evidence="\n".join(problems),
                )

        if "modes" in case.compare:
            diferentes = [
                L(f"{caminho}: esperado {modo}, obtido "
                  f"{student.modes.get(caminho, '(não existe)')}",
                  f"{caminho}: expected {modo}, got "
                  f"{student.modes.get(caminho, '(does not exist)')}",
                  f"{caminho} : attendu {modo}, obtenu "
                  f"{student.modes.get(caminho, '(inexistant)')}")
                for caminho, modo in reference.modes.items()
                if student.modes.get(caminho) != modo
            ]
            if diferentes:
                return Finding(
                    severity=Severity.FAIL,
                    title=L(f"{label}: as permissões não ficaram como deviam",
                            f"{label}: the permissions are not what they "
                            "should be",
                            f"{label} : les permissions ne sont pas celles "
                            "attendues"),
                    why="; ".join(diferentes[:4]),
                    fix=L("Confirma com `ls -l` depois de mudar as permissões.",
                          "Check with `ls -l` after changing the permissions.",
                          "Vérifie avec `ls -l` après avoir changé les "
                          "permissions."),
                )
        return None


# ---------------------------------------------------------------------------
#  Revealing the solution
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Guidance:
    """What to show the person after a failed attempt."""

    attempts_left: int
    hint: str = ""
    solution: str = ""
    explanation: str = ""

    @property
    def reveals_solution(self) -> bool:
        return bool(self.solution)


def all_guidance(exercise: ShellExercise) -> Guidance:
    """The solution, and the hints that no failure before it had shown.

    One per failure, and the last failure is the one that gives the solution:
    without this, the third hint of three was never seen.
    """
    shown = max(exercise.reveal_after - 1, 0)
    return Guidance(
        attempts_left=0,
        hint="\n\n".join(exercise.hints[shown:]),
        solution=exercise.solution,
        explanation=exercise.explanation,
    )


def guidance_for(
    exercise: ShellExercise,
    progress,
) -> Guidance:
    """A hint now, the solution only after the attempts are used up.

    The hints grow more concrete as the attempts are spent, so the first
    failure does not hand over everything at once. The ones that did not get
    their turn come with the solution.
    """
    failed = progress.failed_attempts(exercise.id)
    if progress.may_reveal_solution(exercise.id, exercise.reveal_after):
        progress.mark_revealed(exercise.id)
        return all_guidance(exercise)

    left = progress.attempts_until_reveal(exercise.id, exercise.reveal_after)
    hint = ""
    if exercise.hints:
        index = min(max(failed - 1, 0), len(exercise.hints) - 1)
        hint = exercise.hints[index]
    return Guidance(attempts_left=left, hint=hint)
