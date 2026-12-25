"""Nothing of an answer outlives its verdict, nor ft42.

    ft42 --- guard --- answer (leads its own session and group)
                          `--- whatever it starts, `setsid` or not

The guard is `ft42-jail`, or, without it, a fork made here (`com_guarda`). Both
follow the same steps, and `tests/test_fim_da_resposta.py` runs one table
through the two:

1. the guard is a *subreaper*: a process of the answer whose parent ends falls
   to it, and not to the system, so `setsid` and a double fork do not hide it;
2. the answer ended: its group is killed before its number is given back, and
   then what ran away from the group, until the kernel says there is none left
   (for `INSISTE` at most);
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
import subprocess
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


def _estado(pid: int) -> tuple[int, bool]:
    """The group of `pid`, and whether it still runs; group 0 if it is gone.

    A program whose `main` ends in `pthread_exit` is a zombie by its state with
    its other threads running: it only ended when there is one thread left.
    """
    try:
        with open(f"/proc/{pid}/stat", "rb") as ficheiro:
            estado, _pai, grupo = ficheiro.read().rpartition(b")")[2].split()[:3]
        return int(grupo), (estado not in b"ZX"
                            or len(os.listdir(f"/proc/{pid}/task")) > 1)
    except (OSError, ValueError):
        return 0, False


def _descendentes(pid: int) -> list[int]:
    todos: list[int] = []
    por_ver = [pid]
    while por_ver:
        novos = _filhos(por_ver.pop())
        todos += novos
        por_ver += novos
    return todos


def _mata(pid: int, grupo: bool = False) -> None:
    """To the system, 0 and the group 1 are not a process nor a group: they are
    ourselves, and everything this person has open."""
    if pid <= 1:
        return
    try:
        (os.killpg if grupo else os.kill)(pid, signal.SIGKILL)
    except OSError:
        pass


def _mata_descendentes(de: int, falta: Callable[[], object]) -> None:
    """Kills what descends from `de` while `falta()`, for `INSISTE` at most.

    By groups too, and the group of one that ended already counts: a process
    that forks and ends, over and over, is another one by the time its number
    was read, and always of the same group.
    """
    ate = time.monotonic() + INSISTE
    while falta() and time.monotonic() < ate:
        for pid in _descendentes(de):
            grupo, _ = _estado(pid)
            if grupo not in (de, os.getpgrp()):
                _mata(grupo, grupo=True)
            _mata(pid)
        time.sleep(0.001)


def mata_a_resposta(guarda: int) -> None:
    """Kills the answer and its group; its guard sees to the rest."""
    for pid in _filhos(guarda):
        #: Whoever does not lead a group is not the answer, or not yet.
        if _estado(pid)[0] == pid:
            _mata(pid, grupo=True)


def acaba(guarda: subprocess.Popen) -> None:
    """Ends a guard and all that is under it, from outside, and waits for it.

    The guard does it by itself, and is the only one the kernel tells when
    nobody is left. One that does not answer is done without.
    """
    if _prctl() is not None:
        mata_a_resposta(guarda.pid)
        guarda.terminate()
        try:
            guarda.wait(INSISTE + 0.2)
            return
        except subprocess.TimeoutExpired:
            _mata_descendentes(guarda.pid, lambda: any(
                _estado(pid)[1] for pid in _descendentes(guarda.pid)))
    #: Off Linux it is the answer itself, and leads its group.
    if guarda.poll() is None and os.getpgid(guarda.pid) == guarda.pid:
        _mata(guarda.pid, grupo=True)
    guarda.kill()
    guarda.wait()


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


def morreu(status: int) -> bool:
    """Whether what `Popen` says is that the guard was killed. It never ends by
    SIGKILL of its own: of an answer that did, it gives 128 + 9."""
    return status == -signal.SIGKILL and _prctl() is not None


def com_guarda(antes: Callable[[], object] | None
               ) -> Callable[[], object] | None:
    """The `preexec_fn` that puts a guard between ft42 and the answer.

    It needs `start_new_session`. The process that `Popen` knows is the guard,
    which ends the way the answer ended (`morreu`); `antes` runs only in the answer.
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
    _mata(resposta, grupo=True)
    estado = os.waitpid(resposta, 0)[1]
    _mata_descendentes(os.getpid(), _ha_filhos)
    if not os.WIFSIGNALED(estado):
        os._exit(os.WEXITSTATUS(estado))
    sinal = os.WTERMSIG(estado)
    if sinal == signal.SIGKILL:
        os._exit(128 + sinal)
    #: What crashed was the answer, and it left its core already: without this
    #: the system would keep, and report, one of ft42.
    prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0)
    signal.signal(sinal, signal.SIG_DFL)
    os.kill(os.getpid(), sinal)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, (sinal,))


def _ha_filhos() -> bool:
    """Asks the kernel, and takes the ones that ended."""
    try:
        while os.waitpid(-1, os.WNOHANG)[0]:
            pass
        return True
    except ChildProcessError:
        return False
