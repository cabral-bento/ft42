"""An assistant never signs a commit, and no person is taken for one."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tools"))

import autoria  # noqa: E402

PESSOA = "Ana Silva <ana@example.com>"


@pytest.mark.parametrize("pessoa, mensagem", [
    (PESSOA, "Fix\n\nCo-Authored-By: Claude <noreply@anthropic.com>"),
    (PESSOA, "Fix\n\nCo-authored-by: Cursor <cursoragent@cursor.com>"),
    (PESSOA, "Fix\n\nCo-authored-by: Copilot <1+Copilot@users.noreply.github.com>"),
    (PESSOA, "Fix\n\n\U0001f916 Generated with [Claude Code](https://claude.com)"),
    ("Claude <noreply@anthropic.com>", "Fix"),
    ("copilot-swe-agent[bot] <1+Copilot@users.noreply.github.com>", "Fix"),
])
def test_um_assistente_nao_assina(pessoa, mensagem):
    assert autoria.creditos([pessoa], mensagem)


@pytest.mark.parametrize("pessoa, mensagem", [
    (PESSOA, "Fix\n\nCo-authored-by: Rui Costa <rui@example.com>"),
    ("Claude Martin <claude.martin@example.com>",
     "Fix\n\nCo-authored-by: Claude Martin <claude.martin@example.com>"),
    (PESSOA, "Say in AGENTS.md how to work with Claude, Copilot or Cursor"),
    (PESSOA, "The cursor is hidden while the screen is drawn"),
    ("Ana <1+ana@users.noreply.github.com>", "Fix"),
])
def test_uma_pessoa_nunca_e_acusada(pessoa, mensagem):
    assert autoria.creditos([pessoa], mensagem) == []


def test_le_os_commits_do_git(tmp_path):
    def git(*args):
        subprocess.run(["git", "-c", "user.name=Ana", "-c", "user.email=a@b.c",
                        "-c", "commit.gpgsign=false", *args],
                       cwd=tmp_path, check=True, capture_output=True)

    def corre(intervalo):
        return subprocess.run(
            [sys.executable, str(RAIZ / "tools/autoria.py"), intervalo],
            cwd=tmp_path, capture_output=True, text=True)

    git("init", "-q")
    for mensagem in ("one", "two", "three\n\nCo-Authored-By: Claude <noreply@anthropic.com>"):
        git("commit", "-q", "--allow-empty", "-m", mensagem)
    assert corre("HEAD~2..HEAD~1").returncode == 0
    mau = corre("HEAD~2..HEAD")
    assert mau.returncode == 1 and mau.stdout.count("anthropic") == 1
    assert corre("nada..HEAD").returncode == 2
