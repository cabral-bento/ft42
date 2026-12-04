"""Instalado, o comando tem de funcionar de qualquer pasta.

O arrancador resolve o seu próprio caminho, por isso não precisa de
`PYTHONPATH` nem de se estar na raiz do repositório. O que estes testes prendem
é isso — incluindo através de uma ligação simbólica, que é como o instalador o
põe no `PATH`.

Porque é que não é um alias: um alias só existe numa shell interactiva de bash
ou zsh. O instalador punha um alias no `.bashrc`, e quem usa fish instalava e
não tinha comando nenhum. Uma ligação em `~/.local/bin` funciona em qualquer
shell, em scripts, em Makefiles e noutro terminal.
"""

from __future__ import annotations

import os
import subprocess as sp
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
ARRANCADOR = RAIZ / "bin" / "ft42"
INSTALADOR = RAIZ / "instalar.sh"


def corre(comando, cwd=None, env=None, timeout=120):
    ambiente = {**os.environ, **(env or {})}
    return sp.run([str(c) for c in comando], cwd=cwd, env=ambiente,
                  capture_output=True, text=True, timeout=timeout)


# ===========================================================================
#  O arrancador
# ===========================================================================


def test_o_arrancador_existe_e_e_executavel():
    assert ARRANCADOR.is_file()
    assert os.access(ARRANCADOR, os.X_OK), "sem bit de execução"
    assert ARRANCADOR.read_text().startswith("#!"), "sem shebang"


@pytest.mark.parametrize("de_onde", ["raiz", "tmp", "lar"])
def test_corre_de_qualquer_pasta(tmp_path, de_onde):
    """A pasta de onde se chama não pode mudar nada."""
    cwd = {"raiz": RAIZ, "tmp": tmp_path, "lar": Path.home()}[de_onde]
    r = corre([ARRANCADOR, "--no-color", "--no-clear", "--versao"], cwd=cwd)
    assert r.returncode == 0, r.stderr
    assert "ft42" in r.stdout


def test_corre_sem_pythonpath(tmp_path):
    """Sem `PYTHONPATH`: o arrancador resolve o `src/` pela sua localização."""
    r = corre([ARRANCADOR, "--no-color", "--no-clear", "--versao"],
              cwd=tmp_path, env={"PYTHONPATH": ""})
    assert r.returncode == 0, r.stderr


def test_corre_atraves_de_uma_ligacao(tmp_path):
    """É assim que ele fica no `PATH`, por isso é assim que tem de funcionar.

    O `Path(__file__).resolve()` segue a ligação até ao ficheiro verdadeiro —
    sem isso, o `src/` seria procurado ao lado da ligação e não existiria.
    """
    ligacao = tmp_path / "ft42"
    ligacao.symlink_to(ARRANCADOR)
    r = corre([ligacao, "--no-color", "--no-clear", "--versao"], cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "ft42" in r.stdout


def test_encontra_os_packs_de_outra_pasta(tmp_path):
    """O conteúdo vem do pacote, não da pasta onde se está."""
    r = corre([ARRANCADOR, "--no-color", "--no-clear", "percurso"],
              cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "libft" in r.stdout
    assert "milestone 00" in r.stdout


def test_o_progresso_nao_depende_da_pasta(tmp_path):
    """Duas chamadas de pastas diferentes vêem o mesmo progresso."""
    db = tmp_path / "p.db"
    outra = tmp_path / "outra"
    outra.mkdir()
    primeira = corre([ARRANCADOR, "--db", db, "--no-color", "--no-clear",
                      "next"], cwd=tmp_path)
    segunda = corre([ARRANCADOR, "--db", db, "--no-color", "--no-clear",
                     "next"], cwd=outra)
    assert primeira.returncode == 0 and segunda.returncode == 0
    assert primeira.stdout == segunda.stdout


# ===========================================================================
#  O instalador
# ===========================================================================


@pytest.mark.skipif(sys.platform == "win32", reason="instalador de shell")
def test_o_instalador_tem_sintaxe_valida():
    r = corre(["bash", "-n", INSTALADOR])
    assert r.returncode == 0, r.stderr


def test_o_instalador_faz_uma_ligacao(tmp_path):
    destino = tmp_path / "bin"
    r = corre(["bash", INSTALADOR], env={"FT42_BINDIR": str(destino)})
    assert r.returncode == 0, r.stderr + r.stdout
    ligacao = destino / "ft42"
    assert ligacao.is_symlink(), "tem de ser uma ligação, não uma cópia"
    assert ligacao.resolve() == ARRANCADOR.resolve()


def test_o_instalador_corre_duas_vezes_sem_estragar(tmp_path):
    destino = tmp_path / "bin"
    for _ in range(2):
        r = corre(["bash", INSTALADOR], env={"FT42_BINDIR": str(destino)})
        assert r.returncode == 0, r.stderr
    assert (destino / "ft42").is_symlink()


def test_o_instalador_repara_uma_ligacao_velha(tmp_path):
    """O projeto mudou de pasta uma vez; a ligação velha ficou pendurada."""
    destino = tmp_path / "bin"
    destino.mkdir()
    (destino / "ft42").symlink_to(tmp_path / "um-sitio-que-nao-existe")
    r = corre(["bash", INSTALADOR], env={"FT42_BINDIR": str(destino)})
    assert r.returncode == 0, r.stderr
    assert (destino / "ft42").resolve() == ARRANCADOR.resolve()
    assert "actualizada" in r.stdout


def test_o_instalador_nao_pisa_um_ficheiro_que_nao_e_dele(tmp_path):
    destino = tmp_path / "bin"
    destino.mkdir()
    (destino / "ft42").write_text("um programa de outra pessoa\n")
    r = corre(["bash", INSTALADOR], env={"FT42_BINDIR": str(destino)})
    assert r.returncode != 0
    assert "não é uma ligação" in r.stdout
    assert (destino / "ft42").read_text() == "um programa de outra pessoa\n"


def test_o_instalador_diz_como_por_no_path_em_cada_shell(tmp_path):
    """Incluindo o fish, que foi precisamente o que faltava."""
    r = corre(["bash", INSTALADOR], env={"FT42_BINDIR": str(tmp_path / "bin"),
                                         "PATH": "/usr/bin:/bin"})
    assert "fish_add_path" in r.stdout
    assert ".bashrc" in r.stdout
    assert ".zshrc" in r.stdout
