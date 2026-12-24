"""The exercises' translations: English cannot have holes.

English is the default language, so an exercise with no translation would
appear in Portuguese to someone who never chose Portuguese. These tests ensure
nothing is missing and that the translation does not spoil what the evaluator compares.
"""

from __future__ import annotations

import re

import pytest

from ft42.core import traducao
from ft42.core.cpack import load_c_pack
from ft42.core.exames import load_exames_py
from ft42.core.makepack import load_make_pack
from ft42.core.pyex import load_py_pack
from ft42.core.shellpack import load_shell_pack


@pytest.fixture(scope="module")
def exercicios():
    return [*load_shell_pack(), *load_make_pack(), *load_c_pack(),
            *load_py_pack(), *load_exames_py()]


def test_nada_falta_em_ingles(exercicios):
    falta = traducao.em_falta(exercicios, "en")
    assert falta == [], f"sem tradução inglesa: {falta[:20]}"


def test_nenhuma_traducao_sem_original(exercicios):
    ids = {e.id for e in exercicios}
    orfas = sorted(set(traducao.carrega("en")) - ids)
    assert orfas == [], f"traduções de exercícios que não existem: {orfas}"


def _codigo(texto: str) -> set[str]:
    """The pieces between backticks, with spaces normalized (the translation may
    break the line somewhere else)."""
    texto = re.sub(r"```.*?```", "", texto or "", flags=re.S)
    return {" ".join(m.split()) for m in re.findall(r"`([^`]+)`", texto)}


def test_o_codigo_do_enunciado_sobrevive(exercicios):
    """What is between backticks in the statement is code or expected output."""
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
    """When the Portuguese changes, the translation has to be revised.

    The original's fingerprint lives in `packs/i18n/en/carimbos.json`. After
    revising the translation: `python3 tools/carimba_traducoes.py`.
    """
    todos = [*load_shell_pack(), *load_make_pack(), *load_c_pack(),
             *load_py_pack(), *load_exames_py()]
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
