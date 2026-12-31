"""What opening ft42 does not do. Counted, and not timed: a clock fails on a
busy machine."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

from ft42 import app, cli
from ft42.core import library
from ft42.ui import search


RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def casa(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))


def test_the_version_loads_no_exercise(monkeypatch, capsys):
    monkeypatch.setattr(app, "Context", None)
    assert cli.main(["--no-color", "--version"]) == 0
    assert "ft42 " in capsys.readouterr().out


def test_the_search_index_waits_for_a_search(tmp_path, monkeypatch):
    feitos = []
    build = search.build
    monkeypatch.setattr(search, "build",
                        lambda *a: feitos.append(1) or build(*a))
    with app.Context(tmp_path / "p.db", lang="pt") as ctx:
        assert feitos == []
        assert ctx.index.query("pipe") and ctx.index.query("saida")
        assert feitos == [1]
        #: Another language, another index.
        do_pt = {h.title for h in ctx.index.query("shell/022")}
        ctx.set_lang("en")
        assert {h.title for h in ctx.index.query("shell/022")} != do_pt
        assert feitos == [1, 1]


@pytest.mark.parametrize("texto", [
    "Redireção_e-pipes", "ÀÉÎõü ç", "ﬁm Ǻ", "Straße İ", "한글 é", "a\u0301\u0323b", ""])
def test_fold_takes_out_every_accent(texto):
    sem = "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                  if not unicodedata.combining(c))
    assert search.fold(texto) == " ".join(
        sem.replace("_", " ").replace("-", " ").split())


def test_the_library_starts_no_process(monkeypatch):
    """One for each page, with `ft42-packs`, took twice as long as the rest."""
    def nenhum(*_a, **_k):
        raise AssertionError("a process to read a page")

    monkeypatch.setenv("FT42_PACKS", "/bin/true")
    monkeypatch.setattr("subprocess.Popen", nenhum)
    assert len(library.Library.load().pages) > 200


#: `next` and the first menu, in a process of their own: how many exercises
#: there were, how many lines of ft42 ran, and the peak of memory in MB. Lines,
#: and not calls: a loop inside one line makes no call, and each turn counts.
MEDE = """
import contextlib, io, json, re, sys
raiz, testes = sys.argv[1:]
sys.path[:0] = [raiz + "/src", testes]
from terminal24 import desenha
from ft42 import app, cli
from ft42.ui import screens

feitas = 0


def conta(quadro, evento, _arg):
    global feitas
    ficheiro = quadro.f_code.co_filename
    if "/src/ft42/" not in ficheiro or "/vendor/" in ficheiro:
        return None
    feitas += evento == "line"
    return conta


sys.settrace(conta)
with contextlib.redirect_stdout(io.StringIO()):
    saiu = cli.main(["next"])
with app.Context() as ctx:
    menu, = desenha(ctx, screens.Home())
sys.settrace(None)
assert saiu == 0
trilho = f"0/{len(ctx.track('shell'))} "
assert menu.onde(trilho), menu.linhas()
#: Not `getrusage`: that one still has the peak of the process that started us.
with open("/proc/self/status") as estado:
    pico = int(re.search(r"VmHWM:\\s+(\\d+)", estado.read())[1]) / 1024
print(json.dumps([len(ctx.by_id), feitas, pico]))
"""


def _mede(raiz: Path, casa: Path) -> tuple[int, int, float]:
    fora = ("FT42_DIR", "FT42_WORK", "FT42_PACKS")
    env = {k: v for k, v in os.environ.items() if k not in fora}
    feito = subprocess.run(
        [sys.executable, "-c", MEDE, str(raiz), str(RAIZ / "tests")],
        env={**env, "HOME": str(casa), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, timeout=300)
    assert feito.returncode == 0, feito.stderr
    return tuple(json.loads(feito.stdout))


def _com_muitos(raiz: Path) -> None:
    """A copy of ft42 with seven more of each shell, make and python file."""
    shutil.copytree(RAIZ / "src", raiz / "src",
                    ignore=shutil.ignore_patterns("__pycache__"))
    packs = raiz / "src/ft42/packs"
    for trilho in ("shell", "make", "python"):
        for pasta in (packs / trilho, packs / "i18n/en" / trilho):
            for ficheiro in list(pasta.glob("*.toml")):
                texto = ficheiro.read_text(encoding="utf-8")
                for n in range(1, 8):
                    ficheiro.with_name(f"{ficheiro.stem}-{n}.toml").write_text(
                        re.sub(rf'"{trilho}/(\d+)"', rf'"{trilho}/{n}\1"',
                               texto), encoding="utf-8")


@pytest.mark.skipif(not Path("/proc/self/status").exists(),
                    reason="the peak of memory is read from /proc")
def test_five_thousand_exercises_cost_what_they_are(tmp_path):
    """Six times the exercises, at most six times the work. Something that goes
    through all of them for each one would take 25 million steps more."""
    grande = tmp_path / "grande"
    try:
        _com_muitos(grande)
        muitos, com_muitos, _ = _mede(grande, tmp_path)
    finally:
        shutil.rmtree(grande, ignore_errors=True)
    hoje, com_hoje, pico = _mede(RAIZ, tmp_path)
    assert muitos > 5000 > hoje
    assert com_muitos / com_hoje < muitos / hoje, (com_hoje, com_muitos)
    #: Measured: 44 MB. It does not depend on how busy the machine is.
    assert pico < 80
