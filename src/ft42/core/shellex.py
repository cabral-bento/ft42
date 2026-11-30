"""Exercícios de shell, avaliados por oráculo.

A resposta do aluno e a solução de referência correm em **duas pastas idênticas e
recém-criadas**, e compara-se o que saiu de cada lado. Nenhum resultado esperado é
escrito à mão.

Isso importa por três razões:

1. Com 50 exercícios, saídas escritas à mão desatualizam-se e ficam erradas em
   silêncio. Os testers do examshell tinham exactamente esse problema: o do
   `ft_strlen` passava argumentos copiados do `search_and_replace`.
2. Muitos exercícios de shell não têm uma única resposta certa. `ls | wc -l` e
   `ls -1 | wc -l` resolvem o mesmo problema. Comparar com o oráculo aceita
   qualquer resposta que produza o efeito correcto.
3. Há exercícios cujo efeito é no sistema de ficheiros, não no ecrã. Comparar as
   duas árvores resultantes trata-os sem código especial.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import jail, runner
from .verdict import Fault, Finding, Report, Severity

#: O que se compara entre o lado do aluno e o lado da referência.
COMPARABLE = ("stdout", "stderr", "status", "tree")


@dataclass(frozen=True, slots=True)
class Case:
    """Um cenário de teste de um exercício."""

    setup: str = ""
    """Shell que prepara a pasta antes de a resposta correr. Igual nos dois lados."""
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
class ShellExercise:
    """Um exercício de shell: enunciado, solução de referência e cenários."""

    id: str
    title: str
    level: int
    statement: str
    solution: str
    """A resposta de referência. É o oráculo, nunca mostrada antes de 3 falhas."""
    explanation: str = ""
    cases: tuple[Case, ...] = ()
    teaches: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()
    reveal_after: int = 3

    def __post_init__(self) -> None:
        if not self.cases:
            raise ValueError(f"{self.id}: um exercício precisa de pelo menos um caso")
        if not self.solution.strip():
            raise ValueError(f"{self.id}: falta a solução de referência")


# ---------------------------------------------------------------------------
#  Execução
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _Side:
    """Um lado da comparação, já corrido."""

    result: runner.Result
    tree: dict[str, str]


def _snapshot(root: Path) -> dict[str, str]:
    """Árvore de ficheiros como dicionário caminho -> conteúdo.

    Pastas aparecem com valor `"<pasta>"`, para que criar uma pasta vazia conte.
    Binários aparecem pelo tamanho, para não encher o diff.
    """
    snapshot: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        relative = str(path.relative_to(root))
        if path.is_dir():
            snapshot[relative] = "<pasta>"
            continue
        try:
            snapshot[relative] = path.read_text()
        except (UnicodeDecodeError, OSError):
            try:
                snapshot[relative] = f"<binário {path.stat().st_size} bytes>"
            except OSError:
                snapshot[relative] = "<ilegível>"
    return snapshot


def _run_side(answer: str, case: Case, workdir: Path) -> _Side:
    """Prepara a pasta, corre a resposta, e fotografa o resultado."""
    if case.setup.strip():
        prep = runner.run(
            ["bash", "-c", case.setup],
            cwd=workdir,
            timeout=case.timeout,
        )
        if not prep.ok:
            raise RuntimeError(
                f"o setup do caso falhou (status {prep.status}): {prep.stderr.strip()}"
            )

    # O script vive fora da pasta de trabalho, senão aparecia na árvore comparada.
    script = workdir.parent / "resposta.sh"
    script.write_text(answer if answer.endswith("\n") else answer + "\n")

    command, env = jail.build_command(script, workdir, case.args)
    result = runner.run(
        command,
        cwd=workdir,
        stdin=case.stdin or None,
        timeout=case.timeout,
        env=env,
    )
    return _Side(result=result, tree=_snapshot(workdir))


def _tree_diff(reference: dict[str, str], student: dict[str, str]) -> list[str]:
    """Diferenças entre as duas árvores, em linguagem humana."""
    problems: list[str] = []
    for path in sorted(set(reference) - set(student)):
        problems.append(f"falta: {path}")
    for path in sorted(set(student) - set(reference)):
        problems.append(f"a mais: {path}")
    for path in sorted(set(reference) & set(student)):
        if reference[path] != student[path]:
            problems.append(
                f"conteúdo diferente em {path}: "
                f"esperado {reference[path]!r}, obtido {student[path]!r}"
            )
    return problems


def first_difference(expected: str, got: str) -> str:
    """Onde os dois textos divergem, com os invisíveis à vista.

    Com strings longas, "esperado X, obtido Y" não diz onde está a diferença — e
    a diferença costuma ser um espaço ou um newline a mais.
    """
    limit = min(len(expected), len(got))
    index = 0
    while index < limit and expected[index] == got[index]:
        index += 1

    def visible(text: str, position: int) -> str:
        if position >= len(text):
            return "fim do texto"
        char = text[position]
        return {
            " ": "um espaço", "\t": "um tab", "\n": "uma mudança de linha",
        }.get(char, repr(char))

    if index == limit and len(expected) == len(got):
        return ""
    return (
        f"primeira diferença no caractere {index + 1}: "
        f"esperava {visible(expected, index)}, veio {visible(got, index)}"
    )


class ShellRunner:
    """Avalia a resposta de um aluno a um exercício de shell."""

    def __init__(self, exercise: ShellExercise) -> None:
        self.exercise = exercise

    def check(self, answer: str) -> Report:
        report = Report(target=self.exercise.id)
        if not answer.strip():
            report.add(
                Finding(
                    severity=Severity.BLOCKER,
                    title="Resposta vazia",
                    why="Não escreveste nada.",
                    fix="Escreve o comando que resolve o enunciado.",
                )
            )
            return report

        # Sem isolamento do kernel, recusa-se o que é obviamente destrutivo antes
        # de correr. Com `bwrap`, não é preciso: a resposta não alcança nada.
        if not jail.available().is_real:
            refusal = jail.screen(answer)
            if refusal is not None:
                report.add(
                    Finding(
                        severity=Severity.BLOCKER,
                        title="Resposta recusada por segurança",
                        fault=Fault.ENVIRONMENT,
                        why=refusal.reason,
                        fix=refusal.fix,
                    )
                )
                return report

        report.total_cases = len(self.exercise.cases)
        for index, case in enumerate(self.exercise.cases, start=1):
            label = case.name or f"caso {index}"
            finding = self._check_case(answer, case, label)
            if finding is None:
                report.passed_cases += 1
            else:
                report.add(finding)
                break  # pára no primeiro erro: mais erros não ajudam a aprender
        return report

    def _check_case(self, answer: str, case: Case, label: str) -> Finding | None:
        root = Path(tempfile.mkdtemp(prefix="ft42-shell-"))
        try:
            # Os dois lados correm SEQUENCIALMENTE no mesmo caminho absoluto, não
            # em paralelo em caminhos diferentes. A primeira versão usava `ref/` e
            # `usr/` lado a lado, e então qualquer exercício cuja saída contivesse
            # o caminho — o `pwd`, logo o primeiro de todos — falhava sempre,
            # porque "ref" e "usr" diferem. Apanhado ao validar o pack.
            workdir = root / "trabalho"

            workdir.mkdir(parents=True)
            try:
                reference = _run_side(self.exercise.solution, case, workdir)
            except RuntimeError as exc:
                # O exercício está mal feito. Não é culpa de quem o está a resolver.
                return Finding(
                    severity=Severity.BLOCKER,
                    title=f"{label}: o exercício está mal configurado",
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix="Isto é um bug do ft42. A tua resposta não foi avaliada.",
                )

            # Só rebentar conta como exercício quebrado. Um código de saída
            # diferente de zero é perfeitamente normal e muitas vezes é o próprio
            # objectivo do exercício: `cat ficheiro-que-falta` sai com 1, e
            # `grep` sem correspondência também. A primeira versão tratava
            # qualquer status != 0 como bug do exercício e invalidava três
            # exercícios válidos; os testes apanharam-no.
            if reference.result.crashed or reference.result.timed_out:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=f"{label}: a solução de referência rebentou",
                    fault=Fault.EXERCISE,
                    why=reference.result.diagnosis,
                    fix="Isto é um bug do ft42. A tua resposta não foi avaliada.",
                    evidence=reference.result.stderr.strip(),
                )

            # Apaga e recria a mesma pasta, para o aluno partir exactamente do
            # mesmo estado e no mesmo caminho.
            shutil.rmtree(workdir, ignore_errors=True)
            workdir.mkdir(parents=True)
            try:
                student = _run_side(answer, case, workdir)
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
        self, case: Case, label: str, reference: _Side, student: _Side
    ) -> Finding | None:
        # Antes de comparar saídas: a resposta rebentou?
        if student.result.timed_out:
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: o teu comando não terminou",
                why=student.result.diagnosis,
                fix="Verifica se ficaste à espera de entrada, ou se há um ciclo sem fim.",
            )
        if student.result.crashed:
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: o teu comando foi interrompido",
                why=student.result.diagnosis,
                fix="Vê o comando com calma; algo o matou a meio.",
            )

        if "status" in case.compare and student.result.status != reference.result.status:
            # Um status diferente com stdout igual quase sempre é comando errado.
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: código de saída errado",
                why=(
                    f"Esperava {reference.result.status}, veio {student.result.status}."
                    " Um código diferente de zero significa que o comando falhou."
                ),
                fix="Confirma o nome do comando e as opções que lhe deste.",
                evidence=student.result.stderr.strip(),
            )

        if "stdout" in case.compare and student.result.stdout != reference.result.stdout:
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: saída diferente do esperado",
                why=first_difference(reference.result.stdout, student.result.stdout),
                fix="Compara as duas saídas linha a linha.",
                evidence=(
                    f"esperado:\n{reference.result.stdout}\n"
                    f"--- obtido:\n{student.result.stdout}"
                ),
            )

        if "stderr" in case.compare and student.result.stderr != reference.result.stderr:
            return Finding(
                severity=Severity.FAIL,
                title=f"{label}: mensagens de erro diferentes",
                why=first_difference(reference.result.stderr, student.result.stderr),
                fix="O enunciado pede uma mensagem de erro específica.",
                evidence=(
                    f"esperado:\n{reference.result.stderr}\n"
                    f"--- obtido:\n{student.result.stderr}"
                ),
            )

        if "tree" in case.compare:
            problems = _tree_diff(reference.tree, student.tree)
            if problems:
                return Finding(
                    severity=Severity.FAIL,
                    title=f"{label}: os ficheiros não ficaram como deviam",
                    why="; ".join(problems[:4]),
                    fix="O exercício avalia o efeito no disco, não o que escreves no ecrã.",
                    evidence="\n".join(problems),
                )
        return None


# ---------------------------------------------------------------------------
#  Revelação da solução
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Guidance:
    """O que mostrar à pessoa depois de uma tentativa falhada."""

    attempts_left: int
    hint: str = ""
    solution: str = ""
    explanation: str = ""

    @property
    def reveals_solution(self) -> bool:
        return bool(self.solution)


def guidance_for(
    exercise: ShellExercise,
    progress,
) -> Guidance:
    """Pista agora, solução só depois de esgotar as tentativas.

    As pistas vão subindo de concretude à medida que as tentativas se gastam, para
    a primeira falha não entregar logo tudo.
    """
    failed = progress.failed_attempts(exercise.id)
    if progress.may_reveal_solution(exercise.id, exercise.reveal_after):
        progress.mark_revealed(exercise.id)
        return Guidance(
            attempts_left=0,
            solution=exercise.solution,
            explanation=exercise.explanation,
        )

    left = progress.attempts_until_reveal(exercise.id, exercise.reveal_after)
    hint = ""
    if exercise.hints:
        index = min(max(failed - 1, 0), len(exercise.hints) - 1)
        hint = exercise.hints[index]
    return Guidance(attempts_left=left, hint=hint)
