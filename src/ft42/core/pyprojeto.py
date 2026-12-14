"""Os projetos de Python do Common Core: os módulos (`ex0/` … `exN/`) e os
projetos grandes (A-Maze-ing, Fly-in, call me maybe, Pacman, …).

O motor de C (`project.py`) vive de Makefile, Norma, `nm` e sanitizer — nada
disso se aplica aqui. O que os subjects de Python pedem é outra coisa, e é
quase sempre a mesma em todos:

- os ficheiros na pasta certa (`ex3/ft_harvest_total.py`);
- Python 3.10 ou mais recente;
- só as funções e os módulos que o exercício autoriza;
- anotações de tipo e docstrings (PEP 257);
- `flake8` e `mypy` sem erros;
- nos projetos, um Makefile com `install`, `run`, `debug`, `clean` e `lint`,
  um README e um `.gitignore`;
- e o comportamento que os exemplos do subject mostram.

**Nenhum falso positivo.** Um tester que acusa código certo é pior do que
nenhum. Por isso:

- uma função do Python fora da lista de autorizadas é um **aviso**, não uma
  falha: os subjects listam `len(), print()` e raramente o `range` ou o `str`
  — só quem avalia decide;
- `Authorized: None` não se verifica (é ambíguo);
- um exemplo cuja saída depende do acaso só tem de correr sem rebentar; a
  comparação exacta é só para os casos marcados `exato = true`, que foram
  confirmados à mão contra o subject;
- sem `flake8` ou `mypy` instalados, a fase diz como os instalar e não acusa.
"""

from __future__ import annotations

import ast
import builtins
import fnmatch
import re
import shutil
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from .idioma import L
from .verdict import Fault, Finding, Report, Severity

#: O que nunca se entrega num projeto de Python.
LIXO = ("__pycache__", "*.pyc", ".mypy_cache", ".pytest_cache", "*.egg-info",
        ".venv", "venv")

#: As flags do `make lint` que os subjects pedem, palavra por palavra.
MYPY_FLAGS = ("--warn-return-any", "--warn-unused-ignores",
              "--ignore-missing-imports", "--disallow-untyped-defs",
              "--check-untyped-defs")

#: Funções do Python que nunca se contam como «não autorizadas»: são sintaxe
#: disfarçada (`super()` numa classe), ou tão básicas que nenhum subject as
#: lista e nenhuma avaliação as recusa.
SEMPRE = {"super", "isinstance", "type", "object", "NotImplemented",
          "__import__", "Exception", "BaseException", "print"}

#: Módulos que servem para escrever anotações — que os subjects exigem. Um
#: `from typing import Any` nunca é uma batota.
MODULOS_SEMPRE = {"typing", "collections", "__future__", "typing_extensions"}

#: Os nomes das funções que o Python traz (as excepções não contam).
FUNCOES_DO_PYTHON = {
    nome for nome in dir(builtins)
    if callable(getattr(builtins, nome)) and not nome.startswith("_")
    and not (isinstance(getattr(builtins, nome), type)
             and issubclass(getattr(builtins, nome), BaseException))
}


# ---------------------------------------------------------------------------
#  O contrato
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Caso:
    """Um exemplo do subject, para correr."""

    comando: tuple[str, ...] = ()
    """`["python3", "ft_x.py", "arg"]`, corrido na pasta do exercício."""
    funcao: str = ""
    """Em vez de um comando: importar o ficheiro e chamar esta função — os
    exercícios que entregam só uma função, sem `if __name__ == "__main__"`."""
    argumentos: tuple = ()
    """Os argumentos da `funcao`, como no subject: `("tomato", 15, "packets")`."""
    stdin: str = ""
    saida: str = ""
    exato: bool = False
    """Comparar o stdout palavra por palavra. Só nos casos confirmados à mão:
    os outros só têm de correr sem rebentar."""
    traceback: bool = False
    """O exemplo mostra um traceback de propósito (o `ft_alembic_4`)."""
    contem: tuple[str, ...] = ()
    """Textos que têm de aparecer na saída, sem impor o resto: o que as
    funções devolvem está no subject, as frases à volta são do aluno."""


@dataclass(frozen=True, slots=True)
class Exercicio:
    numero: int
    nome: str
    pasta: str
    ficheiros: tuple[str, ...]
    autorizadas: tuple[str, ...] = ()
    casos: tuple[Caso, ...] = ()
    anotacoes: bool | None = None
    """Sobrepõe-se ao do contrato: no Growing Code são opcionais do ex0 ao
    ex6 e obrigatórias no ex7."""

    @property
    def caminhos(self) -> tuple[str, ...]:
        pasta = self.pasta.strip("/")
        return tuple(f"{pasta}/{f}" if pasta else f for f in self.ficheiros)


@dataclass(frozen=True, slots=True)
class ContratoPy:
    exercicios: tuple[Exercicio, ...] = ()
    ficheiros: tuple[str, ...] = ()
    """Os ficheiros de um projeto grande (fora dos exercícios)."""
    makefile: tuple[str, ...] = ()
    """As regras que o Makefile tem de ter. Vazio: não se pede Makefile."""
    gitignore: bool = False
    autorizadas_comuns: tuple[str, ...] = ()
    """Valem em todos os exercícios, somadas às de cada um (o FuncMage:
    «All built-in functions are authorized, but eval() and exec()»)."""
    proibidas: tuple[str, ...] = ()
    """Funções cujo uso é falha, mesmo com tudo o resto livre."""
    stdlib: bool = False
    """Qualquer módulo da biblioteca padrão está autorizado…"""
    stdlib_excepto: tuple[str, ...] = ()
    """…menos estes, a não ser que o exercício os liste."""
    anotacoes: bool = True
    docstrings: bool = True
    flake8: bool = True
    mypy: bool = True
    mypy_aviso: bool = False
    """Os erros do mypy são avisos: o subject provoca alguns de propósito
    (o `ft_alembic_4` do The Codex, o código «defeituoso» do Garden Guardian)."""
    mypy_flags: tuple[str, ...] = ()
    """As flags do mypy. Nos projetos, as do `make lint`; nos módulos, nada —
    os subjects dizem «check using mypy .»."""
    casos: tuple[Caso, ...] = ()
    """Os exemplos de um projeto grande, corridos na raiz."""


def le_contrato(dados: dict) -> ContratoPy:
    """O que o `subject.toml` diz sobre a parte de Python."""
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
#  As funções autorizadas
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Autorizadas:
    funcoes: frozenset[str]
    modulos: frozenset[str]
    livre: bool
    """Nada a verificar: `Authorized: None`, ou nenhuma lista."""


def le_autorizadas(lista: tuple[str, ...]) -> Autorizadas:
    """`import sys, sys.argv, len(), print()` em nomes que se comparam.

    Os subjects escrevem a lista de várias maneiras: `print()`, `map`,
    `import math`, `math.sqrt()`, `random.*`, `functools`, `sys, os, site
    modules`, `python-dotenv modules`. Um nome com ponto autoriza o módulo
    da esquerda; um nome que é uma função do Python autoriza a função; o
    resto é um módulo.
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
                    # `dict.keys()`, `set.union()`: métodos de tipos, não
                    # módulos — autorizam o próprio tipo.
                    funcoes.add(nome.split(".")[0])
                continue
            if nome in FUNCOES_DO_PYTHON:
                funcoes.add(nome)
            elif re.fullmatch(r"[A-Za-z_][\w]*", nome):
                modulos.add(nome)
    return Autorizadas(frozenset(funcoes), frozenset(modulos), False)


def _usos(arvore: ast.AST) -> tuple[dict[str, int], dict[str, int]]:
    """As funções do Python chamadas e os módulos importados, com a linha."""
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
#  As fases
# ---------------------------------------------------------------------------


@dataclass
class Ctx:
    subject: object
    contrato: ContratoPy
    work: Path
    report: Report
    arvores: dict[str, ast.Module] = field(default_factory=dict)
    """Os ficheiros que se leram sem erro de sintaxe, pelo caminho relativo."""


def _python_entregue(ctx: Ctx) -> list[Path]:
    fora = ("venv", ".venv", "node_modules", ".git", "__pycache__")
    return sorted(p for p in ctx.work.rglob("*.py")
                  if not any(parte in fora for parte in p.parts))


def fase_entregaveis(ctx: Ctx) -> bool:
    obrigatorios = ficheiros_obrigatorios(ctx.contrato)
    falta = [f for f in obrigatorios if not (ctx.work / f).is_file()]
    for exercicio in ctx.contrato.exercicios:
        perdidos = [c for c in exercicio.caminhos if c in falta]
        if not perdidos:
            continue
        #: O ficheiro existe, mas noutra pasta? É o engano mais comum.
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
    #: Só pára tudo quando não há nada para avaliar.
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
    """Lê cada ficheiro como Python 3.10: o que não se lê não se avalia."""
    for caminho in _python_entregue(ctx):
        rel = str(caminho.relative_to(ctx.work))
        try:
            texto = caminho.read_text(encoding="utf-8")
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
        except UnicodeDecodeError:
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{rel}: não está em UTF-8", f"{rel}: not UTF-8"),
                fix=L("Grava-o em UTF-8.", "Save it as UTF-8."),
                file=rel,
            ))
    return True


def fase_autorizadas(ctx: Ctx) -> bool:
    contrato = ctx.contrato
    for exercicio in contrato.exercicios:
        lista = (*contrato.autorizadas_comuns, *exercicio.autorizadas)
        regra = le_autorizadas(lista)
        _proibidas(ctx, exercicio)
        if regra.livre:
            continue
        pasta = exercicio.pasta.strip("/")
        base = ctx.work / pasta
        #: Os módulos do próprio aluno: ficheiros e pacotes da pasta do
        #: exercício (o DataDeck pede cada exercício «como um pacote»), e as
        #: pastas de topo do repositório (o `alchemy/` do The Codex).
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
    return True


def _proibidas(ctx: Ctx, exercicio: Exercicio) -> None:
    """O que o subject proíbe sempre (`eval`, `exec`) é falha, não aviso."""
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
    """Anotações de tipo e docstrings, como os subjects pedem."""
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


def _ferramenta(modulo: str) -> list[str] | None:
    """Como correr `flake8` ou `mypy`, se estiverem instalados."""
    caminho = shutil.which(modulo)
    if caminho:
        return [caminho]
    import importlib.util

    if importlib.util.find_spec(modulo) is not None:
        return [sys.executable, "-m", modulo]
    return None


def fase_lint(ctx: Ctx) -> bool:
    from . import runner

    pastas = sorted({Path(c).parts[0] if len(Path(c).parts) > 1 else "."
                     for c in ctx.arvores}) or ["."]
    em_falta = []
    for nome, ligado, extra in (("flake8", ctx.contrato.flake8, []),
                                ("mypy", ctx.contrato.mypy,
                                 list(ctx.contrato.mypy_flags))):
        if not ligado:
            continue
        comando = _ferramenta(nome)
        if comando is None:
            em_falta.append(nome)
            continue
        erros: list[str] = []
        for pasta in pastas:
            r = runner.run([*comando, *extra, "."], cwd=ctx.work / pasta,
                           timeout=120)
            if r.status != 0:
                erros += [linha for linha in r.stdout.splitlines()
                          if linha.strip() and not linha.startswith(
                              ("Found ", "Success"))]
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
    if em_falta:
        ctx.report.add(Finding(
            severity=Severity.HINT,
            title=L(f"Não verifiquei com {' nem '.join(em_falta)}: não estão "
                    "instalados",
                    f"I did not check with {' or '.join(em_falta)}: they are "
                    "not installed"),
            fault=Fault.ENVIRONMENT,
            why=L("A avaliação corre-os. Sem eles, esta parte fica por ver.",
                  "The evaluation runs them. Without them, this part is "
                  "unchecked."),
            fix=f"python3 -m pip install --user {' '.join(em_falta)}",
        ))
    return True


def fase_projeto(ctx: Ctx) -> bool:
    """Makefile com as regras pedidas, README e `.gitignore`."""
    regras = ctx.contrato.makefile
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
            texto = makefile.read_text(errors="replace")
            alvos = set(re.findall(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", texto,
                                   re.M))
            falta = [r for r in regras if r not in alvos]
            if falta:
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
            if "lint" in regras and "lint" in alvos:
                bloco = texto.split("lint:", 1)[1].split("\n\n", 1)[0]
                #: As flags podem estar numa variável (`MYPY_FLAGS = ...`) no
                #: topo: procuram-se no Makefile todo, não só na regra.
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
    if getattr(ctx.subject, "readme", False) and not (
            ctx.work / "README.md").is_file():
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
#  Os exemplos
# ---------------------------------------------------------------------------

#: Corre uma função de um ficheiro, com o `input()` a ecoar o que lê —
#: como num terminal, onde o que se escreve aparece a seguir à pergunta. É o
#: que torna a saída igual, letra a letra, à do exemplo do subject.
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


def _normaliza(texto: str) -> list[str]:
    return [linha.rstrip() for linha in texto.strip("\n").splitlines()]


def _corre_caso(ctx: Ctx, pasta: Path, caso: Caso, ficheiro: str | None):
    from . import runner

    if caso.funcao:
        import json

        argv = [sys.executable, "-c", _CHAMA, ficheiro or "", caso.funcao,
                json.dumps(list(caso.argumentos))]
    else:
        argv = [sys.executable if c in ("python3", "python") else c
                for c in caso.comando]
    import site

    #: O código do aluno corre isolado: a cópia é a única pasta escrevível.
    #: O Python e os pacotes instalados com `--user` (o pandas do The Matrix)
    #: entram só de leitura, para um módulo instalado não parecer em falta.
    return runner.run(argv, cwd=pasta, stdin=caso.stdin, timeout=20,
                      env={"PYTHONDONTWRITEBYTECODE": "1",
                           "PYTHONIOENCODING": "utf-8"},
                      jaula=ctx.work,
                      so_leitura=(Path(sys.prefix),
                                  Path(site.getusersitepackages())))


def _ficheiro_do_caso(ctx: Ctx, exercicio, caso: Caso) -> str | None:
    """O ficheiro que o caso corre: o que tem o nome da função, ou o do
    comando, ou o primeiro do exercício (o ex6 do Growing Code tem dois)."""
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
    """Se o módulo em falta devia ser um ficheiro do aluno (e então é dele)."""
    raiz = modulo.split(".")[0]
    return any((p / f"{raiz}.py").exists() or (p / raiz).is_dir()
               for p in (pasta, ctx.work)) or raiz.startswith("ft_")


def fase_exemplos(ctx: Ctx) -> bool:
    grupos: list[tuple[str, Path, Exercicio | None, tuple[Caso, ...]]] = [
        (f"ex{e.numero}", ctx.work / e.pasta.strip("/"), e, e.casos)
        for e in ctx.contrato.exercicios if e.casos]
    if ctx.contrato.casos:
        grupos.append(("", ctx.work, None, ctx.contrato.casos))
    for rotulo, pasta, exercicio, casos in grupos:
        if exercicio is not None and any(
                c not in ctx.arvores for c in exercicio.caminhos):
            continue  # já se disse que falta, ou que não se lê
        for caso in casos:
            ficheiro = _ficheiro_do_caso(ctx, exercicio, caso)
            if not caso.stdin and ficheiro and _le_do_teclado(ctx, ficheiro):
                #: Sem a entrada do exemplo, um `input()` dava `EOFError` — e
                #: isso seria acusar código certo. Só corre com `stdin`.
                continue
            ctx.report.total_cases += 1
            descricao = (f"{caso.funcao}("
                         + ", ".join(repr(a) for a in caso.argumentos) + ")"
                         if caso.funcao else " ".join(caso.comando))
            prefixo = f"{rotulo}: " if rotulo else ""
            r = _corre_caso(ctx, pasta, caso, ficheiro)
            rebentou = "Traceback (most recent call last)" in r.stderr
            if r.timed_out:
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{prefixo}`{descricao}` não acabou em 20 s",
                            f"{prefixo}`{descricao}` did not finish in 20 s"),
                    why=L("Um ciclo que não acaba, ou um `input()` à espera "
                          "de mais do que o exemplo dá.",
                          "A loop that never ends, or an `input()` waiting "
                          "for more than the example gives."),
                    fix=L("Corre-o à mão com a entrada do exemplo.",
                          "Run it by hand with the example's input."),
                ))
                continue
            falta_mod = re.search(r"ModuleNotFoundError: No module named "
                                  r"'([\w.]+)'", r.stderr)
            if rebentou and falta_mod and not _e_do_aluno(
                    ctx, pasta, falta_mod.group(1)):
                ctx.report.total_cases -= 1
                ctx.report.add(Finding(
                    severity=Severity.HINT,
                    title=L(f"{prefixo}`{descricao}` precisa de "
                            f"`{falta_mod.group(1)}`, que não está instalado",
                            f"{prefixo}`{descricao}` needs "
                            f"`{falta_mod.group(1)}`, which is not installed"),
                    fault=Fault.ENVIRONMENT,
                    why=L("Não é um erro teu: falta a dependência nesta "
                          "máquina, e o exemplo ficou por correr.",
                          "Not your mistake: the dependency is missing on "
                          "this machine, and the example did not run."),
                    fix=f"python3 -m pip install --user "
                        f"{falta_mod.group(1).split('.')[0]}",
                ))
                continue
            if rebentou and not caso.traceback:
                ultima = [l for l in r.stderr.strip().splitlines() if l][-1:]
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{prefixo}`{descricao}` rebentou: "
                            f"{''.join(ultima)}",
                            f"{prefixo}`{descricao}` crashed: "
                            f"{''.join(ultima)}"),
                    why=L("O subject: um programa que rebenta com uma "
                          "excepção não tratada é considerado não "
                          "funcional.",
                          "The subject: a program that crashes with an "
                          "unhandled exception is considered non-functional."),
                    fix=L("Trata a excepção com `try`/`except`, ou evita-a.",
                          "Handle the exception with `try`/`except`, or "
                          "avoid it."),
                    evidence=r.stderr[-1500:],
                ))
                continue
            if caso.exato and _normaliza(r.stdout) != _normaliza(caso.saida):
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{prefixo}`{descricao}`: a saída não é a do "
                            "subject",
                            f"{prefixo}`{descricao}`: the output is not the "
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
            junto = " ".join((r.stdout + "\n" + r.stderr).split())
            falta = [t for t in caso.contem if " ".join(t.split()) not in junto]
            if falta:
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{prefixo}`{descricao}` não mostra o que o "
                            "subject pede",
                            f"{prefixo}`{descricao}` does not show what the "
                            "subject asks for"),
                    why=L("A frase à volta é tua, mas isto vem das funções e "
                          "está escrito no subject: ",
                          "The wording around it is yours, but this comes "
                          "from the functions and is written in the "
                          "subject: ") + "; ".join(f"«{t}»" for t in falta),
                    fix=L("Confere o que cada função devolve, letra a letra.",
                          "Check what each function returns, letter by "
                          "letter."),
                    evidence=L("saída:\n", "output:\n") + r.stdout[-1500:],
                ))
                continue
            ctx.report.passed_cases += 1
    return True


#: O pipeline de Python. Só a primeira bloqueia, e só quando não há nada.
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
    """Corre o pipeline de Python numa cópia isolada do projeto."""
    from .sandbox import Sandbox

    with Sandbox(Path(source)) as work:
        ctx = Ctx(subject=subject, contrato=contrato, work=work, report=report)
        for nome, fase, bloqueia in PIPELINE:
            ident = PHASE_IDS[nome]
            if not bloqueia and (ident in skip
                                 or (only is not None and ident not in only)):
                continue
            if avisa:
                avisa("phase", ident)
            antes = len(report.student_failures)
            inicio = time.monotonic()
            try:
                ok = fase(ctx)
            except Exception as exc:  # noqa: BLE001
                report.add(Finding(
                    severity=Severity.WARN,
                    title=L(f"A fase «{nome}» não correu",
                            f"The «{ident}» phase did not run"),
                    fault=Fault.ENVIRONMENT,
                    why=f"{type(exc).__name__}: {exc}",
                    fix=L("Isto é um bug do ft42.", "This is a bug in ft42."),
                ))
                ok = not bloqueia
            if avisa:
                avisa("phase_end", ident, bool(ok), time.monotonic() - inicio)
            if bloqueia and not ok:
                break
            if fail_fast and len(report.student_failures) > antes:
                break
    return report
