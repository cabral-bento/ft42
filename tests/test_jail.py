"""Tests for the isolation.

Regression of a hole measured on 2026-11-30: a shell-exercise answer deleted
files outside the work folder, and `$HOME` pointed at the real home folder. In
a tool for people learning `rm`, experimenting could destroy their own work.
"""

from __future__ import annotations

import sys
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
