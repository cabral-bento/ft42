"""Testes da atribuicao de culpa.

Os dois primeiros usam saida REAL capturada em 2026-11-29 ao correr a francinette
sobre um Libft correcto. Sao a razao de este modulo existir.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.attribution import Attributor, findings_from_memory_output  # noqa: E402
from ft42.core.verdict import Fault, Report, Severity  # noqa: E402

# Saida literal do LeakSanitizer, apanhada em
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
    """Como seria montado numa execucao real da francinette."""
    base = Path("/home/cabral/francinette/temp/libft")
    return Attributor(
        student_roots=[base / "__my_srcs"],
        harness_roots=[base / "war-machine" / "tests"],
        student_files=["ft_strlcat.c", "ft_strlen.c"],
    )


# ---------------------------------------------------------------------------
#  O falso FAIL que motivou o modulo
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
    # O ponto todo: e uma falha, mas nao conta contra a pessoa.
    assert not finding.counts_against_student

    report = Report(target="libft")
    report.extend(findings)
    assert report.ok, "o aluno nao pode reprovar por uma fuga do harness"
    assert report.student_failures == []
    assert report.not_student_fault == findings
    assert report.exit_code == 2, "2 = problema que nao e do aluno"


# ---------------------------------------------------------------------------
#  O caso oposto: uma fuga verdadeira tem de reprovar
# ---------------------------------------------------------------------------


def test_fuga_do_aluno_e_culpa_do_aluno():
    attributor = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
    )
    fault, frame = attributor.blame(STUDENT_LEAK)
    assert fault is Fault.STUDENT
    assert frame is not None and "ft_split.c" in frame.file


#: `malloc ← ft_split ← main`, com o `main` do harness: uma função que aloca e
#: **devolve** a posse ao chamador. A pilha não distingue "o ft_split perdeu uma
#: substring" de "o main não libertou o array que recebeu".
AMBIGUO = STUDENT_LEAK

#: `malloc ← ft_strdup ← ft_split ← main`: dois frames do aluno seguidos. Aqui a
#: posse foi transferida **dentro** do código do aluno, e perdeu-se lá.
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
    """Uma função que aloca existe **para** entregar a posse ao chamador.

    Culpar o `ft_split` por um `malloc` que ele devolveu corretamente é culpar o
    aluno do que o teste não fez. A regra de "frame mais interno" está certa
    para um **erro** e ao contrário para uma **fuga**.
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
    #: Não conta contra a pessoa: 2 é "não foi possível avaliar", não
    #: "reprovaste".
    assert report.ok
    assert report.exit_code == 2


def test_uma_fuga_dentro_do_codigo_do_aluno_reprova():
    """Dois frames do aluno seguidos: a posse foi transferida lá dentro.

    É o caso que importa apanhar — um `ft_split` que perde uma substring — e é
    por isso que a regra nova não desliga a deteção de fugas: desliga-a só onde
    a pilha não podia dizer de quem era a culpa.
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
    """A trace tem main() no harness E ft_split() no aluno.

    O frame mais interno atribuivel manda: a culpa e do aluno, apesar de o main
    pertencer ao harness. O contrario mandaria a pessoa ignorar uma fuga real.
    """
    attributor = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
    )
    fault, _ = attributor.blame(STUDENT_LEAK)
    assert fault is Fault.STUDENT


# ---------------------------------------------------------------------------
#  Valgrind, nao so ASan
# ---------------------------------------------------------------------------


def test_valgrind_tambem_e_atribuido():
    attributor = Attributor(student_files=["ft_strdup.c"])
    findings = findings_from_memory_output(VALGRIND_STUDENT, attributor)
    assert len(findings) == 1
    assert findings[0].fault is Fault.STUDENT
    assert findings[0].line == 21


def test_frame_do_runtime_e_ignorado():
    """O malloc da libc nunca pode ser o culpado."""
    attributor = Attributor(student_files=["ft_strdup.c"])
    frames = attributor.parse_frames(VALGRIND_STUDENT)
    runtime = [f for f in frames if f.is_runtime]
    assert runtime, "vg_replace_malloc.c devia ser reconhecido como runtime"
    fault, frame = attributor.blame(VALGRIND_STUDENT)
    assert frame is not None and frame.func == "ft_strdup"
    assert fault is Fault.STUDENT


# ---------------------------------------------------------------------------
#  Na duvida, nao se culpa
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
#  A mensagem tem de servir o erro que aconteceu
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
    """A primeira versão usava o texto da fuga nos dois.

    Dizia "garante um `free`" a quem tinha um buffer overflow — uma instrução
    que não resolve nada e manda procurar no sítio errado.
    """
    fuga = _um(
        "Direct leak of 16 byte(s) in 1 object(s) allocated from:\n"
        "    #0 0x1 in malloc x\n"
        "    #1 0x2 in ft_split /tmp/aluno/a.c:9\n"
        "    #2 0x3 in ajuda /tmp/aluno/b.c:4\n"
    )
    assert "nunca e libertada" in fuga.why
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
    """Repetir o nome do erro não explica nada a quem não o conhece."""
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
    assert "nao lhe pertence" in achado.why


def test_o_harness_distingue_fuga_de_erro_na_mensagem():
    fuga = _um(
        "Direct leak of 16 byte(s) in 1 object(s) allocated from:\n"
        "    #0 0x1 in malloc x\n"
        "    #1 0x2 in teste /tmp/harness/t.c:9\n"
    )
    #: "Esta fuga" e "Este erro": o género concorda. Um texto que não se lê bem
    #: perde a confiança de quem o lê, que é o que este módulo existe para
    #: ganhar.
    assert "Esta fuga vem do codigo de teste" in fuga.why
    assert "Este fuga" not in fuga.why

    erro = _um(
        "==1==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x1\n"
        "    #0 0x1 in teste /tmp/harness/t.c:9\n"
    )
    assert "Este erro vem do codigo de teste" in erro.why
