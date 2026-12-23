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


# ===========================================================================
#  Phase 2: jail mode (the native binary builds the bwrap sandbox)
# ===========================================================================

from ft42.core import jail  # noqa: E402

needs_jail = pytest.mark.skipif(
    HELPER is None or jail.available() is not jail.Isolation.JAILED,
    reason="needs both ft42-jail and bwrap",
)


@needs_jail
def test_jail_mode_is_selected(with_helper):
    """With the binary present, build_command emits the native jail wrapper
    instead of assembling the bwrap line in Python."""
    cmd, _ = jail.build_command(Path("/dev/null"), Path("/tmp"), ())
    assert cmd[0] == str(HELPER)
    assert cmd[1] == "--jail"
    #: Between the `--` and the command go the capped folders, for `bwrap`.
    assert "--" in cmd and cmd[-2:] == ["bash", "/tmp/resposta.sh"]


@needs_jail
def test_jail_mode_isolates(with_helper, tmp_path):
    """The sandbox the core builds: workdir writable, system read-only, HOME
    inside it, and no network — the same guarantees as the Python-built line."""
    script = tmp_path / "s.sh"
    script.write_text(
        'echo "home=$HOME"\n'
        "touch dentro && echo wrote-inside\n"
        "touch /usr/invadido 2>&1 | head -1\n"
        "getent hosts example.com >/dev/null 2>&1 && echo HAS-NET || echo NO-NET\n"
    )
    argv, env = jail.build_command(script, tmp_path, ())
    r = runner.run(argv, env=env, limpo=True, timeout=10)
    assert r.ok, r.stderr
    assert f"home={tmp_path}" in r.stdout
    assert "wrote-inside" in r.stdout
    assert "Read-only file system" in r.stdout
    assert "NO-NET" in r.stdout
    assert (tmp_path / "dentro").exists()


# ===========================================================================
#  Phase 3: seccomp blocklist (on by default, FT42_SECCOMP=0 to opt out)
# ===========================================================================


@needs_jail
def test_seccomp_flag_on_by_default(with_helper, monkeypatch):
    """The blocklist is added by default; FT42_SECCOMP=0 opts out."""
    monkeypatch.delenv("FT42_SECCOMP", raising=False)
    on, _ = jail.build_command(Path("/x/s.sh"), Path("/tmp"), ())
    assert on[1] == "--jail" and on[2] == "--seccomp"
    monkeypatch.setenv("FT42_SECCOMP", "0")
    off, _ = jail.build_command(Path("/x/s.sh"), Path("/tmp"), ())
    assert "--seccomp" not in off


@needs_jail
def test_seccomp_blocks_without_false_positives(with_helper, monkeypatch, tmp_path):
    """A blocked syscall returns EPERM; normal work is untouched (exit 0)."""
    monkeypatch.delenv("FT42_SECCOMP", raising=False)  # default on
    (tmp_path / "probe.py").write_text(
        "import ctypes\n"
        "libc = ctypes.CDLL(None, use_errno=True)\n"
        "ctypes.set_errno(0)\n"
        "r = libc.syscall(165, 0, 0, 0, 0, 0)\n"  # x86_64 mount
        "print('mount', r, ctypes.get_errno())\n"
        "print('sum', sum(range(1000)))\n"
    )
    script = tmp_path / "s.sh"
    script.write_text("python3 probe.py\n")
    argv, env = jail.build_command(script, tmp_path, ())
    r = runner.run(argv, env=env, limpo=True, timeout=10)
    assert r.ok, r.stderr
    assert "mount -1 1" in r.stdout  # EPERM, not a kill
    assert "sum 499500" in r.stdout  # normal work unaffected


# --- without bwrap: the signal fence goes through the helper too ----------

@needs_helper
@pytest.mark.skipif(jail.signal_fence() is None,
                    reason="this kernel has no signal fence")
def test_the_fence_is_inherited_through_the_helper(
        with_helper, monkeypatch, tmp_path):
    """The helper does not know about the fence; the answer still gets it."""
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    filters = ["grep", "-c", "^Seccomp:.*2$", "/proc/self/status"]
    assert runner.run(filters, cwd=tmp_path, limpo=True).stdout == "1\n"

    own = runner.run(
        ["bash", "-c", "sleep 9 & kill $!; wait $!; echo $?"],
        cwd=tmp_path, limpo=True)
    assert own.stdout == "143\n"
    late = runner.run(["bash", "-c", "sleep 30"], cwd=tmp_path, limpo=True,
                      timeout=0.3)
    assert late.timed_out
