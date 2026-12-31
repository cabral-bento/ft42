"""Tests for the real curriculum in packs/curriculum.toml.

An error in the content has to appear here, not when a student trips over it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.content import DEFAULT_PACKS, load_concepts, load_curriculum  # noqa: E402
from ft42.core.curriculum import Curriculum, CurriculumError, Learner, Level  # noqa: E402

CURRICULUM_FILE = DEFAULT_PACKS / "curriculum.toml"


@pytest.fixture(scope="module")
def real() -> Curriculum:
    return Curriculum.build(load_concepts(CURRICULUM_FILE), [])


# ===========================================================================
#  The real curriculum is coherent
# ===========================================================================


def test_curriculo_real_carrega_e_valida(real):
    """Validates references, cycles and levels. If this passes, the ladder is coherent."""
    assert len(real.concepts) > 60


def test_todos_os_niveis_estao_povoados(real):
    quadro = real.progress_by_level(set())
    assert set(quadro) == {
        Level.ZERO, Level.INICIANTE, Level.BASE,
        Level.INTERMEDIO, Level.AVANCADO, Level.PERITO,
    }
    for level, (done, total) in quadro.items():
        assert done == 0
        assert total >= 5, f"o nível {level.name} tem só {total} conceitos"


def test_existe_ponto_de_entrada_para_quem_nao_sabe_nada(real):
    """At least one concept with no prerequisites, otherwise no one can start."""
    raiz = [c.id for c in real.concepts.values() if not c.requires]
    assert "terminal" in raiz


def test_tudo_e_alcancavel_a_partir_do_zero(real):
    """No concept can be left orphaned on an unreachable island."""
    ordem = real.concept_order()
    assert len(ordem) == len(real.concepts)

    aprendiz = Learner(real)
    for cid in ordem:
        faltam = [r for r in real.concepts[cid].requires if r not in aprendiz.mastered]
        assert not faltam, f"'{cid}' na ordem topológica ainda exige {faltam}"
        aprendiz.declare(cid, with_prerequisites=False)

    assert aprendiz.mastered == set(real.concepts)
    assert aprendiz.level is Level.PERITO
    assert aprendiz.level_completed is Level.PERITO


def test_ordem_topologica_nunca_salta_niveis(real):
    """Regression of a bug found in a demo.

    The order used a FIFO queue: it stayed topologically valid, but a level-5
    concept unlocked early came out ahead of level-3 concepts still in the
    queue. Result: someone who mastered "up to malloc" appeared as an expert.
    With a priority queue, the order is monotonic by level.
    """
    niveis = [real.concepts[cid].level for cid in real.concept_order()]
    assert all(a <= b for a, b in zip(niveis, niveis[1:])), \
        "a ordem de estudo salta para um nível mais alto e volta atrás"


def test_dominar_ate_malloc_e_intermedio_nao_perito(real):
    """The concrete case that exposed the bug above."""
    aprendiz = Learner(real)
    #: Python is a ladder of its own, with a solid level of its own.
    for cid in (c for c in real.concept_order() if not c.startswith("python-")):
        aprendiz.declare(cid, with_prerequisites=False)
        if cid == "malloc":
            break

    assert aprendiz.level is Level.INTERMEDIO
    assert aprendiz.level_completed is Level.BASE
    assert aprendiz.gaps() == [], "não devia haver lacunas ao subir pela ordem"


def test_ids_e_nomes_sao_unicos_e_limpos(real):
    nomes = [c.name for c in real.concepts.values()]
    assert len(set(nomes)) == len(nomes), "há conceitos com o mesmo nome"
    for concept in real.concepts.values():
        assert concept.id == concept.id.strip().lower()
        assert " " not in concept.id, f"id com espaço: {concept.id!r}"


# ===========================================================================
#  The two ends of the requirement
# ===========================================================================


def test_quem_nao_sabe_nada_tem_uma_fronteira_pequena(real):
    """You do not throw a list of 80 concepts at someone who just arrived."""
    aprendiz = Learner(real)
    assert aprendiz.level is Level.ZERO
    fronteira = aprendiz.frontier()
    #: Where each ladder starts. Python asks for nothing from the others.
    assert [c.id for c in fronteira] == ["terminal", "python-base"]


def test_a_fronteira_abre_a_medida_que_se_sobe(real):
    aprendiz = Learner(real)
    inicio = len(aprendiz.frontier())
    aprendiz.declare_level(Level.BASE)
    assert len(aprendiz.frontier()) > inicio


def test_quem_ja_sabe_muito_salta_direito_ao_avancado(real):
    aprendiz = Learner(real)
    aprendiz.declare_level(Level.INTERMEDIO)

    fronteira = [c.id for c in aprendiz.frontier()]
    assert "processo" in fronteira
    assert "thread" not in fronteira, "thread exige processo primeiro"
    assert "terminal" not in fronteira


def test_caminho_do_zero_a_um_conceito_de_perito(real):
    """The person asks 'how do I get to HTTP?' and gets the whole ladder, in order."""
    caminho = real.prerequisite_path_for_concept("http", set())

    assert caminho[0] == "terminal", "tem de começar pelo princípio"
    assert caminho[-1] == "http", "e acabar no destino"
    for antes, depois in (
        ("terminal", "ciclo"),
        ("ciclo", "ponteiro"),
        ("ponteiro", "fd"),
        ("fd", "socket"),
        ("socket", "multiplexing"),
        ("multiplexing", "http"),
    ):
        assert caminho.index(antes) < caminho.index(depois), \
            f"{antes} devia vir antes de {depois}"


def test_caminho_encurta_para_quem_ja_sabe(real):
    """Someone who already masters the intermediate level is not sent to study the terminal."""
    ja_sabe = {
        c.id for c in real.concepts.values() if c.level <= Level.INTERMEDIO
    }
    caminho = real.prerequisite_path_for_concept("http", ja_sabe)

    assert "terminal" not in caminho
    assert "ponteiro" not in caminho
    assert caminho[-1] == "http"
    assert len(caminho) < 10


def test_conceito_inexistente_no_caminho(real):
    with pytest.raises(KeyError):
        real.prerequisite_path_for_concept("telepatia", set())


def test_niveis_nunca_andam_para_tras(real):
    """Already validated at build time, but worth pinning down explicitly."""
    for concept in real.concepts.values():
        for required in concept.requires:
            assert real.concepts[required].level <= concept.level


# ===========================================================================
#  Content errors are caught with a useful message
# ===========================================================================


def _toml(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "curriculum.toml"
    path.write_text(text)
    return path


def test_conceito_sem_id(tmp_path):
    path = _toml(tmp_path, '[[concept]]\nname = "x"\nlevel = 0\n')
    with pytest.raises(CurriculumError, match="falta o 'id'"):
        load_concepts(path)


def test_conceito_sem_nome(tmp_path):
    path = _toml(tmp_path, '[[concept]]\nid = "x"\nlevel = 0\n')
    with pytest.raises(CurriculumError, match="falta o 'name'"):
        load_concepts(path)


def test_nivel_invalido_diz_qual(tmp_path):
    path = _toml(tmp_path, '[[concept]]\nid = "x"\nname = "X"\nlevel = 9\n')
    with pytest.raises(CurriculumError, match="nível 9 não existe"):
        load_concepts(path)


def test_erro_identifica_o_conceito(tmp_path):
    path = _toml(
        tmp_path,
        '[[concept]]\nid = "bom"\nname = "Bom"\nlevel = 0\n'
        '[[concept]]\nid = "mau"\nname = "Mau"\nlevel = "alto"\n',
    )
    with pytest.raises(CurriculumError, match="conceito 'mau'"):
        load_concepts(path)


def test_requires_tem_de_ser_lista(tmp_path):
    path = _toml(
        tmp_path, '[[concept]]\nid = "x"\nname = "X"\nlevel = 0\nrequires = "y"\n'
    )
    with pytest.raises(CurriculumError, match="lista de texto"):
        load_concepts(path)


def test_load_curriculum_sem_packs(tmp_path):
    with pytest.raises(CurriculumError, match="não encontrei"):
        load_curriculum(tmp_path)


def test_load_curriculum_real_funciona():
    curriculum = load_curriculum()
    assert len(curriculum.concepts) > 60
