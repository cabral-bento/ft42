"""An isolated copy of the project under test.

Two rules:

1. **Never write to the original directory.** It is what lets you test
   classmates' projects (the `Adm/` folder has three people's Libft for review)
   and run two tests in parallel. The examshell compiled inside the git tree
   itself and left `out1`/`out2` behind, which was the cause of the false PASS.

2. **Respect the `.gitignore`.** An idea borrowed from francinette, and it is
   better than copying everything: you test what would really be handed in. A
   `.o` or a `libft.a` left in the folder cannot make the test pass.
"""

from __future__ import annotations

from .idioma import L

import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
from types import TracebackType

# Never copied, even if git does not ignore them.
_ALWAYS_SKIP = {
    ".git", ".svn", "__pycache__", ".venv", "venv", "node_modules",
    ".DS_Store", ".mypy_cache", ".pytest_cache",
}

# Build artefacts: they do not belong in a submission and can skew a test.
_ARTEFACT_SUFFIXES = {".o", ".a", ".so", ".out", ".gcda", ".gcno", ".pyc"}


#: The most a copy may hold. `/tmp` is often memory, and a file with a hole
#: (`truncate -s 1G`) is written whole in the copy. No 42 project comes near it:
#: maps, images and sounds go up to some tens of MB. Past it the biggest files
#: stay out, one by one, so the sources are never the ones missing.
TETO_COPIA = 512 * 1024 ** 2


class Sandbox:
    """An isolated, disposable copy of a project directory.

    Used with `with`, so cleanup is guaranteed even on an exception or Ctrl-C.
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
        """Paths left out, relative to the source. Useful for explaining."""
        self.grandes: list[Path] = []
        """Those left out because the copy went over `TETO_COPIA`."""
        self.especiais: list[Path] = []
        """Those that are not files: a FIFO, a socket, a device."""

    # -- lifecycle ---------------------------------------------------------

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
                #: A symlink pointing OUTSIDE the tree is a door to the
                #: evaluator's files: the copy preserved it (copytree with
                #: symlinks=True) and the phases that run outside the jail
                #: (norm, prototypes, reading) followed it to the evaluator's
                #: `/home`. It is left out. Internal symlinks stay.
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

        fora = self._escolhe(ignore)
        shutil.copytree(
            self.source, destination, symlinks=True,
            #: A folder made meanwhile was not measured, and is copied empty.
            ignore=lambda pasta, nomes: fora.get(pasta, set(nomes)))
        return destination

    def _escolhe(self, ignore) -> dict[str, set[str]]:
        """What is not copied from each folder, decided before copying."""
        fora: dict[str, set[str]] = {}
        medidos: list[tuple[int, str, str]] = []
        for pasta, pastas, ficheiros in os.walk(self.source):
            saem = fora[pasta] = ignore(pasta, [*pastas, *ficheiros])
            pastas[:] = [p for p in pastas if p not in saem]
            for nome in ficheiros:
                if nome in saem:
                    continue
                try:
                    info = os.lstat(os.path.join(pasta, nome))
                except OSError:
                    continue
                if stat.S_ISREG(info.st_mode):
                    medidos.append((info.st_size, pasta, nome))
                elif not stat.S_ISLNK(info.st_mode):
                    saem.add(nome)
                    self.especiais.append(self._relativo(pasta, nome))
        total = sum(tamanho for tamanho, _, _ in medidos)
        for tamanho, pasta, nome in sorted(medidos, reverse=True):
            if total <= TETO_COPIA:
                break
            total -= tamanho
            fora[pasta].add(nome)
            self.grandes.append(self._relativo(pasta, nome))
        self.skipped += [*self.especiais, *self.grandes]
        return fora

    def _relativo(self, pasta: str, nome: str) -> Path:
        return (Path(pasta) / nome).relative_to(self.source)

    def explica(self, report) -> None:
        """Tells the person which of their files the evaluation did not see."""
        for ficheiros, porque in (
            (self.grandes, L(
                f"o projeto passa os {TETO_COPIA // 2**20} MB que o ft42 "
                "copia, e os maiores ficheiros ficaram de fora",
                f"the project is over the {TETO_COPIA // 2**20} MB that ft42 "
                "copies, and the biggest files stayed out",
                f"le projet dépasse les {TETO_COPIA // 2**20} Mo que ft42 "
                "copie, et les plus gros fichiers sont restés dehors")),
            (self.especiais, L(
                "não são ficheiros normais (FIFO, socket ou dispositivo)",
                "they are not regular files (FIFO, socket or device)",
                "ce ne sont pas des fichiers normaux (FIFO, socket ou "
                "périphérique)")),
        ):
            if ficheiros:
                nomes = ", ".join(str(f) for f in ficheiros[:5])
                resto = len(ficheiros) - 5
                report.leave_out(
                    "", nomes + (f" (+{resto})" if resto > 0 else ""), porque)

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

    # -- detection of what git ignores -------------------------------------

    def _ignored_paths(self) -> set[Path]:
        """Paths git ignores, relative to the source root.

        Uses `git status --ignored` instead of reimplementing the `.gitignore`:
        git's rules have precedences and negations not worth duplicating.
        If there is no repository, returns an empty set silently.
        """
        try:
            result = subprocess.run(
                [
                    "git", "--no-optional-locks", "-C", str(self.source),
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
    """Source files git knows, sorted.

    It is the list the moulinette would see. Outside a repository, falls back
    to a glob.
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
