"""As traduções dos exercícios: o inglês não pode ter buracos.

O inglês é a língua por omissão, por isso um exercício sem tradução apareceria
em português a quem nunca escolheu português. Estes testes garantem que não
falta nada e que a tradução não estraga o que o avaliador compara.
"""

from __future__ import annotations

import re

import pytest

from ft42.core import traducao
from ft42.core.cpack import load_c_pack
from ft42.core.makepack import load_make_pack
from ft42.core.pyex import load_py_pack
from ft42.core.shellpack import load_shell_pack


@pytest.fixture(scope="module")
def exercicios():
    return [*load_shell_pack(), *load_make_pack(), *load_c_pack(),
            *load_py_pack()]


def test_nada_falta_em_ingles(exercicios):
    falta = traducao.em_falta(exercicios, "en")
    assert falta == [], f"sem tradução inglesa: {falta[:20]}"


def test_nenhuma_traducao_sem_original(exercicios):
    ids = {e.id for e in exercicios}
    orfas = sorted(set(traducao.carrega("en")) - ids)
    assert orfas == [], f"traduções de exercícios que não existem: {orfas}"


def _codigo(texto: str) -> set[str]:
    """Os pedaços entre crases, com os espaços normalizados (a tradução pode
    partir a linha noutro sítio)."""
    texto = re.sub(r"```.*?```", "", texto or "", flags=re.S)
    return {" ".join(m.split()) for m in re.findall(r"`([^`]+)`", texto)}


def test_o_codigo_do_enunciado_sobrevive(exercicios):
    """O que está entre crases no enunciado é código ou saída esperada."""
    perdidos = []
    for e in exercicios:
        en = traducao.localiza(e, "en")
        falta = _codigo(e.statement) - _codigo(en.statement)
        perdidos += [f"{e.id}: `{s}`" for s in sorted(falta)]
    assert perdidos == [], perdidos[:20]


def test_localiza_muda_o_texto_e_nao_a_solucao(exercicios):
    for e in exercicios:
        en = traducao.localiza(e, "en")
        assert len(en.hints) == len(e.hints), e.id
        for campo in ("solution", "cases", "level"):
            if not hasattr(e, campo):
                continue
            if campo == "cases":
                assert [c.__class__ for c in en.cases] == \
                    [c.__class__ for c in e.cases], e.id
                continue
            assert getattr(en, campo) == getattr(e, campo), (e.id, campo)


def test_portugues_fica_como_estava(exercicios):
    for e in exercicios[:50]:
        assert traducao.localiza(e, "pt") is e


def test_nenhuma_traducao_ficou_para_tras():
    """Quando o português muda, a tradução tem de ser revista.

    A impressão do original fica em `packs/i18n/en/carimbos.json`. Depois de
    rever a tradução: `python3 tools/carimba_traducoes.py`.
    """
    todos = [*load_shell_pack(), *load_make_pack(), *load_c_pack(),
             *load_py_pack()]
    velhas = traducao.desactualizadas(todos, "en")
    assert not velhas, (
        f"o original mudou e a tradução não: {velhas[:10]} — revê-as e corre "
        "tools/carimba_traducoes.py")


def test_um_original_mudado_e_apanhado(tmp_path):
    import dataclasses
    import shutil

    shutil.copytree(traducao.PASTA, tmp_path / "i18n")
    raiz = tmp_path / "i18n"
    shell = load_shell_pack()
    traducao.carimba(shell, "en", raiz)
    assert traducao.desactualizadas(shell, "en", raiz) == []
    mudado = [dataclasses.replace(shell[0], statement=shell[0].statement + "!")]
    assert traducao.desactualizadas(mudado, "en", raiz) == [shell[0].id]
