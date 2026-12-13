"""Configuração comum dos testes.

Os testes foram escritos com o texto em português. Desde que o inglês passou a
ser a língua de omissão, cada teste começa com o código a falar português,
como antes; os que verificam o inglês mudam-no eles mesmos.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture(autouse=True)
def codigo_em_portugues():
    from ft42.core import idioma

    idioma.define("pt")
    yield
    idioma.define("pt")
