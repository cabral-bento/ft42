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


#: Scripts, and the statement says with which code each one ends.
GUIOES_PEDEM = {"shell/050", "shell/157", "shell/173",
                "shell/174", "shell/200"}
GUIOES = [e for e, x in TUDO.items()
          if "\nFIM\n" in x.solution and any(c.verifica for c in x.cases)]


@pytest.mark.parametrize("ident", GUIOES)
def test_o_guiao_certo_que_acaba_num_teste_falso_passa(ident):
    exercicio = TUDO[ident]
    r = ShellRunner(exercicio).check(
        exercicio.solution.replace("\nFIM\n", "\nfalse\nFIM\n"))
    assert r.resolvido is (ident not in GUIOES_PEDEM), r.sorted_findings()


def test_a_certa_do_199_que_acaba_num_grep_sem_nada():
    assert ShellRunner(TUDO["shell/199"]).check("""cat > proibidas.sh <<'FIM'
for f in *.c; do
    grep -q malloc "$f" && echo "$f: malloc"
    grep -q printf "$f" && echo "$f: printf"
done
FIM
bash proibidas.sh""").resolvido


@pytest.mark.parametrize("ident, certo, errado", [
    ("shell/050", "    exit 1\n", "    exit 7\n"),
    ("shell/050", "    exit 2\n", "    exit 7\n"),
    ("shell/050", "linhas linhas\"\n", "linhas linhas\"\nexit 1\n"),
    ("shell/157", 'echo "a parar"', 'echo "a parar"; exit 1'),
    ("shell/173", "echo copiado\n", "echo copiado\nexit 1\n"),
    ("shell/174", "echo copiado\n", "echo copiado\nexit 1\n"),
    ("shell/195", "exit 0", "exit 1"),
    ("shell/200", "\nFIM\n", "\nexit 1\nFIM\n"),
])
def test_o_codigo_que_o_enunciado_pede_conta(ident, certo, errado):
    exercicio = TUDO[ident]
    assert certo in exercicio.solution, exercicio.solution
    assert not ShellRunner(exercicio).check(
        exercicio.solution.replace(certo, errado)).resolvido


def _deixa(guiao: str) -> str:
    return f"echo '{guiao}' > s; echo a"


def test_no_que_corre_depois_o_codigo_conta_quando_diz_alguma_coisa():
    """`test -f x` writes nothing: its code is the answer."""
    calado, fala = (Case(verifica=(c,))
                    for c in ("bash ./s; test -f x", "bash ./s"))
    assert _corrige(_deixa("touch x"), _deixa("true"), calado)
    assert not _corrige(_deixa("echo b"), _deixa("echo b; false"), fala)
    assert _corrige(_deixa("echo b"), _deixa("echo b; ls naoexiste"), fala)
    assert _corrige(_deixa("echo b; exit 3"), _deixa("echo b"), fala)
    #: Both complain, and the text of the errors is not compared.
    assert not _corrige(_deixa("echo b; ls x; true"),
                        _deixa("echo b; ls y; false"), fala)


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


def test_um_caso_seguinte_mal_feito_diz_que_o_erro_e_do_ft42():
    r = ShellRunner(ShellExercise(
        id="shell/999", title="x", level=0, statement="x", solution="echo a",
        explanation="x", cases=(Case(), Case(setup="exit 3"))
    )).check("echo a; false")
    assert r.not_student_fault and not r.student_failures
