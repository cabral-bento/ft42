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

from .idioma import L

import os
import shutil
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TIMEOUT = 10.0

#: O máximo que se guarda de cada canal (stdout, stderr). Um `while (1)
#: printf(...)` escreve centenas de MiB por segundo; sem limite, o ft42
#: acumulava-os na memória até ao timeout e podia levar a máquina atrás.
#: Quem passa disto é morto, e a saída fica cortada.
LIMITE_SAIDA = 8 * 1024 * 1024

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
    excedeu: bool = False
    """Escreveu mais do que `LIMITE_SAIDA` e foi parado."""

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
        if self.excedeu:
            return L(f"Escreveu mais de {LIMITE_SAIDA // 2**20} MiB e foi "
                     "parado. Normalmente é um ciclo infinito a imprimir.",
                     f"It wrote more than {LIMITE_SAIDA // 2**20} MiB and was "
                     "stopped. Usually an infinite loop that prints.")
        if self.timed_out:
            return L("Nao terminou dentro do tempo limite. Normalmente e um loop infinito.",
                "It did not finish within the time limit. Usually an infinite loop.")
        if self.signal_name == "SEGV":
            return "Segmentation fault: acesso a memoria invalida."
        if self.signal_name == "ABRT":
            return L("Abort: tipicamente um free() invalido, double free, ou assert.",
                "Abort: typically an invalid free(), a double free, or an assert.")
        if self.signal_name == "FPE":
            return L("Erro aritmetico: divisao por zero?",
                "Arithmetic error: division by zero?")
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
    limpo: bool = False,
    jaula: Path | None = None,
    so_leitura: tuple[Path, ...] = (),
) -> Result:
    """Corre um comando com timeout, capturando stdout, stderr e sinal.

    O processo arranca numa sessao propria (`start_new_session`) para que o
    timeout possa matar o **grupo** inteiro. O `level_base.sh` do examshell fazia
    `kill $pid` no subshell e deixava o binario do aluno orfao a consumir CPU.

    `limpo` não herda o ambiente de quem corre o ft42: o código de um aluno
    (ou de um colega) não precisa de ver os tokens e as chaves que estejam nas
    variáveis de ambiente. `jaula` corre o comando isolado (`jail.envolve`),
    com essa pasta como a única escrevível — e implica `limpo`.
    """
    command = [str(a) for a in argv]
    if jaula is not None:
        from . import jail

        command, base = jail.envolve(command, Path(jaula), so_leitura)
        env = {**base, **(env or {})}
        limpo = True
    full_env = dict(env or {}) if limpo else {**os.environ, **(env or {})}
    if limpo and "PATH" not in full_env:
        full_env["PATH"] = "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

    try:
        process = subprocess.Popen(
            command,
            cwd=str(cwd) if cwd else None,
            stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=full_env,
            start_new_session=True,
        )
    except (OSError, FileNotFoundError) as exc:
        return Result(status=127, stdout="", stderr=str(exc))

    return _espera(process, stdin, timeout)


def _espera(process: subprocess.Popen, stdin: str | None,
            timeout: float) -> Result:
    """Lê os dois canais com limite, e mata o grupo no timeout ou no excesso.

    Em vez do `communicate()`, que guarda tudo: duas threads lêem aos bocados
    e param de guardar no `LIMITE_SAIDA`. Passar do limite mata o grupo, como
    o timeout.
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
        #: Morto por nós, não por um erro dele: nem crash nem timeout.
        return Result(status=125, stdout=texto("out"), stderr=texto("err"),
                      excedeu=True)
    status = process.returncode if process.returncode is not None else 124
    return Result(status=status, stdout=texto("out"), stderr=texto("err"),
                  signal_name=_signal_name(status))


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
    base_flags: tuple[str, ...] = CFLAGS,
) -> Compilation:
    """Compila C com as flags do exame, verificando sempre o codigo de saida.

    `libs` vai no **fim** da linha, depois das fontes. Nao e cosmetico: o
    linker le a linha da esquerda para a direita e, quando encontra uma
    biblioteca, so retira dela os simbolos ainda em falta. Uma biblioteca antes
    das fontes e descartada, e recebe-se `undefined reference` a funcoes que
    estao claramente lá dentro. Aconteceu ao ligar o harness do libft.
    """
    flags = list(base_flags)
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
    """Compila C++ com as flags dos modulos CPP da 42.

    Esta funcao **nunca tinha funcionado**. Delegava no `compile_c`, que
    comecava sempre pelas `CFLAGS` -- e com `-std=gnu17` o compilador de C++
    recusa logo:

        cc1plus: error: command-line option '-std=gnu17' is valid for C/ObjC
                 but not for C++ [-Werror]

    O comentario dizia "as CXXFLAGS ja trazem um -std; o ultimo ganha". Nao ha
    ultimo: o `-std=gnu17` e rejeitado antes de o outro contar. Era codigo morto
    e errado ao mesmo tempo, que e exactamente o que acontece a codigo que
    ninguem corre.

    Agora passa as `CXXFLAGS` como base, e o `-std` pedido substitui o delas.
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
    """`make alvo`, isolado: um Makefile é um programa, e pode ser de outro.

    A pasta onde corre (a cópia do projeto) é a única escrevível.
    """
    return run(["make", target], cwd=cwd, timeout=timeout,
               jaula=cwd if jaula else None)


#: O que o make diz quando nao ha nada a fazer. As duas formas aparecem: a
#: primeira para um alvo phony, a segunda para um ficheiro.
_NADA_A_FAZER = ("Nothing to be done", "is up to date")


def says_nothing_to_do(output: str) -> bool:
    """Se esta saida do make quer dizer "nao havia nada a fazer".

    Esta aqui para haver **uma** copia do conhecimento. O pipeline de projeto
    tinha a sua, com as mesmas duas strings escritas outra vez, e duas copias de
    uma coisa assim significam corrigir uma e esquecer a outra.
    """
    return any(frase in output for frase in _NADA_A_FAZER)


def relinks_from(result: Result) -> bool:
    """Se esta saida de `make` indica relink. Para quem ja o correu."""
    return not says_nothing_to_do(result.stdout + result.stderr)


def relinks(cwd: Path, target: str = "all") -> bool:
    """Deteta relink: correr `make` duas vezes nao deve refazer nada.

    Erro classico de Makefile e motivo de reprovacao na defesa.

    Corre o `make` **duas** vezes. Quem ja o correu uma deve usar o
    `says_nothing_to_do` sobre a segunda saida, em vez de chamar isto e pagar
    uma terceira compilacao.
    """
    make(target, cwd=cwd)
    second = make(target, cwd=cwd)
    return not says_nothing_to_do(second.stdout + second.stderr)


def sanitizer_works() -> bool:
    """Se o `-fsanitize=address` produz de facto um binário que corre.

    Não é um `which`: o ASan não é um programa no PATH, é uma capacidade do
    compilador mais a biblioteca de runtime (`libasan`). Num sistema sem ela, o
    `cc -fsanitize=address` compila e **falha a ligar**, e a fase de memória
    ficava silenciosamente sem fazer nada.

    Sonda-se compilando um programa de três linhas. Custa uma fracção de
    segundo e é a única forma honesta de responder.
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
        return run([root / "sonda"], cwd=root, timeout=20).ok


def tool_available(name: str) -> bool:
    return shutil.which(name) is not None



