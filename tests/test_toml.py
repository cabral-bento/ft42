"""Python 3.10 does not have `tomllib`, and the content is all TOML.

ft42 ships a copy of `tomli` (what `tomllib` came from) and `core/toml.py` is
the only place that chooses between the two. The tests run in any version: on
3.11 or newer, `tomllib` is taken away to see what a 3.10 sees.
"""

from __future__ import annotations

import ast
import email
import os
import shutil
import subprocess as sp
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "src" / "ft42"
PACKS = sorted((SRC / "packs").rglob("*.toml"))
ORDEM = SRC / "packs" / "ordem"

#: `None` in `sys.modules` makes `import tomllib` raise `ModuleNotFoundError`,
#: which is what a Python without it does.
SEM_TOMLLIB = "import sys; sys.modules['tomllib'] = None\n"


def _corre_sem_tomllib(tmp_path, codigo):
    #: Without the native reader, which would read the packs in place of both.
    env = {**os.environ, "HOME": str(tmp_path), "FT42_NO_PACKS": "1",
           "PYTHONPATH": str(RAIZ / "src")}
    return sp.run([sys.executable, "-c", SEM_TOMLLIB + codigo], cwd=tmp_path,
                  env=env, capture_output=True, text=True, timeout=120)


def test_sem_tomllib_usa_o_leitor_incluido(tmp_path):
    """The whole command, not just the import: it lists every exercise."""
    r = _corre_sem_tomllib(tmp_path, (
        "from ft42.core.toml import tomllib\n"
        "assert tomllib.__name__ == 'ft42.vendor.tomli', tomllib\n"
        "from ft42.cli import main\n"
        "sys.exit(main(['--no-color', '--no-clear', '--lang', 'en', 'list']))"
    ))
    assert r.returncode == 0, r.stderr
    from ft42 import app

    with app.Context(tmp_path / "p.db", lang="en") as ctx:
        faltam = [e.id for e in ctx.exercises
                  if e.id.split("/")[1] not in r.stdout]
        assert ctx.exercises and not faltam, faltam[:5]


def test_havendo_tomllib_usa_o_do_python():
    """The included copy is only for whoever does not have it."""
    tomllib = pytest.importorskip("tomllib", reason="Python 3.10")
    from ft42.core import toml

    assert toml.tomllib is tomllib


def test_os_dois_leitores_dao_o_mesmo_em_todos_os_packs():
    tomllib = pytest.importorskip("tomllib", reason="Python 3.10: só há um")
    from ft42.vendor import tomli

    assert len(PACKS) > 100, "não encontrou os packs"
    for pack in PACKS:
        texto = pack.read_text(encoding="utf-8")
        #: `repr` and not `==`: for Python, `1`, `1.0` and `True` are equal.
        assert repr(tomli.loads(texto)) == repr(tomllib.loads(texto)), pack

    #: And they refuse the same: ft42 catches `TOMLDecodeError` by this name.
    for mau in ("a = ", "a = 1\na = 2", "[x", 'a = "\n"'):
        for leitor in (tomllib, tomli):
            with pytest.raises(leitor.TOMLDecodeError):
                leitor.loads(mau)


def _importa_tomllib(ficheiro):
    for no in ast.walk(ast.parse(ficheiro.read_text(encoding="utf-8"))):
        if isinstance(no, ast.Import) \
                and any(a.name == "tomllib" for a in no.names):
            return True
        if isinstance(no, ast.ImportFrom) and no.level == 0 \
                and no.module == "tomllib":
            return True
    return False


def test_nenhum_modulo_importa_tomllib_directamente():
    """One more `import tomllib` and 3.10 stops starting, with nobody on 3.11
    noticing."""
    modulos = [RAIZ / "bin" / "ft42", *sorted(SRC.rglob("*.py"))]
    directos = [str(m.relative_to(RAIZ)) for m in modulos
                if _importa_tomllib(m)]
    assert directos == ["src/ft42/core/toml.py"]


def _setuptools_serve():
    """Whether the build can use the `setuptools` that is here, offline."""
    try:
        import setuptools
    except ImportError:
        return False
    return int(setuptools.__version__.split(".")[0]) >= 77


@pytest.mark.skipif(not _setuptools_serve(),
                    reason="precisa do setuptools 77 ou mais recente")
def test_o_wheel_leva_a_licenca_do_tomli_e_a_ordem(tmp_path):
    """The MIT licence asks for its text to go with every copy, and the wheel is
    a copy. Built outside the repository, which it would fill with `build/`."""
    copia = tmp_path / "ft42"
    copia.mkdir()
    for nome in ("pyproject.toml", "MANIFEST.in", "README.md", "LICENSE",
                 "NOTICE"):
        shutil.copy2(RAIZ / nome, copia)
    shutil.copytree(RAIZ / "src", copia / "src", ignore=shutil.ignore_patterns(
        "__pycache__", "*.egg-info", "packs"))
    #: Of the packs, only the order: without it ft42 opens, and sorts by id.
    shutil.copytree(ORDEM, copia / "src" / "ft42" / "packs" / "ordem")
    r = sp.run([sys.executable, "-m", "pip", "wheel", str(copia), "--no-deps",
                "--no-index", "--no-build-isolation", "-w", str(tmp_path)],
               cwd=tmp_path, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr

    roda, = tmp_path.glob("ft42-*.whl")
    with zipfile.ZipFile(roda) as z:
        nomes = set(z.namelist())
        pasta = "ft42/vendor/tomli/"
        assert {"ft42/core/toml.py", pasta + "__init__.py",
                pasta + "_parser.py", pasta + "LICENSE"} <= nomes, \
            sorted(n for n in nomes if "vendor" in n)
        licenca = z.read(pasta + "LICENSE").decode()
        meta, = (n for n in nomes if n.endswith(".dist-info/METADATA"))
        metadados = email.message_from_bytes(z.read(meta))
        assert {f"ft42/packs/ordem/{f.name}" for f in ORDEM.iterdir()} <= nomes
    assert "MIT License" in licenca and "Taneli Hukkinen" in licenca
    assert metadados["Requires-Python"] == ">=3.10"
    assert not [d for d in metadados.get_all("Requires-Dist") or []
                if "extra ==" not in d], "o ft42 não tem dependências"
