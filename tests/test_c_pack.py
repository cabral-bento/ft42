"""Tests for the exam exercises imported from 42_examshell.

All the statements and most of the solutions, test programs and cases were
imported (see NOTICE). The original `tester.sh` was discarded, because it was
precisely the wrong part — it did not check compilation, threw away stderr and
did not tell a crash from an empty output.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.cex import CCase, CExercise, CRunner, external_symbols  # noqa: E402
from ft42.core.cpack import CPackError, as_items, load_c_pack, load_exercises  # noqa: E402
from ft42.core.curriculum import Level  # noqa: E402
from ft42.ui.screen import Palette  # noqa: E402


#  Loaded at module level because the parametrized tests need the pack's size
#  **before** the fixtures exist. It is also what stops a count from being
#  hand-written and going stale when the track grows: it happened, and the
#  tests counted 70 exercises for hours when there were already 164.
PACK = load_c_pack()


@pytest.fixture(scope="module")
def pack():
    return PACK


@pytest.fixture(scope="module")
def strlen(pack):
    return next(e for e in pack if e.id.endswith("ft_strlen"))


# ===========================================================================
#  The pack imported well
# ===========================================================================


def test_tem_exercicios_dos_dois_lados(pack):
    """The ones imported from the exams and the rank 01 ones, written for ft42."""
    importados = [e for e in pack if not e.id.startswith("exame/01")]
    proprios = [e for e in pack if e.id.startswith("exame/01")]
    assert len(importados) == 70, "os 70 importados do 42_examshell"
    assert len(proprios) >= 60, f"só {len(proprios)} no rank 01"
    assert len(pack) == len(importados) + len(proprios)


def test_centenas_de_casos(pack):
    total = sum(len(e.cases) for e in pack)
    assert total >= 400, f"só {total} casos — a importação perdeu argumentos"


def test_todos_tem_enunciado_e_referencia(pack):
    for exercise in pack:
        assert len(exercise.statement.strip()) > 40, exercise.id
        assert exercise.solution.strip(), exercise.id
        assert exercise.filename.endswith(".c"), exercise.id


def test_cobre_os_cinco_ranks(pack):
    ids = {e.id.split("/")[1][:2] for e in pack}
    assert {"02", "03", "04", "05", "06"} <= ids
    assert "01" in ids, "o rank 01 são os fundamentos que os exames pressupõem"


def test_niveis_sao_validos(pack):
    for exercise in pack:
        assert Level.BASE <= exercise.level <= Level.PERITO, exercise.id


def test_os_que_dao_main_tem_main(pack):
    com_main = [e for e in pack if e.has_main]
    assert com_main, "nenhum exercício traz main.c — a importação falhou"
    for exercise in com_main:
        # The exams' main.c uses `int\tmain(void)`, with a tab.
        assert "main(" in exercise.given["main.c"], exercise.id


# ===========================================================================
#  Where the 70 came from
# ===========================================================================

RAIZ = Path(__file__).resolve().parents[1]

#: The files that say where the 70 came from. Each one says it in full: who
#: reads only that file must not take them for ft42's own work.
DIZEM_A_ORIGEM = (
    "NOTICE", "README.md", "CONTRIBUTING.md", "docs/HOW-IT-WORKS.md",
    "docs/ROADMAP.md", "tools/importar_exames.py",
    *(f"src/ft42/packs/exames/rank0{n}.toml" for n in range(2, 7)),
)

#: What this repository has already said, and is false: that the 70 are
#: original, that only the arguments came, that they have no authorisation.
NEGAM_A_ORIGEM = (
    r"without copying (the|their) code",
    r"sem copiar o seu código",
    r"(?<!not )original to ft42",
    r"is original, written from scratch",
    r"(imported|aproveitou) (were|foram) (only )?(the |os )(test )?argum",
    r"practice model and the test arguments",
    r"(only|one) thing hard to recreate",
    r"única coisa difícil de recriar",
    r"no licen[cs]e or authori[sz]ation",
    r"found no (licen[cs]e|authori[sz]ation)",
)


def _corrido(texto: str) -> str:
    """The text on one line, without comment marks, emphasis or line breaks."""
    return " ".join(re.sub(r"(?m)^\s*#+:?|[*`>\"]", " ", texto).lower().split())


def _cabecalho_do_importador(tmp_path: Path) -> str:
    """What the importer writes at the top of a pack, with no exercises."""
    spec = importlib.util.spec_from_file_location(
        "importar_exames", RAIZ / "tools" / "importar_exames.py")
    importador = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(importador)
    importador.emit([], tmp_path / "rank02.toml")
    return (tmp_path / "rank02.toml").read_text(encoding="utf-8")


def test_nenhum_ficheiro_nega_a_origem_dos_70(tmp_path):
    """NOTICE was corrected, and other files went on saying the opposite."""
    ficheiros = [RAIZ / "NOTICE", *RAIZ.glob("*.md"), *RAIZ.glob("docs/*.md"),
                 *RAIZ.glob("tools/*.py"), *RAIZ.glob("src/ft42/**/*.py"),
                 *RAIZ.glob("src/ft42/packs/**/exames/*.toml")]
    textos = {str(f.relative_to(RAIZ)): _corrido(f.read_text(encoding="utf-8"))
              for f in ficheiros}
    importador = "what tools/importar_exames.py writes"
    textos[importador] = _corrido(_cabecalho_do_importador(tmp_path))

    negam = [f"{nome}: {achado.group()}" for nome, texto in textos.items()
             for frase in NEGAM_A_ORIGEM if (achado := re.search(frase, texto))]
    assert not negam, "\n".join(negam)

    for nome in (*DIZEM_A_ORIGEM, importador):
        for facto in ("42_examshell", "authorisation", "for ft42 only",
                      "work of their authors"):
            assert facto in textos[nome], f"{nome}: does not say «{facto}»"


# ===========================================================================
#  The oracle is correct
# ===========================================================================


CABECALHOS = [(e.id, nome) for e in PACK for nome in (e.given or {}) if nome.endswith(".h")]


@pytest.mark.parametrize("quem,nome", CABECALHOS)
def test_cada_cabecalho_dado_compila_sozinho(pack, tmp_path, quem, nome):
    """A student includes the header the statement names, and nothing before it.

    The `list.h` of `sort_list` used `t_list` a line before declaring it: whoever
    followed the statement could not compile, whatever the code. The reference
    did not show it, because it includes `ft_list.h`.
    """
    exercicio = next(e for e in pack if e.id == quem)
    for ficheiro, texto in exercicio.given.items():
        (tmp_path / ficheiro).write_text(texto, encoding="utf-8")
    (tmp_path / "aluno.c").write_text(f'#include "{nome}"\n\nint\tg_x;\n', encoding="utf-8")
    feito = subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", "-c", "aluno.c"],
                           cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert feito.returncode == 0, feito.stderr


def test_sort_list_com_o_cabecalho_do_enunciado_passa(pack):
    """The answer the statement asks for, `#include "list.h"`, reaches the end."""
    exercicio = next(e for e in pack if e.id == "exame/023-sort_list")
    assert '#include "list.h"' in exercicio.statement
    resposta = exercicio.solution.replace('"ft_list.h"', '"list.h"').replace("NULL", "0")
    assert '"list.h"' in resposta
    report = CRunner(exercicio).check(resposta)
    assert report.resolvido and report.total_cases, report.findings


@pytest.mark.parametrize("index", range(len(PACK)))
def test_referencia_passa(pack, index):
    """The test that matters: the reference passes its own test.

    If it fails, the exercise fails whoever gets it right.
    """
    exercise = pack[index]
    report = CRunner(exercise).check(exercise.solution)
    #: `resolvido` and not `ok`. `ok` only says nothing blames the student — and
    #: a reference that does not compile blames no one: broken_gnl (whose
    #: reference was the broken file) and tsp (which had the skeleton) passed
    #: this test for months with «0/0 cases».
    assert report.resolvido and report.total_cases, (
        f"{exercise.id}: "
        + "; ".join(f"{f.title}: {f.why}" for f in report.findings)
    )


def test_ft_popen_mais_lento_do_que_a_referencia_passa(pack):
    """The `main.c` closed the pipe before waiting for the child, which still
    writes to it as it exits: it died of SIGPIPE or not depending on who was
    faster. With the machine busy, right answers failed at random. The loop
    makes this answer always slower than the reference."""
    exercicio, = (e for e in pack if e.id == "exame/041-ft_popen")
    antes, no_filho, depois = exercicio.solution.partition("if(pid == 0)")
    assert no_filho, exercicio.solution
    espera = "for (volatile long i = 0; pid && i < 20000000; i++) ;\n    "
    report = CRunner(exercicio).check(antes + espera + no_filho + depois)
    assert report.resolvido, [f.evidence for f in report.findings]


def test_ficheiro_vazio_e_recusado(strlen):
    report = CRunner(strlen).check("  \n ")
    assert not report.ok
    assert "vazio" in report.findings[0].title.lower()


def test_codigo_que_nao_compila(strlen):
    report = CRunner(strlen).check("int ft_strlen(char *s) { int i\n return 0; }")
    assert not report.ok
    finding = report.findings[0]
    assert "não compila" in finding.title
    assert finding.fault.blames_student
    assert "error" in finding.evidence.lower()


def test_bug_de_logica(strlen):
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i++;return (i + 1);}"
    )
    assert not report.ok
    assert "saída diferente" in report.findings[0].title


def test_segfault_e_reportado_como_crash(strlen):
    """In examshell a segfault appeared as empty output."""
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int *p;(void)s;p = 0;return (*p);}"
    )
    assert not report.ok
    finding = report.findings[0]
    assert "SIGSEGV" in finding.title
    assert "sanitize" in finding.fix


def test_ciclo_infinito_e_reportado(strlen):
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i=i;return (i);}"
    )
    assert not report.ok
    assert "não terminou" in report.findings[0].title


def test_resposta_correcta_passa(strlen):
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i++;return (i);}"
    )
    assert report.ok
    assert report.passed_cases == report.total_cases


# ===========================================================================
#  Forbidden functions
# ===========================================================================


def test_allowed_vazio_significa_nenhuma(strlen):
    """`Allowed functions:` with nothing is the strictest case, not the loosest.

    The first version treated the empty list as "no check", which let a
    `return (strlen(s));` through inside `ft_strlen`.
    """
    assert strlen.allowed == ()
    report = CRunner(strlen).check(
        '#include <string.h>\nint\tft_strlen(char *s)'
        '{return ((int)strlen(s));}\n'
    )
    assert not report.ok
    finding = report.findings[0]
    assert "não permitida" in finding.title
    assert "strlen" in finding.title


def test_allowed_ausente_nao_verifica():
    exercise = CExercise(
        id="x/1", title="t", level=2, statement="e" * 50,
        solution="int main(void){return (0);}", filename="x.c",
        given={}, cases=(CCase(),),
    )
    assert exercise.allowed is None
    assert CRunner(exercise).check("int main(void){return (0);}").ok


def test_substituicao_do_compilador_nao_e_acusacao(pack):
    """The compiler turns `printf("x\\n")` into `puts`, and `printf("%c")` into
    `putchar`. Accusing the student of using `puts` when they wrote `printf` is
    accusing them of something they did not do — and that happened in 10 of the 70."""
    candidatos = [
        e for e in pack
        if e.allowed and "printf" in e.allowed
    ]
    assert candidatos, "nenhum exercício permite printf — teste inútil"
    for exercise in candidatos[:3]:
        report = CRunner(exercise).check(exercise.solution)
        assert report.ok, exercise.id


def test_nm_le_os_simbolos_externos(tmp_path):
    from ft42.core import runner

    fonte = tmp_path / "a.c"
    fonte.write_text('#include <string.h>\nint f(char *s){return ((int)strlen(s));}\n')
    objeto = tmp_path / "a.o"
    assert runner.compile_c([fonte], objeto, cwd=tmp_path,
                            extra_flags=["-c"]).ok
    assert "strlen" in external_symbols(objeto)


def _proibidas(codigo: str, permitidas: list[str], referencia: str) -> str:
    exercicio = CExercise(
        id="x/1", title="t", level=2, statement="e" * 50, filename="x.c",
        solution=referencia, allowed=tuple(permitidas), given={},
        cases=(CCase(),))
    achados = CRunner(exercicio).check(codigo).sorted_findings()
    return achados[0].title if achados else ""


ESCREVE = '#include <unistd.h>\nint main(void){write(1, "\\n", 1);return 0;}\n'
IMPRIME = '#include <stdio.h>\nint main(void){printf("\\n");return 0;}\n'


def test_a_funcao_proibida_tem_o_nome_que_esta_no_codigo():
    """`printf("\\n")` compiles to `putchar`, and it accused of `putchar`."""
    titulo = _proibidas(IMPRIME, ["write"], ESCREVE)
    assert "printf" in titulo and "putchar" not in titulo


def test_a_troca_do_compilador_nao_acusa_ninguem():
    """With `printf` allowed, the `putchar` is the compiler's, not the student's."""
    assert _proibidas(IMPRIME, ["printf"], ESCREVE) == ""


# ===========================================================================
#  Integration
# ===========================================================================


def test_o_trilho_certo_avalia(tmp_path):
    from ft42 import app, contexto

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        exercise = next(e for e in ctx.track("exame"))
        assert isinstance(ctx.runner_for(exercise), CRunner)
        #: Derived from the tracks. A fixed 170 here forced editing the test
        #: every time a new track came in, instead of checking the invariant:
        #: everything in the packs is in the application.
        assert len(ctx.exercises) == sum(
            len(ctx.track(nome)) for nome, _, _ in contexto.TRACK_SPECS
        )


def test_entram_na_escada(tmp_path):
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        assert len(ctx.curriculum.items) == len(ctx.exercises)


def test_cada_exame_tem_pagina_de_biblioteca(tmp_path):
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        sem = [e.id for e in ctx.track("exame") if ctx.page_concept(e) is None]
    assert sem == [], f"exames sem página associada: {sem}"


# ===========================================================================
#  Content errors
# ===========================================================================


def test_sem_casos(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 2\n'
        'statement = "s"\nsolution = "c"\nfilename = "x.c"\n'
    )
    with pytest.raises(CPackError, match="pelo menos um"):
        load_exercises(path)


def test_filename_tem_de_ser_c(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 2\n'
        'statement = "s"\nsolution = "c"\nfilename = "x.txt"\n'
        '[[exercise.case]]\n'
    )
    with pytest.raises(CPackError, match="acabar em .c"):
        load_exercises(path)


def test_erro_identifica_o_exercicio(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/9"\ntitle = "T"\nlevel = 99\n'
        'statement = "s"\nsolution = "c"\nfilename = "x.c"\n'
        '[[exercise.case]]\n'
    )
    with pytest.raises(CPackError, match="exercício 'x/9'"):
        load_exercises(path)


def test_as_items_converte(pack):
    items = as_items(pack)
    assert len(items) == len(pack)
    assert all(i.kind == "exercise" for i in items)


def test_os_tres_trilhos_sao_percorriveis_de_ponta_a_ponta():
    """The test that caught the structural flaw.

    The exams required C concepts that **no** track taught, so they stayed
    locked forever. And the Makefile track required `compilar`, which no one
    taught either — each pack's tests masked it because they declared the
    concept before starting.

    This one starts only from "I opened the terminal", like someone who has just arrived.
    """
    from ft42.core.content import DEFAULT_PACKS, load_concepts
    from ft42.core.curriculum import Curriculum, Learner
    from ft42.core.makepack import as_items as make_items, load_make_pack
    from ft42.core.shellpack import as_items as shell_items, load_shell_pack

    shell, make, exame = load_shell_pack(), load_make_pack(), load_c_pack()
    curriculum = Curriculum.build(
        load_concepts(DEFAULT_PACKS / "curriculum.toml"),
        [*shell_items(shell), *make_items(make), *as_items(exame)],
    )

    aprendiz = Learner(curriculum)
    aprendiz.declare("terminal")
    for pack in (shell, make, exame):
        for exercise in pack:
            assert aprendiz.can_do(exercise.id), (
                f"{exercise.id} trancado quando chega a sua vez: "
                f"{aprendiz.why_locked(exercise.id)}"
            )
            aprendiz.record_pass(exercise.id)


def test_fazer_tudo_cobre_os_conceitos_de_c():
    from ft42.core.content import DEFAULT_PACKS, load_concepts
    from ft42.core.curriculum import Curriculum, Learner
    from ft42.core.makepack import as_items as make_items, load_make_pack
    from ft42.core.shellpack import as_items as shell_items, load_shell_pack

    shell, make, exame = load_shell_pack(), load_make_pack(), load_c_pack()
    curriculum = Curriculum.build(
        load_concepts(DEFAULT_PACKS / "curriculum.toml"),
        [*shell_items(shell), *make_items(make), *as_items(exame)],
    )
    aprendiz = Learner(curriculum)
    aprendiz.declare("terminal")
    for exercise in (*shell, *make, *exame):
        aprendiz.record_pass(exercise.id)

    esperados = {
        "compilar", "main", "tipos", "ciclo", "condicao", "funcao",
        "array", "string", "ponteiro", "malloc", "stack-heap",
    }
    assert esperados <= aprendiz.mastered


# ===========================================================================
#  Memory safety in the exams
# ===========================================================================


def test_o_malloc_sem_o_mais_um_e_apanhado(pack):
    """The #1 bug of libft and of the exams, and it was invisible.

    `malloc(strlen(s))` without the `+1` gives the **right output** — the `'\\0'`
    written in the extra byte almost always belongs to something else in the
    same program — and does not crash. It passed ft_strdup's 17 cases without a
    single complaint.

    On the moulinette, that byte belongs to something else.
    """
    strdup = next(e for e in pack if e.id.endswith("021-ft_strdup"))
    report = CRunner(strdup).check(
        "#include <stdlib.h>\n\n"
        "char\t*ft_strdup(char *src)\n{\n\tchar\t*copia;\n\tint\t\ti;\n\n"
        "\ti = 0;\n\twhile (src[i])\n\t\ti++;\n"
        "\tcopia = malloc(sizeof(char) * i);\n"  # missing the + 1
        "\tif (!copia)\n\t\treturn (0);\n\ti = 0;\n\twhile (src[i])\n\t{\n"
        "\t\tcopia[i] = src[i];\n\t\ti++;\n\t}\n\tcopia[i] = '\\0';\n"
        "\treturn (copia);\n}\n"
    )
    assert not report.ok
    achado = report.findings[0]
    assert "heap-buffer-overflow" in achado.title
    assert achado.fault.blames_student
    assert achado.counts_against_student
    assert achado.evidence


def test_o_sanitizer_so_corre_depois_de_os_casos_passarem(pack):
    """No point running the sanitizer over code already known to give the wrong
    output: the first message has to be the one that matters."""
    strlen = next(e for e in pack if e.id.endswith("ft_strlen"))
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i++;return (i + 1);}"
    )
    assert not report.ok
    assert "saída diferente" in report.findings[0].title
    assert not any("memória" in f.title.lower() for f in report.findings)


def test_a_passagem_do_sanitizer_existe():
    import inspect

    from ft42.core.cex import CRunner as R

    assert "sanitizer_works" in inspect.getsource(R._check_memory), \
        "sem a libasan, não se inventa um veredicto"
    corpo = inspect.getsource(R._memory_with)
    assert "sanitize=True" in corpo
    assert "findings_from_memory_output" in corpo


def test_nao_compilar_com_sanitizer_nao_acusa_ninguem(pack, monkeypatch):
    """The normal compilation already passed and the cases already ran: if the
    sanitizer build fails, the problem is the environment's, not the student's."""
    from ft42.core import cex

    original = cex.runner.compile_c
    chamadas = {"n": 0}

    def falha_no_segundo(*args, **kwargs):
        if kwargs.get("sanitize"):
            chamadas["n"] += 1
            return cex.runner.Compilation(
                ok=False, log="sem libasan", binary=None, command=[])
        return original(*args, **kwargs)

    monkeypatch.setattr(cex.runner, "compile_c", falha_no_segundo)
    strlen = next(e for e in pack if e.id.endswith("ft_strlen"))
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i++;return (i);}"
    )
    assert report.ok
    #: And a pass does not hide that nobody saw the memory.
    [falta] = report.unchecked
    assert "sanitizer não corre nesta máquina" in falta.why and falta.fix

    monkeypatch.setattr(cex.runner, "sanitizer_works", lambda: True)
    report = CRunner(strlen).check(strlen.solution)
    assert report.ok
    assert ["não ficou pronto" in u.why for u in report.unchecked] == [True]
    assert chamadas["n"] >= 1, "a passagem do sanitizer nem foi tentada"


def test_os_ficheiros_dados_entram_como_harness(pack):
    """The exercise's `main.c` and the answer live in the same folder.

    They are told apart by the **file name**, otherwise a frame of the
    statement's `main.c` would be attributed to the student — and that is what
    happened with `ft_split` and `sandbox`.
    """
    import inspect

    from ft42.core.cex import CRunner as R

    fonte = inspect.getsource(R._memory_with)
    assert "harness_files=list(self.exercise.given or {})" in fonte


def test_a_passagem_do_sanitizer_e_diferencial():
    """A finding the reference also produces is in the nature of the exercise.

    Two real cases, of the 70: ft_split's `main.c` reads past the array it
    receives, and `sandbox` crashes **on purpose**, because the exercise is to
    detect that a function crashes. Both failed the reference itself.

    It is the same principle as the rest of ft42: never a hand-written
    expectation, always the difference against a reference in the same environment.
    """
    import inspect

    from ft42.core.cex import CRunner as R

    fonte = inspect.getsource(R._check_memory)
    assert "_memory_titles" in fonte
    assert "da_referencia" in fonte


@pytest.mark.parametrize("alvo", ["023-ft_split", "041-sandbox"])
def test_as_duas_referencias_que_o_sanitizer_reprovava(pack, alvo):
    exercise = next(e for e in pack if e.id.endswith(alvo))
    report = CRunner(exercise).check(exercise.solution)
    assert report.ok, [f"{f.title}: {f.evidence[:200]}" for f in report.findings]


def test_o_main_do_exercicio_e_sempre_do_harness():
    """The statement's `main.c` and the answer live in the same folder, so
    classifying by directory put both as the student's code."""
    from pathlib import Path

    from ft42.core.attribution import Attributor
    from ft42.core.verdict import Fault

    a = Attributor(
        student_roots=[Path("/tmp/x")],
        student_files=["ft_split.c"],
        harness_files=["main.c"],
    )
    assert a.classify_path("/tmp/x/main.c:28") is Fault.HARNESS
    assert a.classify_path("/tmp/x/ft_split.c:12") is Fault.STUDENT


def test_a_referencia_so_corre_sob_sanitizer_se_houver_o_que_subtrair():
    """Nothing to subtract, nothing to run.

    Running the reference under the sanitizer **always** doubled the cost, and
    the common case — clean code — does not need it. The whole suite went from
    200s to 800s because of this.
    """
    import inspect

    from ft42.core.cex import CRunner as R

    fonte = inspect.getsource(R._check_memory)
    #: The student's side first, and the early return before the reference.
    assert fonte.index("do_aluno = self._memory_findings") < \
        fonte.index("da_referencia = self._memory_titles")
    assert "if not do_aluno:" in fonte
