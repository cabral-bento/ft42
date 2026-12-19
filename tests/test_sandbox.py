"""Tests for the sandbox."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.sandbox import Sandbox, tracked_sources  # noqa: E402


def _git_project(root: Path) -> Path:
    """Minimal project with git and .gitignore, like a real 42 project."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "ft_strlen.c").write_text("int ft_strlen(char *s){(void)s;return 0;}\n")
    (root / "libft.h").write_text("int ft_strlen(char *s);\n")
    (root / "Makefile").write_text("all:\n\t@true\n")
    (root / ".gitignore").write_text("*.o\n*.a\nsegredo/\n")

    # Artefacts that should not travel to the sandbox.
    (root / "ft_strlen.o").write_bytes(b"\x7fELF obsoleto")
    (root / "libft.a").write_bytes(b"!<arch> obsoleto")
    (root / "segredo").mkdir()
    (root / "segredo" / "notas.txt").write_text("nao copiar")

    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"],
        cwd=root,
        check=True,
    )
    return root


def test_nao_escreve_no_original(tmp_path):
    project = _git_project(tmp_path / "libft")
    before = sorted(p.name for p in project.iterdir())

    with Sandbox(project) as copy:
        (copy / "lixo_do_teste").write_text("x")
        (copy / "ft_strlen.c").write_text("sabotado")

    assert sorted(p.name for p in project.iterdir()) == before
    assert "int ft_strlen" in (project / "ft_strlen.c").read_text()


def test_copia_as_fontes(tmp_path):
    project = _git_project(tmp_path / "libft")
    with Sandbox(project) as copy:
        assert (copy / "ft_strlen.c").exists()
        assert (copy / "libft.h").exists()
        assert (copy / "Makefile").exists()


def test_deixa_de_fora_o_que_o_gitignore_ignora(tmp_path):
    """A `libft.a` forgotten in the folder cannot make the test pass."""
    project = _git_project(tmp_path / "libft")
    with Sandbox(project) as copy:
        assert not (copy / "ft_strlen.o").exists()
        assert not (copy / "libft.a").exists()
        assert not (copy / "segredo").exists()


def test_nunca_copia_o_git(tmp_path):
    project = _git_project(tmp_path / "libft")
    with Sandbox(project) as copy:
        assert not (copy / ".git").exists()


def test_limpa_se_sozinha(tmp_path):
    project = _git_project(tmp_path / "libft")
    box = Sandbox(project)
    copy = box.create()
    assert copy.exists()
    box.destroy()
    assert not copy.exists()


def test_limpa_mesmo_com_excecao(tmp_path):
    project = _git_project(tmp_path / "libft")
    captured: list[Path] = []
    try:
        with Sandbox(project) as copy:
            captured.append(copy)
            raise RuntimeError("falha a meio")
    except RuntimeError:
        pass
    assert captured and not captured[0].exists()


def test_funciona_sem_repositorio_git(tmp_path):
    plain = tmp_path / "sem_git"
    plain.mkdir()
    (plain / "main.c").write_text("int main(void){return 0;}\n")
    (plain / "main.o").write_bytes(b"obsoleto")

    with Sandbox(plain) as copy:
        assert (copy / "main.c").exists()
        # Without git there is no .gitignore to consult, but artefacts are dropped by suffix.
        assert not (copy / "main.o").exists()


def test_duas_sandboxes_sao_independentes(tmp_path):
    """Needed to run tests in parallel."""
    project = _git_project(tmp_path / "libft")
    with Sandbox(project) as a, Sandbox(project) as b:
        assert a != b
        (a / "marca").write_text("a")
        assert not (b / "marca").exists()


def test_tracked_sources_ignora_artefactos(tmp_path):
    project = _git_project(tmp_path / "libft")
    sources = tracked_sources(project)
    names = {p.name for p in sources}
    assert names == {"ft_strlen.c", "libft.h"}
