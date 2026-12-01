"""Testes do executor e do progresso.

Cada teste do executor corresponde a um bug real que medimos nas duas ferramentas
de origem; os comentarios dizem qual.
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
    """No examshell um segfault aparecia como `Your Output: ""`, indistinguivel
    de um bug de logica."""
    res = runner.run(["sh", "-c", "kill -SEGV $$"])
    assert res.crashed
    assert res.signal_name == "SEGV"
    assert "memoria invalida" in res.diagnosis


def test_abort_e_identificado():
    res = runner.run(["sh", "-c", "kill -ABRT $$"])
    assert res.signal_name == "ABRT"
    assert "free()" in res.diagnosis


def test_timeout_termina_e_nao_deixa_orfao(tmp_path):
    """O `kill $pid` do examshell matava o subshell e deixava o binario do aluno
    orfao a consumir CPU. Aqui mata-se o grupo inteiro."""
    marker = tmp_path / "ainda_vivo"
    script = tmp_path / "loop.sh"
    # O filho escreve no ficheiro em ciclo: se sobreviver, o mtime continua a subir.
    script.write_text(
        f"#!/bin/sh\n"
        f"sh -c 'while true; do echo x > {marker}; sleep 0.1; done' &\n"
        f"wait\n"
    )
    script.chmod(0o755)

    res = runner.run(["sh", str(script)], timeout=1.0)
    assert res.timed_out
    assert "loop infinito" in res.diagnosis

    import time

    assert marker.exists()
    first = marker.stat().st_mtime
    time.sleep(1.0)
    assert marker.stat().st_mtime == first, "o neto sobreviveu ao timeout"


def test_comando_inexistente_nao_levanta():
    res = runner.run(["este-comando-nao-existe-de-certeza"])
    assert res.status == 127
    assert not res.ok


# ===========================================================================
#  Compilacao
# ===========================================================================


def _write(path: Path, text: str) -> Path:
    path.write_text(text)
    return path


def test_compila_codigo_valido(tmp_path):
    src = _write(tmp_path / "ok.c", "int main(void){return 0;}\n")
    comp = runner.compile_c([src], tmp_path / "ok")
    assert comp.ok and comp.binary is not None and comp.binary.exists()


def test_falha_de_compilacao_e_detectada(tmp_path):
    """56 dos 76 testers do examshell nunca verificavam o exit code do cc."""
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
    """O falso PASS do examshell, reproduzido.

    Compila-se algo valido, estraga-se a fonte e volta-se a compilar. Se o binario
    antigo sobrevivesse, o teste a seguir corre-lo-ia e daria PASS a codigo que
    nao compila.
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
    """O `ft_list_remove_if` do examshell nao compilava em gcc 14+ porque o
    subject oficial declara `int (*cmp)()` e no C23 `()` passou a ser `(void)`."""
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
    """A armadilha do buffer: `write()` nao tem buffer, `printf` tem.

    No mesmo processo os blocos saem trocados. Em processos separados, cada saida
    vem inteira e na ordem certa.
    """
    src = _write(
        tmp_path / "mix.c",
        "#include <stdio.h>\n#include <unistd.h>\n"
        "int main(void){ printf(\"A\"); write(1, \"B\", 1); printf(\"C\"); return 0; }\n",
    )
    comp = runner.compile_c([src], tmp_path / "mix")
    assert comp.ok
    # Dentro de um processo, o stdio adia o A e o C: sai "BAC".
    assert runner.run([comp.binary]).stdout == "BAC"


# ===========================================================================
#  Progresso e revelacao da solucao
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
    """Quem resolve e depois estraga volta a ter as suas tres tentativas."""
    ex = "make/007"
    progress.record(ex, passed=False)
    progress.record(ex, passed=False)
    progress.record(ex, passed=True)
    assert progress.failed_attempts(ex) == 0
    assert not progress.may_reveal_solution(ex)

    progress.record(ex, passed=False)
    assert progress.failed_attempts(ex) == 1


def test_revelacao_e_permanente(progress):
    ex = "exams/rank02/ft_split"
    for _ in range(3):
        progress.record(ex, passed=False)
    progress.mark_revealed(ex)
    progress.record(ex, passed=True)
    # Ja viu a solucao; nao faz sentido voltar a esconde-la.
    assert progress.was_revealed(ex)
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
#  Conhecimento que vale guardar, e por isso vale testar
# ===========================================================================


def test_uma_so_copia_do_que_o_make_diz_quando_nao_ha_nada_a_fazer():
    """O pipeline de projeto tinha a sua cópia, com as mesmas duas strings
    escritas outra vez.

    Duas cópias de uma coisa assim significam corrigir uma e esquecer a outra.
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
    """O `relinks()` corre o `make` duas vezes. O pipeline já o correu uma, por
    isso usa o `relinks_from` sobre a saída que tem."""
    from ft42.core.runner import Result

    refez = Result(status=0, stdout="cc -c a.c\ncc a.o -o prog\n", stderr="")
    nada = Result(status=0, stdout="make: 'prog' is up to date.\n", stderr="")
    assert runner.relinks_from(refez)
    assert not runner.relinks_from(nada)


def test_relinks_deteta_um_makefile_que_refaz(tmp_path):
    """O erro clássico: o nome do alvo não é o ficheiro que a receita cria."""
    (tmp_path / "a.c").write_text("int main(void){return (0);}\n")

    makefile = tmp_path / "Makefile"
    makefile.write_text("prog: a.c\n\tcc a.c -o prog\n")
    assert not runner.relinks(tmp_path, "prog")

    #: O alvo chama-se `prog` e a receita cria `outro`: o make nunca encontra
    #: `prog` para comparar a data, e refaz sempre.
    #:
    #: O `prog` da primeira metade tem de desaparecer, senão o make diz que
    #: está actualizado e o teste media a coisa errada — foi o que aconteceu.
    (tmp_path / "prog").unlink()
    makefile.write_text("prog: a.c\n\tcc a.c -o outro\n")
    assert runner.relinks(tmp_path, "prog")


def test_compile_cpp_usa_o_std_dos_modulos_da_42(tmp_path):
    """Os módulos CPP da 42 exigem `-std=c++98`, e é esse o conhecimento que
    esta função guarda — ainda não há contratos de C++, mas o padrão certo não
    se adivinha quando chegarem."""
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
#  Resolver é passar tudo, não «não ter culpa»
# ===========================================================================


def test_um_exercicio_estragado_nao_conta_como_resolvido():
    """O `ok` responde «há alguma falha do aluno?» — e um exercício mal
    configurado não tem nenhuma. Com o avanço automático, isso bastava para o
    marcar como feito e seguir para o seguinte."""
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
    #: Um relatório sem casos (uma auditoria, um projeto) conta pelo `ok`.
    assert Report(target="x").resolvido
