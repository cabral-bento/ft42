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
import re
import shutil
import stat
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import jail, runner
from .idioma import L
from .verdict import Fault, Finding, Report, Severity

#: O que se compara entre o lado do aluno e o lado da referência.
#: `modes` são as permissões de cada ficheiro (`-rwxr-xr-x`). Não entram na
#: `tree` de propósito: os exercícios de guiões aceitam `bash x.sh` sem
#: `chmod`, e passariam a exigi-lo. Pede-se onde o enunciado é sobre isso.
COMPARABLE = ("stdout", "stderr", "status", "tree", "modes")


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
            raise ValueError(L(f"não sei comparar {unknown}; use {COMPARABLE}",
                f"I do not know how to compare {unknown}; use {COMPARABLE}"))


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
            raise ValueError(L(f"{self.id}: um exercício precisa de pelo menos um caso",
                f"{self.id}: an exercise needs at least one case"))
        if not self.solution.strip():
            raise ValueError(L(f"{self.id}: falta a solução de referência",
                f"{self.id}: the reference solution is missing"))


# ---------------------------------------------------------------------------
#  Execução
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _Side:
    """Um lado da comparação, já corrido."""

    result: runner.Result
    tree: dict[str, str]
    modes: dict[str, str] = field(default_factory=dict)


def _modos(root: Path) -> dict[str, str]:
    """As permissões do dono de cada ficheiro e pasta, como o `ls -l` as mostra.

    Sem isto, o `shell/023` («dá-lhe permissão de execução») passava com
    `echo errado`: o ficheiro ficava igual em nome e conteúdo, e a árvore não
    via mais nada.
    """
    modos: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        try:
            #: Só o tipo e o dono (`-rwx`): «dá-lhe permissão de execução»
            #: aceita `chmod +x`, `u+x` e `755`. Onde o número exacto importa
            #: (shell/121, 122), o exercício compara o `ls -l` no output.
            modos[str(path.relative_to(root))] = stat.filemode(
                path.lstat().st_mode)[:4]
        except OSError:
            continue
    return modos


def _snapshot(root: Path) -> dict[str, str]:
    """Árvore de ficheiros como dicionário caminho -> conteúdo.

    Pastas aparecem com valor `"<pasta>"`, para que criar uma pasta vazia conte.
    Binários aparecem pelo tamanho, para não encher o diff.
    """
    snapshot: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        relative = str(path.relative_to(root))
        if path.is_dir():
            snapshot[relative] = L("<pasta>",
                "<folder>")
            continue
        try:
            snapshot[relative] = path.read_text()
        except (UnicodeDecodeError, OSError):
            try:
                snapshot[relative] = L(f"<binário {path.stat().st_size} bytes>",
                    f"<binary {path.stat().st_size} bytes>")
            except OSError:
                snapshot[relative] = L("<ilegível>",
                    "<unreadable>")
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
                L(f"o setup do caso falhou (status {prep.status}): {prep.stderr.strip()}",
                    f"the case setup failed (status {prep.status}): {prep.stderr.strip()}")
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
        env=env, limpo=True,
    )
    return _Side(result=result, tree=_snapshot(workdir),
                 modes=_modos(workdir))


def _conselho_do_codigo(codigo: int, stderr: str) -> str:
    """O que o código de saída quer dizer, e a primeira linha do stderr.

    O relatório dizia só «confirma o nome do comando», e o stderr — que diz
    exactamente o que correu mal — ficava escondido na evidência, que o ecrã
    não mostra.
    """
    if codigo == 127:
        texto = L("127 quer dizer «comando não encontrado»: o nome está mal "
                  "escrito, ou o programa não existe aqui.",
                  "127 means \"command not found\": the name is misspelt, or "
                  "the program does not exist here.",
                  "127 veut dire « commande introuvable » : le nom est mal "
                  "écrit, ou le programme n'existe pas ici.")
    elif codigo == 126:
        texto = L("126 quer dizer que o ficheiro existe mas não se pode "
                  "executar: falta o `chmod +x`?",
                  "126 means the file exists but cannot be executed: is "
                  "`chmod +x` missing?",
                  "126 veut dire que le fichier existe mais ne peut pas être "
                  "exécuté : il manque `chmod +x` ?")
    else:
        texto = L("Confirma o nome do comando e as opções que lhe deste.",
                  "Check the command name and the options you gave it.",
                  "Vérifie le nom de la commande et ses options.")
    primeira = next((l.strip() for l in stderr.splitlines() if l.strip()), "")
    if primeira:
        #: O caminho do guião temporário não interessa a ninguém.
        primeira = re.sub(r"^\S*resposta\.sh: (line|linha) \d+: ", "",
                          primeira)
        texto += " " + L("O erro foi: ", "The error was: ",
                         "L'erreur était : ") + f"`{primeira[:120]}`"
    return texto


def _tree_diff(reference: dict[str, str], student: dict[str, str]) -> list[str]:
    """Diferenças entre as duas árvores, em linguagem humana."""
    problems: list[str] = []
    for path in sorted(set(reference) - set(student)):
        problems.append(L(f"falta: {path}",
            f"missing: {path}"))
    for path in sorted(set(student) - set(reference)):
        problems.append(L(f"a mais: {path}", f"extra: {path}",
                          f"en trop : {path}"))
    for path in sorted(set(reference) & set(student)):
        if reference[path] != student[path]:
            problems.append(
                L(f"conteúdo diferente em {path}: "
                f"esperado {reference[path]!r}, obtido {student[path]!r}",
                    f"different content in {path}: "
                    f"expected {reference[path]!r}, got {student[path]!r}")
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
            return L("fim do texto",
                "end of text")
        char = text[position]
        return {
            " ": L("um espaço",
                "a space"), "\t": L("um tab",
                "a tab"), "\n": L("uma mudança de linha",
                "a newline"),
        }.get(char, repr(char))

    if index == limit and len(expected) == len(got):
        return ""
    return (
        L(f"primeira diferença no caractere {index + 1}: "
        f"esperava {visible(expected, index)}, veio {visible(got, index)}",
            f"first difference at character {index + 1}: "
            f"expected {visible(expected, index)}, got {visible(got, index)}")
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
                    title=L("Resposta vazia", "Empty answer", "Réponse vide"),
                    why=L("Não escreveste nada.",
                        "You did not write anything."),
                    fix=L("Escreve o comando que resolve o enunciado.",
                        "Write the command that solves the statement."),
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
                        title=L("Resposta recusada por segurança",
                            "Answer refused for safety"),
                        fault=Fault.ENVIRONMENT,
                        why=refusal.reason,
                        fix=refusal.fix,
                    )
                )
                return report

        report.total_cases = len(self.exercise.cases)
        for index, case in enumerate(self.exercise.cases, start=1):
            label = case.name or L(f"caso {index}",
                f"case {index}")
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
                    title=L(f"{label}: o exercício está mal configurado",
                        f"{label}: the exercise is misconfigured"),
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix=L("Isto é um bug do ft42. A tua resposta não foi avaliada.",
                        "This is a bug in ft42. Your answer was not evaluated."),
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
                    title=L(f"{label}: a solução de referência rebentou",
                        f"{label}: the reference solution crashed"),
                    fault=Fault.EXERCISE,
                    why=reference.result.diagnosis,
                    fix=L("Isto é um bug do ft42. A tua resposta não foi avaliada.",
                        "This is a bug in ft42. Your answer was not evaluated."),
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
                    title=L(f"{label}: o exercício está mal configurado",
                        f"{label}: the exercise is misconfigured"),
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix=L("Isto é um bug do ft42.",
                        "This is a bug in ft42."),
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
                title=L(f"{label}: o teu comando não terminou",
                    f"{label}: your command did not finish"),
                why=student.result.diagnosis,
                fix=L("Verifica se ficaste à espera de entrada, ou se há um ciclo sem fim.",
                    "Check whether it was waiting for input, or whether there is an endless loop."),
            )
        if student.result.crashed:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu comando foi interrompido",
                    f"{label}: your command was interrupted"),
                why=student.result.diagnosis,
                fix=L("Vê o comando com calma; algo o matou a meio.",
                    "Look at the command calmly; something killed it halfway."),
            )

        if "status" in case.compare and student.result.status != reference.result.status:
            # Um status diferente com stdout igual quase sempre é comando errado.
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: código de saída errado",
                    f"{label}: wrong exit code"),
                why=(
                    L(f"Esperava {reference.result.status}, veio {student.result.status}."
                    " Um código diferente de zero significa que o comando falhou.",
                        f"Expected {reference.result.status}, got {student.result.status}."
                        " A non-zero code means the command failed.")
                ),
                fix=_conselho_do_codigo(student.result.status,
                                        student.result.stderr),
                evidence=student.result.stderr.strip(),
            )

        if "stdout" in case.compare and student.result.stdout != reference.result.stdout:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: saída diferente do esperado",
                    f"{label}: output differs from what was expected"),
                why=first_difference(reference.result.stdout, student.result.stdout),
                fix=L("Compara as duas saídas linha a linha.",
                    "Compare the two outputs line by line."),
                evidence=(
                    f"esperado:\n{reference.result.stdout}\n"
                    f"--- obtido:\n{student.result.stdout}"
                ),
            )

        if "stderr" in case.compare and student.result.stderr != reference.result.stderr:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: mensagens de erro diferentes",
                    f"{label}: different error messages"),
                why=first_difference(reference.result.stderr, student.result.stderr),
                fix=L("O enunciado pede uma mensagem de erro específica.",
                    "The statement asks for a specific error message."),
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
                    title=L(f"{label}: os ficheiros não ficaram como deviam",
                        f"{label}: the files did not end up as they should"),
                    why="; ".join(problems[:4]),
                    fix=L("O exercício avalia o efeito no disco, não o que escreves no ecrã.",
                        "The exercise checks the effect on disk, not what you print on screen."),
                    evidence="\n".join(problems),
                )

        if "modes" in case.compare:
            diferentes = [
                L(f"{caminho}: esperado {modo}, obtido "
                  f"{student.modes.get(caminho, '(não existe)')}",
                  f"{caminho}: expected {modo}, got "
                  f"{student.modes.get(caminho, '(does not exist)')}",
                  f"{caminho} : attendu {modo}, obtenu "
                  f"{student.modes.get(caminho, '(inexistant)')}")
                for caminho, modo in reference.modes.items()
                if student.modes.get(caminho) != modo
            ]
            if diferentes:
                return Finding(
                    severity=Severity.FAIL,
                    title=L(f"{label}: as permissões não ficaram como deviam",
                            f"{label}: the permissions are not what they "
                            "should be",
                            f"{label} : les permissions ne sont pas celles "
                            "attendues"),
                    why="; ".join(diferentes[:4]),
                    fix=L("Confirma com `ls -l` depois de mudar as permissões.",
                          "Check with `ls -l` after changing the permissions.",
                          "Vérifie avec `ls -l` après avoir changé les "
                          "permissions."),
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
