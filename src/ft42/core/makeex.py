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
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import jail, runner, verifica
from .corretor import (Dito, acabou_mal, corre_casos, mal_configurado,
                       porque_parou)
from .idioma import L
from .shellex import MAX_BYTES, entries, read_regular, wipe
from .verdict import Fault, Finding, Report, Severity, comparacao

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
    precisa: tuple[str, ...] = ()
    """Programs the steps use. Without one, it is not evaluated."""
    starter: str = ""
    """What the Makefile has at first: something to repair."""

    def __post_init__(self) -> None:
        verifica.recusa_os_nomes(self.precisa)
        if not self.cases:
            raise ValueError(L(f"{self.id}: precisa de pelo menos um caso",
                f"{self.id}: needs at least one case"))
        if not self.solution.strip():
            raise ValueError(L(f"{self.id}: falta o Makefile de referência",
                f"{self.id}: the reference Makefile is missing"))


# ---------------------------------------------------------------------------
#  Snapshot and transcript
# ---------------------------------------------------------------------------


#: How each thing a compiler or `ar` makes begins. Any of them counts as
#: «built»; a file from `touch` or `echo` begins with none.
_BUILT = {
    b"\x7fELF": "program",
    b"\xcf\xfa\xed\xfe": "program", b"\xca\xfe\xba\xbe": "program",  # macOS
    b"BC\xc0\xde": "program",      # clang with -flto
    b"!<arch>\n": "library", b"!<thin>\n": "library",
}


def _built(data: bytes) -> str:
    """`"program"` (or object), `"library"`, or empty for anything else."""
    return next((kind for start, kind in _BUILT.items()
                 if data.startswith(start)), "")


@dataclass(frozen=True, slots=True)
class Snapshot:
    """The folder's state: path -> (content fingerprint, mtime in ns)."""

    entries: dict[str, tuple[str, int]]
    built: dict[str, str] = field(default_factory=dict)
    """What each file is, for the ones a compiler or `ar` made."""

    @classmethod
    def take(cls, root: Path) -> "Snapshot":
        found: dict[str, tuple[str, int]] = {}
        built: dict[str, str] = {}
        left = MAX_BYTES
        for relative, entry in entries(root):
            if entry.name in _NOISE or entry.name == "Makefile":
                continue
            data = read_regular(entry.path, left)
            if isinstance(data, bytes):
                left = max(left - len(data), 0)
                if kind := _built(data):
                    built[relative] = kind
                data = hashlib.sha256(data).hexdigest()[:16]
            try:
                when = 0 if entry.is_dir() else entry.stat().st_mtime_ns
            except OSError:
                when = 0
            found[relative] = (data, when)
        return cls(found, built)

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
    excedeu: bool = False
    """It wrote without end, and ft42 stopped it."""
    sem_espaco: str = ""
    """What to say when the system told it that the space ran out."""
    built: dict[str, str] = field(default_factory=dict)
    """What each file is, for the ones a compiler or `ar` made."""

    @property
    def result(self) -> runner.Result:
        """How it ended, without what it did to the folder."""
        return runner.Result(self.status, self.stdout, self.stderr,
                             self.signal, self.excedeu)

    @property
    def saida(self) -> str:
        """What the step wrote, with what went wrong first.

        `make` writes the commands to the stdout and the reason it stopped to
        the stderr: only the stdout was shown, and it was often empty.
        """
        return "\n".join(filter(None, (self.stderr.strip()[:800],
                                       self.stdout.strip()[:800])))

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
                          timeout=case.timeout, env=verifica.SO_O_EXERCICIO)
        if not prep.ok or verifica.faltou(prep.stderr):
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
                excedeu=result.excedeu,
                sem_espaco=runner.talvez_o_espaco(result),
                built=after.built,
            )
        )
    return transcript


def _stopped(where: str, want: StepResult, got: StepResult) -> Finding | None:
    title = L(f"{where}: o make não terminou bem",
              f"{where}: make did not end cleanly")
    fix = L("Procura dependências circulares entre os teus alvos.",
            "Look for circular dependencies between your targets.")
    mib = runner.LIMITE_SAIDA // 2**20
    return porque_parou(
        want.result, got.result,
        espaco=Dito(
            L(f"{where}: passou o limite de espaço",
              f"{where}: it went over the space limit",
              f"{where} : la limite d'espace est dépassée"),
            evidence=got.saida),
        tempo=Dito(title, fix, L(
            "Não terminou dentro do tempo limite — um alvo que depende de si "
            "próprio costuma ser a causa.",
            "It did not finish within the time limit — a target that depends "
            "on itself is the usual cause.")),
        sinal=Dito(title, fix, L(f"Terminou pelo sinal SIG{got.signal}.",
                                 f"It ended by signal SIG{got.signal}.")),
        escrita=Dito(
            L(f"{where}: o teu Makefile não para de escrever",
              f"{where}: your Makefile never stops writing",
              f"{where} : ton Makefile n'arrête pas d'écrire"),
            L("Procura um ciclo sem fim: um alvo que chama o `make` para ele "
              "próprio, ou um comando que repete até alguém o parar (`yes`).",
              "Look for an endless loop: a target that calls `make` for "
              "itself, or a command that repeats until someone stops it "
              "(`yes`).",
              "Cherche une boucle sans fin : une cible qui rappelle `make` "
              "pour elle-même, ou une commande qui se répète jusqu'à ce qu'on "
              "l'arrête (`yes`)."),
            L(f"Escreveu mais de {mib} MiB e foi parado.",
              f"It wrote more than {mib} MiB and was stopped.",
              f"Il a écrit plus de {mib} Mio et a été arrêté.")),
    )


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

        missing = verifica.falta(
            (*verifica.DE_SHELL, "make", *self.exercise.precisa),
            com_cena=False)
        if missing is not None:
            report.add(missing)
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

        corre_casos(report, self.exercise.cases,
                    lambda case, label: self._check_case(answer, case, label))
        return report

    def _check_case(self, answer: str, case: MakeCase, label: str) -> Finding | None:
        root = Path(tempfile.mkdtemp(prefix="ft42-make-"))
        try:
            workdir = root / "trabalho"

            workdir.mkdir(parents=True)
            try:
                reference = _run_steps(self.exercise.solution, case, workdir)
            except RuntimeError as exc:
                return verifica.faltou(str(exc)) or mal_configurado(label, exc, L(
                    "Isto é um bug do ft42. O teu Makefile não foi avaliado.",
                    "This is a bug in ft42. Your Makefile was not evaluated."))

            missing = verifica.faltou(
                *(text for s in reference for text in (s.stderr, s.stdout)))
            if missing is not None:
                return missing

            broken = next((s for s in reference if acabou_mal(s.result)), None)
            if broken is not None:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{label}: a referência rebentou em `{broken.command}`",
                        f"{label}: the reference crashed on `{broken.command}`"),
                    fault=Fault.EXERCISE,
                    why=L("não para de escrever", "it never stops writing",
                          "elle n'arrête pas d'écrire") if broken.excedeu
                    else L(f"sinal {broken.signal}", f"signal {broken.signal}",
                           f"signal {broken.signal}"),
                    fix=L("Isto é um bug do ft42.",
                        "This is a bug in ft42."),
                )

            wipe(workdir)
            workdir.mkdir(parents=True)
            try:
                student = _run_steps(answer, case, workdir)
            except RuntimeError as exc:
                return mal_configurado(label, exc, L(
                    "Isto é um bug do ft42.", "This is a bug in ft42."))

            return self._compare(case, label, reference, student)
        finally:
            wipe(root)

    def _same_output(self, want: StepResult, got: StepResult) -> bool:
        #: `FLAGS = -Wall $(G)` with `G` empty ends in a space nobody sees.
        ours, theirs = (_LINE_END.sub("", s.stdout) for s in (want, got))
        if theirs == ours:
            return True
        #: Unless hiding those lines is what the exercise is about.
        return "print-directory" not in self.exercise.statement and (
            _FOLDER_NOTE.sub("", theirs) == _FOLDER_NOTE.sub("", ours))

    def _compare(
        self,
        case: MakeCase,
        label: str,
        reference: list[StepResult],
        student: list[StepResult],
    ) -> Finding | None:
        emptied: set[str] = set()
        built = _built_by_make(reference)
        extra = _Dependencies(case, reference)
        for step, (want, got) in enumerate(zip(reference, student), start=1):
            where = L(f"{label}, passo {step} (`{got.command}`)",
                      f"{label}, step {step} (`{got.command}`)",
                      f"{label}, étape {step} (`{got.command}`)")
            got = extra.without(got)
            finding = self._compare_step(case, where, want, got, emptied,
                                         built) \
                or extra.left_behind(where, step, got)
            if finding is not None and got.sem_espaco and got.signal is None:
                #: It went on after that: what failed is still what failed.
                finding = replace(finding, why=(
                    f"{finding.why}\n{got.sem_espaco}").strip())
            if finding is not None:
                return finding
        return None

    def _compare_step(
        self,
        case: MakeCase,
        where: str,
        want: StepResult,
        got: StepResult,
        emptied: set[str], built: set[str],
    ) -> Finding | None:
        """`emptied` goes from step to step, and this adds to it."""
        finding = _stopped(where, want, got)
        if finding is not None:
            return finding

        if ("status" in case.compare and got.status != want.status
                and not _RUNS_MAKE.search(got.command)):
            title, why, fix = _command_failed(want, got)
            return Finding(
                severity=Severity.FAIL,
                title=f"{where}: {title}",
                why=why,
                fix=fix,
                evidence=got.saida,
            )

        refuses = _HAS_TO_REFUSE.match(got.command.strip())
        if ("status" in case.compare and refuses
                and want.status == 0 != got.status):
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{where}: o make devia ter recusado",
                        f"{where}: make should have refused",
                        f"{where} : make aurait dû refuser"),
                why=L(f"`{refuses[1]}` tinha de parar com um erro, e o make "
                      "acabou sem erro nenhum.",
                      f"`{refuses[1]}` had to stop with an error, and make "
                      "ended without any.",
                      f"`{refuses[1]}` devait s'arrêter avec une erreur, et "
                      "make a fini sans aucune."),
                fix=L("O enunciado diz quando o Makefile tem de recusar: "
                      "`$(error texto)` pára o make.",
                      "The statement says when the Makefile has to refuse: "
                      "`$(error text)` stops make.",
                      "L'énoncé dit quand le Makefile doit refuser : "
                      "`$(error texte)` arrête make."),
                evidence=got.saida,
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
                evidence=got.saida,
            )

        if ("status" in case.compare and want.status != 0
                and not _same_reason(want, got,
                                     self.exercise.statement)):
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

        got, kept = _without_empty_folders(want, got, emptied)
        emptied |= kept
        if "effect" in case.compare and got.effect != want.effect:
            return Finding(
                severity=Severity.FAIL,
                title=f"{where}: {_headline(want, got, built)}",
                why=(
                    L(f"Esperava que {want.describe()}.\n"
                    f"O teu Makefile {got.describe()}.",
                        f"Expected that it {want.describe()}.\n"
                        f"Your Makefile {got.describe()}.")
                ),
                fix=_advice(want, got, built),
                evidence=got.saida,
            )

        if "effect" in case.compare or "tree" in case.compare:
            finding = _not_built(where, want, got)
            if finding is not None:
                return finding

        if "stdout" in case.compare and not self._same_output(want, got):
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{where}: output diferente",
                        f"{where}: different output",
                        f"{where}: sortie différente"),
                why=L("O enunciado pede um output específico.",
                    "The statement asks for a specific output."),
                fix=L("Compara linha a linha.",
                    "Compare line by line."),
                evidence=comparacao(want.stdout, got.stdout),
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


_LINE_END = re.compile(r"[ \t]+$", re.MULTILINE)

#: What `make -C` says by itself around a sub-make. No recipe wrote it.
_FOLDER_NOTE = re.compile(
    r"^make(\[\d+\])?: (Entering|Leaving) directory .*\n?", re.MULTILINE)


#: `$(error text)`, and the reasons make has of its own for the same `***`.
_STOPPED = re.compile(r"^\*\*\* (.*?)\.?\s+Stop\.$")
_OF_MAKE = re.compile(
    r"missing (separator|rule before|target pattern|[`'])|No rule to make |"
    r"No targets|(recipe|commands?) commences? before|unterminated |"
    r"Recursive variable|invalid syntax in|extraneous |multiple target pat|"
    r"mixed (implicit|pattern)|target pattern contains|empty variable name|"
    r"insufficient number of|only one [`']|prerequisites cannot|"
    r"No such file or directory")


def _own_words(want: tuple[str, ...], got: tuple[str, ...],
               statement: str) -> bool:
    """Both stopped with `$(error …)`, and the statement gives no wording.

    What to say there is then up to each one. Make's own complaints do not
    count: they are a broken Makefile, not one that refuses. The statement is
    wrapped, and the wording it asks for may be cut in two lines.
    """
    if len(want) != 1 or len(got) != 1:
        return False
    ours, theirs = _STOPPED.match(want[0]), _STOPPED.match(got[0])
    return bool(ours and theirs and theirs[1].strip()
                and " ".join(ours[1].split())
                not in " ".join(statement.split())
                and not _OF_MAKE.match(ours[1])
                and not _OF_MAKE.match(theirs[1]))


def _same_reason(want: StepResult, got: StepResult, statement: str) -> bool:
    """Make stopped for the reason expected, wherever the recipe wrote it.

    A recipe that says «the file is missing» on the stdout stops as well as
    one that says it on the stderr. What make itself says is always on the
    stderr, and that is where it has to be.
    """
    if got.motivo == want.motivo \
            or _own_words(want.motivo, got.motivo, statement):
        return True
    said = {line.strip() for line in got.stdout.splitlines()}
    return all(line in got.motivo
               or line in said and not line.startswith("make:")
               for line in want.motivo) \
        and set(got.motivo) <= set(want.motivo)


#: A step that only lists files, one on each line.
_LISTS = re.compile(r"ls(?:\s[^;&|<>]*)?$")


class _Dependencies:
    """The `.d` files the answer makes and the reference does not.

    `-MMD` writes them beside the objects. It is good practice, and an exercise
    that does not ask for it does not forbid it either: they are taken out of
    what a step did. Where the reference also makes them, they are what the
    exercise is about, and nothing is taken out.
    """

    def __init__(self, case: MakeCase, reference: list[StepResult]) -> None:
        self.effect = "effect" in case.compare
        made = {p for s in reference for p in s.created + s.changed}
        self.asked = any(p.endswith(".d") for p in made)
        self.known = made
        self.there: set[str] = set()
        #: `clean` may leave them for `fclean`: only the last one counts. Other
        #: rules also remove, as `uninstall`, and the objects are not theirs.
        self.last_clean = max(
            (i for i, s in enumerate(reference, start=1)
             if s.removed and "clean" in s.command
             and _RUNS_MAKE.search(s.command)), default=0)

    def without(self, got: StepResult) -> StepResult:
        if self.asked:
            return got
        new = {p for p in got.created
               if p.endswith(".d") and p not in self.known}
        #: And a folder that only exists to keep them.
        for path in sorted(set(got.created) - self.known - new, reverse=True):
            inside = [p for p in got.created if p.startswith(path + "/")]
            if inside and all(p in new for p in inside):
                new.add(path)
        known = self.there | new
        self.there = known - set(got.removed)
        stdout = got.stdout
        #: Only with the effect compared: there, one left behind by the clean
        #: rules has already failed, and `ls` is not what has to say it.
        if self.effect and _LISTS.match(got.command.strip()):
            names = self.there | {p.rpartition("/")[2] for p in self.there}
            stdout = "".join(line for line in stdout.splitlines(True)
                             if line.rstrip("\n") not in names)
        return replace(
            got,
            stdout=stdout,
            created=tuple(p for p in got.created if p not in known),
            changed=tuple(p for p in got.changed if p not in known),
            removed=tuple(p for p in got.removed if p not in known))

    def left_behind(self, where: str, step: int,
                    got: StepResult) -> Finding | None:
        left = sorted(p for p in self.there if p.endswith(".d"))
        if not left or step != self.last_clean or not self.effect:
            return None
        names = ", ".join(left)
        return Finding(
            severity=Severity.FAIL,
            title=L(f"{where}: os `.d` ficaram por apagar",
                    f"{where}: the `.d` files were not removed",
                    f"{where} : les `.d` n'ont pas été supprimés"),
            why=L(f"As regras de limpeza deixaram: {names}.",
                  f"The clean rules left: {names}.",
                  f"Les règles de nettoyage ont laissé : {names}."),
            fix=L("Podes criá-los (`-MMD`), mas então o `clean` tem de os "
                  "apagar com os objetos: `$(OBJS:.o=.d)`.",
                  "You may create them (`-MMD`), but then `clean` has to "
                  "remove them with the objects: `$(OBJS:.o=.d)`.",
                  "Tu peux les créer (`-MMD`), mais alors `clean` doit les "
                  "supprimer avec les objets : `$(OBJS:.o=.d)`."),
            evidence=got.saida,
        )


def _without_empty_folders(want: StepResult, got: StepResult,
                           emptied: set[str]) -> tuple[StepResult, set[str]]:
    """The step, without the folders that only differ in having been left empty.

    `rm -f $(OBJS)` and `rm -rf obj` both delete the objects. Only a folder
    whose whole content the answer did delete is let through; `emptied` are the
    ones from the steps before, which a later `fclean` may still delete.
    """
    kept: set[str] = set()
    for path in sorted(set(want.removed) - set(got.removed), reverse=True):
        inside = [p for p in want.removed if p.startswith(path + "/")]
        if not inside or not all(p in got.removed or p in kept
                                 for p in inside):
            return got, set()
        kept.add(path)
    gone = (set(got.removed) - (emptied - set(want.removed))) | kept
    #: Built again after being left empty: for the reference it is new.
    back = {p for p in emptied & set(want.created)
            if any(q.startswith(p + "/") for q in got.created)}
    return replace(got, removed=tuple(sorted(gone)),
                   created=tuple(sorted(set(got.created) | back))), kept


def _not_built(where: str, want: StepResult,
               got: StepResult) -> Finding | None:
    """A file with the right name that no compiler (or `ar`) made.

    Comparing only the names accepted `touch programa` as a program.
    """
    for name in sorted(set(got.created + got.changed)
                       & set(want.created + want.changed)):
        kind = want.built.get(name, "")
        #: Any built file will do: `ld -r` also makes a `.a` that links.
        if not kind or name in got.built:
            continue
        o_que_e = {
            "library": L("uma biblioteca", "a library", "une bibliothèque"),
            "program": L("um ficheiro compilado", "a compiled file",
                         "un fichier compilé"),
        }[kind]
        return Finding(
            severity=Severity.FAIL,
            title=L(f"{where}: `{name}` não é {o_que_e}",
                    f"{where}: `{name}` is not {o_que_e}",
                    f"{where} : `{name}` n'est pas {o_que_e}"),
            why=L(f"O teu Makefile criou `{name}`, mas o que está lá dentro "
                  f"não é {o_que_e}.",
                  f"Your Makefile created `{name}`, but what is inside is not "
                  f"{o_que_e}.",
                  f"Ton Makefile a créé `{name}`, mais ce qu'il contient "
                  f"n'est pas {o_que_e}."),
            fix=L("A receita deste alvo tem de chamar o `ar` "
                  "(`ar rcs lib.a a.o b.o`).",
                  "This target's recipe has to call `ar` "
                  "(`ar rcs lib.a a.o b.o`).",
                  "La recette de cette cible doit appeler `ar` "
                  "(`ar rcs lib.a a.o b.o`).")
            if kind == "library" else
            L("A receita deste alvo tem de chamar o compilador (`cc`).",
              "This target's recipe has to call the compiler (`cc`).",
              "La recette de cette cible doit appeler le compilateur (`cc`)."),
            evidence=got.saida,
        )
    return None


#: `make`, `CC=clang make x`, `touch a.c && make`: the exit code may be make's.
_RUNS_MAKE = re.compile(r"(?:^|&&|\|\||;)\s*(?:!\s+)?(?:\w+=\S*\s+)*make(?:\s|$)")

#: `! make clean DIR=`: the step goes well when make refuses.
_HAS_TO_REFUSE = re.compile(r"!\s+((?:\w+=\S*\s+)*make(?:\s[^;&|]*)?)$")

#: The checks between two `make`, written as the pack writes them. This does
#: not read shell: what is not here gets the message that serves any command.
_GONE = re.compile(r"test ! -e (\S+)$")
_RUNNABLE = re.compile(r"test -x (\S+) && \S+$")
_READS = re.compile(r"(?:ls|tar -tf) (\S+)$")
_TOUCHES = re.compile(r"(?:sleep \d+ && )?touch (\S+)$")


def _command_failed(want: StepResult, got: StepResult) -> tuple[str, str, str]:
    """Title, why and fix for a step that is not `make` and ended differently.

    «make failed, read make's message» was said of `test ! -e obj`, where make
    had not run and there was no message to read.
    """
    command = got.command.strip()
    codes = L(f"O comando `{command}` devia sair com {want.status} e saiu "
              f"com {got.status}. ",
              f"The command `{command}` should exit with {want.status} and "
              f"exited with {got.status}. ",
              f"La commande `{command}` devait sortir avec {want.status} et "
              f"est sortie avec {got.status}. ")
    look = L("Vê o que as regras dos passos anteriores criam e apagam.",
             "Check what the rules of the previous steps create and remove.",
             "Regarde ce que les règles des étapes précédentes créent et "
             "suppriment.")
    if want.status == 0:
        if m := _GONE.match(command):
            return (
                L(f"`{m[1]}` ainda existe", f"`{m[1]}` still exists",
                  f"`{m[1]}` existe encore"),
                L(f"Neste ponto `{m[1]}` já devia ter sido apagado.",
                  f"At this point `{m[1]}` should already have been removed.",
                  f"À ce stade, `{m[1]}` devrait déjà avoir été supprimé."),
                L(f"Vê que regra de limpeza tem de apagar `{m[1]}`, e se o "
                  "apaga mesmo.",
                  f"Check which clean rule has to remove `{m[1]}`, and whether "
                  "it really does.",
                  f"Regarde quelle règle de nettoyage doit supprimer `{m[1]}`, "
                  "et si elle le fait vraiment."),
            )
        if m := _RUNNABLE.match(command):
            return (
                L(f"`{m[1]}` não correu", f"`{m[1]}` did not run",
                  f"`{m[1]}` ne s'est pas exécuté"),
                codes + L("O ficheiro não existe, não é executável, ou o "
                          "programa acabou com erro.",
                          "The file does not exist, is not executable, or the "
                          "program ended with an error.",
                          "Le fichier n'existe pas, n'est pas exécutable, ou "
                          "le programme a fini en erreur."),
                look,
            )
        if m := _READS.match(command):
            return (
                L(f"não se conseguiu ler `{m[1]}`", f"could not read `{m[1]}`",
                  f"impossible de lire `{m[1]}`"),
                codes + L(f"`{m[1]}` não existe, ou não é o que devia ser.",
                          f"`{m[1]}` does not exist, or is not what it should "
                          "be.",
                          f"`{m[1]}` n'existe pas, ou n'est pas ce qu'il "
                          "devrait être."),
                look,
            )
        if m := _TOUCHES.match(command):
            return (
                L(f"não se conseguiu escrever `{m[1]}`",
                  f"could not write `{m[1]}`",
                  f"impossible d'écrire `{m[1]}`"),
                codes + L("A pasta onde ele fica não existe, ou não deixa "
                          "escrever.",
                          "The folder it goes in does not exist, or does not "
                          "allow writing.",
                          "Le dossier où il se trouve n'existe pas, ou ne "
                          "permet pas d'écrire."),
                look,
            )
    return (L("código de saída errado", "wrong exit code",
              "mauvais code de sortie"),
            codes + L("Este passo não corre o make.",
                      "This step does not run make.",
                      "Cette étape ne lance pas make."),
            look)


#: «make: 'clean' is up to date.»
_UP_TO_DATE = re.compile(
    r"^make(?:\[\d+\])?: [`'‘]([^'’]+)['’] is up to date", re.MULTILINE)


#: `touch clean`: a file the step puts there, and no rule.
_PUTS = re.compile(r"\btouch ([^;&|]*)")


def _built_by_make(steps: list[StepResult]) -> set[str]:
    """The files that rules make, in any of the steps."""
    return {name for s in steps if _RUNS_MAKE.search(s.command)
            for name in s.created + s.changed
            if name not in " ".join(_PUTS.findall(s.command)).split()}


def _hidden_by_a_file(want: StepResult, got: StepResult,
                      built: set[str]) -> str:
    """The rule that did not run because a file has its name, if there is one.

    A name in `built` is not one: there the file is the target.
    """
    return next((name for name in _UP_TO_DATE.findall(got.stdout)
                 if name not in built), "") \
        if got.touched_nothing and not want.touched_nothing else ""


def _headline(want: StepResult, got: StepResult, built: set[str]) -> str:
    """A title that says right away what the problem is, instead of 'different effect'."""
    if want.touched_nothing and not got.touched_nothing:
        return L("refez trabalho que já estava feito (relink)",
            "redid work that was already done (relink)")
    if name := _hidden_by_a_file(want, got, built):
        return L(f"a regra `{name}` não correu",
                 f"the rule `{name}` did not run",
                 f"la règle `{name}` ne s'est pas exécutée")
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


def _advice(want: StepResult, got: StepResult, built: set[str]) -> str:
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
    if name := _hidden_by_a_file(want, got, built):
        return L(
            f"Há na pasta um ficheiro chamado `{name}`, e o make julga que ele "
            f"é o alvo e que já está feito. Junta-o ao `.PHONY`: "
            f"`.PHONY: {name}`.",
            f"There is a file called `{name}` in the folder, and make takes it "
            f"for the target, already done. Add it to `.PHONY`: "
            f"`.PHONY: {name}`.",
            f"Il y a dans le dossier un fichier appelé `{name}`, et make le "
            f"prend pour la cible, déjà faite. Ajoute-le à `.PHONY` : "
            f"`.PHONY: {name}`.")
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
