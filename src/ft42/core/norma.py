"""The Norm, by `norminette`: of the files of a project, and of an answer.

Both read the same output. They differ in what they accept: a project is graded
as at 42, where a missing header is an error; an exercise has no login to put
in one, and there it is only said.
"""

from __future__ import annotations

import re
import tempfile
from collections.abc import Sequence
from pathlib import Path

from . import runner
from .idioma import L
from .verdict import Fault, Finding, Severity

#: The colours a tool puts in its output (`\x1b[97m`). norminette colours some
#: messages even when nobody is looking, and only the recent ones have
#: `--no-colors`.
_CORES = re.compile(r"\x1b\[[0-9;]*m")

#: The error of a file without the 42 header.
_SEM_CABECALHO = "INVALID_HEADER"

#: An error with its rule and its line. What has neither (`Error: Nested
#: parentheses...`) is norminette giving up on the file, not a rule broken.
_REGRA = re.compile(r"Error:\s+([A-Z][A-Z0-9_]+)\s+\(line:\s*\d+")


def corre(nomes: Sequence[str], pasta: Path,
          prazo: float) -> tuple[runner.Result, dict[str, list[str]]]:
    """Runs norminette in `pasta`, and gives the files with errors and theirs."""
    result = runner.run(["norminette", *nomes], cwd=pasta, timeout=prazo)
    bad: dict[str, list[str]] = {}
    current = ""
    for line in _CORES.sub("", result.stdout).splitlines():
        if line.endswith(": Error!"):
            current = line.split(":")[0]
            bad.setdefault(current, [])
        elif line.startswith("Error:") and current:
            bad[current].append(line.strip())
    return result, bad


def linha_do_erro(erro: str) -> int | None:
    """The line number norminette puts in an error message.

    The form is `Error: NOME  (line:  63, col:  25): descrição`.
    """
    achado = re.search(r"line:\s*(\d+)", erro)
    return int(achado.group(1)) if achado else None


def nao_instalado(ferramenta: str) -> str:
    return L(f"não tens a `{ferramenta}` instalada",
             f"`{ferramenta}` is not installed",
             f"`{ferramenta}` n'est pas installé")


def como_instalar(ferramenta: str) -> str:
    """`pip install` alone is refused by the Python of Debian and Ubuntu."""
    return f"pipx install {ferramenta}"


# ---------------------------------------------------------------------------
#  An answer
# ---------------------------------------------------------------------------


def confere(resposta: dict[str, str], referencia: dict[str, str],
            prazo: float = 30.0) -> Finding | None:
    """The Norm in the files of an answer: `None` when they pass.

    The reference is only asked when the answer fails: if it fails too, it is
    the exercise that is broken. What norminette did not see is never a
    failure, and never a pass either.
    """
    if not runner.tool_available("norminette"):
        return _nao_avaliada(nao_instalado("norminette"),
                             como_instalar("norminette"))
    erros = _erros(resposta, prazo)
    if isinstance(erros, Finding):
        return erros
    for nome, linhas in erros.items():
        a_serio = [e for e in linhas if _SEM_CABECALHO not in e]
        if not a_serio:
            continue
        da_referencia = _erros(referencia, prazo)
        if isinstance(da_referencia, Finding):
            return da_referencia
        if any(_SEM_CABECALHO not in e
               for es in da_referencia.values() for e in es):
            return Finding(
                severity=Severity.BLOCKER,
                title=L("A solução de referência não passa a Norma",
                        "The reference solution does not pass the Norm",
                        "La solution de référence ne passe pas la Norme"),
                fault=Fault.EXERCISE,
                why=L("O exercício está mal configurado.",
                      "The exercise is misconfigured.",
                      "L'exercice est mal configuré."),
                fix=L("Isto é um bug do ft42. Não conta contra ti.",
                      "This is a bug in ft42. It does not count against you.",
                      "C'est un bug de ft42. Cela ne compte pas contre toi."))
        linha = linha_do_erro(a_serio[0])
        return Finding(
            severity=Severity.FAIL,
            title=L(f"Norma: {nome}, linha {linha}",
                    f"Norm: {nome}, line {linha}",
                    f"Norme : {nome}, ligne {linha}"),
            why=L(f"O código funciona, mas tem {len(a_serio)} erro(s) de "
                  "Norma, e aqui a Norma conta.",
                  f"The code works, but it has {len(a_serio)} Norm error(s), "
                  "and here the Norm counts.",
                  f"Le code marche, mais il a {len(a_serio)} erreur(s) de "
                  "Norme, et ici la Norme compte."),
            fix=L(f"Corre `norminette {nome}` e corrige de cima para baixo.",
                  f"Run `norminette {nome}` and fix it from top to bottom.",
                  f"Lance `norminette {nome}` et corrige de haut en bas."),
            file=nome,
            line=linha,
            evidence="\n".join(a_serio[:12]))
    if not erros:
        return None
    return Finding(
        severity=Severity.WARN,
        title=L("Falta o cabeçalho da 42: ", "The 42 header is missing: ",
                "Il manque l'en-tête 42 : ") + ", ".join(erros),
        why=L("Aqui não conta. Num projeto, a `norminette` dá erro sem ele.",
              "It does not count here. In a project, `norminette` gives an "
              "error without it.",
              "Ici, cela ne compte pas. Dans un projet, `norminette` donne une "
              "erreur sans lui."),
        fix=L("O teu editor põe-no por ti, se tiver a extensão «42 header».",
              "Your editor adds it for you, with the «42 header» extension.",
              "Ton éditeur l'ajoute pour toi, avec l'extension « 42 header »."))


def _erros(textos: dict[str, str],
           prazo: float) -> dict[str, list[str]] | Finding:
    """The errors of each file that has some, on a copy; or why norminette
    did not say."""
    with tempfile.TemporaryDirectory(prefix="ft42-norma-") as tmp:
        pasta = Path(tmp)
        for nome, texto in textos.items():
            (pasta / nome).write_text(texto)
        result, bad = corre(list(textos), pasta, prazo)
    if result.timed_out:
        return _nao_avaliada(L("a norminette não terminou",
                               "norminette did not finish",
                               "la norminette n'a pas terminé"))
    ditos = set(re.findall(r"^(.+): (?:OK|Error)!$",
                           _CORES.sub("", result.stdout), re.M))
    if (ditos != set(textos) or bool(bad) == result.ok
            or not all(es and all(map(_REGRA.match, es))
                       for es in bad.values())):
        return _nao_avaliada(L(
            "não percebi o que a norminette respondeu",
            "norminette gave an answer I do not understand",
            "je n'ai pas compris la réponse de la norminette"),
            evidence=(result.stdout + result.stderr).strip()[:600])
    return bad


def _nao_avaliada(porque: str, instala: str = "",
                  evidence: str = "") -> Finding:
    return Finding(
        severity=Severity.BLOCKER,
        title=L("A Norma não foi avaliada", "The Norm was not evaluated",
                "La Norme n'a pas été évaluée"),
        fault=Fault.ENVIRONMENT,
        why=L(f"O código funciona. Falta ver a Norma: {porque}.",
              f"The code works. The Norm is still to be seen: {porque}.",
              f"Le code marche. Il reste à voir la Norme : {porque}."),
        fix=(L("Instala-a e corrige outra vez: ",
               "Install it and grade again: ",
               "Installe-la et corrige à nouveau : ") + f"`{instala}`"
             if instala else
             L("Não conta contra ti. Corre `norminette` à mão para veres a "
               "resposta dela.",
               "It does not count against you. Run `norminette` by hand to see "
               "its answer.",
               "Cela ne compte pas contre toi. Lance `norminette` à la main "
               "pour voir sa réponse.")),
        evidence=evidence)
