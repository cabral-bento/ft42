"""Tests for the progression.

The requirement: serve someone who knows nothing and someone who knows a lot,
rising with the person. Each test pins down one side of that requirement.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.curriculum import (  # noqa: E402
    Concept,
    Curriculum,
    CurriculumError,
    Item,
    Learner,
    Level,
)
from ft42.core.progress import Progress  # noqa: E402


def demo() -> Curriculum:
    """A realistic slice of the ladder, from the terminal to pointers."""
    concepts = [
        Concept("terminal", "usar o terminal", Level.ZERO),
        Concept("ficheiros", "ficheiros e pastas", Level.ZERO, ("terminal",)),
        Concept("variavel", "variáveis", Level.INICIANTE, ("terminal",)),
        Concept("condicao", "condições", Level.INICIANTE, ("variavel",)),
        Concept("ciclo", "ciclos", Level.INICIANTE, ("condicao",)),
        Concept("funcao", "funções", Level.BASE, ("ciclo",)),
        Concept("array", "arrays", Level.BASE, ("ciclo",)),
        Concept("ponteiro", "ponteiros", Level.INTERMEDIO, ("array", "funcao")),
        Concept("malloc", "memória dinâmica", Level.INTERMEDIO, ("ponteiro",)),
        Concept("fd", "descritores de ficheiro", Level.AVANCADO, ("ponteiro",)),
    ]
    items = [
        Item("sh/001", "Onde estou?", Level.ZERO, teaches=("terminal",)),
        Item("sh/002", "Criar uma pasta", Level.ZERO,
             teaches=("ficheiros",), requires=("terminal",)),
        Item("c/001", "A tua primeira variável", Level.INICIANTE,
             teaches=("variavel",), requires=("terminal",)),
        Item("c/002", "Se e senão", Level.INICIANTE,
             teaches=("condicao",), requires=("variavel",)),
        Item("c/003", "Repetir", Level.INICIANTE,
             teaches=("ciclo",), requires=("condicao",)),
        Item("c/010", "ft_strlen", Level.BASE,
             teaches=("funcao", "array"), requires=("ciclo",)),
        Item("c/020", "ft_strdup", Level.INTERMEDIO,
             teaches=("ponteiro", "malloc"), requires=("funcao", "array")),
        Item("proj/libft", "Libft", Level.INTERMEDIO,
             kind="project", teaches=("malloc",), requires=("ponteiro",)),
        Item("proj/pipex", "Pipex", Level.AVANCADO,
             kind="project", teaches=("fd",), requires=("malloc",)),
    ]
    return Curriculum.build(concepts, items)


# ===========================================================================
#  Someone who knows nothing
# ===========================================================================


def test_quem_nao_sabe_nada_comeca_no_zero():
    learner = Learner(demo())
    assert learner.level is Level.ZERO
    assert learner.mastered == set()


def test_quem_nao_sabe_nada_so_ve_o_primeiro_passo():
    """Pointers cannot appear ahead of them. Only what requires nothing."""
    learner = Learner(demo())
    steps = learner.next_steps()
    assert [i.id for i in steps] == ["sh/001"]


def test_itens_avancados_estao_trancados_com_explicacao():
    learner = Learner(demo())
    assert not learner.can_do("proj/pipex")
    reason = learner.why_locked("proj/pipex")
    assert "memória dinâmica" in reason
    # Never a flat "you cannot": it says what is missing.
    assert reason.startswith("Falta dominar")


def test_caminho_de_estudo_vem_em_ordem_de_aprendizagem():
    """The person asks 'how do I get to pipex?' and gets the ladder in the right order."""
    learner = Learner(demo())
    path = [c.id for c in learner.study_path("proj/pipex")]

    assert path[0] == "terminal"
    assert "malloc" in path
    for earlier, later in (
        ("terminal", "variavel"),
        ("variavel", "condicao"),
        ("condicao", "ciclo"),
        ("ciclo", "funcao"),
        ("funcao", "ponteiro"),
        ("ponteiro", "malloc"),
    ):
        assert path.index(earlier) < path.index(later), f"{earlier} devia vir antes de {later}"


# ===========================================================================
#  The ladder rises
# ===========================================================================


def test_passar_um_item_destranca_o_seguinte():
    learner = Learner(demo())
    assert not learner.can_do("c/001")

    novos = learner.record_pass("sh/001")
    assert novos == {"terminal"}
    assert learner.can_do("c/001")
    assert "c/001" in [i.id for i in learner.next_steps()]


def test_a_escada_sobe_passo_a_passo_ate_ao_avancado():
    learner = Learner(demo())
    for item in ("sh/001", "c/001", "c/002", "c/003", "c/010", "c/020"):
        assert learner.can_do(item), f"{item} devia estar disponível"
        learner.record_pass(item)

    assert learner.can_do("proj/pipex")
    assert learner.level >= Level.BASE


def test_nivel_alcancado_vs_completado():
    """Two different measures, both honest.

    `level` says how far they got — it is what is shown. `level_completed` says
    the last solid rung, with no holes below.
    """
    learner = Learner(demo())
    learner.record_pass("sh/001")       # terminal, mas não ficheiros
    assert learner.level is Level.ZERO
    assert learner.level_completed is None, "o nível ZERO ainda tem um buraco"

    learner.record_pass("sh/002")       # ficheiros: nível ZERO completo
    assert learner.level_completed is Level.ZERO


def test_lacunas_abaixo_do_nivel_alcancado_sao_apontadas():
    """Reaching pointers with a hole in 'ficheiros' is normal and locks
    nothing — but the tool says so."""
    learner = Learner(demo())
    for item in ("sh/001", "c/001", "c/002", "c/003", "c/010", "c/020"):
        learner.record_pass(item)

    assert learner.level is Level.INTERMEDIO
    assert learner.level_completed is None
    assert [c.id for c in learner.gaps()] == ["ficheiros"]


def test_itens_so_de_revisao_nao_sao_proximo_passo():
    """Someone who already masters all an item teaches has nothing to gain from it.

    This is what stops someone who knows a lot from being dragged through the basics.
    """
    learner = Learner(demo())
    learner.record_pass("sh/001")
    learner.record_pass("c/001")

    assert "c/001" in [i.id for i in learner.curriculum.available(learner.mastered)]
    assert "c/001" not in [i.id for i in learner.next_steps()]


def test_fronteira_mostra_o_que_esta_ao_alcance():
    learner = Learner(demo())
    learner.record_pass("sh/001")
    frontier = [c.id for c in learner.frontier()]
    assert "variavel" in frontier and "ficheiros" in frontier
    assert "ponteiro" not in frontier, "ainda está longe"


# ===========================================================================
#  Someone who already knows a lot
# ===========================================================================


def test_quem_ja_sabe_declara_e_salta_o_basico():
    learner = Learner(demo())
    learner.declare("ponteiro")

    # Declaring pointers drags in variables, loops, functions, arrays, terminal.
    assert {"terminal", "variavel", "ciclo", "funcao", "array"} <= learner.mastered
    assert learner.can_do("proj/libft")
    assert "sh/001" not in [i.id for i in learner.next_steps()]


def test_declarar_nivel_inteiro():
    learner = Learner(demo())
    learner.declare_level(Level.BASE)
    assert learner.level >= Level.BASE
    assert learner.can_do("c/020")
    assert not learner.can_do("proj/pipex"), "o nível BASE não dá acesso ao avançado"


def test_quem_sabe_muito_recebe_passos_avancados():
    learner = Learner(demo())
    learner.declare_level(Level.INTERMEDIO)
    steps = [i.id for i in learner.next_steps()]
    assert "proj/pipex" in steps
    assert not any(s.startswith("sh/") for s in steps)


def test_declarar_a_mais_nao_tranca_nada():
    learner = Learner(demo())
    learner.declare_level(Level.PERITO)
    assert learner.next_steps() == [], "não há mais nada a ensinar-lhe aqui"
    assert learner.curriculum.available(learner.mastered), "mas pode rever tudo"


def test_conceito_desconhecido_e_erro_claro():
    learner = Learner(demo())
    with pytest.raises(KeyError):
        learner.declare("telepatia")


def test_esquecer_volta_a_trancar():
    """If someone over-declared, they have to be able to undo it."""
    learner = Learner(demo())
    learner.declare("ponteiro")
    assert learner.can_do("proj/libft")

    learner.forget("ponteiro")
    assert not learner.can_do("proj/libft")


# ===========================================================================
#  Filter by kind
# ===========================================================================


def test_separar_exercicios_de_projetos():
    learner = Learner(demo())
    learner.declare_level(Level.INTERMEDIO)

    projetos = learner.next_steps(kind="project")
    assert projetos and all(i.kind == "project" for i in projetos)

    exercicios = learner.curriculum.available(learner.mastered, kind="exercise")
    assert all(i.kind == "exercise" for i in exercicios)


def test_progresso_por_nivel_mostra_a_escada_toda():
    learner = Learner(demo())
    learner.record_pass("sh/001")
    quadro = learner.curriculum.progress_by_level(learner.mastered)

    assert quadro[Level.ZERO] == (1, 2)
    assert quadro[Level.INTERMEDIO][0] == 0
    assert set(quadro) == {
        Level.ZERO, Level.INICIANTE, Level.BASE, Level.INTERMEDIO, Level.AVANCADO
    }


# ===========================================================================
#  Curriculum definition errors: caught at build time, not by the student
# ===========================================================================


def test_referencia_a_conceito_inexistente():
    with pytest.raises(CurriculumError, match="não existe"):
        Curriculum.build(
            [Concept("a", "A", Level.ZERO)],
            [Item("x", "X", Level.ZERO, requires=("fantasma",))],
        )


def test_dependencia_circular():
    with pytest.raises(CurriculumError, match="circular"):
        Curriculum.build(
            [
                Concept("a", "A", Level.BASE, ("b",)),
                Concept("b", "B", Level.BASE, ("a",)),
            ],
            [],
        )


def test_prerequisito_de_nivel_mais_alto_e_erro():
    """A basic concept cannot require an advanced one: the ladder would be inverted."""
    with pytest.raises(CurriculumError, match="nível mais alto"):
        Curriculum.build(
            [
                Concept("avancado", "Avançado", Level.AVANCADO),
                Concept("basico", "Básico", Level.ZERO, ("avancado",)),
            ],
            [],
        )


def test_conceito_duplicado():
    with pytest.raises(CurriculumError, match="duplicado"):
        Curriculum.build(
            [Concept("a", "A", Level.ZERO), Concept("a", "Outro A", Level.BASE)],
            [],
        )


def test_ordem_dos_conceitos_e_estavel():
    curriculum = demo()
    assert curriculum.concept_order() == curriculum.concept_order()


# ===========================================================================
#  Integration with the on-disk progress
# ===========================================================================


def test_estado_reconstruido_do_historico(tmp_path):
    """Mastery is derived from what the person did, never stored in parallel —
    so it cannot desync."""
    curriculum = demo()
    with Progress(tmp_path / "p.db") as progress:
        progress.record("sh/001", passed=False)
        progress.record("sh/001", passed=True)
        progress.record("c/001", passed=True)
        progress.record("c/002", passed=False)

        learner = Learner.from_progress(curriculum, progress)

    assert learner.mastered == {"terminal", "variavel"}
    assert learner.can_do("c/002")
    assert not learner.can_do("c/020")


def test_declarados_somam_se_ao_historico(tmp_path):
    curriculum = demo()
    with Progress(tmp_path / "p.db") as progress:
        progress.record("sh/001", passed=True)
        learner = Learner.from_progress(
            curriculum, progress, declared={"funcao", "array"}
        )

    assert learner.can_do("c/020")
    assert "terminal" in learner.mastered


@pytest.mark.parametrize("comando", ["", "declare", "list", "next"])
def test_um_conceito_declarado_que_ja_nao_existe_deixa_abrir(
        tmp_path, comando):
    """`KeyError: 'telepatia'`, and no way in. What is stored is not touched."""
    from ft42 import app, cli
    from ft42.core.progress import PASTA, Progress

    with Progress(PASTA / "progress.db") as p:
        p.declare("telepatia", "ponteiro")
    if comando:
        assert cli.main([comando]) == 0
    with app.Context(PASTA / "progress.db") as ctx:
        assert "ponteiro" in ctx.learner.mastered
        assert "telepatia" not in ctx.learner.mastered
        assert ctx.learner.level and ctx.learner.gaps() is not None
        assert ctx.progress.declarations() == {"telepatia", "ponteiro"}
        ctx.reload_learner()
