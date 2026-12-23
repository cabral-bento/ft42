"""Configuração comum dos testes.

Os testes foram escritos com o texto em português. Desde que o inglês passou a
ser a língua de omissão, cada teste começa com o código a falar português,
como antes; os que verificam o inglês mudam-no eles mesmos.
"""

from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

#: Everything ft42 stores (progress, language, look, history) goes here and not
#: to the `~/.ft42` of whoever runs the suite. It has to be before the first
#: import of ft42, which reads `FT42_DIR` once; and as an environment variable,
#: so the tests that launch the real command inherit it.
_CASA = Path(tempfile.mkdtemp(prefix="ft42-testes-"))
os.environ["FT42_DIR"] = str(_CASA / ".ft42")
#: And the answers, or a test would write in the ones of whoever runs it.
os.environ["FT42_WORK"] = str(_CASA / "ft42-rendu")
atexit.register(shutil.rmtree, _CASA, ignore_errors=True)


@pytest.fixture(autouse=True)
def nada_na_home(monkeypatch):
    """Each test starts with a clean ft42 folder and the language chosen.

    One test wrote the language and another only passed because of it: alone, or
    on a new machine, it found the language question instead of the menu.
    """
    shutil.rmtree(_CASA, ignore_errors=True)
    (_CASA / ".ft42").mkdir(parents=True)
    (_CASA / ".ft42" / "lang").write_text("pt\n")
    monkeypatch.setenv("FT42_WORK", str(_CASA / "ft42-rendu"))


@pytest.fixture(autouse=True)
def editor_que_nada_faz(monkeypatch):
    """The `e` key never opens the editor of whoever runs the suite.

    A test that presses every key would sit there waiting for a `vim`.
    """
    monkeypatch.setenv("VISUAL", "true")
    monkeypatch.delenv("EDITOR", raising=False)


@pytest.fixture(autouse=True)
def codigo_em_portugues():
    from ft42.core import idioma

    idioma.define("pt")
    yield
    idioma.define("pt")
