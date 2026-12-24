"""Tests for the executor and the progress.

Each executor test matches a real bug we measured in the two source tools; the
comments say which.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import runner  # noqa: E402
from ft42.core.progress import Progress  # noqa: E402


# ===========================================================================
#  Executor
# ===========================================================================


def test_captura_stdout_stderr_e_status():
    res = runner.run(["sh", "-c", "echo ola; echo erro >&2; exit 3"])
    assert res.stdout.strip() == "ola"
    assert res.stderr.strip() == "erro"
    assert res.status == 3
    assert res.signal_name is None
    assert not res.ok


def test_stdin_e_entregue():
    res = runner.run(["cat"], stdin="linha\n")
    assert res.stdout == "linha\n"


def test_segfault_e_identificado_como_sinal():
    """In examshell a segfault appeared as `Your Output: ""`, indistinguishable
    from a logic bug."""
    res = runner.run(["sh", "-c", "kill -SEGV $$"])
    assert res.crashed
    assert res.signal_name == "SEGV"
    assert "memória inválida" in res.diagnosis


def test_abort_e_identificado():
    res = runner.run(["sh", "-c", "kill -ABRT $$"])
    assert res.signal_name == "ABRT"
    assert "free()" in res.diagnosis


def test_timeout_termina_e_nao_deixa_orfao(tmp_path):
    """examshell's `kill $pid` killed the subshell and left the student's binary
    orphaned, consuming CPU. Here the whole group is killed."""
    marker = tmp_path / "ainda_vivo"
    script = tmp_path / "loop.sh"
    # The child writes to the file in a loop: if it survives, the mtime keeps rising.
    script.write_text(
        f"#!/bin/sh\n"
        f"sh -c 'while true; do echo x > {marker}; sleep 0.1; done' &\n"
        f"wait\n"
    )
    script.chmod(0o755)

    res = runner.run(["sh", str(script)], timeout=1.0)
    assert res.timed_out
    assert "ciclo infinito" in res.diagnosis

    import time

    assert marker.exists()
    first = marker.stat().st_mtime
    time.sleep(1.0)
    assert marker.stat().st_mtime == first, "o neto sobreviveu ao timeout"


def test_comando_inexistente_nao_levanta():
    res = runner.run(["este-comando-nao-existe-de-certeza"])
    assert res.status == 127
    assert not res.ok


def test_sair_com_menos_um_nao_e_um_sinal():
    """`exit(-1)` gives 255, which was read as «signal 127»: the program had
    ended by itself and the report said it had not finished."""
    res = runner.run(["sh", "-c", "exit 255"])
    assert (res.status, res.signal_name, res.diagnosis) == (255, None, "")
    assert not res.crashed and not res.timed_out and not res.ok

    #: A real one keeps its name when it comes from the shell as 128 + N.
    res = runner.run(["sh", "-c", "exit 139"])
    assert res.crashed and res.signal_name == "SEGV"


# ===========================================================================
#  Compilation
# ===========================================================================


def _write(path: Path, text: str) -> Path:
    path.write_text(text)
    return path


def test_compila_codigo_valido(tmp_path):
    src = _write(tmp_path / "ok.c", "int main(void){return 0;}\n")
    comp = runner.compile_c([src], tmp_path / "ok")
    assert comp.ok and comp.binary is not None and comp.binary.exists()


def test_falha_de_compilacao_e_detectada(tmp_path):
    """56 of examshell's 76 testers never checked cc's exit code."""
    src = _write(tmp_path / "mau.c", "int main(void){int i\nreturn 0;}\n")
    comp = runner.compile_c([src], tmp_path / "mau")
    assert not comp.ok
    assert comp.binary is None
    assert "error" in comp.log.lower()


def test_warning_e_erro_porque_werror(tmp_path):
    src = _write(tmp_path / "w.c", "int main(void){int nao_usada;return 0;}\n")
    comp = runner.compile_c([src], tmp_path / "w")
    assert not comp.ok, "-Werror tem de transformar o warning em erro"


def test_binario_obsoleto_e_apagado_antes_de_compilar(tmp_path):
    """examshell's false PASS, reproduced.

    Something valid is compiled, the source is broken and it is compiled again.
    If the old binary survived, the next test would run it and give PASS to code
    that does not compile.
    """
    src = tmp_path / "p.c"
    out = tmp_path / "p"

    _write(src, "int main(void){return 0;}\n")
    assert runner.compile_c([src], out).ok
    assert out.exists()

    _write(src, "int main(void){int i\nreturn 0;}\n")
    comp = runner.compile_c([src], out)
    assert not comp.ok
    assert not out.exists(), "o binario obsoleto sobreviveu: e o falso PASS de volta"


def test_std_gnu17_permite_parametros_nao_especificados(tmp_path):
    """examshell's `ft_list_remove_if` did not compile on gcc 14+ because the
    official subject declares `int (*cmp)()` and in C23 `()` became `(void)`."""
    src = _write(
        tmp_path / "legacy.c",
        "int apply(int (*cmp)());\n"
        "int apply(int (*cmp)()) { return cmp(1, 2); }\n"
        "static int soma(int a, int b) { return a + b; }\n"
        "int main(void) { return apply(soma) == 3 ? 0 : 1; }\n",
    )
    comp = runner.compile_c([src], tmp_path / "legacy")
    assert comp.ok, f"-std=gnu17 devia aceitar isto:\n{comp.log}"


def test_processos_separados_na_comparacao(tmp_path):
    """The buffer trap: `write()` has no buffer, `printf` does.

    In the same process the blocks come out swapped. In separate processes, each
    output comes whole and in the right order.
    """
    src = _write(
        tmp_path / "mix.c",
        "#include <stdio.h>\n#include <unistd.h>\n"
        "int main(void){ printf(\"A\"); write(1, \"B\", 1); printf(\"C\"); return 0; }\n",
    )
    comp = runner.compile_c([src], tmp_path / "mix")
    assert comp.ok
    # Within one process, stdio delays A and C: it outputs "BAC".
    assert runner.run([comp.binary]).stdout == "BAC"


# ===========================================================================
#  Progress and solution reveal
# ===========================================================================


@pytest.fixture()
def progress(tmp_path):
    with Progress(tmp_path / "p.db") as p:
        yield p


def test_solucao_escondida_antes_de_tres_falhas(progress):
    ex = "shell/022"
    assert not progress.may_reveal_solution(ex)
    assert progress.attempts_until_reveal(ex) == 3

    progress.record(ex, passed=False)
    assert not progress.may_reveal_solution(ex)
    assert progress.attempts_until_reveal(ex) == 2

    progress.record(ex, passed=False)
    assert not progress.may_reveal_solution(ex)
    assert progress.attempts_until_reveal(ex) == 1


def test_solucao_revelada_a_terceira_falha(progress):
    ex = "shell/022"
    for _ in range(3):
        progress.record(ex, passed=False)
    assert progress.may_reveal_solution(ex)
    assert progress.attempts_until_reveal(ex) == 0


def test_contador_reinicia_depois_de_passar(progress):
    """Whoever solves and then breaks it gets their three attempts back."""
    ex = "make/007"
    progress.record(ex, passed=False)
    progress.record(ex, passed=False)
    progress.record(ex, passed=True)
    assert progress.failed_attempts(ex) == 0
    assert not progress.may_reveal_solution(ex)

    progress.record(ex, passed=False)
    assert progress.failed_attempts(ex) == 1


def test_a_solucao_vista_fecha_depois_de_resolver(progress):
    """D20: it stayed open for ever, and coming back to it proved nothing."""
    ex = "exams/rank02/ft_split"
    for _ in range(3):
        progress.record(ex, passed=False)
    progress.mark_revealed(ex)
    assert progress.may_reveal_solution(ex)
    progress.record(ex, passed=True)
    assert progress.was_revealed(ex)
    assert not progress.may_reveal_solution(ex)
    for _ in range(3):
        progress.record(ex, passed=False)
    assert progress.may_reveal_solution(ex)


def test_reveal_after_zero_desliga(progress):
    ex = "projects/libft"
    for _ in range(9):
        progress.record(ex, passed=False)
    assert not progress.may_reveal_solution(ex, reveal_after=0)
    assert progress.attempts_until_reveal(ex, reveal_after=0) == -1


def test_estatisticas(progress):
    ex = "shell/001"
    progress.record(ex, passed=False, seconds=30)
    progress.record(ex, passed=True, seconds=12)
    progress.record(ex, passed=True, seconds=20)

    stats = progress.stats(ex)
    assert stats.attempts == 3
    assert stats.passes == 2
    assert stats.failures == 1
    assert stats.best_seconds == 12
    assert stats.last_passed is True
    assert stats.solved
    assert abs(stats.failure_rate - 1 / 3) < 1e-9


def test_treinar_os_fracos_poe_nao_resolvidos_primeiro(progress):
    progress.record("facil", passed=False)
    progress.record("facil", passed=True)
    for _ in range(4):
        progress.record("nunca_resolvido", passed=False)
    progress.record("perfeito", passed=True)

    weakest = progress.weakest()
    names = [s.exercise for s in weakest]
    assert names[0] == "nunca_resolvido"
    assert "perfeito" not in names, "sem falhas, nao e um ponto fraco"
    assert "facil" in names


def test_progresso_persiste_entre_sessoes(tmp_path):
    db = tmp_path / "p.db"
    with Progress(db) as p:
        p.record("x", passed=False)
        p.record("x", passed=False)
    with Progress(db) as p:
        assert p.failed_attempts("x") == 2


def test_sumario_global(progress):
    progress.record("a", passed=True)
    progress.record("b", passed=False)
    progress.record("b", passed=True)
    progress.record("c", passed=False)

    summary = progress.summary()
    assert summary["exercises_tried"] == 3
    assert summary["exercises_solved"] == 2
    assert summary["total_attempts"] == 4


# ===========================================================================
#  Knowledge worth keeping, and so worth testing
# ===========================================================================


def test_uma_so_copia_do_que_o_make_diz_quando_nao_ha_nada_a_fazer():
    """The project pipeline had its own copy, with the same two strings written
    again.

    Two copies of something like this mean fixing one and forgetting the other.
    """
    import inspect

    from ft42.core import project

    assert runner.says_nothing_to_do("make: Nothing to be done for 'all'.")
    assert runner.says_nothing_to_do("make: 'libft.a' is up to date.")
    assert not runner.says_nothing_to_do("cc -c ft_strlen.c")
    assert not runner.says_nothing_to_do("")

    fonte = inspect.getsource(project.check_build)
    assert "Nothing to be done" not in fonte, "a cópia voltou"
    assert "relinks_from" in fonte


def test_quem_ja_correu_o_make_nao_paga_uma_terceira_compilacao():
    """`relinks()` runs `make` twice. The pipeline already ran it once, so it
    uses `relinks_from` over the output it has."""
    from ft42.core.runner import Result

    refez = Result(status=0, stdout="cc -c a.c\ncc a.o -o prog\n", stderr="")
    nada = Result(status=0, stdout="make: 'prog' is up to date.\n", stderr="")
    assert runner.relinks_from(refez)
    assert not runner.relinks_from(nada)


def test_relinks_deteta_um_makefile_que_refaz(tmp_path):
    """The classic error: the target name is not the file the recipe creates."""
    (tmp_path / "a.c").write_text("int main(void){return (0);}\n")

    makefile = tmp_path / "Makefile"
    makefile.write_text("prog: a.c\n\tcc a.c -o prog\n")
    assert not runner.relinks(tmp_path, "prog")

    #: The target is called `prog` and the recipe creates `outro`: make never
    #: finds `prog` to compare the date, and rebuilds every time.
    #:
    #: The `prog` from the first half has to disappear, otherwise make says it
    #: is up to date and the test measured the wrong thing — which is what happened.
    (tmp_path / "prog").unlink()
    makefile.write_text("prog: a.c\n\tcc a.c -o outro\n")
    assert runner.relinks(tmp_path, "prog")


def test_compile_cpp_usa_o_std_dos_modulos_da_42(tmp_path):
    """The 42 CPP modules require `-std=c++98`, and that is the knowledge this
    function keeps — there are no C++ contracts yet, but the right standard is
    not something to guess when they arrive."""
    fonte = tmp_path / "a.cpp"
    fonte.write_text(
        "#include <iostream>\n"
        "int main(void) { std::cout << \"ola\" << std::endl; return 0; }\n"
    )
    compilado = runner.compile_cpp([fonte], tmp_path / "prog", cwd=tmp_path)
    if not compilado.ok and "c++: not found" in compilado.log:
        pytest.skip("sem compilador de C++ nesta máquina")
    assert compilado.ok, compilado.log
    assert "-std=c++98" in " ".join(compilado.command)
    assert runner.run([tmp_path / "prog"], cwd=tmp_path).stdout == "ola\n"


# ===========================================================================
#  Solving is passing everything, not «not being at fault»
# ===========================================================================


def test_um_exercicio_estragado_nao_conta_como_resolvido():
    """`ok` answers «is there any student failure?» — and a misconfigured
    exercise has none. With the automatic advance, that was enough to mark it
    as done and move to the next."""
    from ft42.core.verdict import Fault, Finding, Report, Severity

    report = Report(target="shell/058", passed_cases=1, total_cases=2)
    report.add(Finding(
        severity=Severity.BLOCKER,
        title="o exercício está mal configurado",
        fault=Fault.EXERCISE,
        why="o setup do caso falhou",
    ))
    assert report.ok, "ninguém culpa o aluno"
    assert not report.resolvido, "mas também não resolveu nada"


def test_passar_todos_os_casos_e_resolver():
    from ft42.core.verdict import Report

    assert Report(target="x", passed_cases=3, total_cases=3).resolvido
    assert not Report(target="x", passed_cases=2, total_cases=3).resolvido
    #: A report with no cases (an audit, a project) counts by `ok`.
    assert Report(target="x").resolvido
