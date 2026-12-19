"""Copia isolada do projeto a testar.

Duas regras:

1. **Nunca escrever no diretorio original.** E o que permite testar projetos de
   colegas (a pasta `Adm/` tem Libft de tres pessoas para avaliacao) e correr dois
   testes em paralelo. O examshell compilava dentro da propria arvore git e deixava
   `out1`/`out2` atras, que foi a causa do falso PASS.

2. **Respeitar o `.gitignore`.** Ideia aproveitada da francinette, e e melhor do que
   copiar tudo: testa-se o que realmente seria entregue. Um `.o` ou um `libft.a`
   esquecido na pasta nao pode fazer o teste passar.
"""

from __future__ import annotations

from .idioma import L

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from types import TracebackType

# Nunca copiados, mesmo que o git nao os ignore.
_ALWAYS_SKIP = {
    ".git", ".svn", "__pycache__", ".venv", "venv", "node_modules",
    ".DS_Store", ".mypy_cache", ".pytest_cache",
}

# Artefactos de build: nao pertencem a uma entrega e podem falsear um teste.
_ARTEFACT_SUFFIXES = {".o", ".a", ".so", ".out", ".gcda", ".gcno", ".pyc"}


class Sandbox:
    """Copia isolada e descartavel de um diretorio de projeto.

    Usa-se com `with`, para a limpeza ser garantida mesmo com excecao ou Ctrl-C.
    """

    def __init__(
        self,
        source: Path,
        *,
        respect_gitignore: bool = True,
        drop_artefacts: bool = True,
        prefix: str = "ft42-",
    ) -> None:
        self.source = Path(source).resolve()
        if not self.source.is_dir():
            raise NotADirectoryError(self.source)
        self.respect_gitignore = respect_gitignore
        self.drop_artefacts = drop_artefacts
        self._prefix = prefix
        self._root: Path | None = None
        self.skipped: list[Path] = []
        """Caminhos deixados de fora, relativos a origem. Util para explicar."""

    # -- ciclo de vida -----------------------------------------------------

    @property
    def root(self) -> Path:
        if self._root is None:
            raise RuntimeError(L("a sandbox ainda nao foi criada; usa `with`",
                "the sandbox has not been created yet; use `with`"))
        return self._root

    def create(self) -> Path:
        self._root = Path(tempfile.mkdtemp(prefix=self._prefix))
        destination = self._root / self.source.name
        ignored = self._ignored_paths() if self.respect_gitignore else set()

        def ignore(directory: str, names: list[str]) -> set[str]:
            skip: set[str] = set()
            base = Path(directory)
            for name in names:
                if name in _ALWAYS_SKIP:
                    skip.add(name)
                    continue
                full = base / name
                #: Um symlink que aponta para FORA da árvore é uma porta para
                #: os ficheiros de quem avalia: a cópia preservava-o (copytree
                #: com symlinks=True) e as fases que correm fora da jaula
                #: (norma, protótipos, leitura) seguiam-no até à `/home` do
                #: avaliador. Deixa-se de fora. Os symlinks internos ficam.
                if full.is_symlink():
                    alvo = Path(os.path.realpath(full))
                    if not alvo.is_relative_to(self.source):
                        skip.add(name)
                        self.skipped.append(full.relative_to(self.source))
                        continue
                try:
                    relative = full.resolve().relative_to(self.source)
                except ValueError:
                    continue
                if relative in ignored:
                    skip.add(name)
                    self.skipped.append(relative)
                elif self.drop_artefacts and full.suffix in _ARTEFACT_SUFFIXES:
                    skip.add(name)
                    self.skipped.append(relative)
            return skip

        shutil.copytree(self.source, destination, ignore=ignore, symlinks=True)
        return destination

    def destroy(self) -> None:
        if self._root is not None and self._root.exists():
            shutil.rmtree(self._root, ignore_errors=True)
        self._root = None

    def __enter__(self) -> Path:
        return self.create()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.destroy()

    # -- deteccao do que o git ignora --------------------------------------

    def _ignored_paths(self) -> set[Path]:
        """Caminhos que o git ignora, relativos a raiz da origem.

        Usa `git status --ignored` em vez de reimplementar o `.gitignore`: as
        regras do git tem precedencias e negacoes que nao vale a pena duplicar.
        Se nao houver repositorio, devolve conjunto vazio em silencio.
        """
        try:
            result = subprocess.run(
                [
                    "git", "-C", str(self.source),
                    "status", "--porcelain", "--ignored=matching",
                    "-z", "--untracked-files=all",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            return set()
        if result.returncode != 0:
            return set()

        ignored: set[Path] = set()
        for entry in result.stdout.split("\0"):
            if len(entry) < 4 or not entry.startswith("!! "):
                continue
            ignored.add(Path(entry[3:].rstrip("/")))
        return ignored


def tracked_sources(project: Path, suffixes: tuple[str, ...] = (".c", ".h")) -> list[Path]:
    """Ficheiros fonte que o git conhece, ordenados.

    E a lista que a moulinette veria. Fora de um repositorio, cai para um glob.
    """
    project = Path(project).resolve()
    try:
        result = subprocess.run(
            ["git", "-C", str(project), "ls-files", "-z"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout:
            names = [n for n in result.stdout.split("\0") if n]
            found = [project / n for n in names if Path(n).suffix in suffixes]
            if found:
                return sorted(found)
    except (OSError, subprocess.SubprocessError):
        pass

    return sorted(
        path
        for suffix in suffixes
        for path in project.rglob(f"*{suffix}")
        if not any(part in _ALWAYS_SKIP for part in path.parts)
    )
