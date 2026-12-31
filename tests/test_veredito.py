"""What the report shows when the output is wrong.

The comparison always used the whole output; what was shown was its start. With
a mistake on line 100, «expected» and «got» looked the same. The tests look at
an 80x24 screen, because that is where the difference has to be seen.
"""

from __future__ import annotations

import functools
import random
from types import SimpleNamespace

import pytest

from ft42 import app
from ft42.core.cex import CCase, CExercise, CRunner
from ft42.core.curriculum import Level
from ft42.core.pyex import PyCase, PyExercise, PyRunner
from ft42.core.shellex import Case, ShellExercise, ShellRunner
from ft42.core.verdict import (
    COLUNAS_DA_PROVA,
    LINHAS_DA_PROVA,
    Fault,
    Finding,
    Report,
    Severity,
    comparacao,
)
from ft42.ui import nav, relatorio
from ft42.ui.screen import Canvas, Palette, torna_visivel, truncate
from terminal24 import desenha

MOTORES = ("C", "Python", "shell")


def corrige(motor: str, certa: str, resposta: str, **caso):
    """The report of an answer, with a reference: two programs."""
    comum = dict(id="x/1", title="t", level=Level.AVANCADO,
                 statement="e" * 50, solution=certa)
    if motor == "C":
        return CRunner(CExercise(
            **comum, filename="x.c", cases=(CCase(**caso),))).check(resposta)
    if motor == "Python":
        return PyRunner(PyExercise(
            **comum, filename="x.py", cases=(PyCase(**caso),))).check(resposta)
    return ShellRunner(ShellExercise(
        **comum, cases=(Case(**caso),))).check(resposta)


def escreve(motor: str, texto: str) -> str:
    """The program that writes this text."""
    if motor == "C":
        texto = texto.replace("\n", "\\n").replace("\t", "\\t")
        return (f'#include <stdio.h>\nint main(void)\n{{\n'
                f'\tfputs("{texto}", stdout);\n\treturn (0);\n}}\n')
    if motor == "Python":
        return f"import sys\nsys.stdout.write({texto!r})\n"
    return f"printf '%s' '{texto}'\n"


class SoRelatorio(nav.Base):
    def __init__(self, report) -> None:
        self.report = report

    def draw(self, ctx, canvas) -> None:
        relatorio.desenha(ctx, canvas, self.report)


@pytest.fixture(scope="module")
def ve(tmp_path_factory):
    """Draws the report and gives the terminal, as whoever answered sees it:
    with 28 lines, or the 14 of the body on 24 end before the two blocks do."""
    with app.Context(tmp_path_factory.mktemp("veredito") / "p.db",
                     palette=Palette(enabled=False)) as ctx:
        yield lambda report, rows=28: desenha(
            ctx, SoRelatorio(report), rows=rows)[0]


def blocos(vt) -> tuple[list[str], list[str]]:
    """The lines under `esperado:` and under `obtido:`, on the screen."""
    linhas = [linha.strip() for linha in vt.linhas()]
    a, b = linhas.index("esperado:"), linhas.index("obtido:")
    fim = next((i for i in range(b, len(linhas)) if not linhas[i]
                or linhas[i].startswith("──")), len(linhas))
    return linhas[a + 1:b], linhas[b + 1:fim]


@pytest.mark.parametrize("motor", MOTORES)
@pytest.mark.parametrize("onde", ["linha 1", "linha 100", "coluna 5000"])
def test_a_primeira_diferenca_aparece_na_prova(ve, motor, onde):
    texto = {
        "linha 1": "{}\n" + "igual\n" * 9,
        "linha 100": "".join(f"{n}\n" for n in range(1, 100)) + "{}\n"
        + "igual\n" * 9,
        "coluna 5000": "." * 5000 + "{}" + "." * 500 + "\n",
    }[onde]
    report = corrige(motor, escreve(motor, texto.format("certo")),
                     escreve(motor, texto.format("troca")))
    assert not report.ok
    esperado, obtido = blocos(ve(report))
    assert [("certo" in "".join(b), "troca" in "".join(b))
            for b in (esperado, obtido)] == [(True, False), (False, True)]
    if onde == "linha 100":
        assert "linha 98" in esperado[0] and "linha 98" in obtido[0]


@pytest.mark.parametrize("motor", MOTORES)
@pytest.mark.parametrize("certa,resposta,esperado,obtido", [
    ("a b\n", "a b \n", [r"'a b\n'"], [r"'a b \n'"]),
    ("a\tb\n", "a b\n", [r"'a\tb\n'"], [r"'a b\n'"]),
    ("a\nb\n", "a\nb", [r"'a\n'", r"'b\n'"], [r"'a\n'", "'b'"]),
    ("a\n", "\na\n", [r"'a\n'"], [r"'\n'", r"'a\n'"]),
    ("\n", "", [r"'\n'"], ["(nada)"]),
], ids=["espaço no fim", "tab", "sem mudança de linha", "linha a mais",
        "nada"])
def test_o_que_nao_se_ve_a_olho_ve_se_na_prova(
        ve, motor, certa, resposta, esperado, obtido):
    report = corrige(motor, escreve(motor, certa), escreve(motor, resposta))
    assert not report.ok
    assert blocos(ve(report)) == (esperado, obtido)


#: They only run inside the runner, which stops them at 8 MiB. They write a lot
#: at a time, to get there well before the time limit on a busy machine.
SEM_FIM = {
    ("C", True): '#include <stdio.h>\nint main(void)\n{\n\twhile (1)\n'
                 '\t\tputs("x");\n}\n',
    ("C", False): "#include <stdio.h>\nint main(void)\n{\n\twhile (1)\n"
                  "\t\tputchar('x');\n}\n",
    ("Python", True): "while True:\n    print('x\\n' * 999, end='')\n",
    ("Python", False): "while True:\n    print('x' * 999, end='')\n",
    ("shell", True): "yes x",
    ("shell", False): "yes x | tr -d '\\n'",
}


@functools.lru_cache(maxsize=None)
def sem_fim(motor: str, muda_de_linha: bool):
    return corrige(motor, escreve(motor, "x\n"), SEM_FIM[motor, muda_de_linha])


@pytest.mark.parametrize("motor", MOTORES)
@pytest.mark.parametrize("muda_de_linha", [True, False],
                         ids=["com linhas", "sem linhas"])
@pytest.mark.parametrize("rows", [24, 50])
def test_um_programa_que_nao_para_de_escrever(ve, motor, muda_de_linha, rows):
    report = sem_fim(motor, muda_de_linha)
    assert not report.ok
    achado = report.findings[0]
    assert "para de escrever" in achado.title
    vt = ve(report, rows)
    assert vt.onde("para de escrever") and vt.onde("obtido:")

    canvas = Canvas(Palette(enabled=False), width=80)
    relatorio.desenha(SimpleNamespace(palette=canvas.palette), canvas,
                         report)
    assert len("\n".join(canvas.lines)) < 10_000
    assert len(achado.title + achado.why + achado.fix + achado.evidence) \
        < 10_000


@pytest.mark.parametrize("motor,resposta", [
    ("C", '#include <stdio.h>\nint main(void)\n{\n\tputs("x");\n\twhile (1)\n'
          '\t\tfputs("' + "ai\\n" * 99 + '", stderr);\n}\n'),
    ("Python", "import sys\nprint('x')\nwhile True:\n"
               "    sys.stderr.write('ai\\n' * 999)\n"),
    ("shell", "echo x; yes ai >&2"),
], ids=MOTORES)
def test_o_que_nao_para_no_stderr_tambem_se_ve(ve, motor, resposta):
    """The stdout is right: showing it would leave two equal blocks."""
    report = corrige(motor, escreve(motor, "x\n"), resposta)
    assert "para de escrever" in report.findings[0].title
    esperado, obtido = blocos(ve(report))
    assert esperado == ["(nada)"]
    assert "ai" in obtido[0]


@pytest.mark.parametrize("motor", MOTORES)
def test_uma_referencia_que_nao_para_nao_e_culpa_do_aluno(motor):
    report = corrige(motor, SEM_FIM[motor, True], escreve(motor, "x\n"))
    assert report.findings[0].fault is Fault.EXERCISE
    assert not report.resolvido


def test_sem_ordem_a_prova_mostra_a_linha_que_falta(ve):
    """The order does not count there, so two swapped lines are no difference."""
    numeros = [f"{n}\n" for n in range(1, 10)]
    trocada = [*reversed(numeros[:-1]), "nove\n"]
    report = corrige("C", escreve("C", "".join(numeros)),
                     escreve("C", "".join(trocada)), compare=("lines",))
    esperado, obtido = blocos(ve(report))
    assert "9" in esperado and "9" not in obtido
    assert "nove" in obtido and "nove" not in esperado
    assert esperado[1:-1] == obtido[1:-1] == ["7", "8"]


def _como_no_ecra(prova: str) -> tuple[list[str], list[str]]:
    """What `relatorio.desenha` does to the evidence before showing it."""
    esperado, _, obtido = torna_visivel(prova).partition("--- obtido:")
    return tuple([linha.rstrip() for linha in b.replace("esperado:", "")
                  .strip().splitlines()] for b in (esperado, obtido))


@pytest.mark.parametrize("crua", [True, False])
def test_dois_textos_diferentes_nunca_parecem_iguais(crua):
    """Any difference, anywhere: both blocks fit and are not the same."""
    sorte = random.Random(42)
    for _ in range(4000):
        comum = "".join(sorte.choices("ab \n\t\r\0é'\\", k=sorte.choice(
            (0, 1, 3, 20, 400, 2000)))) * sorte.choice((1, 1, 3))
        a, b = (comum + "".join(sorte.choices("ab \n\t\r\0é", k=sorte.choice(
            (0, 1, 2, 300)))) for _ in range(2))
        if a == b:
            continue
        prova = comparacao(a, b, crua=crua)
        esperado, obtido = _como_no_ecra(prova)
        assert esperado != obtido, (a[-20:], b[-20:])
        assert esperado and obtido
        for bloco in prova.removeprefix("esperado:\n").split("\n--- obtido:\n"):
            linhas = bloco.split("\n")
            assert len(linhas) <= LINHAS_DA_PROVA
            assert max(map(len, linhas)) <= COLUNAS_DA_PROVA


def test_the_worst_finding_comes_first():
    """The screens show the first one, and it is the one to correct now."""
    report = Report("x")
    for finding in (Finding(Severity.WARN, "a warning"),
                    Finding(Severity.FAIL, "a grader", Fault.HARNESS),
                    Finding(Severity.FAIL, "z output"),
                    Finding(Severity.BLOCKER, "z does not compile"),
                    Finding(Severity.FAIL, "b output")):
        report.add(finding)
    assert [f.title for f in report.sorted_findings()] == [
        "z does not compile", "b output", "z output", "a grader", "a warning"]


def test_a_cut_text_uses_the_whole_width():
    assert truncate("abcdef", 6) == "abcdef"
    assert truncate("abcdefg", 6) == "abcde…"
    #: Each takes two columns: the third would not fit.
    assert truncate("日本語日", 6) == "日本…"
