"""What opening ft42 does not do. Counted, and not timed: a clock fails on a
busy machine."""

from __future__ import annotations

import unicodedata

import pytest

from ft42 import app, cli
from ft42.core import library
from ft42.ui import search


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
