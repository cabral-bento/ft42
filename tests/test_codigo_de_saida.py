"""Shell: the exit code only counts where the exercise is about it.

A right answer may end with a test that is false, and then its code is 1:
198 of the 213 exercises refused it, and their statements did not ask for a 0.
"""

from __future__ import annotations

import pytest

from ft42.core.shellex import Case, ShellExercise, ShellRunner
from ft42.core.shellpack import load_shell_pack

TUDO = {e.id: e for e in load_shell_pack()}

#: The statement says with which code to end.
PEDEM = {"shell/212", "shell/213"}


@pytest.mark.parametrize("ident", TUDO)
def test_a_certa_que_acaba_num_teste_falso_passa(ident):
    exercicio = TUDO[ident]
    r = ShellRunner(exercicio).check(
        exercicio.solution.rstrip("\n") + "\nfalse\n")
    assert r.resolvido is (ident not in PEDEM), r.sorted_findings()


def _corrige(solucao: str, resposta: str, *casos: Case) -> list[str]:
    r = ShellRunner(ShellExercise(
        id="shell/999", title="x", level=0, statement="x", solution=solucao,
        explanation="x", cases=casos)).check(resposta)
    return [f.title for f in r.sorted_findings()]


def test_um_comando_que_se_queixa_continua_errado():
    assert _corrige("echo a", "echo a; ls naoexiste", Case())
    assert not _corrige("echo a", "echo a; false", Case())


def test_se_um_caso_acaba_com_erro_o_codigo_conta_em_todos():
    """Who always ends with 1 is only wrong in the case that ends with 0."""
    casos = Case(args=("0",)), Case(args=("1",))
    assert _corrige("echo a; exit $1", "echo a; exit 1", *casos)
    assert not _corrige("echo a; exit $1", "echo a; (exit $1)", *casos)
