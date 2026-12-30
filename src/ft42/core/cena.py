"""Runs inside the box, as its process 1: the scene, the answer, the checks.

An exercise about processes needs some already running when the answer starts,
and they have to be there still when the result is looked at. So the three run
in the same box, one after the other, and ft42 cannot stand between them from
outside. This file does it. It stands alone: the host mounts it read-only and
sends the order on stdin, as JSON; the report goes out the same way.

An answer that keeps a process alive (that is often what is asked) must not
reach what judges it. Three things see to that:

- as process 1 of the box, no signal sent from inside reaches this one, and when
  it ends the kernel kills everything else;
- the scene and the answer run behind a Landlock fence, that their children
  inherit: they see each other, and cannot touch the checks nor this process;
- the text of the checks never goes through a file.

The fence needs Landlock: from Linux 5.13 on it closes `/proc`, and only from
6.12 on (its version 6) does it hold signals too. Before that, a process left
alive could meddle with a check. That only reaches somebody set on fooling
themselves, so the exercise is graded all the same.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import stat
import struct
import sys
import time

#: Of each channel of each command. Past it, it was never going to be right.
MOST = 1 << 20

SCENE, ANSWER = "/tmp/cena.sh", "/tmp/resposta.sh"


def _libc():
    import ctypes

    libc = ctypes.CDLL(None)
    libc.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    libc.syscall.argtypes = [ctypes.c_long] + [ctypes.c_ulong] * 4
    libc.syscall.restype = ctypes.c_long
    return ctypes, libc


def hide() -> None:
    """Closes this process's `/proc` to the others, and gives it a name that
    `pkill python3` does not find."""
    try:
        ctypes, libc = _libc()
    except (ImportError, OSError, AttributeError):
        return
    libc.prctl(4, 0, 0, 0, 0)                       # PR_SET_DUMPABLE
    name = ctypes.create_string_buffer(b"ft42")
    libc.prctl(15, ctypes.addressof(name), 0, 0, 0)  # PR_SET_NAME


def fence() -> None:
    """Whoever calls this, and its children, only reach each other."""
    try:
        ctypes, libc = _libc()
    except (ImportError, OSError, AttributeError):
        return
    libc.prctl(38, 1, 0, 0, 0)                      # PR_SET_NO_NEW_PRIVS
    version = libc.syscall(444, 0, 0, 1, 0)
    if version < 1:
        return
    #: A fence has to be about some right. This is moving a file to another
    #: folder, which is denied unless it is given back, as it is below; before
    #: version 2 it does not exist, and making a block device is denied anyway.
    right = 1 << 13 if version >= 2 else 1 << 11
    signals = 1 << 1 if version >= 6 else 0
    rules = ctypes.create_string_buffer(
        struct.pack("=QQQ", right, 0, signals), 24)
    ruleset = libc.syscall(444, ctypes.addressof(rules),
                           24 if version >= 6 else 8, 0, 0)
    if ruleset < 0:
        return
    if version >= 2:
        root = os.open("/", os.O_PATH | os.O_CLOEXEC)
        beneath = ctypes.create_string_buffer(struct.pack("=Qi", right, root))
        libc.syscall(445, ruleset, 1, ctypes.addressof(beneath), 0)
        os.close(root)
    libc.syscall(446, ruleset, 0, 0, 0)
    os.close(ruleset)


#: `bash ./x.sh`, as `verifica` writes it.
_SCRIPT = re.compile(r"\bbash (\.{1,2}/([\w.+-]+))")
_SHELLS = ("bash", "sh", "dash", "ksh", "mksh", "zsh", "ash")


class Missing(Exception):
    """A script asks for a program this machine does not have."""

    def __init__(self, script: str, program: str) -> None:
        super().__init__(script, program)
        self.script, self.program = script, program


def first_line(path: str) -> str:
    """Of a regular file, never through a link: opening a FIFO waits forever."""
    try:
        file = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except OSError:
        return ""
    try:
        if not stat.S_ISREG(os.fstat(file).st_mode):
            return ""
        return os.read(file, 200).split(b"\n")[0].decode("utf-8", "replace")
    finally:
        os.close(file)


def declared(path: str) -> list:
    """The program in the first line of a script, and what goes after it."""
    line = first_line(path)
    words = line[2:].split() if line.startswith("#!") else []
    if words and os.path.basename(words[0]) == "env":
        words = [w for w in words[1:] if w not in ("-S", "-i", "--")
                 and not re.match(r"\w+=", w)]
    return words


def options_of(words: list) -> list:
    """The options of a shell: `-e`, `-eu`, and `-o` with its name."""
    options = []
    for before, word in zip(words, words[1:]):
        if re.fullmatch(r"-[A-Za-z]+", word) or (
                re.fullmatch(r"-[A-Za-z]*o", before)
                and re.fullmatch(r"[a-z]+", word)):
            options.append(word)
    return options


def in_its_language(command: str, folder: str, has=shutil.which) -> str:
    """The command with each `bash ./x.sh` run by what `x.sh` says it is in.

    `echo 'a\\nb'` is not the same in `sh` and in `bash`, nor `$@` in `zsh`: a
    right script was failed by the wrong shell. Without a first line, `bash`.
    """
    def change(found) -> str:
        shown, name = found[1], found[2]
        #: `../x.sh` is run from a folder of this one: it is always here.
        path = os.path.join(folder, name)
        words = declared(path)
        if not words:
            return found[0]
        #: `#!/bin/` has no name at the end: what is there is said whole.
        program = os.path.basename(words[0]) or words[0]
        if not has(program):
            raise Missing(name, program)
        if program in _SHELLS:
            return " ".join([program, *options_of(words), shown])
        if program.startswith("python"):
            return f"{program} {shown}"
        try:
            os.chmod(path, os.stat(path).st_mode | 0o100)
        except OSError:
            return found[0]
        return shown
    return _SCRIPT.sub(change, command)


def nameless(text: str = "") -> int:
    """A file with no name, for what a command reads or writes.

    Not a pipe: a server left running would die of writing to one nobody reads.
    """
    file = os.open("/tmp", os.O_TMPFILE | os.O_RDWR | os.O_APPEND, 0o600)
    data = text.encode("utf-8", "surrogateescape")
    while data:
        data = data[os.write(file, data):]
    os.lseek(file, 0, os.SEEK_SET)
    return file


def write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", errors="surrogateescape") as file:
        file.write(text if text.endswith("\n") else text + "\n")


def start(argv: list, files: tuple, before=None) -> int:
    """Launches `argv` with `files` as its stdin, stdout and stderr."""
    pid = os.fork()
    if pid:
        return pid
    try:
        #: Ignored by Python, by this process or by whoever launched ft42
        #: (`nohup`), they would be ignored by everything started here.
        for ignored in (signal.SIGINT, signal.SIGPIPE, signal.SIGXFSZ,
                        signal.SIGHUP, signal.SIGQUIT):
            signal.signal(ignored, signal.SIG_DFL)
        for channel, file in enumerate(files):
            os.dup2(file, channel)
        if before is not None:
            before()
        os.execvp(argv[0], argv)
    finally:
        os._exit(127)


def running() -> set:
    return {name for name in os.listdir("/proc") if name.isdigit()}


def wait(pid: int, until: float, grace: float, before: set,
         files: tuple) -> tuple:
    """How `pid` ended: its code, and `""`, `"time"` or `"size"`.

    What it left may end by itself, for `grace` at most (`guarda.FOLGA`): what
    `>(tr a-z A-Z)` writes is its own. What was running `before` is not.

    Every process whose parent ended falls to process 1, and stays in `/proc`
    until it is waited for: a killed service would look alive.
    """
    ended = None
    while True:
        try:
            who, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return ended or (127, "")
        if any(os.fstat(file).st_size > MOST for file in files):
            return 125, "size"
        if who == pid:
            ended = (128 + os.WTERMSIG(status) if os.WIFSIGNALED(status)
                     else os.WEXITSTATUS(status)), ""
            until = time.monotonic() + grace
        if ended and not running() - before:
            return ended
        if not who:
            if time.monotonic() > until:
                return ended or (124, "time")
            time.sleep(0.005)


def told(file: int) -> str:
    return os.pread(file, MOST, 0).decode("utf-8", "replace")


def main() -> None:
    #: The one signal with a handler, and so the one that would reach it.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    order = json.load(sys.stdin)
    hide()
    report = os.dup(1)
    seconds, grace = order["timeout"], order["grace"]

    def ends(**said) -> None:
        data = json.dumps(said).encode()
        while data:
            data = data[os.write(report, data):]
        os._exit(0)     # and with it everything still running in the box

    nothing = os.open("/dev/null", os.O_RDONLY)
    write(SCENE, order["scene"])
    write(ANSWER, order["answer"])
    log = nameless()
    heard, says = os.pipe()

    def scene() -> None:
        fence()
        code = os.waitpid(start(["bash", SCENE], (nothing, log, log)), 0)[1]
        #: The answer does not get to read how the scene was set.
        os.unlink(SCENE)
        os.write(says, b"!" if code else " ".join(running()).encode())
        if code:
            os._exit(1)

    out, err = nameless(), nameless()
    stdin = nameless(order["stdin"]) if order["stdin"] else nothing
    pid = start(["bash", ANSWER, *order["args"]], (stdin, out, err), scene)
    os.close(says)
    os.set_blocking(heard, False)
    until = time.monotonic() + seconds
    ready = None
    while ready is None and time.monotonic() < until:
        try:
            ready = os.read(heard, MOST)
        except BlockingIOError:
            time.sleep(0.002)
    if ready in (None, b"", b"!"):
        ends(scene=told(log)[-600:] or "time", runs=[])

    runs = []
    code, how = wait(pid, time.monotonic() + seconds, grace,
                     set(ready.decode().split()), (out, err))
    runs.append(["", code, told(out), told(err), how])
    for command in order["checks"]:
        if how:
            break
        try:
            command = in_its_language(command, os.getcwd())
        except Missing as what:
            ends(scene="", runs=runs, missing=what.args)
        out, err = nameless(), nameless()
        before = running()
        pid = start(["bash", "-c", command, "bash"], (nothing, out, err))
        code, how = wait(pid, time.monotonic() + seconds, grace, before,
                         (out, err))
        runs.append([command, code, told(out), told(err), how])
    ends(scene="", runs=runs)


if __name__ == "__main__":
    main()
