"""Oracle for Python exercises.

The same idea as `cex.py`, with three differences that come from the language:

1. **There is no compilation, but there is syntax.** A `.py` with a syntax error
   only fails when read, and the interpreter's message is more useful than
   anything I could write. So it is checked first with `ast.parse`, to tell
   "not valid Python" from "runs and gives the wrong result".

2. **Forbidden `import`s are checked with the `ast`, not with regular
   expressions.** A `grep` for `import json` catches the word in a comment or a
   string, and does not catch `__import__("json")` nor
   `from json import loads`. The `ast` sees the real structure.

3. **Each side runs in its own process**, as in the rest of ft42 — here not
   because of buffers, but because a `sys.exit()` or an `input()` hung in the
   student's answer cannot take the evaluator down with it.
"""

from __future__ import annotations

import ast
import shlex
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import jail, runner
from .content import DEFAULT_PACKS
from .curriculum import Item, Level
from .idioma import L
from .toml import tomllib
from .verdict import Fault, Finding, Report, Severity

#: Time per case. Generous: a badly-written loop should time out, not a
#: legitimate exercise on a slow machine.
CASE_TIMEOUT = 10.0


class PyPackError(Exception):
    """An error in a Python pack's content."""


@dataclass(frozen=True, slots=True)
class PyCase:
    """A test case: arguments and input."""

    args: tuple[str, ...] = ()
    stdin: str = ""
    name: str = ""

    def label(self) -> str:
        if self.name:
            return self.name
        partes = []
        if self.args:
            partes.append(" ".join(self.args))
        if self.stdin:
            primeira = self.stdin.splitlines()[0] if self.stdin.strip() else ""
            partes.append(f"stdin: {primeira[:30]}")
        return " · ".join(partes) or L("sem argumentos",
            "no arguments")


@dataclass(frozen=True, slots=True)
class PyExercise:
    """A Python exercise."""

    id: str
    title: str
    level: Level
    """The level, as a `Level` and not as an `int`.

    The screens do `exercise.level.value`, and storing an `int` here burst with
    `AttributeError` on opening the exercise -- caught by walking the track in
    the real app, not in the tests, because the tests compared `Level.BASE <=
    nivel` and an `int` satisfies that.
    """
    statement: str
    solution: str
    filename: str
    cases: tuple[PyCase, ...]
    given: dict[str, str] = field(default_factory=dict)
    hints: tuple[str, ...] = ()
    explanation: str = ""
    requires: tuple[str, ...] = ()
    teaches: tuple[str, ...] = ()
    allowed_imports: tuple[str, ...] | None = None
    """Allowed modules. `None` = no check; `()` = none."""

    reveal_after: int = 3
    """Failures before the solution appears. `0` turns off revealing.

    The screens and `guidance_for` read this field on any exercise, from any
    track. It was missing here, and the first Python exercise submitted in the
    real app burst with `AttributeError` -- a new track has to meet the same
    contract as the other three, and there is now a test that compares the fields.
    """
    starter: str = ""
    """The file you start with in `ft42 rendu`, if the exercise provides one."""

    @property
    def has_main(self) -> bool:
        return any(n.endswith(".py") for n in self.given)


# ---------------------------------------------------------------------------
#  Static analysis
# ---------------------------------------------------------------------------


def syntax_error(source: str) -> str:
    """The interpreter's message, or empty if the code is valid.

    `ast.parse` gives the same diagnosis running the file would, but without
    running it — and that matters, because an exercise with `input()` and no
    input would block.
    """
    try:
        ast.parse(source)
    except SyntaxError as exc:
        linha = L(f"linha {exc.lineno}",
            f"line {exc.lineno}") if exc.lineno else "?"
        texto = (exc.text or "").rstrip()
        aponta = ""
        if exc.text and exc.offset:
            aponta = "\n  " + " " * (exc.offset - 1) + "^"
        return f"{exc.msg} ({linha})\n  {texto}{aponta}"
    except ValueError as exc:
        # A file with null bytes, for example.
        return str(exc)
    return ""


def imported_modules(source: str) -> set[str]:
    """Which modules the code imports, by structure and not by text.

    Catches the four forms: `import x`, `import x.y`, `from x import y`, and
    `__import__("x")`. A `grep` caught the first and missed the other three —
    and caught the word inside a comment.

    From `import a.b` it keeps `a`, which is what matters: forbidding `os` has to
    forbid `os.path`.
    """
    try:
        arvore = ast.parse(source)
    except (SyntaxError, ValueError):
        return set()

    encontrados: set[str] = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            for alias in no.names:
                encontrados.add(alias.name.split(".")[0])
        elif isinstance(no, ast.ImportFrom):
            if no.level:
                continue  # relative import: not an external module
            if no.module:
                encontrados.add(no.module.split(".")[0])
        elif isinstance(no, ast.Call):
            alvo = no.func
            if isinstance(alvo, ast.Name) and alvo.id == "__import__":
                if no.args and isinstance(no.args[0], ast.Constant):
                    valor = no.args[0].value
                    if isinstance(valor, str):
                        encontrados.add(valor.split(".")[0])
    return encontrados


# ---------------------------------------------------------------------------
#  Evaluation
# ---------------------------------------------------------------------------


class PyRunner:
    """Evaluates an answer against the reference solution."""

    def __init__(self, exercise: PyExercise) -> None:
        self.exercise = exercise

    def check(self, answer: str) -> Report:
        ex = self.exercise
        report = Report(target=ex.id)

        if not answer.strip():
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L("O ficheiro está vazio",
                    "The file is empty"),
                why=L("Não há nada para avaliar.",
                    "There is nothing to evaluate."),
                fix=L("Escreve o exercício e submete outra vez.",
                    "Write the exercise and submit again."),
            ))
            return report

        erro = syntax_error(answer)
        if erro:
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L("Não é Python válido",
                    "It is not valid Python"),
                why=L("O interpretador não consegue ler o ficheiro.",
                    "The interpreter cannot read the file."),
                fix=L("A mensagem diz a linha. Erros de sintaxe apontam muitas "
                    "vezes para a linha **seguinte** à do problema real: um "
                    "parêntesis que não fechou só dá erro mais à frente.",
                    "The message gives the line. Syntax errors often point to the "
                    "line **after** the real problem: a bracket that was not closed "
                    "only errors further down."),
                evidence=erro,
            ))
            return report

        proibido = self._forbidden(answer)
        if proibido:
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L(f"Módulo não permitido: {', '.join(sorted(proibido))}",
                    f"Module not allowed: {', '.join(sorted(proibido))}"),
                why=L("Este exercício existe para escreveres a lógica, não para a "
                    "importares.",
                    "This exercise exists for you to write the logic, not to import it."),
                fix=(L("Módulos permitidos: " + ", ".join(ex.allowed_imports),
                    "Allowed modules: " + ", ".join(ex.allowed_imports)))
                    if ex.allowed_imports else L("Este exercício não permite "
                    "nenhum import.",
                        "This exercise allows no import."),
            ))
            return report

        return self._compare(answer, report)

    # -- parts -------------------------------------------------------------

    def _forbidden(self, answer: str) -> set[str]:
        ex = self.exercise
        if ex.allowed_imports is None:
            return set()
        #: What the reference itself imports is always allowed: if the solution
        #: needs `sys`, requiring the student not to use it is requiring the impossible.
        permitido = set(ex.allowed_imports) | imported_modules(ex.solution)
        return imported_modules(answer) - permitido

    def _compare(self, answer: str, report: Report) -> Report:
        ex = self.exercise
        passados = 0
        work = Path(tempfile.mkdtemp(prefix="ft42-py-"))
        try:
            return self._run_cases(ex, answer, work, report)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def _run_cases(
        self, ex: PyExercise, answer: str, work: Path, report: Report
    ) -> Report:
        passados = 0
        for caso in ex.cases:
            esperado = self._run(ex.solution, caso, work)
            if esperado is None:
                report.add(Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"A referência não corre: {caso.label()}",
                        f"The reference does not run: {caso.label()}"),
                    fault=Fault.EXERCISE,
                    why=L("Isto é um bug do exercício, não do teu código.",
                        "This is a bug in the exercise, not in your code."),
                    fix=L("Não conta contra ti.",
                        "It does not count against you."),
                ))
                return report

            obtido = self._run(answer, caso, work)
            if obtido is None:
                report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"Não terminou: {caso.label()}",
                        f"It did not finish: {caso.label()}"),
                    why=L("Um ciclo infinito, ou um `input()` à espera de "
                        "entrada que não existe.",
                        "An infinite loop, or an `input()` waiting for input that does "
                        "not exist."),
                    fix=L("Confirma que a variável do ciclo muda em todos os "
                        "caminhos.",
                        "Check that the loop variable changes on every path."),
                ))
                return report

            divergencia = self._diff(esperado, obtido)
            if divergencia:
                titulo, porque, prova = divergencia
                report.add(Finding(
                    severity=Severity.FAIL,
                    title=f"{titulo}: {caso.label()}",
                    why=porque,
                    fix=L("Corre o teu ficheiro à mão com estes argumentos e "
                        "compara linha a linha.",
                        "Run your file by hand with these arguments and compare line by "
                        "line."),
                    evidence=prova,
                ))
                return report
            passados += 1

        report.passed_cases = passados
        report.total_cases = len(ex.cases)
        return report

    def _run(
        self, codigo: str, caso: PyCase, work: Path
    ) -> runner.Result | None:
        """Runs a program in a freshly-prepared folder.

        The reference and the answer run **on the same path**, but each in a
        folder remade from scratch: before they shared the folder, and an
        exercise that creates a file with `O_EXCL` (or appends to one) gave the
        answer what the reference had left. The identical path keeps correct the
        exercises that print the folder they are in.

        The launcher stays **outside** the folder: a student's `os.listdir()`
        does not see it, nor does it see the reference.
        """
        pasta = work / "caso"
        shutil.rmtree(pasta, ignore_errors=True)
        pasta.mkdir()
        for nome, conteudo in self.exercise.given.items():
            (pasta / nome).write_text(conteudo)
        script = pasta / self.exercise.filename
        script.write_text(codigo)
        lanca = work / "lanca.sh"
        #: Single shell quotes, not double: with `"$(whoami)"` bash ran the
        #: command before Python saw the argument.
        citado = " ".join(shlex.quote(a) for a in caso.args)
        lanca.write_text(
            f"exec python3 {shlex.quote(str(script))} {citado}\n")
        argv, env = jail.build_command(lanca, pasta)
        resultado = runner.run(
            argv, cwd=pasta, stdin=caso.stdin,
            timeout=CASE_TIMEOUT, env=env, limpo=True,
        )
        if resultado.timed_out or resultado.crashed:
            return None
        return resultado

    def _diff(
        self, esperado: runner.Result, obtido: runner.Result
    ) -> tuple[str, str, str] | None:
        if esperado.stdout != obtido.stdout:
            return (
                L("Saída diferente",
                    "Different output"),
                L("O que imprimes não é o que se espera.",
                    "What you print is not what is expected."),
                f"esperado:\n{self._mostra(esperado.stdout)}\n"
                f"--- obtido:\n{self._mostra(obtido.stdout)}",
            )
        if esperado.status != obtido.status:
            return (
                L("Código de saída diferente",
                    "Different exit code"),
                L(f"esperado {esperado.status}, obtido {obtido.status}. "
                "Um erro tem de sair com código diferente de zero.",
                    f"expected {esperado.status}, got {obtido.status}. "
                    "An error must exit with a non-zero code."),
                #: The end and not the start: a traceback's last line is the one
                #: that says what went wrong.
                (obtido.stderr or "").strip()[-600:],
            )
        #: stderr is compared by **empty or non-empty**, not by text: the error
        #: messages are the writer's choice, and requiring the exact phrase
        #: would turn the exercise into a guessing game.
        if bool(esperado.stderr.strip()) != bool(obtido.stderr.strip()):
            if esperado.stderr.strip():
                return (
                    L("Falta a mensagem de erro",
                        "The error message is missing"),
                    L("A referência escreve no stderr neste caso e o teu código "
                    "não.",
                        "The reference writes to stderr in this case and your code does not."),
                    L(f"a referência escreveu: "
                    f"{esperado.stderr.strip()[:200]!r}",
                        f"the reference wrote: "
                        f"{esperado.stderr.strip()[:200]!r}"),
                )
            return (
                L("Mensagem de erro a mais",
                    "Extra error message"),
                L("A referência não escreve nada no stderr neste caso.",
                    "The reference writes nothing to stderr in this case."),
                L(f"escreveste: {obtido.stderr.strip()[:200]!r}",
                    f"you wrote: {obtido.stderr.strip()[:200]!r}"),
            )
        return None

    @staticmethod
    def _mostra(texto: str) -> str:
        if not texto:
            return L("  (nada)",
                "  (nothing)")
        linhas = texto.splitlines()[:10]
        return "\n".join(f"  {linha!r}" for linha in linhas)


# ---------------------------------------------------------------------------
#  Loading the packs
# ---------------------------------------------------------------------------


def load_exercises(path: Path) -> list[PyExercise]:
    with open(path, "rb") as handle:
        data = tomllib.load(handle)

    encontrados: list[PyExercise] = []
    for bloco in data.get("exercise", []):
        ident = bloco.get("id", "?")
        try:
            encontrados.append(_one(bloco))
        except PyPackError as exc:
            raise PyPackError(L(f"{path.name}, exercício {ident!r}: {exc}",
                f"{path.name}, exercise {ident!r}: {exc}")) from exc
    return encontrados


def _one(bloco: dict) -> PyExercise:
    def texto(chave: str, obrigatorio: bool = True) -> str:
        valor = bloco.get(chave, "")
        if not isinstance(valor, str):
            raise PyPackError(L(f"'{chave}' tem de ser texto",
                f"'{chave}' must be text"))
        if obrigatorio and not valor.strip():
            raise PyPackError(L(f"falta '{chave}'",
                f"'{chave}' is missing"))
        return valor

    def lista(chave: str) -> tuple[str, ...]:
        valor = bloco.get(chave, [])
        if not isinstance(valor, list) or not all(
                isinstance(x, str) for x in valor):
            raise PyPackError(L(f"'{chave}' tem de ser uma lista de texto",
                f"'{chave}' must be a list of text"))
        return tuple(valor)

    cru = bloco.get("level")
    if isinstance(cru, bool) or not isinstance(cru, int):
        raise PyPackError(L("'level' tem de ser um inteiro 0..5",
            "'level' must be an integer 0..5"))
    try:
        nivel = Level(cru)
    except ValueError as exc:
        raise PyPackError(L(f"nível {cru} não existe",
            f"level {cru} does not exist")) from exc

    ficheiro = texto("filename")
    if not ficheiro.endswith(".py"):
        raise PyPackError(L("o 'filename' tem de acabar em .py",
            "the 'filename' must end in .py"))

    casos: list[PyCase] = []
    for c in bloco.get("case", []):
        casos.append(PyCase(
            args=tuple(c.get("args", [])),
            stdin=c.get("stdin", ""),
            name=c.get("name", ""),
        ))
    if not casos:
        raise PyPackError(L("precisa de pelo menos um caso",
            "needs at least one case"))

    return PyExercise(
        id=texto("id"),
        title=texto("title"),
        level=nivel,
        statement=texto("statement"),
        solution=texto("solution"),
        filename=ficheiro,
        cases=tuple(casos),
        given=dict(bloco.get("given", {})),
        hints=lista("hints"),
        explanation=texto("explanation", obrigatorio=False),
        starter=texto("starter", obrigatorio=False),
        requires=lista("requires"),
        teaches=lista("teaches"),
        allowed_imports=(
            lista("allowed_imports") if "allowed_imports" in bloco else None
        ),
        reveal_after=int(bloco.get("reveal_after", 3)),
    )


def load_py_pack(root: Path | None = None) -> list[PyExercise]:
    pasta = (root or DEFAULT_PACKS) / "python"
    if not pasta.is_dir():
        return []
    encontrados: list[PyExercise] = []
    for ficheiro in sorted(pasta.glob("*.toml")):
        encontrados.extend(load_exercises(ficheiro))
    vistos: set[str] = set()
    for ex in encontrados:
        if ex.id in vistos:
            raise PyPackError(f"id repetido: {ex.id}")
        vistos.add(ex.id)
    return sorted(encontrados, key=lambda e: e.id)


def as_items(exercises: list[PyExercise]) -> list[Item]:
    return [
        Item(
            id=ex.id, title=ex.title, level=ex.level,
            kind="exercise", requires=ex.requires, teaches=ex.teaches,
            reveal_after=ex.reveal_after,
        )
        for ex in exercises
    ]
