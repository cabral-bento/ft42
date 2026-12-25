"""Nothing of an answer outlives its verdict, nor ft42.

    ft42 --- guard --- answer (leads its own session and group)
                          `--- whatever it starts, `setsid` or not

The guard is `ft42-jail`, or, without it, a fork made here (`com_guarda`). Both
follow the same steps, and `tests/test_fim_da_resposta.py` runs one table
through the two:

1. the guard is a *subreaper*: a process of the answer whose parent ends falls
   to it, and not to the system, so `setsid` and a double fork do not hide it;
2. the answer ended: its group is killed before its number is given back, and
   then what ran away from the group, until the kernel says there is none left;
3. the deadline, too much output, a full folder, Ctrl-C: the same, at once;
4. ft42 ended, whatever killed it: the kernel sends SIGTERM to the guard, which
   does 2. The guard ended: the kernel kills the answer.

What it does not reach, and only the box (`bwrap`) does: a program that changes
user (`sudo`), and an answer that sets out to stop its guard on a kernel with no
signal fence (before Linux 6.12). Off Linux only the group is killed.
"""

from __future__ import annotations

import os
import signal
import sys
import time
from collections.abc import Callable
from functools import lru_cache

#: The most the guard insists. Only what it may not signal takes this long.
INSISTE = 1.0

_PR_SET_PDEATHSIG, _PR_SET_DUMPABLE, _PR_SET_CHILD_SUBREAPER = 1, 4, 36


def _filhos(pid: int) -> list[int]:
    """The children of `pid`, whichever of its threads made them."""
    filhos: list[int] = []
    try:
        fios = os.listdir(f"/proc/{pid}/task")
    except OSError:
        return filhos  # it ended meanwhile
    for fio in fios:
        try:
            with open(f"/proc/{pid}/task/{fio}/children",
                      encoding="ascii") as lista:
                filhos += map(int, lista.read().split())
        except OSError:
            pass
    return filhos


def _acabou(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/stat", "rb") as estado:
            return estado.read().rpartition(b")")[2].split()[0] in b"ZX"
    except (OSError, IndexError):
        return True


def _descendentes(pid: int) -> list[int]:
    todos: list[int] = []
    por_ver = [pid]
    while por_ver:
        novos = _filhos(por_ver.pop())
        todos += novos
        por_ver += novos
    return [p for p in todos if not _acabou(p)]


def _sinal(pid: int, sinal: int) -> None:
    try:
        os.kill(pid, sinal)
    except OSError:
        pass


def mata_descendentes(pid: int) -> bool:
    """Kills everything that descends from `pid`, and not `pid` itself.

    Stopped first, and killed only when nobody new appears: a process that
    keeps starting others would be ahead of whoever kills them one by one.
    """
    ate = time.monotonic() + INSISTE
    vazias = 0
    while vazias < 2:   # one that ended while the list was read hides its own
        parados: set[int] = set()
        while novos := set(_descendentes(pid)) - parados:
            for p in novos:
                _sinal(p, signal.SIGSTOP)
            parados |= novos
            if time.monotonic() > ate:
                break
        for p in parados:
            _sinal(p, signal.SIGKILL)
        if time.monotonic() > ate:
            return False
        vazias = 0 if parados else vazias + 1
    return True


def acaba(guarda: int) -> None:
    """Kills a guard and all that is under it, from outside.

    Stopped before anything else: it can start nothing, and what loses its
    parent still falls to it, where it is seen.
    """
    _sinal(guarda, signal.SIGSTOP)
    mata_descendentes(guarda)
    try:
        if os.getpgid(guarda) == guarda != os.getpgrp():
            os.killpg(guarda, signal.SIGKILL)
    except OSError:
        pass
    _sinal(guarda, signal.SIGKILL)


@lru_cache(maxsize=None)
def _prctl() -> Callable[..., int] | None:
    if not sys.platform.startswith("linux"):
        return None
    try:
        import ctypes

        prctl = ctypes.CDLL(None).prctl
    except (ImportError, OSError, AttributeError):
        return None
    prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    return prctl


def com_guarda(antes: Callable[[], object] | None
               ) -> Callable[[], object] | None:
    """The `preexec_fn` that puts a guard between ft42 and the answer.

    It needs `start_new_session`. The process that `Popen` knows is the guard,
    which ends the way the answer ended; `antes` runs only in the answer.
    """
    prctl = _prctl()
    if prctl is None:
        return antes
    ft42 = os.getpid()

    def prepara() -> None:
        antigos = signal.pthread_sigmask(signal.SIG_BLOCK,
                                         signal.valid_signals())
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        prctl(_PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0)
        prctl(_PR_SET_PDEATHSIG, signal.SIGTERM, 0, 0, 0)
        guarda = os.getpid()
        if os.getppid() != ft42:
            os._exit(1)
        resposta = os.fork()
        if resposta:
            try:
                _guarda(resposta, prctl)
            finally:
                os._exit(1)
        os.setsid()
        prctl(_PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0, 0)
        if os.getppid() != guarda:
            os._exit(1)
        signal.pthread_sigmask(signal.SIG_SETMASK, antigos)
        if antes is not None:
            antes()

    return prepara


def _guarda(resposta: int, prctl: Callable[..., int]) -> None:
    #: The channels are the answer's: kept open here, they would never end.
    for canal in os.listdir("/proc/self/fd"):
        try:
            os.close(int(canal))
        except OSError:
            pass
    os.chdir("/")
    como = os.WEXITED | os.WNOWAIT | os.WNOHANG
    while os.waitid(os.P_PID, resposta, como) is None:
        if signal.sigwait((signal.SIGCHLD, signal.SIGTERM)) == signal.SIGTERM:
            break
    #: Not waited for yet, so its number is still its own.
    try:
        os.killpg(resposta, signal.SIGKILL)
    except OSError:
        pass
    estado = os.waitpid(resposta, 0)[1]
    try:
        while os.waitpid(-1, os.WNOHANG)[0]:
            pass
        mata_descendentes(os.getpid())
    except ChildProcessError:
        pass    # nobody left
    if not os.WIFSIGNALED(estado):
        os._exit(os.WEXITSTATUS(estado))
    sinal = os.WTERMSIG(estado)
    prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0)     # the core, if any, was the answer's
    if sinal != signal.SIGKILL:
        signal.signal(sinal, signal.SIG_DFL)
    os.kill(os.getpid(), sinal)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, (sinal,))
