"""Tests for the 50 Makefile exercises.

The same contract as the shell pack: each reference passes its own test, wrong
answers are caught, and the concepts connect to the ladder.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.content import DEFAULT_PACKS, load_concepts  # noqa: E402
from ft42.core.curriculum import Curriculum, Learner, Level  # noqa: E402
from ft42.core.makeex import MakeRunner, _uses_spaces_for_indent  # noqa: E402
from ft42.core.trilhos import do_nome  # noqa: E402
from ft42.core.makepack import (  # noqa: E402
    MakePackError,
    as_items,
    load_exercises,
    load_make_pack,
)


#: Loaded at import time: `parametrize` needs the number before the fixture
#: exists, and the suite has to run the reference of **all** of them.
PACK = load_make_pack()


@pytest.fixture(scope="module")
def pack():
    return PACK


@pytest.fixture(scope="module")
def curriculum(pack):
    from ft42.core.shellpack import as_items as shell_items, load_shell_pack

    return Curriculum.build(
        load_concepts(DEFAULT_PACKS / "curriculum.toml"),
        [*shell_items(load_shell_pack()), *as_items(pack)],
    )


# ===========================================================================
#  The pack is complete
# ===========================================================================


def test_o_pack_so_cresce(pack):
    """The target is 200 (docs/CONTENT.md); what cannot regress is what is already there."""
    assert len(pack) >= 50


def test_nenhum_id_desaparece(pack):
    """In any order: see the same one in `test_shell_pack.py`."""
    assert {e.id for e in pack} == {
        f"make/{n:03d}" for n in range(1, len(pack) + 1)
    }


#: Placed by subject, one level below the one before it: no others.
PRIMEIRO_O_DIFICIL = {("make/185", "make/118"), ("make/203", "make/077"),
                      ("make/161", "make/050")}


def test_dificuldade_nao_anda_para_tras(pack):
    niveis = [e.level for e in pack]
    assert niveis[0] == Level.INICIANTE
    #: In each part of each theme: from a theme to the next it starts again.
    nivel = dict(zip((e.id for e in pack), niveis))
    assert {(a, b) for tema in do_nome("make").temas()
            for parte in (tema.base, tema.fundo)
            for a, b in zip(parte, parte[1:]) if nivel[a] > nivel[b]} \
        == PRIMEIRO_O_DIFICIL


def test_nenhum_nivel_fica_com_um_exercicio_solitario(pack):
    """Derived from the content: it was an exact count per level, and each new
    batch forced editing the numbers instead of checking the invariant."""
    from collections import Counter

    contagem = Counter(e.level for e in pack)
    assert Level.INICIANTE in contagem
    for nivel, quantos in contagem.items():
        assert quantos >= 4, f"nível {nivel.value}: só {quantos}"


def test_todos_tem_enunciado_solucao_explicacao_e_pistas(pack):
    for exercise in pack:
        assert len(exercise.statement.strip()) > 40, exercise.id
        assert exercise.solution.strip(), exercise.id
        assert len(exercise.explanation.strip()) > 80, \
            f"{exercise.id}: a solução sem explicação não ensina"
        assert exercise.hints, f"{exercise.id}: sem pistas"


def test_solucoes_usam_tab_nao_espacos(pack):
    """A reference Makefile indented with spaces would not work."""
    for exercise in pack:
        assert not _uses_spaces_for_indent(exercise.solution), exercise.id


# ===========================================================================
#  The oracle is correct
# ===========================================================================


@pytest.mark.parametrize("index", range(len(PACK)))
def test_referencia_passa(pack, index):
    exercise = pack[index]
    report = MakeRunner(exercise).check(exercise.solution)
    assert report.ok, (
        f"{exercise.id} ({exercise.title}): "
        + "; ".join(f"{f.title}: {f.why}" for f in report.findings)
    )
    assert report.passed_cases == report.total_cases


def test_makefile_vazio_e_recusado(pack):
    report = MakeRunner(pack[0]).check("   \n ")
    assert not report.ok
    assert "vazio" in report.findings[0].title.lower()


def test_indentacao_com_espacos_e_explicada(pack):
    """make's message — 'missing separator' — does not help at all."""
    report = MakeRunner(pack[0]).check("ola:\n    echo ola > ola.txt")
    assert not report.ok
    finding = report.findings[0]
    assert "espaços" in finding.title
    assert "TAB" in finding.why


def test_deteta_espacos_so_quando_nao_ha_tabs():
    assert _uses_spaces_for_indent("a:\n    cmd")
    assert not _uses_spaces_for_indent("a:\n\tcmd")
    # A Makefile that mixes, but with tabs in the recipes, works.
    assert not _uses_spaces_for_indent("a:\n\tcmd \\\n    continuado")
    assert not _uses_spaces_for_indent("VAR = 1\n\na:\n\tcmd")


# ===========================================================================
#  Typical errors are caught, with the right explanation
# ===========================================================================


def test_apanha_dependencia_em_falta(pack):
    """Without a dependency, the target never reacts to a change in the source.

    It is a silent error: it compiles the first time and then ignores everything.
    """
    exercise = next(e for e in pack if e.id == "make/004")
    report = MakeRunner(exercise).check(
        "programa:\n\tcc -Wall -Wextra -Werror main.c -o programa"
    )
    assert not report.ok
    finding = report.findings[0]
    assert "dependência" in finding.fix


def test_apanha_relink(pack):
    """The target name differing from the created file is the number one cause.

    Exercise 004 is where this appears isolated: the target is called `prog` but
    the recipe produces `programa`, so make never finds it and rebuilds every time.
    """
    exercise = next(e for e in pack if e.id == "make/004")
    report = MakeRunner(exercise).check(
        "prog: main.c\n\tcc -Wall -Wextra -Werror main.c -o programa\n"
    )
    assert not report.ok
    assert any("relink" in f.title for f in report.findings), \
        [f.title for f in report.findings]


def test_apanha_objectos_em_falta(pack):
    """Compiling everything at once instead of separate objects is another effect."""
    exercise = next(e for e in pack if e.id == "make/022")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.c util.c\n"
        "\tcc -Wall -Wextra -Werror main.c util.c -o programa\n"
    )
    assert not report.ok


def test_apanha_recompilacao_a_mais(pack):
    """Each .o should depend only on its own .c."""
    exercise = next(e for e in pack if e.id == "make/015")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.o util.o\n\tcc main.o util.o -o programa\n\n"
        "main.o util.o: main.c util.c\n"
        "\tcc -Wall -Wextra -Werror -c main.c -o main.o\n"
        "\tcc -Wall -Wextra -Werror -c util.c -o util.o\n"
    )
    assert not report.ok


def test_apanha_phony_em_falta(pack):
    """With a file called `clean`, the recipe does not run without .PHONY."""
    exercise = next(e for e in pack if e.id == "make/019")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.o\n\tcc main.o -o programa\n\n"
        "main.o: main.c\n\tcc -Wall -Wextra -Werror -c main.c -o main.o\n\n"
        "clean:\n\trm -f main.o\n"
    )
    assert not report.ok


def test_apanha_fclean_incompleto(pack):
    exercise = next(e for e in pack if e.id == "make/017")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.o util.o\n\tcc main.o util.o -o programa\n\n"
        "main.o: main.c\n\tcc -Wall -Wextra -Werror -c main.c -o main.o\n\n"
        "util.o: util.c\n\tcc -Wall -Wextra -Werror -c util.c -o util.o\n\n"
        "clean:\n\trm -f main.o util.o\n\n"
        "fclean: clean\n"
    )
    assert not report.ok
    assert any("apagou" in f.title or "efeito" in f.title for f in report.findings)


def test_apanha_ordem_dos_alvos(pack):
    """The first target in the file is what `make` alone builds."""
    exercise = next(e for e in pack if e.id == "make/002")
    report = MakeRunner(exercise).check(
        "segundo:\n\techo b > b.txt\n\nprimeiro:\n\techo a > a.txt\n"
    )
    assert not report.ok


def test_aceita_solucao_alternativa_com_o_mesmo_efeito(pack):
    """Without variables, but the effect is the same: it has to pass."""
    exercise = next(e for e in pack if e.id == "make/008")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.c\n\tcc -Wall -Wextra -Werror main.c -o programa\n"
    )
    assert report.ok, "comparar o efeito tem de aceitar qualquer forma correcta"


# ===========================================================================
#  Integration with the ladder
# ===========================================================================


def test_conceitos_existem(curriculum, pack):
    """Derived from the content: this test's curriculum is built with the shell
    **and** Makefile items, and both tracks grow."""
    from ft42.core.shellpack import load_shell_pack

    assert len(curriculum.items) == len(pack) + len(load_shell_pack())


def test_os_cinquenta_sao_alcancaveis_por_ordem(curriculum, pack):
    """Doing them from 1 to 50, each is unlocked when its turn comes.

    The Makefile track starts from `compilar`, which comes from the shell track,
    so that one is declared first — it is what the person would have done.
    """
    aprendiz = Learner(curriculum)
    aprendiz.declare("compilar")
    for exercise in pack:
        assert aprendiz.can_do(exercise.id), (
            f"{exercise.id} trancado quando chega a sua vez: "
            f"{aprendiz.why_locked(exercise.id)}"
        )
        aprendiz.record_pass(exercise.id)


def test_fazer_os_cinquenta_cobre_os_conceitos_de_make(curriculum, pack):
    aprendiz = Learner(curriculum)
    aprendiz.declare("compilar")
    aprendiz.declare("header")
    for exercise in pack:
        aprendiz.record_pass(exercise.id)

    esperados = {
        "make-alvo", "make-dependencia", "make-objetos", "make-limpeza",
        "make-phony", "makefile", "makefile-variaveis", "make-automaticas",
        "make-padrao", "make-recursivo", "biblioteca-estatica",
    }
    assert esperados <= aprendiz.mastered


def test_o_trilho_certo_avalia_o_exercicio(tmp_path):
    """A Makefile exercise has to be evaluated by the MakeRunner."""
    from ft42 import app
    from ft42.core.makeex import MakeRunner as MR
    from ft42.core.shellex import ShellRunner as SR
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        assert isinstance(ctx.runner_for(ctx.by_id["make/001"]), MR)
        assert isinstance(ctx.runner_for(ctx.by_id["shell/001"]), SR)


# ===========================================================================
#  Content errors
# ===========================================================================


def test_sem_casos(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 1\n'
        'statement = "s"\nsolution = "a:\\n\\ttrue"\n'
    )
    with pytest.raises(MakePackError, match="pelo menos um"):
        load_exercises(path)


def test_sem_solucao(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 1\n'
        'statement = "s"\n[[exercise.case]]\n'
    )
    with pytest.raises(MakePackError, match="falta 'solution'"):
        load_exercises(path)


def test_comparacao_desconhecida(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 1\n'
        'statement = "s"\nsolution = "a:\\n\\ttrue"\n'
        '[[exercise.case]]\ncompare = ["telepatia"]\n'
    )
    with pytest.raises(MakePackError, match="não sei comparar"):
        load_exercises(path)


def test_erro_identifica_o_exercicio(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/9"\ntitle = "T"\nlevel = 99\n'
        'statement = "s"\nsolution = "a:\\n\\ttrue"\n[[exercise.case]]\n'
    )
    with pytest.raises(MakePackError, match="exercício 'x/9'"):
        load_exercises(path)
