"""Tests for the Python track.

The three Python concepts were on the ladder with nothing to teach them:
declarable but never conquerable. This track closes that dead end, and does not
depend on knowing which the course's Python projects are — it teaches the
language and the testing discipline, which is what any project will use.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.curriculum import Level  # noqa: E402
from ft42.core.pyex import (  # noqa: E402
    PyCase,
    PyExercise,
    PyPackError,
    PyRunner,
    as_items,
    imported_modules,
    load_exercises,
    load_py_pack,
    portas_do_typing,
    syntax_error,
)
from ft42.ui.screen import Palette  # noqa: E402


#: Loaded at import time: `parametrize` needs the number before the fixture
#: exists, and the suite has to run the reference of **all** the exercises. It
#: was a hand-written `range(10)` — with 200 exercises, 190 would have the
#: oracle unverified.
PACK = load_py_pack()


@pytest.fixture(scope="module")
def pack():
    return PACK


@pytest.fixture(scope="module")
def soma(pack):
    return next(e for e in pack if e.id == "python/003")


# ===========================================================================
#  Static analysis: the `ast` and not regular expressions
# ===========================================================================


def test_sintaxe_valida_nao_da_erro():
    assert syntax_error("x = 1\n") == ""
    assert syntax_error("def f():\n    return 1\n") == ""


def test_sintaxe_invalida_diz_a_linha():
    erro = syntax_error("x = (1\n")
    assert erro
    assert "linha 1" in erro


def test_ficheiro_vazio_e_sintaxe_valida():
    """An empty file is valid Python. The refusal comes from somewhere else."""
    assert syntax_error("") == ""


@pytest.mark.parametrize(
    "codigo,esperado",
    [
        ("import json", {"json"}),
        # From `import a.b` you get `a`: forbidding `os` has to forbid `os.path`.
        ("import os.path", {"os"}),
        ("from json import loads", {"json"}),
        ("from os.path import join", {"os"}),
        ("import json, sys", {"json", "sys"}),
        # The two a grep would get wrong by excess.
        ("# import json", set()),
        ('s = "import json"', set()),
        # And the one it would get wrong by omission.
        ('__import__("json")', {"json"}),
        # A relative import is not an external module.
        ("from . import algo", set()),
        ("from .outro import x", set()),
    ],
)
def test_os_imports_veem_se_pela_estrutura(codigo, esperado):
    assert imported_modules(codigo) == esperado


def test_imports_de_codigo_invalido_nao_rebentam():
    assert imported_modules("import (") == set()


# ===========================================================================
#  The pack loaded well
# ===========================================================================


def test_tem_exercicios(pack):
    """The target is 200 (docs/CONTENT.md). Here what cannot regress is
    checked: each exercise has cases, and the track only grows."""
    assert len(pack) >= 30
    assert sum(len(e.cases) for e in pack) >= 3 * len(pack) - len(pack)
    assert all(e.cases for e in pack)


def test_todos_tem_enunciado_pistas_e_explicacao(pack):
    for e in pack:
        assert len(e.statement.strip()) > 40, e.id
        assert e.solution.strip(), e.id
        assert e.filename.endswith(".py"), e.id
        # The solution appears after three failures, and the hints are what
        # comes before: three, one per attempt.
        assert len(e.hints) == 3, f"{e.id}: {len(e.hints)} pistas"
        assert len(e.explanation.strip()) > 80, e.id


def test_niveis_sao_validos(pack):
    for e in pack:
        assert Level.ZERO <= e.level <= Level.PERITO, e.id


def test_ensinam_conceitos_do_curriculo(pack):
    """Derived from the curriculum: the track grows in batches, and each batch
    brings the concept it teaches. A hand-written set here forced editing the
    test at every batch instead of checking the invariant — which is this:
    everything taught exists on the ladder, and is Python.
    """
    from ft42.core.content import load_concepts
    from ft42.core.content import DEFAULT_PACKS

    #: Shared concepts a Python exercise actually teaches. `recursao` is the
    #: only one for now: it is the same idea in both languages, and without this
    #: the py00 path proposed `ft_putnbr` **in C** to practise recursion — the
    #: project is Python and should be practised in Python.
    PARTILHADOS = {"recursao"}

    escada = {c.id for c in load_concepts(DEFAULT_PACKS / "curriculum.toml")}
    ensinados = {c for e in pack for c in e.teaches}
    assert ensinados
    for conceito in ensinados:
        assert conceito in escada, conceito
        assert conceito.startswith("python") or conceito in PARTILHADOS, \
            conceito


def test_nenhum_exige_o_que_ensina(pack):
    """The structural bug the exams had, and that `python/007` repeated.

    An exercise that requires the concept it itself teaches stays locked
    forever, if nothing before it teaches it.
    """
    ensinado_antes: set[str] = set()
    for e in pack:
        for conceito in e.requires:
            if conceito.startswith("python"):
                assert conceito in ensinado_antes, (
                    f"{e.id} exige {conceito!r}, que nada antes dele ensina"
                )
        ensinado_antes.update(e.teaches)


# ===========================================================================
#  The oracle is correct
# ===========================================================================


@pytest.mark.parametrize("index", range(len(PACK)))
def test_referencia_passa(pack, index):
    """The test that matters: the reference passes its own test.

    If it fails, the exercise fails whoever gets it right.
    """
    e = pack[index]
    report = PyRunner(e).check(e.solution)
    assert report.ok, (
        f"{e.id}: " + "; ".join(f"{f.title}: {f.why}" for f in report.findings)
    )
    assert report.passed_cases == report.total_cases == len(e.cases)


def test_ficheiro_vazio_e_recusado(soma):
    report = PyRunner(soma).check("   \n\n ")
    assert not report.ok
    assert "vazio" in report.findings[0].title.lower()


def test_sintaxe_errada_e_distinguida_de_logica_errada(soma):
    report = PyRunner(soma).check("import sys\nprint(")
    assert not report.ok
    achado = report.findings[0]
    assert "Não é Python válido" in achado.title
    assert achado.fault.blames_student
    assert achado.evidence


def test_logica_errada(soma):
    report = PyRunner(soma).check(
        "import sys\n\ntotal = 0\nfor a in sys.argv[1:]:\n"
        "    total += int(a) + 1\nprint(total)\n"
    )
    assert not report.ok
    assert "Saída diferente" in report.findings[0].title
    assert report.findings[0].evidence


def test_ciclo_infinito_da_timeout(soma):
    report = PyRunner(soma).check("while True:\n    pass\n")
    assert not report.ok
    assert "Não terminou" in report.findings[0].title


def test_input_pendurado_nao_bloqueia_o_avaliador(soma):
    """An `input()` with no input cannot take the evaluator with it."""
    report = PyRunner(soma).check("input()\nprint(0)\n")
    assert not report.ok


def test_import_proibido(soma):
    """The exercise allows `sys`; a `json` does not pass."""
    assert soma.allowed_imports == ("sys",)
    report = PyRunner(soma).check(
        "import sys\nimport json\nprint(sum(int(a) for a in sys.argv[1:]))\n"
    )
    assert not report.ok
    achado = report.findings[0]
    assert "não permitido" in achado.title
    assert "json" in achado.title


def test_import_escondido_tambem_e_apanhado(soma):
    report = PyRunner(soma).check(
        'import sys\nj = __import__("json")\n'
        "print(sum(int(a) for a in sys.argv[1:]))\n"
    )
    assert not report.ok
    assert "json" in report.findings[0].title


def test_o_que_a_referencia_importa_e_sempre_permitido(pack):
    """If the solution needs `sys`, requiring the student not to use it is
    requiring the impossible."""
    for e in pack:
        if e.allowed_imports is None:
            continue
        usados = imported_modules(e.solution)
        report = PyRunner(e).check(e.solution)
        assert report.ok, f"{e.id}: a própria referência usa {usados}"


def test_allowed_vazio_significa_nenhum():
    ex = PyExercise(
        id="x/1", title="t", level=4, statement="e" * 50,
        solution="print(1)\n", filename="x.py", cases=(PyCase(),),
        allowed_imports=(),
    )
    assert PyRunner(ex).check("print(1)\n").ok
    report = PyRunner(ex).check("import os\nprint(1)\n")
    assert not report.ok
    assert "os" in report.findings[0].title


def test_allowed_ausente_nao_verifica():
    ex = PyExercise(
        id="x/2", title="t", level=4, statement="e" * 50,
        solution="print(1)\n", filename="x.py", cases=(PyCase(),),
    )
    assert ex.allowed_imports is None
    assert PyRunner(ex).check("import os\nprint(1)\n").ok


def test_referencia_que_rebenta_nao_e_culpa_do_aluno():
    from ft42.core.verdict import Fault

    ex = PyExercise(
        id="x/3", title="t", level=4, statement="e" * 50,
        solution="while True:\n    pass\n", filename="x.py",
        cases=(PyCase(),),
    )
    report = PyRunner(ex).check("print(1)\n")
    achado = report.findings[0]
    assert achado.fault is Fault.EXERCISE
    assert not achado.counts_against_student
    #: `Report.ok` means "nothing is the student's fault", which is why it is
    #: true here despite the block. What tells the two cases apart is the exit
    #: code: 2 means "could not evaluate", not "you failed".
    assert report.ok
    assert report.exit_code == 2


def test_o_stderr_compara_se_por_vazio_ou_nao_vazio(pack):
    """The error messages are the writer's choice.

    Requiring the exact phrase turned the exercise into a guessing game — but
    *having* or *not having* a message is part of the contract.
    """
    uso = next(e for e in pack if e.id == "python/006")
    # A message different from the reference, but in the right place: passes.
    report = PyRunner(uso).check(
        "import sys\n\nif len(sys.argv) != 2:\n"
        '    print("outra mensagem", file=sys.stderr)\n'
        "    sys.exit(1)\nprint(sys.argv[1])\n"
    )
    assert report.ok, [f.title for f in report.findings]

    # On stdout instead of stderr: fails.
    report = PyRunner(uso).check(
        "import sys\n\nif len(sys.argv) != 2:\n"
        '    print("uso: prog <texto>")\n'
        "    sys.exit(1)\nprint(sys.argv[1])\n"
    )
    assert not report.ok


# ===========================================================================
#  Correct code that used to fail: `__future__`, `typing` and `"\d"`
# ===========================================================================

#: The three at once, so each exercise only runs once more.
ANOTADA = '"""Lê \\d dígitos."""\nfrom __future__ import annotations\n' \
          "import typing\n"


@pytest.mark.parametrize("index", range(len(PACK)))
def test_future_typing_e_barra_d_passam_nos_212(pack, index):
    e = pack[index]
    report = PyRunner(e).check(ANOTADA + e.solution)
    assert report.resolvido, (
        f"{e.id}: " + "; ".join(f"{f.title}: {f.why}" for f in report.findings))


@pytest.fixture(scope="module")
def contar(pack):
    """Counting words, with `collections` forbidden."""
    return next(e for e in pack if e.id == "python/048")


CONTA = "\nfor p, n in sorted({}(input().split()).items()):\n    print(p, n)\n"


@pytest.mark.parametrize("importa,contador", [
    ("from typing import Counter", "Counter"),
    ("from typing import Counter as C", "C"),
    ("import typing", "typing.Counter"),
    ("import typing as t", "t.Counter"),
    ("import typing\nt = typing\nu = t", "u.Counter"),
    ("from typing import *", "Counter"),
    ("import typing", "typing.collections.Counter"),
    ("from typing import collections", "collections.Counter"),
    ("import typing", 'getattr(typing, "Counter")'),
    ("import typing", 'vars(typing)["Counter"]'),
    ("import typing", 'typing.__dict__["Counter"]'),
    ("import typing", "(t := typing).Counter"),
    ("import typing\nt: object = typing", "t.Counter"),
    ("", '__import__("typing").Counter'),
])
def test_typing_nao_e_porta_de_collections(contar, importa, contador):
    report = PyRunner(contar).check(importa + CONTA.format(contador))
    assert not report.ok
    achado = report.findings[0]
    assert "typing.Counter" in achado.title \
        or "typing.collections" in achado.title
    assert "`collections`" in achado.why


@pytest.mark.parametrize("nome", [
    "OrderedDict", "DefaultDict", "Deque", "ChainMap",
    #: Not in the documentation, but it is there from Python 3.11 on.
    "defaultdict",
    "functools", "operator", "sys", "types", "stdlib_re"])
def test_as_outras_portas_do_typing(nome):
    codigo = f"import typing\nx = typing.{nome}\n"
    assert portas_do_typing(codigo, set()) == {nome}
    modulo = {"functools": "functools", "operator": "operator", "sys": "sys",
              "types": "types", "stdlib_re": "re"}.get(nome, "collections")
    assert portas_do_typing(codigo, {modulo}) == set()


@pytest.mark.parametrize("codigo", [
    "from typing import Any, Callable, Iterator, NamedTuple, Protocol\n",
    "import typing as t\nx: t.Optional[t.List['int']] = None\n",
    "from typing import *\nT = TypeVar('T')\nx: List[int] = []\n",
    "import typing\nif typing.TYPE_CHECKING:\n    pass\n",
    #: The names are the student's own, not `typing`'s.
    "from typing import *\nclass Counter:\n    pass\nprint(Counter())\n",
    "from typing import *\ndef Deque():\n    return []\nprint(Deque())\n",
    "import typing as t\nfor t in fichas:\n    print(t.operator, t.types)\n",
    "import typing as t\ndef f(t):\n    return t.sys\n",
    "import typing as t\ntry:\n    f()\nexcept E as t:\n    print(t.types)\n",
    "class typing:\n    Counter = dict\nprint(typing.Counter())\n",
    'x = "typing.Counter"  # from typing import Counter\n',
    "import typing as t\nx = 'sys'\ny: t.Any = t.cast(t.Any, x)\n",
])
def test_typing_em_anotacoes_passa_escrito_de_qualquer_maneira(codigo):
    assert portas_do_typing(codigo, set()) == set()


def test_um_nome_novo_de_typing_passa(contar):
    """ft42's Python may be older than the exercise's: a name it does not know
    is not a reason to refuse correct code."""
    report = PyRunner(contar).check(
        "import typing\n"
        "try:\n    from typing import NomeDeUmPythonFuturo\n"
        "except ImportError:\n    NomeDeUmPythonFuturo = None\n"
        "x = getattr(typing, 'OutroNomeNovo', None)\n" + contar.solution)
    assert report.resolvido, [f.title for f in report.findings]


def test_o_ft42_nao_escreve_avisos_de_sintaxe(soma):
    """`ast.parse` wrote a `SyntaxWarning` over the student's screen."""
    import warnings

    with warnings.catch_warnings(record=True) as avisos:
        warnings.simplefilter("always")
        assert PyRunner(soma).check('"""\\d"""\n' + soma.solution).resolvido
    assert [str(a.message) for a in avisos] == []


@pytest.mark.parametrize("codigo,linha,erro", [
    ("x = 1\nprint(x / 0)\n", 2, "ZeroDivisionError: division by zero"),
    ("input()\n", 1, "EOFError: EOF when reading a line"),
    #: Inside the standard library: the line shown is still the student's.
    ("import sys\n\nsys.stdin.reconfigure(encoding='xpto')\n", 3,
     "LookupError: unknown encoding: xpto"),
    #: `ast.parse` accepts it; only running it fails.
    ("print(1)\nreturn 1\n", 2, "SyntaxError: 'return' outside function"),
    #: Two errors, one while handling the other: the last one counts.
    ("try:\n    1 / 0\nexcept ZeroDivisionError:\n    [][1]\n", 4,
     "IndexError: list index out of range"),
    ("raise ValueError('uma\\nduas')\n", 1, "ValueError: uma"),
])
def test_uma_excepcao_mostra_o_erro_do_python(soma, codigo, linha, erro):
    """It said «Different output» and «(nothing)», and the error was lost."""
    from ft42.ui import relatorio

    report = PyRunner(soma).check(codigo)
    assert not report.ok
    achado = report.findings[0]
    assert "parou com um erro" in achado.title
    assert f"linha {linha} de `{soma.filename}`" in achado.why
    vistas = relatorio._linhas_da_prova(achado, 74)
    assert erro in vistas
    assert "/ft42-py-" not in achado.evidence


def test_um_grupo_de_excepcoes_tambem_se_ve(soma):
    report = PyRunner(soma).check(
        "import builtins\nG = getattr(builtins, 'ExceptionGroup', None)\n"
        "raise G('varias', [ValueError('uma')]) if G else ValueError('uma')\n"
        .replace("import builtins", "builtins = __builtins__"))
    assert "parou com um erro" in report.findings[0].title
    assert "ValueError: uma" in report.findings[0].evidence


def test_explicar_a_excepcao_nao_muda_o_veredito(pack):
    """The reference exits with 1 and a message: so does an exception."""
    uso = next(e for e in pack if e.id == "python/006")
    report = PyRunner(uso).check(
        "import sys\n\nif len(sys.argv) != 2:\n"
        "    raise ValueError('uso: prog <texto>')\nprint(sys.argv[1])\n")
    assert report.resolvido, [f.title for f in report.findings]


def test_sair_com_menos_um_diz_o_codigo_e_nao_que_nao_terminou(soma):
    report = PyRunner(soma).check(soma.solution + "\nsys.exit(-1)\n")
    assert "Código de saída diferente" in report.findings[0].title
    assert "obtido 255" in report.findings[0].why


# ===========================================================================
#  Content errors
# ===========================================================================


def test_sem_casos(tmp_path):
    p = tmp_path / "x.toml"
    p.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 4\n'
        'statement = "s"\nsolution = "c"\nfilename = "x.py"\n'
    )
    with pytest.raises(PyPackError, match="pelo menos um"):
        load_exercises(p)


def test_filename_tem_de_ser_py(tmp_path):
    p = tmp_path / "x.toml"
    p.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 4\n'
        'statement = "s"\nsolution = "c"\nfilename = "x.c"\n'
        "[[exercise.case]]\n"
    )
    with pytest.raises(PyPackError, match="acabar em .py"):
        load_exercises(p)


def test_erro_identifica_o_exercicio(tmp_path):
    p = tmp_path / "x.toml"
    p.write_text(
        '[[exercise]]\nid = "x/9"\ntitle = "T"\nlevel = 99\n'
        'statement = "s"\nsolution = "c"\nfilename = "x.py"\n'
        "[[exercise.case]]\n"
    )
    with pytest.raises(PyPackError, match="exercício 'x/9'"):
        load_exercises(p)


# ===========================================================================
#  Integration
# ===========================================================================


def test_as_items_converte(pack):
    items = as_items(pack)
    assert len(items) == len(pack)
    assert all(i.kind == "exercise" for i in items)


def test_o_trilho_entra_na_aplicacao(tmp_path):
    from ft42 import app, contexto

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        assert len(ctx.track("python")) == len(load_py_pack())
        assert len(ctx.exercises) == sum(
            len(ctx.track(nome)) for nome, _, _ in contexto.TRACK_SPECS)
        assert isinstance(ctx.runner_for(ctx.track("python")[0]), PyRunner)
        assert "python" in [t[0] for t in contexto.TRACK_SPECS]


def test_cada_exercicio_de_python_tem_pagina(tmp_path):
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        sem = [e.id for e in ctx.track("python") if ctx.page_concept(e) is None]
    assert sem == [], f"sem página: {sem}"


def test_os_conceitos_de_python_deixaram_de_ser_becos(tmp_path):
    """They were on the ladder with nothing to teach them: declarable but never
    conquerable."""
    from ft42 import app
    from ft42.core.curriculum import Learner

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        aprendiz = Learner(ctx.curriculum)
        aprendiz.declare("terminal")
        for item in ctx.curriculum.items.values():
            aprendiz.record_pass(item.id)
        for conceito in ("python-base", "python-ambiente", "python-testes"):
            assert conceito in aprendiz.mastered, conceito


def test_os_quatro_trilhos_sao_percorriveis_de_ponta_a_ponta():
    """Starts from "I opened the terminal", like someone who has just arrived."""
    from ft42.core.content import DEFAULT_PACKS, load_concepts
    from ft42.core.cpack import as_items as c_items, load_c_pack
    from ft42.core.curriculum import Curriculum, Learner
    from ft42.core.makepack import as_items as make_items, load_make_pack
    from ft42.core.shellpack import as_items as shell_items, load_shell_pack

    shell, make = load_shell_pack(), load_make_pack()
    exame, python = load_c_pack(), load_py_pack()
    curriculum = Curriculum.build(
        load_concepts(DEFAULT_PACKS / "curriculum.toml"),
        [*shell_items(shell), *make_items(make),
         *c_items(exame), *as_items(python)],
    )
    aprendiz = Learner(curriculum)
    aprendiz.declare("terminal")
    for pack in (shell, make, exame, python):
        for exercise in pack:
            assert aprendiz.can_do(exercise.id), (
                f"{exercise.id} trancado quando chega a sua vez: "
                f"{aprendiz.why_locked(exercise.id)}"
            )
            aprendiz.record_pass(exercise.id)


# ===========================================================================
#  The contract a new track has to meet
# ===========================================================================


def test_tem_os_campos_que_os_ecras_leem(pack):
    """A new track has to meet the same contract as the other three.

    `reveal_after` was missing, and the first Python exercise submitted in the
    real application crashed with `AttributeError` — not in the tests, because
    none of them went through `guidance_for`.
    """
    from ft42.core.cex import CExercise

    campos_de_c = {f for f in CExercise.__dataclass_fields__}
    campos_de_py = {f for f in PyExercise.__dataclass_fields__}
    #: What is specific to each language may be missing; the rest may not.
    especificos = {"allowed", "allowed_imports", "undefined_fails",
                   "leaks_fail", "hidden_main", "asked", "hidden_helpers",
                   "norm"}
    em_falta = campos_de_c - campos_de_py - especificos
    assert em_falta == set(), f"o PyExercise não tem: {sorted(em_falta)}"

    for e in pack:
        assert e.reveal_after == 3


def test_o_nivel_e_um_Level_e_nao_um_int(pack):
    """The screens do `exercise.level.value`.

    Storing an `int` crashed when opening the exercise, and the tests did not
    catch it because `Level.BASE <= 4` is true for an `int`.
    """
    for e in pack:
        assert isinstance(e.level, Level), f"{e.id}: {type(e.level).__name__}"
    #: From who never programmed to who writes a server: all of it was level 4.
    assert pack[0].level == Level.INICIANTE
    assert {e.level for e in pack} == set(Level) - {Level.ZERO}


def test_a_resposta_e_um_ficheiro_inteiro(pack, tmp_path):
    """It is decided by having a `filename`, not by a list of prefixes.

    The first version had the list of tracks, Python did not make it in, and
    each line of the answer was submitted as if it were a complete program.
    """
    from ft42 import app
    from ft42.ui import exercicio

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        for trilho in (ctx.track("python"), ctx.track("exame"), ctx.track("make")):
            ecra = exercicio.Exercise(trilho[0])
            assert ecra.whole_file, trilho[0].id
        # In the shell you write a command, not a file.
        assert not exercicio.Exercise(ctx.track("shell")[0]).whole_file


def test_guidance_for_funciona_num_exercicio_de_python(pack, tmp_path):
    from ft42.core.progress import Progress
    from ft42.core.shellex import guidance_for

    e = pack[0]
    with Progress(tmp_path / "p.db") as progresso:
        guia = guidance_for(e, progresso)
        assert not guia.reveals_solution
        for _ in range(3):
            progresso.record(e.id, passed=False, seconds=1)
        assert guidance_for(e, progresso).reveals_solution
