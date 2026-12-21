"""Isolation of answer execution.

Why it exists: we measured, on 2026-11-30, that an answer to a shell exercise
could delete a file outside the working folder, and that `$HOME` pointed at the
real home folder. In a tool made for people learning `rm`, that means
experimenting could destroy the person's own work.

Two levels, chosen automatically:

**JAILED** — with `bubblewrap` (`bwrap`), which works without root. The system
comes in read-only, the working folder is the only writable thing, `HOME` points
there, and there is no network. It is real isolation, guaranteed by the kernel.

**REDIRECTED** — without `bwrap`. It redirects `HOME` and `TMPDIR` to the
sandbox and refuses answers with clearly destructive patterns outside it:
commands like `rm`/`dd`/`chmod` over absolute paths or `~`, redirection writes
(`echo x > /home/.../.bashrc`) and `find ... -delete` outside the folder. It is
a safety net, **not** a boundary: indirection through variables
(`R=rm; $R -rf /`) or through an interpreter (`python3 -c "os.remove(...)"`)
escapes, and there is no way to catch it by patterns without refusing valid
answers. Whoever wants to escape, escapes. It is documented this way on purpose,
because a false sense of security is worse than none — the real isolation is
`bwrap`.
"""

from __future__ import annotations

from .idioma import L

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from enum import Enum
from functools import lru_cache
from pathlib import Path

#: System paths the answer needs to see, read-only.
_SYSTEM_PATHS = ("/usr", "/etc", "/bin", "/sbin", "/lib", "/lib32", "/lib64")


def _seccomp_on() -> bool:
    """Whether to add the native jail's seccomp blocklist. On by default now;
    `FT42_SECCOMP=0` opts out. It only applies on the native path (the compiled
    `ft42-jail` builds the filter); the classic bwrap line and the pattern
    screen ignore it. Defence in depth — it denies a handful of syscalls no
    exercise uses (mount, kernel modules, kexec, bpf, …) with EPERM, not a kill.
    NOT ptrace, so AddressSanitizer's leak scan keeps working (a blocked ptrace
    would hide a leak — a false PASS)."""
    return os.environ.get("FT42_SECCOMP", "1") not in ("", "0")


class Isolation(Enum):
    JAILED = "isolado pelo kernel (bwrap)"
    REDIRECTED = "HOME redirecionado e padrões recusados"

    @property
    def is_real(self) -> bool:
        return self is Isolation.JAILED


@lru_cache(maxsize=None)
def _can_isolate(bwrap: str) -> bool:
    """Whether `bwrap` can actually create the namespaces, not merely whether it
    is installed.

    On a system where unprivileged user namespaces are restricted (AppArmor on
    Ubuntu 24 without the `bwrap-userns-restrict` profile, a hardened container,
    a kernel with `userns` off), `bwrap` is present but fails at runtime to open
    the namespace. Checking only for the binary would then claim an isolation we
    do not have: `describe()` would tell the person they are protected, the
    pattern screen would be skipped, and every correction would break on bwrap's
    error — mistaken for the answer failing. So we probe once, with a trivial
    run, and cache the answer. No timeout: a timeout makes `subprocess` wait in a
    loop that calls `time.sleep`, which `rendu watch` swaps out for its own; the
    probe runs `true` and returns at once anyway.
    """
    try:
        proc = subprocess.run(
            [bwrap, "--ro-bind", "/", "/", "--unshare-all",
             "--die-with-parent", "true"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return False
    return proc.returncode == 0


def available() -> Isolation:
    bwrap = shutil.which("bwrap")
    if bwrap and _can_isolate(bwrap):
        return Isolation.JAILED
    return Isolation.REDIRECTED


def _native() -> tuple[str, str] | None:
    """`(ft42-jail path, bwrap path)` when both exist, else `None`.

    When present, the sandbox command is built and `exec`ed by the compiled
    `ft42-jail` (jail mode) instead of being assembled here: the isolation
    invariants live in the core. `bwrap` stays the kernel boundary — it is the
    binary AppArmor lets open an unprivileged user namespace. Absent either, we
    fall back to assembling the `bwrap` line in Python.
    """
    bwrap = shutil.which("bwrap")
    if not bwrap:
        return None
    from . import runner

    helper = runner._helper()
    return (str(helper), bwrap) if helper is not None else None


# ---------------------------------------------------------------------------
#  Safety net for when there is no bwrap
# ---------------------------------------------------------------------------

# Destructive commands pointed at an absolute path or at ~.
_DANGEROUS = re.compile(
    r"""
    \b(rm|rmdir|mv|dd|shred|truncate|chmod|chown|mkfs|ln)\b   # command
    [^;&|\n]*?                                                 # options
    (?:
        # An absolute path or ~, preceded by a space OR a `=`. The `=` is
        # needed to catch `dd of=/dev/sda`, which escaped the first version of
        # this pattern — a test caught it. `/tmp/` is no longer excluded: in
        # REDIRECTED the /tmp is shared with other sessions and an
        # `rm -rf /tmp/...` deletes their scratch (V5 of the attacks).
        [\s=](?:~|/(?!dev/null|proc/|sys/))
      | [\s=]\$HOME\b
    )
    """,
    re.VERBOSE,
)

# A redirection write (`>`/`>>`) to an absolute path or ~, needing none of the
# commands in the list above — it was V4's worst hole: an `echo x >
# /home/.../.bashrc` or `> /home/.../.ssh/authorized_keys` passed whole.
# `> /dev/null`, `2>/dev/null`, `>&2` and `>/dev/stdout` are left out.
#: The target is required to really be a path (at least one character after),
#: otherwise a literal `> /` inside a `sed 's/^/> /'` was taken for a redirection
#: — a test with the 50 solutions caught that false positive.
_REDIRECAO = re.compile(
    r">>?\s*['\"]?"
    r"(?:~[^\s;&|]|\$HOME\b"
    r"|/(?!dev/(?:null|std(?:out|err)|fd/)|proc/|sys/)[^\s;&|'\"])"
)

# `find` over an absolute path or ~ that deletes or runs something destructive.
# `find . -delete` (inside the sandbox) and `find . -exec cat` are not caught:
# a path from outside and a damaging action are required.
_FIND_DESTRUTIVO = re.compile(
    r"\bfind\b[^;&|\n]*?[\s](?:~|\$HOME\b|/(?!dev/|proc/|sys/))"
    r"[^;&|\n]*?\s-(?:delete\b|exec(?:dir)?\s+"
    r"(?:rm|rmdir|shred|mv|dd|truncate|chmod|chown)\b)"
)

_FORK_BOMB = re.compile(r":\s*\(\s*\)\s*\{.*\|.*&.*\}\s*;?\s*:")


@dataclass(frozen=True, slots=True)
class Refusal:
    """The answer was refused before running."""

    reason: str
    fix: str


def _recusa_fora_da_pasta(trecho: str) -> Refusal:
    """The same refusal, whether it comes from a command, a redirection or a find."""
    return Refusal(
        reason=(
            L(f"A tua resposta mexe em caminhos fora da pasta do exercício "
            f"({trecho!r}).",
                f"Your answer touches paths outside the exercise folder "
                f"({trecho!r}).")
        ),
        fix=(
            L("Os exercícios trabalham sempre na pasta actual. Usa nomes "
            "relativos, sem `/` no início e sem `~`. "
            "Instala o `bubblewrap` para o ft42 isolar a execução de verdade "
            "e deixar de precisar desta verificação.",
                "Exercises always work in the current folder. Use relative "
                "names, with no leading `/` and no `~`. Install `bubblewrap` so "
                "ft42 truly isolates execution and no longer needs this check.")
        ),
    )


def screen(answer: str) -> Refusal | None:
    """Refuses what is obviously dangerous. Only used in REDIRECTED mode.

    Deliberately conservative: it prefers refusing something harmless to letting
    an `rm -rf ~` through. In return, it always explains why, so as not to seem
    arbitrary.

    It is not a boundary, and does not pretend to be one: indirection through
    variables (`R=rm; $R -rf /`) or through interpreters
    (`python3 -c "os.remove(...)"`) is not catchable by patterns without
    refusing valid answers. What closes that is `bwrap`. What this net catches
    is the accident and the direct attack: destructive commands, redirection
    writes and `find ... -delete` outside the folder.
    """
    if _FORK_BOMB.search(answer):
        return Refusal(
            reason=L("Isto parece uma fork bomb.",
                "This looks like a fork bomb."),
            fix=L("Nenhum exercício precisa disso. Escreve a resposta ao enunciado.",
                "No exercise needs that. Write the answer to the statement."),
        )
    for padrao in (_DANGEROUS, _REDIRECAO, _FIND_DESTRUTIVO):
        match = padrao.search(answer)
        if match:
            return _recusa_fora_da_pasta(match.group(0).strip())
    return None


# ---------------------------------------------------------------------------
#  Building the command
# ---------------------------------------------------------------------------


def build_command(
    script: Path,
    workdir: Path,
    args: tuple[str, ...] = (),
    mode: Isolation | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Command and environment to run `script` with `workdir` as the working folder.

    The environment is fixed in both modes. Without that, `ls` changes format
    with colours and `sort` changes order with the locale, and the comparison
    with the oracle stops being reliable.
    """
    mode = mode or available()
    env = {
        "LC_ALL": "C",
        "LANG": "C",
        "TERM": "dumb",
        "NO_COLOR": "1",
        "COLUMNS": "80",
        "PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
    }

    if mode is Isolation.REDIRECTED:
        # `~` and `$HOME` now point inside the sandbox, so an `rm -rf ~`
        # destroys only the exercise's disposable folder.
        env["HOME"] = str(workdir)
        env["TMPDIR"] = str(workdir)
        return ["bash", str(script), *args], env

    # The environment the sandbox gets, in full. With `--clearenv` the jail
    # starts empty and receives only these, so nothing from whoever launched
    # ft42 (tokens, an SSH agent socket, LD_PRELOAD) can reach the answer —
    # whether or not the caller remembered to run with a clean environment.
    dentro = {**env, "HOME": str(workdir), "TMPDIR": str(workdir)}

    native = _native()
    if native is not None:
        helper, bwrap = native
        command = [helper, "--jail"]
        if _seccomp_on():
            command.append("--seccomp")
        command += [
            "--bwrap", bwrap,
            "--clearenv",
            "--rw", str(workdir),
            "--ro-bind", str(script), "/tmp/resposta.sh",
            "--chdir", str(workdir),
        ]
        for key, value in dentro.items():
            command += ["--setenv", f"{key}={value}"]
        command += ["--", "bash", "/tmp/resposta.sh", *args]
        return command, env

    command = ["bwrap"]
    for path in _SYSTEM_PATHS:
        source = Path(path)
        if not source.exists():
            continue
        if source.is_symlink():
            # On Ubuntu, /bin and /lib are links into /usr. Mounting them as
            # folders fails; the link is recreated.
            command += ["--symlink", str(source.readlink()), path]
        else:
            command += ["--ro-bind", path, path]

    command += [
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        # The working folder is the ONLY writable thing.
        "--bind", str(workdir), str(workdir),
        "--ro-bind", str(script), "/tmp/resposta.sh",
        "--chdir", str(workdir),
        "--clearenv",          # empty the environment, then set only `dentro`
    ]
    for key, value in dentro.items():
        command += ["--setenv", key, value]
    command += [
        "--unshare-all",       # no network, no pids, no system IPC
        "--die-with-parent",   # ft42 dies, this dies with it
        "--new-session",       # prevents terminal tricks
        "bash", "/tmp/resposta.sh", *args,
    ]
    return command, env


def envolve(
    argv: list[str],
    gravavel: Path,
    so_leitura: tuple[Path, ...] = (),
    mode: Isolation | None = None,
    extra_env: dict[str, str] | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Any command (not just a bash script), isolated.

    It is what runs a project's `make`, the test binaries and the Python
    examples: code that may be someone else's. The system comes in read-only,
    with no network, and `gravavel` (the project copy) is the only writable
    folder. `so_leitura` adds folders to read (the Python packages installed
    with `--user`, for example).

    Without `bwrap`, what is left is what there is: the clean environment and
    `HOME` inside the copy.

    `extra_env` are the caller's own variables (`ASAN_OPTIONS`, ...). With
    `--clearenv` the sandbox only sees what is passed with `--setenv`, so they
    must go through here: set on the outer process they never reach the
    program, and ASan ran with its defaults (leak detection on, no memory cap).
    """
    mode = mode or available()
    gravavel = Path(gravavel).resolve()
    env = {
        "LC_ALL": "C.UTF-8",
        "LANG": "C.UTF-8",
        "TERM": "dumb",
        "NO_COLOR": "1",
        "PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(gravavel),
        "TMPDIR": str(gravavel),
    }
    env.update(extra_env or {})
    if mode is Isolation.REDIRECTED:
        return list(argv), env

    native = _native()
    if native is not None:
        helper, bwrap = native
        command = [helper, "--jail"]
        if _seccomp_on():
            command.append("--seccomp")
        command += ["--bwrap", bwrap, "--clearenv"]
        for key, value in env.items():
            command += ["--setenv", f"{key}={value}"]
        for extra in so_leitura:
            extra = Path(extra).resolve()
            if extra.exists() and not str(extra).startswith(_SYSTEM_PATHS):
                command += ["--ro", str(extra)]
        command += [
            "--rw", str(gravavel),
            "--chdir", str(gravavel),
            "--", *argv,
        ]
        return command, env

    command = ["bwrap"]
    for path in _SYSTEM_PATHS:
        source = Path(path)
        if not source.exists():
            continue
        if source.is_symlink():
            command += ["--symlink", str(source.readlink()), path]
        else:
            command += ["--ro-bind", path, path]
    command += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    for extra in so_leitura:
        extra = Path(extra).resolve()
        if extra.exists() and not str(extra).startswith(_SYSTEM_PATHS):
            command += ["--ro-bind", str(extra), str(extra)]
    command += [
        "--bind", str(gravavel), str(gravavel),
        "--chdir", str(gravavel),
        "--clearenv",
    ]
    for key, value in env.items():
        command += ["--setenv", key, value]
    command += [
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        *argv,
    ]
    return command, env


def describe() -> str:
    """A single line for `ft42 doctor`."""
    mode = available()
    if mode.is_real:
        base = L("execução isolada pelo kernel (bwrap): o teu sistema está protegido",
            "execution isolated by the kernel (bwrap): your system is protected")
        if _native() is not None:
            extra = L(", supervisionada pelo núcleo nativo ft42-jail",
                ", supervised by the native ft42-jail core")
            if _seccomp_on():
                extra += L(" com seccomp", " with seccomp")
            return base + extra
        return base
    if shutil.which("bwrap"):
        # The binary is there but the probe failed: isolation is really off,
        # and saying otherwise would be the dangerous lie.
        return (
            L("execução NÃO isolada: o `bubblewrap` está instalado mas não "
            "consegue isolar neste sistema (provavelmente os namespaces de "
            "utilizador estão restritos — no Ubuntu pelo AppArmor). A rede de "
            "segurança por padrões está activa, mas não é uma fronteira. Vê "
            "`kernel.apparmor_restrict_unprivileged_userns` e o perfil "
            "`bwrap-userns-restrict`.",
                "execution NOT isolated: `bubblewrap` is installed but cannot "
                "isolate on this system (unprivileged user namespaces are "
                "likely restricted — on Ubuntu, by AppArmor). The pattern "
                "safety net is active, but it is not a boundary. Check "
                "`kernel.apparmor_restrict_unprivileged_userns` and the "
                "`bwrap-userns-restrict` profile.")
        )
    return (
        L("execução NÃO isolada: instala o `bubblewrap` "
        "(`sudo apt install bubblewrap`) para o ft42 proteger o teu sistema",
            "execution NOT isolated: install `bubblewrap` "
            "(`sudo apt install bubblewrap`) so ft42 can protect your system")
    )
