"""The path: the Common Core by milestone, derived and not hand-written.

What these tests pin down is the **derivation**: a project's path comes from the
index (which concepts it presupposes), the ladder (which orders them) and the
exercises (which declare what they teach). If someone writes a plan by hand
instead of deriving it, these tests still pass — and that is why there is also
one that checks the two sides of the index and the contracts correspond.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.a_seguir import a_seguir  # noqa: E402
from ft42.core.content import DEFAULT_PACKS, load_concepts  # noqa: E402
from ft42.core.cpack import as_items as c_items, load_c_pack  # noqa: E402
from ft42.core.curriculum import Curriculum  # noqa: E402
from ft42.core.library import Library  # noqa: E402
from ft42.core.makepack import as_items as make_items, load_make_pack  # noqa: E402
from ft42.core.percurso import (  # noqa: E402
    Caminho,
    Etapa,
    PercursoError,
    caminho,
    lingua_de,
    load_projetos,
    por_milestone,
)
from ft42.core.progress import Progress  # noqa: E402
from ft42.core.project import load_subjects  # noqa: E402
from ft42.core.pyex import as_items as py_items, load_py_pack  # noqa: E402
from ft42.core.shellpack import as_items as shell_items, load_shell_pack  # noqa: E402

PROJETOS = load_projetos()

@pytest.fixture(scope="module")
def curriculum():
    return Curriculum.build(
        load_concepts(DEFAULT_PACKS / "curriculum.toml"),
        [
            *shell_items(load_shell_pack()),
            *make_items(load_make_pack()),
            *c_items(load_c_pack()),
            *py_items(load_py_pack()),
        ],
    )

@pytest.fixture(scope="module")
def library():
    return Library.load()

# ===========================================================================
#  The index
# ===========================================================================

def test_o_indice_tem_o_common_core():
    assert len(PROJETOS) >= 20, f"só {len(PROJETOS)} projetos no índice"
    ids = [p.id for p in PROJETOS]
    assert len(ids) == len(set(ids)), "ids repetidos"

def test_os_milestones_sao_seguidos():
    """From 0 to the maximum, with no holes: a hole is a forgotten milestone."""
    grupos = por_milestone(PROJETOS)
    assert list(grupos) == list(range(min(grupos), max(grupos) + 1))
    assert min(grupos) == 0

def test_cada_projeto_tem_versao_e_nome():
    for projeto in PROJETOS:
        assert projeto.nome, projeto.id
        assert projeto.versao, f"{projeto.id} sem versão do subject"

def test_todos_os_conceitos_citados_existem(curriculum):
    """A cited and non-existent concept is a path that leads nowhere."""
    citados = {c for p in PROJETOS for c in p.conceitos}
    assert citados, "nenhum projeto cita conceitos"
    assert sorted(citados - set(curriculum.concepts)) == []

def test_os_contratos_e_o_indice_concordam():
    """Both sides: whoever says it has a contract has one, and whoever has one is on the map."""
    contratos = set(load_subjects())
    diz_ter = {p.id for p in PROJETOS if p.contrato}
    assert diz_ter - contratos == set(), "diz ter contrato e não tem"
    no_mapa = {p.id for p in PROJETOS} | {v for p in PROJETOS
                                          for v in p.variantes}
    assert contratos - no_mapa == set(), "contrato fora do mapa"

def test_as_linguas_sao_conhecidas():
    assert {p.lingua for p in PROJETOS} <= {"", "c", "python", "shell",
                                           "docker"}

# ===========================================================================
#  The derivation
# ===========================================================================

@pytest.mark.parametrize("indice", range(len(PROJETOS)))
def test_cada_caminho_se_deriva(indice, curriculum, library):
    projeto = PROJETOS[indice]
    plano = caminho(projeto, curriculum, library.has)
    assert plano.desconhecidos == (), plano.desconhecidos
    assert len(plano.etapas) == len(projeto.conceitos)
    conceitos = [e.conceito for e in plano.etapas]
    assert len(conceitos) == len(set(conceitos)), "conceito repetido no caminho"

@pytest.mark.parametrize("indice", range(len(PROJETOS)))
def test_as_etapas_sobem_de_nivel(indice, curriculum, library):
    """The path goes from the most basic to the most advanced, always."""
    plano = caminho(PROJETOS[indice], curriculum, library.has)
    niveis = [int(e.nivel) for e in plano.etapas]
    assert niveis == sorted(niveis), niveis

#: Concepts the projects presuppose and that do not yet have a page or
#: exercises. It is declared debt, not an error: the index cites them because
#: the subjects require them, and hiding them would make the map lie.
#:
#: This list can only **shrink**. The test below fails if a new concept appears
#: without material — and also fails when one of these gets material and no one
#: crossed it off here.
SEM_MATERIAL_AINDA = frozenset({
    "norma",               # the 42 Norm: every C project
    "variadicos",          # ft_printf
    "thread",              # codexion
    "mutex",               # codexion
    "race-condition",      # codexion
    "docker",              # inception
})


def test_so_falta_material_no_que_esta_declarado(curriculum, library):
    """A mapped concept with no page or exercise is an empty promise.

    The debt is known and is in `SEM_MATERIAL_AINDA`. What this test prevents
    is **new** debt: adding a concept to a project with nothing that teaches it
    would pass without anyone noticing.
    """
    vazias = set()
    for projeto in PROJETOS:
        for etapa in caminho(projeto, curriculum, library.has).etapas:
            if etapa.vazia:
                vazias.add(etapa.conceito)
    novas = vazias - SEM_MATERIAL_AINDA
    assert novas == set(), f"conceitos novos sem material: {sorted(novas)}"
    pagas = SEM_MATERIAL_AINDA - vazias
    assert pagas == set(), (
        f"já têm material e continuam na lista: {sorted(pagas)}")

def test_os_exercicios_do_caminho_existem(curriculum, library):
    for projeto in PROJETOS:
        for etapa in caminho(projeto, curriculum, library.has).etapas:
            for ident in etapa.exercicios:
                assert ident in curriculum.items, f"{projeto.id}: {ident}"

def test_o_caminho_de_um_projeto_de_python_comeca_em_python(curriculum, library):
    """`recursao` is taught in C and in Python; py00 does not want `ft_putnbr`.

    It was a real defect: the Growing Code path proposed a C exercise because it
    was the first in alphabetical order. The project rules.
    """
    py00 = next(p for p in PROJETOS if p.id == "growing_code")
    plano = caminho(py00, curriculum, library.has)
    primeiro = plano.etapas[0].exercicios[0]
    assert lingua_de(primeiro) == "python", primeiro

def test_o_caminho_de_um_projeto_de_c_comeca_em_c(curriculum, library):
    libft = next(p for p in PROJETOS if p.id == "libft")
    plano = caminho(libft, curriculum, library.has)
    assert lingua_de(plano.etapas[0].exercicios[0]) == "c"

def test_o_caminho_de_cada_projeto_e_da_sua_lingua(curriculum, library):
    """A-Maze-ing is in Python and its path was C: `malloc`, leaks, the Norm."""
    linguas = {"a_maze_ing": {"python", "make"}, "codexion": {"c", "make"},
               "inception": {"shell", "make"}}
    for ident, aceites in linguas.items():
        plano = caminho(next(p for p in PROJETOS if p.id == ident),
                        curriculum, library.has)
        primeiros = {lingua_de(e.exercicios[0])
                     for e in plano.etapas if e.exercicios}
        assert primeiros and primeiros <= aceites, f"{ident}: {primeiros}"


def test_o_indice_cita_o_que_o_projeto_ensina():
    conceitos = {p.id: set(p.conceitos) for p in PROJETOS}
    assert not conceitos["a_maze_ing"] & {"malloc", "leak", "norma"}
    assert {"thread", "mutex"} <= conceitos["codexion"]
    assert "docker" in conceitos["inception"]

def test_o_libft_pressupoe_o_essencial(curriculum, library):
    """A path without pointers or malloc is not the libft path."""
    plano = caminho(next(p for p in PROJETOS if p.id == "libft"),
                    curriculum, library.has)
    conceitos = {e.conceito for e in plano.etapas}
    assert {"ponteiro", "malloc", "string", "lista-ligada"} <= conceitos
    assert plano.total_exercicios > 50
    assert plano.total_paginas >= 10

# ===========================================================================
#  The progress
# ===========================================================================

def test_o_proximo_respeita_o_que_ja_esta_feito(tmp_path, curriculum, library):
    progress = Progress(tmp_path / "p.db")
    plano = caminho(next(p for p in PROJETOS if p.id == "libft"),
                    curriculum, library.has)
    def proximo():
        return a_seguir([plano.ids], feito=progress.tried(solved=True))

    primeiro = proximo()
    assert primeiro is not None
    assert plano.resolvidos(progress) == 0
    progress.record(primeiro, passed=True)
    assert plano.resolvidos(progress) == 1
    assert proximo() != primeiro

def test_um_caminho_todo_feito_nao_tem_proximo(tmp_path, curriculum, library):
    progress = Progress(tmp_path / "p.db")
    plano = caminho(next(p for p in PROJETOS if p.id == "funcmage"),
                    curriculum, library.has)
    for etapa in plano.etapas:
        for ident in etapa.exercicios:
            progress.record(ident, passed=True)
    assert a_seguir([plano.ids], feito=progress.tried(solved=True)) is None
    assert plano.resolvidos(progress) == plano.total_exercicios

# ===========================================================================
#  Content errors appear at read time
# ===========================================================================

def test_indice_que_nao_existe_da_vazio(tmp_path):
    assert load_projetos(tmp_path / "nao-existe.toml") == ()

def test_projeto_sem_id(tmp_path):
    alvo = tmp_path / "i.toml"
    alvo.write_text('[[projeto]]\nnome = "X"\nmilestone = 0\n')
    with pytest.raises(PercursoError, match="sem id"):
        load_projetos(alvo)

def test_projeto_sem_milestone(tmp_path):
    alvo = tmp_path / "i.toml"
    alvo.write_text('[[projeto]]\nid = "x"\nnome = "X"\n')
    with pytest.raises(PercursoError, match="milestone"):
        load_projetos(alvo)

def test_projeto_duplicado(tmp_path):
    alvo = tmp_path / "i.toml"
    alvo.write_text('[[projeto]]\nid = "x"\nmilestone = 0\n'
                    '[[projeto]]\nid = "x"\nmilestone = 1\n')
    with pytest.raises(PercursoError, match="duplicado"):
        load_projetos(alvo)

def test_toml_estragado(tmp_path):
    alvo = tmp_path / "i.toml"
    alvo.write_text("[[projeto]\nid = ")
    with pytest.raises(PercursoError):
        load_projetos(alvo)

def test_a_lingua_de_um_exercicio():
    assert lingua_de("python/001") == "python"
    assert lingua_de("exame/011-x") == "c"
    assert lingua_de("shell/001") == "shell"
    assert lingua_de("make/001") == "make"
    assert lingua_de("nada") == ""


@pytest.mark.parametrize("pagina, exercicios, vazio", [
    (False, (), True), (True, (), False), (False, ("shell/001",), False)])
def test_so_e_vazio_sem_paginas_nem_exercicios(pagina, exercicios, vazio):
    etapa = Etapa("x", "x", 0, pagina, exercicios)
    assert Caminho(None, (etapa,)).vazio is vazio
