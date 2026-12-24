"""A second `main.c` the student does not see, and the files a program creates.

The exercises are in `tests/dados/varios_ficheiros*.toml`: they are not in any
track, they prove the grader. Each one has right answers written in unusual
ways, that have to pass, and wrong ones, that have to fail for the reason said.
"""

from __future__ import annotations

import os
import time
from dataclasses import replace
from pathlib import Path

import pytest

from ft42.core import cex, cpack, idioma, jail, pyex, runner
from ft42.core.toml import tomllib
from ft42.core.verdict import Outcome

DADOS = Path(__file__).parent / "dados"
VOLTAS = int(os.environ.get("FT42_VOLTAS", "1"))


def _le(nome: str, carrega) -> dict:
    with open(DADOS / nome, "rb") as ficheiro:
        cru = {e["id"]: e for e in tomllib.load(ficheiro)["exercise"]}
    return {e.id: (e, cru[e.id]) for e in carrega(DADOS / nome)}


EM_C = _le("varios_ficheiros.toml", cpack.load_exercises)
EM_PY = _le("varios_ficheiros_py.toml", pyex.load_exercises)
TODOS = [(cex.CRunner, *par) for par in EM_C.values()] \
    + [(pyex.PyRunner, *par) for par in EM_PY.values()]
CERTAS = [pytest.param(motor, ex, resposta, id=f"{ex.id[6:]}-{i}")
          for motor, ex, cru in TODOS
          for i, resposta in enumerate((ex.solution, *cru["certas"]))]
ERRADAS = [pytest.param(motor, ex, *errada, id=f"{ex.id[6:]}-{i}")
           for motor, ex, cru in TODOS
           for i, errada in enumerate(cru["erradas"], 1)]
PACK = {e.id: e for e in (*cpack.load_c_pack(), *pyex.load_py_pack())}

pytestmark = pytest.mark.skipif(not runner.tool_available("cc"),
                                reason="needs cc")


@pytest.fixture(autouse=True)
def _in_english():
    """`conftest` puts the Portuguese back."""
    idioma.define("en")


@pytest.mark.parametrize("motor, ex, resposta", CERTAS)
def test_right_answers_pass(motor, ex, resposta):
    for _ in range(VOLTAS):
        report = motor(ex).check(resposta)
        assert report.resolvido, report.findings
        assert report.total_cases == len(ex.cases)


@pytest.mark.parametrize("motor, ex, resposta", CERTAS)
def test_right_answers_pass_without_a_box_too(motor, ex, resposta,
                                              monkeypatch):
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    report = motor(ex).check(resposta)
    assert report.resolvido, report.findings


@pytest.mark.parametrize("motor, ex, resposta, titulo, porque", ERRADAS)
def test_wrong_answers_fail_and_say_why(motor, ex, resposta, titulo, porque):
    for _ in range(VOLTAS):
        start = time.monotonic()
        report = motor(ex).check(resposta)
        assert report.outcome is Outcome.FAILS, report.findings
        finding = report.sorted_findings()[0]
        assert titulo in finding.title, finding
        assert porque in finding.why, finding
        assert time.monotonic() - start < 60


@pytest.mark.skipif(not runner.sanitizer_works(), reason="needs libasan")
@pytest.mark.parametrize("nome, caso, frase", [
    ("prova/mistura", "(other values)", "another `main.c`"),
    ("prova/copia", "(over an old one)", ""),
])
def test_the_sanitizer_sees_the_later_cases_too(nome, caso, frase):
    """With the second main.c, and with the files of the case."""
    ex, cru = EM_C[nome]
    report = cex.CRunner(ex).check(cru["so_a_memoria"])
    assert report.passed_cases == report.total_cases
    assert report.outcome is Outcome.FAILS
    finding = report.sorted_findings()[0]
    assert finding.title.endswith(caso) and frase in finding.why, finding


def test_a_broken_second_main_accuses_nobody():
    """A name both use, or a main.c that does not compile: the student could
    not have known."""
    ex, cru = EM_C["prova/mistura"]
    visible = ex.hidden_main.replace(
        "int	main(void)", "int	ajuda(int a) { return (a); }\nint	main(void)")
    clash = replace(ex, hidden_main=visible)
    report = cex.CRunner(clash).check(cru["certas"][1])
    assert report.outcome is not Outcome.FAILS and not report.resolvido
    assert report.not_student_fault
    assert cex.CRunner(clash).check(cru["certas"][0]).resolvido

    broken = replace(ex, hidden_main="int	main(void) { return (x); }")
    report = cex.CRunner(broken).check(ex.solution)
    assert report.not_student_fault and report.outcome is not Outcome.FAILS


@pytest.mark.parametrize("motor, ex, muda", [
    pytest.param(cex.CRunner, EM_C["prova/copia"][0], '"copia.txt"', id="c"),
    pytest.param(pyex.PyRunner, EM_PY["prova/lista"][0], '"notas/lista.txt"',
                 id="py"),
])
def test_a_reference_without_the_file_is_the_exercises_fault(motor, ex, muda):
    mudo = replace(ex, solution=ex.solution.replace(muda, '"outro"'))
    report = motor(mudo).check(ex.solution)
    assert report.not_student_fault and not report.resolvido


SO_ECRA_C = """#include <stdio.h>
int	main(void)
{
	FILE	*f = fopen("dados.txt", "r");
	int		c;

	if (!f)
		return (1);
	while ((c = getc(f)) != EOF)
		putchar(c);
	return (0);
}
"""


@pytest.mark.parametrize("nome, resposta, titulo", [
    ("exame/018-copia_ficheiro",
     SO_ECRA_C.replace("<stdio.h>", "<fcntl.h>\n#include <unistd.h>")
     .replace("FILE	*f = fopen(\"dados.txt\", \"r\")",
              "int		f = open(\"dados.txt\", O_RDONLY)")
     .replace("int		c;", "char	c;").replace("!f", "f < 0")
     .replace("(c = getc(f)) != EOF", "read(f, &c, 1) == 1")
     .replace("putchar(c)", "write(1, &c, 1)"), "did not create"),
    ("python/154", 'print("primeira\\nsegunda")', "did not create"),
    ("python/155", 'print("um\\ndois")', "did not create"),
    ("python/161", 'print("nome,quadrado\\n2,4\\n3,9")', "did not create"),
    ("python/205", 'print("0o600\\nja existe")', "did not create"),
    ("exame/018-conta_linhas",
     '#include <unistd.h>\nint	main(void)\n{\n	write(1, "4\\n", 2);\n'
     '	return (0);\n}\n', "output differs"),
    ("exame/018-conta_bytes",
     '#include <unistd.h>\nint	main(void)\n{\n	write(1, "38\\n", 3);\n'
     '	return (0);\n}\n', "output differs"),
    ("exame/018-mostra_ficheiro",
     PACK["exame/018-mostra_ficheiro"].solution.replace(
         "return (1)", "return (0)"), "wrong exit code"),
    ("exame/017-soma_recursiva",
     "int	soma_recursiva(int n)\n{\n	if (n == 10)\n		return (55);\n"
     "	if (n == 100)\n		return (5050);\n	return (n == 1);\n}\n",
     "output differs"),
    ("exame/017-tabela_de_operacoes",
     "int	calcula(char o, int a, int b)\n{\n	(void)b;\n	if (a != 2)\n"
     "		return (0);\n	if (o == '*')\n		return (6);\n	return ("
     "(o == '+') * 5 - (o == '-'));\n}\n", "output differs"),
], ids=lambda v: v if v.startswith(("exame/", "python/")) else "")
def test_what_used_to_pass_in_the_tracks(nome, resposta, titulo):
    ex = PACK[nome]
    motor = cex.CRunner if nome.startswith("exame/") else pyex.PyRunner
    assert motor(ex).check(ex.solution).resolvido
    report = motor(ex).check(resposta)
    assert report.outcome is Outcome.FAILS, report.findings
    assert titulo in report.sorted_findings()[0].title, report.findings


@pytest.mark.parametrize("nome, resposta", [
    ("python/154", 'open("saida.txt", "w").write("primeira\\nsegunda")\n'
                   'print(open("saida.txt").read())'),
    ("python/155", 'open("registo.txt", "w").write("um\\n")\n'
                   'open("registo.txt", "a").write("dois")\n'
                   'print(open("registo.txt").read())'),
    ("python/205", PACK["python/205"].solution.replace('chave\\n', 'chave')),
])
def test_the_last_newline_of_a_text_file_does_not_count(nome, resposta):
    report = pyex.PyRunner(PACK[nome]).check(resposta)
    assert report.resolvido, report.findings


def test_a_file_that_grows_is_not_read_whole(tmp_path):
    from ft42.core import criados

    with open(tmp_path / "grande", "wb") as ficheiro:
        ficheiro.truncate(1 << 32)
    assert len(criados.le(tmp_path, "grande").dados) == criados.TETO + 1
    (tmp_path / "fora").mkdir()
    (tmp_path / "fora" / "x").write_text("x")
    (tmp_path / "liga").symlink_to("fora")
    assert criados.le(tmp_path, "fora/x").dados == b"x"
    assert criados.le(tmp_path, "liga/x").falta
    assert criados.le(tmp_path, "nada").falta
    assert criados.le(tmp_path, "fora").falta


@pytest.mark.parametrize("no_exercicio, no_caso", [
    ({"hidden_main": ""}, {}), ({}, {"hidden": False}),
    ({"given": {}}, {}), ({}, {"without": ("nada.txt",)}),
    ({}, {"files": {"../x": ""}}), ({}, {"creates": ("/x",)}),
    ({}, {"creates": ("prog",)}), ({}, {"buffer_size": 42}),
    ({"norm": True}, {}), ({"hidden_helpers": True}, {}),
])
def test_a_field_that_would_not_be_graded_is_refused(no_exercicio, no_caso):
    ex = EM_C["prova/mistura"][0]
    with pytest.raises(ValueError):
        replace(ex, **no_exercicio, cases=(
            ex.cases[0], replace(ex.cases[1], **no_caso)))
