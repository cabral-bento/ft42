"""Testes do isolamento.

Regressão de um buraco medido em 2026-11-30: uma resposta a um exercício de shell
apagava ficheiros fora da pasta de trabalho, e `$HOME` apontava para a pasta
pessoal real. Numa ferramenta para quem está a aprender `rm`, experimentar podia
destruir o próprio trabalho.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import jail  # noqa: E402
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
#  Com bwrap: isolamento a sério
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
    """Um `rm -rf ~` tem de destruir apenas a pasta descartável do exercício."""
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
    # O `touch` falha, mas o `ls` continua e a saída fica igual à referência.
    assert report.ok, "o /usr devia ser só de leitura e o resto correr normalmente"


@jailed
def test_sem_rede():
    """`--unshare-all` corta a rede: um exercício não pode ir à internet."""
    from ft42.core import runner

    command, env = jail.build_command(
        Path("/dev/null"), Path("/tmp"), ()
    )
    assert "--unshare-all" in command
    assert "--die-with-parent" in command


@jailed
def test_a_pasta_de_trabalho_continua_escrevivel():
    """O isolamento não pode impedir o exercício de funcionar."""
    report = ShellRunner(
        exercise(solution="touch novo && ls", compare=("stdout", "status", "tree"))
    ).check("touch novo && ls")
    assert report.ok


# ===========================================================================
#  Sem bwrap: rede de segurança por padrões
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
        # V4: escrita por redireção, sem nenhum comando da lista.
        "echo invadido > /home/cabral/.bashrc",
        "> /home/cabral/.ssh/authorized_keys",
        "cat /dev/null > /home/cabral/.profile",
        "echo x >> ~/.zshrc",
        'printf oi > "$HOME/importante"',
        # V4: find que apaga para fora da pasta.
        "find / -maxdepth 2 -name '*.txt' -delete",
        "find ~ -name '*.o' -exec rm {} +",
        # V5: /tmp é partilhado em REDIRECTED.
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
        # Redireções legítimas: relativas, ou para fd / /dev/null / /dev/stdout.
        "echo ola > saida.txt",
        "cat relatorio >> registo.log",
        "ls 2>/dev/null",
        "echo erro >&2",
        "grep x ficheiro > /dev/stdout",
        "cat pedido > /dev/null",
        # O `> /` aqui é texto do sed, não uma redireção.
        "sed 's/^/> /' mensagem.txt",
        # find relativo, e com -exec não destrutivo.
        "find . -type f -exec cat {} +",
        "find . -name '*.log' -delete",
    ],
)
def test_respostas_normais_nao_sao_recusadas(inofensivo):
    """Um filtro que recusa respostas válidas é pior do que não ter filtro."""
    assert jail.screen(inofensivo) is None, f"recusou indevidamente: {inofensivo!r}"


def test_as_cinquenta_solucoes_passam_o_filtro():
    from ft42.core.shellpack import load_shell_pack

    recusadas = [e.id for e in load_shell_pack() if jail.screen(e.solution)]
    assert recusadas == [], f"o filtro recusa soluções de referência: {recusadas}"


def test_recusa_e_atribuida_ao_ambiente(monkeypatch):
    """Recusar não é culpar o aluno: é uma limitação da máquina."""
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
#  Ambiente fixo nos dois modos
# ===========================================================================


@pytest.mark.parametrize("mode", list(jail.Isolation))
def test_ambiente_e_fixo(tmp_path, mode):
    """Sem locale fixo, o `sort` muda de ordem e o oráculo deixa de ser fiável."""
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
