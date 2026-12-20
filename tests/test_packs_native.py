"""The native pack parser (ft42-packs).

These tests run only when the binary is built: set FT42_PACKS, put ft42-packs on
the PATH, or build it at rust/ft42-packs/target/release/ft42-packs. Otherwise
they skip — the binary is optional and the Python path is the fallback.

The point is parity: the exercises the native parser yields must be identical to
the ones the Python `tomllib` loader yields, for every shipped pack file. That
guard also covers pack files added later.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import (  # noqa: E402
    content,
    cpack,
    library,
    makepack,
    packsnative,
    shellpack,
    traducao,
)

ROOT = Path(__file__).resolve().parents[1]


def _built_packs() -> Path | None:
    override = os.environ.get("FT42_PACKS")
    if override and Path(override).is_file():
        return Path(override)
    found = shutil.which("ft42-packs")
    if found:
        return Path(found)
    cand = ROOT / "rust" / "ft42-packs" / "target" / "release" / "ft42-packs"
    return cand if cand.is_file() else None


PACKS = _built_packs()
needs_packs = pytest.mark.skipif(PACKS is None, reason="ft42-packs is not built")


@pytest.fixture()
def with_packs(monkeypatch):
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    assert packsnative.binary() == PACKS
    return PACKS


@needs_packs
def test_binary_opt_out(monkeypatch):
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.setenv("FT42_NO_PACKS", "1")
    assert packsnative.binary() is None


SHELL_FILES = sorted((ROOT / "src" / "ft42" / "packs" / "shell").glob("*.toml"))


@needs_packs
@pytest.mark.parametrize("toml_file", SHELL_FILES, ids=lambda p: p.name)
def test_shell_parity(toml_file, monkeypatch):
    """Native and Python load the same exercises, file by file."""
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    native = shellpack.load_exercises(toml_file)

    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = shellpack.load_exercises(toml_file)

    assert native == python


@needs_packs
def test_whole_shell_pack_parity(with_packs, monkeypatch):
    """The assembled, de-duplicated, id-sorted pack matches too."""
    native = shellpack.load_shell_pack()
    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = shellpack.load_shell_pack()
    assert native == python
    assert [e.id for e in native] == [e.id for e in python]


C_FILES = sorted((ROOT / "src" / "ft42" / "packs" / "exames").glob("*.toml"))


@needs_packs
@pytest.mark.parametrize("toml_file", C_FILES, ids=lambda p: p.name)
def test_c_parity(toml_file, monkeypatch):
    """Native and Python load the same C exercises, file by file."""
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    native = cpack.load_exercises(toml_file)

    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = cpack.load_exercises(toml_file)

    assert native == python


@needs_packs
def test_whole_c_pack_parity(with_packs, monkeypatch):
    native = cpack.load_c_pack()
    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = cpack.load_c_pack()
    assert native == python
    assert [e.id for e in native] == [e.id for e in python]


MAKE_FILES = sorted((ROOT / "src" / "ft42" / "packs" / "make").glob("*.toml"))


@needs_packs
@pytest.mark.parametrize("toml_file", MAKE_FILES, ids=lambda p: p.name)
def test_make_parity(toml_file, monkeypatch):
    """Native and Python load the same Makefile exercises, file by file."""
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    native = makepack.load_exercises(toml_file)

    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = makepack.load_exercises(toml_file)

    assert native == python


@needs_packs
def test_whole_make_pack_parity(with_packs, monkeypatch):
    native = makepack.load_make_pack()
    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = makepack.load_make_pack()
    assert native == python
    assert [e.id for e in native] == [e.id for e in python]


@needs_packs
def test_concepts_parity(monkeypatch):
    """Native and Python load the same curriculum concepts."""
    curriculum = ROOT / "src" / "ft42" / "packs" / "curriculum.toml"
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    native = content.load_concepts(curriculum)

    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = content.load_concepts(curriculum)

    assert native == python
    assert len(native) > 0


@needs_packs
def test_items_parity(monkeypatch, tmp_path):
    """No items.toml is shipped, so exercise the items path with a crafted one."""
    items = tmp_path / "items.toml"
    items.write_text(
        '[[item]]\n'
        'id = "x/01"\n'
        'title = "First"\n'
        'level = 2\n'
        'teaches = ["a", "b"]\n'
        'requires = ["c"]\n'
        'kind = "project"\n'
        'reveal_after = 5\n'
        '\n'
        '[[item]]\n'
        'id = "x/02"\n'
        'title = "Second"\n'
        'level = 0\n'
    )
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    native = content.load_items(items)

    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = content.load_items(items)

    assert native == python
    assert [i.id for i in native] == ["x/01", "x/02"]


LIB_FILES = sorted((ROOT / "src" / "ft42" / "packs" / "library").glob("*.md"))


@needs_packs
@pytest.mark.parametrize("md_file", LIB_FILES, ids=lambda p: p.name)
def test_library_parity(md_file, monkeypatch):
    """Native and Python parse the same library page, file by file."""
    m = library._FILENAME.match(md_file.name)
    assert m is not None, md_file.name
    concept, lang = m.group("concept"), m.group("lang")
    text = md_file.read_text()

    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    native = library.parse(text, concept, lang)

    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = library.parse(text, concept, lang)

    assert native == python


@needs_packs
def test_whole_library_parity(with_packs, monkeypatch):
    native = library.Library.load()
    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = library.Library.load()
    assert native.pages == python.pages


I18N_LANGS = sorted(p.name for p in traducao.PASTA.iterdir() if p.is_dir())


@needs_packs
@pytest.mark.parametrize("lang", I18N_LANGS)
def test_i18n_parity(lang, monkeypatch):
    """Native and Python load the same translations for each language."""
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    traducao.carrega.cache_clear()
    native = traducao.carrega(lang)

    monkeypatch.setenv("FT42_NO_PACKS", "1")
    traducao.carrega.cache_clear()
    python = traducao.carrega(lang)

    assert native == python
    assert len(native) > 0
    traducao.carrega.cache_clear()


@needs_packs
def test_i18n_missing_dir_is_empty(monkeypatch):
    """A language with no folder is an empty dict, both ways — no fallback gap."""
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    traducao.carrega.cache_clear()
    assert traducao.carrega("nonexistent-lang") == {}
    traducao.carrega.cache_clear()
