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

A case is a whole program (`args`, `stdin`) or, with `call`, one call to a
function of the student's, graded by what it returns: see `chamada.py`.
"""

from __future__ import annotations

import ast
import re
import shlex
import tempfile
import types
import typing
import warnings
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import chamada, criados, jail, ordem, runner, verifica
from .content import DEFAULT_PACKS
from .corretor import (Dito, acabou_mal, mal_configurado, nao_avaliada,
                       porque_parou)
from .curriculum import Item, Level
from .gravar import TETO
from .idioma import L
from .shellex import wipe
from .toml import tomllib
from .verdict import Fault, Finding, Report, Severity, comparacao

#: Time per case. Generous: a badly-written loop should time out, not a
#: legitimate exercise on a slow machine.
CASE_TIMEOUT = 10.0

#: Where an error happened, as the interpreter writes it.
_ONDE = re.compile(r'^[ |]*File "(.+)", line (\d+)', re.M)


class PyPackError(Exception):
    """An error in a Python pack's content."""


@dataclass(frozen=True, slots=True)
class PyCase:
    """A test case: arguments and input, or a call."""

    args: tuple[str, ...] = ()
    stdin: str = ""
    name: str = ""
    files: dict[str, str] = field(default_factory=dict)
    """Files of this case only, over those of `given`."""
    call: str = ""
    """An expression, as the student would write it: `media([2, 4])`."""
    setup: str = ""
    """Statements that run before `call`."""
    each: str = ""
    """The names that vary in `call` and `setup`, as in a `for`: `a in range(30)
    for b in (1, 4)`. One call for each, `setup` included, all in one run."""
    raises: str = ""
    """The exception `call` has to raise."""
    message: bool = False
    """The text of that exception counts too."""
    prints: bool = False
    """Writing on the screen is what the function is for: it is compared."""
    creates: tuple[str, ...] = ()
    """Text files the program has to leave, as the reference's: one newline
    more or less at the end does not count."""

    def __post_init__(self) -> None:
        if not self.call and (self.setup or self.raises or self.prints
                              or self.each):
            raise ValueError(L("'setup', 'each', 'raises' e 'prints' só valem com 'call'",
                "'setup', 'each', 'raises' and 'prints' only work with 'call'"))
        if self.call and self.args:
            raise ValueError(L("um caso com 'call' não tem 'args'",
                "a case with 'call' has no 'args'"))
        chamada.variam(self.each)
        if self.message and not self.raises:
            raise ValueError(L("'message' só vale com 'raises'",
                "'message' only works with 'raises'"))
        if self.call and self.creates:
            raise ValueError(L("'creates' só vale num caso sem 'call'",
                "'creates' only works in a case without 'call'",
                "'creates' ne vaut que dans un cas sans 'call'"))
        for nome in (*self.files, *self.creates):
            if not chamada.nome_de_ficheiro(nome):
                raise ValueError(L(f"nome de ficheiro que não serve: {nome!r}",
                    f"not a usable file name: {nome!r}"))

    def label(self) -> str:
        if self.name:
            return self.name
        if self.call:
            return chamada.titulo_da_chamada(self.call)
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
    signature: str = ""
    """What the `call` cases use, one `def` or `class` per line, as in the
    statement: `def media(valores: list[int]) -> float`."""

    def __post_init__(self) -> None:
        if not self.cases:
            raise ValueError(L(f"{self.id}: precisa de pelo menos um caso",
                f"{self.id}: needs at least one case"))
        if not self.solution.strip():
            raise ValueError(L(f"{self.id}: falta a solução de referência",
                f"{self.id}: the reference solution is missing"))
        com_call = [c for c in self.cases if c.call]
        if bool(com_call) != bool(self.signature.strip()):
            raise ValueError(L(
                f"{self.id}: 'signature' e os casos com 'call' andam juntos",
                f"{self.id}: 'signature' and the cases with 'call' go together"))
        for caso in com_call:
            chamada.verifica_caso(self.signature, caso.call, caso.setup)
        if any(self.filename in c.files for c in self.cases):
            raise ValueError(L(
                f"{self.id}: um caso escreve por cima da resposta",
                f"{self.id}: a case writes over the answer"))
        if any(self.filename in c.creates for c in self.cases):
            raise ValueError(L(
                f"{self.id}: 'creates' não pode ter a própria resposta",
                f"{self.id}: 'creates' cannot have the answer itself",
                f"{self.id} : 'creates' ne peut pas contenir la réponse"))

    @property
    def has_main(self) -> bool:
        return any(n.endswith(".py") for n in self.given)


# ---------------------------------------------------------------------------
#  Static analysis
# ---------------------------------------------------------------------------


def _le(source: str) -> ast.Module:
    """`ast.parse`, without its warnings.

    A `"\\d"` in a docstring is a `SyntaxWarning`, and `ast.parse` writes it on
    the terminal of whoever runs ft42, over the screen. The mark some editors
    leave at the start of the file (BOM) is not a mistake for `python3`.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ast.parse(source.removeprefix("\ufeff"))


def syntax_error(source: str) -> str:
    """The interpreter's message, or empty if the code is valid.

    `ast.parse` gives the same diagnosis running the file would, but without
    running it — and that matters, because an exercise with `input()` and no
    input would block.
    """
    try:
        #: A list of three million numbers took a gigabyte to parse.
        if len(source) > TETO:
            raise MemoryError
        _le(source)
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
    except (MemoryError, RecursionError):
        return L("é grande ou complexo demais para o ft42 o ler",
                 "it is too big or too complex for ft42 to read",
                 "il est trop grand ou trop complexe pour que ft42 le lise")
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
        arvore = _le(source)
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


#: Always allowed: they are for writing annotations, and solve no exercise.
SEMPRE = frozenset({"__future__", "typing"})


def so_collections_abc(source: str) -> bool:
    """Whether all it takes from `collections` is `collections.abc`, which is
    for annotations (`Callable`, `Iterator`), like `typing`.

    `import collections.abc` also hands over `collections.Counter`: it only
    counts if every use of the name `collections` is `collections.abc`.
    """
    try:
        nos = list(ast.walk(_le(source)))
    except (SyntaxError, ValueError):
        return False
    nomes = abc = 0
    for no in nos:
        if isinstance(no, ast.Import):
            if any(a.name.split(".")[0] == "collections"
                   and a.name != "collections.abc" for a in no.names):
                return False
        elif isinstance(no, ast.ImportFrom):
            if no.module == "collections" and not no.level and any(
                    a.name != "abc" for a in no.names):
                return False
        elif isinstance(no, ast.Call):
            if (isinstance(no.func, ast.Name) and no.func.id == "__import__"
                    and no.args and isinstance(no.args[0], ast.Constant)
                    and str(no.args[0].value).startswith("collections")):
                return False
        elif isinstance(no, ast.Attribute):
            abc += (no.attr == "abc" and isinstance(no.value, ast.Name)
                    and no.value.id == "collections")
        elif isinstance(no, ast.Name):
            nomes += no.id == "collections"
    return nomes == abc


#: What `typing` hands over from another module. The first six are the
#: `collections` classes themselves: `typing.Counter("aab")` counts. The others
#: are the modules `typing.py` imports, in any Python from 3.10 on: the one that
#: runs ft42 may not be the one that runs the answer.
_PORTAS = {
    **dict.fromkeys(("Counter", "OrderedDict", "DefaultDict", "Deque",
                     "ChainMap", "defaultdict"), "collections"),
    **{nome: nome for nome in (
        "annotationlib", "collections", "contextlib", "copyreg", "functools",
        "operator", "sys", "types", "warnings")},
    "stdlib_re": "re",
}


def _atras_de(nome: str) -> str | None:
    """The module that `typing.<nome>` gives access to, or `None`.

    A name nobody knows gives `None`, and passes: the exercise's Python may be
    newer than ft42's, and refusing correct code is the worst mistake.
    """
    objecto = vars(typing).get(nome)
    if isinstance(objecto, types.ModuleType):
        return objecto.__name__.split(".")[0]
    return _PORTAS.get(nome)


def portas_do_typing(source: str, permitidos: set[str]) -> set[str]:
    """The names used through `typing` that bring in a module not allowed.

    `typing` is for annotations, but `from typing import Counter` gives the
    real `collections.Counter`. It sees `from typing import X`, `typing.X` under
    any name the module was given, `getattr(typing, "X")` or
    `vars(typing)["X"]`, and, after `from typing import *`, the names used.

    A name the file also uses for something else (`import typing as t` and
    `for t in tokens`) is not followed: there, `t.operator` is the student's.
    """
    try:
        nos = list(ast.walk(_le(source)))
    except (SyntaxError, ValueError):
        return set()

    modulos: set[str] = set()   # names `typing` goes by
    outros: set[str] = set()    # names bound to anything else
    usados: set[str] = set()
    estrela = False

    def e_typing(no: ast.AST | None) -> bool:
        if isinstance(no, ast.NamedExpr):
            return e_typing(no.value)
        if isinstance(no, ast.Call) and isinstance(no.func, ast.Name):
            return (no.func.id == "__import__" and bool(no.args)
                    and isinstance(no.args[0], ast.Constant)
                    and no.args[0].value == "typing")
        return isinstance(no, ast.Name) and no.id in modulos

    for no in nos:
        if isinstance(no, ast.Import):
            for alias in no.names:
                nome = alias.asname or alias.name.split(".")[0]
                (modulos if alias.name == "typing" else outros).add(nome)
        elif isinstance(no, ast.ImportFrom):
            nomes = {alias.name for alias in no.names}
            if no.module == "typing" and not no.level:
                usados |= nomes - {"*"}
                estrela = estrela or "*" in nomes
            else:
                outros |= {alias.asname or alias.name for alias in no.names}
        elif isinstance(no, ast.arg):
            outros.add(no.arg)
        elif not isinstance(no, ast.alias):
            #: `def t`, `class t`, `except E as t`, `case x as t`, `case {**t}`.
            outros |= {nome for nome in (getattr(no, "name", None),
                                         getattr(no, "rest", None))
                       if isinstance(nome, str)}

    #: `t = typing` is one more name for the module, not another thing.
    vistos: set[int] = set()
    for no in nos:
        if isinstance(no, (ast.Assign, ast.AnnAssign, ast.NamedExpr)) \
                and e_typing(no.value):
            vistos.add(id(no.value))
            for alvo in getattr(no, "targets", None) or [no.target]:
                if isinstance(alvo, ast.Name):
                    modulos.add(alvo.id)
                    vistos.add(id(alvo))
    outros |= {no.id for no in nos if isinstance(no, ast.Name)
               and isinstance(no.ctx, ast.Store) and id(no) not in vistos}
    modulos -= outros

    for no in nos:
        if isinstance(no, ast.Attribute) and e_typing(no.value):
            usados.add(no.attr)
            if no.attr != "__dict__":
                vistos.add(id(no.value))
        elif (estrela and isinstance(no, ast.Name)
              and no.id in typing.__all__ and no.id not in outros):
            usados.add(no.id)
    if any(e_typing(no) and id(no) not in vistos for no in nos):
        #: The module itself goes to someone: `getattr(typing, "Counter")`. The
        #: name is then a string, wherever it is.
        usados |= {no.value for no in nos if isinstance(no, ast.Constant)
                   and isinstance(no.value, str)}

    return {nome for nome in usados
            if (modulo := _atras_de(nome)) and modulo not in permitidos}


# ---------------------------------------------------------------------------
#  Evaluation
# ---------------------------------------------------------------------------


#: How much of the input goes with a failure: five lines of an 80-column screen.
_INPUT_SHOWN = 400


def _cortado(nome: str, conteudo: str) -> str:
    texto = nome + repr(conteudo[:_INPUT_SHOWN])
    a_mais = len(conteudo) - _INPUT_SHOWN
    if a_mais > 0:
        texto += L(f"… e mais {a_mais} caracteres",
                   f"… and {a_mais} more characters",
                   f"… et {a_mais} caractères de plus")
    return texto


def _with_input(finding: Finding, caso: PyCase) -> Finding:
    """The finding, with what the case wrote on the stdin and its own files.

    The title has its first line only, and with that nobody can run the case by
    hand. With two outputs to compare it goes before them, as in C; without
    them, after what to do, because the screen reads a traceback by its first
    and last lines.
    """
    dados = [(L("entrada: ", "input: ", "entrée : "), caso.stdin)] \
        if caso.stdin else []
    dados += [(L(f"ficheiro {nome}: ", f"file {nome}: ", f"fichier {nome} : "),
               conteudo) for nome, conteudo in caso.files.items()]
    if not dados:
        return finding
    texto = "\n".join(_cortado(nome, conteudo) for nome, conteudo in dados)
    if "--- obtido:" in finding.evidence:
        return replace(finding, evidence=f"{texto}\n{finding.evidence}")
    return replace(finding, fix=f"{finding.fix} "
                   f"{texto[0].upper()}{texto[1:]}")


def _nada_disse(visto: chamada.Visto, caso: PyCase) -> bool:
    return (visto.letra == "R" and visto.dados["valor"] == ["N"]
            and not (caso.prints and visto.result.stdout))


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
        portas = sorted(n for n in proibido if n.startswith("typing."))
        if portas and len(portas) == len(proibido):
            nomes = ", ".join(portas)
            modulo = _atras_de(portas[0].removeprefix("typing."))
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L(f"Não permitido neste exercício: {nomes}",
                    f"Not allowed in this exercise: {nomes}",
                    f"Non autorisé dans cet exercice : {nomes}"),
                why=L(f"O `typing` passa para escrever anotações, mas "
                    f"`{portas[0]}` traz o módulo `{modulo}`, que este "
                    f"exercício não permite.",
                    f"`typing` is fine for writing annotations, but "
                    f"`{portas[0]}` brings in the module `{modulo}`, which "
                    f"this exercise does not allow.",
                    f"`typing` est accepté pour écrire des annotations, mais "
                    f"`{portas[0]}` apporte le module `{modulo}`, que cet "
                    f"exercice n'autorise pas."),
                fix=L("Tira-o e escreve essa parte. Para anotar, `dict` e "
                    "`list` chegam.",
                    "Remove it and write that part yourself. For annotations, "
                    "`dict` and `list` are enough.",
                    "Retire-le et écris cette partie. Pour annoter, `dict` et "
                    "`list` suffisent."),
            ))
            return report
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
                    if ex.allowed_imports else L("Tira esse import e escreve "
                    "essa parte com o que o Python já traz sem importar.",
                        "Remove that import and write that part with what "
                        "Python has without importing.",
                        "Retire cet import et écris cette partie avec ce que "
                        "Python offre sans rien importer."),
            ))
            return report

        falta = verifica.falta(("bash", "python3"), com_cena=False)
        if falta is not None:
            report.add(falta)
            return report

        # Without kernel isolation, a signal to every process would close the
        # person's session. With `bwrap` it only reaches the box.
        if not jail.available().is_real:
            refusal = jail.screen(answer.removeprefix("\ufeff"), "python")
            if refusal is not None:
                report.add(nao_avaliada(refusal))
                return report

        return self._compare(answer, report)

    # -- parts -------------------------------------------------------------

    def _forbidden(self, answer: str) -> set[str]:
        """The modules it cannot import, and what it takes through `typing`
        (as `typing.Counter`)."""
        ex = self.exercise
        if ex.allowed_imports is None:
            return set()
        #: What the reference itself imports is always allowed: if the solution
        #: needs `sys`, requiring the student not to use it is requiring the impossible.
        permitido = set(ex.allowed_imports) | imported_modules(ex.solution)
        #: `sys.stdin` is another way to read the input. The statements of the
        #: exams say there are no imports.
        if ex.id.startswith("python/"):
            permitido.add("sys")
        vindos = imported_modules(answer) - permitido - SEMPRE
        if "collections" in vindos and so_collections_abc(answer):
            vindos.remove("collections")
        return vindos | {
            f"typing.{nome}" for nome in portas_do_typing(answer, permitido)}

    def _compare(self, answer: str, report: Report) -> Report:
        ex = self.exercise
        work = Path(tempfile.mkdtemp(prefix="ft42-py-"))
        try:
            return self._run_cases(ex, answer, work, report)
        finally:
            wipe(work)

    def _run_cases(
        self, ex: PyExercise, answer: str, work: Path, report: Report
    ) -> Report:
        passados = 0
        da_referencia, da_resposta = chamada.Lancador(), chamada.Lancador()
        avisos: dict[str, Finding] = {}
        muda = True
        for caso in ex.cases:
            if caso.call:
                referencias = self._chama(da_referencia, ex.solution, caso, work)
                achado = self._referencia_da_chamada(referencias, caso)
                if achado is None:
                    muda = muda and all(_nada_disse(r, caso)
                                        for r in referencias)
                    respostas = self._chama(da_resposta, answer, caso, work)
                    achado = self._compara_chamadas(
                        referencias, respostas, caso, answer, avisos)
            else:
                muda = False
                achado = self._programa(answer, caso, work)
            if achado is not None:
                report.add(achado)
                return report
            passados += 1

        if muda:
            #: `None` in every case is what `pass` returns.
            report.add(chamada.referencia_estragada(ex.cases[0].call, L(
                "devolve `None` em todos os casos",
                "it returns `None` in every case",
                "elle renvoie `None` dans tous les cas")))
            return report
        report.extend(list(avisos.values()))
        report.passed_cases = passados
        report.total_cases = len(ex.cases)
        return report

    # -- a call ------------------------------------------------------------

    def _chama(self, lancador: chamada.Lancador, codigo: str, caso: PyCase,
               work: Path) -> list[chamada.Visto]:
        return lancador.chama(
            lambda linha: self._corre(codigo, caso, work, linha),
            list(chamada.pedido(self.exercise.signature).linhas),
            caso.call, caso.setup, caso.each)

    @staticmethod
    def _referencia_da_chamada(vistos: list[chamada.Visto],
                               caso: PyCase) -> Finding | None:
        for visto in vistos:
            porque = chamada.defeito_da_referencia(visto, caso.raises)
            if porque:
                return chamada.referencia_estragada(
                    chamada.com_valores(caso.call, caso.each, visto.valores),
                    porque)
        return None

    def _compara_chamadas(self, referencias: list[chamada.Visto],
                          respostas: list[chamada.Visto], caso: PyCase,
                          answer: str,
                          avisos: dict[str, Finding]) -> Finding | None:
        """Each call against the reference's, up to the first that fails: with
        the values in it, as the student would type it."""
        pede = chamada.tipos_pedidos(self.exercise.signature, caso.call)
        for referencia, resposta in zip(referencias, respostas):
            valores = referencia.valores
            esta = replace(
                caso, each="",
                call=chamada.com_valores(caso.call, caso.each, valores),
                setup=chamada.com_valores(caso.setup, caso.each, valores),
            ) if caso.each else caso
            achado = self._compara_chamada(
                referencia, resposta, esta, answer, pede)
            if achado is not None:
                return achado
            self._avisa(referencia, resposta, esta, avisos)
        return None

    def _compara_chamada(self, referencia: chamada.Visto,
                         resposta: chamada.Visto, caso: PyCase,
                         answer: str,
                         pede: frozenset[str]) -> Finding | None:
        """The answer's call against the reference's, `None` if it serves."""
        ex, call, setup = self.exercise, caso.call, caso.setup
        dados = resposta.dados
        if resposta.morreu:
            achado = self._parou(referencia.result, resposta.result, caso)
        elif resposta.letra == "S":
            achado = chamada.nao_le(dados)
        elif resposta.letra == "M":
            achado = chamada.falta(ex.signature, dados, answer, ex.filename)
        elif resposta.letra == "G":
            achado = chamada.grande_demais(call, dados)
        elif resposta.letra == "":
            achado = chamada.acabou_o_programa(call, setup)
        elif resposta.letra == "E":
            if caso.raises in dados["nomes"] and dados["fase"] == "chamada":
                achado = None
                if caso.message and dados["texto"] != referencia.dados["texto"]:
                    achado = chamada.outra_mensagem(
                        call, caso.raises, referencia.dados["texto"],
                        dados["texto"])
            else:
                achado = chamada.levantou(
                    call, setup, ex.signature, dados, answer, ex.filename,
                    caso.raises)
        elif caso.raises:
            achado = chamada.nao_levantou(
                call, setup, caso.raises, chamada.mostra(dados["valor"]),
                ex.filename)
        else:
            porque = chamada.compara(
                referencia.dados["valor"], dados["valor"], pede)
            achado = None if porque is None else chamada.valor_diferente(
                call, setup, ex.filename, referencia.dados["valor"],
                dados["valor"], porque, bool(resposta.result.stdout.strip()))
        if achado is None and caso.prints \
                and referencia.result.stdout != resposta.result.stdout:
            achado = Finding(
                severity=Severity.FAIL,
                title=L("Saída diferente", "Different output")
                + f": {caso.label()}",
                why=L("O que a função escreve no ecrã não é o que se espera.",
                    "What the function writes on the screen is not what is "
                    "expected.",
                    "Ce que la fonction écrit à l'écran n'est pas ce qui est "
                    "attendu."),
                evidence=comparacao(referencia.result.stdout,
                                    resposta.result.stdout, crua=False))
        if achado is None:
            return None
        achado = chamada.com_a_chamada(achado, call)
        return _with_input(replace(achado, why=runner.com_talvez(
            achado.why, resposta.result)), caso)

    @staticmethod
    def _avisa(referencia: chamada.Visto, resposta: chamada.Visto,
               caso: PyCase, avisos: dict[str, Finding]) -> None:
        """What does not fail and still has to be said, once each."""
        def escreveu(visto: chamada.Visto) -> bool:
            return bool(visto.result.stdout or visto.result.stderr)

        if escreveu(resposta) and not escreveu(referencia):
            avisos.setdefault("print", chamada.escreve_no_ecra())
        if resposta.letra == referencia.letra == "R" and any(
                dela and not da_referencia for dela, da_referencia in zip(
                    resposta.dados["mudou"], referencia.dados["mudou"])):
            avisos.setdefault("muda", chamada.muda_o_argumento(caso.call))

    # -- a whole program ---------------------------------------------------

    def _programa(self, answer: str, caso: PyCase,
                  work: Path) -> Finding | None:
        esperado = self._run(self.exercise.solution, caso, work)
        ficheiros = criados.le_todos(work / "caso", caso.creates)
        if acabou_mal(esperado):
            return Finding(
                severity=Severity.BLOCKER,
                title=L(f"A referência não corre: {caso.label()}",
                    f"The reference does not run: {caso.label()}"),
                fault=Fault.EXERCISE,
                why=L("Isto é um bug do exercício, não do teu código.",
                    "This is a bug in the exercise, not in your code."),
                fix=L("Não conta contra ti.",
                    "It does not count against you."),
            )
        if estragado := criados.referencia_sem_ficheiro(ficheiros):
            return mal_configurado(caso.label(), ValueError(estragado), L(
                "Não conta contra ti.", "It does not count against you.",
                "Cela ne compte pas contre toi."))
        obtido = self._run(answer, caso, work)
        parou = self._parou(esperado, obtido, caso)
        if parou is not None:
            return _with_input(parou, caso)

        divergencia = self._diff(esperado, obtido)
        if not divergencia:
            achado = criados.compara(
                ficheiros, criados.le_todos(work / "caso", caso.creates),
                texto=True)
            return achado and _with_input(replace(
                achado, title=f"{achado.title}: {caso.label()}",
                why=runner.com_talvez(achado.why, obtido)), caso)
        if self._rebentou(obtido) and not self._rebentou(esperado):
            achado = self._excepcao(obtido, caso)
            return _with_input(replace(
                achado, why=runner.com_talvez(achado.why, obtido)), caso)
        titulo, porque, prova = divergencia
        return _with_input(Finding(
            severity=Severity.FAIL,
            title=f"{titulo}: {caso.label()}",
            why=runner.com_talvez(porque, obtido),
            fix=L("Corre o teu ficheiro à mão com estes argumentos e "
                "compara linha a linha.",
                "Run your file by hand with these arguments and compare line by "
                "line."),
            evidence=prova,
        ), caso)

    def _run(
        self, codigo: str, caso: PyCase, work: Path
    ) -> runner.Result:
        """Runs the file as a program, as the student does by hand."""
        #: Single shell quotes, not double: with `"$(whoami)"` bash ran the
        #: command before Python saw the argument.
        citado = " ".join(shlex.quote(a) for a in caso.args)
        #: Without the `-W`, a `"\d"` in a docstring wrote on stderr, and the
        #: right answer failed with «extra error message».
        return self._corre(
            codigo, caso, work,
            "exec python3 -W ignore::SyntaxWarning", citado)

    def _corre(self, codigo: str, caso: PyCase, work: Path, comando: str,
               depois: str = "") -> runner.Result:
        """Runs `comando`, with the file's path after it, in a fresh folder.

        The reference and the answer run **on the same path**, but each in a
        folder remade from scratch: before they shared the folder, and an
        exercise that creates a file with `O_EXCL` (or appends to one) gave the
        answer what the reference had left. The identical path keeps correct the
        exercises that print the folder they are in.

        The launcher stays **outside** the folder: a student's `os.listdir()`
        does not see it, nor does it see the reference.
        """
        pasta = work / "caso"
        wipe(pasta)
        pasta.mkdir()
        for nome, conteudo in self.exercise.given.items():
            (pasta / nome).write_text(conteudo)
        for nome, conteudo in caso.files.items():
            (pasta / nome).parent.mkdir(parents=True, exist_ok=True)
            (pasta / nome).write_text(conteudo)
        script = pasta / self.exercise.filename
        script.write_text(codigo)
        lanca = work / "lanca.sh"
        lanca.write_text(f"{comando} {shlex.quote(str(script))} {depois}\n")
        argv, env = jail.build_command(lanca, pasta)
        return runner.run(
            argv, cwd=pasta, stdin=caso.stdin,
            timeout=CASE_TIMEOUT, env=env, limpo=True,
        )

    def _diff(
        self, esperado: runner.Result, obtido: runner.Result
    ) -> tuple[str, str, str] | None:
        if obtido.stdout == esperado.stdout + "\n":
            return (
                L("Uma linha vazia a mais no fim",
                  "One empty line too many at the end",
                  "Une ligne vide de trop à la fin"),
                L("O texto já acaba em mudança de linha, e o `print` junta "
                  "outra: `print(texto, end=\"\")`. Ou há um `print()` a mais.",
                  "The text already ends in a newline, and `print` adds "
                  "another: `print(text, end=\"\")`. Or there is one `print()` "
                  "too many.",
                  "Le texte finit déjà par un saut de ligne, et `print` en "
                  "ajoute un autre : `print(texte, end=\"\")`. Ou il y a un "
                  "`print()` de trop."),
                comparacao(esperado.stdout, obtido.stdout, crua=False),
            )
        if esperado.stdout != obtido.stdout:
            return (
                L("Saída diferente",
                    "Different output"),
                L("O que imprimes não é o que se espera.",
                    "What you print is not what is expected."),
                comparacao(esperado.stdout, obtido.stdout, crua=False),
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
    def _rebentou(resultado: runner.Result) -> bool:
        """Whether Python stopped the program: an exception nobody caught, or a
        syntax error only seen on running (`return` outside a function)."""
        return resultado.status == 1 and bool(_ONDE.search(resultado.stderr))

    @staticmethod
    def _parou(esperado: runner.Result, obtido: runner.Result,
               caso: PyCase) -> Finding | None:
        return porque_parou(
            esperado, obtido,
            espaco=Dito(
                L(f"Passou o limite de espaço: {caso.label()}",
                  f"Over the space limit: {caso.label()}",
                  f"Limite d'espace dépassée : {caso.label()}"),
                evidence=obtido.stderr[-600:]),
            tempo=Dito(
                L(f"Não terminou: {caso.label()}",
                  f"It did not finish: {caso.label()}"),
                L("Confirma que a variável do ciclo muda em todos os "
                  "caminhos.",
                  "Check that the loop variable changes on every path."),
                L("Um ciclo infinito, ou um `input()` à espera de entrada que "
                  "não existe.",
                  "An infinite loop, or an `input()` waiting for input that "
                  "does not exist.")),
            #: It is not a loop: «it did not finish» sent people looking for
            #: one in a recursion without end.
            sinal=Dito(
                L(f"O programa foi terminado por SIG{obtido.signal_name}: "
                  f"{caso.label()}",
                  f"The program was killed by SIG{obtido.signal_name}: "
                  f"{caso.label()}",
                  f"Le programme a été arrêté par SIG{obtido.signal_name} : "
                  f"{caso.label()}"),
                L("Procura uma recursão sem caso de paragem, ou um sinal que "
                  "o teu código envia a si próprio.",
                  "Look for a recursion with no stopping case, or a signal "
                  "your code sends to itself.",
                  "Cherche une récursion sans cas d'arrêt, ou un signal que "
                  "ton code s'envoie à lui-même.")),
            escrita=Dito(
                L(f"Não para de escrever: {caso.label()}",
                  f"It never stops writing: {caso.label()}",
                  f"N'arrête pas d'écrire : {caso.label()}"),
                L("Confirma que a variável do ciclo muda em todos os "
                  "caminhos.",
                  "Check that the loop variable changes on every path.",
                  "Vérifie que la variable de la boucle change sur tous "
                  "les chemins.")),
            crua=False,
        )

    def _excepcao(self, obtido: runner.Result, caso: PyCase) -> Finding:
        """The interpreter's error, instead of «different output: (nothing)».

        It only explains a failure `_diff` already found: it never decides one.
        """
        ficheiro = self.exercise.filename
        linhas = obtido.stderr.rstrip().splitlines()
        onde = [(i, m) for i, linha in enumerate(linhas)
                if (m := _ONDE.match(linha))]
        #: From the last call on, the first line against the margin is the
        #: error: `ValueError: ...`. An exception group has none.
        fim = next((i for i in range(onde[-1][0], len(linhas))
                    if linhas[i][:1].strip()), None)
        dele = [(i, m) for i, m in onde if Path(m[1]).name == ficheiro]
        if fim is None or not dele:
            prova, numero = linhas[-10:], None
        else:
            #: The student's line and the error. What is between them is the
            #: inside of the standard library.
            inicio, visto = dele[-1]
            numero = visto[2]
            passo = next((i for i in range(inicio + 1, fim)
                          if _ONDE.match(linhas[i])), fim)
            prova = [f'  File "{ficheiro}", line {numero}'
                     + linhas[inicio][visto.end():],
                     *linhas[inicio + 1:min(passo, inicio + 4)],
                     *linhas[fim:fim + 4]]
        return Finding(
            severity=Severity.FAIL,
            title=L(f"O programa parou com um erro: {caso.label()}",
                f"The program stopped with an error: {caso.label()}",
                f"Le programme s'est arrêté sur une erreur : {caso.label()}"),
            why=L(f"O Python parou na linha {numero} de `{ficheiro}`.",
                f"Python stopped at line {numero} of `{ficheiro}`.",
                f"Python s'est arrêté à la ligne {numero} de `{ficheiro}`.")
                if numero else
                L("O Python parou o programa a meio.",
                    "Python stopped the program halfway.",
                    "Python a arrêté le programme en cours de route."),
            fix=L("A última linha é a mensagem do Python: o tipo do erro e a "
                "razão.",
                "The last line is Python's message: the kind of error and the "
                "reason.",
                "La dernière ligne est le message de Python : le type "
                "d'erreur et la raison."),
            evidence="\n".join(linha[:400] for linha in prova),
        )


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
        except (PyPackError, ValueError) as exc:
            raise PyPackError(L(f"{path.name}, exercício {ident!r}: {exc}",
                f"{path.name}, exercise {ident!r}: {exc}")) from exc
    return encontrados


#: What a case may have. A `rasies` left aside without a word would grade
#: something else.
_CAMPOS_DO_CASO: dict[str, type] = {
    "args": list, "stdin": str, "name": str, "files": dict, "call": str,
    "setup": str, "each": str, "raises": str, "message": bool, "prints": bool,
    "creates": list,
}


def _caso(cru: dict) -> PyCase:
    for chave, valor in cru.items():
        tipo = _CAMPOS_DO_CASO.get(chave)
        if tipo is None:
            raise PyPackError(L(f"um caso não tem o campo '{chave}'",
                f"a case has no field '{chave}'"))
        dentro = valor.values() if tipo is dict and isinstance(valor, dict) \
            else valor if tipo is list and isinstance(valor, list) else ()
        if not isinstance(valor, tipo) \
                or not all(isinstance(x, str) for x in dentro):
            raise PyPackError(L(f"'{chave}' de um caso tem o tipo errado",
                f"'{chave}' of a case has the wrong type"))
    return PyCase(**{**cru, "args": tuple(cru.get("args", ())),
                     "creates": tuple(cru.get("creates", ()))})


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

    casos = [_caso(c) for c in bloco.get("case", [])]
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
        signature=texto("signature", obrigatorio=False),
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
    return ordem.arruma(encontrados, pasta.parent, "python")


def as_items(exercises: list[PyExercise]) -> list[Item]:
    return [
        Item(
            id=ex.id, title=ex.title, level=ex.level,
            kind="exercise", requires=ex.requires, teaches=ex.teaches,
            reveal_after=ex.reveal_after,
        )
        for ex in exercises
    ]
