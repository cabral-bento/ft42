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

Without Landlock (Linux before 5.13) the second one does not hold: a process
left alive could meddle with a check. Everything else is the same.
"""

from __future__ import annotations

import json
import os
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
        for channel, file in enumerate(files):
            os.dup2(file, channel)
        if before is not None:
            before()
        os.execvp(argv[0], argv)
    finally:
        os._exit(127)


def wait(pid: int, until: float, files: tuple = ()) -> tuple:
    """How `pid` ended: its code, and `""`, `"time"` or `"size"`.

    Every process whose parent ended falls to process 1, and stays in `/proc`
    until it is waited for: a killed service would look alive.
    """
    while True:
        try:
            who, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return 127, ""
        if any(os.fstat(file).st_size > MOST for file in files):
            return 125, "size"
        if who == pid:
            return (128 + os.WTERMSIG(status) if os.WIFSIGNALED(status)
                    else os.WEXITSTATUS(status)), ""
        if not who:
            if time.monotonic() > until:
                return 124, "time"
            time.sleep(0.005)


def told(file: int) -> str:
    return os.pread(file, MOST, 0).decode("utf-8", "replace")


def main() -> None:
    order = json.load(sys.stdin)
    hide()
    report = os.dup(1)
    seconds = order["timeout"]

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
        os.write(says, b"!" if code else b".")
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
            ready = os.read(heard, 1)
        except BlockingIOError:
            time.sleep(0.002)
    if ready != b".":
        ends(scene=told(log)[-600:] or "time", runs=[])

    runs = []
    code, how = wait(pid, time.monotonic() + seconds, (out, err))
    runs.append([code, told(out), told(err), how])
    for command in order["checks"]:
        if how:
            break
        out, err = nameless(), nameless()
        pid = start(["bash", "-c", command, "bash"], (nothing, out, err))
        code, how = wait(pid, time.monotonic() + seconds, (out, err))
        runs.append([code, told(out), told(err), how])
    ends(scene="", runs=runs)


if __name__ == "__main__":
    main()
