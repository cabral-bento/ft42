"""Decide de quem e a culpa de um erro de memoria.

Motivacao medida, nao hipotetica. Em 2026-11-29 corremos a francinette sobre um
Libft correcto. O suite `war-machine` reportou `Failed tests: strlcat`. Fomos ver:

  - o diff de output mostrava `Expected` e `Your result` byte a byte identicos;
  - o AddressSanitizer acusava `15 byte(s) leaked in 1 allocation(s)` em
    `tests/Part1_functions/ft_strlcat/main.c:34`;
  - essa linha e um `malloc(15)` no `main.c` **do proprio tester**, sem um unico
    `free` no ficheiro.

A fuga era do harness e foi atribuida ao aluno. Comparamos depois a implementacao
com o `strlcat` do libbsd em 65 combinacoes: zero divergencias. O codigo estava
correcto e a ferramenta mandou a pessoa procurar um bug inexistente.

Este modulo existe para isso nao voltar a acontecer: le a stack trace, encontra o
primeiro frame que pertence a codigo do aluno e atribui a culpa em funcao disso.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePath

from .verdict import Fault, Finding, Severity

# ---------------------------------------------------------------------------
#  Reconhecimento de frames
# ---------------------------------------------------------------------------

# AddressSanitizer / LeakSanitizer:
#     #1 0x5aa54b72dc3c in main /caminho/para/main.c:34:23
_ASAN_FRAME = re.compile(
    r"^\s*#(?P<depth>\d+)\s+0x[0-9a-f]+\s+in\s+(?P<func>\S+)"
    r"(?:\s+(?P<file>[^\s:]+(?::\d+)*))?",
)

# Valgrind. Cada linha vem prefixada com o pid, por isso o `==\d+==` e obrigatorio
# de tolerar:
#     ==12345==    by 0x109201: main (main.c:34)
#     ==12345==    at 0x4848899: malloc (vg_replace_malloc.c:446)
_VALGRIND_FRAME = re.compile(
    r"^\s*(?:==\d+==)?\s*(?:at|by)\s+0x[0-9A-Fa-f]+:\s+(?P<func>[^\s(]+)"
    r"\s+\((?:in\s+)?(?P<file>[^:)]+)(?::(?P<line>\d+))?\)",
)

_ASAN_LEAK_HEADER = re.compile(
    r"(?P<kind>Direct|Indirect) leak of (?P<bytes>\d+) byte\(s\) in (?P<blocks>\d+) object",
)
_ASAN_ERROR_HEADER = re.compile(r"ERROR: AddressSanitizer: (?P<kind>[\w-]+)")
_VALGRIND_LEAK = re.compile(
    r"(?P<bytes>[\d,]+) bytes in (?P<blocks>[\d,]+) blocks are (?P<kind>definitely|indirectly|possibly) lost",
)

# Ficheiros que nunca sao do aluno, mesmo que aparecam no caminho dele.
_RUNTIME_FILES = (
    "vg_replace_malloc.c",
    "libc_start_call_main.h",
    "libc-start.c",
    "crt1.o",
    "sanitizer_",
    "asan_",
    "lsan_",
)


@dataclass(frozen=True, slots=True)
class Frame:
    func: str
    file: str
    line: int | None = None

    @property
    def is_runtime(self) -> bool:
        return any(marker in self.file for marker in _RUNTIME_FILES)


class Attributor:
    """Sabe quais ficheiros sao do aluno e quais sao do harness.

    `student_roots` sao os diretorios cujo conteudo e codigo do aluno.
    `harness_roots` sao os diretorios dos testes. Um caminho que nao caia em
    nenhum dos dois fica `UNKNOWN`, nunca `STUDENT` — na duvida, nao se culpa
    a pessoa.
    """

    def __init__(
        self,
        student_roots: list[Path] | None = None,
        harness_roots: list[Path] | None = None,
        student_files: list[str] | None = None,
    ) -> None:
        self.student_roots = [Path(p).resolve() for p in (student_roots or [])]
        self.harness_roots = [Path(p).resolve() for p in (harness_roots or [])]
        # Nomes base, para quando a trace so traz `main.c` sem caminho completo.
        self.student_files = {PurePath(f).name for f in (student_files or [])}

    # -- classificacao de um unico caminho ---------------------------------

    def classify_path(self, raw: str) -> Fault:
        if not raw:
            return Fault.UNKNOWN
        path = raw.split(":", 1)[0]
        name = PurePath(path).name
        if any(marker in path for marker in _RUNTIME_FILES):
            return Fault.ENVIRONMENT

        try:
            resolved = Path(path).resolve()
        except (OSError, ValueError):
            resolved = None

        if resolved is not None:
            # O harness e verificado primeiro: um tests/ dentro da arvore do
            # aluno continua a ser harness.
            for root in self.harness_roots:
                if self._within(resolved, root):
                    return Fault.HARNESS
            for root in self.student_roots:
                if self._within(resolved, root):
                    return Fault.STUDENT

        if name in self.student_files:
            return Fault.STUDENT
        # Heuristica de ultimo recurso, so para o harness: um caminho que
        # contenha um segmento `tests`/`test` nao e do aluno.
        parts = {p.lower() for p in PurePath(path).parts}
        if parts & {"tests", "test", "tester", "harness"}:
            return Fault.HARNESS
        return Fault.UNKNOWN

    @staticmethod
    def _within(path: Path, root: Path) -> bool:
        return path == root or root in path.parents

    # -- parsing de traces -------------------------------------------------

    def parse_frames(self, text: str) -> list[Frame]:
        frames: list[Frame] = []
        for line in text.splitlines():
            match = _ASAN_FRAME.match(line)
            if match:
                frames.append(
                    Frame(match.group("func"), match.group("file") or "", None)
                )
                continue
            match = _VALGRIND_FRAME.match(line)
            if match:
                line_no = match.group("line")
                frames.append(
                    Frame(
                        match.group("func"),
                        match.group("file"),
                        int(line_no) if line_no else None,
                    )
                )
        return frames

    def blame(self, text: str) -> tuple[Fault, Frame | None]:
        """Atribui a culpa de um bloco de erro.

        Percorre os frames de dentro para fora, ignorando o runtime, e devolve o
        primeiro que seja atribuivel. Se existir qualquer frame do aluno, a culpa
        e dele — o `malloc` interno da libc nao interessa. Se nao existir nenhum
        e houver frames do harness, a culpa e do harness.
        """
        frames = [f for f in self.parse_frames(text) if not f.is_runtime]
        if not frames:
            return Fault.UNKNOWN, None

        harness_frame: Frame | None = None
        for frame in frames:
            fault = self.classify_path(frame.file)
            if fault is Fault.STUDENT:
                return Fault.STUDENT, frame
            if fault is Fault.HARNESS and harness_frame is None:
                harness_frame = frame

        if harness_frame is not None:
            return Fault.HARNESS, harness_frame
        return Fault.UNKNOWN, frames[0]


# ---------------------------------------------------------------------------
#  Conversao de saida de sanitizer / valgrind em Findings atribuidos
# ---------------------------------------------------------------------------


def _split_blocks(text: str) -> list[str]:
    """Separa a saida em blocos de erro.

    O ASan separa por linhas de `===`; cada cabecalho de leak comeca um bloco.
    """
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        starts_block = bool(
            _ASAN_LEAK_HEADER.search(line)
            or _ASAN_ERROR_HEADER.search(line)
            or _VALGRIND_LEAK.search(line)
        )
        if starts_block and current:
            blocks.append("\n".join(current))
            current = []
        current.append(line)
    if current:
        blocks.append("\n".join(current))
    return [b for b in blocks if b.strip()]


def findings_from_memory_output(
    text: str,
    attributor: Attributor,
) -> list[Finding]:
    """Transforma saida de ASan/LSan/valgrind em Findings com culpa atribuida."""
    results: list[Finding] = []
    seen: set[tuple[str, str, Fault]] = set()

    for block in _split_blocks(text):
        leak = _ASAN_LEAK_HEADER.search(block) or _VALGRIND_LEAK.search(block)
        error = _ASAN_ERROR_HEADER.search(block)
        if not leak and not error:
            continue

        fault, frame = attributor.blame(block)

        if leak:
            nbytes = leak.group("bytes")
            kind = leak.group("kind").lower()
            title = f"Memoria perdida: {nbytes} bytes ({kind})"
            severity = Severity.LEAK
        else:
            kind = error.group("kind")
            title = f"Erro de memoria: {kind}"
            severity = Severity.LEAK

        key = (title, frame.file if frame else "", fault)
        if key in seen:
            continue
        seen.add(key)

        if fault is Fault.STUDENT:
            why = "Alocaste memoria que nunca e libertada, ou acedeste fora dos limites."
            fix = (
                "Procura o malloc/calloc correspondente e garante um free em todos os "
                "caminhos de saida, incluindo os de erro."
            )
        elif fault is Fault.HARNESS:
            why = (
                "A fuga vem do codigo de teste, nao do teu. Medimos este caso real: o "
                "harness do war-machine faz malloc(15) no proprio main.c e nunca liberta."
            )
            fix = "Ignora este achado. O teu codigo nao foi posto em causa por aqui."
        else:
            why = "Nao foi possivel determinar a origem desta fuga."
            fix = "Corre com -v para ver a stack trace completa."

        results.append(
            Finding(
                severity=severity,
                title=title,
                fault=fault,
                why=why,
                fix=fix,
                file=frame.file.split(":", 1)[0] if frame else None,
                line=frame.line if frame else None,
                evidence=block.strip(),
            )
        )
    return results
