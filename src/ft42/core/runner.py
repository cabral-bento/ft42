"""Process execution and compilation.

Ports to Python the primitives we validated in bash in the examshell
(`.resources/main/run.sh`, 53 exercises passing). The non-negotiable rules, all
coming from measured bugs:

1. The target binary is deleted BEFORE compiling. A `cc` that fails does not
   write the output; if a binary from a previous run is left over, the test runs
   the old binary and gives PASS to code that does not compile. It was
   examshell's false PASS.
2. The compiler's exit code is always checked. 56 of examshell's 76 testers
   never checked it.
3. The output of two programs is never compared in the same process. `ft_printf`
   uses unbuffered `write()` and `printf` uses the stdio buffer, so the blocks
   come out interleaved and the comparison gives a false negative. Measured on
   2026-11-29.
4. A timeout really kills the process, with the whole group.
"""

from __future__ import annotations

from .idioma import L

import json
import os
import resource
import shutil
import signal
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TIMEOUT = 10.0

_GiB = 1024 ** 3
_MiB = 1024 ** 2


@dataclass(frozen=True, slots=True)
class Limites:
    """Resource limits for the child process, applied with `setrlimit`.

    The output cap (`LIMITE_SAIDA`) only covers stdout/stderr. Without this, an
    answer that does `malloc` in a loop exhausts the machine's RAM, and a `dd`
    fills the disk — both before the timeout. Measured: a child allocated
    400 MiB in 0.2 s without being stopped.

    `memoria` stays `None` for AddressSanitizer binaries: ASan reserves a huge
    address space (tens of TB) and would die under a low `RLIMIT_AS`. For those,
    the memory cap is done with `hard_rss_limit_mb` in the `ASAN_OPTIONS`.
    """

    memoria: int | None = _GiB
    """RLIMIT_AS (address space), in bytes. `None` does not limit."""
    ficheiro: int | None = 256 * _MiB
    """RLIMIT_FSIZE (a file's size), in bytes. `None` does not limit."""


#: The normal profile: 1 GiB of memory, 256 MiB per file. No course exercise or
#: project comes close to this; an exhaustion attack does.
PADRAO = Limites()

#: For running a binary compiled with AddressSanitizer: no address-space limit
#: (otherwise ASan does not even start), but the file stays limited. The memory
#: cap comes from the `ASAN_OPTIONS` (`hard_rss_limit_mb`).
SEM_LIMITE_DE_MEMORIA = Limites(memoria=None)

#: The most that is kept from each channel (stdout, stderr). A `while (1)
#: printf(...)` writes hundreds of MiB per second; without a limit, ft42
#: accumulated them in memory until the timeout and could take the machine down.
#: Whoever passes this is killed, and the output is cut.
LIMITE_SAIDA = 8 * 1024 * 1024

# The real exam flags. `-std=gnu17` is deliberate: several exercises follow the
# official subject, which declares callbacks as `int (*cmp)()`. Up to C17 that
# means "unspecified parameters"; from C23 on (the gcc 14+ default) it came to
# mean `(void)`, and the linked-list exercises stopped compiling, even the
# reference solution.
CFLAGS = ("-Wall", "-Wextra", "-Werror", "-std=gnu17")
CXXFLAGS = ("-Wall", "-Wextra", "-Werror", "-std=c++98")

SANITIZE = ("-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g")


@dataclass(frozen=True, slots=True)
class Result:
    """The result of one execution."""

    status: int
    stdout: str
    stderr: str
    signal_name: str | None = None
    """The signal name (SEGV, ABRT, ...) or "TIMEOUT". None if it ended normally."""
    excedeu: bool = False
    """It wrote more than `LIMITE_SAIDA` and was stopped."""

    @property
    def timed_out(self) -> bool:
        return self.signal_name == "TIMEOUT"

    @property
    def crashed(self) -> bool:
        return self.signal_name is not None and not self.timed_out

    @property
    def ok(self) -> bool:
        return self.status == 0 and self.signal_name is None

    @property
    def diagnosis(self) -> str:
        """A human explanation of what happened, empty if it went fine."""
        if self.excedeu:
            return L(f"Escreveu mais de {LIMITE_SAIDA // 2**20} MiB e foi "
                     "parado. Normalmente é um ciclo infinito a imprimir.",
                     f"It wrote more than {LIMITE_SAIDA // 2**20} MiB and was "
                     "stopped. Usually an infinite loop that prints.")
        if self.timed_out:
            return L("Nao terminou dentro do tempo limite. Normalmente e um loop infinito.",
                "It did not finish within the time limit. Usually an infinite loop.")
        if self.signal_name == "SEGV":
            return L("Segmentation fault: acesso a memoria invalida.",
                "Segmentation fault: access to invalid memory.",
                "Segmentation fault : accès à une mémoire invalide.")
        if self.signal_name == "ABRT":
            return L("Abort: tipicamente um free() invalido, double free, ou assert.",
                "Abort: typically an invalid free(), a double free, or an assert.")
        if self.signal_name == "FPE":
            return L("Erro aritmetico: divisao por zero?",
                "Arithmetic error: division by zero?")
        if self.signal_name == "BUS":
            return L("Bus error: acesso desalinhado.",
                "Bus error: misaligned access.",
                "Bus error : accès désaligné.")
        if self.signal_name:
            return L(f"Terminado pelo sinal SIG{self.signal_name}.",
                f"Killed by signal SIG{self.signal_name}.",
                f"Terminé par le signal SIG{self.signal_name}.")
        return ""


@dataclass(frozen=True, slots=True)
class Compilation:
    """The result of one compilation."""

    ok: bool
    log: str
    binary: Path | None
    command: list[str]

    @property
    def has_warnings(self) -> bool:
        return self.ok and bool(self.log.strip())


def _signal_name(status: int) -> str | None:
    """The signal that ended the process, or `None` if it ended by itself.

    The shell and `bwrap` say «killed by signal N» with the code 128 + N. A
    code above 128 that matches no signal is the program's own: `exit(-1)`
    gives 255, and was read as a crash by a «signal 127» that does not exist.
    """
    if status == 124 or status == -signal.SIGKILL:
        return "TIMEOUT"
    if status < 0:
        try:
            return signal.Signals(-status).name.removeprefix("SIG")
        except ValueError:
            return f"{-status}"
    if status > 128:
        try:
            return signal.Signals(status - 128).name.removeprefix("SIG")
        except ValueError:
            return None
    return None


def _aplica_limites(limites: Limites | None, cerca=None):
    """Returns a `preexec_fn` that sets the limits on the child, or `None`.

    `cerca` is `jail.signal_fence()`, when the answer runs without `bwrap`. It
    goes first: under a low `RLIMIT_AS` even `ctypes` can run out of memory.

    It runs in the child process, after the fork and before the exec, so the
    limits are inherited by the real program — including what `bwrap` launches
    inside. It only calls `setrlimit`, which is a single syscall.
    """
    if limites is None or (limites.memoria is None and limites.ficheiro is None):
        return cerca

    def aplica() -> None:
        if cerca is not None:
            cerca()
        if limites.memoria is not None:
            resource.setrlimit(
                resource.RLIMIT_AS, (limites.memoria, limites.memoria))
        if limites.ficheiro is not None:
            resource.setrlimit(
                resource.RLIMIT_FSIZE, (limites.ficheiro, limites.ficheiro))

    return aplica


class _HelperUnavailable(Exception):
    """The native supervisor could not be used; fall back to the Python path."""


def _helper() -> Path | None:
    """The `ft42-jail` native supervisor, if present and runnable.

    Resolution order: the `FT42_JAIL` env var (an explicit path), a copy bundled
    next to the package (`ft42/bin/ft42-jail`, where the release drops it), then
    the PATH. `FT42_NO_JAIL` forces the Python path. The binary is optional: when
    it is absent, `run` behaves exactly as before.
    """
    if os.environ.get("FT42_NO_JAIL"):
        return None
    override = os.environ.get("FT42_JAIL")
    if override:
        p = Path(override)
        return p if p.is_file() and os.access(p, os.X_OK) else None
    bundled = Path(__file__).resolve().parents[1] / "bin" / "ft42-jail"
    if bundled.is_file() and os.access(bundled, os.X_OK):
        return bundled
    found = shutil.which("ft42-jail")
    return Path(found) if found else None


def _run_via_helper(
    helper: Path,
    command: list[str],
    cwd: Path | None,
    stdin: str | None,
    timeout: float,
    limites: Limites | None,
    full_env: dict[str, str],
    cerca=None,
) -> Result:
    """Delegates one run to `ft42-jail`, mapping its JSON back to a `Result`.

    Same semantics as the in-process path: 124/TIMEOUT on the deadline, 125 with
    `excedeu` on the output cap, 127 when the child cannot be spawned, otherwise
    the child's exit code or terminating signal. Anything that shows the helper
    itself could not run raises `_HelperUnavailable`, and `run` falls back.
    """
    with tempfile.TemporaryDirectory(prefix="ft42-jail-") as d:
        out_f = os.path.join(d, "out")
        err_f = os.path.join(d, "err")
        hv: list[str] = [
            str(helper),
            "--timeout-ms", str(int(timeout * 1000)),
            "--max-output", str(LIMITE_SAIDA),
            "--stdout-file", out_f,
            "--stderr-file", err_f,
        ]
        if cwd is not None:
            hv += ["--cwd", str(cwd)]
        if limites is not None:
            if limites.memoria is not None:
                hv += ["--max-memory", str(limites.memoria)]
            if limites.ficheiro is not None:
                hv += ["--max-file-size", str(limites.ficheiro)]
        hv += ["--", *command]
        try:
            proc = subprocess.run(
                hv,
                input=(stdin.encode("utf-8", "replace")
                       if stdin is not None else b""),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=full_env,
                #: The helper inherits it and passes it on, so the binary does
                #: not have to know about it.
                preexec_fn=cerca,
                #: The helper enforces the real timeout; this is only a net for
                #: a helper that hangs, and then we fall back to Python.
                timeout=timeout + 15,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise _HelperUnavailable from exc
        if proc.returncode == 2:  # the helper's own usage/bug error
            raise _HelperUnavailable
        try:
            info = json.loads(proc.stdout.decode("utf-8", "replace").strip()
                              or "{}")
        except json.JSONDecodeError as exc:
            raise _HelperUnavailable from exc

        def _read(path: str) -> str:
            try:
                return Path(path).read_bytes().decode("utf-8", "replace")
            except OSError:
                return ""

        out, err = _read(out_f), _read(err_f)

    if info.get("spawn_error"):
        return Result(status=127, stdout="", stderr=err)
    if info.get("timed_out"):
        return Result(status=124, stdout=out, stderr=err, signal_name="TIMEOUT")
    if info.get("overflow"):
        return Result(status=125, stdout=out, stderr=err, excedeu=True)
    sig = info.get("signal")
    if sig is not None:
        return Result(status=-int(sig), stdout=out, stderr=err,
                      signal_name=_signal_name(-int(sig)))
    code = info.get("exit")
    code = int(code) if code is not None else 124
    return Result(status=code, stdout=out, stderr=err,
                  signal_name=_signal_name(code))


def run(
    argv: list[str] | list[Path],
    *,
    cwd: Path | None = None,
    stdin: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    env: dict[str, str] | None = None,
    limpo: bool = False,
    jaula: Path | None = None,
    so_leitura: tuple[Path, ...] = (),
    limites: Limites | None = PADRAO,
) -> Result:
    """Runs a command with a timeout, capturing stdout, stderr and the signal.

    The process starts in its own session (`start_new_session`) so the timeout
    can kill the whole **group**. examshell's `level_base.sh` did `kill $pid` on
    the subshell and left the student's binary orphaned, eating CPU.

    `limpo` does not inherit the environment of whoever runs ft42: a student's
    (or a classmate's) code does not need to see the tokens and keys that may be
    in the environment variables. `jaula` runs the command isolated
    (`jail.envolve`), with that folder as the only writable one — and implies
    `limpo`.

    `limites` puts a memory and file-size cap on the child (see `Limites`). The
    default serves everything the course needs; `SEM_LIMITE_DE_MEMORIA` is
    passed to run a binary with AddressSanitizer, and `None` to limit nothing.
    """
    command = [str(a) for a in argv]
    if jaula is not None:
        from . import jail

        command, env = jail.envolve(command, Path(jaula), so_leitura,
                                    extra_env=env, cwd=cwd)
        limpo = True
    full_env = dict(env or {}) if limpo else {**os.environ, **(env or {})}
    if limpo and "PATH" not in full_env:
        full_env["PATH"] = "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

    #: Someone's code with no box around it: at least its signals stay inside.
    cerca = None
    if limpo:
        from . import jail

        if not jail.available().is_real:
            cerca = jail.signal_fence()

    #: The native supervisor runs the same command with the same limits. It is
    #: optional: absent (or on any sign it could not run), the Python path below
    #: takes over, so behaviour is identical either way.
    helper = _helper()
    if helper is not None:
        try:
            return _run_via_helper(
                helper, command, cwd, stdin, timeout, limites, full_env,
                cerca)
        except _HelperUnavailable:
            pass

    try:
        process = subprocess.Popen(
            command,
            cwd=str(cwd) if cwd else None,
            stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=full_env,
            start_new_session=True,
            preexec_fn=_aplica_limites(limites, cerca),
        )
    except (OSError, FileNotFoundError) as exc:
        return Result(status=127, stdout="", stderr=str(exc))

    return _espera(process, stdin, timeout)


def _espera(process: subprocess.Popen, stdin: str | None,
            timeout: float) -> Result:
    """Reads both channels with a cap, and kills the group on timeout or overflow.

    Instead of `communicate()`, which keeps everything: two threads read in
    chunks and stop keeping at `LIMITE_SAIDA`. Passing the limit kills the
    group, like the timeout.
    """
    import threading
    import time

    partes: dict[str, list[bytes]] = {"out": [], "err": []}
    tamanhos = {"out": 0, "err": 0}
    excedeu = threading.Event()

    def le(nome: str, canal) -> None:
        while True:
            bloco = canal.read1(65536) if hasattr(canal, "read1") \
                else canal.read(65536)
            if not bloco:
                break
            if tamanhos[nome] < LIMITE_SAIDA:
                cabe = LIMITE_SAIDA - tamanhos[nome]
                partes[nome].append(bloco[:cabe])
                tamanhos[nome] += min(len(bloco), cabe)
            if len(bloco) and tamanhos[nome] >= LIMITE_SAIDA:
                excedeu.set()
                break

    leitores = [threading.Thread(target=le, args=(n, c), daemon=True)
                for n, c in (("out", process.stdout), ("err", process.stderr))]
    for t in leitores:
        t.start()
    if stdin is not None:
        def escreve() -> None:
            try:
                process.stdin.write(stdin.encode("utf-8", "replace"))
                process.stdin.close()
            except (BrokenPipeError, OSError, ValueError):
                pass
        threading.Thread(target=escreve, daemon=True).start()

    limite = time.monotonic() + timeout
    expirou = False
    while process.poll() is None:
        if excedeu.is_set():
            break
        if time.monotonic() >= limite:
            expirou = True
            break
        time.sleep(0.005)
    if process.poll() is None:
        _kill_group(process)
    for t in leitores:
        t.join(timeout=5)
    for canal in (process.stdout, process.stderr):
        try:
            canal.close()
        except OSError:
            pass

    def texto(nome: str) -> str:
        return b"".join(partes[nome]).decode("utf-8", "replace")

    if expirou:
        return Result(status=124, stdout=texto("out"), stderr=texto("err"),
                      signal_name="TIMEOUT")
    if excedeu.is_set():
        #: Killed by us, not by an error of its own: neither crash nor timeout.
        return Result(status=125, stdout=texto("out"), stderr=texto("err"),
                      excedeu=True)
    status = process.returncode if process.returncode is not None else 124
    return Result(status=status, stdout=texto("out"), stderr=texto("err"),
                  signal_name=_signal_name(status))


def _kill_group(process: subprocess.Popen) -> None:
    """Kills the process group, not just the direct child."""
    try:
        pgid = os.getpgid(process.pid)
    except ProcessLookupError:
        return
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=2)
            return
        except subprocess.TimeoutExpired:
            continue


def compile_c(
    sources: list[Path],
    output: Path,
    *,
    cwd: Path | None = None,
    include_dirs: list[Path] | None = None,
    extra_flags: list[str] | None = None,
    libs: list[str] | None = None,
    sanitize: bool = False,
    compiler: str = "cc",
    timeout: float = 60.0,
    base_flags: tuple[str, ...] = CFLAGS,
    jaula: Path | None = None,
    so_leitura: tuple[Path, ...] = (),
) -> Compilation:
    """Compiles C with the exam flags, always checking the exit code.

    `jaula` runs the **compiler** isolated in that folder: `cc` no longer sees
    `/home`, so an `#include "/home/.../id_rsa"` in someone else's source fails
    instead of echoing the secret in the error. The sources, the target and the
    `include_dirs` have to live inside the jail (which is the case: they are all
    paths inside the project copy or the exam's working folder).

    `libs` goes at the **end** of the line, after the sources. It is not
    cosmetic: the linker reads the line left to right and, when it meets a
    library, only pulls from it the symbols still missing. A library before the
    sources is discarded, and you get `undefined reference` to functions that
    are clearly in it. It happened when linking the libft harness.
    """
    flags = list(base_flags)
    if sanitize:
        flags += list(SANITIZE)
    for directory in include_dirs or []:
        flags += ["-I", str(directory)]
    flags += extra_flags or []

    # Rule 1: delete the target before compiling.
    try:
        output.unlink(missing_ok=True)
    except OSError:
        pass

    command = [
        compiler, *flags,
        *(str(s) for s in sources),
        "-o", str(output),
        *(libs or []),
    ]
    result = run(command, cwd=cwd, timeout=timeout,
                 jaula=jaula, so_leitura=so_leitura)
    log = (result.stdout + result.stderr).strip()

    if result.status != 0 or not output.exists():
        return Compilation(ok=False, log=log, binary=None, command=command)
    return Compilation(ok=True, log=log, binary=output, command=command)


def compile_cpp(
    sources: list[Path],
    output: Path,
    *,
    std: str = "c++98",
    **kwargs,
) -> Compilation:
    """Compiles C++ with the flags of the 42 CPP modules.

    This function **had never worked**. It delegated to `compile_c`, which
    always started with the `CFLAGS` -- and with `-std=gnu17` the C++ compiler
    refuses right away:

        cc1plus: error: command-line option '-std=gnu17' is valid for C/ObjC
                 but not for C++ [-Werror]

    The comment said "the CXXFLAGS already carry a -std; the last one wins". There
    is no last one: `-std=gnu17` is rejected before the other counts. It was dead
    and wrong code at the same time, which is exactly what happens to code nobody
    runs.

    Now it passes the `CXXFLAGS` as the base, and the requested `-std` replaces theirs.
    """
    extra = list(kwargs.pop("extra_flags", None) or [])
    base = tuple(f for f in CXXFLAGS if not f.startswith("-std="))
    extra.append(f"-std={std}")
    return compile_c(
        sources,
        output,
        compiler=kwargs.pop("compiler", "c++"),
        extra_flags=extra,
        base_flags=base,
        **kwargs,
    )


def make(
    target: str,
    *,
    cwd: Path,
    timeout: float = 120.0,
    jaula: bool = True,
) -> Result:
    """`make target`, isolated: a Makefile is a program, and it may be someone else's.

    The folder where it runs (the project copy) is the only writable one.
    """
    return run(["make", target], cwd=cwd, timeout=timeout,
               jaula=cwd if jaula else None)


#: What make says when there is nothing to do. Both forms appear: the first for
#: a phony target, the second for a file.
_NADA_A_FAZER = ("Nothing to be done", "is up to date")


def says_nothing_to_do(output: str) -> bool:
    """Whether this make output means "there was nothing to do".

    It is here so there is **one** copy of the knowledge. The project pipeline
    had its own, with the same two strings written again, and two copies of
    something like this mean fixing one and forgetting the other.
    """
    return any(frase in output for frase in _NADA_A_FAZER)


def relinks_from(result: Result) -> bool:
    """Whether this `make` output indicates a relink. For whoever already ran it."""
    return not says_nothing_to_do(result.stdout + result.stderr)


def relinks(cwd: Path, target: str = "all") -> bool:
    """Detects relinking: running `make` twice should remake nothing.

    A classic Makefile mistake and grounds for failing the defence.

    Runs `make` **twice**. Whoever already ran it once should use
    `says_nothing_to_do` on the second output, instead of calling this and
    paying for a third compilation.
    """
    make(target, cwd=cwd)
    second = make(target, cwd=cwd)
    return not says_nothing_to_do(second.stdout + second.stderr)


def sanitizer_works() -> bool:
    """Whether `-fsanitize=address` actually produces a binary that runs.

    It is not a `which`: ASan is not a program on the PATH, it is a compiler
    capability plus the runtime library (`libasan`). On a system without it,
    `cc -fsanitize=address` compiles and **fails to link**, and the memory phase
    silently did nothing.

    It is probed by compiling a three-line program. It costs a fraction of a
    second and is the only honest way to answer.
    """
    import tempfile

    with tempfile.TemporaryDirectory(prefix="ft42-asan-probe-") as tmp:
        root = Path(tmp)
        fonte = root / "sonda.c"
        fonte.write_text("int main(void){return (0);}\n")
        compiled = compile_c(
            [fonte], root / "sonda", cwd=root, sanitize=True, timeout=30.0,
        )
        if not compiled.ok:
            return False
        #: The ASan binary reserves TB of address space: it runs without
        #: RLIMIT_AS, otherwise the probe itself failed and ft42 concluded — a
        #: lie — that the sanitizer does not exist, turning off the memory phase.
        return run([root / "sonda"], cwd=root, timeout=20,
                   limites=SEM_LIMITE_DE_MEMORIA).ok


def tool_available(name: str) -> bool:
    return shutil.which(name) is not None



