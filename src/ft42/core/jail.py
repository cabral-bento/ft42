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

In this mode the answer could also end every process of the person (`kill -9
-1`, `pkill`). The direct forms are refused by their text, and on Linux the
kernel holds the signal however it is written (`signal_fence`). Files and
network stay as open as before.
"""

from __future__ import annotations

from . import guarda
from .ferramentas import comando
from .idioma import L

import ast
import errno
import os
import re
import shutil
import struct
import subprocess
import sys
import warnings
from collections.abc import Callable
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


#: What the box's own folders may hold. They are memory: with no size, an
#: answer that wrote file after file in `/tmp` took half of the machine's.
_TMP_BYTES = 256 * 1024 ** 2
_SHM_BYTES = 64 * 1024 ** 2

#: Everything in the box that is memory gets a cap, or is closed: the root and
#: `/dev` are `tmpfs` of bwrap's own, and were writable. `/dev/shm` stays, for
#: semaphores and shared memory.
_TETO_PASTAS = ("--size", str(_TMP_BYTES), "--tmpfs", "/tmp",
                "--size", str(_SHM_BYTES), "--tmpfs", "/dev/shm")
_TETO_FECHA = ("--remount-ro", "/dev", "--remount-ro", "/")


@lru_cache(maxsize=None)
def _can_cap(bwrap: str) -> bool:
    """Whether this `bwrap` knows `--size`. Without it, all is as before."""
    try:
        return subprocess.run(
            [bwrap, "--ro-bind", "/", "/", "--dev", "/dev", *_TETO_PASTAS,
             *_TETO_FECHA, "--unshare-all", "--die-with-parent", "true"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        ).returncode == 0
    except OSError:
        return False


#: The most processes and threads an answer may have in the box, all told. The
#: exercise that asks for most is `philosophers`, with 200 threads.
_PROCESSOS = 1024


#: What the probe of the cap found out for sure, by `bwrap`.
_SEM_TETO: dict[str, str] = {}


def _porque_sem_teto(bwrap: str) -> str:
    """Why the box cannot have a cap on its processes: `prlimit` is missing,
    the count is of `todos`, it is not known `agora`. Empty if it can.

    The kernel counts `RLIMIT_NPROC` by user, and since Linux 5.14 separately in
    each user namespace: set *inside* the box, it counts only the box. Where it
    counts every process of the person, a right answer would fail for what else
    is open, so it is not set. The probe tells them apart: inside there are
    three, and outside at least six (ft42, whoever launched it, two `bwrap`).

    For the same reason there is no such cap without the box.
    """
    if bwrap in _SEM_TETO:
        return _SEM_TETO[bwrap]

    def corre(*teto: str) -> bool:
        try:
            return subprocess.run(
                [bwrap, "--ro-bind", "/", "/", "--dev", "/dev",
                 "--unshare-all", "--die-with-parent", *teto,
                 "sh", "-c", "true & wait"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ).returncode == 0
        except OSError:
            return False

    if shutil.which("prlimit", path=CAMINHO) is None:
        porque = "prlimit"
    elif corre(*_com_teto(5)):
        porque = ""
    elif corre():
        porque = "todos"
    else:
        #: Not even without the cap: the machine is full, and that passes.
        return "agora"
    _SEM_TETO[bwrap] = porque
    return porque


def _com_teto(quantos: int) -> tuple[str, ...]:
    return ("prlimit", f"--nproc={quantos}", "--")


def _teto_processos(bwrap: str) -> tuple[str, ...]:
    """What goes before the answer's command to cap its processes, or nothing."""
    return () if _porque_sem_teto(bwrap) else _com_teto(_PROCESSOS)


#: What runs the answer in the box. `bwrap` ends with it, and the box with that:
#: this gives what the answer left `guarda.FOLGA` to end by itself, as there is
#: with no box. A signal to the whole group is not for it, and what a shell says
#: of an answer that crashed is not the answer's. In `/proc` are the box's
#: process 1, this, and the `sleep` that counts the time.
#:
#: It is not process 1 itself: AppArmor takes `--die-with-parent` from what
#: `bwrap` executes, and the box would outlive its guard.
_COM_FOLGA = f"""trap : HUP INT QUIT PIPE ALRM TERM USR1 USR2
exec 3>&2 2>/dev/null
(exec 2>&3 3>&-; exec "$@")
fim=$?
set -- /proc/[0-9]*
[ $# = 2 ] && exit $fim
sleep {guarda.FOLGA} &
while sleep 0.01; set -- /proc/[0-9]*; [ $# -gt 3 ] && [ -d /proc/$! ]
do :; done
exit $fim"""


def _comando(bwrap: str, argv: list[str], *, primeiro: bool = False
             ) -> list[str]:
    """How the box runs `argv`: as its process 1, or with the time above."""
    como = ("--as-pid-1",) if primeiro else ("sh", "-c", _COM_FOLGA, "sh")
    return [*como, *_teto_processos(bwrap), *argv]


#: The only programs an answer finds, in the box and out of it.
CAMINHO = "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"


def _pastas(bwrap: str, montagens: list[str], *, nativo: bool) -> list[str]:
    """The box's `/tmp`, with `montagens` (the binds) on top of it.

    For `ft42-jail` these go after its `--`: it hands what is there to `bwrap`
    as it comes, after its own, so the binaries already out there get the caps
    too. Its `/tmp` stays under this one, and so the binds are made again.
    """
    if _can_cap(bwrap):
        return [*_TETO_PASTAS, *montagens, *_TETO_FECHA]
    return [] if nativo else ["--tmpfs", "/tmp", *montagens]


def chega_a(programa: str) -> bool:
    """Whether an answer can run `programa`. A link out of the folders the box
    mounts (`/snap`) is there outside, and broken inside."""
    onde = shutil.which(programa, path=CAMINHO)
    return onde is not None and (
        not available().is_real
        or os.path.realpath(onde).startswith(_SYSTEM_PATHS))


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

# ---------------------------------------------------------------------------
#  Signals that reach every process of the person
# ---------------------------------------------------------------------------
#
# `kill -9 -1` and `pkill` end every process of the user, which closes the
# whole session. Under `bwrap` they only see the box; without it there are two
# nets, and neither is a boundary:
#
# - the **fence** (`signal_fence`), set by the kernel on the answer's process.
#   It does not depend on how the signal is written, but it needs Linux;
# - the **text** below, which explains the refusal before running. It reads the
#   direct forms only. `K=kill; $K -9 -1`, a script the answer writes and then
#   runs, `perl -e` or a C `pid` that happens to be -1 all get past it.
#
# The text errs towards letting through: a quoted sentence, a comment or
# `kill $pid` being refused would be a wrong verdict on a right answer.

_SHELLS = frozenset(("sh", "bash", "dash", "ksh", "zsh"))
#: Words that can stand before a command without being one.
_KEYWORDS = frozenset(("if", "then", "elif", "else", "do", "while", "until",
                       "!", "{"))
#: Commands that run the command they receive. `shell` is make's `$(shell …)`.
_WRAPPERS = frozenset(("sudo", "exec", "command", "builtin", "env", "nohup",
                       "nice", "setsid", "time", "timeout", "xargs", "shell"))
#: Nested `$(…)`, quotes and `bash -c` are followed down to here.
_MAX_DEPTH = 20

_HEREDOC = re.compile(r"<<-?[ \t]*(?:\\|(['\"]))?([^\s'\"\\;|&<>()]+)\1?")
_REDIRECT = re.compile(r"&?[<>]+[&|]?")


def _shell_commands(text: str) -> list[list[str]]:
    """The simple commands in `text`, each as its list of words.

    A small reader and not a shell: it knows quotes, comments, here-documents,
    redirections and `$(…)`, which is what tells `kill -9 -1` from
    `echo "kill -9 -1"`. A Makefile goes through it too, recipes included.
    """
    commands: list[list[str]] = []
    endless: list[str] = []
    size = len(text)

    def nested(i: int, depth: int) -> int:
        """Where a `$(…)` or a backtick that starts at `i` ends, or `i`."""
        if depth < _MAX_DEPTH:
            if text.startswith("$(", i):
                return read(i + 2, ")", depth + 1)
            if text[i] == "`":
                return read(i + 1, "`", depth + 1)
        return i

    def quoted(i: int, depth: int) -> tuple[str, int]:
        """What is inside double quotes: text, except for the `$(…)`."""
        piece = ""
        while i < size and text[i] != '"':
            end = nested(i, depth)
            if end == i:
                if text[i] == "\\":
                    i += 1
                end = i + 1
            piece += text[i:end]
            i = end
        return piece, i + 1

    def read(i: int, stop: str, depth: int, data: bool = False) -> int:
        words: list[str] = []
        word: str | None = None
        target = False          # the next word is a redirection's file
        heredocs: list[str] = []

        def end_word() -> None:
            nonlocal word, target
            if word is not None:
                if not target:
                    words.append(word)
                word, target = None, False

        def end_command() -> None:
            nonlocal target
            end_word()
            if words and not data:
                commands.append(words[:])
            words.clear()
            target = False

        while i < size:
            c = text[i]
            if c == stop:
                end_command()
                return i + 1
            end = nested(i, depth)
            if end > i:
                word = (word or "") + text[i:end]
                i = end
            elif c == "\\":
                if text[i + 1:i + 2] != "\n":
                    word = (word or "") + text[i + 1:i + 2]
                i += 2
            elif c == "'" and text.find("'", i + 1) > 0:
                end = text.find("'", i + 1)
                word = (word or "") + text[i + 1:end]
                i = end + 1
            elif c == '"':
                piece, i = quoted(i + 1, depth)
                word = (word or "") + piece
            elif c == "#" and word is None:
                end = text.find("\n", i)
                i = size if end < 0 else end
            elif c == "\n":
                end_command()
                i += 1
                for mark in heredocs:
                    #: Each one with no end is a search to the end of the text.
                    if len(endless) == _MAX_DEPTH:
                        break
                    body = re.compile(
                        rf"^[ \t]*{re.escape(mark)}[ \t]*$", re.M
                    ).search(text, i)
                    if body:
                        i = body.end()
                    else:
                        endless.append(mark)
                heredocs.clear()
            elif c in "<>" or text.startswith("&>", i):
                if word is not None and word.isascii() and word.isdigit():
                    word = None     # the 2 of `2>`
                end_word()
                here = None if text.startswith("<<<", i) \
                    else _HEREDOC.match(text, i)
                if here:
                    # Fed to a shell, the body is code and stays to be read.
                    if not (words and words[0] in _SHELLS):
                        heredocs.append(here[2])
                    i = here.end()
                else:
                    i = _REDIRECT.match(text, i).end()
                    target = True
            elif c == "(" and depth < _MAX_DEPTH:
                # `names=(kill pkill)` is a list of words, not a command.
                array = word is not None and word.endswith("=")
                if not array:
                    end_command()
                i = read(i + 1, ")", depth + 1, data=array)
            elif c in ";|&()":
                end_command()
                i += 1
            elif c.isspace():
                end_word()
                i += 1
            else:
                word = (word or "") + c
                i += 1
        end_command()
        return size

    read(0, "", 0)
    return commands


def _kill_all_in_words(words: list[str], depth: int) -> str:
    """The command, if it signals processes it did not start; else empty."""
    words = list(words)
    head, piped = "", False
    while words:
        head = words[0].lstrip("@-+")       # a recipe's `@`, `-` and `+`
        if not head or head in _KEYWORDS or re.match(r"\w+=.", head):
            words.pop(0)
        elif head in _WRAPPERS:
            piped = piped or head == "xargs"
            words.pop(0)
            # `command -v pkill` asks where it is; it does not run it.
            while head != "command" and words and re.match(r"-|\d", words[0]):
                words.pop(0)
        else:
            break
    if not words:
        return ""
    name, args = head.rsplit("/", 1)[-1], words[1:]

    if name in _SHELLS:
        for flag, code in zip(args, args[1:]):
            if re.fullmatch(r"-\w*c", flag):
                return _kill_all_in_shell(code, depth + 1)
    elif name == "eval":
        return _kill_all_in_shell(" ".join(args), depth + 1)
    elif name == "trap":
        return _kill_all_in_shell("".join(args[:1]), depth + 1)
    elif re.fullmatch(r"python[\d.]*", name) and "-c" in args[:-1]:
        return _kill_all_in_python(args[args.index("-c") + 1], depth + 1)

    everyone = name == "killall5"
    if name in ("pkill", "killall"):
        everyone = bool(args) and args[0] not in (
            "-l", "--list", "-V", "--version", "-h", "--help")
    elif name == "kill" and args and args[0] not in ("-l", "-L", "--list",
                                                     "--table"):
        # The first option is the signal: `kill -1 $pid` sends a HUP to one
        # process, and only a -1 after it is «everyone». `xargs` adds the pids.
        if args[0] in ("-s", "-n", "--signal"):
            args = args[2:]
        elif args[0].startswith("-") and args[0] != "--" \
                and (piped or len(args) > 1):
            args = args[1:]
        everyone = any(re.fullmatch(r"-0*1", a) for a in args)
    return " ".join([name, *words[1:]]) if everyone else ""


def _kill_all_in_shell(text: str, depth: int = 0) -> str:
    if depth > _MAX_DEPTH or "kill" not in text:
        return ""
    for words in _shell_commands(text):
        found = _kill_all_in_words(words, depth)
        if found:
            return found
    return ""


_C_STRING = r'"(?:\\.|[^"\\\n])*"'
_C_TOKEN = re.compile(
    rf"//[^\n]*|/\*.*?(?:\*/|\Z)|{_C_STRING}|'(?:\\.|[^'\\\n])*'", re.S)
_C_SHELL = re.compile(rf"\b(?:system|popen)\s*\(\s*({_C_STRING})")
#: `killpg(1, …)` is `kill(-1, …)`: the library only changes the sign.
_C_KILL = re.compile(
    r"(?<![\w.>])(?:kill\s*\(\s*(?:\(\s*\w+\s*\)\s*)?\(?\s*-\s*1\s*\)?\s*,"
    r"|killpg\s*\(\s*1\s*,"
    r"|syscall\s*\(\s*(?:SYS|__NR)_kill\s*,\s*-\s*1\s*,)[^;\n]*")


def _kill_all_in_c(code: str) -> str:
    if "kill" not in code:
        return ""
    code = _C_TOKEN.sub(lambda m: " " if m[0][0] == "/" else m[0], code)
    for call in _C_SHELL.finditer(code):
        found = _kill_all_in_shell(re.sub(r"\\(.)", r"\1", call[1][1:-1]))
        if found:
            return found
    match = _C_KILL.search(_C_TOKEN.sub('""', code))
    return match[0].strip() if match else ""


#: What each call receives: a pid, a group, or a command.
_PY_KILL = {"os.kill": -1, "posix.kill": -1, "os.killpg": 1, "posix.killpg": 1}
_PY_COMMAND = re.compile(
    r"(?:os|posix)\.(?:system|popen)|subprocess\.(?:run|call|check_call"
    r"|check_output|Popen|getoutput|getstatusoutput)")


def _kill_all_in_python(code: str, depth: int = 0) -> str:
    if depth > _MAX_DEPTH or "kill" not in code:
        return ""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            nodes = list(ast.walk(ast.parse(code)))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return ""       # it does not run either: Python says why
    names: dict[str, str] = {}      # what each imported name stands for
    for node in nodes:
        if isinstance(node, ast.Import):
            names.update((a.asname or a.name, a.name) for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.update((a.asname or a.name, f"{node.module}.{a.name}")
                         for a in node.names)
    for node in nodes:
        if not isinstance(node, ast.Call) or not node.args:
            continue
        func = node.func
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            called = f"{names.get(func.value.id)}.{func.attr}"
        elif isinstance(func, ast.Name):
            called = names.get(func.id, "")
        else:
            continue
        try:
            first = ast.literal_eval(node.args[0])
        except (ValueError, TypeError, SyntaxError, RecursionError,
                MemoryError):
            continue
        found = ""
        if called in _PY_KILL and first == _PY_KILL[called]:
            found = f"{called}({first}, …)"
        elif _PY_COMMAND.fullmatch(called):
            if isinstance(first, str):
                found = _kill_all_in_shell(first, depth + 1)
            elif isinstance(first, (list, tuple)):
                found = _kill_all_in_words([str(w) for w in first], depth + 1)
        if found:
            return found
    return ""


def _how_to_isolate() -> str:
    """What is missing for the answer to be evaluated on this machine."""
    if shutil.which("bwrap"):
        return L("O `bubblewrap` está instalado mas não consegue isolar neste "
                 "sistema: o `ft42 doctor` diz porquê. Com ele a funcionar, a "
                 "resposta corre isolada e é avaliada.",
                 "`bubblewrap` is installed but cannot isolate on this system: "
                 "`ft42 doctor` says why. Once it works, the answer runs "
                 "isolated and is evaluated.",
                 "`bubblewrap` est installé mais ne peut pas isoler sur ce "
                 "système : `ft42 doctor` dit pourquoi. Une fois qu'il "
                 "fonctionne, la réponse tourne isolée et est évaluée.")
    instala = comando(["bwrap"])
    return L(f"Instala o `bubblewrap` (`{instala}`) e "
             "submete outra vez: com ele a resposta corre isolada e é "
             "avaliada.",
             f"Install `bubblewrap` (`{instala}`) and submit "
             "again: with it the answer runs isolated and is evaluated.",
             f"Installe `bubblewrap` (`{instala}`) et soumets "
             "à nouveau : avec lui la réponse tourne isolée et est évaluée.")


def _refuse_signal(found: str) -> Refusal:
    if len(found) > 60:
        found = found[:57] + "..."
    return Refusal(
        reason=L(f"A tua resposta não foi avaliada, e isto não é um chumbo: "
                 f"`{found}` atinge processos que não são do exercício e, sem "
                 f"isolamento, podia fechar-te a sessão.",
                 f"Your answer was not evaluated, and this is not a fail: "
                 f"`{found}` reaches processes outside the exercise and, "
                 f"without isolation, could close your session.",
                 f"Ta réponse n'a pas été évaluée, et ce n'est pas un échec : "
                 f"`{found}` atteint des processus hors de l'exercice et, sans "
                 f"isolation, pourrait fermer ta session."),
        fix=_how_to_isolate(),
    )


def screen(answer: str, language: str = "shell") -> Refusal | None:
    """Refuses what is obviously dangerous. Only used in REDIRECTED mode.

    `language` is "shell" (Makefiles included), "c" or "python". In the last
    two only the signals are looked at: the other patterns are shell syntax.

    Deliberately conservative: it prefers refusing something harmless to letting
    an `rm -rf ~` through. In return, it always explains why, so as not to seem
    arbitrary.

    It is not a boundary, and does not pretend to be one: indirection through
    variables (`R=rm; $R -rf /`) or through interpreters
    (`python3 -c "os.remove(...)"`) is not catchable by patterns without
    refusing valid answers. What closes that is `bwrap`. What this net catches
    is the accident and the direct attack: destructive commands, redirection
    writes and `find ... -delete` outside the folder, and signals to everyone.
    """
    find = {"c": _kill_all_in_c, "python": _kill_all_in_python}.get(
        language, _kill_all_in_shell)
    found = find(answer)
    if found:
        return _refuse_signal(found)
    if language != "shell":
        return None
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
#  The fence: the kernel, and not the text, holds the signals
# ---------------------------------------------------------------------------

#: By machine: the name the kernel gives a seccomp filter for the architecture,
#: and the number of `kill`.
_KILL_CALL = {"x86_64": (0xC000003E, 62), "aarch64": (0xC00000B7, 129)}
_PR_SET_SECCOMP, _PR_SET_NO_NEW_PRIVS = 22, 38
#: Landlock's calls have the same numbers on every architecture.
_LANDLOCK_CREATE, _LANDLOCK_RESTRICT = 444, 446


def _build_fence() -> Callable[[], bool] | None:
    """The function that closes the fence on the process that calls it.

    Everything is prepared here because it runs between the fork and the exec,
    where it only makes the system calls. Two rules, which the answer's
    children inherit and nobody can take off:

    - seccomp: `kill(-1, …)` gives EPERM, whatever wrote it;
    - Landlock, from Linux 6.12 on: signals only reach the answer's own
      processes, so `pkill` finds the others and cannot touch them.

    ptrace is left alone: LeakSanitizer needs it.
    """
    call = _KILL_CALL.get(os.uname().machine)
    if not sys.platform.startswith("linux") or call is None:
        return None
    try:
        import ctypes

        libc = ctypes.CDLL(None)
        prctl, syscall = libc.prctl, libc.syscall
    except (ImportError, OSError, AttributeError):
        return None
    prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    syscall.argtypes = [ctypes.c_long] + [ctypes.c_ulong] * 3
    syscall.restype = ctypes.c_long

    arch, kill = call
    code = b"".join(struct.pack("=HBBI", *step) for step in (
        (0x20, 0, 0, 4),                # the architecture
        (0x15, 0, 5, arch),             # another one: allow
        (0x20, 0, 0, 0),                # the call's number
        (0x15, 0, 3, kill),             # not kill: allow
        (0x20, 0, 0, 16),               # its pid (the low half; both are LE)
        (0x15, 0, 1, 0xFFFFFFFF),       # not -1: allow
        (0x06, 0, 0, 0x00050000 | errno.EPERM),
        (0x06, 0, 0, 0x7FFF0000),       # allow
    ))
    steps = ctypes.create_string_buffer(code, len(code))
    program = ctypes.create_string_buffer(
        struct.pack("@HP", len(code) // 8, ctypes.addressof(steps)))
    #: No file rules and no network rules; only «signals stay inside».
    scope = ctypes.create_string_buffer(struct.pack("=QQQ", 0, 0, 1 << 1), 24)
    scoped = syscall(_LANDLOCK_CREATE, 0, 0, 1) >= 6     # asks the version

    def fence() -> bool:
        prctl(_PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)
        if scoped:
            rules = syscall(_LANDLOCK_CREATE, ctypes.addressof(scope), 24, 0)
            if rules >= 0:
                syscall(_LANDLOCK_RESTRICT, rules, 0, 0)
        # `steps` is named so that it lives as long as the pointer to it.
        return bool(steps) and prctl(
            _PR_SET_SECCOMP, 2, ctypes.addressof(program), 0, 0) == 0

    return fence


@lru_cache(maxsize=None)
def signal_fence() -> Callable[[], bool] | None:
    """The fence for `preexec_fn`, or `None` where the kernel does not have it.

    Probed once, on a `true`, for the same reason as `_can_isolate`: an old
    kernel or a container can refuse it, and then it must not be counted on.
    """
    fence = _build_fence()
    if fence is None:
        return None

    def probe() -> None:
        if not fence():
            raise OSError

    try:
        subprocess.run(["true"], preexec_fn=probe, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return fence


def unfenced_kill() -> Refusal | None:
    """The refusal for a C exercise that allows `kill`, where nothing holds it.

    Reading the source is not enough there: after a failed `fork`, an innocent
    `kill(pid, SIGKILL)` is `kill(-1, SIGKILL)`.
    """
    if available().is_real or signal_fence() is not None:
        return None
    return Refusal(
        reason=L("A tua resposta não foi avaliada, e isto não é um chumbo: "
                 "este exercício usa `kill`, e aqui nada impede um `pid` a -1 "
                 "de te fechar a sessão.",
                 "Your answer was not evaluated, and this is not a fail: this "
                 "exercise uses `kill`, and nothing here stops a `pid` of -1 "
                 "from closing your session.",
                 "Ta réponse n'a pas été évaluée, et ce n'est pas un échec : "
                 "cet exercice utilise `kill`, et rien ici n'empêche un `pid` "
                 "à -1 de fermer ta session."),
        fix=_how_to_isolate(),
    )


# ---------------------------------------------------------------------------
#  Building the command
# ---------------------------------------------------------------------------


def build_command(
    script: Path,
    workdir: Path,
    args: tuple[str, ...] = (),
    mode: Isolation | None = None,
    *,
    programa: tuple[str, ...] = ("bash",),
    la_dentro: str = "/tmp/resposta.sh",
    primeiro: bool = False,
) -> tuple[list[str], dict[str, str]]:
    """Command and environment to run `script` with `workdir` as the working folder.

    `programa` runs it, and `la_dentro` is where the box has it. `primeiro`
    makes it the box's process 1, for `cena.py`; only with isolation.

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
        "PATH": CAMINHO,
    }

    if mode is Isolation.REDIRECTED:
        # `~` and `$HOME` now point inside the sandbox, so an `rm -rf ~`
        # destroys only the exercise's disposable folder.
        env["HOME"] = str(workdir)
        env["TMPDIR"] = str(workdir)
        return [*programa, str(script), *args], env

    # The environment the sandbox gets, in full. With `--clearenv` the jail
    # starts empty and receives only these, so nothing from whoever launched
    # ft42 (tokens, an SSH agent socket, LD_PRELOAD) can reach the answer —
    # whether or not the caller remembered to run with a clean environment.
    dentro = {**env, "HOME": str(workdir), "TMPDIR": str(workdir)}

    #: The working folder is the ONLY thing of the person's that is writable.
    montagens = ["--bind", str(workdir), str(workdir),
                 "--ro-bind", str(script), la_dentro]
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
            "--ro-bind", str(script), la_dentro,
            "--chdir", str(workdir),
        ]
        for key, value in dentro.items():
            command += ["--setenv", f"{key}={value}"]
        command += ["--", *_pastas(bwrap, montagens, nativo=True),
                    *_comando(bwrap, [*programa, la_dentro, *args],
                              primeiro=primeiro)]
        return command, env

    bwrap = shutil.which("bwrap") or "bwrap"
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
        *_pastas(bwrap, montagens, nativo=False),
        "--chdir", str(workdir),
        "--clearenv",          # empty the environment, then set only `dentro`
    ]
    for key, value in dentro.items():
        command += ["--setenv", key, value]
    command += [
        "--unshare-all",       # no network, no pids, no system IPC
        "--die-with-parent",   # ft42 dies, this dies with it
        "--new-session",       # prevents terminal tricks
        *_comando(bwrap, [*programa, la_dentro, *args], primeiro=primeiro),
    ]
    return command, env


def envolve(
    argv: list[str],
    gravavel: Path,
    so_leitura: tuple[Path, ...] = (),
    mode: Isolation | None = None,
    extra_env: dict[str, str] | None = None,
    cwd: Path | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Any command (not just a bash script), isolated.

    It is what runs a project's `make`, the test binaries and the Python
    examples: code that may be someone else's. The system comes in read-only,
    with no network, and `gravavel` (the project copy) is the only writable
    folder. `so_leitura` adds folders to read (the Python packages installed
    with `--user`, for example).

    `cwd` is where the command starts, inside `gravavel`, which is where it
    starts without it. It has to be said here: the one given to the outer
    process does not enter the sandbox, and `python3 ft_x.py` in `ex0/` looked
    for the file in the root.

    Without `bwrap`, what is left is what there is: the clean environment and
    `HOME` inside the copy.

    `extra_env` are the caller's own variables (`ASAN_OPTIONS`, ...). With
    `--clearenv` the sandbox only sees what is passed with `--setenv`, so they
    must go through here: set on the outer process they never reach the
    program, and ASan ran with its defaults (leak detection on, no memory cap).
    """
    mode = mode or available()
    gravavel = Path(gravavel).resolve()
    onde = Path(cwd).resolve() if cwd is not None else gravavel
    if not onde.is_relative_to(gravavel):
        onde = gravavel
    env = {
        "LC_ALL": "C.UTF-8",
        "LANG": "C.UTF-8",
        "TERM": "dumb",
        "NO_COLOR": "1",
        "PATH": CAMINHO,
        "HOME": str(gravavel),
        "TMPDIR": str(gravavel),
    }
    env.update(extra_env or {})
    if mode is Isolation.REDIRECTED:
        return list(argv), env

    leitura = [str(extra) for extra in (Path(e).resolve() for e in so_leitura)
               if extra.exists() and not str(extra).startswith(_SYSTEM_PATHS)]
    montagens = [parte for extra in leitura
                 for parte in ("--ro-bind", extra, extra)]
    montagens += ["--bind", str(gravavel), str(gravavel)]
    native = _native()
    if native is not None:
        helper, bwrap = native
        command = [helper, "--jail"]
        if _seccomp_on():
            command.append("--seccomp")
        command += ["--bwrap", bwrap, "--clearenv"]
        for key, value in env.items():
            command += ["--setenv", f"{key}={value}"]
        for extra in leitura:
            command += ["--ro", extra]
        command += [
            "--rw", str(gravavel),
            "--chdir", str(onde),
            "--", *_pastas(bwrap, montagens, nativo=True),
            *_comando(bwrap, argv),
        ]
        return command, env

    bwrap = shutil.which("bwrap") or "bwrap"
    command = ["bwrap"]
    for path in _SYSTEM_PATHS:
        source = Path(path)
        if not source.exists():
            continue
        if source.is_symlink():
            command += ["--symlink", str(source.readlink()), path]
        else:
            command += ["--ro-bind", path, path]
    command += ["--proc", "/proc", "--dev", "/dev",
                *_pastas(bwrap, montagens, nativo=False)]
    command += [
        "--chdir", str(onde),
        "--clearenv",
    ]
    for key, value in env.items():
        command += ["--setenv", key, value]
    command += [
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        *_comando(bwrap, argv),
    ]
    return command, env


def describe() -> str:
    """A single line for `ft42 doctor`."""
    from . import runner

    mode = available()
    if mode.is_real:
        base = L("execução isolada pelo kernel (bwrap): o teu sistema está protegido",
            "execution isolated by the kernel (bwrap): your system is protected")
        native = _native()
        if native is not None and not runner.helper_serve(Path(native[0])):
            base += L("; o `ft42-jail` que tens é de outra versão, e quem "
                      "vigia as respostas é o Python",
                      "; the `ft42-jail` you have is of another version, and "
                      "Python watches the answers",
                      " ; ton `ft42-jail` est d'une autre version, et c'est "
                      "Python qui surveille les réponses")
        elif native is not None:
            extra = L(", supervisionada pelo núcleo nativo ft42-jail",
                ", supervised by the native ft42-jail core")
            if _seccomp_on():
                extra += L(" com seccomp", " with seccomp")
            base += extra
        bwrap = shutil.which("bwrap") or "bwrap"
        porque = _porque_sem_teto(bwrap)
        if porque:
            base += L("; mas sem limite ao número de processos: ",
                      "; but with no limit on the number of processes: ",
                      " ; mais sans limite au nombre de processus : ") + {
                "prlimit": L(
                    "falta o programa `prlimit` (pacote `util-linux`)",
                    "the program `prlimit` is missing (package `util-linux`)",
                    "il manque le programme `prlimit` (paquet `util-linux`)"),
                "todos": L(
                    "este sistema conta-os todos juntos, os teus e os da "
                    "resposta",
                    "this system counts them all together, yours and the "
                    "answer's",
                    "ce système les compte tous ensemble, les tiens et ceux "
                    "de la réponse"),
                "agora": L("agora não o consegui experimentar",
                           "it could not be tried right now",
                           "je n'ai pas pu l'essayer maintenant"),
            }[porque]
        if not _can_cap(bwrap):
            base += L("; mas o `/tmp` da caixa não tem limite de espaço: isso "
                      "pede o `bubblewrap` 0.7 ou mais novo",
                      "; but the box's `/tmp` has no space limit: that needs "
                      "`bubblewrap` 0.7 or newer",
                      " ; mais le `/tmp` de la boîte n'a pas de limite "
                      "d'espace : il faut `bubblewrap` 0.7 ou plus récent")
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
    instala = comando(["bwrap"])
    return (
        L("execução NÃO isolada: instala o `bubblewrap` "
        f"(`{instala}`) para o ft42 proteger o teu sistema",
            "execution NOT isolated: install `bubblewrap` "
            f"(`{instala}`) so ft42 can protect your system")
    )
