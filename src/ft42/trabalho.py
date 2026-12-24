"""Where the answers are, and how they change place without losing one.

`onde()` is the only function that decides it. The first line that applies:

1. `--dir`;
2. `FT42_WORK`;
3. the folder noted down in `~/.ft42/work`. It belongs to the person and not to
   the copy of ft42: two clones see the same answers and the same exam;
4. with none noted down: `work/` in the clone, if it has answers already;
   `~/ft42-rendu`, if it is there; `work/` in the clone; `~/ft42-rendu`.

A clone only counts inside the person's home and if it is theirs to write in.
`work/` has a `.git` of its own, and that is what makes `git clean -fdx` in the
clone leave it alone.

Changing folder is a copy (`muda`): the old one is never deleted, and stays the
one in use until every file of it was read in the new one and is the same.
"""

from __future__ import annotations

import errno
import fcntl
import hashlib
import itertools
import json
import os
import shutil
import stat
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path

from .core.gravar import grava, le
from .core.idioma import L
from .core.progress import PASTA as _FT42

#: Where the choice is noted down.
CONFIG = _FT42 / "work"

#: How many times the copy starts over because files change under it.
VOLTAS = 5


class ExameADecorrer(Exception):
    """With an exam running, on either side, the folder does not change."""

    def __init__(self, pasta: Path) -> None:
        super().__init__(str(pasta))
        self.pasta = pasta


class JaAMudar(Exception):
    """Another ft42 is moving the answers right now."""


@dataclass(frozen=True, slots=True)
class Onde:
    pasta: Path
    manda: str
    """Who says so: `dir`, `env`, `saved`, or `rule` when nobody did yet."""

    @property
    def falta(self) -> bool:
        """It was noted down and is gone, or its disk is not there. Starting
        another one silently would look like losing everything."""
        return self.manda == "saved" and not os.path.isdir(self.pasta)


# ---------------------------------------------------------------------------
#  Which one
# ---------------------------------------------------------------------------


def onde(dada: Path | None = None) -> Onde:
    """The folder of the answers. It only reads: nothing is created here."""
    if dada is not None:
        return Onde(_inteira(dada), "dir")
    if os.environ.get("FT42_WORK"):
        return Onde(_inteira(Path(os.environ["FT42_WORK"])), "env")
    guardada = _notas().get("dir")
    if isinstance(guardada, str) and os.path.isabs(guardada):
        return Onde(Path(guardada), "saved")
    return Onde(_pela_regra(), "rule")


def _inteira(pasta: Path) -> Path:
    #: Absolute: `--dir treino` was shown as it came, and in another terminal
    #: that is another folder.
    return pasta.expanduser().absolute()


def usual() -> Path:
    """The one used when the command does not say another."""
    return onde().pasta


def da_home() -> Path:
    return Path.home() / "ft42-rendu"


def _raiz() -> Path:
    return Path(__file__).resolve().parents[2]


def do_clone() -> Path | None:
    """`work/` in this clone; `None` if there is no clone, or it does not count.

    Outside the home it may be of the whole school, or of another person; and
    with `HOME` changed, to try something out, the real answers stay out of it.
    """
    raiz, casa = _raiz(), Path.home()
    try:
        #: By the name the person knows: at school the home is often a link.
        dentro = casa / raiz.relative_to(casa.resolve())
        if (raiz / ".git").exists() and os.access(raiz, os.W_OK | os.X_OK) \
                and raiz.stat().st_uid == os.geteuid():
            return dentro / "work"
    except (OSError, ValueError, RuntimeError):
        pass
    return None


def _mesma(uma: Path, outra: Path) -> bool:
    """`../work` and a link are the same folder with another name."""
    return uma == outra or uma.resolve() == outra.resolve()


def tem_respostas(pasta: Path) -> bool:
    return any(os.path.lexists(pasta / nome) for nome in
               ("rendu", "subject", ".sessao.json", ".exame.json"))


def _exame_a_decorrer(pasta: Path) -> bool:
    from .prova import Prova

    prova = Prova.le(pasta)
    return prova is not None and prova.a_decorrer and not prova.expirou


def _pela_regra() -> Path:
    clone, casa = do_clone(), da_home()
    #: Whoever cloned ft42 to `~/ft42-rendu` has ft42 there, not answers.
    #: `lexists`: a link to a disk that is off is still where they are.
    antiga = os.path.lexists(casa) and not (clone and casa == clone.parent)
    if clone and tem_respostas(clone) \
            and not (antiga and _exame_a_decorrer(casa)):
        return clone
    return casa if antiga or clone is None else clone


# ---------------------------------------------------------------------------
#  What is noted down
# ---------------------------------------------------------------------------


def _notas() -> dict:
    try:
        dados = json.loads(le(CONFIG))
    except (OSError, ValueError, RecursionError):
        return {}
    return dados if isinstance(dados, dict) else {}


def _guarda(pasta: Path, perguntado: bool | None = None) -> None:
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    grava(CONFIG, json.dumps({
        "dir": str(pasta),
        "asked": bool(_notas().get("asked")) if perguntado is None
        else perguntado,
    }) + "\n")


def cria(pasta: Path) -> None:
    """Creates the folder, right before the first thing goes into it.

    And notes it down if nobody had: from here on, another clone uses this one
    too. A folder that was noted down and is gone is not created again.
    """
    agora = onde()
    e_a_usual = _mesma(pasta, agora.pasta)
    if e_a_usual and agora.falta:
        raise FileNotFoundError(errno.ENOENT, L(
            "a pasta das tuas respostas não está lá; abre o `ft42` e escolhe "
            "em Definições",
            "the folder of your answers is not there; open `ft42` and choose "
            "in Settings",
            "le dossier de tes réponses n'est pas là ; ouvre `ft42` et choisis "
            "dans Réglages"), str(pasta))
    pasta.mkdir(parents=True, exist_ok=True)
    _protege(pasta)
    if e_a_usual and agora.manda == "rule":
        #: With no place to note it down, the rule gives the same every time.
        with suppress(OSError):
            _guarda(agora.pasta)


#: The files of that `.git`.
_GIT = {"config": "[core]\n\trepositoryformatversion = 0\n\tbare = false\n",
        "HEAD": "ref: refs/heads/main\n"}


def _git_nosso(git: Path) -> bool:
    """Whether it is still just what `_protege` put there. Any other one is
    the person's, also without a single commit."""
    if git.is_symlink() or not git.is_dir():
        return False
    ficheiros = {str(Path(raiz, n).relative_to(git))
                 for raiz, _, nomes in os.walk(git) for n in nomes}
    try:
        return ficheiros == set(_GIT) and all(
            le(git / nome) == texto.encode() for nome, texto in _GIT.items())
    except OSError:
        return False


def _protege(pasta: Path) -> None:
    """The `.git` of `work/`, the least that git takes for a repository.

    By hand, because `git init` reads the person's hooks and templates. By
    where the folder really is, and in any clone: `--dir ../work` is it too,
    and so is a folder inside it.
    """
    inteira = pasta.resolve()
    pasta = next((p for p in (inteira, *inteira.parents)
                  if p.name == "work" and (p.parent / ".git").exists()
                  and (p.parent / "src" / "ft42").is_dir()), None)
    if pasta is None or os.path.lexists(pasta / ".git"):
        return
    nova = pasta / f".git.{os.urandom(4).hex()}"
    try:
        for nome in ("objects", "refs"):
            (nova / nome).mkdir(parents=True)
        for nome, texto in _GIT.items():
            (nova / nome).write_text(texto)
        os.rename(nova, pasta / ".git")
    except OSError:
        shutil.rmtree(nova, ignore_errors=True)
        #: Another ft42 may have just put the same one there.
        if not os.path.lexists(pasta / ".git"):
            raise


# ---------------------------------------------------------------------------
#  Changing it
# ---------------------------------------------------------------------------


def por_perguntar() -> Path | None:
    """Where the answers could go, if it is time to ask. Only once ever.

    Not in the middle of an exam: it asks later. And not without being able to
    note down that it asked, or it would ask every time.
    """
    agora, clone = onde(), do_clone()
    if clone is None or agora.manda not in ("rule", "saved") \
            or agora.pasta != da_home() or _notas().get("asked") \
            or not tem_respostas(agora.pasta) \
            or _exame_a_decorrer(agora.pasta) or _exame_a_decorrer(clone):
        return None
    try:
        _guarda(agora.pasta, perguntado=True)
    except OSError:
        return None
    return clone


def por_dizer() -> tuple[Path, Path] | None:
    """The folder in use and `~/ft42-rendu`, when both have answers and nobody
    said so yet. After a move they do too, and then it is known."""
    agora, clone, casa = onde(), do_clone(), da_home()
    if agora.manda not in ("rule", "saved") or _notas().get("asked") \
            or clone and casa == clone.parent or _mesma(agora.pasta, casa) \
            or not (tem_respostas(agora.pasta) and tem_respostas(casa)):
        return None
    #: Said again if it cannot be noted down: better twice than never.
    with suppress(OSError):
        _guarda(agora.pasta, perguntado=True)
    return agora.pasta, casa


def recomeca(pasta: Path) -> None:
    """Goes to `pasta` when the one noted down is gone. Nothing to copy."""
    pasta.mkdir(parents=True, exist_ok=True)
    _protege(pasta)
    _guarda(pasta)


def outra() -> Path:
    """Where to go when the one noted down is gone."""
    return _pela_regra()


@dataclass(slots=True)
class Copia:
    """What a change of folder did."""

    ficheiros: int = 0
    ao_lado: list[Path] = field(default_factory=list)
    """The ones of the new folder that were different: the one in use took
    their place, and they are here, with another name."""
    saltados: list[Path] = field(default_factory=list)
    """Neither files, nor links, nor folders: a FIFO, a socket."""


@contextmanager
def _trinco() -> Iterator[None]:
    """One move at a time. The lock goes with the process, however it ends."""
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG.with_name("work.lock"), "a") as ficheiro:
        try:
            fcntl.flock(ficheiro, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise JaAMudar from None
        except OSError as erro:
            #: Some network homes have no locks. The copy goes on without it:
            #: on an error it takes nothing from a folder that is in use.
            if erro.errno not in (errno.ENOLCK, errno.EOPNOTSUPP,
                                  errno.ENOSYS):
                raise
        yield


def muda(ctx, destino: Path) -> Copia:
    """Takes the answers to `destino`, and uses that one from now on.

    On an error (`OSError`, `ExameADecorrer`, `JaAMudar`, or Ctrl-C) the folder
    in use is the same as before, with everything in it.
    """
    with _trinco():
        return _muda(ctx, destino)


def _muda(ctx, destino: Path) -> Copia:
    from . import rendu

    agora = onde()
    origem = agora.pasta
    if agora.manda not in ("rule", "saved"):
        raise ValueError(f"the folder is decided by {agora.manda}")
    if not os.path.isdir(origem):
        recomeca(destino)
        return Copia()
    if _exame_a_decorrer(origem):
        raise ExameADecorrer(origem)
    if os.path.exists(destino) and os.path.samefile(origem, destino):
        _guarda(destino)
        return Copia()
    de, para = origem.resolve(), destino.resolve()
    if de in para.parents or para in de.parents:
        raise OSError(errno.EINVAL, L(
            "uma pasta está dentro da outra", "one folder is inside the other",
            "un dossier est dans l'autre"), str(destino))
    #: Its `.exame.json` would be put aside, and the exam would stop counting.
    if _exame_a_decorrer(destino):
        raise ExameADecorrer(destino)
    #: Before the first file: cut in the middle, `work/` would have half of the
    #: answers, and the rule would choose it.
    _guarda(origem)
    visto, aberto = rendu.em_subject(origem), rendu.aberto_em(origem)
    destino.mkdir(parents=True, exist_ok=True)
    if not os.path.lexists(origem / ".git") or _git_nosso(origem / ".git"):
        _protege(destino)
    velha = rendu._afasta(destino)
    if velha is not None:
        rendu._apaga_o_que_e_nosso(velha)
    feito = copia(origem, destino)
    _protege(destino)
    if _exame_a_decorrer(origem):
        raise ExameADecorrer(origem)
    _guarda(destino, perguntado=True)
    #: `subject.txt` says where to write, and it was the old folder.
    if visto is not None and visto[0] in ctx.by_id:
        try:
            rendu.prepara(ctx, destino, ctx.by_id[visto[0]],
                          visto[1].parent.parent.name)
            os.utime(destino / "subject" / rendu.MARCADOR, (aberto, aberto))
        except OSError:
            #: Without the note, opening the exercise writes it again.
            with suppress(OSError):
                (destino / "subject" / rendu.MARCADOR).unlink()
    return feito


def copia(origem: Path, destino: Path) -> Copia:
    """Copies everything, and only returns after a whole turn in which every
    file was there and the same. `origem` is only read.

    An error takes away what was put, so that a disk that filled up does not
    stay full; never what was already there.
    """
    postos: dict[Path, tuple[str, int]] = {}
    novos: list[Path] = []
    ao_lado: list[Path] = []
    if _git_nosso(destino / ".git"):
        #: Ours gives its place to the person's, with nothing to keep.
        for nome in _GIT:
            alvo = destino / ".git" / nome
            postos[alvo] = soma(alvo), alvo.stat().st_ino
    try:
        for _ in range(VOLTAS):
            feito, mudou = Copia(ao_lado=ao_lado), False
            for caminho in _tudo(origem):
                alvo = destino / caminho.relative_to(origem)
                try:
                    info = os.lstat(caminho)
                    if stat.S_ISLNK(info.st_mode):
                        mudou |= _liga(caminho, alvo, origem, destino, feito,
                                       postos, novos)
                    elif stat.S_ISDIR(info.st_mode):
                        mudou |= _pasta(alvo, info, feito, novos)
                    elif stat.S_ISREG(info.st_mode):
                        mudou |= _ficheiro(caminho, alvo, feito, postos, novos)
                    else:
                        feito.saltados.append(caminho)
                        continue
                except FileNotFoundError:
                    if os.path.lexists(caminho):
                        raise
                    mudou = True  # deleted meanwhile, by an editor
                    continue
                feito.ficheiros += not stat.S_ISDIR(info.st_mode)
            if not mudou:
                return feito
        raise OSError(errno.EBUSY, os.strerror(errno.EBUSY), str(origem))
    except BaseException as erro:
        #: Another ft42 may have moved here meanwhile, where a home has no
        #: locks: what was equal it took as its own, and it is in use.
        if onde() != Onde(destino, "saved"):
            _tira(novos, postos)
        if isinstance(erro, OSError) and erro.filename is None:
            erro.filename = str(destino)
        raise


def _tudo(origem: Path) -> Iterator[Path]:
    """Everything in the folder, each folder before what is in it."""
    def grita(erro: OSError) -> None:
        #: `os.walk` skips silently what it cannot open.
        if not isinstance(erro, FileNotFoundError):
            raise erro

    for raiz, pastas, nomes in os.walk(origem, onerror=grita):
        if Path(raiz) == origem and ".git" in pastas \
                and _git_nosso(origem / ".git"):
            pastas.remove(".git")
        for nome in sorted((*pastas, *nomes)):
            yield Path(raiz, nome)


def soma(caminho: Path) -> str:
    """Of a file that `lstat` said is regular; it does not wait on a FIFO."""
    conta = hashlib.sha256()
    with open(os.open(caminho, os.O_RDONLY | os.O_NONBLOCK), "rb") as f:
        while pedaco := f.read(1 << 20):
            conta.update(pedaco)
    return conta.hexdigest()


def _normal(caminho: Path) -> bool:
    return caminho.is_file() and not caminho.is_symlink()


def _ficheiro(de: Path, alvo: Path, feito: Copia,
              postos: dict[Path, tuple[str, int]], novos: list[Path]) -> bool:
    """Whether it had to be put there."""
    havia = os.path.lexists(alvo)
    la = soma(alvo) if _normal(alvo) else ""
    if la and la == soma(de):
        return False
    temporario = alvo.with_name(f".ft42-{os.urandom(6).hex()}")
    try:
        with open(os.open(de, os.O_RDONLY | os.O_NONBLOCK), "rb") as fonte, \
                open(temporario, "xb") as ficheiro:
            shutil.copyfileobj(fonte, ficheiro, 1 << 20)
            ficheiro.flush()
            os.fsync(ficheiro.fileno())
        #: The hours too: «where I was» goes by them.
        with suppress(OSError):
            shutil.copystat(de, temporario)
        nova = soma(temporario), temporario.stat().st_ino
        if havia:
            if la != postos.get(alvo, ("",))[0]:
                feito.ao_lado.append(poe_de_lado(alvo, deixa=True))
            postos[alvo] = nova
            os.replace(temporario, alvo)
            return True
        novos.append(alvo)
        postos[alvo] = nova
        try:
            os.link(temporario, alvo)
        except FileExistsError:
            pass  # put there just now by somebody else: the next turn sees it
        except OSError:
            #: A filesystem without hard links.
            if not os.path.lexists(alvo):
                os.rename(temporario, alvo)
    except OSError as erro:
        if erro.filename in (None, str(temporario)):
            erro.filename, erro.filename2 = str(alvo), None
        raise
    finally:
        with suppress(FileNotFoundError):
            temporario.unlink()
    return True


def _pasta(alvo: Path, info: os.stat_result, feito: Copia,
           novos: list[Path]) -> bool:
    if alvo.is_dir() and not alvo.is_symlink():
        return False
    if os.path.lexists(alvo):
        feito.ao_lado.append(poe_de_lado(alvo))
    alvo.mkdir(mode=stat.S_IMODE(info.st_mode) | 0o700)
    novos.append(alvo)
    return True


def _liga(de: Path, alvo: Path, origem: Path, destino: Path, feito: Copia,
          postos: dict[Path, tuple[str, int]], novos: list[Path]) -> bool:
    """A link stays a link, to the same file as before.

    One that points into the folder points to the same place in the new one.
    """
    aponta = os.readlink(de)
    inteiro = os.path.normpath(os.path.join(de.parent, aponta))
    dentro = Path(inteiro).is_relative_to(origem)
    if dentro and os.path.isabs(aponta):
        aponta = str(destino / Path(inteiro).relative_to(origem))
    elif not dentro and not os.path.isabs(aponta):
        #: Joined and not normalized: `..` after a link is another folder.
        aponta = os.path.join(de.parent, aponta)
    if alvo.is_symlink() and os.readlink(alvo) == aponta:
        return False
    if os.path.lexists(alvo):
        feito.ao_lado.append(poe_de_lado(alvo))
    else:
        novos.append(alvo)
    os.symlink(aponta, alvo)
    postos[alvo] = aponta, os.lstat(alvo).st_ino
    return True


def _tira(novos: list[Path], postos: dict[Path, tuple[str, int]]) -> None:
    """Undoes a copy that stopped: only the very files it created, by their
    number, and still the same. One like them that another put stays."""
    for caminho in reversed(novos):
        with suppress(OSError):
            if caminho.is_dir() and not caminho.is_symlink():
                caminho.rmdir()
                continue
            que = os.readlink(caminho) if caminho.is_symlink() \
                else soma(caminho)
            if (que, os.lstat(caminho).st_ino) == postos.get(caminho):
                caminho.unlink()


#: In a `lista.old/` that is still being filled. Cut in the middle, the rest
#: goes there too, and not to another folder.
A_MEIO = ".ft42-moving"


def mudanca_a_meio(pasta: Path) -> Path | None:
    """The folder a cut `poe_a_pasta_de_lado` was filling, if there is one."""
    for lado in _ao_lado(Path(os.path.realpath(pasta))):
        if not os.path.lexists(lado):
            return None
        if os.path.lexists(lado / A_MEIO):
            return lado
    return None


def _ao_lado(pasta: Path):
    """`lista.old`, `lista.old-2`, and on."""
    yield pasta.with_name(f"{pasta.name}.old")
    for n in itertools.count(2):
        yield pasta.with_name(f"{pasta.name}.old-{n}")


def poe_a_pasta_de_lado(pasta: Path, nosso=lambda _: False) -> Path:
    """Moves everything in `lista/` to `lista.old/`, or to the next free name.

    One entry at a time, and the folder itself stays: there may be a terminal
    in it. Never over anything. After a cut one there may be new files with the
    names of those already moved: they go in with another name, unless `nosso`
    says that they are only what ft42 put there.
    """
    #: Beside the real one: through a link it could be another disk.
    pasta = Path(os.path.realpath(pasta))
    lado = mudanca_a_meio(pasta)
    if lado is None:
        for lado in _ao_lado(pasta):
            with suppress(FileExistsError):
                lado.mkdir()
                break
        (lado / A_MEIO).touch()
    #: Deleted after the cut, there is only the end of it to do.
    pasta.mkdir(exist_ok=True)
    for nome in sorted(os.listdir(pasta)):
        vai, onde = pasta / nome, lado / nome
        if os.path.lexists(onde):
            if nosso(vai):
                continue
            onde = next(p for n in itertools.count(2) if not os.path.lexists(
                p := onde.with_name(f"{onde.stem}-{n}{onde.suffix}")))
        try:
            os.rename(vai, onde)
        except FileNotFoundError:
            #: An editor's own file, gone meanwhile. Not when it is `lado`.
            if os.path.lexists(vai):
                raise
    (lado / A_MEIO).unlink(missing_ok=True)
    return lado


def poe_de_lado(alvo: Path, deixa: bool = False) -> Path:
    """Gives `first_word.c` the name `first_word.old.c`, or the next free one.

    Never over another. With `deixa` the file also keeps the name it had, for
    whoever is about to put another in its place.
    """
    n = 1
    while True:
        numero = "" if n == 1 else f"-{n}"
        lado = alvo.with_name(f"{alvo.stem}.old{numero}{alvo.suffix}")
        n += 1
        if os.path.lexists(lado):
            continue
        if _normal(alvo):
            try:
                os.link(alvo, lado)
            except FileExistsError:
                continue
            except OSError:
                pass  # a filesystem without hard links
            else:
                if not deixa:
                    alvo.unlink()
                return lado
        os.rename(alvo, lado)
        return lado
