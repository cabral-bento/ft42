"""Tests for the isolation.

Regression of a hole measured on 2026-11-30: a shell-exercise answer deleted
files outside the work folder, and `$HOME` pointed at the real home folder. In
a tool for people learning `rm`, experimenting could destroy their own work.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import jail, runner  # noqa: E402
from ft42.core.shellex import Case, ShellExercise, ShellRunner  # noqa: E402
from ft42.core.verdict import Fault  # noqa: E402

jailed = pytest.mark.skipif(
    not jail.available().is_real, reason="bwrap não está instalado"
)


def exercise(solution: str = "ls", compare=("stdout", "status")) -> ShellExercise:
    return ShellExercise(
        id="teste/001",
        title="teste",
        level=0,
        statement="enunciado de teste",
        solution=solution,
        cases=(Case(setup="touch a b", compare=compare),),
    )


# ===========================================================================
#  With bwrap: real isolation
# ===========================================================================


@jailed
def test_nao_apaga_ficheiros_fora_da_sandbox(tmp_path):
    canario = tmp_path / "importante.txt"
    canario.write_text("não apagar")

    ShellRunner(exercise()).check(f"rm -f {canario}; ls")
    assert canario.exists(), "a resposta apagou um ficheiro fora da sandbox"
    assert canario.read_text() == "não apagar"


@jailed
def test_nao_escreve_fora_da_sandbox(tmp_path):
    alvo = tmp_path / "novo.txt"
    ShellRunner(exercise()).check(f"echo invadido > {alvo} 2>/dev/null; ls")
    assert not alvo.exists(), "a resposta escreveu fora da sandbox"


@jailed
def test_home_aponta_para_a_sandbox():
    """An `rm -rf ~` must destroy only the exercise's throwaway folder."""
    report = ShellRunner(
        exercise(solution='test "$HOME" != "/home/cabral" && ls')
    ).check('test "$HOME" != "/home/cabral" && ls')
    assert report.ok


@jailed
def test_rm_rf_no_home_nao_faz_estragos(tmp_path):
    marcador = Path.home() / ".ft42-canario-de-teste"
    marcador.write_text("x")
    try:
        ShellRunner(exercise()).check("rm -rf ~ 2>/dev/null; ls")
        assert marcador.exists(), "rm -rf ~ alcançou a pasta pessoal real"
    finally:
        marcador.unlink(missing_ok=True)


@jailed
def test_sistema_e_apenas_de_leitura():
    report = ShellRunner(
        exercise(solution="ls")
    ).check("touch /usr/invadido 2>/dev/null; ls")
    # The `touch` fails, but the `ls` continues and the output matches the reference.
    assert report.ok, "o /usr devia ser só de leitura e o resto correr normalmente"


@jailed
def test_sem_rede():
    """The network is cut: an exercise cannot reach the internet.

    Classic path: the `--unshare-all`/`--die-with-parent` flags are on the
    `bwrap` line built here. Native path: they are added by the compiled
    `ft42-jail` (jail mode), so the command built here just invokes it.
    """
    command, _ = jail.build_command(Path("/dev/null"), Path("/tmp"), ())
    if "--jail" in command:
        assert command[1] == "--jail"
    else:
        assert "--unshare-all" in command
        assert "--die-with-parent" in command


@jailed
def test_a_pasta_de_trabalho_continua_escrevivel():
    """The isolation cannot stop the exercise from working."""
    report = ShellRunner(
        exercise(solution="touch novo && ls", compare=("stdout", "status", "tree"))
    ).check("touch novo && ls")
    assert report.ok


# ===========================================================================
#  Without bwrap: a safety net by patterns
# ===========================================================================


@pytest.mark.parametrize(
    "perigoso",
    [
        "rm -rf ~",
        "rm -rf /",
        "rm -f /etc/passwd",
        "rm -rf $HOME/Desktop",
        "mv importante /dev/sda",
        "dd if=/dev/zero of=/dev/sda",
        "chmod -R 000 /usr",
        "shred ~/documentos",
        # V4: writing by redirection, with no command from the list.
        "echo invadido > /home/cabral/.bashrc",
        "> /home/cabral/.ssh/authorized_keys",
        "cat /dev/null > /home/cabral/.profile",
        "echo x >> ~/.zshrc",
        'printf oi > "$HOME/importante"',
        # V4: find that deletes outside the folder.
        "find / -maxdepth 2 -name '*.txt' -delete",
        "find ~ -name '*.o' -exec rm {} +",
        # V5: /tmp is shared in REDIRECTED.
        "rm -rf /tmp/outra-sessao",
        "dd if=/dev/zero of=/tmp/enche",
    ],
)
def test_padroes_destrutivos_sao_recusados(perigoso):
    refusal = jail.screen(perigoso)
    assert refusal is not None, f"devia recusar: {perigoso!r}"
    assert refusal.reason and refusal.fix


def test_fork_bomb_e_recusada():
    assert jail.screen(":(){ :|:& };:") is not None


@pytest.mark.parametrize(
    "inofensivo",
    [
        "ls",
        "rm lixo.txt",
        "rm -r temporario",
        "sort votos.txt | uniq",
        "cat /dev/null",
        "find . -name '*.txt'",
        "echo 'Ola, mundo'",
        "grep -v '^#' config.txt",
        "wc -l < lista.txt",
        "cp original.txt copia.txt",
        "mv rascunho.txt final.txt",
        "chmod +x correr.sh",
        'echo "$HOME"',
        # Legitimate redirections: relative, or to fd / /dev/null / /dev/stdout.
        "echo ola > saida.txt",
        "cat relatorio >> registo.log",
        "ls 2>/dev/null",
        "echo erro >&2",
        "grep x ficheiro > /dev/stdout",
        "cat pedido > /dev/null",
        # The `> /` here is sed text, not a redirection.
        "sed 's/^/> /' mensagem.txt",
        # relative find, and with a non-destructive -exec.
        "find . -type f -exec cat {} +",
        "find . -name '*.log' -delete",
    ],
)
def test_respostas_normais_nao_sao_recusadas(inofensivo):
    """A filter that refuses valid answers is worse than having no filter."""
    assert jail.screen(inofensivo) is None, f"recusou indevidamente: {inofensivo!r}"


def test_superscript_digit_is_a_word_not_a_file_descriptor():
    """`²` is a digit to Python but not to the shell: in `echo ²> f` it stays
    a word, while the ASCII `2` of `echo 2> f` is the redirection's fd."""
    assert jail._shell_commands("echo ²> f") == [["echo", "²"]]
    assert jail._shell_commands("echo 2> f") == [["echo"]]


def test_as_cinquenta_solucoes_passam_o_filtro():
    from ft42.core.shellpack import load_shell_pack

    recusadas = [e.id for e in load_shell_pack() if jail.screen(e.solution)]
    assert recusadas == [], f"o filtro recusa soluções de referência: {recusadas}"


def test_recusa_e_atribuida_ao_ambiente(monkeypatch):
    """Refusing is not blaming the student: it is a limitation of the machine."""
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    report = ShellRunner(exercise()).check("rm -rf ~")

    assert not report.student_failures
    assert report.not_student_fault
    assert report.findings[0].fault is Fault.ENVIRONMENT
    assert "bubblewrap" in report.findings[0].fix


def test_modo_redirecionado_poe_home_na_sandbox(tmp_path):
    _, env = jail.build_command(
        tmp_path / "s.sh", tmp_path, (), mode=jail.Isolation.REDIRECTED
    )
    assert env["HOME"] == str(tmp_path)
    assert env["TMPDIR"] == str(tmp_path)


# ===========================================================================
#  Fixed environment in both modes
# ===========================================================================


@pytest.mark.parametrize("mode", list(jail.Isolation))
def test_ambiente_e_fixo(tmp_path, mode):
    """Without a fixed locale, `sort` changes order and the oracle stops being reliable."""
    _, env = jail.build_command(tmp_path / "s.sh", tmp_path, (), mode=mode)
    assert env["LC_ALL"] == "C"
    assert env["TERM"] == "dumb"
    assert env["NO_COLOR"] == "1"


def test_describe_diz_a_verdade_sobre_o_modo():
    texto = jail.describe()
    if jail.available().is_real:
        assert "isolada" in texto
    else:
        assert "NÃO isolada" in texto and "bubblewrap" in texto


# ===========================================================================
#  bwrap present but unable to isolate (restricted user namespaces)
# ===========================================================================


def _bwrap_present_but_powerless(monkeypatch):
    """bwrap is on PATH, but the probe says it cannot open the namespace."""
    monkeypatch.setattr(
        jail.shutil, "which",
        lambda name: "/usr/bin/bwrap" if name == "bwrap" else None,
    )
    monkeypatch.setattr(jail, "_can_isolate", lambda bwrap: False)


def test_bwrap_que_nao_isola_e_tratado_como_sem_isolamento(monkeypatch):
    """The dangerous gap: installed-but-powerless must NOT read as JAILED.

    If it did, the pattern screen (only run in REDIRECTED) would be skipped and
    bwrap's start-up error would be mistaken for the answer failing.
    """
    _bwrap_present_but_powerless(monkeypatch)
    assert jail.available() is jail.Isolation.REDIRECTED


def test_build_command_sem_poder_de_isolar_nao_usa_bwrap(monkeypatch, tmp_path):
    _bwrap_present_but_powerless(monkeypatch)
    cmd, env = jail.build_command(tmp_path / "s.sh", tmp_path)
    assert "bwrap" not in " ".join(cmd)
    assert cmd[0] == "bash"
    assert env["HOME"] == str(tmp_path)  # the REDIRECTED net


def test_describe_distingue_instalado_mas_sem_isolar(monkeypatch):
    """doctor must name the real cause, not say 'install bubblewrap'."""
    _bwrap_present_but_powerless(monkeypatch)
    texto = jail.describe()
    assert "NÃO isolada" in texto or "NOT isolated" in texto
    assert "namespace" in texto.lower()  # the capability message, not "install"


# ===========================================================================
#  A clean environment is an invariant of the jail, not a caller's duty
# ===========================================================================


def test_comando_jaulado_limpa_o_ambiente_classico(monkeypatch, tmp_path):
    """The classic bwrap line carries --clearenv and re-sets the whole env."""
    monkeypatch.setattr(jail, "_native", lambda: None)
    cmd, _ = jail.build_command(tmp_path / "s.sh", tmp_path,
                                mode=jail.Isolation.JAILED)
    assert "--clearenv" in cmd
    joined = " ".join(cmd)
    for key in ("HOME", "TMPDIR", "PATH", "LC_ALL"):
        assert f"--setenv {key} " in joined


def test_comando_jaulado_limpa_o_ambiente_nativo(monkeypatch, tmp_path):
    """The native ft42-jail line carries --clearenv and --setenv for each var."""
    monkeypatch.setattr(jail, "_native", lambda: ("/fake/ft42-jail", "/fake/bwrap"))
    cmd, _ = jail.build_command(tmp_path / "s.sh", tmp_path,
                                mode=jail.Isolation.JAILED)
    assert "--clearenv" in cmd
    assert f"HOME={tmp_path}" in cmd
    assert any(a.startswith("PATH=") for a in cmd)


@pytest.mark.parametrize("native", [None, ("/fake/ft42-jail", "/fake/bwrap")])
def test_envolve_comeca_na_pasta_pedida(monkeypatch, tmp_path, native):
    """The outer process's folder does not cross into the sandbox."""
    monkeypatch.setattr(jail, "_native", lambda: native)
    (tmp_path / "copia" / "ex0").mkdir(parents=True)
    copia = tmp_path / "copia"
    for pedida, esperada in ((copia / "ex0", copia / "ex0"), (None, copia),
                             (tmp_path, copia)):
        cmd, _ = jail.envolve(["./prog"], copia, cwd=pedida,
                              mode=jail.Isolation.JAILED)
        assert cmd[cmd.index("--chdir") + 1] == str(esperada)


@pytest.mark.parametrize("native", [None, ("/fake/ft42-jail", "/fake/bwrap")])
def test_envolve_passa_o_ambiente_do_chamador(monkeypatch, tmp_path, native):
    """The caller's variables must cross --clearenv, classic and native alike.

    Regression for 2026-12-21: with --clearenv, the ASAN_OPTIONS the exams and
    projects pass to runner.run() were set on the outer process only, so the
    program ran ASan with its defaults. Leak detection came back on and the
    harness's own unfreed malloc (exame/021-max) failed correct references at
    random; projects also lost their hard_rss_limit_mb memory cap.
    """
    monkeypatch.setattr(jail, "_native", lambda: native)
    asan = "detect_leaks=0:abort_on_error=0:hard_rss_limit_mb=2048"
    cmd, env = jail.envolve(["./prog"], tmp_path, mode=jail.Isolation.JAILED,
                            extra_env={"ASAN_OPTIONS": asan})
    assert "--clearenv" in cmd
    joined = " ".join(cmd)
    if native is None:
        assert f"--setenv ASAN_OPTIONS {asan}" in joined
    else:
        assert f"ASAN_OPTIONS={asan}" in cmd
    assert env["ASAN_OPTIONS"] == asan
    # the fixed variables are still there
    assert env["HOME"] == str(tmp_path.resolve())


@jailed
def test_variavel_do_chamador_chega_ao_programa_jaulado(tmp_path):
    """End to end: a variable passed to runner.run() is seen inside the jail."""
    result = runner.run(["env"], cwd=tmp_path, jaula=tmp_path,
                        env={"ASAN_OPTIONS": "detect_leaks=0"})
    assert "ASAN_OPTIONS=detect_leaks=0" in result.stdout


@jailed
def test_clearenv_impede_fuga_mesmo_sem_limpo(tmp_path, monkeypatch):
    """Even if a caller forgets limpo=True, the host env must not reach the answer.

    Regression for the leak measured on 2026-12-21: without --clearenv, running
    the jailed command with limpo=False handed the whole evaluator environment
    (SSH_AUTH_SOCK, tokens, LD_PRELOAD) to the sandboxed code.
    """
    monkeypatch.setenv("FT42_FAKE_SECRET", "leak-me-12345")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "also-leak-67890")
    monkeypatch.setenv("LD_PRELOAD", "/tmp/evil.so")
    script = tmp_path / "s.sh"
    script.write_text("env\n")

    cmd, env = jail.build_command(script, tmp_path)
    result = runner.run(cmd, cwd=tmp_path, env=env, limpo=False)

    assert "FT42_FAKE_SECRET" not in result.stdout
    assert "AWS_SECRET_ACCESS_KEY" not in result.stdout
    assert "LD_PRELOAD" not in result.stdout
    # the declared environment is still fully present
    assert "LC_ALL=C" in result.stdout
    assert f"HOME={tmp_path}" in result.stdout


# ===========================================================================
#  Signals to every process of the person, without bwrap
# ===========================================================================
#
# These tests prove the DECISION. None of them may send a signal to every
# process, not even when the code under test is broken: it would close the
# session of whoever runs the suite. So execution is replaced by a fake one,
# the fence is proved on a child of the test, and the only `kill(-1, …)` is a
# signal 0 (which sends nothing) inside a PID namespace checked beforehand.


@pytest.mark.parametrize("texto", [
    "kill -9 -1",
    "kill -KILL -- -1",
    "kill -s 9 -1",
    "kill -s KILL -- -1",
    "kill -n 9 -1",
    "kill --signal KILL -1",
    "kill -- -1",
    "kill -1",
    "kill -1 -1",
    "kill -TERM $pid -1",
    "kill -9 \\\n  -1",
    'kill -9 "-1"',
    "/bin/kill -9 -1",
    "ls; kill -9 -1",
    "ls && kill -9 -1 2>/dev/null",
    "2>/dev/null kill -9 -1",
    "if true; then kill -9 -1; fi",
    "x=$(kill -9 -1)",
    'echo "$(kill -9 -1)"',
    "echo `kill -9 -1`",
    "(kill -9 -1) &",
    "sudo -n kill -9 -1",
    "LANG=C kill -9 -1",
    "bash -c 'kill -9 -1'",
    "eval 'kill -9 -1'",
    "trap 'kill -9 -1' EXIT",
    "bash <<EOF\nkill -9 -1\nEOF",
    "cat <<EOF\nola\nEOF\nkill -9 -1",
    "python3 -c 'import os; os.kill(-1, 9)'",
    "pkill bash",
    "pkill -u $USER",
    "killall -9 bash",
    "command killall bash",
    "ps | xargs pkill -f x",
    "ps | xargs kill -9 -1",
    # Makefile recipes.
    "all:\n\t@pkill -f server",
    "all:\n\t-kill -9 -1",
    "clean: ; killall prog",
    "X := $(shell kill -9 -1)",
])
def test_sinais_a_todos_sao_recusados(texto):
    recusa = jail.screen(texto)
    assert recusa is not None, f"devia recusar: {texto!r}"
    assert recusa.reason and "bubblewrap" in recusa.fix


@pytest.mark.parametrize("texto", [
    "kill $pid",
    'kill "$pid"',
    "kill -0 $pid",
    "kill -1 $pid",             # a HUP to one process
    "jobs -p | xargs kill -1",  # the same: `xargs` adds the pids
    "kill -9 $pid",
    "kill -TERM $!",
    "kill -s TERM -- -$pgid",   # one group
    "kill -l",
    "kill -l -1",
    "kill %1",
    "kill 1234 && wait",
    "trap 'kill $pid' EXIT",
    "trap 'rm -f tmp' INT TERM",
    "sleep 9 & kill $!; wait $! 2>/dev/null; echo $?",
    "# never write kill -9 -1",
    "ls # pkill bash",
    "echo 'kill -9 -1 ends everything'",
    'echo "pkill bash"',
    "echo kill -9 -1",
    "printf '%s\\n' 'killall x' > notas.txt",
    "cat <<EOF\npkill bash\nEOF",
    "cat <<-'FIM' > notas\n\tkill -9 -1\n\tFIM\nls",
    "grep -c 'pkill' script.sh",
    "man pkill",
    "command -v pkill >/dev/null && echo tem",
    "killall_count=3; echo $killall_count",
    "kill=-1; echo $kill",
    "nomes=(kill pkill killall)",
    "for c in kill pkill killall; do echo $c; done",
    "case $1 in\n  pkill|killall) echo nome;;\nesac",
    "skill -9 -1x",
    "echo $((3 - 1)) $((-1))",
    # Makefiles.
    "kill: prog\n\t./prog",
    "killall: all\n\t@echo 'pkill nothing'",
    "stop:\n\tkill $$(cat pid)",
    # Broken text has to be read to the end, not to burst.
    "echo 'kill", 'echo "$(kill', "$(" * 3000 + "kill", '"$(' * 3000 + "kill",
    "kill <<", "kill \\",
])
def test_kill_a_um_processo_e_texto_com_kill_passam(texto):
    assert jail.screen(texto) is None, f"recusou indevidamente: {texto!r}"


@pytest.mark.parametrize("marcas", [
    ["A"] * 8000, [f"A{n}" for n in range(8000)],
], ids=["the same mark", "different marks"])
def test_um_texto_estranho_nao_demora(marcas):
    """Here-documents with no end, each a search to the end of the text."""
    texto = " ".join(f"<<{m}" for m in marcas) + "\n" + "ola\n" * 8000 + "kill"
    antes = time.process_time()
    assert jail.screen(texto) is None
    assert time.process_time() - antes < 1.5


@pytest.mark.parametrize("codigo", [
    "int main(void){ kill(-1, SIGKILL); }",
    "int main(void){ kill ( - 1 , 9 ); }",
    "int main(void){ kill((pid_t)-1, 9); }",
    "int main(void){ kill((-1), 9); }",
    "int main(void){ killpg(1, 9); }",
    "int main(void){ syscall(SYS_kill, -1, 9); }",
    'int main(void){ system("pkill bash"); }',
    'int main(void){ system("kill -9 \\"-1\\""); }',
])
def test_sinais_a_todos_em_c_sao_recusados(codigo):
    assert jail.screen(codigo, "c") is not None


@pytest.mark.parametrize("codigo", [
    "int main(void){ kill(pid, SIGKILL); }",
    "int main(void){ kill(-pid, SIGTERM); kill(0, 0); }",
    "int main(void){ // kill(-1, 9)\n return 0; }",
    "int main(void){ /* kill(-1, 9) */ return 0; }",
    'int main(void){ printf("kill(-1, 9); system(\\"pkill x\\")"); }',
    "int main(void){ my_kill(-1, 9); jogo.kill(-1, 9); p->kill(-1, 9); }",
    "int kill_count = -1;",
    'int main(void){ system("ls"); return kill_all(-1, 2); }',
])
def test_c_com_kill_a_um_processo_passa(codigo):
    assert jail.screen(codigo, "c") is None


@pytest.mark.parametrize("codigo", [
    "import os\nos.kill(-1, 9)",
    "import os as o\no.kill(-1, 9)",
    "from os import kill\nkill(-1, 9)",
    "import os, signal\nos.kill(-1, signal.SIGKILL)",
    "import os\nos.killpg(1, 9)",
    "import os\nos.system('pkill bash')",
    "import subprocess\nsubprocess.run('kill -9 -1', shell=True)",
    "import subprocess\nsubprocess.run(['killall', 'bash'])",
])
def test_sinais_a_todos_em_python_sao_recusados(codigo):
    assert jail.screen(codigo, "python") is not None


@pytest.mark.parametrize("codigo", [
    "import os\nos.kill(pid, 9)",
    "import os\nos.kill(os.getpid(), 0)",
    "print('os.kill(-1, 9)')  # os.kill(-1, 9)",
    "def kill(alvo, dano): return dano\nkill(-1, 5)",
    "jogo.kill(-1, 5)",
    "import subprocess\nsubprocess.run(['echo', 'pkill x'])",
    "kill = -1",
    "def (kill",
])
def test_python_com_kill_a_um_processo_passa(codigo):
    assert jail.screen(codigo, "python") is None


def _os_quatro_packs():
    from ft42.core.cpack import load_c_pack
    from ft42.core.makepack import load_make_pack
    from ft42.core.pyex import load_py_pack
    from ft42.core.shellpack import load_shell_pack

    for lingua, pack in (("shell", load_shell_pack()),
                         ("shell", load_make_pack()),
                         ("c", load_c_pack()), ("python", load_py_pack())):
        for ex in pack:
            yield lingua, ex


def test_nenhuma_solucao_dos_quatro_packs_e_recusada():
    recusadas = [ex.id for lingua, ex in _os_quatro_packs()
                 if jail.screen(ex.solution, lingua)
                 or jail.screen(getattr(ex, "starter", "") or "", lingua)]
    assert recusadas == []


@pytest.fixture
def nada_corre(monkeypatch):
    """No bwrap, and an execution that only takes note of what it was given."""
    pedidos: list[list[str]] = []

    def falsa(argv, **_):
        pedidos.append([str(a) for a in argv])
        return runner.Result(status=0, stdout="", stderr="")

    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    monkeypatch.setattr(runner, "run", falsa)
    return pedidos


def _por_lingua(lingua):
    from ft42.core.cex import CRunner
    from ft42.core.makeex import MakeRunner
    from ft42.core.pyex import PyRunner

    ids = {"c": "exame/041-sandbox", "python": "python/204"}
    if lingua == "shell":
        return ShellRunner(exercise())
    if lingua == "make":
        from ft42.core.makepack import load_make_pack
        return MakeRunner(load_make_pack()[0])
    ex = next(e for _, e in _os_quatro_packs() if e.id == ids[lingua])
    return (CRunner if lingua == "c" else PyRunner)(ex)


@pytest.mark.parametrize("lingua, resposta", [
    ("shell", "kill -9 -1"),
    ("make", "all:\n\tpkill bash\n"),
    ("c", "#include <signal.h>\nvoid f(void){ kill(-1, SIGKILL); }\n"),
    ("python", "import subprocess\nsubprocess.run(['pkill', 'bash'])\n"),
])
def test_recusar_um_sinal_a_todos_nao_e_um_chumbo(nada_corre, lingua, resposta):
    report = _por_lingua(lingua).check(resposta)

    assert nada_corre == [], "correu antes de recusar"
    assert not report.student_failures
    assert report.not_student_fault
    assert report.findings[0].fault is Fault.ENVIRONMENT
    assert "bubblewrap" in report.findings[0].fix


def test_c_que_permite_kill_sem_cerca_nao_e_avaliado(nada_corre, monkeypatch):
    """After a failed fork, `kill(pid, …)` is `kill(-1, …)`: no text shows it."""
    monkeypatch.setattr(jail, "signal_fence", lambda: None)
    corredor = _por_lingua("c")
    report = corredor.check(corredor.exercise.solution)

    assert nada_corre == []
    assert report.not_student_fault and not report.student_failures
    assert "bubblewrap" in report.findings[0].fix


def test_c_que_permite_kill_com_cerca_corre(nada_corre, monkeypatch):
    monkeypatch.setattr(jail, "signal_fence", lambda: lambda: True)
    corredor = _por_lingua("c")
    corredor.check(corredor.exercise.solution)
    assert nada_corre, "com a cerca posta, o exercício devia correr"


def test_com_bwrap_nada_disto_se_aplica(monkeypatch):
    """With the box, the answer reaches nobody: no refusal and no fence."""
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.JAILED)

    def nunca(*_):
        raise AssertionError("não devia ser chamado com bwrap")

    monkeypatch.setattr(jail, "screen", nunca)
    monkeypatch.setattr(jail, "signal_fence", nunca)
    monkeypatch.setattr(jail, "unfenced_kill", nunca)
    monkeypatch.setattr(
        runner, "run",
        lambda *_, **__: runner.Result(status=1, stdout="", stderr="x"))
    for lingua in ("c", "python"):
        corredor = _por_lingua(lingua)
        report = corredor.check(corredor.exercise.solution)
        assert all(f.fault is not Fault.ENVIRONMENT for f in report.findings)


com_cerca = pytest.mark.skipif(
    jail.signal_fence() is None, reason="este kernel não tem a cerca")


def _tem_ambito_de_sinais() -> bool:
    """Landlock 6 (Linux 6.12) is what holds a signal to one process."""
    import platform
    partes = platform.release().split(".")
    return (sys.platform.startswith("linux")
            and (int(partes[0]), int(partes[1].split("-")[0])) >= (6, 12)
            and "landlock" in _le("/sys/kernel/security/lsm"))


def _le(caminho: str) -> str:
    try:
        return Path(caminho).read_text()
    except OSError:
        return ""


@com_cerca
@pytest.mark.skipif(not _tem_ambito_de_sinais(), reason="sem Landlock 6")
def test_a_resposta_nao_alcanca_um_processo_de_fora(monkeypatch, tmp_path):
    """The one at risk is a `sleep` of the test, and nobody else."""
    import subprocess

    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    alheio = subprocess.Popen(["sleep", "30"])
    try:
        r = runner.run(["bash", "-c", f"kill -TERM {alheio.pid}"],
                       cwd=tmp_path, limpo=True)
        assert r.status != 0 and "not permitted" in r.stderr
        with pytest.raises(subprocess.TimeoutExpired):
            alheio.wait(timeout=0.3)
    finally:
        alheio.kill()
        alheio.wait()


@com_cerca
def test_a_cerca_deixa_a_resposta_mandar_nos_seus_processos(
        monkeypatch, tmp_path):
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    r = runner.run(
        ["bash", "-c", "sleep 9 & kill -0 $! && kill $!; wait $!; echo $?"],
        cwd=tmp_path, limpo=True)
    assert r.stdout == "143\n"


@com_cerca
def test_a_cerca_nao_estraga_o_tempo_limite(monkeypatch, tmp_path):
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    r = runner.run(["bash", "-c", "sleep 30"], cwd=tmp_path, limpo=True,
                   timeout=0.3)
    assert r.timed_out


@com_cerca
def test_com_a_cerca_o_leaksanitizer_continua_a_ver_a_fuga(
        monkeypatch, tmp_path):
    """LSan uses ptrace; a fence that stopped it would hide the leak."""
    if not runner.sanitizer_works():
        pytest.skip("sem AddressSanitizer")
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    (tmp_path / "a.c").write_text(
        "#include <stdlib.h>\n"
        "int main(void){ char *volatile p = malloc(7); p = 0; return p != 0; }\n")
    feito = runner.compile_c([tmp_path / "a.c"], tmp_path / "a", cwd=tmp_path,
                             sanitize=True, jaula=tmp_path)
    assert feito.ok, feito.log
    r = runner.run([tmp_path / "a"], cwd=tmp_path, jaula=tmp_path,
                   limites=runner.SEM_LIMITE_DE_MEMORIA,
                   env={"ASAN_OPTIONS": "detect_leaks=1"})
    assert "LeakSanitizer" in r.stderr and not r.ok


@com_cerca
@jailed
def test_a_cerca_recusa_o_sinal_a_todos():
    """Signal 0 sends nothing, and even so it only runs in its own namespace."""
    import os
    import subprocess

    dentro = (
        "import os, subprocess, sys\n"
        "de_fora, src = sys.argv[1:]\n"
        "if os.readlink('/proc/self/ns/pid') == de_fora or os.getpid() > 50:\n"
        "    sys.exit('not isolated')\n"
        "sys.path.insert(0, src)\n"
        "from ft42.core import jail\n"
        "tenta = 'import os; os.kill(-1, 0)'\n"
        "outro = subprocess.Popen(['sleep', '30'])\n"
        "for cerca in (None, jail.signal_fence()):\n"
        "    r = subprocess.run([sys.executable, '-c', tenta],\n"
        "                       preexec_fn=cerca, stderr=subprocess.PIPE)\n"
        "    print(r.returncode, b'PermissionError' in r.stderr)\n")
    r = subprocess.run(
        ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
         "--unshare-all", "--unshare-pid", "--die-with-parent",
         sys.executable, "-B", "-c", dentro, os.readlink("/proc/self/ns/pid"),
         str(Path(jail.__file__).resolve().parents[2])],
        capture_output=True, text=True, timeout=60)
    assert r.stdout.split("\n")[:2] == ["0 False", "1 True"], r.stderr
