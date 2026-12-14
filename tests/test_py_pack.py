"""Testes do trilho de Python.

Os três conceitos de Python estavam na escada sem nada que os ensinasse:
declaráveis mas nunca conquistáveis. Este trilho fecha esse beco, e não depende
de saber quais são os projetos de Python do curso — ensina a linguagem e a
disciplina de testes, que é o que qualquer projeto vai usar.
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
    syntax_error,
)
from ft42.ui.screen import Palette  # noqa: E402


#: Carregado ao importar: o `parametrize` precisa do número antes de a
#: fixture existir, e a suite tem de correr a referência de **todos** os
#: exercícios. Era um `range(10)` escrito à mão — com 200 exercícios, 190
#: ficavam com o oráculo por verificar.
PACK = load_py_pack()


@pytest.fixture(scope="module")
def pack():
    return PACK


@pytest.fixture(scope="module")
def soma(pack):
    return next(e for e in pack if e.id == "python/003")


# ===========================================================================
#  Análise estática: o `ast` e não expressões regulares
# ===========================================================================


def test_sintaxe_valida_nao_da_erro():
    assert syntax_error("x = 1\n") == ""
    assert syntax_error("def f():\n    return 1\n") == ""


def test_sintaxe_invalida_diz_a_linha():
    erro = syntax_error("x = (1\n")
    assert erro
    assert "linha 1" in erro


def test_ficheiro_vazio_e_sintaxe_valida():
    """Um ficheiro vazio é Python válido. A recusa vem de outro sítio."""
    assert syntax_error("") == ""


@pytest.mark.parametrize(
    "codigo,esperado",
    [
        ("import json", {"json"}),
        # De `import a.b` fica `a`: proibir o `os` tem de proibir o `os.path`.
        ("import os.path", {"os"}),
        ("from json import loads", {"json"}),
        ("from os.path import join", {"os"}),
        ("import json, sys", {"json", "sys"}),
        # As duas que um grep erraria por excesso.
        ("# import json", set()),
        ('s = "import json"', set()),
        # E a que erraria por omissão.
        ('__import__("json")', {"json"}),
        # Um import relativo não é um módulo externo.
        ("from . import algo", set()),
        ("from .outro import x", set()),
    ],
)
def test_os_imports_veem_se_pela_estrutura(codigo, esperado):
    assert imported_modules(codigo) == esperado


def test_imports_de_codigo_invalido_nao_rebentam():
    assert imported_modules("import (") == set()


# ===========================================================================
#  O pack carregou bem
# ===========================================================================


def test_tem_exercicios(pack):
    """O alvo é 200 (docs/CONTEUDO.md). Aqui verifica-se o que não pode
    regredir: cada exercício tem casos, e o trilho só cresce."""
    assert len(pack) >= 30
    assert sum(len(e.cases) for e in pack) >= 3 * len(pack) - len(pack)
    assert all(e.cases for e in pack)


def test_todos_tem_enunciado_pistas_e_explicacao(pack):
    for e in pack:
        assert len(e.statement.strip()) > 40, e.id
        assert e.solution.strip(), e.id
        assert e.filename.endswith(".py"), e.id
        # A solução aparece depois de três falhas, e as pistas são o que vem
        # antes: três, uma por tentativa.
        assert len(e.hints) == 3, f"{e.id}: {len(e.hints)} pistas"
        assert len(e.explanation.strip()) > 80, e.id


def test_niveis_sao_validos(pack):
    for e in pack:
        assert Level.ZERO <= e.level <= Level.PERITO, e.id


def test_ensinam_conceitos_do_curriculo(pack):
    """Derivado do currículo: o trilho cresce por lotes, e cada lote traz o
    conceito que ensina. Um conjunto escrito à mão aqui obrigava a editar o
    teste a cada lote em vez de verificar a invariante — que é esta: tudo o
    que se ensina existe na escada, e é Python.
    """
    from ft42.core.content import load_concepts
    from ft42.core.content import DEFAULT_PACKS

    #: Conceitos partilhados que um exercício de Python ensina de facto. A
    #: `recursao` é a única por agora: é a mesma ideia nas duas linguagens, e
    #: sem isto o caminho do py00 propunha `ft_putnbr` **em C** para treinar
    #: recursão — o projeto é de Python e deve treinar-se em Python.
    PARTILHADOS = {"recursao"}

    escada = {c.id for c in load_concepts(DEFAULT_PACKS / "curriculum.toml")}
    ensinados = {c for e in pack for c in e.teaches}
    assert ensinados
    for conceito in ensinados:
        assert conceito in escada, conceito
        assert conceito.startswith("python") or conceito in PARTILHADOS, \
            conceito


def test_nenhum_exige_o_que_ensina(pack):
    """O bug estrutural que os exames tiveram, e que o `python/007` repetiu.

    Um exercício que exige o conceito que ele próprio ensina fica trancado para
    sempre, se nada antes dele o ensinar.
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
#  O oráculo está correcto
# ===========================================================================


@pytest.mark.parametrize("index", range(len(PACK)))
def test_referencia_passa(pack, index):
    """O teste que importa: a referência passa o seu próprio teste.

    Se falhar, o exercício reprova quem acerta.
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
    """Um `input()` sem entrada não pode levar o avaliador consigo."""
    report = PyRunner(soma).check("input()\nprint(0)\n")
    assert not report.ok


def test_import_proibido(soma):
    """O exercício permite `sys`; um `json` não passa."""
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
    """Se a solução precisa do `sys`, exigir que o aluno não o use é exigir o
    impossível."""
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
    #: `Report.ok` significa "nada é culpa do aluno", e é por isso que aqui é
    #: verdadeiro apesar do bloqueio. O que distingue os dois casos é o código
    #: de saída: 2 quer dizer "não foi possível avaliar", não "reprovaste".
    assert report.ok
    assert report.exit_code == 2


def test_o_stderr_compara_se_por_vazio_ou_nao_vazio(pack):
    """As mensagens de erro são escolha de quem escreve.

    Exigir a frase exacta transformava o exercício num jogo de adivinhar — mas
    *haver* ou *não haver* mensagem é parte do contrato.
    """
    uso = next(e for e in pack if e.id == "python/006")
    # Uma mensagem diferente da referência, mas no sítio certo: passa.
    report = PyRunner(uso).check(
        "import sys\n\nif len(sys.argv) != 2:\n"
        '    print("outra mensagem", file=sys.stderr)\n'
        "    sys.exit(1)\nprint(sys.argv[1])\n"
    )
    assert report.ok, [f.title for f in report.findings]

    # No stdout em vez do stderr: falha.
    report = PyRunner(uso).check(
        "import sys\n\nif len(sys.argv) != 2:\n"
        '    print("uso: prog <texto>")\n'
        "    sys.exit(1)\nprint(sys.argv[1])\n"
    )
    assert not report.ok


# ===========================================================================
#  Erros de conteúdo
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
#  Integração
# ===========================================================================


def test_as_items_converte(pack):
    items = as_items(pack)
    assert len(items) == len(pack)
    assert all(i.kind == "exercise" for i in items)


def test_o_trilho_entra_na_aplicacao(tmp_path):
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        assert len(ctx.python) == len(load_py_pack())
        assert len(ctx.exercises) == sum(
            len(ctx.track(nome)) for nome, _, _ in app.TRACK_SPECS)
        assert isinstance(ctx.runner_for(ctx.python[0]), PyRunner)
        assert "python" in [t[0] for t in app.TRACK_SPECS]


def test_cada_exercicio_de_python_tem_pagina(tmp_path):
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        sem = [e.id for e in ctx.python if ctx.page_concept(e) is None]
    assert sem == [], f"sem página: {sem}"


def test_os_conceitos_de_python_deixaram_de_ser_becos(tmp_path):
    """Estavam na escada sem nada que os ensinasse: declaráveis mas nunca
    conquistáveis."""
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
    """Parte de "abri o terminal", como alguém que acaba de chegar."""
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
#  O contrato que um trilho novo tem de cumprir
# ===========================================================================


def test_tem_os_campos_que_os_ecras_leem(pack):
    """Um trilho novo tem de cumprir o mesmo contrato que os outros três.

    Faltava o `reveal_after`, e o primeiro exercício de Python submetido na
    aplicação real rebentou com `AttributeError` — não nos testes, porque
    nenhum deles passava por `guidance_for`.
    """
    from ft42.core.cex import CExercise

    campos_de_c = {f for f in CExercise.__dataclass_fields__}
    campos_de_py = {f for f in PyExercise.__dataclass_fields__}
    #: O que é específico de cada linguagem pode faltar; o resto não.
    especificos = {"allowed", "allowed_imports", "undefined_fails"}
    em_falta = campos_de_c - campos_de_py - especificos
    assert em_falta == set(), f"o PyExercise não tem: {sorted(em_falta)}"

    for e in pack:
        assert e.reveal_after == 3


def test_o_nivel_e_um_Level_e_nao_um_int(pack):
    """Os ecrãs fazem `exercise.level.value`.

    Guardar um `int` rebentava ao abrir o exercício, e os testes não o apanhavam
    porque `Level.BASE <= 4` é verdadeiro para um `int`.
    """
    for e in pack:
        assert isinstance(e.level, Level), f"{e.id}: {type(e.level).__name__}"
        #: Python começa no milestone 2 — nível 4 — e os três últimos
        #: exercícios (concorrência e assincronia) são de perito.
        assert e.level in (Level.AVANCADO, Level.PERITO), e.id


def test_a_resposta_e_um_ficheiro_inteiro(pack, tmp_path):
    """Decide-se por ter um `filename`, não por uma lista de prefixos.

    A primeira versão tinha a lista de trilhos, o Python não entrou nela, e cada
    linha da resposta era submetida como se fosse um programa completo.
    """
    from ft42 import app
    from ft42.ui import screens

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        for trilho in (ctx.python, ctx.exame, ctx.make):
            ecra = screens.Exercise(trilho[0])
            assert ecra.whole_file, trilho[0].id
        # Na shell escreve-se um comando, não um ficheiro.
        assert not screens.Exercise(ctx.shell[0]).whole_file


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
