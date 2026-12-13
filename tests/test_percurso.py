"""O percurso: o Common Core por milestone, derivado e não escrito à mão.

O que estes testes prendem é a **derivação**: o caminho de um projeto sai do
índice (quais conceitos pressupõe), da escada (que os ordena) e dos exercícios
(que declaram o que ensinam). Se alguém escrever um plano à mão em vez de o
derivar, estes testes continuam a passar — e é por isso que há também um que
verifica que os dois lados do índice e dos contratos se correspondem.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.content import DEFAULT_PACKS, load_concepts  # noqa: E402
from ft42.core.cpack import as_items as c_items, load_c_pack  # noqa: E402
from ft42.core.curriculum import Curriculum  # noqa: E402
from ft42.core.library import Library  # noqa: E402
from ft42.core.makepack import as_items as make_items, load_make_pack  # noqa: E402
from ft42.core.percurso import (  # noqa: E402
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
#  O índice
# ===========================================================================

def test_o_indice_tem_o_common_core():
    assert len(PROJETOS) >= 20, f"só {len(PROJETOS)} projetos no índice"
    ids = [p.id for p in PROJETOS]
    assert len(ids) == len(set(ids)), "ids repetidos"

def test_os_milestones_sao_seguidos():
    """De 0 ao máximo, sem buracos: um buraco é um milestone esquecido."""
    grupos = por_milestone(PROJETOS)
    assert list(grupos) == list(range(min(grupos), max(grupos) + 1))
    assert min(grupos) == 0

def test_cada_projeto_tem_versao_e_nome():
    for projeto in PROJETOS:
        assert projeto.nome, projeto.id
        assert projeto.versao, f"{projeto.id} sem versão do subject"

def test_todos_os_conceitos_citados_existem(curriculum):
    """Um conceito citado e inexistente é um caminho que não leva a nada."""
    citados = {c for p in PROJETOS for c in p.conceitos}
    assert citados, "nenhum projeto cita conceitos"
    assert sorted(citados - set(curriculum.concepts)) == []

def test_os_contratos_e_o_indice_concordam():
    """Os dois lados: quem diz ter contrato tem-no, e quem o tem está no mapa."""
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
#  A derivação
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
    """O caminho vai do mais básico ao mais avançado, sempre."""
    plano = caminho(PROJETOS[indice], curriculum, library.has)
    niveis = [int(e.nivel) for e in plano.etapas]
    assert niveis == sorted(niveis), niveis

#: Conceitos que os projetos pressupõem e que ainda não têm página nem
#: exercícios. É dívida declarada, não um erro: o índice cita-os porque os
#: subjects os exigem, e escondê-los faria o mapa mentir.
#:
#: Esta lista só pode **encolher**. O teste abaixo falha se aparecer um conceito
#: novo sem material — e falha também quando um destes passa a ter material e
#: ninguém o riscou daqui.
SEM_MATERIAL_AINDA = frozenset({
    "norma",               # a Norma da 42: todos os projetos de C
    "variadicos",          # ft_printf
    "bases-numericas",     # ft_printf
    "ordenacao",           # push_swap
})


def test_so_falta_material_no_que_esta_declarado(curriculum, library):
    """Conceito mapeado sem página nem exercício é uma promessa vazia.

    A dívida é conhecida e está em `SEM_MATERIAL_AINDA`. O que este teste
    impede é dívida **nova**: acrescentar um conceito a um projeto sem nada que
    o ensine passaria sem ninguém notar.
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
    """A `recursao` ensina-se em C e em Python; o py00 não quer `ft_putnbr`.

    Foi um defeito real: o caminho do Growing Code propunha um exercício de C
    porque era o primeiro por ordem alfabética. O projeto manda.
    """
    py00 = next(p for p in PROJETOS if p.id == "growing_code")
    plano = caminho(py00, curriculum, library.has)
    primeiro = plano.etapas[0].exercicios[0]
    assert lingua_de(primeiro) == "python", primeiro

def test_o_caminho_de_um_projeto_de_c_comeca_em_c(curriculum, library):
    libft = next(p for p in PROJETOS if p.id == "libft")
    plano = caminho(libft, curriculum, library.has)
    assert lingua_de(plano.etapas[0].exercicios[0]) == "c"

def test_o_libft_pressupoe_o_essencial(curriculum, library):
    """Um caminho sem ponteiros nem malloc não é o caminho do libft."""
    plano = caminho(next(p for p in PROJETOS if p.id == "libft"),
                    curriculum, library.has)
    conceitos = {e.conceito for e in plano.etapas}
    assert {"ponteiro", "malloc", "string", "lista-ligada"} <= conceitos
    assert plano.total_exercicios > 50
    assert plano.total_paginas >= 10

# ===========================================================================
#  O progresso
# ===========================================================================

def test_o_proximo_respeita_o_que_ja_esta_feito(tmp_path, curriculum, library):
    progress = Progress(tmp_path / "p.db")
    plano = caminho(next(p for p in PROJETOS if p.id == "libft"),
                    curriculum, library.has)
    primeiro = plano.proximo(progress)
    assert primeiro is not None
    assert plano.resolvidos(progress) == 0
    progress.record(primeiro, passed=True)
    assert plano.resolvidos(progress) == 1
    assert plano.proximo(progress) != primeiro

def test_um_caminho_todo_feito_nao_tem_proximo(tmp_path, curriculum, library):
    progress = Progress(tmp_path / "p.db")
    plano = caminho(next(p for p in PROJETOS if p.id == "funcmage"),
                    curriculum, library.has)
    for etapa in plano.etapas:
        for ident in etapa.exercicios:
            progress.record(ident, passed=True)
    assert plano.proximo(progress) is None
    assert plano.resolvidos(progress) == plano.total_exercicios

# ===========================================================================
#  Erros de conteúdo aparecem à leitura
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
