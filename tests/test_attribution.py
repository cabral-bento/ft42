"""Tests for fault attribution.

The first two use REAL output captured on 2026-11-29 running francinette over a
correct Libft. They are the reason this module exists.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.attribution import Attributor, findings_from_memory_output  # noqa: E402
from ft42.core.verdict import Fault, Report, Severity  # noqa: E402

# Literal LeakSanitizer output, caught in
# francinette/temp/libft/war-machine/errors.log
WAR_MACHINE_LEAK = """\
=================================================================
==343151==ERROR: LeakSanitizer: detected memory leaks

Direct leak of 15 byte(s) in 1 object(s) allocated from:
    #0 0x5aa54b6e9918 in malloc (/home/cabral/francinette/temp/libft/war-machine/user_exe+0xd1918)
    #1 0x5aa54b72dc3c in main /home/cabral/francinette/temp/libft/war-machine/tests/Part1_functions/ft_strlcat/main.c:34:23
    #2 0x79bf0742a600 in __libc_start_call_main csu/../sysdeps/nptl/libc_start_call_main.h:59:16
    #3 0x79bf0742a717 in __libc_start_main csu/../csu/libc-start.c:360:3
    #4 0x5aa54b644374 in _start (/home/cabral/francinette/temp/libft/war-machine/user_exe+0x2c374)

SUMMARY: AddressSanitizer: 15 byte(s) leaked in 1 allocation(s).
"""

STUDENT_LEAK = """\
=================================================================
==99999==ERROR: LeakSanitizer: detected memory leaks

Direct leak of 42 byte(s) in 2 object(s) allocated from:
    #0 0x111111111111 in malloc (/tmp/aluno/exe+0xd1918)
    #1 0x222222222222 in ft_split /tmp/aluno/src/ft_split.c:57:12
    #2 0x333333333333 in main /tmp/harness/tests/main.c:10:5
    #3 0x444444444444 in __libc_start_main csu/../csu/libc-start.c:360:3

SUMMARY: AddressSanitizer: 42 byte(s) leaked in 2 allocation(s).
"""

VALGRIND_STUDENT = """\
==12345== 24 bytes in 1 blocks are definitely lost in loss record 1 of 1
==12345==    at 0x4848899: malloc (vg_replace_malloc.c:446)
==12345==    by 0x109201: ft_strdup (ft_strdup.c:21)
==12345==    by 0x1092F0: main (main.c:8)
"""


def _attributor() -> Attributor:
    """How it would be assembled in a real francinette run."""
    base = Path("/home/cabral/francinette/temp/libft")
    return Attributor(
        student_roots=[base / "__my_srcs"],
        harness_roots=[base / "war-machine" / "tests"],
        student_files=["ft_strlcat.c", "ft_strlen.c"],
    )


# ---------------------------------------------------------------------------
#  The false FAIL that motivated the module
# ---------------------------------------------------------------------------


def test_fuga_do_harness_nao_e_culpa_do_aluno():
    fault, frame = _attributor().blame(WAR_MACHINE_LEAK)
    assert fault is Fault.HARNESS
    assert frame is not None
    assert "Part1_functions/ft_strlcat/main.c" in frame.file


def test_fuga_do_harness_nao_reprova_o_aluno():
    findings = findings_from_memory_output(WAR_MACHINE_LEAK, _attributor())
    assert len(findings) == 1
    finding = findings[0]

    assert finding.severity is Severity.LEAK
    assert finding.fault is Fault.HARNESS
    # The whole point: it is a failure, but it does not count against the person.
    assert not finding.counts_against_student

    report = Report(target="libft")
    report.extend(findings)
    assert report.ok, "o aluno nao pode reprovar por uma fuga do harness"
    assert report.student_failures == []
    assert report.not_student_fault == findings
    assert report.exit_code == 2, "2 = problema que nao e do aluno"


# ---------------------------------------------------------------------------
#  The opposite case: a real leak has to fail the student
# ---------------------------------------------------------------------------


def test_fuga_do_aluno_e_culpa_do_aluno():
    attributor = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
    )
    fault, frame = attributor.blame(STUDENT_LEAK)
    assert fault is Fault.STUDENT
    assert frame is not None and "ft_split.c" in frame.file


#: `malloc ← ft_split ← main`, with the harness's `main`: a function that
#: allocates and **returns** ownership to the caller. The stack does not
#: distinguish "ft_split lost a substring" from "main did not free the array it received".
AMBIGUO = STUDENT_LEAK

#: `malloc ← ft_strdup ← ft_split ← main`: two student frames in a row. Here
#: ownership was transferred **within** the student's code, and lost there.
FUGA_ANINHADA = """\
=================================================================
==99999==ERROR: LeakSanitizer: detected memory leaks

Direct leak of 42 byte(s) in 2 object(s) allocated from:
    #0 0x111111111111 in malloc (/tmp/aluno/exe+0xd1918)
    #1 0x222222222222 in ft_strdup /tmp/aluno/src/ft_strdup.c:21:9
    #2 0x333333333333 in ft_split /tmp/aluno/src/ft_split.c:57:12
    #3 0x444444444444 in main /tmp/harness/tests/main.c:10:5

SUMMARY: AddressSanitizer: 42 byte(s) leaked in 2 allocation(s).
"""


def test_uma_fuga_segue_a_posse_e_nao_o_acesso():
    """A function that allocates exists **to** hand ownership to the caller.

    Blaming `ft_split` for a `malloc` it returned correctly is blaming the
    student for what the test did not do. The "innermost frame" rule is right
    for an **error** and backwards for a **leak**.
    """
    attributor = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
    )
    findings = findings_from_memory_output(AMBIGUO, attributor)
    assert findings[0].fault is Fault.HARNESS
    assert not findings[0].counts_against_student

    report = Report(target="libft")
    report.extend(findings)
    #: It does not count against the person: 2 is "could not evaluate", not
    #: "you failed".
    assert report.ok
    assert report.exit_code == 2


def test_uma_fuga_dentro_do_codigo_do_aluno_reprova():
    """Two student frames in a row: ownership was transferred in there.

    It is the case that matters to catch — an `ft_split` that loses a substring
    — and it is why the new rule does not turn off leak detection: it turns it
    off only where the stack could not say whose fault it was.
    """
    attributor = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
    )
    findings = findings_from_memory_output(FUGA_ANINHADA, attributor)
    report = Report(target="libft")
    report.extend(findings)

    assert findings[0].fault is Fault.STUDENT
    assert not report.ok
    assert report.exit_code == 1
    assert report.worst is Severity.LEAK
    assert "free" in findings[0].fix


def test_frame_do_aluno_vence_frame_do_harness():
    """The trace has main() in the harness AND ft_split() in the student.

    The innermost attributable frame wins: the fault is the student's, even
    though main belongs to the harness. The reverse would tell the person to
    ignore a real leak.
    """
    attributor = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
    )
    fault, _ = attributor.blame(STUDENT_LEAK)
    assert fault is Fault.STUDENT


# ---------------------------------------------------------------------------
#  Valgrind, not only ASan
# ---------------------------------------------------------------------------


def test_valgrind_tambem_e_atribuido():
    attributor = Attributor(student_files=["ft_strdup.c"])
    findings = findings_from_memory_output(VALGRIND_STUDENT, attributor)
    assert len(findings) == 1
    assert findings[0].fault is Fault.STUDENT
    assert findings[0].line == 21


def test_frame_do_runtime_e_ignorado():
    """libc's malloc can never be the culprit."""
    attributor = Attributor(student_files=["ft_strdup.c"])
    frames = attributor.parse_frames(VALGRIND_STUDENT)
    runtime = [f for f in frames if f.is_runtime]
    assert runtime, "vg_replace_malloc.c devia ser reconhecido como runtime"
    fault, frame = attributor.blame(VALGRIND_STUDENT)
    assert frame is not None and frame.func == "ft_strdup"
    assert fault is Fault.STUDENT


# ---------------------------------------------------------------------------
#  When in doubt, no one is blamed
# ---------------------------------------------------------------------------


def test_origem_desconhecida_nao_culpa_o_aluno():
    findings = findings_from_memory_output(
        """
Direct leak of 8 byte(s) in 1 object(s) allocated from:
    #0 0xaaaa in malloc (/opt/alguma/coisa/exe+0x1)
    #1 0xbbbb in misterio /opt/alguma/coisa/desconhecido.c:3:1
""",
        Attributor(student_roots=[Path("/tmp/aluno")]),
    )
    assert len(findings) == 1
    assert findings[0].fault is Fault.UNKNOWN
    assert not findings[0].counts_against_student


def test_saida_limpa_nao_produz_achados():
    assert findings_from_memory_output("", _attributor()) == []
    assert findings_from_memory_output(
        "==1== All heap blocks were freed -- no leaks are possible",
        _attributor(),
    ) == []


# ===========================================================================
#  The message has to serve the error that happened
# ===========================================================================


def _um(texto: str):
    attributor = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
    )
    achados = findings_from_memory_output(texto, attributor)
    assert achados, texto
    return achados[0]


def test_uma_fuga_e_um_acesso_invalido_nao_se_corrigem_igual():
    """The first version used the leak text for both.

    It told someone with a buffer overflow to "make sure of a `free`" — an
    instruction that solves nothing and sends them looking in the wrong place.
    """
    fuga = _um(
        "Direct leak of 16 byte(s) in 1 object(s) allocated from:\n"
        "    #0 0x1 in malloc x\n"
        "    #1 0x2 in ft_split /tmp/aluno/a.c:9\n"
        "    #2 0x3 in ajuda /tmp/aluno/b.c:4\n"
    )
    assert "nunca é libertada" in fuga.why
    assert "free" in fuga.fix

    erro = _um(
        "==1==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x1\n"
        "    #0 0x1 in ft_strdup /tmp/aluno/a.c:9\n"
    )
    assert "fora do bloco" in erro.why
    assert "free" not in erro.fix
    assert "+ 1" in erro.fix


@pytest.mark.parametrize(
    "kind,pedaco",
    [
        ("heap-buffer-overflow", "fora do bloco"),
        ("stack-buffer-overflow", "array local"),
        ("global-buffer-overflow", "string\nliteral".replace("\n", " ")),
        ("heap-use-after-free", "depois do free"),
        ("double-free", "duas vezes"),
    ],
)
def test_cada_erro_diz_o_que_e(kind, pedaco):
    """Repeating the error's name explains nothing to someone who does not know it."""
    achado = _um(
        f"==1==ERROR: AddressSanitizer: {kind} on address 0x1\n"
        "    #0 0x1 in f /tmp/aluno/a.c:9\n"
    )
    assert kind in achado.title
    assert pedaco in achado.why, achado.why


def test_um_erro_desconhecido_nao_inventa_explicacao():
    achado = _um(
        "==1==ERROR: AddressSanitizer: algo-que-nao-conheco on address 0x1\n"
        "    #0 0x1 in f /tmp/aluno/a.c:9\n"
    )
    assert "não lhe pertence" in achado.why


def test_o_harness_distingue_fuga_de_erro_na_mensagem():
    fuga = _um(
        "Direct leak of 16 byte(s) in 1 object(s) allocated from:\n"
        "    #0 0x1 in malloc x\n"
        "    #1 0x2 in teste /tmp/harness/t.c:9\n"
    )
    #: "Esta fuga" and "Este erro": the gender agrees. A text that does not read
    #: well loses the reader's trust, which is what this module exists to win.
    assert "Esta fuga vem do código de teste" in fuga.why
    assert "Este fuga" not in fuga.why

    erro = _um(
        "==1==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x1\n"
        "    #0 0x1 in teste /tmp/harness/t.c:9\n"
    )
    assert "Este erro vem do código de teste" in erro.why
