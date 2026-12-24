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

import os
import re
import shlex
import shutil
import tempfile
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

from . import criados, jail, runner
from .attribution import (Attributor, findings_from_memory_output,
                          lost_memory)
from .chamada import nome_de_ficheiro
from .corretor import (Dito, acabou_mal, corre_casos, mal_configurado,
                       nao_avaliada, porque_parou, primeira_diferenca)
from .idioma import L
from .shellex import wipe
from .verdict import Fault, Finding, Report, Severity, comparacao

#: `lines` is the stdout as a set of lines, unordered: the statements of
#: `n_queens`, `rip` and `powerset` say «the order of the solutions does not
#: matter», and comparing the stdout verbatim failed whoever got it right in another order.
COMPARABLE = ("stdout", "stderr", "status", "lines")

#: A statement that says which code the program ends with: «devolve 1», «exit
#: with the code 1». `Allowed functions: write, exit` does not say it, and
#: neither does «o codigo ASCII».
_ASKS_STATUS = re.compile(
    r"\b(?:devolv\w+|retorn\w+|return\w*|sai(?:r|a|ndo)?|termin\w+|acab\w+|"
    r"exits?|status)"
    r"(?:\s+(?:com|with|o|the|a|c[oó]digo|code|status|de|erro))*\s+[`(]*-?\d"
    r"|\bc[oó]digo\s+de\s+(?:sa[ií]da|erro|retorno)\b"
    r"|\b(?:exit|return)\s+(?:code|status)\b", re.IGNORECASE)

#: Fields of the `c-2` format that are read and that no tester grades yet. An
#: exercise that uses one is refused, instead of being graded without it.
SEM_MOTOR = ("asked", "hidden_helpers", "norm", "buffer_size")


#: What the compiled answer is called, in the folder where it runs.
PROGRAM = "prog"


@dataclass(frozen=True, slots=True)
class CCase:
    """A scenario: arguments, input, and what to compare."""

    args: tuple[str, ...] = ()
    stdin: str = ""
    compare: tuple[str, ...] = ("stdout", "status")
    name: str = ""
    timeout: float = 10.0
    hidden: bool = False
    """It runs with the exercise's `hidden_main`, and not with `main.c`."""
    files: dict[str, str] = field(default_factory=dict)
    """Files of this case only, over those of `given`."""
    without: tuple[str, ...] = ()
    """Files of `given` that this case does not have: «if it does not open»."""
    creates: tuple[str, ...] = ()
    """Files the program has to leave, with the same bytes as the reference's."""
    buffer_size: int = 0
    """Compiled with `-D BUFFER_SIZE=` this. `0`: without it."""

    def __post_init__(self) -> None:
        unknown = [c for c in self.compare if c not in COMPARABLE]
        if unknown:
            raise ValueError(L(f"não sei comparar {unknown}; use {COMPARABLE}",
                f"I do not know how to compare {unknown}; use {COMPARABLE}"))
        for name in (*self.files, *self.without, *self.creates):
            if not nome_de_ficheiro(name) or name == PROGRAM:
                raise ValueError(L(f"nome de ficheiro que não serve: {name!r}",
                    f"not a usable file name: {name!r}",
                    f"nom de fichier inutilisable : {name!r}"))

    @property
    def own_folder(self) -> bool:
        """Whether it runs in a folder of its own, made for each run."""
        return bool(self.files or self.without or self.creates)


@dataclass(frozen=True, slots=True)
class CAsked:
    """Another file the statement asks for, besides `filename`."""

    name: str
    solution: str
    starter: str = ""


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
    hidden_main: str = ""
    """A second `main.c`, that the student never sees: it calls the same
    functions with other values, so that a table with the outputs of the first
    does not pass. The cases with `hidden` run with it."""
    asked: tuple[CAsked, ...] = ()
    """The other files the statement asks for, in order."""
    hidden_helpers: bool = False
    """A visible symbol the reference does not have fails: the statement asks
    for `static`."""
    norm: bool = False
    """The Norm counts."""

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
        self._check_later_fields()

    def _check_later_fields(self) -> None:
        """What came with `c-2`: it fits together, and there is a tester."""
        given = self.given or {}
        hidden = any(case.hidden for case in self.cases)
        if hidden != bool(self.hidden_main.strip()):
            raise ValueError(L(
                f"{self.id}: 'hidden_main' e os casos com 'hidden' andam juntos",
                f"{self.id}: 'hidden_main' and the cases with 'hidden' go "
                "together",
                f"{self.id} : 'hidden_main' et les cas avec 'hidden' vont "
                "ensemble"))
        if hidden and not self.has_main:
            raise ValueError(L(
                f"{self.id}: 'hidden_main' precisa de um `main.c` em 'given'",
                f"{self.id}: 'hidden_main' needs a `main.c` in 'given'",
                f"{self.id} : 'hidden_main' demande un `main.c` dans 'given'"))
        for case in self.cases:
            #: Without this, a case would be about something that never happens.
            if wrong := [n for n in case.without if n not in given]:
                raise ValueError(L(
                    f"{self.id}: 'without' fala de {wrong}, que não vem em "
                    "'given'",
                    f"{self.id}: 'without' names {wrong}, which 'given' does "
                    "not have",
                    f"{self.id} : 'without' cite {wrong}, absent de 'given'"))
        names = [a.name for a in self.asked]
        for name in names:
            if (not re.fullmatch(r"[A-Za-z0-9_][\w.+-]*\.[ch]", name, re.ASCII)
                    or names.count(name) > 1 or name in given
                    or name == self.filename):
                raise ValueError(L(
                    f"{self.id}: nome que não serve em 'asked': {name!r}",
                    f"{self.id}: not a usable name in 'asked': {name!r}",
                    f"{self.id} : nom inutilisable dans 'asked' : {name!r}"))
        used = [f for f in SEM_MOTOR if getattr(self, f, None)
                or any(getattr(c, f, None) for c in self.cases)]
        if used:
            said = ", ".join(f"'{f}'" for f in used)
            raise ValueError(L(
                f"{self.id}: esta versão do ft42 ainda não corrige {said}",
                f"{self.id}: this version of ft42 does not grade {said} yet",
                f"{self.id} : cette version de ft42 ne corrige pas encore "
                f"{said}"))

    @property
    def has_main(self) -> bool:
        """Whether the statement provides the `main`, or the person has to write it."""
        return "main.c" in (self.given or {})

    @property
    def asks_status(self) -> bool:
        """Whether the exit code is part of what the statement asks for.

        With the `main` given, the code comes from it, and there is nothing of
        the person's own in it to forgive.
        """
        return self.has_main or bool(_ASKS_STATUS.search(self.statement))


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


def _other_main() -> str:
    """What a failure of a hidden case has to say: the error may be in a file
    the student does not have, and looking in their `main.c` is no use."""
    return " " + L(
        "Este caso corre com outro `main.c`, que não vês: chama a mesma função "
        "com outros valores.",
        "This case runs with another `main.c`, that you do not see: it calls "
        "the same function with other values.",
        "Ce cas utilise un autre `main.c`, que tu ne vois pas : il appelle la "
        "même fonction avec d'autres valeurs.")


def _unlinked(log: str) -> Finding:
    """The answer compiled and does not link with the hidden `main.c`."""
    missing = sorted(set(re.findall(
        r"undefined reference to [`'\"](\w+)|\"_(\w+)\", referenced from",
        log)))
    names = ", ".join(f"`{a or b}`" for a, b in missing)
    if names:
        return Finding(
            severity=Severity.BLOCKER,
            title=L(f"Falta uma função pedida: {names}",
                    f"A function the statement asks for is missing: {names}",
                    f"Il manque une fonction demandée : {names}"),
            why=L("O teu ficheiro compila, mas não a tem visível.",
                  "Your file compiles, but does not have it visible.",
                  "Ton fichier compile, mais ne l'a pas de visible.")
            + _other_main(),
            fix=L("Confirma o nome no enunciado, e que não a escreveste "
                  "`static`.",
                  "Check the name in the statement, and that you did not make "
                  "it `static`.",
                  "Vérifie le nom dans l'énoncé, et que tu ne l'as pas mise "
                  "en `static`."),
        )
    #: A name of the answer that the hidden file also uses, no space, no time:
    #: nothing the student could have known.
    return mal_configurado(
        L("Segundo `main.c`", "Second `main.c`", "Second `main.c`"),
        ValueError(log[:600] or L("a ligação não acabou",
                                  "the link did not finish",
                                  "l'édition de liens n'a pas fini")),
        L("Não conta contra ti: o teu código compila com o `main.c` dado.",
          "It does not count against you: your code compiles with the given "
          "`main.c`.",
          "Cela ne compte pas contre toi : ton code compile avec le `main.c` "
          "donné."))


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


#: Of a report, the first function: the one that touched the memory.
_WHO_READ = re.compile(
    r"READ of size (?P<size>\d+).*?#0 0x[0-9a-f]+ in "
    r"(?:__interceptor_|__isoc99_|___)?(?P<func>\w+)", re.DOTALL)
#: It read up to the end of the block and went on, and not from a lost pointer.
_WENT_ON = re.compile(r"\b0 bytes (?:after|to the right of) "
                      r"|overflows this variable")
_READS_TEXT = re.compile(
    r"v?(?:f|s|sn|d)?printf(?:_common)?|f?puts|str(?:n?len|n?cmp|n?cpy|n?cat"
    r"|n?dup|n?casecmp|r?chr|str|c?spn|pbrk|tol|toll)|ato(?:i|l|ll)")


def _case_of(title: str) -> str:
    """The end of a memory finding's title, where its case is."""
    return title[title.rfind(" ("):]


def _left_for_the_answer() -> tuple[str, str]:
    """Why and what to do about a block the exercise's `main` allocated, and
    the answer had to free."""
    return (
        L("O `main.c` do exercício reservou esta memória e entregou-a à tua "
          "resposta, que tinha de a libertar. Com a solução de referência não "
          "fica nada por libertar.",
          "The exercise's `main.c` allocated this memory and handed it to your "
          "answer, which had to free it. With the reference solution nothing "
          "is left.",
          "Le `main.c` de l'exercice a alloué cette mémoire et l'a donnée à ta "
          "réponse, qui devait la libérer. Avec la solution de référence, il "
          "ne reste rien."),
        L("Faz um `free` a tudo o que o enunciado manda libertar, também ao "
          "último e no caso vazio.",
          "Call `free` on everything the statement wants freed, the last one "
          "and the empty case too.",
          "Appelle `free` sur tout ce que l'énoncé demande de libérer, le "
          "dernier et le cas vide aussi."))


def _outside_the_answer(finding: Finding, has_lists: bool) -> tuple[str, str]:
    """Why and what to do about an error in a file of the exercise, or in the
    libc, that the reference does not cause.

    What is missing is only named when the report shows it.
    """
    where = Path(finding.file or "").name
    why = L(
        f"A saída estava certa, mas houve um erro em `{where}`, que é do "
        "exercício, ao usar o que a tua resposta lhe deu. Com a solução de "
        "referência, o mesmo ficheiro corre sem erro.",
        f"The output was right, but there was an error in `{where}`, which "
        "belongs to the exercise, while using what your answer gave it. With "
        "the reference solution, the same file runs without errors.",
        f"La sortie était juste, mais une erreur est survenue dans `{where}`, "
        "qui appartient à l'exercice, en utilisant ce que ta réponse lui a "
        "donné. Avec la solution de référence, ce même fichier tourne sans "
        "erreur.") if where.endswith((".c", ".h")) else L(
        "A saída estava certa, mas o programa acede a memória que não é dele, "
        "numa função que a tua resposta chamou. Com a solução de referência "
        "isso não acontece.",
        "The output was right, but the program touches memory that is not its "
        "own, in a function your answer called. With the reference solution "
        "that does not happen.",
        "La sortie était juste, mais le programme touche une mémoire qui n'est "
        "pas la sienne, dans une fonction appelée par ta réponse. Avec la "
        "solution de référence, cela n'arrive pas.")
    read = _WHO_READ.search(finding.evidence)
    if read and _WENT_ON.search(finding.evidence):
        #: One byte alone may be a pointer that already came at the end.
        if _READS_TEXT.fullmatch(read["func"]) and int(read["size"]) > 1:
            return why + " " + L(
                "Uma função que lê texto passou do fim dele: falta o "
                "terminador.",
                "A function that reads text went past its end: the terminator "
                "is missing.",
                "Une fonction qui lit du texte a dépassé sa fin : il manque le "
                "terminateur."), L(
                "Acaba o texto com `'\\0'` depois do último caractere, e "
                "reserva um byte para ele.",
                "End the text with `'\\0'` after the last character, and leave "
                "one byte for it.",
                "Termine le texte par `'\\0'` après le dernier caractère, et "
                "réserve un octet pour lui.")
        if has_lists and read["size"] == "8" and where == "main.c":
            return why + " " + L(
                "Leu um ponteiro a mais, logo a seguir ao fim da tua lista.",
                "It read one pointer too many, right after the end of your "
                "list.",
                "Il a lu un pointeur de trop, juste après la fin de ta "
                "liste."), L(
                "Uma lista de ponteiros acaba com `NULL`: reserva mais uma "
                "posição e põe-no lá.",
                "A list of pointers ends with `NULL`: allocate one more place "
                "and put it there.",
                "Une liste de pointeurs finit par `NULL` : réserve une place "
                "de plus et mets-le.")
    return why, L(
        "Vê o que devolves e o que escreves nos argumentos: está tudo "
        "preenchido até ao fim, e o ponteiro ainda é válido?",
        "Look at what you return and what you write in the arguments: is it "
        "all filled in up to the end, and is the pointer still valid?",
        "Regarde ce que tu renvoies et ce que tu écris dans les arguments : "
        "tout est-il rempli jusqu'au bout, et le pointeur est-il encore "
        "valide ?")


def _say_status(report: Report, got: int, expected: int) -> None:
    """Notes down, once, an exit code nobody asked for: a pass says nothing
    about it."""
    if any(u.phase == "status" for u in report.unchecked):
        return
    report.leave_out(
        "status",
        L(f"o código de saída: o teu programa saiu com {got}",
          f"the exit code: your program exited with {got}",
          f"le code de sortie : ton programme est sorti avec {got}"),
        L(f"o enunciado não diz qual deve ser; a referência sai com "
          f"{expected}",
          f"the statement does not say which one; the reference exits with "
          f"{expected}",
          f"l'énoncé ne dit pas lequel ; la référence sort avec {expected}"),
    )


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
                report.add(nao_avaliada(refusal))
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

        programs = {False: (reference.binary, student.binary)}
        if self.exercise.hidden_main:
            hidden = self._with_hidden_main(root)
            if isinstance(hidden, Finding):
                report.add(hidden)
                return report
            programs[True] = hidden

        def check(case: CCase, label: str) -> Finding | None:
            finding = self._check_case(case, label, *programs[case.hidden],
                                       report)
            if finding and case.hidden and finding.fault.blames_student:
                return replace(finding, why=finding.why + _other_main())
            return finding

        corre_casos(report, self.exercise.cases, check)

        #: Only after passing: it is not worth running the sanitizer over code
        #: already known to give the wrong output.
        if report.passed_cases == report.total_cases:
            before = len(report.findings)
            self._check_memory(code, root, report)
            report.findings[before:] = [
                self._name_main(f) for f in report.findings[before:]]
        return report

    def _name_main(self, finding: Finding) -> Finding:
        """A memory error of a hidden case says which `main.c` it ran with."""
        hidden = {c.name or L(f"caso {i}", f"case {i}")
                  for i, c in enumerate(self.exercise.cases, start=1)
                  if c.hidden}
        if _case_of(finding.title)[2:-1] not in hidden:
            return finding
        return replace(finding, why=finding.why + _other_main())

    def _object(self, workdir: Path, name: str) -> Path | None:
        """The answer of that folder, compiled and not linked."""
        objeto = workdir / name
        compiled = runner.compile_c(
            [workdir / self.exercise.filename],
            objeto,
            cwd=workdir,
            include_dirs=[workdir],
            extra_flags=["-c"],
        )
        return objeto if compiled.ok else None

    def _with_hidden_main(self, root: Path) -> tuple[Path, Path] | Finding:
        """The reference and the answer, linked with the hidden `main.c`.

        Each answer is compiled without it at hand (it could `#include` it),
        and the programs run in a folder that does not have it.
        """
        made = root / "hidden"
        self._write_given(made)
        (made / "main.c").write_text(self.exercise.hidden_main)
        main = runner.compile_c(
            [made / "main.c"], made / "main.o", cwd=made, include_dirs=[made],
            extra_flags=["-c", *_few_errors()], jaula=made)
        programs = []
        for side, name in (("ref", "referencia.o"), ("usr", "objeto.o")):
            objeto = root / side / name
            #: It is there when the statement declares the allowed functions.
            if main.ok and not objeto.exists():
                self._object(root / side, name)
            folder = root / f"hidden-{side}"
            self._write_given(folder)
            linked = main if not main.ok else runner.compile_c(
                [objeto, made / "main.o"], folder / PROGRAM, cwd=folder,
                jaula=folder, so_leitura=(root / side, made), libs=["-lm"])
            if not linked.ok and side == "ref":
                return mal_configurado(
                    L("Segundo `main.c`", "Second `main.c`", "Second `main.c`"),
                    ValueError(linked.log[:1200]),
                    L("Isto é um bug do ft42. O teu código não foi avaliado.",
                      "This is a bug in ft42. Your code was not evaluated.",
                      "C'est un bug de ft42. Ton code n'a pas été évalué."))
            if not linked.ok:
                return _unlinked(linked.log)
            programs.append(linked.binary)
        #: Where there is no box, an answer could look for it.
        wipe(made)
        return programs[0], programs[1]

    def _write_given(self, folder: Path, case: CCase | None = None) -> None:
        """What a program finds in the folder where it runs. No `main.c`: it is
        for compiling."""
        folder.mkdir()
        without = case.without if case else ()
        files = {n: c for n, c in (self.exercise.given or {}).items()
                 if n != "main.c" and n not in without}
        for name, content in {**files, **(case.files if case else {})}.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(content)

    def _place(self, binary: Path, case: CCase) -> Path:
        """The program in the folder where this case runs.

        Without files of its own, where it was compiled. With them, in one
        remade for each run and with the same path for both sides: what the
        reference created would be there for the answer.
        """
        if not case.own_folder:
            return binary
        folder = binary.parent.parent / "caso"
        wipe(folder)
        self._write_given(folder, case)
        #: Not a copy: while another grading starts a process, a file just
        #: written is still open there, and running it is «text file busy».
        os.link(binary, folder / PROGRAM)
        return folder / PROGRAM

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
        reference_leaks = any(t.startswith(lost_memory())
                              for t in da_referencia)
        #: The cases where the exercise's own files touch memory they should
        #: not: there, an error outside the answer says nothing about it.
        broken_cases = {_case_of(t) for t in da_referencia
                        if not t.startswith(lost_memory())}
        #: Failures first: a warning of an earlier case would hide one.
        for achado in sorted(do_aluno,
                             key=lambda a: not a.severity.is_failure):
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
                why, fix = ((achado.why, achado.fix)
                            if achado.fault.blames_student
                            else _left_for_the_answer())
                report.add(Finding(
                    severity=Severity.FAIL,
                    title=achado.title,
                    why=why,
                    fix=fix,
                    evidence=achado.evidence,
                ))
                return
            if not achado.fault.blames_student \
                    and _case_of(achado.title) in broken_cases:
                continue
            #: Undefined behaviour arrives as a warning; it only counts as a
            #: failure in the exercises whose very subject is avoiding it.
            if achado.severity.is_failure or self.exercise.undefined_fails:
                gravidade = Severity.FAIL
            else:
                gravidade = achado.severity
            if gravidade.is_failure and not achado.fault.blames_student:
                #: The reference goes through these same files, in this same
                #: case, and nothing happens: what differs is the answer.
                why, fix = _outside_the_answer(
                    achado, "**" in self.exercise.solution)
                report.add(Finding(
                    severity=gravidade,
                    title=achado.title,
                    why=why,
                    fix=fix,
                    evidence=achado.evidence,
                ))
                return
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
        encontrados: list[Finding] = []
        vistos: set[str] = set()
        for hidden in sorted({c.hidden for c in self.exercise.cases}):
            self._memory_with(code, root / (pasta + "-hidden" * hidden),
                              hidden, encontrados, vistos)
        return encontrados

    def _memory_with(self, code: str, asan_dir: Path, hidden: bool,
                     encontrados: list[Finding], vistos: set[str]) -> None:
        """The findings of the cases of one of the two `main.c`."""
        asan_dir.mkdir(parents=True, exist_ok=True)
        for name, content in (self.exercise.given or {}).items():
            (asan_dir / name).write_text(content)
        resposta = asan_dir / self.exercise.filename
        resposta.write_text(code if code.endswith("\n") else code + "\n")

        sources = [resposta]
        if hidden:
            #: In a folder of its own: the answer does not `#include` it.
            sources.append(asan_dir / "hidden" / "main.c")
            sources[1].parent.mkdir()
            sources[1].write_text(self.exercise.hidden_main)
        elif self.exercise.has_main:
            sources.append(asan_dir / "main.c")
        compiled = runner.compile_c(
            sources, asan_dir / "prog", cwd=asan_dir,
            include_dirs=[asan_dir], sanitize=True, timeout=90.0,
            libs=["-lm"], jaula=asan_dir,
        )
        if not compiled.ok:
            #: Not compiling **with** the sanitizer is not a finding against the
            #: student: the normal compilation already passed and the cases already ran.
            return
        if hidden:
            sources[1].unlink()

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
        for index, case in enumerate(self.exercise.cases, start=1):
            if case.hidden != hidden:
                continue
            program = self._place(asan_dir / "prog", case)
            result = runner.run(
                [program, *case.args], cwd=program.parent,
                stdin=case.stdin or None, timeout=case.timeout,
                #: No RLIMIT_AS (ASan reserves TB of address space and would
                #: die); the memory cap is the `hard_rss_limit_mb`.
                jaula=program.parent, limites=runner.SEM_LIMITE_DE_MEMORIA,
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
                    file=achado.file,
                    evidence=achado.evidence,
                ))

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
        objeto = self._object(workdir, "referencia.o")
        if objeto is None:
            return None
        permitted = {f.strip() for f in self.exercise.allowed if f.strip()}
        return permitted | set(external_symbols(objeto))

    def _check_allowed(
        self, workdir: Path, permitted: set[str] | None, ref_dir: Path
    ) -> Finding | None:
        """Checks the student's external functions against the accepted set."""
        if permitted is None:
            return None
        objeto = self._object(workdir, "objeto.o")
        if objeto is None:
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
        self, case: CCase, label: str, ref: Path, usr: Path, report: Report
    ) -> Finding | None:
        ref = self._place(ref, case)
        expected = self._execute(ref, case)
        wanted = criados.le_todos(ref.parent, case.creates)
        if acabou_mal(expected):
            return Finding(
                severity=Severity.BLOCKER,
                title=L(f"{label}: a referência rebentou",
                    f"{label}: the reference crashed"),
                fault=Fault.EXERCISE,
                why=expected.diagnosis,
                fix=L("Isto é um bug do ft42.",
                    "This is a bug in ft42."),
            )

        if broken := criados.referencia_sem_ficheiro(wanted):
            return mal_configurado(
                label, ValueError(broken),
                L("Isto é um bug do ft42. O teu código não foi avaliado.",
                  "This is a bug in ft42. Your code was not evaluated.",
                  "C'est un bug de ft42. Ton code n'a pas été évalué."))

        usr = self._place(usr, case)
        got = self._execute(usr, case)
        finding = self._stopped(case, label, expected, got)
        if finding is not None:
            return finding

        finding = self._compare(case, label, expected, got) \
            or self._compare_created(case, label, wanted, usr.parent)
        if finding is not None:
            finding = replace(finding, why=runner.com_talvez(finding.why, got))
        elif "status" in case.compare and got.status != expected.status:
            _say_status(report, got.status, expected.status)
        return finding

    def _stopped(
        self, case: CCase, label: str, expected: runner.Result,
        got: runner.Result,
    ) -> Finding | None:
        args = self._args(case)
        return porque_parou(
            expected, got,
            espaco=Dito(
                L(f"{label}: o teu programa passou o limite de espaço",
                  f"{label}: your program went over the space limit",
                  f"{label} : ton programme a dépassé la limite d'espace"),
                evidence=args),
            tempo=Dito(
                L(f"{label}: o teu programa não terminou",
                  f"{label}: your program did not finish"),
                L("Procura um ciclo cuja condição nunca fica falsa.",
                  "Look for a loop whose condition never becomes false."),
                evidence=args),
            sinal=Dito(
                L(f"{label}: o teu programa foi terminado por "
                  f"SIG{got.signal_name}",
                  f"{label}: your program was killed by "
                  f"SIG{got.signal_name}"),
                L("Compila com `-fsanitize=address -g` e corre outra vez: "
                  "o sanitizer diz a linha exacta.",
                  "Compile with `-fsanitize=address -g` and run it again: "
                  "the sanitizer gives the exact line."),
                evidence=args),
            escrita=Dito(
                L(f"{label}: o teu programa não para de escrever",
                  f"{label}: your program never stops writing",
                  f"{label} : ton programme n'arrête pas d'écrire"),
                L("Procura um ciclo cuja condição nunca fica falsa.",
                  "Look for a loop whose condition never becomes false.",
                  "Cherche une boucle dont la condition ne devient jamais "
                  "fausse."),
                evidence=args),
        )

    def _compare(
        self, case: CCase, label: str, expected: runner.Result,
        got: runner.Result,
    ) -> Finding | None:
        if "stdout" in case.compare and got.stdout != expected.stdout:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: saída diferente do esperado",
                    f"{label}: output differs from what was expected"),
                why=primeira_diferenca(expected.stdout, got.stdout),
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
                why=primeira_diferenca(expected.stderr, got.stderr),
                fix=L("O enunciado pede uma mensagem específica.",
                    "The statement asks for a specific message."),
                evidence=comparacao(expected.stderr, got.stderr),
            )
        if "status" in case.compare and got.status != expected.status \
                and self.exercise.asks_status:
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

    def _compare_created(
        self, case: CCase, label: str, wanted: dict[str, criados.Criado],
        folder: Path,
    ) -> Finding | None:
        finding = criados.compara(wanted, criados.le_todos(folder, case.creates))
        if finding is None:
            return None
        return replace(
            finding, title=f"{label}: {finding.title}",
            evidence="\n".join(filter(None, [self._args(case),
                                              finding.evidence])))

    def _execute(self, binary: Path, case: CCase) -> runner.Result:
        script = binary.parent.parent / f"correr-{binary.parent.name}.sh"
        #: Never by hand: between double quotes, a backtick or a `$` in an
        #: argument was read by the shell, and the two sides failed alike.
        script.write_text(
            f"exec {shlex.join([str(binary), *case.args])}\n")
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
                + " ".join(
                    shlex.quote(a) if re.search(r'[`$"\\]', a) else f'"{a}"'
                    for a in case.args)
        if case.stdin:
            #: Since the rank 03 to 05 exams started reading from input, the
            #: input is part of what you need to know to repeat the case by hand.
            entrada = case.stdin if len(case.stdin) <= 60 \
                else case.stdin[:57] + "..."
            texto += "; " + L("entrada: ", "input: ", "entrée : ") \
                + repr(entrada)
        for nome, conteudo in case.files.items():
            texto += "; " + L("ficheiro", "file", "fichier") + f" {nome}: " \
                + repr(conteudo if len(conteudo) <= 200
                       else conteudo[:197] + "...")
        if case.without:
            texto += "; " + L("sem o ficheiro ", "without the file ",
                              "sans le fichier ") + ", ".join(case.without)
        return texto
