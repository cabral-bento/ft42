"""The thirteen trials of the Linux teacher: 75 answers, each with its verdict.

Permissions, signals, ports, a full disk, a unit that does not start. They are
not exercises yet: they prove that `cena` and `verifica` are enough for them.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ft42.core import jail
from ft42.core.shellex import ShellRunner
from ft42.core.shellpack import load_exercises
from ft42.core.toml import tomllib
from ft42.core.verdict import Outcome

ENSAIOS = Path(__file__).parent / "dados" / "ensaios_linux.toml"

with open(ENSAIOS, "rb") as _ficheiro:
    CRU = {e["id"]: e for e in tomllib.load(_ficheiro)["exercise"]}
TRILHO = {e.id: e for e in load_exercises(ENSAIOS)}
#: With processes a wrong answer can pass by luck: ten laps before a release.
VOLTAS = int(os.environ.get("FT42_VOLTAS", "1"))


@pytest.mark.skipif(not jail.available().is_real,
                    reason="needs bwrap working")
@pytest.mark.parametrize("ident", TRILHO)
def test_os_ensaios_dao_o_veredito_devido(ident):
    ex, cru = TRILHO[ident], CRU[ident]
    #: The only reason not to grade: any other "not graded" is a failure here.
    if falta := [p for p in cru.get("precisa", ()) if not jail.chega_a(p)]:
        pytest.skip(f"not on this machine: {', '.join(falta)}")
    for _ in range(VOLTAS):
        for resposta in (ex.solution, *cru["certas"]):
            relatorio = ShellRunner(ex).check(resposta)
            assert relatorio.resolvido, (resposta, relatorio.findings)
        for resposta in cru["erradas"]:
            relatorio = ShellRunner(ex).check(resposta)
            assert relatorio.outcome is Outcome.FAILS, resposta


def test_sao_treze_e_setenta_e_cinco():
    assert len(CRU) == 13
    assert sum(1 + len(e["certas"]) + len(e["erradas"])
               for e in CRU.values()) == 75
