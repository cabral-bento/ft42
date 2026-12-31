"""What git says about a folder that may be someone else's.

A repository is not only data. Its `.git/config` names programs that git runs by
itself: `core.fsmonitor` on a mere `git ls-files`, the filters and `textconv`
through the attributes, the hooks. Testing a classmate's folder was running
whatever they had written there, outside the box. The list of those names grows
with every version of git, so nothing here relies on knowing them:

- git never opens the folder's own `.git`. It gets a new one, empty, with **our**
  configuration, and only two files of theirs, which are data: the `index` (what
  is tracked) and `info/exclude`. A sparse index also needs their `objects`, for
  the names it left out. No configuration of theirs, no program;
- only `ls-files` is asked for. It reads names and `.gitignore`, never contents;
- with `bwrap` it runs in the box as well, with the folder read-only and no
  network.

When there is no repository, or it cannot be read this way, the answer is `None`
and whoever asked does what it does for a folder without git.

What the person who runs ft42 has in **their** `core.excludesFile` still counts,
as in any `git status`. One written in the configuration of the repository does
not: it is configuration.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path

from . import jail, runner

#: The most that is read of an `index` or of a list of exclusions. A thousand
#: files take about 100 KB of index.
_TETO = 64 * 1024 ** 2
_PRAZO = 30


def _le(caminho: Path) -> bytes | None:
    """A regular file, read whole. Not a link, a FIFO or a device: they are the
    ones that lead elsewhere or never end."""
    try:
        fd = os.open(caminho, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except OSError:
        return None
    with open(fd, "rb") as ficheiro:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > _TETO:
            return None
        return ficheiro.read(_TETO)


def _repositorio(git: Path) -> tuple[Path, Path] | None:
    """The folder with the index and the one with the rest, if `git` is a
    repository. They are two in a worktree, where `commondir` says the other."""
    comum = git
    dito = _le(git / "commondir")
    if dito is not None:
        comum = Path(os.path.realpath(git / os.fsdecode(dito).strip()))
    if os.path.lexists(git / "HEAD") and (comum / "objects").is_dir() \
            and (comum / "refs").is_dir():
        return git, comum
    return None


def _apontado(ficheiro: Path) -> tuple[Path, Path] | None:
    """The repository a `.git` that is a file leads to: a worktree, a submodule
    or `--separate-git-dir`. A false one only shows names, and `lista` keeps
    those that are inside the folder."""
    texto = os.fsdecode(_le(Path(os.path.realpath(ficheiro))) or b"")
    if not texto.startswith("gitdir: "):
        return None
    #: `realpath`, because `resolve` breaks on a loop of links before 3.13.
    return _repositorio(Path(os.path.realpath(
        ficheiro.parent / texto[len("gitdir: "):].rstrip("\r\n"))))


def _procura(pasta: Path) -> tuple[Path, Path, Path] | None:
    """The repository `pasta` is in: its root, the folder of its index and the
    one of the rest. Like git, it stops where the disk changes."""
    try:
        disco = pasta.stat().st_dev
        for raiz in (pasta, *pasta.parents):
            if raiz.stat().st_dev != disco:
                return None
            git = raiz / ".git"
            achado = _apontado(git) if git.is_file() else _repositorio(
                Path(os.path.realpath(git)))
            if achado:
                return raiz, *achado
            if git.is_file():
                return None
    except (OSError, ValueError):       # a null character in a path
        pass
    return None


def _ambiente() -> dict[str, str]:
    """The environment without what git reads from it, save for where the
    person's own configuration is."""
    ficam = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM")
    return {k: v for k, v in os.environ.items()
            if not k.startswith("GIT_") or k in ficam}


def _ignorados_da_pessoa(programa: str, git: Path) -> bytes:
    """What the person who runs ft42 always ignores."""
    ambiente = _ambiente()
    dito = runner.run(
        [programa, f"--git-dir={git}", "config", "--path", "--get",
         "core.excludesFile"], cwd=git, timeout=_PRAZO, env=ambiente,
        limpo=True)
    if dito.ok:
        onde = dito.stdout.rstrip("\n")
    else:
        casa = ambiente.get("XDG_CONFIG_HOME") or os.path.join(
            ambiente.get("HOME", ""), ".config")
        onde = os.path.join(casa, "git", "ignore")
    #: It is theirs, and dotfiles are often links.
    return (_le(Path(os.path.realpath(onde))) or b"") if onde else b""


def _formato(indice: bytes) -> str:
    """The hash an index ends in, which says the one the repository uses."""
    if hashlib.sha256(indice[:-32]).digest() == indice[-32:]:
        return "sha256"
    return "sha1"


def _faz_git(git: Path, programa: str, indices: Path | None,
             exclui: Path | None) -> None:
    """The `.git` that git will see, in the new folder `git`."""
    for parte in ("objects", "refs", "info"):
        (git / parte).mkdir()
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    config = "[core]\n\trepositoryformatversion = 0\n\tbare = false\n"
    (git / "config").write_text(config)
    if exclui is not None:
        (git / "info" / "exclude").write_bytes(
            _le(exclui / "info" / "exclude") or b"")
    if indices is not None:
        indice = _le(indices / "index")
        if indice is not None:
            (git / "index").write_bytes(indice)
            if _formato(indice) == "sha256":
                config = config.replace("version = 0", "version = 1") \
                    + "[extensions]\n\tobjectFormat = sha256\n"
            if b"sdir" in indice and exclui is not None:
                #: `index.sparse`: the names left out are in the trees.
                (git / "objects" / "info").mkdir()
                (git / "objects" / "info" / "alternates").write_bytes(
                    os.fsencode(exclui / "objects") + b"\n")
            #: `core.splitIndex`: the rest is in a file this one names.
            for parte in indices.glob("sharedindex.*"):
                if re.fullmatch(r"\.(?:[0-9a-f]{40}|[0-9a-f]{64})", parte.suffix) \
                        and bytes.fromhex(parte.suffix[1:]) in indice:
                    (git / parte.name).write_bytes(_le(parte) or b"")
                    break
    (git / "da-pessoa").write_bytes(_ignorados_da_pessoa(programa, git))
    config += f'[core]\n\texcludesFile = "{git / "da-pessoa"}"\n'
    if sys.platform == "darwin":        # what `git init` writes there
        config += "\tignoreCase = true\n\tprecomposeUnicode = true\n"
    (git / "config").write_text(config)


def _nome(linha: str) -> str:
    """A name as `ls-files` writes it without `-z`: between quotes, in ASCII,
    when it has anything else. That way one that is not UTF-8 comes whole."""
    if not linha.startswith('"'):
        return linha
    letras = {b"a": b"\a", b"b": b"\b", b"t": b"\t", b"n": b"\n", b"v": b"\v",
              b"f": b"\f", b"r": b"\r"}
    return os.fsdecode(re.sub(
        rb"\\([0-7]{3}|.)",
        lambda m: bytes([int(m[1], 8)]) if len(m[1]) == 3
        else letras.get(m[1], m[1]), linha[1:-1].encode()))


def _cabe(nome: str) -> bool:
    """Whether a name stays in the folder. Git writes no other, but the index
    is a file, and `../../x.env` can be put there by hand."""
    partes = Path(nome).parts
    return bool(partes) and ".." not in partes and not nome.startswith("/")


def dentro(pasta: Path, nome: str | Path) -> Path | None:
    """`pasta / nome`, to be opened, or `None` when a link on the way leads out
    of the folder: to a file of whoever runs ft42."""
    caminho = Path(pasta) / nome
    if Path(os.path.realpath(caminho)).is_relative_to(os.path.realpath(pasta)):
        return caminho
    return None


def mostravel(nome: str) -> str:
    """A name that can be printed, even when it is not UTF-8."""
    return nome.encode("utf-8", "replace").decode()


def lista(pasta: Path, *opcoes: str, da_raiz: bool = False,
          sem_repositorio: bool = False) -> list[str] | None:
    """`git ls-files` with `opcoes`, on a folder nobody vouches for.

    The names come relative to `pasta`, or to the root of the repository with
    `da_raiz`, which lists all of it. `sem_repositorio` takes the folder as a
    repository just made, whatever is in it or around it.
    """
    pasta = Path(pasta).resolve()
    programa = shutil.which("git")
    if programa is None:
        return None
    if sem_repositorio:
        raiz, indices, exclui = pasta, None, None
    else:
        achado = _procura(pasta)
        if achado is None:
            return None
        raiz, indices, exclui = achado
    try:
        with tempfile.TemporaryDirectory(prefix="ft42-git-") as nova:
            git = Path(nova).resolve()
            _faz_git(git, programa, indices, exclui)
            pedido = ["-c", "core.quotePath=true", f"--git-dir={git}",
                      f"--work-tree={raiz}", "-C",
                      str(raiz if da_raiz else pasta), "ls-files", *opcoes]
            #: Nobody's configuration but the one just written.
            ambiente = {"HOME": str(git), "XDG_CONFIG_HOME": str(git),
                        "GIT_CONFIG_NOSYSTEM": "1",
                        "GIT_CONFIG_GLOBAL": os.devnull, "LC_ALL": "C"}
            if jail.available().is_real and jail.chega_a("git"):
                saida = runner.run(["git", *pedido], timeout=_PRAZO,
                                   env=ambiente, jaula=git, so_leitura=(
                                       raiz, *([exclui / "objects"]
                                               if exclui else [])))
            else:
                saida = runner.run([programa, *pedido], cwd=git,
                                   timeout=_PRAZO, env=ambiente, limpo=True)
    except (OSError, runner.SemResultado):
        return None
    if not saida.ok:
        return None
    return [nome for nome in map(_nome, saida.stdout.split("\n"))
            if _cabe(nome)]


def ignorados(pasta: Path) -> set[Path]:
    """What git ignores, relative to the root of the repository: the files, and
    the folders that a rule names. Empty without a repository.

    `ls-files` also gives a folder where every file is ignored one by one. The
    folder itself is not: it stays, empty, as `git status --ignored=matching`
    says it.
    """
    nomes = lista(pasta, "--others", "--ignored", "--exclude-standard",
                  "--directory", da_raiz=True) or []
    com_nomes_dentro = {
        f"{cima}/" for nome in nomes
        for cima in map(str, Path(nome).parents)}
    return {Path(nome) for nome in nomes if nome not in com_nomes_dentro}
