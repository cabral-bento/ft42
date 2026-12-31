"""What an answer can be since `c-2`: several files, a second `main.c`, a
`BUFFER_SIZE`, the Norm, and the files a program creates.

The exercises are in `tests/dados/varios_ficheiros*.toml`: they are not in any
track, they prove the grader. Each one has right answers written in unusual
ways, that have to pass, and wrong ones, that have to fail for the reason said.
"""

from __future__ import annotations

import os
import shutil
import time
from dataclasses import replace
from pathlib import Path

import pytest

from ft42.core import cex, cpack, idioma, jail, norma, pyex, runner, varios
from ft42.core.toml import tomllib
from ft42.core.verdict import Outcome, Severity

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


#: In CI it is installed: there, a skip would be the check gone.
needs_norminette = pytest.mark.skipif(
    shutil.which("norminette") is None and not os.environ.get("CI"),
    reason="needs norminette")


def _marcas(ex) -> list:
    return [needs_norminette] if getattr(ex, "norm", False) else []


def _inteira(ex, resposta):
    """An answer of several files says only what is not the reference's."""
    if isinstance(resposta, str):
        return resposta
    return {nome: texto for nome, texto in
            {**varios.referencia(ex), **resposta}.items() if texto is not False}


CERTAS = [pytest.param(motor, ex, resposta, id=f"{ex.id[6:]}-{i}",
                       marks=_marcas(ex))
          for motor, ex, cru in TODOS
          for i, resposta in enumerate((
              varios.referencia(ex),
              *(_inteira(ex, r) for r in cru["certas"])))]
ERRADAS = [pytest.param(motor, ex, _inteira(ex, errada[0]), *errada[1:],
                        id=f"{ex.id[6:]}-{i}", marks=_marcas(ex))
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
    ("prova/pedacos", "(one at a time)", ""),
    ("prova/lista", "(other values)", "another `main.c`"),
])
def test_the_sanitizer_sees_the_later_cases_too(nome, caso, frase):
    """With the second main.c, and with the files of the case."""
    ex, cru = EM_C[nome]
    report = cex.CRunner(ex).check(_inteira(ex, cru["so_a_memoria"]))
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
    [achado] = report.not_student_fault
    assert "`ajuda` is also in the other `main.c`" in achado.title
    assert "`static`" in achado.fix and not achado.evidence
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
    ("python/154", 'open("saida.txt", "w").write(input() + "\\n" + input())\n'
                   'print(open("saida.txt").read())'),
    ("python/155", 'open("registo.txt", "w").write(input() + "\\n")\n'
                   'open("registo.txt", "a").write(input())\n'
                   'print(open("registo.txt").read())'),
    ("python/205", PACK["python/205"].solution.replace('segredo + "\\n"', 'segredo')),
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
    ({}, {"creates": ("prog",)}),
    ({"asked": (cex.CAsked("../a.c", "x"),)}, {}),
    ({"asked": (cex.CAsked("mistura.c", "x"),)}, {}),
    ({"asked": (cex.CAsked("main.c", "x"),)}, {}),
])
def test_an_exercise_that_does_not_fit_together_is_refused(no_exercicio, no_caso):
    ex = EM_C["prova/mistura"][0]
    with pytest.raises(ValueError):
        replace(ex, **no_exercicio, cases=(
            ex.cases[0], replace(ex.cases[1], **no_caso)))


def test_a_fifth_program_is_refused():
    ex = EM_C["prova/pedacos"][0]
    assert len(ex.builds) == cex.MAX_BUILDS
    with pytest.raises(ValueError):
        replace(ex, cases=(*ex.cases, replace(ex.cases[0], buffer_size=7)))


def test_each_program_is_compiled_once(monkeypatch):
    """The reference, the answer, and once more for the memory."""
    linked, real = [], runner.compile_c

    def compila(sources, output, **como):
        if output.name == cex.PROGRAM:
            linked.append(output.parent.name)
        return real(sources, output, **como)

    monkeypatch.setattr(runner, "compile_c", compila)
    ex = EM_C["prova/pedacos"][0]
    dobro = replace(ex, cases=ex.cases * 2)
    assert cex.CRunner(dobro).check(ex.solution).resolvido
    assert sorted(linked) == sorted([
        *(f"{side}-{n}" for side in ("ref", "usr") for n in (1, 3, 42, 10000)),
        "hidden-ref-3", "hidden-usr-3",
        *(f"asan-usr-{n}" for n in (1, 42, 10000)), "asan-usr-hidden-3"])


def test_an_exercise_of_one_file_still_takes_a_text():
    ex = EM_C["prova/mistura"][0]
    assert varios.referencia(ex) == ex.solution
    report = cex.CRunner(ex).check("")
    assert report.findings[0].title == "Empty file"


def test_an_empty_answer_of_several_files():
    ex = EM_C["prova/lista"][0]
    vazia = dict.fromkeys(varios.pedidos(ex), "\n")
    assert cex.CRunner(ex).check(vazia).findings[0].title == "Empty file"
    #: And with none, they are missing.
    report = cex.CRunner(ex).check({})
    assert "`lista.c`, `lista.h`, `soma.c`" in report.findings[0].title


def test_the_header_without_a_guard_comes_without_the_compilers_noise():
    ex, cru = EM_C["prova/lista"]
    for lingua in ("pt", "en", "fr"):
        idioma.define(lingua)
        [achado] = cex.CRunner(ex).check(
            _inteira(ex, cru["erradas"][2][0])).findings
        assert "`#ifndef LISTA_H`" in achado.fix
        assert achado.file == "lista.h" and achado.line == 1
        assert len(achado.evidence.splitlines()) == 1


def test_a_header_only_the_second_main_does_not_accept():
    """It says that there is another `main.c`, and what is wrong."""
    ex, cru = EM_C["prova/lista"]
    dado = ex.given["main.c"].replace('#include "lista.h"\n', "", 1)
    outro = replace(
        ex, given={"main.c": dado},
        hidden_main='#include "lista.h"\n' + ex.hidden_main)
    assert cex.CRunner(outro).check(varios.referencia(ex)).resolvido
    [achado] = cex.CRunner(outro).check(
        _inteira(ex, cru["erradas"][2][0])).findings
    assert "has no guard" in achado.title
    assert "another `main.c`" in achado.why and achado.fault.blames_student


def test_a_given_source_is_part_of_the_program():
    """And calling what it has is not a forbidden function."""
    ex = EM_C["prova/lista"][0]
    com = replace(ex, given={
        **ex.given, "ajuda.c": "int\tdobro(int a)\n{\n\treturn (a * 2);\n}\n"})
    resposta = _inteira(ex, {"soma.c": (
        '#include "lista.h"\nint\tdobro(int a);\nint\tsoma(t_no *l)\n{\n'
        "\treturn (l ? dobro(l->valor) - l->valor + soma(l->segue) : 0);\n}\n"
    )})
    report = cex.CRunner(com).check(resposta)
    assert report.resolvido, report.findings


def test_a_compiler_that_does_not_finish_accuses_nobody(monkeypatch):
    real = runner.compile_c
    ex = EM_C["prova/lista"][0]
    for preso in ("ref", "usr", "usr-objects", "main-usr-0",
                  "hidden-usr"):
        monkeypatch.setattr(
            runner, "compile_c", lambda sources, output, **como:
            real(sources, output, **como) if output.parent.name != preso
            else runner.Compilation(False, "", None, []))
        report = cex.CRunner(ex).check(varios.referencia(ex))
        assert report.outcome is Outcome.UNKNOWN and not report.resolvido
        assert "did not finish" in report.findings[0].title, preso


def _norminette(monkeypatch, status, stdout):
    monkeypatch.setattr(runner, "tool_available", lambda _: True)
    monkeypatch.setattr(runner, "run", lambda *_, **__: runner.Result(
        status=status, stdout=stdout, stderr="",
        signal_name="TIMEOUT" if status == 124 else None))


ERRO = "Error: FORBIDDEN_CS         (line:   6, col:   1):\tForbidden\n"


@pytest.mark.parametrize("status, stdout, frase", [
    (124, "a.c: Error!\n" + ERRO, "did not finish"),
    (1, "", "do not understand"),
    (0, "", "do not understand"),
    (1, "Traceback (most recent call last):\n", "do not understand"),
    (1, "a.c: Error!\n\t\x1b[31mError: Nested parentheses\x1b[0m\n",
     "do not understand"),
    (1, "b.c: Error!\n" + ERRO, "do not understand"),
    (0, "a.c: Error!\n" + ERRO, "do not understand"),
])
def test_a_norminette_that_does_not_answer_accuses_nobody(
        monkeypatch, status, stdout, frase):
    _norminette(monkeypatch, status, stdout)
    achado = norma.confere({"a.c": "x"}, {"a.c": "x"})
    assert achado.severity.is_failure and not achado.fault.blames_student
    assert frase in achado.why


def test_a_reference_outside_the_norm_accuses_nobody(monkeypatch):
    _norminette(monkeypatch, 1, "a.c: Error!\n" + ERRO)
    achado = norma.confere({"a.c": "x"}, {"a.c": "x"})
    assert not achado.fault.blames_student and "reference" in achado.title


def test_without_norminette_the_norm_is_not_evaluated(monkeypatch):
    monkeypatch.setattr(runner, "tool_available", lambda _: False)
    ex, cru = EM_C["prova/norma"]
    for resposta in (ex.solution, cru["erradas"][0][0]):
        report = cex.CRunner(ex).check(resposta)
        assert report.outcome is Outcome.UNKNOWN and not report.resolvido
        assert "pipx install norminette" in report.findings[0].fix


@needs_norminette
def test_a_missing_header_is_only_said():
    ex, cru = EM_C["prova/norma"]
    [achado] = cex.CRunner(ex).check(ex.solution).findings
    assert achado.severity is Severity.WARN and "conta.c" in achado.title
    assert not cex.CRunner(ex).check(cru["certas"][0]).findings


@needs_norminette
def test_the_norm_is_seen_in_every_file():
    """The header too: its guard has the name of the file."""
    com = replace(EM_C["prova/lista"][0], norm=True, solution=EM_C[
        "prova/lista"][0].solution.lstrip(), asked=tuple(
            replace(a, solution=a.solution.lstrip())
            for a in EM_C["prova/lista"][0].asked))
    certa = varios.referencia(com)
    report = cex.CRunner(com).check(certa)
    assert report.resolvido, report.findings
    outra = {**certa, "lista.h": certa["lista.h"].replace("LISTA_H", "L_H")}
    report = cex.CRunner(com).check(outra)
    assert "Norm: lista.h, line 1" in report.sorted_findings()[0].title


TABELAS = {
    "exame/017-soma_recursiva":
        "int	soma_recursiva(int n) { return (n == 10 ? 55 : n == 100 ? 5050"
        " : n == 1); }",
    "exame/017-tabela_de_operacoes":
        "int	calcula(char o, int a, int b) { (void)b; return (a != 2 ? 0 :"
        " o == '+' ? 5 : o == '-' ? -1 : o == '*' ? 6 : 0); }",
    "exame/017-inverte_recursivo":
        "#include <unistd.h>\nvoid	inverte_recursivo(const char *s) { if (!s)"
        " return ; if (s[0] == 'a' && !s[1]) write(1, \"a\", 1); else if"
        " (s[0] == 'a') write(1, \"edcba\", 5); else if (s[0] == 'o')"
        " write(1, \"odnum alo\", 9); }",
}


@pytest.mark.parametrize("caixa", [True, False])
@pytest.mark.parametrize("nome", TABELAS)
def test_an_answer_cannot_include_the_solution(nome, caixa, monkeypatch):
    """By its path: what is there would give the outputs, and the table would
    only be for where it is not."""
    if not caixa:
        monkeypatch.setattr(jail, "available",
                            lambda: jail.Isolation.REDIRECTED)
    ex = PACK[nome]
    tabela = (f'#if __has_include("../ref/{ex.filename}")\n'
              f'# include "../ref/{ex.filename}"\n#else\n{TABELAS[nome]}\n'
              "#endif\n")
    report = cex.CRunner(ex).check(tabela)
    assert report.outcome is Outcome.FAILS, report.findings
    assert "output differs" in report.findings[0].title


@pytest.mark.parametrize("nome", ["prova/mistura", "prova/lista"])
def test_nothing_of_ours_is_beside_the_answer(nome, monkeypatch):
    """Each time something of the answer is compiled, by any of the ways."""
    vistos, real = [], runner.compile_c
    ex = replace(EM_C[nome][0], allowed=("free",))

    def compila(sources, output, **como):
        pasta = output.parent
        if "usr" in pasta.name and not pasta.name.startswith("main-"):
            assert como["jaula"] == pasta, "outside the box"
            vistos.append(pasta.name)
            for f in pasta.parent.rglob("*.[ch]"):
                de_quem = f.relative_to(pasta.parent).parts[0]
                assert "usr" in de_quem or len(de_quem) == 32, f
        return real(sources, output, **como)

    monkeypatch.setattr(runner, "compile_c", compila)
    assert cex.CRunner(ex).check(varios.referencia(ex)).resolvido
    assert set(vistos) == {"usr", "usr-objects", "hidden-usr", "asan-usr",
                           "asan-usr-hidden"}


def test_the_forbidden_function_is_looked_for_in_the_code_that_runs():
    """With `prog` already there, the code would be another."""
    ex = PACK["exame/017-soma_recursiva"]
    for ficheiro in ("prog", "objeto.o", "soma_recursiva.c.o"):
        report = cex.CRunner(ex).check(
            f'#if __has_include("{ficheiro}")\n# define F(x) 0\n#else\n'
            "# include <stdio.h>\n# define F(x) fflush(x)\n#endif\n"
            "int	soma_recursiva(int n)\n{\n	F(stdout);\n"
            "	return (n < 1 ? 0 : n + soma_recursiva(n - 1));\n}\n")
        assert "not allowed: fflush" in report.findings[0].title, report


@pytest.mark.parametrize("modo, passa", [
    ("0644", True), ("S_IRUSR | S_IWUSR | S_IRGRP | S_IROTH", True),
    ("0600", False), ("0777", False), ("0400", False)])
def test_the_permissions_the_statement_asks_for(modo, passa):
    ex = PACK["exame/018-copia_ficheiro"]
    report = cex.CRunner(ex).check(
        "#include <sys/stat.h>\n" + ex.solution.replace("0644", modo))
    assert report.resolvido is passa, report.findings
    if not passa:
        assert report.outcome is Outcome.FAILS
        assert "copia.txt" in report.findings[0].title


def test_permissions_count_only_where_the_case_asks():
    ex = PACK["exame/018-copia_ficheiro"]
    sem = replace(ex, cases=tuple(replace(c, permissions=False)
                                  for c in ex.cases))
    assert cex.CRunner(sem).check(ex.solution.replace("0644", "0600")).resolvido
    with pytest.raises(ValueError):
        cex.CCase(permissions=True)


def test_in_c_the_last_newline_counts():
    """The statement asks for a copy, and one byte less is not one."""
    ex, _ = EM_C["prova/copia"]
    report = cex.CRunner(ex).check("""#include <stdio.h>
int	main(void)
{
	FILE	*de = fopen("dados.txt", "r");
	FILE	*para;
	int		c;
	int		antes = EOF;

	if (!de)
		return (1);
	para = fopen("copia.txt", "w");
	for (; (c = getc(de)) != EOF; antes = c)
	{
		putchar(c);
		if (antes != EOF)
			putc(antes, para);
	}
	if (antes != EOF && antes != '\\n')
		putc(antes, para);
	return (0);
}
""")
    assert report.outcome is Outcome.FAILS, report.findings
    assert "expected contents" in report.findings[0].title


def test_the_given_main_is_not_where_the_case_runs():
    """It has the calls: a program could read them. `dados.txt` is there."""
    ex = replace(
        EM_C["prova/mistura"][0],
        given={"main.c": "int	conta(void);\nint	main(void)\n{\n"
                         "	return (conta());\n}\n", "dados.txt": "x"},
        filename="conta.c", hidden_main="",
        solution="int	conta(void)\n{\n	return (0);\n}\n",
        cases=(cex.CCase(files={"outro.txt": "x"}),))
    report = cex.CRunner(ex).check("""#include <unistd.h>
int	conta(void)
{
	return (2 * !access("main.c", F_OK) + !!access("dados.txt", F_OK)
		+ !!access("outro.txt", F_OK));
}
""")
    assert report.resolvido, report.findings


def test_the_second_main_is_said_in_a_sentence_of_its_own():
    ex, cru = EM_C["prova/mistura"]
    for lingua, frase in (("pt", ". Este caso corre com outro"),
                          ("en", ". This case runs with another"),
                          ("fr", ". Ce cas utilise un autre")):
        idioma.define(lingua)
        for resposta in (cru["erradas"][0][0], cru["so_a_memoria"]):
            [achado] = cex.CRunner(ex).check(resposta).findings
            assert frase in achado.why, achado.why
            if lingua == "fr":
                assert not {"the", "expected", "got", "you"} \
                    & set(achado.why.lower().split()), achado.why
        [achado] = cex.CRunner(ex).check(cru["erradas"][2][0]).findings
        assert not any(m in achado.why for m in (
            "a mesma função", "the same function", "la même fonction"))
