"""C exercises, evaluated by oracle.

The person writes a `.c` file; we compile it with the same `main` as the
reference solution, run both with the same arguments, and compare.

It is the model of the 42 exam exercises, and it is also where the 42_examshell
broke. The rules here all come from bugs we measured in it:

- the target binary is deleted **before** compiling, and the compiler's exit
  code is always checked. In examshell, 56 of the 76 testers did not check it,
  and a stale binary that survived the timeout gave `PASSED` to code that did
  not compile;
- `-std=gnu17`, because several subjects declare callbacks as `int (*cmp)()` and
  from C23 on `()` came to mean `(void)` — which made whole exercises not
  compile even in the reference itself;
- the statement's files (headers, `main.c`) are copied into the working folder.
  In examshell they were not, and the four linked-list exercises were
  **impossible**: the subject says to write `#include "ft_list.h"` and the file
  was not there;
- a crash is reported as a crash, not as "empty output".
"""

from __future__ import annotations

import re
import shutil
import tempfile
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from . import jail, runner
from .attribution import Attributor, findings_from_memory_output
from .idioma import L
from .verdict import Fault, Finding, Report, Severity, comparacao

#: `lines` is the stdout as a set of lines, unordered: the statements of
#: `n_queens`, `rip` and `powerset` say «the order of the solutions does not
#: matter», and comparing the stdout verbatim failed whoever got it right in another order.
COMPARABLE = ("stdout", "stderr", "status", "lines")


@dataclass(frozen=True, slots=True)
class CCase:
    """A scenario: arguments, input, and what to compare."""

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
class CExercise:
    """A C exercise: the statement, the reference, and the given files."""

    id: str
    title: str
    level: int
    statement: str
    solution: str
    """The content of the reference `.c`."""
    filename: str
    """What the file the person writes is called, e.g. `ft_strlen.c`."""
    given: dict[str, str] = None
    """Files the statement provides: `main.c`, headers. Name -> content."""
    explanation: str = ""
    cases: tuple[CCase, ...] = ()
    teaches: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()
    reveal_after: int = 3
    allowed: tuple[str, ...] | None = None
    """Allowed external functions, as the subject declares them.

    `None` means the statement declares nothing and nothing is checked.
    An **empty** tuple is different: it means the subject says
    `Allowed functions:` with nothing after it, i.e. **no** external function
    is allowed. It is the strictest case, and it is `ft_strlen`'s — treating it
    as "no check" let a `return (strlen(s));` through.
    """
    undefined_fails: bool = False
    """Whether undefined behaviour (UBSan) counts as a failure.

    By default it is a warning: the moulinette does not see it. In the exercises
    where avoiding it is the exercise — `soma_segura`, `abs_sem_sinal` — it becomes a failure."""
    leaks_fail: bool = False
    """Whether memory that is never freed counts as a failure.

    Off, because the `main` of many exercises does not free what it receives:
    it is turned on one by one, where freeing is the exercise."""
    starter: str = ""
    """The file you start with, when the exercise provides one: the broken code
    of `broken_gnl`, the «boring parts» of `tsp`. `ft42 rendu` puts it in the
    answer folder the first time — never over what is already there."""

    def __post_init__(self) -> None:
        if not self.cases:
            raise ValueError(L(f"{self.id}: precisa de pelo menos um caso",
                f"{self.id}: needs at least one case"))
        if not self.solution.strip():
            raise ValueError(L(f"{self.id}: falta a solução de referência",
                f"{self.id}: the reference solution is missing"))
        if not self.filename.endswith(".c"):
            raise ValueError(L(f"{self.id}: o filename tem de acabar em .c",
                f"{self.id}: the filename must end in .c"))
        if self.given is None:
            object.__setattr__(self, "given", {})

    @property
    def has_main(self) -> bool:
        """Whether the statement provides the `main`, or the person has to write it."""
        return "main.c" in (self.given or {})


# ---------------------------------------------------------------------------
#  Execution
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _few_errors() -> tuple[str, ...]:
    """The flag that makes gcc stop at the 50th error.

    With 60 thousand errors gcc took longer than the time limit to write them
    all, and only the first 1500 characters are shown. One error is enough not
    to compile, so the verdict is the same. clang already stops at the 20th by
    itself, and with `-Werror` it refuses gcc's flag; `cc` can be either one.
    """
    version = runner.run(["cc", "--version"], timeout=10).stdout
    return ("-fmax-errors=50",) if "Free Software Foundation" in version else ()


def _build(code: str, exercise: CExercise, workdir: Path) -> runner.Compilation:
    """Writes the files and compiles. The target is deleted first, always."""
    for name, content in (exercise.given or {}).items():
        (workdir / name).write_text(content)
    (workdir / exercise.filename).write_text(
        code if code.endswith("\n") else code + "\n"
    )

    sources = [workdir / exercise.filename]
    if exercise.has_main:
        sources.append(workdir / "main.c")

    #: `-lm` at the end, always: the `tsp` statement says to use `sqrtf` «with -lm
    #: at the end of the compile line», and without it the link failed. Linking
    #: libm to a program that does not use it changes nothing.
    return runner.compile_c(
        sources,
        workdir / "prog",
        cwd=workdir,
        include_dirs=[workdir],
        extra_flags=list(_few_errors()),
        jaula=workdir,
        libs=["-lm"],
    )


def defined_symbols(objeto: Path) -> list[str]:
    """Symbols the object or archive **defines**."""
    result = runner.run(
        ["nm", "--defined-only", "--extern-only", str(objeto)], timeout=30
    )
    if not result.ok:
        return []
    found: list[str] = []
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[-2] in ("T", "D", "B", "R", "W", "i"):
            found.append(parts[-1].split("@")[0])
    return sorted(set(found))


def external_symbols(objeto: Path) -> list[str]:
    """Functions the object needs from **outside itself**.

    It is `nm -u`, which examshell never used — and it is the only way to know
    whether someone used a forbidden function.

    In a `.a` archive, `nm -u` lists what is missing in **each member**, and a
    member may need something another member of the same archive defines:
    `ft_strdup.o` calls `ft_strlen`, which is in `ft_strlen.o`. Without
    subtracting what the archive defines, the report accused the student of
    using 11 forbidden functions that were their own. Caught by running against a real libft.
    """
    result = runner.run(["nm", "-u", str(objeto)], timeout=30)
    if not result.ok:
        return []
    found: list[str] = []
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[-2] == "U":
            found.append(parts[-1].split("@")[0])
        elif len(parts) == 2 and parts[0] == "U":
            found.append(parts[1].split("@")[0])
    internal = set(defined_symbols(objeto))
    return sorted(set(found) - internal)


_LEAK = re.compile(r"^\s*(?:Direct|Indirect) leak of ", re.MULTILINE)


@lru_cache(maxsize=1)
def leaks_work() -> bool:
    """Whether the sanitizer finds a leak here, tried on one made on purpose.

    Where it cannot (macOS, some containers), asking for it stops the program
    before it starts, and the invalid accesses would go unseen too.
    """
    with tempfile.TemporaryDirectory(prefix="ft42-lsan-probe-") as tmp:
        root = Path(tmp)
        source = root / "probe.c"
        source.write_text("#include <stdlib.h>\nint main(void)\n{\n"
                          "\tvoid *volatile p = malloc(42);\n\n"
                          "\tp = NULL;\n\treturn (p != NULL);\n}\n")
        compiled = runner.compile_c([source], root / "probe", cwd=root,
                                    sanitize=True, timeout=30.0, jaula=root)
        if not compiled.ok:
            return False
        result = runner.run([root / "probe"], cwd=root, timeout=20,
                            jaula=root, limites=runner.SEM_LIMITE_DE_MEMORIA,
                            env={"ASAN_OPTIONS": "detect_leaks=1"})
        return bool(_LEAK.search(result.stderr))


class CRunner:
    """Evaluates a student's `.c`."""

    def __init__(self, exercise: CExercise) -> None:
        self.exercise = exercise

    def check(self, code: str) -> Report:
        report = Report(target=self.exercise.id)
        if not code.strip():
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L("Ficheiro vazio",
                    "Empty file"),
                why=L("Não escreveste nada.",
                    "You did not write anything."),
                fix=L(f"Escreve a função que o enunciado pede, em "
                    f"`{self.exercise.filename}`.",
                    f"Write the function the statement asks for, in "
                    f"`{self.exercise.filename}`."),
            ))
            return report

        # Without kernel isolation, a signal to every process would close the
        # person's session. With `bwrap` it only reaches the box.
        if not jail.available().is_real:
            refusal = jail.screen(code, "c")
            if refusal is None and "kill" in (self.exercise.allowed or ()):
                refusal = jail.unfenced_kill()
            if refusal is not None:
                report.add(Finding(
                    severity=Severity.BLOCKER,
                    title=L("Resposta não avaliada, por segurança",
                        "Answer not evaluated, for safety",
                        "Réponse non évaluée, par sécurité"),
                    fault=Fault.ENVIRONMENT,
                    why=refusal.reason,
                    fix=refusal.fix,
                ))
                return report

        root = Path(tempfile.mkdtemp(prefix="ft42-c-"))
        try:
            return self._run(code, root, report)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def _run(self, code: str, root: Path, report: Report) -> Report:
        # The reference first: if it does not compile, the exercise is broken
        # and the student's code was not called into question.
        ref_dir = root / "ref"
        ref_dir.mkdir(parents=True)
        reference = _build(self.exercise.solution, self.exercise, ref_dir)
        if not reference.ok:
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L("A solução de referência não compila",
                    "The reference solution does not compile"),
                fault=Fault.EXERCISE,
                why=L("O exercício está mal configurado.",
                    "The exercise is misconfigured."),
                fix=L("Isto é um bug do ft42. O teu código não foi avaliado.",
                    "This is a bug in ft42. Your code was not evaluated."),
                evidence=reference.log[:1200],
            ))
            return report

        permitted = self._permitted(ref_dir)

        usr_dir = root / "usr"
        usr_dir.mkdir(parents=True)
        student = _build(code, self.exercise, usr_dir)
        if not student.ok:
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L("O teu código não compila",
                    "Your code does not compile"),
                why=L(f"Com as flags do exame: {' '.join(runner.CFLAGS)}",
                    f"With the exam flags: {' '.join(runner.CFLAGS)}"),
                fix=L("Lê o primeiro erro do compilador; os outros costumam ser "
                    "consequência dele.",
                    "Read the compiler's first error; the others usually follow from it."),
                evidence=student.log[:1500],
            ))
            return report

        if student.has_warnings:
            report.add(Finding(
                severity=Severity.WARN,
                title=L("O compilador deixou avisos",
                    "The compiler left warnings"),
                why=L("Com `-Werror` isto seria um erro. Vale a pena corrigir.",
                    "With `-Werror` this would be an error. It is worth fixing."),
                fix=L("Cada aviso é quase sempre um bug a avisar com antecedência.",
                    "Each warning is almost always a bug announced in advance."),
                evidence=student.log[:800],
            ))

        forbidden = self._check_allowed(usr_dir, permitted, ref_dir)
        if forbidden is not None:
            report.add(forbidden)
            return report

        report.total_cases = len(self.exercise.cases)
        for index, case in enumerate(self.exercise.cases, start=1):
            label = case.name or L(f"caso {index}",
                f"case {index}")
            finding = self._check_case(
                case, label, reference.binary, student.binary
            )
            if finding is None:
                report.passed_cases += 1
            else:
                report.add(finding)
                break

        #: Only after passing: it is not worth running the sanitizer over code
        #: already known to give the wrong output.
        if report.passed_cases == report.total_cases:
            self._check_memory(code, root, report)
        return report

    def _memory_titles(self, code: str, root: Path, nome: str) -> set[str]:
        """A code's memory findings, as a set of titles."""
        achados = self._memory_findings(code, root, nome)
        return {a.title for a in achados}

    def _check_memory(self, code: str, root: Path, report: Report) -> None:
        """Compares the student's findings with the **reference's**.

        A finding the reference also produces is of the exercise's nature, not
        the student's code. Two real cases, of the 70:

        - `ft_split`'s `main.c` reads past the array it receives;
        - `sandbox` bursts **on purpose**, because the exercise is to detect
          that a function bursts.

        It is the same principle as the rest of ft42: never a hand-written
        expectation, always the difference against a reference in the same environment.
        """
        if not runner.sanitizer_works():
            return
        do_aluno = self._memory_findings(code, root, "asan-usr")
        if not do_aluno:
            #: Nothing to subtract. Running the reference under the sanitizer
            #: also doubled the cost **always**, and the common case — clean
            #: code — does not need it. The whole suite went from 200s to 800s
            #: because of this.
            return
        da_referencia = self._memory_titles(
            self.exercise.solution, root, "asan-ref")
        reference_leaks = any(t.startswith("Memoria perdida")
                              for t in da_referencia)
        for achado in do_aluno:
            if achado.title in da_referencia:
                continue
            if _LEAK.search(achado.evidence):
                #: With a `main` that never frees, the bytes are the exercise's,
                #: however many each answer asks for.
                #: Where freeing is the exercise and the reference leaves nothing,
                #: what the `main` allocated was also the student's to free.
                if reference_leaks or not (achado.fault.blames_student
                                           or self.exercise.leaks_fail):
                    continue
                report.add(Finding(
                    severity=Severity.FAIL,
                    title=achado.title,
                    why=achado.why,
                    fix=achado.fix,
                    evidence=achado.evidence,
                ))
                return
            #: Undefined behaviour arrives as a warning; it only counts as a
            #: failure in the exercises whose very subject is avoiding it.
            if achado.severity.is_failure or self.exercise.undefined_fails:
                gravidade = Severity.FAIL
            else:
                gravidade = achado.severity
            report.add(Finding(
                severity=gravidade,
                title=achado.title,
                fault=achado.fault,
                why=L("A saída estava certa, mas o programa acede a memória que "
                    "não é dele. Não rebentou porque esse byte pertence a "
                    "outra coisa do mesmo programa — na moulinette, pertence a "
                    "outra.",
                    "The output was right, but the program touches memory that is not "
                    "its own. It did not crash because that byte belongs to something "
                    "else in the same program — on the moulinette, it belongs to "
                    "something else."),
                fix=achado.fix,
                evidence=achado.evidence,
            ))
            return

    def _memory_findings(
        self, code: str, root: Path, pasta: str
    ) -> list[Finding]:
        """Invalid accesses that do not actually crash.

        An `ft_strcpy` that writes one byte past the buffer passes the
        functional comparison — the output is right — and does not crash,
        because that byte almost always belongs to something else in the same
        program. Passing an exercise like that teaches nothing, and on the
        moulinette the same code fails on someone else's machine.

        It is compiled again with `-fsanitize=address,undefined` and each case
        is run. The `main.c` is the exercise's and the answer is the student's,
        so attribution tells an error in their code from a bug in the statement.
        """
        asan_dir = root / pasta
        asan_dir.mkdir(parents=True, exist_ok=True)
        for name, content in (self.exercise.given or {}).items():
            (asan_dir / name).write_text(content)
        resposta = asan_dir / self.exercise.filename
        resposta.write_text(code if code.endswith("\n") else code + "\n")

        sources = [resposta]
        if self.exercise.has_main:
            sources.append(asan_dir / "main.c")
        compiled = runner.compile_c(
            sources, asan_dir / "prog", cwd=asan_dir,
            include_dirs=[asan_dir], sanitize=True, timeout=90.0,
            libs=["-lm"], jaula=asan_dir,
        )
        if not compiled.ok:
            #: Not compiling **with** the sanitizer is not a finding against the
            #: student: the normal compilation already passed and the cases already ran.
            return []

        attributor = Attributor(
            student_roots=[asan_dir],
            student_files=[self.exercise.filename],
            #: The `main.c` and the other given files live in the same folder as
            #: the answer, so classification by directory put them as the
            #: student's code. The name wins.
            harness_files=list(self.exercise.given or {}),
            trust_harness=True,
        )

        leaks = int(self.exercise.leaks_fail and leaks_work())
        encontrados: list[Finding] = []
        vistos: set[str] = set()
        for index, case in enumerate(self.exercise.cases, start=1):
            result = runner.run(
                [asan_dir / "prog", *case.args], cwd=asan_dir,
                stdin=case.stdin or None, timeout=case.timeout,
                #: No RLIMIT_AS (ASan reserves TB of address space and would
                #: die); the memory cap is the `hard_rss_limit_mb`.
                jaula=asan_dir, limites=runner.SEM_LIMITE_DE_MEMORIA,
                env={"ASAN_OPTIONS":
                     f"detect_leaks={leaks}:abort_on_error=0:"
                     "hard_rss_limit_mb=2048",
                     #: A pointer left in a dead frame or register would hide
                     #: the leak: at exit no local variable is alive.
                     "LSAN_OPTIONS": "use_stacks=0:use_registers=0"},
            )
            saida = result.stdout + result.stderr
            label = case.name or L(f"caso {index}",
                f"case {index}")
            for achado in findings_from_memory_output(saida, attributor):
                if achado.title in vistos:
                    continue
                vistos.add(achado.title)
                encontrados.append(Finding(
                    severity=achado.severity,
                    title=f"{achado.title} ({label})",
                    fault=achado.fault,
                    why=achado.why,
                    fix=achado.fix,
                    evidence=achado.evidence,
                ))
        return encontrados

    def _permitted(self, workdir: Path) -> set[str] | None:
        """The set of symbols accepted in this exercise.

        It is the union of two things, and both are necessary:

        **The subject's list.** What the statement declares.

        **What the reference itself uses.** If the reference solution calls a
        function, it cannot be forbidden in this exercise. This covers two real
        cases we measured while importing the exams:

        - the compiler **replaces** calls: `printf("texto\\n")` becomes
          `puts`, and `printf("%c")` becomes `putchar`. Accusing the student of
          using `puts` when they wrote `printf` is accusing them of something
          they did not do — and that is what happened in 10 of the 70 imported
          exercises;
        - the `Allowed functions` line of some `sub.txt` is incomplete.

        This way the check still catches what matters — using `strlen` inside
        `ft_strlen` — without producing false accusations.
        """
        if self.exercise.allowed is None:
            return None
        objeto = workdir / "referencia.o"
        compiled = runner.compile_c(
            [workdir / self.exercise.filename],
            objeto,
            cwd=workdir,
            include_dirs=[workdir],
            extra_flags=["-c"],
        )
        if not compiled.ok:
            return None
        permitted = {f.strip() for f in self.exercise.allowed if f.strip()}
        return permitted | set(external_symbols(objeto))

    def _check_allowed(
        self, workdir: Path, permitted: set[str] | None, ref_dir: Path
    ) -> Finding | None:
        """Checks the student's external functions against the accepted set."""
        if permitted is None:
            return None
        objeto = workdir / "objeto.o"
        compiled = runner.compile_c(
            [workdir / self.exercise.filename],
            objeto,
            cwd=workdir,
            include_dirs=[workdir],
            extra_flags=["-c"],
        )
        if not compiled.ok:
            return None

        used = external_symbols(objeto)
        extra = [
            symbol for symbol in used
            if symbol not in permitted and not symbol.startswith("__")
        ]
        if extra:
            extra = self._como_foi_escrito(workdir, ref_dir, permitted, extra)
        if not extra:
            return None
        declared = sorted(
            f.strip() for f in (self.exercise.allowed or ()) if f.strip()
        )
        return Finding(
            severity=Severity.BLOCKER,
            title=L("Função não permitida: " + ", ".join(extra),
                "Function not allowed: " + ", ".join(extra)),
            why=(
                L("O enunciado permite apenas: "
                + (", ".join(declared) or "nenhuma função externa")
                + ".",
                    "The statement allows only: "
                    + (", ".join(declared) or "no external function")
                    + ".")
            ),
            fix=L("Escreve tu o que precisas, em vez de chamar a função da libc.",
                "Write what you need yourself, instead of calling the libc function."),
        )

    def _como_foi_escrito(
        self, workdir: Path, ref_dir: Path, permitted: set[str],
        extra: list[str],
    ) -> list[str]:
        """The forbidden functions, with the names that are in the code.

        `printf("\\n")` reaches the object file as `putchar`, and accusing of
        `putchar` whoever wrote `printf` sends them looking for a call that does
        not exist. With `-fno-builtin` the compiler replaces nothing. The
        reference goes through the same, for the same reason as in `_permitted`;
        and if nothing is left, the only thing outside the list was the
        compiler's swap.
        """
        escritos: list[set[str]] = []
        for pasta in (workdir, ref_dir):
            objeto = pasta / "escrito.o"
            compiled = runner.compile_c(
                [pasta / self.exercise.filename],
                objeto,
                cwd=pasta,
                include_dirs=[pasta],
                extra_flags=["-c", "-fno-builtin"],
            )
            if not compiled.ok:
                return extra
            escritos.append(set(external_symbols(objeto)))
        aluno, referencia = escritos
        return sorted(s for s in aluno - referencia - permitted
                      if not s.startswith("__"))

    def _check_case(
        self, case: CCase, label: str, ref: Path, usr: Path
    ) -> Finding | None:
        expected = self._execute(ref, case)
        if expected.crashed or expected.timed_out or expected.excedeu:
            return Finding(
                severity=Severity.BLOCKER,
                title=L(f"{label}: a referência rebentou",
                    f"{label}: the reference crashed"),
                fault=Fault.EXERCISE,
                why=expected.diagnosis,
                fix=L("Isto é um bug do ft42.",
                    "This is a bug in ft42."),
            )

        got = self._execute(usr, case)

        if got.encheu:
            porque, procura = runner.sobre_o_espaco()
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu programa passou o limite de espaço",
                    f"{label}: your program went over the space limit",
                    f"{label} : ton programme a dépassé la limite d'espace"),
                why=porque, fix=procura, evidence=self._args(case),
            )
        if got.timed_out:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu programa não terminou",
                    f"{label}: your program did not finish"),
                why=got.diagnosis,
                fix=L("Procura um ciclo cuja condição nunca fica falsa.",
                    "Look for a loop whose condition never becomes false."),
                evidence=self._args(case),
            )
        if got.crashed:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu programa foi terminado por "
                      f"SIG{got.signal_name}",
                    f"{label}: your program was killed by "
                    f"SIG{got.signal_name}"),
                why=got.diagnosis,
                fix=(
                    L("Compila com `-fsanitize=address -g` e corre outra vez: "
                    "o sanitizer diz a linha exacta.",
                        "Compile with `-fsanitize=address -g` and run it again: "
                        "the sanitizer gives the exact line.")
                ),
                evidence=self._args(case),
            )

        #: Before comparing: what came out was cut, and «different output» did
        #: not say that the program never stops.
        if got.excedeu:
            canal = "stdout" if len(got.stdout) >= len(got.stderr) else "stderr"
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu programa não para de escrever",
                    f"{label}: your program never stops writing",
                    f"{label} : ton programme n'arrête pas d'écrire"),
                why=got.diagnosis,
                fix=L("Procura um ciclo cuja condição nunca fica falsa.",
                    "Look for a loop whose condition never becomes false.",
                    "Cherche une boucle dont la condition ne devient jamais "
                    "fausse."),
                evidence=comparacao(getattr(expected, canal),
                                    getattr(got, canal), self._args(case)),
            )

        finding = self._compare(case, label, expected, got)
        if finding is not None:
            finding = replace(finding, why=runner.com_talvez(finding.why, got))
        return finding

    def _compare(
        self, case: CCase, label: str, expected: runner.Result,
        got: runner.Result,
    ) -> Finding | None:
        if "stdout" in case.compare and got.stdout != expected.stdout:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: saída diferente do esperado",
                    f"{label}: output differs from what was expected"),
                why=_first_difference(expected.stdout, got.stdout),
                fix=L("Compara as duas saídas linha a linha.",
                    "Compare the two outputs line by line."),
                evidence=comparacao(expected.stdout, got.stdout,
                                    self._args(case)),
            )
        if "lines" in case.compare and sorted(got.stdout.splitlines()) \
                != sorted(expected.stdout.splitlines()):
            faltam = sorted(set(expected.stdout.splitlines())
                            - set(got.stdout.splitlines()))
            sobram = sorted(set(got.stdout.splitlines())
                            - set(expected.stdout.splitlines()))
            n_esp = len(expected.stdout.splitlines())
            n_obt = len(got.stdout.splitlines())
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: as soluções não são as esperadas",
                        f"{label}: the solutions are not the expected ones",
                        f"{label} : les solutions ne sont pas celles "
                        "attendues"),
                why=L(f"Esperava {n_esp} linha(s), vieram {n_obt}. A ordem "
                      "não conta; conta cada linha estar lá uma vez.",
                      f"Expected {n_esp} line(s), got {n_obt}. The order "
                      "does not matter; each line being there once does.",
                      f"{n_esp} ligne(s) attendue(s), {n_obt} obtenue(s). "
                      "L'ordre ne compte pas ; chaque ligne présente une "
                      "fois, si."),
                fix=(L("Falta, por exemplo: ", "Missing, for example: ",
                       "Il manque, par exemple : ") + repr(faltam[0][:160])
                     if faltam else
                     L("A mais, por exemplo: ", "Extra, for example: ",
                       "En trop, par exemple : ") + repr(sobram[0][:160])
                     if sobram else
                     L("Há linhas repetidas.", "Some lines are repeated.",
                       "Des lignes sont répétées.")),
                #: Sorted, as they were compared: in the order they came out,
                #: the first difference could be two right lines swapped.
                evidence=comparacao(
                    "\n".join(sorted(expected.stdout.splitlines())),
                    "\n".join(sorted(got.stdout.splitlines())),
                    self._args(case) + L("; linhas por ordem alfabética",
                                         "; lines in alphabetical order",
                                         " ; lignes par ordre alphabétique")),
            )
        if "stderr" in case.compare and got.stderr != expected.stderr:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: mensagens de erro diferentes",
                    f"{label}: different error messages"),
                why=_first_difference(expected.stderr, got.stderr),
                fix=L("O enunciado pede uma mensagem específica.",
                    "The statement asks for a specific message."),
                evidence=comparacao(expected.stderr, got.stderr),
            )
        if "status" in case.compare and got.status != expected.status:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: código de saída errado",
                    f"{label}: wrong exit code"),
                why=L(f"Esperava {expected.status}, veio {got.status}.",
                    f"Expected {expected.status}, got {got.status}."),
                fix=L("O valor que o `main` devolve é o código de saída.",
                    "The value `main` returns is the exit code."),
                evidence=self._args(case),
            )
        return None

    def _execute(self, binary: Path, case: CCase) -> runner.Result:
        script = binary.parent.parent / f"correr-{binary.parent.name}.sh"
        quoted = " ".join(f'"{a}"' for a in case.args)
        script.write_text(f'exec "{binary}" {quoted}\n')
        argv, env = jail.build_command(script, binary.parent)
        return runner.run(
            argv,
            cwd=binary.parent,
            stdin=case.stdin or None,
            timeout=case.timeout,
            env=env, limpo=True,
        )

    @staticmethod
    def _args(case: CCase) -> str:
        if not case.args:
            texto = L("sem argumentos", "no arguments", "sans arguments")
        else:
            texto = L("argumentos: ", "arguments: ", "arguments : ") \
                + " ".join(f'"{a}"' for a in case.args)
        if case.stdin:
            #: Since the rank 03 to 05 exams started reading from input, the
            #: input is part of what you need to know to repeat the case by hand.
            entrada = case.stdin if len(case.stdin) <= 60 \
                else case.stdin[:57] + "..."
            texto += "; " + L("entrada: ", "input: ", "entrée : ") \
                + repr(entrada)
        return texto


def _first_difference(expected: str, got: str) -> str:
    """Where they diverge, with the invisibles made visible.

    The difference is usually a space or a newline, and "expected X, got Y" does
    not show it.
    """
    limit = min(len(expected), len(got))
    index = 0
    while index < limit and expected[index] == got[index]:
        index += 1

    def visible(text: str, position: int) -> str:
        if position >= len(text):
            return L("fim do texto",
                "end of text")
        return {
            " ": L("um espaço",
                "a space"), "\t": L("um tab",
                "a tab"), "\n": L("uma mudança de linha",
                "a newline"),
        }.get(text[position], repr(text[position]))

    if index == limit and len(expected) == len(got):
        return ""
    return (
        L(f"primeira diferença no caractere {index + 1}: "
        f"esperava {visible(expected, index)}, veio {visible(got, index)}",
            f"first difference at character {index + 1}: "
            f"expected {visible(expected, index)}, got {visible(got, index)}")
    )
