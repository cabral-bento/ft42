"""Exercises that ask `clean` to delete a folder, and `make` to run `all`.

The grader lets a `clean` leave an empty folder behind, because elsewhere that
is a right answer. Where the statement asks for the folder itself to go, a step
of the case says so.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.makeex import MakeRunner  # noqa: E402
from ft42.core.makepack import load_make_pack  # noqa: E402

PACK = {e.id: e for e in load_make_pack()}

#: What the reference writes to delete the folder; the same said another way;
#: and one that only empties it.
PASTAS = {
    "make/034": ("rm -rf obj", "rm -f $(OBJS)\n\trmdir obj",
                 "rm -f $(OBJS)"),
    "make/164": ("rm -rf obj", "rm -f $(OBJS)\n\trmdir obj",
                 "rm -f $(OBJS)"),
    "make/202": ("rm -rf -- $(OBJ_DIR)",
                 "rm -f $(OBJ_DIR)/a.o\n\trmdir $(OBJ_DIR)",
                 "rm -f $(OBJ_DIR)/a.o"),
}


def _corrige(ident: str, resposta: str):
    return MakeRunner(PACK[ident]).check(resposta)


def _troca(ident: str, antes: str, depois: str) -> str:
    solution = PACK[ident].solution
    assert solution.count(antes) == 1
    return solution.replace(antes, depois)


@pytest.mark.parametrize("ident", [*PASTAS, "make/141"])
def test_a_referencia_passa(ident):
    assert _corrige(ident, PACK[ident].solution).ok


@pytest.mark.parametrize("ident", PASTAS)
def test_apagar_a_pasta_de_outra_maneira_passa(ident):
    apaga, outra, _ = PASTAS[ident]
    assert _corrige(ident, _troca(ident, apaga, outra)).ok


@pytest.mark.parametrize("ident", PASTAS)
def test_deixar_a_pasta_vazia_chumba(ident):
    apaga, _, vazia = PASTAS[ident]
    report = _corrige(ident, _troca(ident, apaga, vazia))
    assert not report.ok
    assert "test ! -e obj" in report.findings[0].title


def test_164_so_o_fclean_apaga_a_pasta():
    resposta = _troca("make/164", "rm -rf obj", "rm -f $(OBJS)").replace(
        "rm -f $(NAME)", "rm -rf obj $(NAME)")
    assert not _corrige("make/164", resposta).ok


GERADAS = """COISAS = um dois
{antes}
define REGRA
$(1):
\t@echo "feito: $(1)"
endef
$(foreach c,$(COISAS),$(eval $(call REGRA,$(c))))
{depois}
.PHONY: all $(COISAS)
"""


def test_141_all_no_fim_com_default_goal_passa():
    assert _corrige("make/141", GERADAS.format(
        antes=".DEFAULT_GOAL := all", depois="all: $(COISAS)")).ok


def test_141_um_make_que_so_faz_um_chumba():
    assert not _corrige("make/141", GERADAS.format(
        antes="", depois="all: $(COISAS)")).ok
