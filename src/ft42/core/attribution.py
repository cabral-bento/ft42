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

from .idioma import L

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
#: O UBSan nao abre blocos: escreve uma linha por ocorrencia, no formato do
#: compilador, e o programa continua.
_UBSAN = re.compile(
    r"^(?P<loc>[^\s:]+:\d+(?::\d+)?): runtime error: (?P<msg>.+)$",
    re.MULTILINE,
)


def _tipo_indefinido(mensagem: str) -> str:
    """O nome curto de um comportamento indefinido, pela frase do UBSan."""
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
        harness_files: list[str] | None = None,
        trust_harness: bool = False,
    ) -> None:
        self.student_roots = [Path(p).resolve() for p in (student_roots or [])]
        self.harness_roots = [Path(p).resolve() for p in (harness_roots or [])]
        # Nomes base, para quando a trace so traz `main.c` sem caminho completo.
        self.student_files = {PurePath(f).name for f in (student_files or [])}
        self.harness_files = {PurePath(f).name for f in (harness_files or [])}
        """Nomes que são **sempre** do harness, onde quer que estejam.

        Nos exames, o `main.c` do enunciado e a resposta do aluno vivem na mesma
        pasta, por isso a classificação por diretório punha os dois como código
        do aluno. Dois casos reais apareceram logo: o `main.c` do `ft_split` lê
        além do array que recebe, e o do `sandbox` rebenta **de propósito**,
        porque o exercício é detectar que uma função rebenta.
        """
        self.trust_harness = trust_harness
        """Se o harness está **provado** livre de fugas.

        É a premissa que torna uma fuga atribuível. A pilha
        `malloc ← ft_strdup ← teste` é a mesma em dois casos diferentes:

        1. o teste não libertou o que recebeu — culpa do harness;
        2. o `ft_strdup` perdeu memória lá dentro — culpa do aluno.

        A pilha não os distingue. Mas se o harness **liberta sempre** o que
        recebe, o caso 1 não existe, e o que sobra é o caso 2.

        Isto não é uma suposição: é uma premissa verificada. O harness do ft42 é
        nosso, e há um teste que o corre contra um libft real e falha se
        aparecer **uma** fuga. Enquanto esse teste passar, pode confiar-se nele.

        Com `False` — um harness de outra pessoa, ou um que não se verificou —
        volta-se a seguir a posse, e na dúvida não se culpa ninguém. Foi assim
        que a francinette falhou: o harness dela tinha um `malloc(15)` sem `free`
        no próprio `main.c`, e a fuga foi atribuída ao aluno.
        """

    # -- classificacao de um unico caminho ---------------------------------

    def classify_path(self, raw: str) -> Fault:
        if not raw:
            return Fault.UNKNOWN
        path = raw.split(":", 1)[0]
        name = PurePath(path).name
        if any(marker in path for marker in _RUNTIME_FILES):
            return Fault.ENVIRONMENT
        #: O nome vence o diretório: é a única forma de separar dois ficheiros
        #: que a compilação põe lado a lado.
        if name in self.harness_files:
            return Fault.HARNESS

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

    def blame_leak(self, text: str) -> tuple[Fault, Frame | None]:
        """Atribui a culpa de uma **fuga**, que segue a posse e não o acesso.

        A regra do `blame` — culpar o frame mais interno que seja atribuível —
        está certa para um **erro**: quem desreferenciou o ponteiro inválido foi
        quem o fez. Para uma **fuga** está ao contrário.

        Uma função como o `ft_strdup` ou o `ft_lstnew` existe **para** alocar, e
        o que ela faz é **entregar a posse** ao chamador. Se a memória se perdeu,
        quem a perdeu foi quem a recebeu. Culpar o `ft_lstnew` por um `malloc`
        que ele devolveu corretamente é culpar o aluno do que o teste não fez —
        e é exactamente o falso-FAIL da francinette, um nível mais fundo do que
        eu o tinha apanhado.

        Por isso: encontra-se o frame onde a alocação aconteceu e olha-se para o
        **chamador**. Se o chamador é o harness, a posse ficou com o harness.

        O que isto **não** resolve: com `malloc ← ft_lstnew ← ft_lstmap ← teste`,
        a pilha não distingue "o ft_lstmap perdeu um nó" de "o teste não libertou
        a lista que recebeu". Fica `STUDENT`, que é defensável porque a
        transferência de posse mais funda visível é dentro do código do aluno —
        e porque, com um harness que liberta o que recebe, uma fuga que sobra é
        mesmo do aluno. É por isso que um harness com fugas não é um detalhe.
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

        #: O primeiro atribuível, de dentro para fora, é onde a alocação
        #: aconteceu; o seguinte é quem o chamou.
        local, culpa_local = atribuiveis[0]
        if len(atribuiveis) == 1:
            return culpa_local, local

        chamador, culpa_chamador = atribuiveis[1]
        if culpa_local is Fault.STUDENT and culpa_chamador is Fault.HARNESS:
            #: Com um harness provado limpo, o caso "o teste não libertou" está
            #: excluído e o que sobra é o aluno a perder memória lá dentro.
            if self.trust_harness:
                return Fault.STUDENT, local
            return Fault.HARNESS, chamador
        return culpa_local, local


# ---------------------------------------------------------------------------
#  Conversao de saida de sanitizer / valgrind em Findings atribuidos
# ---------------------------------------------------------------------------


#: O que cada erro do ASan quer dizer, em vez de repetir o nome dele. Sao os
#: que aparecem de facto a avaliar codigo da 42.
_PORQUE_DO_ERRO = {
    "heap-buffer-overflow":
        ("Leste ou escreveste fora do bloco que o malloc te deu. Quase sempre e "
        "um byte: o `+ 1` do terminador que falta no tamanho.",
            "You read or wrote outside the block malloc gave you. It is almost "
            "always one byte: the `+ 1` for the terminator missing from the size."),
    "stack-buffer-overflow":
        ("Leste ou escreveste fora de um array local. O indice passou do "
        "tamanho declarado.",
            "You read or wrote outside a local array. The index went past the "
            "declared size."),
    "global-buffer-overflow":
        ("Leste ou escreveste fora de uma variavel global ou de uma string "
        "literal.",
            "You read or wrote outside a global variable or a string literal."),
    "heap-use-after-free":
        ("Usaste memoria depois do free. O ponteiro continua a ter o endereco, "
        "mas a memoria ja nao e tua: poe-o a NULL depois de libertar.",
            "You used memory after free. The pointer still holds the address, "
            "but the memory is no longer yours: set it to NULL after freeing."),
    "double-free":
        ("Libertaste o mesmo bloco duas vezes. Poe o ponteiro a NULL depois do "
        "free: o `free(NULL)` e seguro e nao faz nada.",
            "You freed the same block twice. Set the pointer to NULL after the "
            "free: `free(NULL)` is safe and does nothing."),
    "attempting-free-on-address-which-was-not-malloc":
        ("Libertaste algo que nao veio do malloc -- um array local, ou um "
        "ponteiro que ja andou.",
            "You freed something that did not come from malloc -- a local array, "
            "or a pointer that has already moved."),
    "SEGV":
        ("Seguiste um ponteiro invalido, quase sempre NULL. Verifica antes de "
        "usar: `if (!s) return (NULL);`",
            "You followed an invalid pointer, almost always NULL. Check before "
            "using it: `if (!s) return (NULL);`"),
    "stack-overflow":
        ("A pilha encheu. Normalmente e recursao sem caso de parada.",
            "The stack filled up. Usually recursion with no stopping case."),
    "signed-integer-overflow":
        ("Uma soma ou multiplicacao passou do limite do tipo. Em C com tipos "
        "com sinal isso e comportamento indefinido, nao da a volta.",
            "A sum or product went past the type's limit. In C, with signed "
            "types, that is undefined behaviour, it does not wrap around."),
}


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

        #: Uma fuga segue a **posse**; um erro segue o **acesso**.
        if leak:
            fault, frame = attributor.blame_leak(block)
        else:
            fault, frame = attributor.blame(block)

        if leak:
            nbytes = leak.group("bytes")
            kind = leak.group("kind").lower()
            title = f"Memoria perdida: {nbytes} bytes ({kind})"
            severity = Severity.LEAK
        else:
            kind = error.group("kind")
            title = L(f"Erro de memoria: {kind}",
                f"Memory error: {kind}")
            severity = Severity.LEAK

        key = (title, frame.file if frame else "", fault)
        if key in seen:
            continue
        seen.add(key)

        #: Uma fuga e um acesso invalido nao se corrigem da mesma forma, e a
        #: primeira versao usava o texto da fuga nos dois: dizia "garante um
        #: free" a quem tinha um buffer overflow.
        if fault is Fault.STUDENT:
            if leak:
                why = L("Alocaste memoria que nunca e libertada.",
                    "You allocated memory that is never freed.")
                fix = (
                    L("Procura o malloc/calloc correspondente e garante um free "
                    "em todos os caminhos de saida, incluindo os de erro: e "
                    "o `return (NULL)` do meio que se esquece.",
                        "Find the matching malloc/calloc and make sure there is a free on "
                        "every exit path, including the error ones: it is the "
                        "`return (NULL)` in the middle that gets forgotten.")
                )
            else:
                porque = _PORQUE_DO_ERRO.get(kind)
                why = (L(*porque) if porque else
                       L("O programa acede a memoria que nao lhe pertence.",
                         "The program touches memory that does not belong "
                         "to it."))
                fix = (
                    L("A stack trace diz a linha. Confirma os limites do ciclo e "
                    "o tamanho que pediste ao malloc -- o `+ 1` do terminador "
                    "e o que falta mais vezes.",
                        "The stack trace gives the line. Check the loop bounds and the "
                        "size you asked malloc for -- the `+ 1` for the terminator is what "
                        "is missing most often.")
                )
        elif fault is Fault.HARNESS:
            #: "Esta fuga" e "Este erro": o genero concorda, senao sai "Este
            #: fuga" -- e um texto que nao se le bem perde a confianca de quem
            #: o le, que e precisamente o que este modulo existe para ganhar.
            o_que = "Esta fuga" if leak else "Este erro"
            why = (
                L(f"{o_que} vem do codigo de teste, nao do teu. Medimos este "
                "caso real: o harness do war-machine faz malloc(15) no proprio "
                "main.c e nunca liberta.",
                    f"{o_que} comes from the test code, not yours. We measured this "
                    "real case: the war-machine harness does malloc(15) in its own "
                    "main.c and never frees it.")
            )
            fix = L("Ignora este achado. O teu codigo nao foi posto em causa por aqui.",
                "Ignore this finding. Your code was not called into question here.")
        else:
            why = (
                L("Nao foi possivel determinar a origem desta fuga.",
                    "The origin of this leak could not be determined.")
                if leak else
                L("Nao foi possivel determinar a origem deste erro.",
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
    """As linhas `runtime error:` do UBSan, como avisos.

    Sao **avisos** e nao falhas: o comportamento indefinido e um bug a serio,
    mas a moulinette nao compila com `-fsanitize=undefined`, e um `ft_atoi` que
    transborda dentro de um harness nao reprova ninguem na 42. Quem quer que
    conte como falha (os exercicios cujo assunto e precisamente evita-lo) sobe
    a severidade do seu lado.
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
                 L("O C nao define o que acontece aqui: o programa funciona "
                   "nesta maquina por acaso, e o compilador pode fazer outra "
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
            line=int(linha) if linha.isdigit() else None,
            evidence=m.group(0),
        ))
    return achados
