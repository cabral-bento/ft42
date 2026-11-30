"""Exercícios de C, avaliados por oráculo.

A pessoa escreve um ficheiro `.c`; nós compilamo-lo com o mesmo `main` que a
solução de referência, corremos os dois com os mesmos argumentos, e comparamos.

É o modelo dos exercícios de exame da 42, e é também onde o 42_examshell se
partia. As regras aqui vêm todas de bugs que medimos nele:

- o binário de destino é apagado **antes** de compilar, e o código de saída do
  compilador é sempre verificado. No examshell, 56 dos 76 testers não o
  verificavam, e um binário obsoleto que sobrevivia ao timeout dava `PASSED` a
  código que não compilava;
- `-std=gnu17`, porque vários subjects declaram callbacks como `int (*cmp)()` e
  do C23 em diante `()` passou a significar `(void)` — o que fazia exercícios
  inteiros não compilarem nem na própria referência;
- os ficheiros do enunciado (headers, `main.c`) são copiados para a pasta de
  trabalho. No examshell não eram, e os quatro exercícios de listas ligadas eram
  **impossíveis**: o subject manda escrever `#include "ft_list.h"` e o ficheiro
  não estava lá;
- um crash é reportado como crash, não como "output vazio".
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import jail, runner
from .attribution import Attributor, findings_from_memory_output
from .verdict import Fault, Finding, Report, Severity

COMPARABLE = ("stdout", "stderr", "status")


@dataclass(frozen=True, slots=True)
class CCase:
    """Um cenário: argumentos, entrada, e o que comparar."""

    args: tuple[str, ...] = ()
    stdin: str = ""
    compare: tuple[str, ...] = ("stdout", "status")
    name: str = ""
    timeout: float = 10.0

    def __post_init__(self) -> None:
        unknown = [c for c in self.compare if c not in COMPARABLE]
        if unknown:
            raise ValueError(f"não sei comparar {unknown}; use {COMPARABLE}")


@dataclass(frozen=True, slots=True)
class CExercise:
    """Um exercício de C: o enunciado, a referência, e os ficheiros dados."""

    id: str
    title: str
    level: int
    statement: str
    solution: str
    """O conteúdo do `.c` de referência."""
    filename: str
    """Como se chama o ficheiro que a pessoa escreve, ex. `ft_strlen.c`."""
    given: dict[str, str] = None
    """Ficheiros que o enunciado dá: `main.c`, headers. Nome -> conteúdo."""
    explanation: str = ""
    cases: tuple[CCase, ...] = ()
    teaches: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()
    reveal_after: int = 3
    allowed: tuple[str, ...] | None = None
    """Funções externas permitidas, como o subject as declara.

    `None` significa que o enunciado não declara nada e não se verifica.
    Uma tupla **vazia** é diferente: significa que o subject diz
    `Allowed functions:` sem nada a seguir, ou seja **nenhuma** função externa
    é permitida. É o caso mais estrito, e é o do `ft_strlen` — tratá-lo como
    "sem verificação" deixava passar um `return (strlen(s));`.
    """

    def __post_init__(self) -> None:
        if not self.cases:
            raise ValueError(f"{self.id}: precisa de pelo menos um caso")
        if not self.solution.strip():
            raise ValueError(f"{self.id}: falta a solução de referência")
        if not self.filename.endswith(".c"):
            raise ValueError(f"{self.id}: o filename tem de acabar em .c")
        if self.given is None:
            object.__setattr__(self, "given", {})

    @property
    def has_main(self) -> bool:
        """Se o enunciado dá o `main`, ou se a pessoa tem de o escrever."""
        return "main.c" in (self.given or {})


# ---------------------------------------------------------------------------
#  Execução
# ---------------------------------------------------------------------------


def _build(code: str, exercise: CExercise, workdir: Path) -> runner.Compilation:
    """Escreve os ficheiros e compila. O destino é apagado antes, sempre."""
    for name, content in (exercise.given or {}).items():
        (workdir / name).write_text(content)
    (workdir / exercise.filename).write_text(
        code if code.endswith("\n") else code + "\n"
    )

    sources = [workdir / exercise.filename]
    if exercise.has_main:
        sources.append(workdir / "main.c")

    return runner.compile_c(
        sources,
        workdir / "prog",
        cwd=workdir,
        include_dirs=[workdir],
    )


def defined_symbols(objeto: Path) -> list[str]:
    """Símbolos que o objecto ou arquivo **define**."""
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
    """Funções que o objecto precisa de **fora de si**.

    É o `nm -u`, que o examshell nunca usava — e é a única forma de saber se
    alguém usou uma função proibida.

    Num arquivo `.a`, o `nm -u` lista o que falta em **cada membro**, e um
    membro pode precisar de algo que outro membro do mesmo arquivo define: o
    `ft_strdup.o` chama `ft_strlen`, que está no `ft_strlen.o`. Sem subtrair o
    que o arquivo define, o relatório acusava o aluno de usar 11 funções
    proibidas que eram as dele próprias. Apanhado ao correr contra um libft real.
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


class CRunner:
    """Avalia o `.c` de um aluno."""

    def __init__(self, exercise: CExercise) -> None:
        self.exercise = exercise

    def check(self, code: str) -> Report:
        report = Report(target=self.exercise.id)
        if not code.strip():
            report.add(Finding(
                severity=Severity.BLOCKER,
                title="Ficheiro vazio",
                why="Não escreveste nada.",
                fix=f"Escreve a função que o enunciado pede, em "
                    f"`{self.exercise.filename}`.",
            ))
            return report

        root = Path(tempfile.mkdtemp(prefix="ft42-c-"))
        try:
            return self._run(code, root, report)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def _run(self, code: str, root: Path, report: Report) -> Report:
        # A referência primeiro: se ela não compilar, o exercício está quebrado
        # e o código do aluno não foi posto em causa.
        ref_dir = root / "ref"
        ref_dir.mkdir(parents=True)
        reference = _build(self.exercise.solution, self.exercise, ref_dir)
        if not reference.ok:
            report.add(Finding(
                severity=Severity.BLOCKER,
                title="A solução de referência não compila",
                fault=Fault.EXERCISE,
                why="O exercício está mal configurado.",
                fix="Isto é um bug do ft42. O teu código não foi avaliado.",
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
                title="O teu código não compila",
                why=f"Com as flags do exame: {' '.join(runner.CFLAGS)}",
                fix="Lê o primeiro erro do compilador; os outros costumam ser "
                    "consequência dele.",
                evidence=student.log[:1500],
            ))
            return report

        if student.has_warnings:
            report.add(Finding(
                severity=Severity.WARN,
                title="O compilador deixou avisos",
                why="Com `-Werror` isto seria um erro. Vale a pena corrigir.",
                fix="Cada aviso é quase sempre um bug a avisar com antecedência.",
                evidence=student.log[:800],
            ))

        forbidden = self._check_allowed(usr_dir, permitted)
        if forbidden is not None:
            report.add(forbidden)
            return report

        report.total_cases = len(self.exercise.cases)
        for index, case in enumerate(self.exercise.cases, start=1):
            label = case.name or f"caso {index}"
            finding = self._check_case(
                case, label, reference.binary, student.binary
            )
            if finding is None:
                report.passed_cases += 1
            else:
                report.add(finding)
                break

        #: Só depois de passar: não vale correr o sanitizer sobre código que já
        #: se sabe que dá a saída errada.
        if report.passed_cases == report.total_cases:
            self._check_memory(code, root, report)
        return report

    def _memory_titles(self, code: str, root: Path, nome: str) -> set[str]:
        """Os achados de memória de um código, como conjunto de títulos."""
        achados = self._memory_findings(code, root, nome)
        return {a.title for a in achados}

    def _check_memory(self, code: str, root: Path, report: Report) -> None:
        """Compara os achados do aluno com os da **referência**.

        Um achado que a referência também produz é da natureza do exercício, não
        do código do aluno. Dois casos reais, dos 70:

        - o `main.c` do `ft_split` lê além do array que recebe;
        - o `sandbox` rebenta **de propósito**, porque o exercício é detectar
          que uma função rebenta.

        É o mesmo princípio do resto do ft42: nunca uma expectativa escrita à
        mão, sempre a diferença contra uma referência no mesmo ambiente.
        """
        if not runner.sanitizer_works():
            return
        do_aluno = self._memory_findings(code, root, "asan-usr")
        if not do_aluno:
            #: Nada para subtrair. Correr a referência sob sanitizer também
            #: duplicava o custo **sempre**, e o caso comum — código limpo — não
            #: precisa dela. A suíte inteira ia de 200s para 800s por causa
            #: disto.
            return
        da_referencia = self._memory_titles(
            self.exercise.solution, root, "asan-ref")
        for achado in do_aluno:
            if achado.title in da_referencia:
                continue
            report.add(Finding(
                severity=Severity.FAIL,
                title=achado.title,
                fault=achado.fault,
                why="A saída estava certa, mas o programa acede a memória que "
                    "não é dele. Não rebentou porque esse byte pertence a "
                    "outra coisa do mesmo programa — na moulinette, pertence a "
                    "outra.",
                fix=achado.fix,
                evidence=achado.evidence,
            ))
            return

    def _memory_findings(
        self, code: str, root: Path, pasta: str
    ) -> list[Finding]:
        """Acessos inválidos que não chegam a rebentar.

        Um `ft_strcpy` que escreve um byte além do buffer passa a comparação
        funcional — a saída está certa — e não rebenta, porque esse byte quase
        sempre pertence a outra coisa do mesmo programa. Passar um exercício
        assim não ensina nada, e na moulinette o mesmo código falha na máquina
        de outra pessoa.

        Compila-se outra vez com `-fsanitize=address,undefined` e corre-se cada
        caso. O `main.c` é do exercício e a resposta é do aluno, por isso a
        atribuição distingue um erro no código dele de um bug no enunciado.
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
        )
        if not compiled.ok:
            #: Não compilar **com** o sanitizer não é um achado contra o aluno:
            #: a compilação normal já passou e os casos já correram.
            return []

        attributor = Attributor(
            student_roots=[asan_dir],
            student_files=[self.exercise.filename],
            #: O `main.c` e os outros ficheiros dados vivem na mesma pasta que a
            #: resposta, por isso a classificação por diretório punha-os como
            #: código do aluno. O nome vence.
            harness_files=list(self.exercise.given or {}),
            trust_harness=True,
        )

        encontrados: list[Finding] = []
        vistos: set[str] = set()
        for index, case in enumerate(self.exercise.cases, start=1):
            result = runner.run(
                [asan_dir / "prog", *case.args], cwd=asan_dir,
                stdin=case.stdin or None, timeout=case.timeout,
                env={"ASAN_OPTIONS": "detect_leaks=0:abort_on_error=0"},
            )
            saida = result.stdout + result.stderr
            label = case.name or f"caso {index}"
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
        """O conjunto de símbolos que se aceitam neste exercício.

        É a união de duas coisas, e as duas são necessárias:

        **A lista do subject.** O que o enunciado declara.

        **O que a própria referência usa.** Se a solução de referência chama
        uma função, ela não pode estar proibida neste exercício. Isto cobre dois
        casos reais que medimos ao importar os exames:

        - o compilador **substitui** chamadas: `printf("texto\\n")` torna-se
          `puts`, e `printf("%c")` torna-se `putchar`. Acusar o aluno de usar
          `puts` quando ele escreveu `printf` é acusá-lo de algo que não fez —
          e era isso que acontecia em 10 dos 70 exercícios importados;
        - a linha `Allowed functions` de alguns `sub.txt` está incompleta.

        Assim a verificação continua a apanhar o que importa — usar `strlen`
        dentro do `ft_strlen` — sem produzir acusações falsas.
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
        self, workdir: Path, permitted: set[str] | None
    ) -> Finding | None:
        """Verifica as funções externas do aluno contra o conjunto aceite."""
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
        if not extra:
            return None
        declared = sorted(
            f.strip() for f in (self.exercise.allowed or ()) if f.strip()
        )
        return Finding(
            severity=Severity.BLOCKER,
            title="Função não permitida: " + ", ".join(extra),
            why=(
                "O enunciado permite apenas: "
                + (", ".join(declared) or "nenhuma função externa")
                + "."
            ),
            fix="Escreve tu o que precisas, em vez de chamar a função da libc.",
        )

    def _check_case(
        self, case: CCase, label: str, ref: Path, usr: Path
    ) -> Finding | None:
        expected = self._execute(ref, case)
        if expected.crashed or expected.timed_out:
            return Finding(
                severity=Severity.BLOCKER,
                title=f"{label}: a referência rebentou",
                fault=Fault.EXERCISE,
                why=expected.diagnosis,
                fix="Isto é um bug do ft42.",
            )

        got = self._execute(usr, case)

        if got.timed_out:
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: o teu programa não terminou",
                why=got.diagnosis,
                fix="Procura um ciclo cuja condição nunca fica falsa.",
                evidence=self._args(case),
            )
        if got.crashed:
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: o teu programa foi terminado por "
                      f"SIG{got.signal_name}",
                why=got.diagnosis,
                fix=(
                    "Compila com `-fsanitize=address -g` e corre outra vez: "
                    "o sanitizer diz a linha exacta."
                ),
                evidence=self._args(case),
            )

        if "stdout" in case.compare and got.stdout != expected.stdout:
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: saída diferente do esperado",
                why=_first_difference(expected.stdout, got.stdout),
                fix="Compara as duas saídas linha a linha.",
                evidence=(
                    f"{self._args(case)}\n"
                    f"esperado:\n{expected.stdout}\n"
                    f"--- obtido:\n{got.stdout}"
                ),
            )
        if "stderr" in case.compare and got.stderr != expected.stderr:
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: mensagens de erro diferentes",
                why=_first_difference(expected.stderr, got.stderr),
                fix="O enunciado pede uma mensagem específica.",
                evidence=(f"esperado:\n{expected.stderr}\n"
                          f"--- obtido:\n{got.stderr}"),
            )
        if "status" in case.compare and got.status != expected.status:
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: código de saída errado",
                why=f"Esperava {expected.status}, veio {got.status}.",
                fix="O valor que o `main` devolve é o código de saída.",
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
            env=env,
        )

    @staticmethod
    def _args(case: CCase) -> str:
        if not case.args:
            return "sem argumentos"
        return "argumentos: " + " ".join(f'"{a}"' for a in case.args)


def _first_difference(expected: str, got: str) -> str:
    """Onde divergem, com os invisíveis à vista.

    A diferença costuma ser um espaço ou uma mudança de linha, e "esperado X,
    obtido Y" não a mostra.
    """
    limit = min(len(expected), len(got))
    index = 0
    while index < limit and expected[index] == got[index]:
        index += 1

    def visible(text: str, position: int) -> str:
        if position >= len(text):
            return "fim do texto"
        return {
            " ": "um espaço", "\t": "um tab", "\n": "uma mudança de linha",
        }.get(text[position], repr(text[position]))

    if index == limit and len(expected) == len(got):
        return ""
    return (
        f"primeira diferença no caractere {index + 1}: "
        f"esperava {visible(expected, index)}, veio {visible(got, index)}"
    )
