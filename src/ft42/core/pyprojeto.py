"""The Common Core's Python projects: the modules (`ex0/` … `exN/`) and the
big projects (A-Maze-ing, Fly-in, call me maybe, Pacman, …).

The C engine (`project.py`) lives on Makefile, Norm, `nm` and sanitizer — none
of that applies here. What the Python subjects ask for is another thing, and it
is almost always the same across them all:

- the files in the right folder (`ex3/ft_harvest_total.py`);
- Python 3.10 or newer;
- only the functions and modules the exercise authorizes;
- type hints and docstrings (PEP 257);
- `flake8` and `mypy` with no errors;
- in the projects, a Makefile with `install`, `run`, `debug`, `clean` and
  `lint`, a README and a `.gitignore`;
- and the behaviour the subject's examples show.

**No false positives.** A tester that accuses correct code is worse than none.
So:

- a Python function outside the authorized list is a **warning**, not a
  failure: the subjects list `len(), print()` and rarely `range` or `str` —
  only the evaluator decides;
- `Authorized: None` is not checked (it is ambiguous);
- an example whose output depends on chance only has to run without crashing;
  the exact comparison is only for the cases marked `exato = true`, which were
  confirmed by hand against the subject;
- without `flake8` or `mypy` installed, the phase says how to install them and
  does not accuse.

What only ran without crashing is not a case that passed: its output was
compared with nothing, and the report says so.
"""

from __future__ import annotations

import ast
import builtins
import fnmatch
import re
import shutil
import sys
import tempfile
import warnings
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from .gravar import NaoSeLe, le
from .idioma import L
from .verdict import MISSING, NOT_ASKED, Fault, Finding, Report, Severity

#: What is never handed in in a Python project.
LIXO = ("__pycache__", "*.pyc", ".mypy_cache", ".pytest_cache", "*.egg-info",
        ".venv", "venv")

#: The `make lint` flags the subjects ask for, word for word.
MYPY_FLAGS = ("--warn-return-any", "--warn-unused-ignores",
              "--ignore-missing-imports", "--disallow-untyped-defs",
              "--check-untyped-defs")

#: Python functions never counted as «unauthorized»: they are syntax in
#: disguise (`super()` in a class), or so basic that no subject lists them and
#: no evaluation refuses them.
SEMPRE = {"super", "isinstance", "type", "object", "NotImplemented",
          "__import__", "Exception", "BaseException", "print"}

#: Modules used for writing annotations — which the subjects require. A
#: `from typing import Any` is never cheating.
MODULOS_SEMPRE = {"typing", "collections", "__future__", "typing_extensions"}

#: The names of the functions Python ships with (the exceptions do not count).
FUNCOES_DO_PYTHON = {
    nome for nome in dir(builtins)
    if callable(getattr(builtins, nome)) and not nome.startswith("_")
    and not (isinstance(getattr(builtins, nome), type)
             and issubclass(getattr(builtins, nome), BaseException))
}


# ---------------------------------------------------------------------------
#  The contract
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Caso:
    """An example from the subject, to run."""

    comando: tuple[str, ...] = ()
    """`["python3", "ft_x.py", "arg"]`, run in the exercise's folder."""
    funcao: str = ""
    """Instead of a command: import the file and call this function — the
    exercises that hand in only a function, with no `if __name__ == "__main__"`."""
    argumentos: tuple = ()
    """The `funcao`'s arguments, as in the subject: `("tomato", 15, "packets")`."""
    stdin: str = ""
    saida: str = ""
    exato: bool = False
    """Compare the stdout word for word. Only in the hand-confirmed cases:
    the others just have to run without crashing."""
    traceback: bool = False
    """The example shows a traceback on purpose (the `ft_alembic_4`)."""
    contem: tuple[str, ...] = ()
    """Texts that must appear in the output, without imposing the rest: what
    the functions return is in the subject, the wording around is the student's."""
    numeros: tuple[float, ...] = ()
    """Numbers that must appear, whole: 4 is not in «42», and 1930 is in
    «1930.0». Only what is worked out from the example's own arguments."""

    @property
    def comparado(self) -> bool:
        """Whether the output is checked, or the case only has to run."""
        return bool(self.exato or self.contem or self.numeros)


@dataclass(frozen=True, slots=True)
class Exercicio:
    numero: int
    nome: str
    pasta: str
    ficheiros: tuple[str, ...]
    autorizadas: tuple[str, ...] = ()
    casos: tuple[Caso, ...] = ()
    anotacoes: bool | None = None
    """Overrides the contract's: in Growing Code they are optional from ex0 to
    ex6 and required in ex7."""

    @property
    def caminhos(self) -> tuple[str, ...]:
        pasta = self.pasta.strip("/")
        return tuple(f"{pasta}/{f}" if pasta else f for f in self.ficheiros)


@dataclass(frozen=True, slots=True)
class ContratoPy:
    exercicios: tuple[Exercicio, ...] = ()
    ficheiros: tuple[str, ...] = ()
    """The files of a big project (outside the exercises)."""
    makefile: tuple[str, ...] = ()
    """The rules the Makefile must have. Empty: no Makefile is required."""
    gitignore: bool = False
    autorizadas_comuns: tuple[str, ...] = ()
    """Apply in every exercise, added to each one's (FuncMage:
    «All built-in functions are authorized, but eval() and exec()»)."""
    proibidas: tuple[str, ...] = ()
    """Functions whose use is a failure, even with everything else free."""
    stdlib: bool = False
    """Any standard-library module is authorized…"""
    stdlib_excepto: tuple[str, ...] = ()
    """…except these, unless the exercise lists them."""
    anotacoes: bool = True
    docstrings: bool = True
    flake8: bool = True
    mypy: bool = True
    mypy_aviso: bool = False
    """mypy's errors are warnings: the subject provokes some on purpose
    (The Codex's `ft_alembic_4`, Garden Guardian's «faulty» code)."""
    mypy_flags: tuple[str, ...] = ()
    """mypy's flags. In the projects, those of `make lint`; in the modules,
    nothing — the subjects say «check using mypy .»."""
    casos: tuple[Caso, ...] = ()
    """The examples of a big project, run at the root."""


def le_contrato(dados: dict) -> ContratoPy:
    """What `subject.toml` says about the Python part."""
    bloco = dados.get("subject", {})

    def casos(lista) -> tuple[Caso, ...]:
        return tuple(Caso(
            comando=tuple(c.get("comando", ())),
            funcao=c.get("funcao", ""),
            argumentos=tuple(c.get("argumentos", ())),
            stdin=c.get("stdin", ""),
            saida=c.get("saida", ""),
            exato=bool(c.get("exato", False)),
            traceback=bool(c.get("traceback", False)),
            contem=tuple(c.get("contem", ())),
            numeros=tuple(c.get("numeros", ())),
        ) for c in lista or ())

    exercicios = tuple(Exercicio(
        numero=int(e["numero"]),
        nome=e.get("nome", ""),
        pasta=e.get("pasta", ""),
        ficheiros=tuple(e.get("ficheiros", ())),
        autorizadas=tuple(e.get("autorizadas", ())),
        casos=casos(e.get("caso")),
        anotacoes=e.get("anotacoes"),
    ) for e in dados.get("exercicio", ()))
    return ContratoPy(
        exercicios=exercicios,
        ficheiros=tuple(bloco.get("ficheiros", ())),
        makefile=tuple(bloco.get("makefile", ())),
        gitignore=bool(bloco.get("gitignore", False)),
        autorizadas_comuns=tuple(bloco.get("autorizadas_comuns", ())),
        proibidas=tuple(bloco.get("proibidas", ())),
        stdlib=bool(bloco.get("stdlib", False)),
        stdlib_excepto=tuple(bloco.get("stdlib_excepto", ())),
        anotacoes=bool(bloco.get("anotacoes", True)),
        docstrings=bool(bloco.get("docstrings", True)),
        flake8=bool(bloco.get("flake8", True)),
        mypy=bool(bloco.get("mypy", True)),
        mypy_aviso=bool(bloco.get("mypy_aviso", False)),
        mypy_flags=tuple(bloco.get("mypy_flags", MYPY_FLAGS
                                   if bloco.get("makefile") else ())),
        casos=casos(dados.get("caso")),
    )


def ficheiros_obrigatorios(contrato: ContratoPy) -> tuple[str, ...]:
    return (*contrato.ficheiros,
            *(c for e in contrato.exercicios for c in e.caminhos))


# ---------------------------------------------------------------------------
#  The authorized functions
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Autorizadas:
    funcoes: frozenset[str]
    modulos: frozenset[str]
    livre: bool
    """Nothing to check: `Authorized: None`, or no list."""


def le_autorizadas(lista: tuple[str, ...]) -> Autorizadas:
    """`import sys, sys.argv, len(), print()` into names that can be compared.

    The subjects write the list in various ways: `print()`, `map`,
    `import math`, `math.sqrt()`, `random.*`, `functools`, `sys, os, site
    modules`, `python-dotenv modules`. A name with a dot authorizes the module
    on the left; a name that is a Python function authorizes the function; the
    rest is a module.
    """
    if not lista or [a.strip().lower() for a in lista] in (["none"], ["any"]):
        return Autorizadas(frozenset(), frozenset(), True)
    funcoes: set[str] = set()
    modulos: set[str] = set()
    if any(a.strip().lower() in ("builtins", "all builtins",
                                 "all built-in functions")
           for a in lista):
        funcoes |= FUNCOES_DO_PYTHON
    for item in lista:
        texto = item.strip().rstrip(".")
        texto = re.sub(r"\s+modules?$", "", texto)
        texto = texto.replace("python-dotenv", "dotenv")
        for parte in re.split(r"\s+and\s+|\s*/\s*", texto):
            parte = parte.strip()
            if not parte:
                continue
            if parte.startswith(("import ", "from ")):
                modulos.add(parte.split()[1].split(".")[0])
                continue
            nome = parte.removesuffix("()").strip()
            if "." in nome:
                modulos.add(nome.split(".")[0])
                if nome.split(".")[0] in FUNCOES_DO_PYTHON:
                    # `dict.keys()`, `set.union()`: methods of types, not
                    # modules — they authorize the type itself.
                    funcoes.add(nome.split(".")[0])
                continue
            if nome in FUNCOES_DO_PYTHON:
                funcoes.add(nome)
            elif re.fullmatch(r"[A-Za-z_][\w]*", nome):
                modulos.add(nome)
    return Autorizadas(frozenset(funcoes), frozenset(modulos), False)


def _usos(arvore: ast.AST) -> tuple[dict[str, int], dict[str, int]]:
    """The Python functions called and the modules imported, with the line."""
    definidos = {n.name for n in ast.walk(arvore)
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                   ast.ClassDef))}
    atribuidos = {n.id for n in ast.walk(arvore)
                  if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    chamadas: dict[str, int] = {}
    modulos: dict[str, int] = {}
    for no in ast.walk(arvore):
        if isinstance(no, ast.Call) and isinstance(no.func, ast.Name):
            nome = no.func.id
            if nome in FUNCOES_DO_PYTHON and nome not in definidos \
                    and nome not in atribuidos:
                chamadas.setdefault(nome, no.lineno)
        elif isinstance(no, ast.Import):
            for alias in no.names:
                modulos.setdefault(alias.name.split(".")[0], no.lineno)
        elif isinstance(no, ast.ImportFrom) and no.level == 0 and no.module:
            modulos.setdefault(no.module.split(".")[0], no.lineno)
    return chamadas, modulos


# ---------------------------------------------------------------------------
#  The phases
# ---------------------------------------------------------------------------


@dataclass
class Ctx:
    subject: object
    contrato: ContratoPy
    work: Path
    report: Report
    arvores: dict[str, ast.Module] = field(default_factory=dict)
    """The files parsed without a syntax error, by relative path."""


def _python_entregue(ctx: Ctx) -> list[Path]:
    fora = ("venv", ".venv", "node_modules", ".git", "__pycache__")
    return sorted(p for p in ctx.work.rglob("*.py")
                  if not any(parte in fora for parte in p.parts))


def _pastas_de_topo(ctx: Ctx) -> set[str]:
    """The folders at the root that hold Python, and `.` for the root's own."""
    entregues = (f.relative_to(ctx.work) for f in _python_entregue(ctx))
    return {f.parts[0] if len(f.parts) > 1 else "." for f in entregues}


def fase_entregaveis(ctx: Ctx) -> bool:
    obrigatorios = ficheiros_obrigatorios(ctx.contrato)
    falta = [f for f in obrigatorios if not (ctx.work / f).is_file()]
    for exercicio in ctx.contrato.exercicios:
        perdidos = [c for c in exercicio.caminhos if c in falta]
        if not perdidos:
            continue
        #: The file exists, but in another folder? It is the most common mistake.
        noutro = []
        for caminho in perdidos:
            nome = Path(caminho).name
            achados = [p.relative_to(ctx.work) for p in ctx.work.rglob(nome)]
            noutro += [str(a) for a in achados]
        ctx.report.add(Finding(
            severity=Severity.FAIL,
            title=L(f"ex{exercicio.numero}: falta {', '.join(perdidos)}",
                    f"ex{exercicio.numero}: {', '.join(perdidos)} is missing"),
            why=L("A avaliação procura cada ficheiro no caminho exacto que o "
                  "subject dá. Um exercício sem o ficheiro vale zero — e a "
                  "moulinette pára no primeiro exercício que falha.",
                  "The evaluation looks for each file at the exact path the "
                  "subject gives. An exercise without its file scores zero — "
                  "and the moulinette stops at the first failing exercise."),
            fix=(L(f"Está em {', '.join(noutro)}: move-o para "
                   f"{', '.join(perdidos)}.",
                   f"It is at {', '.join(noutro)}: move it to "
                   f"{', '.join(perdidos)}.") if noutro
                 else L(f"Cria-o em {exercicio.pasta or 'raiz'}.",
                        f"Create it in {exercicio.pasta or 'the root'}.")),
            file=perdidos[0],
            #: In another folder, what to do is another thing.
            error="" if noutro else MISSING, names=tuple(perdidos),
        ))
    soltos = [f for f in ctx.contrato.ficheiros if f in falta]
    if soltos:
        resumo = ", ".join(soltos[:4]) + (
            L(f" e mais {len(soltos) - 4}", f" and {len(soltos) - 4} more")
            if len(soltos) > 4 else "")
        ctx.report.add(Finding(
            severity=Severity.FAIL,
            title=L(f"Ficheiros em falta: {resumo}",
                    f"Missing files: {resumo}"),
            why=L("O subject pede-os na raiz do repositório.",
                  "The subject asks for them at the root of the repository."),
            evidence="\n".join(soltos) if len(soltos) > 4 else "",
            fix=L("Cria-os com estes nomes exactos.",
                  "Create them with these exact names."),
        ))
    #: It only stops everything when there is nothing to evaluate.
    return len(falta) < len(obrigatorios) or not obrigatorios


def fase_lixo(ctx: Ctx) -> bool:
    achados = []
    for caminho in sorted(ctx.work.rglob("*")):
        rel = caminho.relative_to(ctx.work)
        if any(fnmatch.fnmatch(parte, padrao) for parte in rel.parts
               for padrao in LIXO):
            topo = next(str(Path(*rel.parts[:i + 1]))
                        for i, parte in enumerate(rel.parts)
                        if any(fnmatch.fnmatch(parte, p) for p in LIXO))
            if topo not in achados:
                achados.append(topo)
    if achados:
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("Entregaste ficheiros gerados: " + ", ".join(achados[:5]),
                    "You delivered generated files: " + ", ".join(achados[:5])),
            why=L("Caches e ambientes virtuais não são código teu e enchem o "
                  "repositório. Há avaliadores que tiram pontos por isto.",
                  "Caches and virtual environments are not your code and fill "
                  "the repository. Some evaluators take points off for it."),
            fix=L("Apaga-os do repositório e põe-nos no `.gitignore`: "
                  "`__pycache__/`, `*.pyc`, `.mypy_cache/`, `.venv/`.",
                  "Remove them from the repository and add them to "
                  "`.gitignore`: `__pycache__/`, `*.pyc`, `.mypy_cache/`, "
                  "`.venv/`."),
        ))
    return True


def fase_sintaxe(ctx: Ctx) -> bool:
    """Parses each file as Python 3.10: what does not parse is not evaluated."""
    for caminho in _python_entregue(ctx):
        rel = str(caminho.relative_to(ctx.work))
        try:
            texto = le(caminho).decode("utf-8")
            #: Without this, a `"\d"` in the student's file wrote a warning
            #: over the report.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ctx.arvores[rel] = ast.parse(texto, filename=rel,
                                             feature_version=(3, 10))
        except SyntaxError as exc:
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{rel}: erro de sintaxe na linha {exc.lineno}",
                        f"{rel}: syntax error on line {exc.lineno}"),
                why=(exc.msg or "")
                + L(" — o ficheiro não chega a correr, e nada do que está lá "
                    "dentro conta.",
                    " — the file does not even run, and nothing in it counts."),
                fix=L("O Python diz a linha e o sítio. Se usas sintaxe mais "
                      "recente do que 3.10, o subject não a garante.",
                      "Python gives the line and the place. If you use syntax "
                      "newer than 3.10, the subject does not guarantee it."),
                file=rel, line=exc.lineno,
            ))
        except (NaoSeLe, MemoryError, RecursionError) as exc:
            #: Not a mistake of the student's: it is ft42 that does not read it.
            ctx.report.leave_out("syntax", rel, L(
                "não o li: ", "I did not read it: ", "je ne l'ai pas lu : ")
                + (exc.strerror if isinstance(exc, NaoSeLe) else L(
                    "é complexo demais para analisar",
                    "it is too complex to analyse",
                    "il est trop complexe à analyser")))
        except UnicodeDecodeError:
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{rel}: não está em UTF-8", f"{rel}: not UTF-8"),
                fix=L("Grava-o em UTF-8.", "Save it as UTF-8."),
                file=rel,
            ))
    return True


def fase_autorizadas(ctx: Ctx) -> bool | None:
    contrato = ctx.contrato
    if not contrato.exercicios:
        return None if contrato.autorizadas_comuns or contrato.proibidas \
            else NOT_ASKED
    livres: list[str] = []
    for exercicio in contrato.exercicios:
        lista = (*contrato.autorizadas_comuns, *exercicio.autorizadas)
        regra = le_autorizadas(lista)
        _proibidas(ctx, exercicio)
        if regra.livre:
            livres.append(f"ex{exercicio.numero}")
            continue
        pasta = exercicio.pasta.strip("/")
        base = ctx.work / pasta
        #: The student's own modules: files and packages of the exercise's
        #: folder (DataDeck asks for each exercise «as a package»), and the
        #: repository's top-level folders (The Codex's `alchemy/`).
        meus = {p.stem for p in base.glob("*.py")} | {
            p.name for p in base.iterdir() if p.is_dir()} if base.is_dir() \
            else set()
        meus |= {p.name for p in ctx.work.iterdir() if p.is_dir()}
        meus.add(pasta)
        for caminho in exercicio.caminhos:
            arvore = ctx.arvores.get(caminho)
            if arvore is None:
                continue
            chamadas, modulos = _usos(arvore)
            fora_mod = {m: n for m, n in modulos.items()
                        if m not in regra.modulos and m not in meus
                        and m not in MODULOS_SEMPRE
                        and not (contrato.stdlib
                                 and m in sys.stdlib_module_names
                                 and m not in contrato.stdlib_excepto)}
            for modulo, linha in fora_mod.items():
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{caminho}: importa `{modulo}`, que o exercício "
                            "não autoriza",
                            f"{caminho}: imports `{modulo}`, which the "
                            "exercise does not authorize"),
                    why=L("Autorizado: " + ", ".join(exercicio.autorizadas),
                          "Authorized: " + ", ".join(exercicio.autorizadas)),
                    fix=L("Faz o mesmo sem esse módulo: o exercício existe "
                          "para aprender a fazê-lo à mão.",
                          "Do the same without that module: the exercise is "
                          "there to learn to do it by hand."),
                    file=caminho, line=linha,
                ))
            fora_fn = {f: n for f, n in chamadas.items()
                       if f not in regra.funcoes and f not in SEMPRE}
            if fora_fn:
                nomes = ", ".join(f"`{f}()`" for f in sorted(fora_fn))
                ctx.report.add(Finding(
                    severity=Severity.WARN,
                    title=L(f"{caminho}: usa {nomes}, fora da lista do subject",
                            f"{caminho}: uses {nomes}, outside the subject's "
                            "list"),
                    why=L("O subject autoriza: "
                          + ", ".join(exercicio.autorizadas)
                          + ". Muitas avaliações aceitam o básico (`range`, "
                          "`str`), outras não: é um aviso, não uma falha.",
                          "The subject authorizes: "
                          + ", ".join(exercicio.autorizadas)
                          + ". Many evaluations accept the basics (`range`, "
                          "`str`), others do not: this is a warning, not a "
                          "failure."),
                    fix=L("Se o avaliador for estrito, reescreve sem elas.",
                          "If the evaluator is strict, rewrite without them."),
                    file=caminho, line=min(fora_fn.values()),
                ))
    if livres:
        ctx.report.leave_out(
            "authorized", L("as funções autorizadas: ",
                            "the authorized functions: ",
                            "les fonctions autorisées : ") + ", ".join(livres),
            L("o subject não dá uma lista que se possa verificar",
              "the subject gives no list that can be checked",
              "le sujet ne donne pas de liste vérifiable"))
    return True if len(livres) < len(contrato.exercicios) \
        or contrato.proibidas else None


def _proibidas(ctx: Ctx, exercicio: Exercicio) -> None:
    """What the subject always forbids (`eval`, `exec`) is a failure, not a warning."""
    if not ctx.contrato.proibidas:
        return
    for caminho in exercicio.caminhos:
        arvore = ctx.arvores.get(caminho)
        if arvore is None:
            continue
        chamadas, _ = _usos(arvore)
        for nome in ctx.contrato.proibidas:
            if nome in chamadas:
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{caminho}: usa `{nome}()`, que o subject proíbe",
                            f"{caminho}: uses `{nome}()`, which the subject "
                            "forbids"),
                    why=L("Proibido no subject: " + ", ".join(
                        f"`{p}()`" for p in ctx.contrato.proibidas) + ".",
                          "Forbidden by the subject: " + ", ".join(
                        f"`{p}()`" for p in ctx.contrato.proibidas) + "."),
                    fix=L("Reescreve sem ela.", "Rewrite without it."),
                    file=caminho, line=chamadas[nome],
                ))


def fase_estilo(ctx: Ctx) -> bool:
    """Type hints and docstrings, as the subjects ask."""
    sem_tipos: list[tuple[str, int, str]] = []
    sem_doc: list[tuple[str, int, str]] = []
    opcionais = {c for e in ctx.contrato.exercicios if e.anotacoes is False
                 for c in e.caminhos}
    obrigatorios = {c for e in ctx.contrato.exercicios if e.anotacoes
                    for c in e.caminhos}
    for caminho, arvore in ctx.arvores.items():
        pede_tipos = (caminho in obrigatorios
                      or (ctx.contrato.anotacoes and caminho not in opcionais))
        for no in ast.walk(arvore):
            if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
                argumentos = [a for a in (*no.args.posonlyargs, *no.args.args,
                                          *no.args.kwonlyargs)
                              if a.arg not in ("self", "cls")]
                if no.args.vararg:
                    argumentos.append(no.args.vararg)
                if no.args.kwarg:
                    argumentos.append(no.args.kwarg)
                falta_ret = no.returns is None and no.name != "__init__"
                if pede_tipos and (
                        falta_ret or any(a.annotation is None
                                         for a in argumentos)):
                    sem_tipos.append((caminho, no.lineno, no.name))
            if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef,
                               ast.ClassDef)) and ctx.contrato.docstrings:
                if ast.get_docstring(no) is None:
                    sem_doc.append((caminho, no.lineno, no.name))
    for lista, pt, en, why_pt, why_en in (
        (sem_tipos, "sem anotações de tipo", "without type hints",
         "O subject pede anotações em todos os parâmetros e no retorno, e o "
         "`mypy --disallow-untyped-defs` do `make lint` recusa o que falta.",
         "The subject asks for hints on every parameter and the return, and "
         "the `mypy --disallow-untyped-defs` of `make lint` refuses what is "
         "missing."),
        (sem_doc, "sem docstring", "without a docstring",
         "O subject pede docstrings (PEP 257) em funções e classes.",
         "The subject asks for docstrings (PEP 257) on functions and "
         "classes."),
    ):
        if not lista:
            continue
        exemplos = ", ".join(f"`{n}` ({c}:{l})" for c, l, n in lista[:4])
        mais = len(lista) - 4
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L(f"{len(lista)} definição(ões) {pt}",
                    f"{len(lista)} definition(s) {en}"),
            why=L(why_pt, why_en),
            fix=exemplos + (L(f" e mais {mais}", f" and {mais} more")
                            if mais > 0 else ""),
            file=lista[0][0], line=lista[0][1],
        ))
    return True


#: Runs a module without the project's folder in `sys.path`: a `types.py` of the
#: student's would take the place of Python's own.
_MODULO = ("import runpy, sys; sys.path = [p for p in sys.path if p]; "
           "del sys.argv[0]; runpy.run_module(sys.argv[0], "
           "run_name='__main__')")


class _Ferramenta(NamedTuple):
    comando: tuple[str, ...]
    #: The venv it belongs to: a project's own, `pipx`'s or `uv tool`'s.
    venv: Path | None = None
    #: The `--user` folder it belongs to.
    pasta: Path | None = None


def _ferramenta(modulo: str) -> _Ferramenta | None:
    """How to run the `flake8` or `mypy` that `make lint` would: the one on the
    `PATH`. In the project's venv it is the only one that sees its packages."""
    import importlib.util

    caminho = shutil.which(modulo)
    #: `pyenv` and `asdf` put there a script that looks for the real one, which
    #: the sandbox does not have.
    if caminho is None or Path(caminho).parent.name == "shims":
        if importlib.util.find_spec(modulo) is not None:
            return _Ferramenta(("python3", "-c", _MODULO, modulo))
        if caminho is None:
            return None
    real = Path(caminho).resolve()
    base = real.parent.parent
    if (base / "pyvenv.cfg").is_file():
        return _Ferramenta(("python3", "-c", _MODULO, modulo), venv=base)
    return _Ferramenta((str(real),),
                       pasta=None if real.is_relative_to("/usr") else base)


def _corre_ferramenta(ctx: Ctx, ferramenta: _Ferramenta, argumentos,
                      pasta: Path):
    """Isolated, because the project's configuration may name plugins, and a
    plugin is code."""
    import site

    comando, venv, base = ferramenta
    return _corre_python(
        ctx, (*comando, *argumentos), pasta, timeout=120, venv=venv,
        leitura=() if base is None else tuple(
            p for p in (base / "bin", base / "lib") if p.exists()),
        env={"PYTHONUSERBASE": str(base or site.getuserbase()),
             #: An exercise may import from another one's folder.
             **({"MYPYPATH": str(ctx.work)} if ctx.contrato.exercicios
                and pasta != ctx.work / "." else {})})


def _problemas(r) -> list[str]:
    return [linha for linha in r.stdout.splitlines()
            if linha.strip() and not linha.startswith(("Found ", "Success"))]


def _outra_opiniao(ctx: Ctx, ferramenta, extra: list[str], pasta: Path):
    """What is wrong with the types when `mypy .` stops without checking them.

    It stops when a file has two names, `schema` and `src.schema`: a `src/` with
    no `__init__.py`. That is about how mypy is called, so it is called in the
    two ways that settle the name. Only what both refuse is an error; `None` if
    neither gave an answer.
    """
    pastas = sorted(ctx.work / p for p in _pastas_de_topo(ctx) if p != ".") \
        if pasta == ctx.work / "." else []
    modos = [[(pasta, ["--explicit-package-bases"])]]
    if pastas:
        modos.append([(p, []) for p in pastas])
    erros: list[list[str]] = []
    for modo in modos:
        corridas = [_corre_ferramenta(ctx, ferramenta, [*extra, *mais, "."],
                                      onde) for onde, mais in modo]
        if all(r.status == 0 for r in corridas):
            return []
        if all(r.status in (0, 1) for r in corridas):
            erros.append([e for r in corridas for e in _problemas(r)])
    return erros[0] if len(erros) == len(modos) else None


def fase_lint(ctx: Ctx) -> bool | None:
    from .project import como_instalar, nao_instalado

    #: In the modules each exercise is a project of its own. Everywhere else
    #: it is at the root, where `make lint` runs and the configuration is.
    #: With a file there too, the root's run already sees the folders.
    topo = _pastas_de_topo(ctx) if ctx.contrato.exercicios else set()
    pastas = ["."] if "." in topo or not topo else sorted(topo)
    pedidos = [(nome, extra) for nome, ligado, extra in (
        ("flake8", ctx.contrato.flake8, ["--jobs=1"]),
        ("mypy", ctx.contrato.mypy, list(ctx.contrato.mypy_flags))) if ligado]
    if not pedidos:
        return NOT_ASKED
    correu = False
    for nome, extra in pedidos:
        ferramenta = _ferramenta(nome)
        if ferramenta is None:
            ctx.report.leave_out("lint", L("o que o ", "what ", "ce que ")
                                 + "`make lint` "
                                 + L("vê", "sees", "voit"),
                                 nao_instalado(nome),
                                 como_instalar(nome))
            continue
        erros: list[str] = []
        queixa = ""
        for pasta in pastas:
            r = _corre_ferramenta(ctx, ferramenta, [*extra, "."],
                                  ctx.work / pasta)
            achados = _problemas(r) if r.status else []
            if nome == "mypy" and r.status == 2:
                queixa = achados[0] if achados else r.stderr.strip()[-200:]
                achados = _outra_opiniao(ctx, ferramenta, extra,
                                         ctx.work / pasta) or []
            elif r.status and not achados:
                queixa = (r.stderr.strip().splitlines() or [r.diagnosis])[-1]
            erros += achados
        correu = correu or bool(erros) or not queixa
        if queixa:
            ctx.report.leave_out("lint", f"`{nome} .`", L(
                f"parou sem ver tudo: {queixa}",
                f"it stopped without seeing everything: {queixa}",
                f"il s'est arrêté sans tout voir : {queixa}"),
                L("vê se o teu `make lint` passa", "see if your `make lint` "
                  "passes", "vois si ton `make lint` passe"))
        if erros:
            aviso = nome == "mypy" and ctx.contrato.mypy_aviso
            ctx.report.add(Finding(
                severity=Severity.WARN if aviso else Severity.FAIL,
                title=L(f"`{nome}` encontrou {len(erros)} problema(s)",
                        f"`{nome}` found {len(erros)} problem(s)"),
                why=L("O subject exige o código limpo no `flake8` e no "
                      "`mypy`; na avaliação corre-se o `make lint`.",
                      "The subject requires clean code under `flake8` and "
                      "`mypy`; the evaluation runs `make lint`."),
                fix="\n".join(erros[:8]) + (
                    L(f"\n… e mais {len(erros) - 8}",
                      f"\n… and {len(erros) - 8} more")
                    if len(erros) > 8 else ""),
                evidence="\n".join(erros[:20]),
            ))
    return True if correu else None


def fase_projeto(ctx: Ctx) -> bool | None:
    """Makefile with the required rules, README and `.gitignore`."""
    regras = ctx.contrato.makefile
    readme = getattr(ctx.subject, "readme", False)
    if not regras and not readme and not ctx.contrato.gitignore:
        return NOT_ASKED
    if regras:
        makefile = ctx.work / "Makefile"
        if not makefile.is_file():
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L("Falta o Makefile", "The Makefile is missing"),
                why=L("O subject pede um Makefile com as regras "
                      + ", ".join(regras) + ".",
                      "The subject asks for a Makefile with the rules "
                      + ", ".join(regras) + "."),
                fix=L("Cria-o na raiz; o `lint` corre `flake8 .` e `mypy .` "
                      "com as flags do subject.",
                      "Create it at the root; `lint` runs `flake8 .` and "
                      "`mypy .` with the subject's flags."),
            ))
        else:
            from .project import _read, make_targets

            texto = _read(makefile)
            alvos, _, certo = make_targets(ctx.work, corre=False)
            falta = [r for r in regras if r not in alvos]
            if falta and not certo:
                ctx.report.leave_out(
                    "project", L("as regras ", "the rules ", "les règles ")
                    + ", ".join(falta), L(
                        "não as vejo escritas, e só o `make` a correr sabe se "
                        "existem",
                        "I do not see them written, and only a running `make` "
                        "knows if they exist",
                        "je ne les vois pas écrites, et seul `make` en "
                        "tournant sait si elles existent"),
                    "make -n " + " ".join(falta))
            elif falta:
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L("O Makefile não tem: " + ", ".join(falta),
                            "The Makefile lacks: " + ", ".join(falta)),
                    why=L("O subject pede as regras " + ", ".join(regras)
                          + ".",
                          "The subject asks for the rules "
                          + ", ".join(regras) + "."),
                    fix=L("Acrescenta-as. Na avaliação, o `make lint` e o "
                          "`make run` são dos primeiros a correr.",
                          "Add them. In the evaluation, `make lint` and "
                          "`make run` are among the first to run."),
                    file="Makefile",
                ))
            presentes = [r for r in regras if r in alvos]
            if presentes:
                ctx.report.leave_out(
                    "project", " · ".join(f"`make {r}`" for r in presentes),
                    L("vi que a regra existe, não a corri",
                      "I saw that the rule exists, I did not run it",
                      "j'ai vu que la règle existe, je ne l'ai pas lancée"))
            if "lint" in regras and "lint" in alvos:
                regra = re.search(r"^[^\t#:=\n]*\blint\b[^:=\n]*:(?!=)", texto,
                                  re.M)
                bloco = texto[regra.end():].split("\n\n", 1)[0] if regra \
                    else ""
                #: The flags may be in a variable (`MYPY_FLAGS = ...`) at the
                #: top: they are searched in the whole Makefile, not just the rule.
                faltam = [f for f in MYPY_FLAGS if f not in texto]
                if "mypy" in bloco and faltam:
                    ctx.report.add(Finding(
                        severity=Severity.WARN,
                        title=L("O `make lint` não passa ao mypy: "
                                + " ".join(faltam),
                                "`make lint` does not give mypy: "
                                + " ".join(faltam)),
                        why=L("O subject diz que o `lint` implica estas flags.",
                              "The subject says `lint` implies these flags."),
                        fix="mypy . " + " ".join(MYPY_FLAGS),
                        file="Makefile",
                    ))
    if readme and (ctx.work / "README.md").is_file():
        ctx.report.leave_out(
            "project", L("o que diz o README.md", "what README.md says",
                         "ce que dit le README.md"),
            L("vi que existe, não o li", "I saw that it exists, I did not "
              "read it", "j'ai vu qu'il existe, je ne l'ai pas lu"))
    elif readme:
        ctx.report.add(Finding(
            severity=Severity.FAIL,
            title=L("Falta o README.md", "README.md is missing"),
            why=L("O subject exige um README.md na raiz, em inglês, com a "
                  "primeira linha em itálico (os logins), Description, "
                  "Instructions e Resources (com o uso de IA).",
                  "The subject requires a README.md at the root, in English, "
                  "with the first line in italics (the logins), Description, "
                  "Instructions and Resources (with the use of AI)."),
            fix=L("Cria-o antes de entregar.", "Create it before handing in."),
        ))
    if ctx.contrato.gitignore and not (ctx.work / ".gitignore").is_file():
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("Falta o .gitignore", ".gitignore is missing"),
            why=L("O subject pede um `.gitignore` para os artefactos do "
                  "Python.",
                  "The subject asks for a `.gitignore` for Python artifacts."),
            fix="__pycache__/\n*.pyc\n.mypy_cache/\n.venv/",
        ))
    return True


# ---------------------------------------------------------------------------
#  The examples
# ---------------------------------------------------------------------------

#: Runs a function from a file, with `input()` echoing what it reads — like in
#: a terminal, where what you type appears after the question. It is what makes
#: the output match, letter for letter, the subject's example.
_CHAMA = """
import builtins, importlib.util, json, sys
_le = builtins.input
def _ecoa(pergunta=""):
    valor = _le(pergunta)
    print(valor)
    return valor
builtins.input = _ecoa
spec = importlib.util.spec_from_file_location("aluno", sys.argv[1])
modulo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(modulo)
getattr(modulo, sys.argv[2])(*json.loads(sys.argv[3]))
"""


def _em_falta(caso: Caso, saida: str) -> list[str]:
    """What the case asks for and the output does not show."""
    linhas = [" ".join(linha.split()) for linha in
              re.sub(r"\x1b\[[\d;]*m", "", saida).splitlines()]
    junto = " ".join(linhas)
    escritos = re.findall(r"[0-9]+(?:\.[0-9]+)?", junto)
    #: `9,650` and `9 650` are 9650 too. One separator at a time, and never from
    #: one line to the next: `1,500 800` is two numbers.
    for milhar in ",.' _":
        grupos = re.compile(rf"(?<!\d)(?=(\d{{1,3}}(?:{re.escape(milhar)}\d{{3}})"
                            r"+(?:\.\d+)?)(?!\d))")
        escritos += [n.replace(milhar, "") for linha in linhas
                     for n in grupos.findall(linha)]
    numeros = {float(n) for n in escritos}
    return [t for t in caso.contem if " ".join(t.split()) not in junto] \
        + [str(n) for n in caso.numeros if n not in numeros]


def _nao_mostra(exemplo: str, falta: list[str], stdout: str) -> Finding:
    """The finding of an example whose output lacks something."""
    return Finding(
        severity=Severity.FAIL,
        title=L(f"{exemplo} não mostra o que o subject pede",
                f"{exemplo} does not show what the subject asks for",
                f"{exemplo} n'affiche pas ce que demande le sujet"),
        why=L("A frase à volta é tua, mas falta isto, que está no "
              "exemplo do subject: ",
              "The wording around it is yours, but this is "
              "missing, and it is in the subject's example: ",
              "La phrase autour est la tienne, mais il manque "
              "ceci, qui est dans l'exemple du sujet : ")
        + "; ".join(f"«{t}»" for t in falta),
        fix=L("Corre o mesmo comando e confere estes valores.",
              "Run the same command and check these values.",
              "Lance la même commande et vérifie ces valeurs."),
        evidence=L("saída:\n", "output:\n") + stdout[-1500:],
    )


def _normaliza(texto: str) -> list[str]:
    return [linha.rstrip() for linha in texto.strip("\n").splitlines()]


#: What a Python needs from the folder it was installed in. Never the folder
#: itself: with `./configure --prefix=$HOME`, that is the whole home.
_DO_PYTHON = ("bin", "lib", "lib64", "share/terminfo", "share/zoneinfo")


def _executavel() -> Path:
    """The base Python's own file, as the `venv` module takes it: in a venv made
    with `--copies`, `sys.executable` is a copy that does not find its library."""
    return Path(getattr(sys, "_base_executable", "")
                or sys.executable).resolve()


def _python_do_venv(venv: Path) -> Path:
    """The Python a venv was made from. With `--copies` the one in the venv is
    a file of its own, that does not find its library: `pyvenv.cfg` says where
    the original is."""
    python = (venv / "bin" / "python3").resolve()
    if not python.is_relative_to(venv):
        return python
    casa = next((valor.strip() for chave, _, valor in (
        linha.partition("=")
        for linha in (venv / "pyvenv.cfg").read_text().splitlines())
        if chave.strip() == "home"), "")
    original = next((Path(casa) / lib.name
                     for lib in venv.glob("lib/python3*")), python)
    return original.resolve() if original.exists() else python


@contextmanager
def _python_da_caixa(venv: Path | None = None):
    """The Python that runs ft42, or a venv's, as it can start in the sandbox.

    Gives its path and the folders it reads. Without `sudo`, Python comes from
    `uv` or `pyenv` and lives in the home, which the sandbox does not have; and
    a venv holds only links to it, often through a folder that is itself a link
    (`cpython-3.12-linux-…`). Mounting the venv alone, or the base alone, left
    links to nowhere and correct code failed. So the base goes in by its real
    path, and a venv is replaced by one with the same packages whose links are
    all real paths.
    """
    from . import jail

    if not jail.available().is_real:
        yield str(venv / "bin" / "python3") if venv else sys.executable, ()
        return

    if venv is None:
        base = Path(sys.base_prefix).resolve()
        executavel = _executavel()
        if sys.prefix != sys.base_prefix:
            venv = Path(sys.prefix).resolve()
    else:
        executavel = _python_do_venv(venv)
        base = executavel.parent.parent
    leitura = [*(base / parte for parte in _DO_PYTHON), executavel]
    if venv is None:
        yield str(executavel), tuple(leitura)
        return

    with tempfile.TemporaryDirectory(prefix="ft42-venv-") as pasta:
        copia = Path(pasta).resolve() / venv.name
        (copia / "bin").mkdir(parents=True)
        (copia / "bin" / "python3").symlink_to(executavel)
        for parte in ("lib", "lib64"):
            if (venv / parte).exists():
                real = (venv / parte).resolve()
                (copia / parte).symlink_to(real)
                leitura.append(real)
        opcoes = (venv / "pyvenv.cfg").read_text().splitlines()
        (copia / "pyvenv.cfg").write_text("\n".join(
            [f"home = {base / 'bin'}",
             *(o for o in opcoes if o.partition("=")[0].strip() != "home")])
            + "\n")
        yield str(copia / "bin" / "python3"), (*leitura, copia)


def _corre_python(ctx: Ctx, argv: tuple[str, ...], pasta: Path,
                  stdin: str = "", timeout: float = 20,
                  leitura: tuple[Path, ...] = (), env: dict | None = None,
                  venv: Path | None = None):
    """Runs a command isolated; `python3` in it is the Python that runs ft42,
    or the one of `venv`."""
    import site

    from . import runner

    #: The student's code runs isolated: the copy is the only writable folder.
    #: Python and the packages installed with `--user` (The Matrix's pandas)
    #: enter read-only, so an installed module does not look missing.
    with _python_da_caixa(venv) as (python, do_python):
        return runner.run(
            [python if a in ("python3", "python") else a for a in argv],
            cwd=pasta, stdin=stdin, timeout=timeout,
            env={"PYTHONDONTWRITEBYTECODE": "1",
                 "PYTHONIOENCODING": "utf-8", **(env or {})},
            jaula=ctx.work,
            so_leitura=(*do_python, Path(site.getusersitepackages()),
                        *leitura))


def _corre_caso(ctx: Ctx, pasta: Path, caso: Caso, ficheiro: str | None):
    #: It runs in the exercise's folder, and may import from another one's.
    raiz = {"PYTHONPATH": str(ctx.work)}
    if caso.funcao:
        import json

        return _corre_python(
            ctx, ("python3", "-c", _CHAMA, ficheiro or "", caso.funcao,
                  json.dumps(list(caso.argumentos))), pasta, caso.stdin,
            env=raiz)
    return _corre_python(ctx, caso.comando, pasta, caso.stdin, env=raiz)


def _python_arranca(ctx: Ctx) -> bool:
    """Whether Python itself starts in the sandbox, before blaming the student.

    A Homebrew one, for example, needs libraries from outside its folder. The
    system's always starts, and is not tried.
    """
    if _executavel().is_relative_to("/usr"):
        return True
    r = _corre_python(ctx, ("python3", "-c", ""), ctx.work)
    if r.ok:
        return True
    ctx.report.add(Finding(
        severity=Severity.WARN,
        title=L("Não corri os exemplos: este Python não arranca isolado",
                "I did not run the examples: this Python does not start "
                "isolated",
                "Je n'ai pas lancé les exemples : ce Python ne démarre pas "
                "isolé"),
        fault=Fault.ENVIRONMENT,
        why=L(f"Não é um erro teu. O ft42 corre com `{sys.executable}`, que "
              "precisa de ficheiros fora da pasta dele.",
              f"Not your mistake. ft42 runs with `{sys.executable}`, which "
              "needs files from outside its folder.",
              f"Ce n'est pas ton erreur. ft42 tourne avec `{sys.executable}`, "
              "qui a besoin de fichiers hors de son dossier."),
        fix=L("Corre o ft42 com o `python3` do sistema.",
              "Run ft42 with the system's `python3`.",
              "Lance ft42 avec le `python3` du système."),
        evidence=r.stderr.strip()[-600:],
    ))
    return False


def _ficheiro_do_caso(ctx: Ctx, exercicio, caso: Caso) -> str | None:
    """The file the case runs: the one with the function's name, or the
    command's, or the exercise's first (Growing Code's ex6 has two)."""
    if exercicio is None:
        nomes = [c for c in caso.comando if c.endswith(".py")]
        return str(ctx.work / nomes[0]) if nomes else None
    for caminho in exercicio.caminhos:
        stem = Path(caminho).stem
        if stem == caso.funcao or Path(caminho).name in caso.comando:
            return str(ctx.work / caminho)
    return str(ctx.work / exercicio.caminhos[0]) if exercicio.caminhos \
        else None


def _le_do_teclado(ctx: Ctx, ficheiro: str) -> bool:
    rel = str(Path(ficheiro).relative_to(ctx.work))
    arvore = ctx.arvores.get(rel)
    return arvore is not None and any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
        and n.func.id == "input" for n in ast.walk(arvore))


def _e_do_aluno(ctx: Ctx, pasta: Path, modulo: str) -> bool:
    """Whether the missing module should be a student's file (and so is theirs)."""
    raiz = modulo.split(".")[0]
    return any((p / f"{raiz}.py").exists() or (p / raiz).is_dir()
               for p in (pasta, ctx.work)) or raiz.startswith("ft_")


def fase_exemplos(ctx: Ctx) -> bool | None:
    """The subject's examples. `None` when not one output was compared."""
    from . import runner

    grupos: list[tuple[str, Path, Exercicio | None, tuple[Caso, ...]]] = [
        (f"ex{e.numero}", ctx.work / e.pasta.strip("/"), e, e.casos)
        for e in ctx.contrato.exercicios if e.casos]
    if ctx.contrato.casos:
        grupos.append(("", ctx.work, None, ctx.contrato.casos))
    comportamento = L("o que o teu código faz", "what your code does",
                      "ce que fait ton code")
    if not grupos:
        programa = next((f for f in ctx.contrato.ficheiros
                         if f.endswith(".py")), "")
        ctx.report.leave_out(
            "examples", comportamento + (f" (`{programa}`)" if programa
                                         else ""),
            L("não o corri nem uma vez: ainda não tenho exemplos deste projeto",
              "I did not run it even once: I have no examples of this project "
              "yet",
              "je ne l'ai pas lancé une seule fois : je n'ai pas encore "
              "d'exemples de ce projet"),
            L("corre-o com os exemplos do subject",
              "run it with the subject's examples",
              "lance-le avec les exemples du sujet"))
        return None
    if not _python_arranca(ctx):
        ctx.report.leave_out("examples", comportamento, L(
            "este Python não arranca isolado", "this Python does not start "
            "isolated", "ce Python ne démarre pas isolé"))
        return None
    comparados = 0
    so_correram: list[str] = []
    por_correr = [f"ex{e.numero}" for e in ctx.contrato.exercicios
                  if not e.casos]
    for rotulo, pasta, exercicio, casos in grupos:
        if exercicio is not None and any(
                c not in ctx.arvores for c in exercicio.caminhos):
            #: Already said it is missing, or does not parse -- unless what
            #: does not parse as Python is a `requirements.txt`.
            if all(c in ctx.arvores or not c.endswith(".py")
                   for c in exercicio.caminhos):
                por_correr.append(rotulo)
            else:
                #: Its examples count, and did not pass.
                ctx.report.total_cases += sum(
                    1 for c in casos if c.comparado)
            continue
        for caso in casos:
            ficheiro = _ficheiro_do_caso(ctx, exercicio, caso)
            if not caso.stdin and ficheiro and _le_do_teclado(ctx, ficheiro):
                #: Without the example's input, an `input()` gave `EOFError` —
                #: and that would be accusing correct code. It only runs with `stdin`.
                por_correr.append(rotulo or " ".join(caso.comando))
                continue
            ctx.report.total_cases += 1
            descricao = (f"{caso.funcao}("
                         + ", ".join(repr(a) for a in caso.argumentos) + ")"
                         if caso.funcao else " ".join(caso.comando))
            nome = (f"{rotulo}: " if rotulo else "") + f"`{descricao}`"
            r = _corre_caso(ctx, pasta, caso, ficheiro)
            rebentou = "Traceback (most recent call last)" in r.stderr
            if r.timed_out:
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{nome} não acabou em 20 s",
                            f"{nome} did not finish in 20 s"),
                    why=L("Um ciclo que não acaba, ou um `input()` à espera "
                          "de mais do que o exemplo dá.",
                          "A loop that never ends, or an `input()` waiting "
                          "for more than the example gives."),
                    fix=L("Corre-o à mão com a entrada do exemplo.",
                          "Run it by hand with the example's input."),
                ))
                continue
            if r.encheu:
                porque, procura = runner.sobre_o_espaco()
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{nome} passou o limite de espaço",
                            f"{nome} went over the space limit",
                            f"{nome} a dépassé la limite d'espace"),
                    why=porque, fix=procura, evidence=r.stderr[-1500:],
                ))
                continue
            falta_mod = re.search(r"ModuleNotFoundError: No module named "
                                  r"'([\w.]+)'", r.stderr)
            if rebentou and falta_mod and not _e_do_aluno(
                    ctx, pasta, falta_mod.group(1)):
                ctx.report.total_cases -= 1
                ctx.report.add(Finding(
                    severity=Severity.HINT,
                    title=L(f"{nome} precisa de "
                            f"`{falta_mod.group(1)}`, que não está instalado",
                            f"{nome} needs "
                            f"`{falta_mod.group(1)}`, which is not installed"),
                    fault=Fault.ENVIRONMENT,
                    why=L("Não é um erro teu: falta a dependência nesta "
                          "máquina, e o exemplo ficou por correr.",
                          "Not your mistake: the dependency is missing on "
                          "this machine, and the example did not run."),
                    fix=f"python3 -m pip install --user "
                        f"{falta_mod.group(1).split('.')[0]}",
                    error=f"no module {falta_mod.group(1)}", names=(nome,),
                ))
                por_correr.append(rotulo or descricao)
                continue
            if rebentou and not caso.traceback:
                ultima = [l for l in r.stderr.strip().splitlines() if l][-1:]
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{nome} rebentou: {''.join(ultima)}",
                            f"{nome} crashed: {''.join(ultima)}"),
                    why=runner.com_talvez(L(
                          "O subject: um programa que rebenta com uma "
                          "excepção não tratada é considerado não "
                          "funcional.",
                          "The subject: a program that crashes with an "
                          "unhandled exception is considered non-functional."),
                          r),
                    fix=L("Trata a excepção com `try`/`except`, ou evita-a.",
                          "Handle the exception with `try`/`except`, or "
                          "avoid it."),
                    evidence=r.stderr[-1500:],
                    #: The same lines of the same files, all the way down.
                    error=r.stderr, names=(nome,),
                ))
                continue
            if caso.exato and _normaliza(r.stdout) != _normaliza(caso.saida):
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{nome}: a saída não é a do "
                            "subject",
                            f"{nome}: the output is not the "
                            "subject's"),
                    why=L("Este exemplo é determinista: a saída tem de ser "
                          "igual, linha a linha.",
                          "This example is deterministic: the output must "
                          "match, line by line."),
                    fix=L("Compara com o exemplo, a começar pela primeira "
                          "linha diferente.",
                          "Compare with the example, starting at the first "
                          "different line."),
                    evidence=L("esperado:\n", "expected:\n") + caso.saida.strip("\n")
                    + L("\n--- obtido:\n", "\n--- got:\n") + r.stdout.strip("\n"),
                ))
                continue
            falta = _em_falta(caso, r.stdout + "\n" + r.stderr)
            if falta:
                ctx.report.add(_nao_mostra(nome, falta,
                                           r.stdout))
                continue
            if caso.comparado:
                comparados += 1
                ctx.report.passed_cases += 1
            else:
                ctx.report.total_cases -= 1
                ctx.report.only_ran += 1
                so_correram.append(rotulo or descricao)
    if so_correram:
        ctx.report.leave_out(
            "examples", L("o que o teu código escreve: ",
                          "what your code prints: ",
                          "ce que ton code affiche : ")
            + ", ".join(dict.fromkeys(so_correram)),
            L("correu sem rebentar, mas não comparei a saída",
              "it ran without crashing, but I did not compare the output",
              "il a tourné sans planter, mais je n'ai pas comparé la sortie"),
            L("compara-a com os exemplos do subject",
              "compare it with the subject's examples",
              "compare-la avec les exemples du sujet"))
    if por_correr:
        ctx.report.leave_out(
            "examples", L("o que o teu código faz: ", "what your code does: ",
                          "ce que fait ton code : ")
            + ", ".join(dict.fromkeys(por_correr)),
            L("não o corri", "I did not run it", "je ne l'ai pas lancé"),
            L("corre-o com os exemplos do subject",
              "run it with the subject's examples",
              "lance-le avec les exemples du sujet"))
    return True if comparados else None


#: The Python pipeline. Only the first blocks, and only when there is nothing.
PIPELINE = (
    ("entregáveis", fase_entregaveis, True),
    ("ficheiros a mais", fase_lixo, False),
    ("sintaxe", fase_sintaxe, False),
    ("autorizadas", fase_autorizadas, False),
    ("estilo", fase_estilo, False),
    ("lint", fase_lint, False),
    ("projeto", fase_projeto, False),
    ("exemplos", fase_exemplos, False),
)

#: The phase that looks at what the code does, and not only at its form.
PROOF = frozenset({"examples"})

PHASE_IDS = {
    "entregáveis": "deliverables",
    "ficheiros a mais": "strays",
    "sintaxe": "syntax",
    "autorizadas": "authorized",
    "estilo": "style",
    "lint": "lint",
    "projeto": "project",
    "exemplos": "examples",
}

PHASE_HELP = {
    "syntax": ("cada ficheiro lê-se como Python 3.10",
               "every file parses as Python 3.10"),
    "authorized": ("só os módulos e as funções que o exercício autoriza",
                   "only the modules and functions the exercise authorizes"),
    "style": ("anotações de tipo e docstrings, como o subject pede",
              "type hints and docstrings, as the subject asks"),
    "lint": ("flake8 e mypy com as flags do `make lint`",
             "flake8 and mypy with the `make lint` flags"),
    "project": ("Makefile com as regras pedidas, README e .gitignore",
                "Makefile with the required rules, README and .gitignore"),
    "examples": ("os exemplos do subject: correm, e os exactos batem",
                 "the subject's examples: they run, and the exact ones "
                 "match"),
}


def avalia(source: Path, subject, report: Report, contrato: ContratoPy, *,
           only=None, skip=frozenset(), fail_fast=False, avisa=None) -> Report:
    """Runs the Python pipeline on an isolated copy of the project."""
    from .project import run_phases
    from .sandbox import Sandbox

    caixa = Sandbox(Path(source))
    with caixa as work:
        caixa.explica(report)
        ctx = Ctx(subject=subject, contrato=contrato, work=work, report=report)
        run_phases(PIPELINE, PHASE_IDS, ctx, report, proof=PROOF, only=only,
                   skip=skip, fail_fast=fail_fast, avisa=avisa)
    return report
