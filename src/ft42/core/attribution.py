"""Decides whose fault a memory error is.

A measured motivation, not a hypothetical one. On 2026-11-29 we ran francinette
on a correct Libft. The `war-machine` suite reported `Failed tests: strlcat`. We
looked:

  - the output diff showed `Expected` and `Your result` byte-for-byte identical;
  - AddressSanitizer reported `15 byte(s) leaked in 1 allocation(s)` at
    `tests/Part1_functions/ft_strlcat/main.c:34`;
  - that line is a `malloc(15)` in the `main.c` **of the tester itself**, without
    a single `free` in the file.

The leak was the harness's and was attributed to the student. We then compared
the implementation with libbsd's `strlcat` over 65 combinations: zero
divergences. The code was correct and the tool sent the person hunting a
non-existent bug.

This module exists so that does not happen again: it reads the stack trace, finds
the first frame that belongs to the student's code and assigns blame based on that.
"""

from __future__ import annotations

from .idioma import L

import re
from dataclasses import dataclass
from pathlib import Path, PurePath

from .verdict import Fault, Finding, Severity

# ---------------------------------------------------------------------------
#  Frame recognition
# ---------------------------------------------------------------------------

# AddressSanitizer / LeakSanitizer:
#     #1 0x5aa54b72dc3c in main /path/to/main.c:34:23
_ASAN_FRAME = re.compile(
    r"^\s*#(?P<depth>\d+)\s+0x[0-9a-f]+\s+in\s+(?P<func>\S+)"
    r"(?:\s+(?P<file>[^\s:]+(?::\d+)*))?",
)

# Valgrind. Each line comes prefixed with the pid, so the `==\d+==` is mandatory
# to tolerate:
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
#: UBSan does not open blocks: it writes one line per occurrence, in the
#: compiler's format, and the program continues.
_UBSAN = re.compile(
    r"^(?P<loc>[^\s:]+:\d+(?::\d+)?): runtime error: (?P<msg>.+)$",
    re.MULTILINE,
)


def _tipo_indefinido(mensagem: str) -> str:
    """The short name of an undefined behaviour, from UBSan's phrasing."""
    m = mensagem.lower()
    if ("signed integer overflow" in m or "negation of" in m
            or "cannot be represented in type" in m):
        return "signed-integer-overflow"
    if "shift" in m:
        return "shift-out-of-bounds"
    if "division by zero" in m:
        return "division-by-zero"
    if "null pointer" in m:
        return "null-pointer"
    if "misaligned" in m:
        return "misaligned-access"
    if "out of bounds" in m:
        return "index-out-of-bounds"
    return "undefined-behaviour"
_VALGRIND_LEAK = re.compile(
    r"(?P<bytes>[\d,]+) bytes in (?P<blocks>[\d,]+) blocks are (?P<kind>definitely|indirectly|possibly) lost",
)

# Files that are never the student's, even if they appear in their path.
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
    """Knows which files are the student's and which are the harness's.

    `student_roots` are the directories whose content is the student's code.
    `harness_roots` are the test directories. A path that falls in neither stays
    `UNKNOWN`, never `STUDENT` — when in doubt, the person is not blamed.
    """

    def __init__(
        self,
        student_roots: list[Path] | None = None,
        harness_roots: list[Path] | None = None,
        student_files: list[str] | None = None,
        harness_files: list[str] | None = None,
        trust_harness: bool = False,
    ) -> None:
        self.student_roots = [Path(p).resolve() for p in (student_roots or [])]
        self.harness_roots = [Path(p).resolve() for p in (harness_roots or [])]
        # Base names, for when the trace only brings `main.c` with no full path.
        self.student_files = {PurePath(f).name for f in (student_files or [])}
        self.harness_files = {PurePath(f).name for f in (harness_files or [])}
        """Names that are **always** the harness's, wherever they are.

        In the exams, the statement's `main.c` and the student's answer live in
        the same folder, so classification by directory put both as the
        student's code. Two real cases showed up at once: `ft_split`'s `main.c`
        reads past the array it receives, and `sandbox`'s bursts **on purpose**,
        because the exercise is to detect that a function bursts.
        """
        self.trust_harness = trust_harness
        """Whether the harness is **proven** leak-free.

        It is the premise that makes a leak attributable. The stack
        `malloc ← ft_strdup ← test` is the same in two different cases:

        1. the test did not free what it received — the harness's fault;
        2. `ft_strdup` lost memory inside — the student's fault.

        The stack does not tell them apart. But if the harness **always frees**
        what it receives, case 1 does not exist, and what remains is case 2.

        This is not an assumption: it is a verified premise. The ft42 harness is
        ours, and there is a test that runs it against a real libft and fails if
        **one** leak appears. While that test passes, it can be trusted.

        With `False` — someone else's harness, or one not verified — we go back
        to following ownership, and when in doubt blame nobody. That is how
        francinette failed: its harness had a `malloc(15)` with no `free` in its
        own `main.c`, and the leak was attributed to the student.
        """

    # -- classification of a single path -----------------------------------

    def classify_path(self, raw: str) -> Fault:
        if not raw:
            return Fault.UNKNOWN
        path = raw.split(":", 1)[0]
        name = PurePath(path).name
        if any(marker in path for marker in _RUNTIME_FILES):
            return Fault.ENVIRONMENT
        #: The name beats the directory: it is the only way to separate two
        #: files that compilation places side by side.
        if name in self.harness_files:
            return Fault.HARNESS

        try:
            resolved = Path(path).resolve()
        except (OSError, ValueError):
            resolved = None

        if resolved is not None:
            # The harness is checked first: a tests/ inside the student's tree
            # is still harness.
            for root in self.harness_roots:
                if self._within(resolved, root):
                    return Fault.HARNESS
            for root in self.student_roots:
                if self._within(resolved, root):
                    return Fault.STUDENT

        if name in self.student_files:
            return Fault.STUDENT
        # Last-resort heuristic, only for the harness: a path containing a
        # `tests`/`test` segment is not the student's.
        parts = {p.lower() for p in PurePath(path).parts}
        if parts & {"tests", "test", "tester", "harness"}:
            return Fault.HARNESS
        return Fault.UNKNOWN

    @staticmethod
    def _within(path: Path, root: Path) -> bool:
        return path == root or root in path.parents

    # -- parsing traces ----------------------------------------------------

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
        """Assigns blame for an error block.

        Walks the frames from inside out, ignoring the runtime, and returns the
        first attributable one. If there is any student frame, the fault is
        theirs — the libc's internal `malloc` does not matter. If there is none
        and there are harness frames, the fault is the harness's.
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

    def blame_leak(self, text: str) -> tuple[Fault, Frame | None]:
        """Assigns blame for a **leak**, which follows ownership and not access.

        The `blame` rule — blame the innermost attributable frame — is right for
        an **error**: whoever dereferenced the invalid pointer did it. For a
        **leak** it is the other way around.

        A function like `ft_strdup` or `ft_lstnew` exists **to** allocate, and
        what it does is **hand ownership** to the caller. If the memory was
        lost, whoever lost it is whoever received it. Blaming `ft_lstnew` for a
        `malloc` it returned correctly is blaming the student for what the test
        did not do — and it is exactly francinette's false FAIL, one level
        deeper than I had caught it.

        So: we find the frame where the allocation happened and look at the
        **caller**. If the caller is the harness, ownership stayed with the harness.

        What this does **not** solve: with `malloc ← ft_lstnew ← ft_lstmap ← test`,
        the stack does not tell "ft_lstmap lost a node" from "the test did not
        free the list it received". It stays `STUDENT`, which is defensible
        because the deepest visible ownership transfer is inside the student's
        code — and because, with a harness that frees what it receives, a leak
        that remains really is the student's. That is why a leaking harness is
        not a detail.
        """
        frames = [f for f in self.parse_frames(text) if not f.is_runtime]
        if not frames:
            return Fault.UNKNOWN, None

        atribuiveis = [
            (frame, self.classify_path(frame.file))
            for frame in frames
        ]
        atribuiveis = [
            (frame, fault) for frame, fault in atribuiveis
            if fault in (Fault.STUDENT, Fault.HARNESS)
        ]
        if not atribuiveis:
            return self.blame(text)

        #: The first attributable one, from inside out, is where the allocation
        #: happened; the next is who called it.
        local, culpa_local = atribuiveis[0]
        if len(atribuiveis) == 1:
            return culpa_local, local

        chamador, culpa_chamador = atribuiveis[1]
        if culpa_local is Fault.STUDENT and culpa_chamador is Fault.HARNESS:
            #: With a harness proven clean, the case "the test did not free" is
            #: excluded and what remains is the student losing memory inside.
            if self.trust_harness:
                return Fault.STUDENT, local
            return Fault.HARNESS, chamador
        return culpa_local, local


# ---------------------------------------------------------------------------
#  Converting sanitizer / valgrind output into attributed Findings
# ---------------------------------------------------------------------------


#: What each ASan error means, instead of repeating its name. They are the ones
#: that actually appear when evaluating 42 code.
def lost_memory() -> str:
    """How the title of a leak starts. `cex` finds the leaks by it."""
    return L("Memória perdida", "Lost memory", "Mémoire perdue")


_PORQUE_DO_ERRO = {
    "heap-buffer-overflow":
        ("Leste ou escreveste fora do bloco que o malloc te deu. Quase sempre é "
        "um byte: o `+ 1` do terminador que falta no tamanho.",
            "You read or wrote outside the block malloc gave you. It is almost "
            "always one byte: the `+ 1` for the terminator missing from the size.",
            "Tu as lu ou écrit hors du bloc donné par malloc. C'est presque "
            "toujours un octet : le `+ 1` du terminateur oublié dans la "
            "taille."),
    "stack-buffer-overflow":
        ("Leste ou escreveste fora de um array local. O índice passou do "
        "tamanho declarado.",
            "You read or wrote outside a local array. The index went past the "
            "declared size.",
            "Tu as lu ou écrit hors d'un tableau local. L'indice a dépassé la "
            "taille déclarée."),
    "global-buffer-overflow":
        ("Leste ou escreveste fora de uma variável global ou de uma string "
        "literal.",
            "You read or wrote outside a global variable or a string literal.",
            "Tu as lu ou écrit hors d'une variable globale ou d'une chaîne "
            "littérale."),
    "heap-use-after-free":
        ("Usaste memória depois do free. O ponteiro continua a ter o endereço, "
        "mas a memória já não é tua: põe-o a NULL depois de libertar.",
            "You used memory after free. The pointer still holds the address, "
            "but the memory is no longer yours: set it to NULL after freeing.",
            "Tu as utilisé de la mémoire après le free. Le pointeur garde "
            "l'adresse, mais la mémoire n'est plus à toi : mets-le à NULL "
            "après avoir libéré."),
    "double-free":
        ("Libertaste o mesmo bloco duas vezes. Põe o ponteiro a NULL depois do "
        "free: o `free(NULL)` é seguro e não faz nada.",
            "You freed the same block twice. Set the pointer to NULL after the "
            "free: `free(NULL)` is safe and does nothing.",
            "Tu as libéré deux fois le même bloc. Mets le pointeur à NULL "
            "après le free : `free(NULL)` est sûr et ne fait rien."),
    "attempting-free-on-address-which-was-not-malloc":
        ("Libertaste algo que não veio do malloc -- um array local, ou um "
        "ponteiro que já andou.",
            "You freed something that did not come from malloc -- a local array, "
            "or a pointer that has already moved.",
            "Tu as libéré quelque chose qui ne vient pas de malloc : un "
            "tableau local, ou un pointeur qui a déjà avancé."),
    "SEGV":
        ("Seguiste um ponteiro inválido, quase sempre NULL. Verifica antes de "
        "usar: `if (!s) return (NULL);`",
            "You followed an invalid pointer, almost always NULL. Check before "
            "using it: `if (!s) return (NULL);`",
            "Tu as suivi un pointeur invalide, presque toujours NULL. Vérifie "
            "avant de l'utiliser : `if (!s) return (NULL);`"),
    "stack-overflow":
        ("A pilha encheu. Normalmente é recursão sem caso de parada.",
            "The stack filled up. Usually recursion with no stopping case.",
            "La pile est pleine. C'est souvent une récursion sans cas "
            "d'arrêt."),
    "signed-integer-overflow":
        ("Uma soma ou multiplicação passou do limite do tipo. Em C com tipos "
        "com sinal isso é comportamento indefinido, não dá a volta.",
            "A sum or product went past the type's limit. In C, with signed "
            "types, that is undefined behaviour, it does not wrap around.",
            "Une somme ou un produit a dépassé la limite du type. En C, avec "
            "des types signés, c'est un comportement indéfini."),
}


def _split_blocks(text: str) -> list[str]:
    """Splits the output into error blocks.

    ASan separates with `===` lines; each leak header begins a block.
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


def _do_aluno(kind: str, leak: bool) -> tuple[str, str]:
    """Why and what to do, when it is in the student's code."""
    if leak:
        why = L("Alocaste memória que nunca é libertada.",
            "You allocated memory that is never freed.",
            "Tu as alloué de la mémoire qui n'est jamais libérée.")
        fix = (
            L("Procura o malloc/calloc correspondente e garante um free "
            "em todos os caminhos de saída, incluindo os de erro: é "
            "o `return (NULL)` do meio que se esquece.",
                "Find the matching malloc/calloc and make sure there is a free on "
                "every exit path, including the error ones: it is the "
                "`return (NULL)` in the middle that gets forgotten.",
                "Cherche le malloc/calloc correspondant et assure un "
                "free sur chaque sortie, erreurs comprises : c'est le "
                "`return (NULL)` du milieu qu'on oublie.")
        )
    else:
        porque = _PORQUE_DO_ERRO.get(kind)
        why = (L(*porque) if porque else
               L("O programa acede a memória que não lhe pertence.",
                 "The program touches memory that does not belong "
                 "to it.",
                 "Le programme accède à une mémoire qui n'est pas à "
                 "lui."))
        fix = (
            L("A stack trace diz a linha. Confirma os limites do ciclo e "
            "o tamanho que pediste ao malloc -- o `+ 1` do terminador "
            "é o que falta mais vezes.",
                "The stack trace gives the line. Check the loop bounds and the "
                "size you asked malloc for -- the `+ 1` for the terminator is what "
                "is missing most often.",
                "La trace donne la ligne. Vérifie les bornes de la "
                "boucle et la taille demandée à malloc : c'est le "
                "`+ 1` du terminateur qui manque le plus souvent.")
        )
    return why, fix


def findings_from_memory_output(
    text: str,
    attributor: Attributor,
) -> list[Finding]:
    """Turns ASan/LSan/valgrind output into Findings with blame assigned."""
    results: list[Finding] = []
    seen: set[tuple[str, str, Fault]] = set()

    for block in _split_blocks(text):
        leak = _ASAN_LEAK_HEADER.search(block) or _VALGRIND_LEAK.search(block)
        error = _ASAN_ERROR_HEADER.search(block)
        if not leak and not error:
            continue

        #: A leak follows **ownership**; an error follows **access**.
        if leak:
            fault, frame = attributor.blame_leak(block)
        else:
            fault, frame = attributor.blame(block)

        if leak:
            nbytes = leak.group("bytes")
            kind = leak.group("kind").lower()
            title = f"{lost_memory()}: {nbytes} bytes ({kind})"
            severity = Severity.LEAK
        else:
            kind = error.group("kind")
            title = L(f"Erro de memória: {kind}", f"Memory error: {kind}",
                      f"Erreur de mémoire : {kind}")
            severity = Severity.LEAK

        key = (title, frame.file if frame else "", fault)
        if key in seen:
            continue
        seen.add(key)

        #: A leak and an invalid access are not fixed the same way, and the
        #: first version used the leak text for both: it said "make sure there
        #: is a free" to someone with a buffer overflow.
        if fault is Fault.STUDENT:
            why, fix = _do_aluno(kind, bool(leak))
        elif fault is Fault.HARNESS:
            #: "Esta fuga" and "Este erro": the gender agrees, otherwise it comes
            #: out as "Este fuga" -- and text that does not read well loses the
            #: trust of whoever reads it, which is precisely what this module
            #: exists to earn.
            o_que = (L("Esta fuga", "This leak") if leak
                     else L("Este erro", "This error"))
            why = (
                L(f"{o_que} vem do código de teste, não do teu. Medimos este "
                "caso real: o harness do war-machine faz malloc(15) no próprio "
                "main.c e nunca liberta.",
                    f"{o_que} comes from the test code, not yours. We measured this "
                    "real case: the war-machine harness does malloc(15) in its own "
                    "main.c and never frees it.")
            )
            fix = L("Ignora este achado. O teu código não foi posto em causa por aqui.",
                "Ignore this finding. Your code was not called into question here.")
        else:
            why = (
                L("Não foi possível determinar a origem desta fuga.",
                    "The origin of this leak could not be determined.")
                if leak else
                L("Não foi possível determinar a origem deste erro.",
                    "The origin of this error could not be determined.")
            )
            fix = "A stack trace completa esta na evidencia deste achado."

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
    results.extend(_indefinidos(text, attributor))
    return results


def _indefinidos(text: str, attributor: Attributor) -> list[Finding]:
    """UBSan's `runtime error:` lines, as warnings.

    They are **warnings** and not failures: undefined behaviour is a real bug,
    but the moulinette does not compile with `-fsanitize=undefined`, and an
    `ft_atoi` that overflows inside a harness fails nobody at 42. Whoever wants
    it to count as a failure (the exercises whose very subject is avoiding it)
    raises the severity on their side.
    """
    achados: list[Finding] = []
    vistos: set[tuple[str, str]] = set()
    for m in _UBSAN.finditer(text):
        tipo = _tipo_indefinido(m.group("msg"))
        local = m.group("loc")
        if (tipo, local) in vistos:
            continue
        vistos.add((tipo, local))
        fault = attributor.classify_path(local)
        ficheiro, _, resto = local.partition(":")
        linha = resto.split(":", 1)[0]
        porque = _PORQUE_DO_ERRO.get(tipo)
        achados.append(Finding(
            severity=(Severity.HINT if fault is Fault.HARNESS
                      else Severity.WARN),
            title=L(f"Comportamento indefinido: {tipo}",
                    f"Undefined behaviour: {tipo}"),
            fault=fault,
            why=(L(*porque) if porque else
                 L("O C não define o que acontece aqui: o programa funciona "
                   "nesta máquina por acaso, e o compilador pode fazer outra "
                   "coisa noutra.",
                   "C does not define what happens here: the program works "
                   "on this machine by chance, and the compiler may do "
                   "something else on another.")),
            fix=L("Reescreve a conta para que nunca saia do tipo: compara com "
                  "o limite **antes** de a fazer, ou usa um tipo maior.",
                  "Rewrite the computation so it never leaves the type: "
                  "compare with the limit **before** doing it, or use a "
                  "wider type."),
            file=PurePath(ficheiro).name,
            line=int(linha) if linha.isdecimal() else None,
            evidence=m.group(0),
        ))
    return achados
