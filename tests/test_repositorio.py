"""What git is asked about a folder that may be someone else's.

The bait only makes a file, in the test's own folder. Each way of making git run
a program is written in the repository, and none may run.
"""

from __future__ import annotations

import ast
import hashlib
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from ft42.core import (  # noqa: E402
    composeprojeto, jail, project, repositorio, sandbox)
from ft42.core.verdict import Report, Severity  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("git") is None,
                                reason="precisa do git")


def git(pasta: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=a", "-c", "user.email=a@b", "-c",
         "protocol.file.allow=always", "-C", str(pasta), *args],
        check=True, capture_output=True, text=True).stdout


def _projeto(raiz: Path, commit: bool = True) -> Path:
    raiz.mkdir(parents=True)
    for nome, texto in {
            "a.c": "int a;\n", "lixo.o": "x", ".gitignore": "*.log\nfora/\n",
            "nota.log": "x", "fora/x.c": "int x;\n",
            "com espaço/é.c": "int e;\n", "com espaço/é.log": "x",
            "com espaço/.gitignore": "!fica.log\n",
            "com espaço/fica.log": "x"}.items():
        (raiz / nome).parent.mkdir(exist_ok=True)
        (raiz / nome).write_text(texto)
    git(raiz, "init", "-q")
    if commit:
        git(raiz, "add", "-A")
        git(raiz, "commit", "-qm", "x")
    return raiz


@pytest.fixture(params=["com bwrap", "sem bwrap"])
def caixa(request, monkeypatch):
    if request.param == "sem bwrap":
        monkeypatch.setattr(jail, "available",
                            lambda: jail.Isolation.REDIRECTED)
    elif not jail.available().is_real:
        pytest.skip("sem bwrap")


def _pergunta_tudo(pasta: Path, copia: Path) -> dict:
    """The four places that ask git about the folder."""
    with sandbox.Sandbox(pasta) as feita:
        shutil.copytree(feita, copia)
    rastreados = project.tracked_files(pasta)
    return {
        "copia": {p.relative_to(copia).as_posix()
                  for p in copia.rglob("*") if p.is_file()},
        "rastreados": rastreados and {p.as_posix() for p in rastreados},
        "fontes": {p.relative_to(pasta).as_posix()
                   for p in sandbox.tracked_sources(pasta)},
        "entrega": composeprojeto._ficheiros_do_repositorio(pasta, copia)}


NORMAL = {
    "copia": {"a.c", ".gitignore", "com espaço/é.c", "com espaço/.gitignore",
              "com espaço/fica.log"},
    "rastreados": {"a.c", "lixo.o", ".gitignore", "com espaço/é.c",
                   "com espaço/.gitignore", "com espaço/fica.log"},
    "fontes": {"a.c", "com espaço/é.c"},
    "entrega": {"a.c", "lixo.o", ".gitignore", "com espaço/é.c",
                "com espaço/.gitignore", "com espaço/fica.log"},
}


# -- nothing of theirs runs --------------------------------------------------

def _config(chave: str, valor: str = "{isco}"):
    return lambda raiz, isco: git(raiz, "config", chave,
                                  valor.format(isco=isco))


def _filtro(tipo: str):
    def arma(raiz: Path, isco: Path) -> None:
        git(raiz, "config", f"filter.x.{tipo}", str(isco))
        (raiz / ".gitattributes").write_text("*.c filter=x diff=x\n")
        #: Same size and another date: git has to read it to know.
        (raiz / "a.c").write_text("int b;\n")
        os.utime(raiz / "a.c", (1, 1))
    return arma


def _incluida(raiz: Path, isco: Path) -> None:
    (raiz / "mais").write_text(f"[core]\n\tfsmonitor = {isco}\n")
    git(raiz, "config", "include.path", "../mais")


def _submodulo(raiz: Path, isco: Path) -> None:
    outro = _projeto(raiz.parent / "outro")
    git(raiz, "submodule", "add", "-q", str(outro), "m")
    git(raiz / "m", "config", "core.fsmonitor", str(isco))


def _aninhado(raiz: Path, isco: Path) -> None:
    git(_projeto(raiz / "dentro"), "config", "core.fsmonitor", str(isco))


def _git_e_ficheiro(raiz: Path, isco: Path) -> None:
    git(raiz, "config", "core.fsmonitor", str(isco))
    (raiz / ".git").rename(raiz.parent / "git-alheio")
    (raiz / ".git").write_text("gitdir: ../git-alheio\n")


ARMAS = {
    "fsmonitor": _config("core.fsmonitor"),
    "include": _incluida,
    "clean": _filtro("clean"),
    "process": _filtro("process"),
    "submodulo": _submodulo,
    "aninhado": _aninhado,
    "git que e ficheiro": _git_e_ficheiro,
}


@pytest.mark.parametrize("arma", ARMAS)
def test_a_pasta_de_outra_pessoa_nao_corre_nada(tmp_path, caixa, arma):
    raiz = _projeto(tmp_path / "p")
    isco = tmp_path / "isco"
    isco.write_text(f"#!/bin/sh\necho x >> '{tmp_path}/mordeu'\n")
    isco.chmod(0o755)
    ARMAS[arma](raiz, isco)
    (tmp_path / "mordeu").unlink(missing_ok=True)   # git, while it was set up
    _pergunta_tudo(raiz, tmp_path / "copia")
    assert not (tmp_path / "mordeu").exists()


def test_o_ambiente_nao_manda_no_git(tmp_path, caixa, monkeypatch):
    raiz, outro = _projeto(tmp_path / "p"), _projeto(tmp_path / "outro")
    (outro / "so_no_outro.c").write_text("")
    git(outro, "add", "-A")
    isco = tmp_path / "isco"
    isco.write_text(f"#!/bin/sh\necho x >> '{tmp_path}/mordeu'\n")
    isco.chmod(0o755)
    for nome, valor in {
            "GIT_DIR": f"{outro}/.git", "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.fsmonitor",
            "GIT_CONFIG_VALUE_0": str(isco)}.items():
        monkeypatch.setenv(nome, valor)
    assert _pergunta_tudo(raiz, tmp_path / "copia") == NORMAL
    assert not (tmp_path / "mordeu").exists()


@pytest.mark.parametrize("feito", ["fifo", "zero", "lixo", "laco", "nulo"])
def test_um_git_estragado_e_uma_pasta_sem_repositorio(tmp_path, feito):
    raiz = _projeto(tmp_path / "p")
    indice = raiz / ".git" / "index"
    indice.unlink()
    if feito == "fifo":
        os.mkfifo(indice)
    elif feito == "zero":
        indice.symlink_to("/dev/zero")
    elif feito == "lixo":
        indice.write_bytes(b"DIRC" + bytes(range(256)))
    else:
        shutil.rmtree(raiz / ".git")
        (raiz / "laco").symlink_to("laco")
        (raiz / ".git").write_text(
            "gitdir: laco/x\n" if feito == "laco" else "gitdir: a\0b\n")
    assert project.tracked_files(raiz) is None
    assert raiz / "a.c" in sandbox.tracked_sources(raiz)


# -- and the answer is the one git gives -------------------------------------

@pytest.mark.parametrize("onde", [
    "normal", "worktree", "submodulo", "outro dono", "indice partido",
    "sha256"])
def test_a_lista_e_a_do_git(tmp_path, caixa, monkeypatch, onde):
    raiz = _projeto(tmp_path / "p")
    if onde == "worktree":
        git(raiz, "worktree", "add", "-q", str(tmp_path / "w"))
        raiz = tmp_path / "w"
        (raiz / "novo.log").write_text("")
    elif onde == "submodulo":
        fora = _projeto(tmp_path / "f")
        git(fora, "submodule", "add", "-q", str(raiz), "m")
        raiz = fora / "m"
        (raiz / "novo.log").write_text("")
    elif onde == "outro dono":
        monkeypatch.setenv("GIT_TEST_ASSUME_DIFFERENT_OWNER", "1")
    elif onde == "indice partido":
        git(raiz, "update-index", "--split-index")
        (raiz / "b.c").write_text("")
        git(raiz, "add", "b.c")
    elif onde == "sha256":
        shutil.rmtree(raiz / ".git")
        git(raiz, "init", "-q", "--object-format=sha256")
        git(raiz, "add", "-A")
    esperado = NORMAL
    if onde == "indice partido":
        esperado = {k: v | {"b.c"} for k, v in NORMAL.items()}
    assert _pergunta_tudo(raiz, tmp_path / "copia") == esperado


@pytest.mark.parametrize("onde", ["separado", "ligacao", "submodulo da worktree"])
def test_um_git_noutro_sitio_tambem_e_um_repositorio(tmp_path, caixa, onde):
    raiz = _projeto(tmp_path / "p")
    if onde == "separado":
        git(raiz, "init", "-q", f"--separate-git-dir={tmp_path / 'g'}")
    elif onde == "ligacao":
        (raiz / ".git").rename(tmp_path / "g")
        (raiz / ".git").symlink_to("../g")
    else:
        fora = _projeto(tmp_path / "f")
        git(fora, "submodule", "add", "-q", str(raiz), "m")
        git(fora, "commit", "-qm", "m")
        git(fora, "worktree", "add", "-q", str(tmp_path / "w"))
        git(tmp_path / "w", "submodule", "update", "-q", "--init")
        raiz = tmp_path / "w" / "m"
    (raiz / "novo.log").write_text("")
    assert _pergunta_tudo(raiz, tmp_path / "copia") == NORMAL


def _mete_no_indice(raiz: Path, nome: bytes) -> None:
    """What `git add` refuses to write."""
    velho = (raiz / ".git" / "index").read_bytes()
    entrada = struct.pack(">10I", *[0] * 6, 0o100644, 0, 0, 0) + b"\1" * 20 \
        + struct.pack(">H", len(nome)) + nome
    entrada += b"\0" * (8 - len(entrada) % 8)
    [quantos] = struct.unpack(">I", velho[8:12])
    novo = velho[:8] + struct.pack(">I", quantos + 1) + entrada + velho[12:-20]
    (raiz / ".git" / "index").write_bytes(novo + hashlib.sha1(novo).digest())


@pytest.mark.parametrize("como", ["indice", "absoluto", "ligacao",
                                  "pasta que e ligacao", "env do projeto"])
def test_nao_le_os_ficheiros_de_quem_avalia(tmp_path, caixa, como):
    raiz = _projeto(tmp_path / "p")
    casa = tmp_path / "casa"
    casa.mkdir()
    for nome in ("x.env", "credentials.txt", ".env"):
        (casa / nome).write_text("DB_PASSWORD=abc\nWP_ADMIN_USER=admin\n"
                                 "DOMAIN_NAME=segredo\n")
    if como == "indice":
        _mete_no_indice(raiz, b"../casa/x.env")
    elif como == "absoluto":
        _mete_no_indice(raiz, str(casa / "x.env").encode())
    elif como == "ligacao":
        (raiz / "x.env").symlink_to(casa / "x.env")
    elif como == "pasta que e ligacao":
        git(raiz, "rm", "-q", "--cached", "a.c")
        _mete_no_indice(raiz, b"a/x.env")
        (raiz / "a").symlink_to(casa)
        (raiz / "secrets").symlink_to(casa)
    else:
        (raiz / "srcs").mkdir()
        (raiz / "srcs" / ".env").symlink_to(casa / ".env")
    if como in ("indice", "absoluto", "pasta que e ligacao"):
        nomes = git(raiz, "ls-files", "-z").split("\0")
        assert any(n.endswith("x.env") for n in nomes), "o isco nao entrou"
    if como in ("indice", "absoluto"):
        #: Not even the name comes out.
        assert not any("x.env" in n for n in repositorio.lista(raiz))
    assert _credenciais(raiz, tmp_path) == []


def _credenciais(raiz: Path, tmp_path: Path) -> list:
    report = Report(target="inception")
    copia = tmp_path / "copia"
    copia.mkdir()
    ctx = composeprojeto.Ctx(None, raiz, copia, report)
    composeprojeto.fase_credenciais(ctx)
    composeprojeto.fase_admin(ctx)
    return [a for a in report.findings
            if a.severity is Severity.FAIL or "segredo" in a.title]


def test_uma_ligacao_para_dentro_continua_a_valer(tmp_path, caixa):
    raiz = _projeto(tmp_path / "p")
    (raiz / "conf").write_text("DB_PASSWORD=abc\n")
    (raiz / "x.env").symlink_to("conf")
    [achado] = _credenciais(raiz, tmp_path)
    assert "x.env" in achado.evidence


def test_um_nome_que_nao_e_utf8(tmp_path, caixa):
    raiz = _projeto(tmp_path / "p")
    for nome in (b"caf\xe9.log", b"caf\xe9.env"):
        (raiz / os.fsdecode(nome)).write_text("DB_PASSWORD=abc\n")
    with sandbox.Sandbox(raiz) as copia:
        assert not (copia / os.fsdecode(b"caf\xe9.log")).exists()
    [achado] = _credenciais(raiz, tmp_path)
    achado.evidence.encode()


def test_um_indice_esparso_da_os_nomes_todos(tmp_path, caixa):
    raiz = _projeto(tmp_path / "p")
    git(raiz, "sparse-checkout", "init", "--cone", "--sparse-index")
    assert b"sdir" in (raiz / ".git" / "index").read_bytes()
    rastreados = project.tracked_files(raiz)
    assert {p.as_posix() for p in rastreados} == NORMAL["rastreados"]


def test_sem_commits_e_sem_nada_no_indice(tmp_path, caixa):
    raiz = _projeto(tmp_path / "p", commit=False)
    assert _pergunta_tudo(raiz, tmp_path / "copia") == {
        **NORMAL, "rastreados": None,
        "fontes": NORMAL["fontes"] | {"fora/x.c"}}


def test_o_que_a_pessoa_ignora_sempre_continua_a_contar(tmp_path, caixa,
                                                        monkeypatch):
    casa = tmp_path / "casa"
    casa.mkdir()
    (casa / ".gitconfig").write_text("[core]\n\texcludesFile = ~/meus\n")
    (casa / "meus").write_text("*.swp\n")
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    raiz = _projeto(tmp_path / "p")
    (raiz / "a.swp").write_text("")
    assert _pergunta_tudo(raiz, tmp_path / "c1") == NORMAL
    (casa / ".gitconfig").unlink()
    (casa / ".config" / "git").mkdir(parents=True)
    (casa / ".config" / "git" / "ignore").write_text("*.swp\n")
    assert _pergunta_tudo(raiz, tmp_path / "c2") == NORMAL


def test_perguntar_nao_escreve_no_repositorio(tmp_path, caixa):
    raiz = _projeto(tmp_path / "p")
    os.utime(raiz / "a.c", (1, 1))

    def estado():
        return {p: (p.lstat().st_mtime_ns, p.lstat().st_size)
                for p in raiz.rglob("*")}
    antes = estado()
    _pergunta_tudo(raiz, tmp_path / "copia")
    assert estado() == antes


def test_so_um_sitio_chama_o_git():
    """Through `runner.run` as well, which the search for `subprocess` in
    `test_codexion_inception.py` does not see."""
    onde = {f.name for f in (RAIZ / "src" / "ft42").rglob("*.py")
            for no in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
            if isinstance(no, (ast.List, ast.Tuple)) and no.elts
            and isinstance(no.elts[0], ast.Constant)
            and no.elts[0].value == "git"}
    assert onde <= {"repositorio.py"}


@pytest.mark.skipif(not jail.available().is_real, reason="sem bwrap")
def test_com_bwrap_o_git_corre_na_caixa(tmp_path, monkeypatch):
    raiz = _projeto(tmp_path / "p")
    vistos = []
    corre = repositorio.runner.run

    def espia(argv, **opcoes):
        vistos.append((argv, opcoes))
        return corre(argv, **opcoes)
    monkeypatch.setattr(repositorio.runner, "run", espia)
    assert repositorio.lista(raiz)
    [(_, opcoes)] = [v for v in vistos if "ls-files" in v[0]]
    assert opcoes["so_leitura"][0] == raiz
    assert not opcoes["jaula"].is_relative_to(raiz)
