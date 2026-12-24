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
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import (  # noqa: E402
    cex,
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


MAKE_2 = """format = "make-2"
[[exercise]]
id = "make/900"
title = "t"
level = 1
statement = "s"
solution = "all:"
precisa = ["ar"]
starter = "al:"
[[exercise.case]]
"""


@needs_packs
@pytest.mark.parametrize("kind", ["shell-2", "make-2"])
def test_later_fields_parity(kind, with_packs, monkeypatch, tmp_path):
    """The native parser really reads them; one from before refuses the name."""
    file, load = tmp_path / "x.toml", makepack.load_exercises
    file.write_text(MAKE_2)
    if kind == "shell-2":
        file = ROOT / "tests" / "dados" / "ensaios_linux.toml"
        load = shellpack.load_exercises
    entries = packsnative.parse(kind, file)
    native = load(file)
    #: Asked for the first format, it does not hand over half of the file.
    assert packsnative.parse(kind[:-2], file) is None or entries is None
    monkeypatch.setenv("FT42_NO_PACKS", "1")
    assert native == load(file)
    if entries is None:
        pytest.skip("this ft42-packs is from before the format")
    assert any(e["precisa"] for e in entries)


@needs_packs
@pytest.mark.parametrize("field", [
    'filename = "../x"', 'filename = "a//b"', 'filename = "-rf"',
    'filename = "a b"', 'precisa = ["x; y"]', 'precisa = [""]',
    'precisa = ["\\u001b[2J"]', 'filename = "/x"', 'filename = "a/."'])
def test_both_refuse_the_same_names(field, with_packs, monkeypatch, tmp_path):
    file = tmp_path / "x.toml"
    text = MAKE_2.replace("make-2", "shell-2").replace(
        'precisa = ["ar"]\nstarter = "al:"', field)
    file.write_text(text + 'verifica = ["true"]\n')
    assert packsnative.parse("shell-2", file) is None
    with pytest.raises(shellpack.ShellPackError):
        shellpack.load_exercises(file)
    file.write_text(text.replace(field, 'filename = "a/b.c"')
                    + 'verifica = ["true"]\n')
    assert shellpack.load_exercises(file)[0].filename == "a/b.c"


C_2 = """format = "c-2"
[[exercise]]
id = "exame/900"
title = "t"
level = 1
statement = "s"
solution = "int x;"
filename = "x.c"
hidden_main = "int main(void);"
hidden_helpers = true
norm = true
given = { "main.c" = "int main(void);", "dados.txt" = "" }
[[exercise.asked]]
name = "z.h"
solution = "int z;"
starter = "int"
[[exercise.asked]]
name = "a.c"
solution = "int a;"
[[exercise.case]]
name = "all of them"
hidden = true
files = { "z.txt" = "1\\n", "a.txt" = "" }
without = ["dados.txt"]
creates = ["pasta/b.txt", "a.txt"]
buffer_size = 42
[[exercise.case]]
"""


def _native_c2(file):
    """Its entries, or skip: a parser from before refuses the whole file."""
    #: Asked for the first format, it does not hand over half of the file.
    assert packsnative.parse("c", file) is None or \
        packsnative.parse("c-2", file) is None
    entries = packsnative.parse("c-2", file)
    if entries is None:
        pytest.skip("this ft42-packs is from before the format")
    return entries


@needs_packs
def test_every_field_of_c_2_parity(with_packs, monkeypatch, tmp_path):
    """Also those no tester grades yet, which `CExercise` refuses."""
    file = tmp_path / "x.toml"
    file.write_text(C_2)
    with pytest.raises(cpack.CPackError, match="asked.*buffer_size"):
        cpack.load_exercises(file)
    monkeypatch.setattr(cex, "SEM_MOTOR", ())
    with monkeypatch.context() as sem:
        sem.setenv("FT42_NO_PACKS", "1")
        python = cpack.load_exercises(file)
    assert [a.name for a in python[0].asked] == ["z.h", "a.c"]
    case, plain = python[0].cases
    assert case.buffer_size == 42 and case.hidden and case.files["z.txt"]
    assert case.without and len(case.creates) == 2
    assert plain == cex.CCase()
    assert cpack.load_exercises(file) == python
    assert cpack._from_native(_native_c2(file)) == python


@needs_packs
@pytest.mark.parametrize("wrong", [
    'hidden = 1', 'files = ["x"]', 'files = { "x" = 1 }', 'without = "x"',
    'creates = [1]', 'buffer_size = 0', 'buffer_size = -1',
    'buffer_size = true', 'buffer_size = "42"',
    'buffer_size = 9223372036854775808'])
def test_both_refuse_the_same_c_cases(wrong, with_packs, monkeypatch, tmp_path):
    monkeypatch.setattr(cex, "SEM_MOTOR", ())
    file = tmp_path / "x.toml"
    file.write_text(C_2)
    _native_c2(file)
    key = wrong.split(" =")[0]
    file.write_text("\n".join(
        wrong if line.startswith(f"{key} =") else line
        for line in C_2.splitlines()))
    assert packsnative.parse("c-2", file) is None
    with pytest.raises(cpack.CPackError):
        cpack.load_exercises(file)


@needs_packs
@pytest.mark.parametrize("line", [
    'hidden_main = "x"', "norm = true", "hidden_helpers = true",
    "[[exercise.asked]]\nname = 'a.c'\nsolution = 'x'"])
def test_a_c_file_that_does_not_say_its_format(
        line, with_packs, monkeypatch, tmp_path):
    file = tmp_path / "x.toml"
    file.write_text(f"""[[exercise]]
id = "exame/900"
title = "t"
level = 1
statement = "s"
solution = "int x;"
filename = "x.c"
{line}
[[exercise.case]]
""")
    assert packsnative.formato("c", file) == "c"
    refused = packsnative.parse("c", file) is None
    monkeypatch.setenv("FT42_NO_PACKS", "1")
    with pytest.raises(cpack.CPackError, match="c-2"):
        cpack.load_exercises(file)
    monkeypatch.delenv("FT42_NO_PACKS")
    file.with_name("y.toml").write_text(C_2)
    _native_c2(file.with_name("y.toml"))
    assert refused


def test_a_parser_from_before_c_2_does_not_drop_fields(monkeypatch, tmp_path):
    """It refuses a name it does not know, and the file is read in Python."""
    old = tmp_path / "ft42-packs"
    old.write_text(f"""#!{sys.executable}
import sys
if sys.argv[1] != "c":
    sys.exit(2)
print('[]')
""")
    old.chmod(0o755)
    monkeypatch.setenv("FT42_PACKS", str(old))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    exercises = cpack.load_exercises(C_FILES[0].with_name(
        "rank01-018-ficheiros.toml"))
    assert any(c.creates for e in exercises for c in e.cases)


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
    text = md_file.read_text(encoding="utf-8")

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


# --- the curriculum graph: native validation + ordering ---------------------

from ft42.core.cpack import as_items as _c_items, load_c_pack  # noqa: E402
from ft42.core.curriculum import (  # noqa: E402
    Concept,
    Curriculum,
    CurriculumError,
    Item,
    Level,
)
from ft42.core.makepack import as_items as _m_items, load_make_pack  # noqa: E402
from ft42.core.pyex import as_items as _p_items, load_py_pack  # noqa: E402
from ft42.core.shellpack import as_items as _s_items, load_shell_pack  # noqa: E402


def _full_graph():
    concepts = content.load_concepts(content.DEFAULT_PACKS / "curriculum.toml")
    items = [
        *_c_items(load_c_pack()),
        *_s_items(load_shell_pack()),
        *_m_items(load_make_pack()),
        *_p_items(load_py_pack()),
    ]
    return concepts, items


@needs_packs
def test_curriculum_order_parity(monkeypatch):
    """The full graph validates and orders identically, native vs Python."""
    concepts, items = _full_graph()

    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    native = Curriculum.build(concepts, items)

    monkeypatch.setenv("FT42_NO_PACKS", "1")
    python = Curriculum.build(concepts, items)

    assert native.concept_order() == python.concept_order()
    assert native._order is not None  # the native run cached it at validation
    assert len(native.concept_order()) == len(concepts)


INVALID_GRAPHS = {
    "missing_requirement": (
        [Concept("a", "A", Level(1), requires=("ghost",))], []),
    "requirement_higher_level": (
        [Concept("a", "A", Level(1), requires=("b",)),
         Concept("b", "B", Level(2))], []),
    "item_bad_reference": (
        [Concept("a", "A", Level(1))],
        [Item("x/1", "X", Level(1), requires=("ghost",))]),
    "cycle": (
        [Concept("a", "A", Level(1), requires=("b",)),
         Concept("b", "B", Level(1), requires=("a",))], []),
}


@needs_packs
@pytest.mark.parametrize("name", list(INVALID_GRAPHS))
def test_curriculum_rejects_invalid_both_ways(name, monkeypatch):
    """A broken graph is refused whether or not the native validator is present.

    This closes the gap the native path opens: when the binary accepts a graph
    the Python validator would reject, bad content would pass silently.
    """
    concepts, items = INVALID_GRAPHS[name]

    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    with pytest.raises(CurriculumError):
        Curriculum.build(concepts, items)

    monkeypatch.setenv("FT42_NO_PACKS", "1")
    with pytest.raises(CurriculumError):
        Curriculum.build(concepts, items)


def test_os_packs_leem_se_sem_os_modulos_do_unix():
    """On Windows nothing runs, but the packs are read: v2.0.0 did not come out
    at first because the loaders imported `resource` on the way."""
    codigo = (
        "import sys\n"
        "class Nega:\n"
        "    def find_spec(self, nome, caminho=None, alvo=None):\n"
        "        if nome in {'resource', 'fcntl', 'termios', 'tty', 'pwd'}:\n"
        "            raise ModuleNotFoundError(nome)\n"
        "sys.meta_path.insert(0, Nega())\n"
        "from ft42.core import cpack, library, makepack, shellpack\n"
        "print(len(cpack.load_c_pack()) > 50, len(makepack.load_make_pack()) > 50,"
        " len(shellpack.load_shell_pack()) > 50,"
        " library.Library.load() is not None)\n")
    #: Every `open` in text mode says its encoding: there it is not UTF-8.
    feito = subprocess.run(
        [sys.executable, "-X", "warn_default_encoding", "-W",
         "error::EncodingWarning", "-c", codigo],
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert feito.stdout.split() == ["True"] * 4, feito.stderr[-1500:]


@needs_packs
def test_python_packs_are_read_in_python(monkeypatch):
    """The binary copies the fields it knows, and would lose a new one without a
    word. It does not read Python packs and says so, so `call`, `signature` and
    the rest arrive whole whatever the age of the binary."""
    from ft42.core import pyex

    pack = ROOT / "src" / "ft42" / "packs" / "python" / "10-classes.toml"
    assert subprocess.run([str(PACKS), "python", str(pack)],
                          capture_output=True).returncode != 0
    monkeypatch.setenv("FT42_PACKS", str(PACKS))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)
    com_binario = pyex.load_py_pack()
    monkeypatch.setenv("FT42_NO_PACKS", "1")
    assert com_binario == pyex.load_py_pack()
    assert any(c.call for e in com_binario for c in e.cases)
