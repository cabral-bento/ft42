"""What the four answer testers say the same way.

`cex`, `shellex`, `makeex` and `pyex` each keep their own comparison: what is
right in a Makefile is not what is right in a command. What was the same in all
of them is here, once: a program that does not stop, that crashes, that never
stops writing or that fills the disk, the loop over the cases, and where two
texts start to differ. «It never stops writing» was once added to two of them
and forgotten in the others.

They are functions and not a base class: each tester calls what it needs.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import NamedTuple, Protocol, TypeVar

from . import jail, runner
from .idioma import L
from .verdict import Fault, Finding, Report, Severity, comparacao


class Dito(NamedTuple):
    """What one tester says of one way of ending badly."""

    title: str
    fix: str = ""
    why: str = ""
    """Empty: what `runner` says of the result."""
    evidence: str = ""


class _Case(Protocol):
    @property
    def name(self) -> str: ...


Caso = TypeVar("Caso", bound=_Case)


def corre_casos(report: Report, cases: Sequence[Caso],
                check: Callable[[Caso, str], Finding | None]) -> None:
    """Runs the cases in order and stops at the first one that fails: more
    errors do not help learning."""
    report.total_cases = len(cases)
    for index, case in enumerate(cases, start=1):
        label = case.name or L(f"caso {index}", f"case {index}")
        finding = check(case, label)
        if finding is not None:
            report.add(finding)
            return
        report.passed_cases += 1


def acabou_mal(result: runner.Result) -> bool:
    """Whether it was stopped, by a signal or by ft42.

    A reference that ends like this is a broken exercise. An exit code that is
    not zero is not: it is often what the exercise is about.
    """
    return result.crashed or result.timed_out or result.excedeu


def porque_parou(expected: runner.Result, got: runner.Result, *,
                 espaco: Dito, tempo: Dito, sinal: Dito, escrita: Dito,
                 crua: bool = True) -> Finding | None:
    """The failure of an answer that did not end by itself, or `None`.

    It goes before any comparison: the output was cut and the exit code is
    ft42's, and «expected 0, got 125» spoke of a code nobody wrote. The four
    ways are all required, so that no tester forgets one.
    """
    if not acabou_mal(got):
        return None
    if got.encheu:
        porque, procura = runner.sobre_o_espaco()
        dito = espaco._replace(why=porque, fix=procura)
    elif got.timed_out:
        dito = tempo
    elif got.crashed:
        dito = sinal
    else:
        canal = "stdout" if len(got.stdout) >= len(got.stderr) else "stderr"
        dito = escrita._replace(evidence=comparacao(
            getattr(expected, canal), getattr(got, canal), escrita.evidence,
            crua=crua))
    return Finding(
        severity=Severity.FAIL,
        title=dito.title,
        why=dito.why or got.diagnosis,
        fix=dito.fix,
        evidence=dito.evidence,
    )


def mal_configurado(label: str, reason: Exception, fix: str) -> Finding:
    """The case's own setup failed: nobody's answer was called into question."""
    return Finding(
        severity=Severity.BLOCKER,
        title=L(f"{label}: o exercício está mal configurado",
                f"{label}: the exercise is misconfigured",
                f"{label} : l'exercice est mal configuré"),
        fault=Fault.EXERCISE,
        why=str(reason),
        fix=fix,
    )


def nao_avaliada(refusal: jail.Refusal) -> Finding:
    """An answer that is not run where there is no isolation."""
    return Finding(
        severity=Severity.BLOCKER,
        title=L("Resposta não avaliada, por segurança",
                "Answer not evaluated, for safety",
                "Réponse non évaluée, par sécurité"),
        fault=Fault.ENVIRONMENT,
        why=refusal.reason,
        fix=refusal.fix,
    )


def corrige(tester, resposta, alvo: str) -> Report:
    """`tester.check(resposta)`. If what watched the answer was killed, it is
    «not evaluated», and not a fail: nobody saw how the answer ended."""
    try:
        return tester.check(resposta)
    except runner.SemResultado as exc:
        report = Report(target=alvo)
        report.add(Finding(
            severity=Severity.BLOCKER,
            title=L("Não consegui corrigir a tua resposta",
                    "I could not grade your answer",
                    "Je n'ai pas pu corriger ta réponse"),
            fault=Fault.ENVIRONMENT,
            why=str(exc),
            fix=L("Fecha programas que não uses e corrige outra vez.",
                  "Close programs you are not using, and grade it again.",
                  "Ferme les programmes inutiles et corrige à nouveau."),
        ))
        return report


def primeira_diferenca(expected: str, got: str) -> str:
    """Where the two texts diverge, with the invisibles made visible.

    The difference is usually a space or a newline, and "expected X, got Y" does
    not show it.
    """
    limit = min(len(expected), len(got))
    index = 0
    while index < limit and expected[index] == got[index]:
        index += 1
    if index == len(expected) == len(got):
        return ""

    def visible(text: str) -> str:
        if index >= len(text):
            return L("fim do texto", "end of text", "la fin du texte")
        return {
            " ": L("um espaço", "a space", "un espace"),
            "\t": L("um tab", "a tab", "une tabulation"),
            "\n": L("uma mudança de linha", "a newline",
                    "un retour à la ligne"),
        }.get(text[index], repr(text[index]))

    return L(f"primeira diferença no caractere {index + 1}: "
             f"esperava {visible(expected)}, veio {visible(got)}",
             f"first difference at character {index + 1}: "
             f"expected {visible(expected)}, got {visible(got)}",
             f"première différence au caractère {index + 1} : "
             f"{visible(expected)} attendu, {visible(got)} obtenu")
