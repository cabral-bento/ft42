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
4. A timeout really kills the process, with all that it started. So does the
   end of the answer: what is still running then does not outlive the verdict
   (`guarda.py`).
"""

from __future__ import annotations

from . import guarda
from .idioma import L

import json
import os
import re
import select
import shutil
import signal
import subprocess
import tempfile
import threading
from dataclasses import dataclass, replace
from pathlib import Path

try:
    import resource
except ImportError:   # Windows, where only the packs are read and nothing runs
    resource = None

DEFAULT_TIMEOUT = 10.0

#: What `ft42-jail` gets past the answer's deadline before it is taken for
#: stuck. Working, it needs a moment; and the answer already ran, so what is
#: said then is that the time ran out, and it is not run again.
_FOLGA = 5.0

#: What was written is read to its end. If nothing comes for this long, and the
#: channel is not closed either, a process that could not be killed has it.
_CANAL_PRESO = 0.3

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

#: The most the folder an answer writes in may hold. `RLIMIT_FSIZE` caps each
#: file and not their sum: a loop that writes file after file grew until the
#: deadline, and where `/tmp` is memory it was the machine's memory.
LIMITE_PASTA = _GiB

#: How the system says that the space ran out, in English because every answer
#: runs with `LC_ALL=C`.
_SEM_ESPACO = re.compile(
    r"No space left on device|File too large|File size limit exceeded")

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
    """It wrote more than `limite` and was stopped."""
    limite: int = LIMITE_SAIDA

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
    def encheu(self) -> bool:
        """It was stopped for the space it took: one file, or the folder."""
        return self.signal_name == "XFSZ"

    @property
    def queixa_se_do_espaco(self) -> bool:
        """The system told it that the space ran out.

        Only to explain a failure already found: any program can print this.
        """
        return self.encheu or bool(_SEM_ESPACO.search(self.stderr))

    @property
    def diagnosis(self) -> str:
        """A human explanation of what happened, empty if it went fine."""
        if self.excedeu:
            return L(f"Escreveu mais de {self.limite // 2**20} MiB e foi "
                     "parado. Normalmente é um ciclo infinito a imprimir.",
                     f"It wrote more than {self.limite // 2**20} MiB and was "
                     "stopped. Usually an infinite loop that prints.")
        if self.timed_out:
            return L("Não terminou dentro do tempo limite. Normalmente é um ciclo infinito.",
                "It did not finish within the time limit. Usually an infinite loop.")
        if self.encheu:
            return sobre_o_espaco()[0]
        if self.signal_name == "SEGV":
            return L("Segmentation fault: acesso a memória inválida.",
                "Segmentation fault: access to invalid memory.",
                "Segmentation fault : accès à une mémoire invalide.")
        if self.signal_name == "ABRT":
            return L("Abort: tipicamente um free() inválido, double free, ou assert.",
                "Abort: typically an invalid free(), a double free, or an assert.")
        if self.signal_name == "FPE":
            return L("Erro aritmético: divisão por zero?",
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


def sobre_o_espaco() -> tuple[str, str]:
    """Why an answer that filled its space failed, and what to look for."""
    return (
        L("Passou o limite de espaço em disco: 256 MB por ficheiro, 1 GB na "
          "pasta de trabalho, 256 MB em `/tmp`.",
          "It went over the disk space limit: 256 MB per file, 1 GB in the "
          "working folder, 256 MB in `/tmp`.",
          "La limite d'espace disque est dépassée : 256 Mo par fichier, 1 Go "
          "dans le dossier de travail, 256 Mo dans `/tmp`."),
        L("Procura um ciclo que escreve em ficheiros sem parar.",
          "Look for a loop that keeps writing to files.",
          "Cherche une boucle qui écrit dans des fichiers sans s'arrêter."),
    )


def talvez_o_espaco(result: Result) -> str:
    """What to add to a failure when only the program's own words speak of
    space; empty when they do not, or when it is certain (`encheu`).

    It is a guess: `/dev/full`, or an `echo` of the same words, says it too.
    """
    if result.encheu or not result.queixa_se_do_espaco:
        return ""
    return L("Pode ter passado o limite de espaço em disco: 256 MB por "
             "ficheiro, 1 GB na pasta de trabalho, 256 MB em `/tmp`.",
             "It may have gone over the disk space limit: 256 MB per file, "
             "1 GB in the working folder, 256 MB in `/tmp`.",
             "La limite d'espace disque a peut-être été dépassée : 256 Mo par "
             "fichier, 1 Go dans le dossier de travail, 256 Mo dans `/tmp`.")


def com_talvez(porque: str, result: Result) -> str:
    """`porque`, the reason of a failure, with that guess after it, if any."""
    talvez = talvez_o_espaco(result)
    if not talvez or not porque:
        return porque or talvez
    ponto = "" if porque.rstrip().endswith((".", "!", "?")) else "."
    return f"{porque.rstrip()}{ponto} {talvez}"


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
    From inside `bwrap`, a program that ends with `return 139` and one killed
    by a segfault give the very same status: that one stays read as a crash.
    124 is the program's own too, and so is a SIGKILL: whoever stops it for the
    time says so.
    """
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


def _ocupado(pasta: Path, teto: int, para: threading.Event) -> int:
    """The bytes `pasta` takes on disk; stops counting past `teto`.

    What is really taken, so a file with a hole counts for little. Each entry
    costs something too: a million empty files are not free.
    """
    total = 0
    por_ver = [os.fspath(pasta)]
    while por_ver and total <= teto and not para.is_set():
        try:
            with os.scandir(por_ver.pop()) as entradas:
                for entrada in entradas:
                    try:
                        info = entrada.stat(follow_symlinks=False)
                    except OSError:
                        continue  # deleted meanwhile
                    total += info.st_blocks * 512 + 1024
                    if entrada.is_dir(follow_symlinks=False):
                        por_ver.append(entrada.path)
        except OSError:
            continue
    return total


class _Vigia:
    """Watches the folder an answer writes in, while the answer runs.

    `cheia` is set when it holds more than `LIMITE_PASTA`, and `ao_encher` is
    called once. The first look is only after `PASSO`, so an answer that ends
    at once pays nothing; and looking takes at most a twentieth of the time.
    """

    PASSO = 0.1

    def __init__(self, pasta: Path | None, ao_encher=None) -> None:
        self.cheia = threading.Event()
        self._fim = threading.Event()
        self._pasta = pasta
        self._ao_encher = ao_encher
        self._fio = threading.Thread(target=self._vigia, daemon=True)

    def __enter__(self) -> _Vigia:
        if self._pasta is not None:
            self._fio.start()
        return self

    def __exit__(self, *_exc) -> None:
        self._fim.set()
        if self._pasta is not None:
            self._fio.join()

    def _vigia(self) -> None:
        import time

        espera = self.PASSO
        while not self._fim.wait(espera):
            inicio = time.monotonic()
            if _ocupado(self._pasta, LIMITE_PASTA, self._fim) > LIMITE_PASTA:
                self.cheia.set()
                if self._ao_encher is not None:
                    self._ao_encher()
                return
            espera = max(self.PASSO, 20 * (time.monotonic() - inicio))


def _parou_por_espaco(stdout: str, stderr: str) -> Result:
    """The same as a program the kernel stops for a file that is too big.

    The reason goes to stderr too, for whoever shows it and not `diagnosis`.
    """
    return Result(status=128 + signal.SIGXFSZ, stdout=stdout,
                  stderr=f"{stderr}\nft42: {sobre_o_espaco()[0]}\n",
                  signal_name="XFSZ")


def _lanca(argv: list[str], **kwargs):
    """Starts a process, and gives what lets Ctrl-C through again (`solta`).

    A Ctrl-C while `Popen` was still returning left the answer running with
    nobody knowing which it was. It is kept until the caller is inside the
    `try` that stops the answer: `solta` is the first thing there, and raises.
    """
    guardados: list[tuple] = []
    antes = signal.getsignal(signal.SIGINT)
    #: Only the main thread gets signals, and what is ignored stays ignored.
    guarda = callable(antes) \
        and threading.current_thread() is threading.main_thread()

    def solta() -> None:
        if guarda:
            signal.signal(signal.SIGINT, antes)
            if guardados:
                antes(*guardados.pop())

    if guarda:
        signal.signal(signal.SIGINT, lambda *sinal: guardados.append(sinal))
    try:
        return subprocess.Popen(argv, **kwargs), solta
    except BaseException:
        solta()
        raise


class SemResultado(Exception):
    """The answer ran, and what watched it ended without saying how it went.

    It is not a verdict: whoever grades says it was not evaluated
    (`corretor.corrige`, `project.run_phases`).
    """

    def __str__(self) -> str:
        return L("O processo que vigiava a tua resposta foi morto a meio, e não "
                 "se sabe como ela acabou. Costuma ser falta de memória no "
                 "computador.",
                 "The process that watched your answer was killed half way, and "
                 "how it ended is not known. It is usually the computer short "
                 "of memory.",
                 "Le processus qui surveillait ta réponse a été tué, et on "
                 "ignore comment elle a fini. Souvent, la mémoire manque.")


    @property
    def fix(self) -> str:
        return L("Fecha programas que não uses e corrige outra vez.",
                 "Close programs you are not using, and grade it again.",
                 "Ferme les programmes inutiles et corrige à nouveau.")


class CaixaNaoAbriu(SemResultado):
    """Something failed before the answer, and what came out is not its own."""

    def __str__(self) -> str:
        queixa = f" ({self.args[0]})" if self.args[0] else ""
        return L(f"A caixa isolada não abriu, e a tua resposta não chegou a "
                 f"correr{queixa}.",
                 f"The isolated box did not open, and your answer did not get "
                 f"to run{queixa}.",
                 f"La boîte isolée ne s'est pas ouverte, et ta réponse n'a pas "
                 f"tourné{queixa}.")

    @property
    def fix(self) -> str:
        return L("Se mudaste a versão do ft42 com ele aberto, fecha-o e volta a "
                 "abrir. Senão, corre `ft42 doctor`.",
                 "If you changed the version of ft42 while it was open, close "
                 "it and open it again. If not, run `ft42 doctor`.",
                 "Si tu as changé la version de ft42 pendant qu'il était "
                 "ouvert, ferme-le et rouvre-le. Sinon, lance `ft42 doctor`.")


def _dentro_da_caixa(command: list[str], result: Result) -> Result:
    """`result`, if the box shows that it started the answer.

    The reference and the answer would both stop at the same complaint, and
    two equal sides are a right answer. With a `cena` there is no mark: a
    report is asked for (`verifica.corre_com_cena`).
    """
    from .jail import ARRANCOU

    if ARRANCOU not in command:
        return result
    #: Before the mark, a warning of what launched it (`ld.so`, `bwrap`).
    _antes, marca, erros = result.stderr.partition(ARRANCOU)
    if not marca:
        raise CaixaNaoAbriu(result.stderr.strip()[-300:])
    return replace(result, stderr=erros)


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


def helper_serve(helper: Path) -> bool:
    """Whether it is the one of this ft42: an older one refuses what it is asked
    for, and then it is Python that watches the answers."""
    with tempfile.TemporaryDirectory(prefix="ft42-jail-") as d:
        pedido = _para_o_helper(helper, ["true"], None, 5, None, True,
                                os.path.join(d, "out"), os.path.join(d, "err"))
        try:
            return subprocess.run(
                pedido, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL).returncode == 0
        except OSError:
            return False


def _para_o_helper(
    helper: Path, command: list[str], cwd: Path | None, timeout: float,
    limites: Limites | None, cercada: bool, out_f: str, err_f: str,
) -> list[str]:
    """The command line of `ft42-jail` for one run."""
    hv = [
        str(helper),
        "--parent", str(os.getpid()),
        "--timeout-ms", str(int(timeout * 1000)),
        "--max-output", str(LIMITE_SAIDA),
        "--stdout-file", out_f,
        "--stderr-file", err_f,
    ]
    if cwd is not None:
        hv += ["--cwd", str(cwd)]
    if cercada:
        hv.append("--fence")
    if limites is not None:
        if limites.memoria is not None:
            hv += ["--max-memory", str(limites.memoria)]
        if limites.ficheiro is not None:
            hv += ["--max-file-size", str(limites.ficheiro)]
    return [*hv, "--", *command]


def _run_via_helper(
    helper: Path,
    command: list[str],
    cwd: Path | None,
    stdin: str | None,
    timeout: float,
    limites: Limites | None,
    full_env: dict[str, str],
    cerca=None,
    vigiada: Path | None = None,
) -> Result:
    """Delegates one run to `ft42-jail`, mapping its JSON back to a `Result`.

    Same semantics as the in-process path: 124/TIMEOUT on the deadline, 125 with
    `excedeu` on the output cap, 127 when the child cannot be spawned, otherwise
    the child's exit code or terminating signal. `_HelperUnavailable`, on which
    `run` falls back, is only for a helper that never got to start the answer:
    one that ran already is not run a second time. If the helper does not say
    how it went, it is `SemResultado`.
    """
    with tempfile.TemporaryDirectory(prefix="ft42-jail-") as d:
        out_f = os.path.join(d, "out")
        err_f = os.path.join(d, "err")
        hv = _para_o_helper(helper, command, cwd, timeout, limites,
                            cerca is not None, out_f, err_f)
        try:
            proc, solta = _lanca(
                hv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=full_env,
                #: The helper inherits it and passes it on. `--fence` adds one
                #: inside it, so that the answer cannot stop the helper either.
                preexec_fn=cerca,
                #: The terminal gives a Ctrl-C to the whole group. The helper
                #: died of it before ft42 could ask it which was the answer.
                start_new_session=True,
            )
        except OSError as exc:
            raise _HelperUnavailable from exc
        with proc, _Vigia(vigiada, lambda: guarda.mata_a_resposta(proc.pid)) as vigia:
            try:
                solta()
                #: The helper enforces the real timeout; this is only a net for
                #: a helper that hangs.
                saida, _ = proc.communicate(
                    stdin.encode("utf-8", "replace")
                    if stdin is not None else b"", timeout=timeout + _FOLGA)
            except subprocess.TimeoutExpired:
                guarda.acaba(proc)
                saida = b'{"timed_out": true}'
            except BaseException:  # Ctrl-C, or the terminal closed
                guarda.acaba(proc)
                raise
        #: 2 is the helper refusing its arguments; the others, the system unable
        #: to load it (a missing library). None of them started the answer.
        if proc.returncode in (1, 2, 126, 127):
            raise _HelperUnavailable
        try:
            info = json.loads(saida)
        except ValueError:
            info = None
        if not isinstance(info, dict):
            info = {}

        def _read(path: str) -> str:
            try:
                return Path(path).read_bytes().decode("utf-8", "replace")
            except OSError:
                return ""

        out, err = _read(out_f), _read(err_f)

    if vigia.cheia.is_set():
        return _parou_por_espaco(out, err)
    if info.get("spawn_error"):
        return Result(status=127, stdout="", stderr=err)
    if info.get("timed_out"):
        return Result(status=124, stdout=out, stderr=err, signal_name="TIMEOUT")
    if info.get("overflow"):
        return Result(status=125, stdout=out, stderr=err, excedeu=True)
    code, sig = info.get("exit"), info.get("signal")
    status = -sig if isinstance(sig, int) else code
    if not isinstance(status, int):
        raise SemResultado
    return Result(status=status, stdout=out, stderr=err,
                  signal_name=_signal_name(status))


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

    Nothing it starts outlives it, in the background or not (`guarda.py`).
    examshell's `level_base.sh` did `kill $pid` on the subshell and left the
    student's binary orphaned, eating CPU.

    `limpo` does not inherit the environment of whoever runs ft42: a student's
    (or a classmate's) code does not need to see the tokens and keys that may be
    in the environment variables. `jaula` runs the command isolated
    (`jail.envolve`), with that folder as the only writable one — and implies
    `limpo`.

    `limites` puts a memory and file-size cap on the child (see `Limites`). The
    default serves everything the course needs; `SEM_LIMITE_DE_MEMORIA` is
    passed to run a binary with AddressSanitizer, and `None` to limit nothing.

    Someone's code also has its working folder watched: past `LIMITE_PASTA` it
    is stopped, and `Result.encheu` says so.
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

    vigiada = (Path(jaula) if jaula is not None
               else Path(cwd) if limpo and cwd is not None else None)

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
            return _dentro_da_caixa(command, _run_via_helper(
                helper, command, cwd, stdin, timeout, limites, full_env,
                cerca, vigiada))
        except _HelperUnavailable:
            pass

    try:
        process, solta = _lanca(
            command,
            cwd=str(cwd) if cwd else None,
            stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=full_env,
            start_new_session=True,
            preexec_fn=guarda.com_guarda(_aplica_limites(limites, cerca)),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return Result(status=127, stdout="", stderr=str(exc))

    try:
        solta()
        with _Vigia(vigiada) as vigia:
            return _dentro_da_caixa(
                command, _espera(process, stdin, timeout, vigia.cheia))
    except BaseException:  # Ctrl-C, or the terminal closed
        if process.poll() is None:
            guarda.acaba(process)
        raise


def _espera(process: subprocess.Popen, stdin: str | None,
            timeout: float, cheia: threading.Event) -> Result:
    """Reads both channels with a cap, and kills the answer on timeout, on
    overflow, or when the folder is full (`cheia`).

    Instead of `communicate()`, which keeps everything: two threads read in
    chunks and stop keeping at `LIMITE_SAIDA`. Passing the limit kills the
    answer, like the timeout.
    """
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

    limite = time.monotonic() + timeout + guarda.FOLGA
    expirou = False
    while process.poll() is None:
        if excedeu.is_set() or cheia.is_set():
            break
        if time.monotonic() >= limite:
            expirou = True
            break
        time.sleep(0.005)
    parada = process.poll() is None
    if parada:
        guarda.acaba(process)
    fim = time.monotonic() + 5
    for t, canal in zip(leitores, (process.stdout, process.stderr)):
        #: Closed, or with something to read, it is «ready» until it is read.
        while t.is_alive() and time.monotonic() < fim \
                and select.select([canal], [], [], _CANAL_PRESO)[0]:
            t.join(timeout=0.05)
    for t, canal in zip(leitores, (process.stdout, process.stderr)):
        if t.is_alive():
            continue    # `close` would wait for that reading to end
        try:
            canal.close()
        except OSError:
            pass

    def texto(nome: str) -> str:
        return b"".join(partes[nome]).decode("utf-8", "replace")

    if cheia.is_set():
        return _parou_por_espaco(texto("out"), texto("err"))
    if expirou:
        return Result(status=124, stdout=texto("out"), stderr=texto("err"),
                      signal_name="TIMEOUT")
    if excedeu.is_set():
        #: Killed by us, not by an error of its own: neither crash nor timeout.
        return Result(status=125, stdout=texto("out"), stderr=texto("err"),
                      excedeu=True)
    status = process.returncode
    if guarda.morreu(status):
        raise SemResultado
    return Result(status=status, stdout=texto("out"), stderr=texto("err"),
                  signal_name=_signal_name(status))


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



