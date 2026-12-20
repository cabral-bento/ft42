"""The native supervisor (ft42-jail), Phase 1.

These tests only run when the binary is built: set FT42_JAIL, put ft42-jail on
the PATH, or build it at rust/ft42-jail/target/release/ft42-jail. Otherwise they
skip — the binary is optional and the Python path is always the fallback.

The point of each test is parity: the same command must give the same Result
whether the native supervisor runs it or the in-process Python path does.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import runner  # noqa: E402


def _built_helper() -> Path | None:
    override = os.environ.get("FT42_JAIL")
    if override and Path(override).is_file():
        return Path(override)
    found = shutil.which("ft42-jail")
    if found:
        return Path(found)
    cand = (Path(__file__).resolve().parents[1]
            / "rust" / "ft42-jail" / "target" / "release" / "ft42-jail")
    return cand if cand.is_file() else None


HELPER = _built_helper()
needs_helper = pytest.mark.skipif(
    HELPER is None, reason="ft42-jail is not built")


@pytest.fixture()
def with_helper(monkeypatch):
    """Force `runner.run` through the native supervisor."""
    monkeypatch.setenv("FT42_JAIL", str(HELPER))
    monkeypatch.delenv("FT42_NO_JAIL", raising=False)
    assert runner._helper() == HELPER
    return HELPER


@pytest.fixture()
def no_helper(monkeypatch):
    """Force the in-process Python path."""
    monkeypatch.setenv("FT42_NO_JAIL", "1")
    assert runner._helper() is None


CASES = [
    ["/bin/sh", "-c", "printf out; printf err 1>&2; exit 3"],
    ["/bin/sh", "-c", "exit 0"],
    ["/bin/sh", "-c", "exit 7"],
    ["/bin/sh", "-c", "kill -SEGV $$"],
    ["/bin/sh", "-c", "cat"],  # echoes stdin
]


@needs_helper
@pytest.mark.parametrize("argv", CASES)
def test_native_matches_python(argv, with_helper, monkeypatch):
    """The native Result equals the Python one, field by field."""
    stdin = "hello\n" if argv[-1] == "cat" else None
    native = runner.run(argv, stdin=stdin, timeout=5)

    monkeypatch.setenv("FT42_NO_JAIL", "1")
    assert runner._helper() is None
    python = runner.run(argv, stdin=stdin, timeout=5)

    assert (native.status, native.signal_name, native.excedeu) == \
           (python.status, python.signal_name, python.excedeu)
    assert native.stdout == python.stdout
    assert native.stderr == python.stderr


@needs_helper
def test_native_timeout(with_helper):
    r = runner.run(["/bin/sh", "-c", "sleep 5"], timeout=0.3)
    assert r.status == 124 and r.timed_out


@needs_helper
def test_native_output_cap(with_helper):
    r = runner.run(["/bin/sh", "-c", "yes | head -c 9000000"], timeout=10)
    assert r.excedeu and r.status == 125
    assert len(r.stdout.encode()) <= runner.LIMITE_SAIDA


@needs_helper
def test_native_missing_command(with_helper):
    r = runner.run(["/does/not/exist/at/all"], timeout=5)
    assert r.status == 127


@needs_helper
def test_native_memory_limit(with_helper):
    """A 64 MiB cap stops a process that tries to touch far more."""
    prog = ("a = bytearray(); \n"
            "import sys\n"
            "try:\n"
            "    a += bytes(512*1024*1024)\n"
            "except MemoryError:\n"
            "    sys.exit(42)\n")
    r = runner.run(
        [sys.executable, "-c", prog],
        timeout=10,
        limites=runner.Limites(memoria=64 * 1024 * 1024),
    )
    #: Either Python raised MemoryError (exit 42) or the kernel killed it.
    assert not r.ok
