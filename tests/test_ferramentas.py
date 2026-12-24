"""What to type to install what is missing: one table, read by `ft42 doctor`,
by the grader, and by the installer, which runs before there is a Python."""

from __future__ import annotations

import os
import re
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
FONTE = RAIZ / "src" / "ft42"
#: What the installer and ft42 use to do their own work.
DE_BASE = ("dirname", "readlink", "mkdir", "chmod", "ln", "grep", "python3")
TODAS = {"bash", "cc", "make", "norminette", "valgrind", "bwrap", "git"}

FALTA = {"pt": "Em falta: {}. Em Debian ou Ubuntu, copia:",
         "en": "Missing: {}. On Debian or Ubuntu, copy:",
         "fr": "Manquant : {}. Sous Debian ou Ubuntu, copie :"}
SEM_ELE = {"pt": "sem ele, os erros de memória não são procurados",
           "en": "without it, memory errors are not looked for",
           "fr": "sans lui, les erreurs de mémoire ne sont pas cherchées"}


@pytest.fixture
def corre(tmp_path):
    """Runs one of the two, with nothing on the PATH but these."""
    def _corre(ha: set[str], *comando) -> sp.CompletedProcess:
        pasta = Path(tempfile.mkdtemp(dir=tmp_path))
        for nome in (*DE_BASE, *ha):
            #: A `cc` that compiles nothing: the sanitizer is missing.
            alvo = shutil.which(nome) if nome in (*DE_BASE, "bash") \
                else "/bin/true"
            (pasta / nome).symlink_to(alvo)
        env = {k: v for k, v in os.environ.items()
               if k not in ("FT42_DIR", "FT42_WORK", "FT42_BINDIR")}
        return sp.run([str(c) for c in comando], capture_output=True,
                      text=True, timeout=60, stdin=sp.DEVNULL,
                      env={**env, "PATH": str(pasta), "HOME": str(tmp_path)})
    return _corre


def doctor(corre, ha=(), lang="en"):
    return corre(set(ha), sys.executable, RAIZ / "bin" / "ft42", "--no-color",
                 "--lang", lang, "doctor")


def instala(corre, ha=(), shell="/bin/sh"):
    return corre(set(ha), shell, RAIZ / "instalar.sh")


def do_apt(r) -> list[str]:
    return [linha.strip() for linha in r.stdout.splitlines()
            if linha.strip().startswith("sudo apt install")]


@pytest.mark.parametrize("shell", ["/bin/dash", "/bin/bash"])
def test_sem_ferramentas_os_dois_dizem_a_mesma_linha(corre, shell):
    if not Path(shell).exists():
        pytest.skip(f"no {shell}")
    visto, feito = doctor(corre), instala(corre, shell=shell)
    assert feito.returncode == 1 and visto.returncode == 1
    linha, = do_apt(visto)
    assert do_apt(feito) == [linha], feito.stdout + feito.stderr
    assert linha == ("sudo apt install bash gcc make pipx valgrind "
                     "bubblewrap git libasan8")
    for r in (visto, feito):
        assert "pipx install norminette" in map(str.strip,
                                                r.stdout.splitlines())
    assert "Missing and required: bash cc make\n" in feito.stdout
    assert feito.stdout.endswith("Then run this again.\n")


def test_o_instalador_so_fala_do_bubblewrap_quando_falta(corre):
    com = instala(corre, TODAS - {"norminette"})
    assert com.returncode == 0, com.stdout + com.stderr
    assert "bubblewrap" not in com.stdout
    assert "pipx install norminette" in com.stdout
    sem = instala(corre, TODAS - {"bwrap"})
    assert do_apt(sem) == ["sudo apt install bubblewrap"]
    assert "isolates the code" in sem.stdout


@pytest.mark.parametrize("lang", FALTA)
def test_o_doctor_da_linhas_que_se_copiam(corre, lang):
    """Each command alone on its line, with no full stop to copy along."""
    r = doctor(corre, (TODAS | {"pipx"}) - {"cc", "norminette"}, lang)
    linhas = [linha.strip() for linha in r.stdout.splitlines()]
    onde = linhas.index(FALTA[lang].format("cc, norminette, sanitizer"))
    assert linhas[onde + 1:onde + 3] == ["sudo apt install gcc libasan8",
                                        "pipx install norminette"]
    sanitizer, = (x for x in linhas if x.startswith("✘ sanitizer"))
    assert sanitizer.endswith(SEM_ELE[lang])


def test_o_nome_que_nao_esta_na_tabela_e_o_do_pacote():
    from ft42.core.ferramentas import comando

    assert comando(["strace", "ss", "ip"]) == \
        "sudo apt install iproute2 strace"
    assert comando([]) == ""


def test_ninguem_escreve_o_comando_a_mao():
    """The package has one place, `packs/ferramentas.tsv`."""
    maus = [str(f.relative_to(FONTE)) for f in FONTE.rglob("*.py")
            if re.search(r"\bapt(-get)? install", f.read_text("utf-8"))
            and f.relative_to(FONTE).as_posix() != "core/ferramentas.py"]
    assert maus == []
