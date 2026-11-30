"""Exercícios de Makefile, avaliados pelo efeito de correr `make`.

A pessoa escreve um Makefile; nós corremos uma **sequência** de comandos contra
ele e contra a referência, e comparamos o que aconteceu em cada passo.

Comparar o output do `make` não serve: as linhas de compilação dependem das
flags e da ordem, e duas soluções corretas imprimem coisas diferentes. O que
interessa é o efeito — e é também o que o subject avalia.

Por isso o que se compara é um **transcrito**: para cada passo, o código de saída
e que ficheiros nasceram, mudaram ou desapareceram. Isso cobre de uma vez tudo
o que o plano pedia:

- `make` constrói o que devia construir;
- `make` outra vez **não** reconstrói nada (o temido *relink*);
- tocar num `.c` reconstrói só o `.o` dele, e não a biblioteca toda;
- `clean` apaga os objectos, `fclean` apaga também o alvo, `re` reconstrói.
"""

from __future__ import annotations

import hashlib
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import jail, runner
from .verdict import Fault, Finding, Report, Severity

COMPARABLE = ("effect", "status", "stdout", "tree")

#: Ficheiros que nunca entram na comparação: são ruído do sistema de build.
_NOISE = {".DS_Store"}


@dataclass(frozen=True, slots=True)
class MakeCase:
    """Um cenário: ficheiros de partida e a sequência de comandos a correr."""

    setup: str = ""
    """Shell que cria os ficheiros de partida. Igual nos dois lados."""
    steps: tuple[str, ...] = ("make",)
    """Comandos a correr, em ordem. Normalmente `make`, `make`, `make clean`…"""
    compare: tuple[str, ...] = ("effect", "status")
    name: str = ""
    timeout: float = 30.0

    def __post_init__(self) -> None:
        unknown = [c for c in self.compare if c not in COMPARABLE]
        if unknown:
            raise ValueError(f"não sei comparar {unknown}; use {COMPARABLE}")
        if not self.steps:
            raise ValueError("um caso precisa de pelo menos um passo")


@dataclass(frozen=True, slots=True)
class MakeExercise:
    id: str
    title: str
    level: int
    statement: str
    solution: str
    """O Makefile de referência."""
    explanation: str = ""
    cases: tuple[MakeCase, ...] = ()
    teaches: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()
    reveal_after: int = 3
    filename: str = "Makefile"
    """Como se chama o ficheiro que a resposta é.

    Num exercício de Makefile é sempre `Makefile` — o `make` não aceita outro
    nome sem o `-f`. Está declarado porque é o que diz aos ecrãs que a resposta
    é um ficheiro inteiro e não um comando de uma linha.
    """

    def __post_init__(self) -> None:
        if not self.cases:
            raise ValueError(f"{self.id}: precisa de pelo menos um caso")
        if not self.solution.strip():
            raise ValueError(f"{self.id}: falta o Makefile de referência")


# ---------------------------------------------------------------------------
#  Fotografia e transcrito
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Estado da pasta: caminho -> (impressão do conteúdo, mtime em ns)."""

    entries: dict[str, tuple[str, int]]

    @classmethod
    def take(cls, root: Path) -> "Snapshot":
        found: dict[str, tuple[str, int]] = {}
        for path in sorted(root.rglob("*")):
            name = path.name
            if name in _NOISE or name == "Makefile":
                continue
            relative = str(path.relative_to(root))
            try:
                if path.is_dir():
                    found[relative] = ("<pasta>", 0)
                else:
                    data = path.read_bytes()
                    found[relative] = (
                        hashlib.sha256(data).hexdigest()[:16],
                        path.stat().st_mtime_ns,
                    )
            except OSError:
                found[relative] = ("<ilegível>", 0)
        return cls(found)

    @property
    def names(self) -> set[str]:
        return set(self.entries)


@dataclass(frozen=True, slots=True)
class StepResult:
    """O que um passo fez. É isto que se compara, não o output."""

    command: str
    status: int
    created: tuple[str, ...]
    changed: tuple[str, ...]
    removed: tuple[str, ...]
    stdout: str = ""
    signal: str | None = None

    @property
    def effect(self) -> tuple:
        """A assinatura do efeito, sem o output nem o tempo."""
        return (self.status, self.created, self.changed, self.removed)

    @property
    def touched_nothing(self) -> bool:
        return not (self.created or self.changed or self.removed)

    def describe(self) -> str:
        parts = []
        if self.created:
            parts.append("criou " + ", ".join(self.created))
        if self.changed:
            parts.append("refez " + ", ".join(self.changed))
        if self.removed:
            parts.append("apagou " + ", ".join(self.removed))
        if not parts:
            parts.append("não mexeu em nada")
        if self.status != 0:
            parts.append(f"saiu com {self.status}")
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
#  Execução
# ---------------------------------------------------------------------------


def _run_steps(
    makefile: str,
    case: MakeCase,
    workdir: Path,
) -> list[StepResult]:
    """Prepara a pasta, escreve o Makefile, corre os passos e grava o efeito."""
    if case.setup.strip():
        prep = runner.run(["bash", "-c", case.setup], cwd=workdir,
                          timeout=case.timeout)
        if not prep.ok:
            raise RuntimeError(
                f"o setup falhou (status {prep.status}): {prep.stderr.strip()}"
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
        result = runner.run(argv, cwd=workdir, timeout=case.timeout, env=env)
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
            )
        )
    return transcript


class MakeRunner:
    """Avalia o Makefile de um aluno."""

    def __init__(self, exercise: MakeExercise) -> None:
        self.exercise = exercise

    def check(self, answer: str) -> Report:
        report = Report(target=self.exercise.id)
        if not answer.strip():
            report.add(Finding(
                severity=Severity.BLOCKER,
                title="Makefile vazio",
                why="Não escreveste nada.",
                fix="Escreve as regras que o enunciado pede.",
            ))
            return report

        if _uses_spaces_for_indent(answer):
            # O erro número um de quem começa, e a mensagem do make é das mais
            # confusas que existem. Vale a pena dizê-lo em português.
            report.add(Finding(
                severity=Severity.BLOCKER,
                title="Indentação com espaços",
                why=(
                    "As receitas de um Makefile têm de começar por um TAB, não "
                    "por espaços. É a regra mais antiga e mais surpreendente do "
                    "make, e a mensagem dele — "
                    "'missing separator' — não ajuda nada."
                ),
                fix="Troca os espaços do início das receitas por um tab.",
            ))
            return report

        if not jail.available().is_real:
            refusal = jail.screen(answer)
            if refusal is not None:
                report.add(Finding(
                    severity=Severity.BLOCKER,
                    title="Makefile recusado por segurança",
                    fault=Fault.ENVIRONMENT,
                    why=refusal.reason,
                    fix=refusal.fix,
                ))
                return report

        report.total_cases = len(self.exercise.cases)
        for index, case in enumerate(self.exercise.cases, start=1):
            label = case.name or f"caso {index}"
            finding = self._check_case(answer, case, label)
            if finding is None:
                report.passed_cases += 1
            else:
                report.add(finding)
                break
        return report

    def _check_case(self, answer: str, case: MakeCase, label: str) -> Finding | None:
        root = Path(tempfile.mkdtemp(prefix="ft42-make-"))
        try:
            workdir = root / "trabalho"

            workdir.mkdir(parents=True)
            try:
                reference = _run_steps(self.exercise.solution, case, workdir)
            except RuntimeError as exc:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=f"{label}: o exercício está mal configurado",
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix="Isto é um bug do ft42. O teu Makefile não foi avaliado.",
                )

            broken = next(
                (s for s in reference if s.signal is not None), None
            )
            if broken is not None:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=f"{label}: a referência rebentou em `{broken.command}`",
                    fault=Fault.EXERCISE,
                    why=f"sinal {broken.signal}",
                    fix="Isto é um bug do ft42.",
                )

            shutil.rmtree(workdir, ignore_errors=True)
            workdir.mkdir(parents=True)
            try:
                student = _run_steps(answer, case, workdir)
            except RuntimeError as exc:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=f"{label}: o exercício está mal configurado",
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix="Isto é um bug do ft42.",
                )

            return self._compare(case, label, reference, student)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def _compare(
        self,
        case: MakeCase,
        label: str,
        reference: list[StepResult],
        student: list[StepResult],
    ) -> Finding | None:
        for step, (want, got) in enumerate(zip(reference, student), start=1):
            where = f"{label}, passo {step} (`{got.command}`)"

            if got.signal is not None:
                return Finding(
                    severity=Severity.FAIL,
                    title=f"{where}: o make não terminou bem",
                    why=(
                        "Não terminou dentro do tempo limite — um alvo que "
                        "depende de si próprio costuma ser a causa."
                        if got.signal == "TIMEOUT"
                        else f"Terminou pelo sinal SIG{got.signal}."
                    ),
                    fix="Procura dependências circulares entre os teus alvos.",
                )

            if "status" in case.compare and got.status != want.status:
                return Finding(
                    severity=Severity.FAIL,
                    title=f"{where}: código de saída errado",
                    why=(
                        f"Esperava {want.status}, veio {got.status}. "
                        + ("O make falhou." if got.status else
                           "O make devia ter falhado e não falhou.")
                    ),
                    fix="Lê a mensagem do make; ela diz qual a regra em falta.",
                    evidence=got.stdout.strip()[:800],
                )

            if "effect" in case.compare and got.effect != want.effect:
                return Finding(
                    severity=Severity.FAIL,
                    title=f"{where}: {_headline(want, got)}",
                    why=(
                        f"Esperava que {want.describe()}.\n"
                        f"O teu Makefile {got.describe()}."
                    ),
                    fix=_advice(want, got),
                    evidence=got.stdout.strip()[:800],
                )

            if "stdout" in case.compare and got.stdout != want.stdout:
                return Finding(
                    severity=Severity.FAIL,
                    title=f"{where}: output diferente",
                    why="O enunciado pede um output específico.",
                    fix="Compara linha a linha.",
                    evidence=(f"esperado:\n{want.stdout}\n"
                              f"--- obtido:\n{got.stdout}"),
                )

            if "tree" in case.compare:
                missing = sorted(set(want.created) - set(got.created))
                if missing:
                    return Finding(
                        severity=Severity.FAIL,
                        title=f"{where}: faltam ficheiros",
                        why="Não foi criado: " + ", ".join(missing),
                        fix="Verifica os nomes dos alvos e das dependências.",
                    )
        return None


def _headline(want: StepResult, got: StepResult) -> str:
    """Um título que diga logo qual é o problema, em vez de 'efeito diferente'."""
    if want.touched_nothing and not got.touched_nothing:
        return "refez trabalho que já estava feito (relink)"
    if got.touched_nothing and not want.touched_nothing:
        return "não fez nada quando devia ter construído"
    if set(got.changed) > set(want.changed):
        return "recompilou mais do que era preciso"
    if set(want.removed) - set(got.removed):
        return "não apagou tudo o que devia"
    if set(got.removed) - set(want.removed):
        return "apagou mais do que devia"
    return "o efeito não é o esperado"


def _advice(want: StepResult, got: StepResult) -> str:
    """O conselho certo para cada tipo de divergência."""
    if want.touched_nothing and not got.touched_nothing:
        return (
            "Correr `make` duas vezes seguidas não deve refazer nada. Se refaz, "
            "falta uma dependência: o alvo tem de depender dos ficheiros de que "
            "é feito, para o make poder comparar as datas."
        )
    if got.touched_nothing and not want.touched_nothing:
        if want.changed and not want.created:
            # A referência **refez** algo e o aluno não: a fonte mudou e o alvo
            # não reagiu. É sempre uma dependência que falta — e é um erro
            # silencioso, porque compila à primeira e depois ignora tudo.
            return (
                "A fonte mudou e o teu alvo não reagiu. Falta declará-la como "
                "dependência, depois dos dois pontos: sem isso o make só "
                "constrói o alvo quando o ficheiro não existe, e nunca mais o "
                "actualiza."
            )
        return (
            "O make não encontrou nada para fazer. Confirma que o primeiro alvo "
            "do ficheiro é o que querias, e que os nomes batem."
        )
    if set(got.changed) > set(want.changed):
        return (
            "Recompilaste ficheiros que não mudaram. Cada `.o` deve depender "
            "apenas do seu `.c`, não de todos."
        )
    if set(want.removed) - set(got.removed):
        return "Confirma o que cada regra de limpeza tem de apagar."
    return "Compara o que cada regra tem de produzir."


def _uses_spaces_for_indent(makefile: str) -> bool:
    """Receita indentada com espaços — o erro clássico do make.

    Só conta como erro se **nenhuma** linha de receita usar tab: um Makefile
    que mistura (por exemplo numa continuação alinhada) continua a funcionar.
    """
    suspicious = False
    for line in makefile.splitlines():
        if line.startswith("\t"):
            return False
        if line.startswith("    ") and line.strip() and not line.lstrip().startswith("#"):
            suspicious = True
    return suspicious
