"""Execucao de processos e compilacao.

Porta para Python as primitivas que validamos em bash no examshell
(`.resources/main/run.sh`, 53 exercicios a passar). As regras que nao se negociam,
todas vindas de bugs medidos:

1. O binario de destino e apagado ANTES de compilar. Um `cc` que falha nao escreve
   o output; se sobrar um binario de uma execucao anterior, o teste corre o binario
   velho e da PASS a codigo que nao compila. Foi o falso PASS do examshell.
2. O codigo de saida do compilador e sempre verificado. 56 dos 76 testers do
   examshell nunca o verificavam.
3. Nunca se compara saida de dois programas no mesmo processo. O `ft_printf` usa
   `write()` sem buffer e o `printf` usa o buffer do stdio, por isso os blocos saem
   trocados e a comparacao da falso-negativo. Medido em 2026-11-29.
4. Timeout mata o processo de verdade, com o grupo inteiro.
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TIMEOUT = 10.0

# As flags reais do exame. `-std=gnu17` e deliberado: vários exercicios seguem o
# subject oficial, que declara callbacks como `int (*cmp)()`. Ate ao C17 isso
# significa "parametros nao especificados"; do C23 em diante (omissao do gcc 14+)
# passou a significar `(void)`, e os exercicios de listas ligadas deixaram de
# compilar, mesmo a solucao de referencia.
CFLAGS = ("-Wall", "-Wextra", "-Werror", "-std=gnu17")
CXXFLAGS = ("-Wall", "-Wextra", "-Werror", "-std=c++98")

SANITIZE = ("-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g")


@dataclass(frozen=True, slots=True)
class Result:
    """Resultado de uma execucao."""

    status: int
    stdout: str
    stderr: str
    signal_name: str | None = None
    """Nome do sinal (SEGV, ABRT, ...) ou "TIMEOUT". None se terminou normalmente."""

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
        """Explicacao humana do que aconteceu, vazia se correu bem."""
        if self.timed_out:
            return "Nao terminou dentro do tempo limite. Normalmente e um loop infinito."
        if self.signal_name == "SEGV":
            return "Segmentation fault: acesso a memoria invalida."
        if self.signal_name == "ABRT":
            return "Abort: tipicamente um free() invalido, double free, ou assert."
        if self.signal_name == "FPE":
            return "Erro aritmetico: divisao por zero?"
        if self.signal_name == "BUS":
            return "Bus error: acesso desalinhado."
        if self.signal_name:
            return f"Terminado pelo sinal SIG{self.signal_name}."
        return ""


@dataclass(frozen=True, slots=True)
class Compilation:
    """Resultado de uma compilacao."""

    ok: bool
    log: str
    binary: Path | None
    command: list[str]

    @property
    def has_warnings(self) -> bool:
        return self.ok and bool(self.log.strip())


def _signal_name(status: int) -> str | None:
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
            return f"{status - 128}"
    return None


def run(
    argv: list[str] | list[Path],
    *,
    cwd: Path | None = None,
    stdin: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    env: dict[str, str] | None = None,
) -> Result:
    """Corre um comando com timeout, capturando stdout, stderr e sinal.

    O processo arranca numa sessao propria (`start_new_session`) para que o
    timeout possa matar o **grupo** inteiro. O `level_base.sh` do examshell fazia
    `kill $pid` no subshell e deixava o binario do aluno orfao a consumir CPU.
    """
    command = [str(a) for a in argv]
    full_env = {**os.environ, **(env or {})}

    try:
        process = subprocess.Popen(
            command,
            cwd=str(cwd) if cwd else None,
            stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            env=full_env,
            start_new_session=True,
        )
    except (OSError, FileNotFoundError) as exc:
        return Result(status=127, stdout="", stderr=str(exc))

    try:
        out, err = process.communicate(input=stdin, timeout=timeout)
        return Result(
            status=process.returncode,
            stdout=out or "",
            stderr=err or "",
            signal_name=_signal_name(process.returncode),
        )
    except subprocess.TimeoutExpired:
        _kill_group(process)
        out, err = process.communicate()
        return Result(
            status=124,
            stdout=out or "",
            stderr=err or "",
            signal_name="TIMEOUT",
        )


def _kill_group(process: subprocess.Popen) -> None:
    """Mata o grupo de processos, nao apenas o filho directo."""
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
) -> Compilation:
    """Compila C com as flags do exame, verificando sempre o codigo de saida.

    `libs` vai no **fim** da linha, depois das fontes. Nao e cosmetico: o
    linker le a linha da esquerda para a direita e, quando encontra uma
    biblioteca, so retira dela os simbolos ainda em falta. Uma biblioteca antes
    das fontes e descartada, e recebe-se `undefined reference` a funcoes que
    estao claramente lá dentro. Aconteceu ao ligar o harness do libft.
    """
    flags = list(CFLAGS)
    if sanitize:
        flags += list(SANITIZE)
    for directory in include_dirs or []:
        flags += ["-I", str(directory)]
    flags += extra_flags or []

    # Regra 1: apagar o destino antes de compilar.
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
    result = run(command, cwd=cwd, timeout=timeout)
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
    extra = list(kwargs.pop("extra_flags", None) or [])
    # As CXXFLAGS ja trazem um -std; o ultimo ganha, por isso basta anexar.
    extra.append(f"-std={std}")
    return compile_c(
        sources,
        output,
        compiler=kwargs.pop("compiler", "c++"),
        extra_flags=extra,
        **kwargs,
    )


def make(
    target: str,
    *,
    cwd: Path,
    timeout: float = 120.0,
) -> Result:
    return run(["make", target], cwd=cwd, timeout=timeout)


def relinks(cwd: Path, target: str = "all") -> bool:
    """Deteta relink: correr `make` duas vezes nao deve refazer nada.

    Erro classico de Makefile e motivo de reprovacao na defesa.
    """
    make(target, cwd=cwd)
    second = make(target, cwd=cwd)
    output = second.stdout + second.stderr
    return "Nothing to be done" not in output and "is up to date" not in output


def tool_available(name: str) -> bool:
    return shutil.which(name) is not None


def missing_tools(*names: str) -> list[str]:
    return [n for n in names if not tool_available(n)]
