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
    def _corre(ha: set[str], *comando, uname="Linux",
               sem=(), python=None) -> sp.CompletedProcess:
        pasta = Path(tempfile.mkdtemp(dir=tmp_path))
        (pasta / "uname").write_text(f"#!/bin/sh\necho {uname}\n")
        (pasta / "uname").chmod(0o755)
        for nome in {*DE_BASE, *ha} - {*sem}:
            #: A `cc` that compiles nothing: the sanitizer is missing.
            alvo = shutil.which(nome) if nome in (*DE_BASE, "bash") \
                else "/bin/true"
            if nome == "python3" and python:
                alvo = python
            (pasta / nome).symlink_to(alvo)
        env = {k: v for k, v in os.environ.items()
               if k not in ("FT42_DIR", "FT42_WORK", "FT42_BINDIR")}
        return sp.run([str(c) for c in comando], capture_output=True,
                      text=True, timeout=60, stdin=sp.DEVNULL,
                      env={**env, "PATH": str(pasta), "HOME": str(tmp_path)})
    return _corre


def doctor(corre, ha=(), lang="en", sistema="Linux"):
    """On the system it is told, which it asks Python for."""
    ft42 = str(RAIZ / "bin" / "ft42")
    programa = (f"import platform, runpy; platform.system = lambda: {sistema!r};"
                f"runpy.run_path({ft42!r}, run_name='__main__')")
    return corre(set(ha), sys.executable, "-c", programa, "--no-color",
                 "--lang", lang, "doctor")


def instala(corre, ha=(), shell="/bin/sh", **mais):
    return corre(set(ha), shell, RAIZ / "instalar.sh", **mais)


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
    assert "Then run this again.\nWithout sudo, ask" in feito.stdout
    assert "Without sudo, ask" in visto.stdout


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


@pytest.mark.parametrize("lang, dito", [
    ("pt", "só foi testado em Linux, e isto é Darwin"),
    ("en", "only tested on Linux, and this is Darwin"),
    ("fr", "testé que sous Linux, et ceci est Darwin")])
def test_fora_do_linux_ninguem_fala_do_apt(corre, lang, dito):
    """With all of them missing, and with only the recommended ones. The same
    rule in two languages: the installer runs before there is a Python."""
    for ha in ((), {"bash", "cc", "make"}):
        visto = doctor(corre, ha, lang, sistema="Darwin")
        feito = instala(corre, ha, uname="Darwin")
        assert dito in " ".join(visto.stdout.split()), visto.stdout
        assert "only tested on Linux, and this is Darwin" in feito.stdout
        for r in (visto, feito):
            assert not re.search(r"\bapt\b|sudo", r.stdout), r.stdout
            assert "pipx install norminette" in r.stdout
            assert "Traceback" not in r.stderr


def test_o_instalador_diz_para_que_sistema_e_o_comando(corre):
    """There is Linux without `apt`, too."""
    assert "On Debian or Ubuntu, copy:\n  sudo apt install bubblewrap\n" in \
        instala(corre, TODAS - {"bwrap"}).stdout
    so_pipx = instala(corre, (TODAS | {"pipx"}) - {"norminette"}).stdout
    assert "Recommended, not required: norminette\n  pipx install" in so_pipx
    assert "Debian" not in so_pipx


def test_o_comando_para_abrir_copia_se_de_uma_pasta_com_espaco(corre, tmp_path):
    pasta = tmp_path / "l'école 42"
    (pasta / "src/ft42/packs").mkdir(parents=True)
    (pasta / "bin").mkdir()
    (pasta / "bin/ft42").write_text("#!/bin/sh\necho opened\n")
    (pasta / "bin/ft42").chmod(0o755)
    shutil.copy(RAIZ / "instalar.sh", pasta)
    shutil.copy(FONTE / "packs/ferramentas.tsv", pasta / "src/ft42/packs")
    r = corre(TODAS - {"cc"}, "/bin/sh", pasta / "instalar.sh")
    comando = r.stdout.splitlines()[-1].split("ft42 opens with:  ")[1]
    assert sp.run(["sh", "-c", comando], capture_output=True, text=True,
                  timeout=30).stdout == "opened\n", comando


@pytest.mark.parametrize("ha", [TODAS - {"cc"}, TODAS])
def test_com_um_python_antigo_o_instalador_nao_diz_que_abre(corre, tmp_path, ha):
    antigo = tmp_path / "antigo"
    antigo.write_text(f"""#!/bin/sh
[ "$1" = - ] && exec {sys.executable} -c "raise SystemExit(1)"
[ "$1" = -c ] || exit 9
exec {sys.executable} -c "import sys; sys.version_info = (3, 9, 12)
$2" "$3"
""")
    antigo.chmod(0o755)
    r = corre(ha, "/bin/sh", RAIZ / "instalar.sh", python=antigo)
    assert r.returncode == 1
    assert r.stdout.endswith("ft42 needs Python 3.10 or newer.\n"), r.stdout
    assert "opens with" not in r.stdout


def test_sem_sudo_o_instalador_diz_como_abrir(corre):
    """Only where it opens: without a Python there is nothing to say."""
    abre = f"Until then, ft42 opens with:  {RAIZ / 'bin' / 'ft42'}\n"
    assert instala(corre, TODAS - {"cc"}).stdout.endswith(abre)
    sem = instala(corre, TODAS, sem=("python3",))
    assert "Missing and required: python3\n" in sem.stdout
    assert sem.stdout.endswith("Without sudo, ask whoever runs this machine.\n")


def test_so_se_fala_do_sudo_quando_ha_um_comando_com_ele(monkeypatch):
    from ft42.core import ferramentas

    monkeypatch.setattr(ferramentas.platform, "system", lambda: "Linux")
    monkeypatch.setattr(ferramentas.shutil, "which", lambda nome: "/x/pipx")
    assert ferramentas.instalacao(["norminette"]) == (
        "Copia:", ["pipx install norminette"], "")
    assert "sudo" in ferramentas.instalacao(["norminette", "git"])[2]


def test_o_readme_diz_o_mesmo_que_a_tabela(monkeypatch):
    from ft42.core.ferramentas import comando, shutil

    monkeypatch.setattr(shutil, "which", lambda nome: None)
    texto = (RAIZ / "README.md").read_text("utf-8")
    apt, pipx = comando([*TODAS, "python3", "sanitizer"]).splitlines()
    assert re.findall(r"`(sudo apt[^`]*)`", texto) == [apt]
    assert f"`{pipx}`" in texto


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
