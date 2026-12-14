"""Oráculo de exercícios de Python.

A mesma ideia do `cex.py`, com três diferenças que vêm da linguagem:

1. **Não há compilação, mas há sintaxe.** Um `.py` com erro de sintaxe só falha
   quando é lido, e a mensagem do interpretador é mais útil que qualquer coisa
   que eu escrevesse. Por isso verifica-se primeiro com `ast.parse`, para
   distinguir "não é Python válido" de "corre e dá o resultado errado".

2. **Os `import` proibidos verificam-se com o `ast`, não com expressões
   regulares.** Um `grep` por `import json` apanha a palavra num comentário ou
   numa string, e não apanha `__import__("json")` nem
   `from json import loads`. O `ast` vê a estrutura real.

3. **Cada lado corre no seu processo**, como no resto do ft42 — aqui não por
   causa de buffers, mas porque um `sys.exit()` ou um `input()` pendurado na
   resposta do aluno não pode levar o avaliador consigo.
"""

from __future__ import annotations

import ast
import shlex
import shutil
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import jail, runner
from .content import DEFAULT_PACKS
from .curriculum import Item, Level
from .idioma import L
from .verdict import Fault, Finding, Report, Severity

#: Tempo por caso. Generoso: um ciclo mal feito deve dar timeout, não um
#: exercício legítimo numa máquina lenta.
CASE_TIMEOUT = 10.0


class PyPackError(Exception):
    """Erro no conteúdo de um pack de Python."""


@dataclass(frozen=True, slots=True)
class PyCase:
    """Um caso de teste: argumentos e entrada."""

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
    """Um exercício de Python."""

    id: str
    title: str
    level: Level
    """O nível, como `Level` e não como `int`.

    Os ecrãs fazem `exercise.level.value`, e guardar um `int` aqui rebentava com
    `AttributeError` ao abrir o exercício -- apanhado a percorrer o trilho na
    aplicação real, não nos testes, porque os testes comparavam `Level.BASE <=
    nivel` e um `int` satisfaz isso.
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
    """Módulos permitidos. `None` = sem verificação; `()` = nenhum."""

    reveal_after: int = 3
    """Falhas antes de a solução aparecer. `0` desliga a revelação.

    Os ecrãs e o `guidance_for` leem este campo em qualquer exercício, de
    qualquer trilho. Faltava aqui, e o primeiro exercício de Python submetido na
    aplicação real rebentou com `AttributeError` -- um trilho novo tem de
    cumprir o mesmo contrato que os outros três, e agora há um teste que
    compara os campos.
    """
    starter: str = ""
    """O ficheiro com que se começa no `ft42 rendu`, se o exercício der um."""

    @property
    def has_main(self) -> bool:
        return any(n.endswith(".py") for n in self.given)


# ---------------------------------------------------------------------------
#  Análise estática
# ---------------------------------------------------------------------------


def syntax_error(source: str) -> str:
    """A mensagem do interpretador, ou vazio se o código é válido.

    O `ast.parse` dá o mesmo diagnóstico que correr o ficheiro daria, mas sem o
    correr — e isso importa, porque um exercício com `input()` sem entrada
    bloquearia.
    """
    try:
        ast.parse(source)
    except SyntaxError as exc:
        linha = L(f"linha {exc.lineno}",
            f"line {exc.lineno}") if exc.lineno else "?"
        texto = (exc.text or "").rstrip()
        aponta = ""
        if exc.text and exc.offset:
            aponta = "\n" + " " * (exc.offset - 1) + "^"
        return f"{exc.msg} ({linha})\n  {texto}{aponta}"
    except ValueError as exc:
        # Um ficheiro com bytes nulos, por exemplo.
        return str(exc)
    return ""


def imported_modules(source: str) -> set[str]:
    """Que módulos o código importa, pela estrutura e não pelo texto.

    Apanha as quatro formas: `import x`, `import x.y`, `from x import y`, e
    `__import__("x")`. Um `grep` apanhava a primeira e falhava as outras três —
    e apanhava a palavra dentro de um comentário.

    De `import a.b` fica `a`, que é o que interessa: proibir o `os` tem de
    proibir o `os.path`.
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
                continue  # import relativo: não é um módulo externo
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
#  Avaliação
# ---------------------------------------------------------------------------


class PyRunner:
    """Avalia uma resposta contra a solução de referência."""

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

    # -- partes ----------------------------------------------------------

    def _forbidden(self, answer: str) -> set[str]:
        ex = self.exercise
        if ex.allowed_imports is None:
            return set()
        #: O que a própria referência importa é sempre permitido: se a solução
        #: precisa do `sys`, exigir que o aluno não o use é exigir o impossível.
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
        """Corre um programa numa pasta acabada de preparar.

        A referência e a resposta correm **no mesmo caminho**, mas cada uma
        numa pasta refeita do zero: antes partilhavam a pasta, e um exercício
        que cria um ficheiro com `O_EXCL` (ou que acrescenta a um) dava à
        resposta o que a referência tinha deixado. O caminho igual mantém
        certos os exercícios que imprimem a pasta onde estão.

        O lançador fica **fora** da pasta: um `os.listdir()` do aluno não o
        vê, nem vê a referência.
        """
        pasta = work / "caso"
        shutil.rmtree(pasta, ignore_errors=True)
        pasta.mkdir()
        for nome, conteudo in self.exercise.given.items():
            (pasta / nome).write_text(conteudo)
        script = pasta / self.exercise.filename
        script.write_text(codigo)
        lanca = work / "lanca.sh"
        #: Aspas simples da shell, e não duplas: com `"$(whoami)"` a bash
        #: corria o comando antes de o Python ver o argumento.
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
                f"obtido:\n{self._mostra(obtido.stdout)}",
            )
        if esperado.status != obtido.status:
            return (
                L("Código de saída diferente",
                    "Different exit code"),
                L(f"esperado {esperado.status}, obtido {obtido.status}. "
                "Um erro tem de sair com código diferente de zero.",
                    f"expected {esperado.status}, got {obtido.status}. "
                    "An error must exit with a non-zero code."),
                (obtido.stderr or "").strip()[:400],
            )
        #: O stderr compara-se por **vazio ou não vazio**, não pelo texto: as
        #: mensagens de erro são escolha de quem escreve, e exigir a frase
        #: exacta transformaria o exercício num jogo de adivinhar.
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
                f"escreveste: {obtido.stderr.strip()[:200]!r}",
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
#  Carregar os packs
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
