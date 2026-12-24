"""Installed, the command has to work from any folder.

The launcher resolves its own path, so it needs neither `PYTHONPATH` nor to be
at the repository root. What these tests pin down is that — including through a
symbolic link, which is how the installer puts it on the `PATH`.

Why it is not an alias: an alias only exists in an interactive bash or zsh
shell. The installer put an alias in `.bashrc`, and whoever uses fish installed
and had no command at all. A link in `~/.local/bin` works in any shell, in
scripts, in Makefiles and in another terminal.
"""

from __future__ import annotations

import os
import shutil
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
#  The launcher
# ===========================================================================


def test_o_arrancador_existe_e_e_executavel():
    assert ARRANCADOR.is_file()
    assert os.access(ARRANCADOR, os.X_OK), "sem bit de execução"
    assert ARRANCADOR.read_text().startswith("#!"), "sem shebang"


@pytest.mark.parametrize("de_onde", ["raiz", "tmp", "lar"])
def test_corre_de_qualquer_pasta(tmp_path, de_onde):
    """The folder it is called from cannot change anything."""
    cwd = {"raiz": RAIZ, "tmp": tmp_path, "lar": Path.home()}[de_onde]
    r = corre([ARRANCADOR, "--no-color", "--no-clear", "--version"], cwd=cwd)
    assert r.returncode == 0, r.stderr
    assert "ft42" in r.stdout


def test_corre_sem_pythonpath(tmp_path):
    """Without `PYTHONPATH`: the launcher resolves `src/` by its own location."""
    r = corre([ARRANCADOR, "--no-color", "--no-clear", "--version"],
              cwd=tmp_path, env={"PYTHONPATH": ""})
    assert r.returncode == 0, r.stderr


def test_corre_atraves_de_uma_ligacao(tmp_path):
    """This is how it ends up on the `PATH`, so this is how it has to work.

    `Path(__file__).resolve()` follows the link to the real file — without it,
    `src/` would be looked for next to the link and would not exist.
    """
    ligacao = tmp_path / "ft42"
    ligacao.symlink_to(ARRANCADOR)
    r = corre([ligacao, "--no-color", "--no-clear", "--version"], cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "ft42" in r.stdout


def test_um_python_antigo_diz_o_que_falta(tmp_path):
    """One line, instead of a traceback from the middle of an import."""
    programa = ("import sys, runpy; sys.version_info = (3, 9, 12, 'final', 0);"
                f"sys.argv = [{str(ARRANCADOR)!r}];"
                f"runpy.run_path({str(ARRANCADOR)!r}, run_name='__main__')")
    r = corre([sys.executable, "-c", programa], cwd=tmp_path)
    assert r.returncode == 1
    assert "needs Python 3.10 or newer" in r.stderr
    assert "Python 3.9" in r.stderr
    assert "Traceback" not in r.stderr


def test_encontra_os_packs_de_outra_pasta(tmp_path):
    """The content comes from the package, not from the folder you are in."""
    r = corre([ARRANCADOR, "--no-color", "--no-clear", "path"],
              cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "libft" in r.stdout
    assert "milestone 00" in r.stdout


def test_o_progresso_nao_depende_da_pasta(tmp_path):
    """Two calls from different folders see the same progress."""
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
#  The installer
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
    """The project changed folder once; the old link was left dangling."""
    destino = tmp_path / "bin"
    destino.mkdir()
    (destino / "ft42").symlink_to(tmp_path / "um-sitio-que-nao-existe")
    r = corre(["bash", INSTALADOR], env={"FT42_BINDIR": str(destino)})
    assert r.returncode == 0, r.stderr
    assert (destino / "ft42").resolve() == ARRANCADOR.resolve()
    assert "link updated" in r.stdout


def test_o_instalador_nao_pisa_um_ficheiro_que_nao_e_dele(tmp_path):
    destino = tmp_path / "bin"
    destino.mkdir()
    (destino / "ft42").write_text("um programa de outra pessoa\n")
    r = corre(["bash", INSTALADOR], env={"FT42_BINDIR": str(destino)})
    assert r.returncode != 0
    assert "is not a link" in r.stdout
    assert (destino / "ft42").read_text() == "um programa de outra pessoa\n"


@pytest.mark.parametrize("faltam, apt, pipx", [
    ({"norminette", "valgrind", "bwrap", "git"},
     "sudo apt install pipx valgrind bubblewrap git", True),
    ({"norminette"}, "sudo apt install pipx", True),
    ({"bwrap"}, "sudo apt install bubblewrap", False),
])
def test_o_instalador_so_pede_ao_apt_o_que_o_apt_tem(tmp_path, faltam, apt,
                                                     pipx):
    """`apt` refuses the whole line for one name it does not know, and
    `bubblewrap` was on that line, with `norminette`."""
    pasta = tmp_path / "path"
    pasta.mkdir()
    for nome in ("bash", "cc", "make", "python3", "dirname", "readlink",
                 "mkdir", "chmod", "ln", "sed", "cat", "rm"):
        (pasta / nome).symlink_to(shutil.which(nome))
    for nome in {"norminette", "valgrind", "bwrap", "git"} - faltam:
        (pasta / nome).symlink_to("/bin/true")
    r = corre(["bash", INSTALADOR], env={"FT42_BINDIR": str(tmp_path / "bin"),
                                         "PATH": str(pasta)})
    assert r.returncode == 0, r.stderr + r.stdout
    linhas = [x.strip() for x in r.stdout.splitlines()]
    assert [x for x in linhas if x.startswith("sudo apt")] == [apt] * bool(apt)
    assert ("pipx install norminette" in linhas) == pipx


def test_o_instalador_diz_como_por_no_path_em_cada_shell(tmp_path):
    """Including fish, which was precisely what was missing."""
    r = corre(["bash", INSTALADOR], env={"FT42_BINDIR": str(tmp_path / "bin"),
                                         "PATH": "/usr/bin:/bin"})
    assert "fish_add_path" in r.stdout
    assert ".bashrc" in r.stdout
    assert ".zshrc" in r.stdout
