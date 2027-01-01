"""The training folder: the answers, `subject/` and `.sessao.json`.

Everything that writes there is here, for the screens and for `ft42 drill`. Which
folder it is says `trabalho.py`; the exam in it is `prova.py`, and grading what is
here is `correcao.py`.
"""

from __future__ import annotations

import errno
import hashlib
import itertools
import json
import os
import shlex
import shutil
import time
from contextlib import suppress
from pathlib import Path

from . import trabalho
from .core import ranks, repositorio
from .core.gravar import grava, le
from .core.idioma import L
from .core.trilhos import TRILHOS, e_para_consertar
from .core.varios import SaiDaPasta, pedidos
from .prova import Prova

#: In `subject/`: which exercise it is, where its answer goes, and what ft42
#: wrote there. The menu and `ft42 drill` share the folder, and this is how
#: `--grade` grades the exercise the person is looking at.
MARCADOR = ".ft42.json"

#: The tracks a session can go through. It only takes what is answered in a
#: file (`sessao._conjunto`): a shell command is typed on the exercise's screen.
DA_SESSAO = tuple(sorted(t.nome for t in TRILHOS))


class Sessao:
    """What is in `.sessao.json`: the training's track, mode and exercise."""

    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        self.ficheiro = pasta / ".sessao.json"
        dados = {}
        if self.ficheiro.exists():
            try:
                dados = json.loads(le(self.ficheiro))
            except (OSError, ValueError):
                dados = {}
        #: A hand-edited file (or one from another version) can be valid JSON
        #: with the wrong shape: what is not understood goes back to the start.
        if not isinstance(dados, dict):
            dados = {}

        def texto(chave: str, omissao: str = "") -> str:
            valor = dados.get(chave, omissao)
            return valor if isinstance(valor, str) else omissao

        self.trilho: str = texto("trilho")
        if self.trilho not in DA_SESSAO:
            self.trilho = ""
        self.rank: str = texto("rank")
        self.actual: str = texto("actual")
        self.modo: str = texto("modo", "ordem")
        self.revista: str = texto("revista")
        """The exercise that review opened with an empty file."""
        desde = dados.get("desde")
        #: In the future, by a clock that was wrong, the review would never end.
        self.desde: float = (desde if type(desde) in (int, float)
                             and desde <= time.time() else 0)
        """And when: solved after that, its review is over."""
        self.era_exame: bool = self.modo == "exame"
        """It was an exam of the version before, which kept it here. It is read
        as training at the same exercise: its answers are all in `rendu/`."""
        if self.era_exame:
            self.modo = "ordem"

    def guarda(self) -> None:
        trabalho.cria(self.pasta)
        grava(self.ficheiro, json.dumps({
            "trilho": self.trilho, "rank": self.rank, "actual": self.actual,
            "modo": self.modo,
            **({"revista": self.revista, "desde": self.desde}
               if self.revista else {}),
        }, indent=1) + "\n")

    def deixa_o_exame(self) -> str:
        """Stores as training what was an exam of the version before, and
        returns the line that says so. Once: with it stored, it is not one."""
        if not self.era_exame:
            return ""
        try:
            self.guarda()
        except OSError:
            return ""  # it is said the next time, when there is space
        self.era_exame = False
        return L("O exame da versão anterior acabou; o exercício e as "
                 "respostas estão em `rendu/`.",
                 "The exam from the previous version is over; the exercise and "
                 "your answers are in `rendu/`.",
                 "L'examen de la version précédente est terminé ; l'exercice "
                 "et tes réponses sont dans `rendu/`.")


def _nome(exercicio) -> str:
    """The folder's name in `rendu/`: the exam's, as in the examshell."""
    if ranks.em_python(exercicio.id):
        return Path(exercicio.filename).stem  # a title may be translated
    if ranks.lista_de(exercicio.id):
        return exercicio.title
    return exercicio.id.replace("/", "-")


def resposta(pasta: Path, exercicio, respostas: str = "rendu") -> Path:
    return pasta / respostas / _nome(exercicio) / exercicio.filename


def tem_varios(exercicio) -> bool:
    """Whether the answer is several files. With one, nothing here changes."""
    return bool(getattr(exercicio, "asked", None))


def _inicial(exercicio) -> str:
    """The file the exercise starts from (the broken code of `broken_gnl`).
    Also of one of the others in `asked`."""
    partida = getattr(exercicio, "starter", "")
    return partida if not partida or partida.endswith("\n") else partida + "\n"


def _iniciais(exercicio) -> dict[str, bytes]:
    """The starter of each file that has one, by its name."""
    partidas = {exercicio.filename: _inicial(exercicio),
                **{a.name: _inicial(a)
                   for a in getattr(exercicio, "asked", None) or ()}}
    return {nome: texto.encode() for nome, texto in partidas.items() if texto}


def intacto(exercicio, alvo: Path) -> bool:
    """Whether the answer is still the starter file, with nothing written. Of
    several files, whether every one that is there is as it came."""
    partidas = _iniciais(exercicio)
    vistos = 0
    for nome in pedidos(exercicio):
        caminho = repositorio.dentro(alvo.parent, nome) \
            if tem_varios(exercicio) else alvo
        if caminho is None:
            return False
        try:
            if le(caminho) != partidas.get(nome):
                return False
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return False
        vistos += 1
    return vistos > 0


def _ja_a_rever(ctx, sessao: Sessao, exercicio) -> bool:
    """Whether the review of this one began and it was not solved since. A
    session of the version before did not note it: see `_mexida`."""
    return sessao.revista == exercicio.id \
        and (ctx.progress.last_pass(exercicio.id) or 0) <= sessao.desde


def a_rever(ctx, exercicio) -> bool:
    """Whether this one is solved, and being done again for the review."""
    sessao = Sessao(ctx.pasta)
    return sessao.modo == "revisao" and sessao.actual == exercicio.id \
        and _ja_a_rever(ctx, sessao, exercicio)


# ---------------------------------------------------------------------------
#  The folders
# ---------------------------------------------------------------------------


def onde_escrever(exercicio, alvo: Path) -> Path:
    """What to show as the place of the answer: the file, or the folder of the
    several."""
    return alvo.parent if tem_varios(exercicio) else alvo


def como_estao(exercicio, alvo: Path) -> list[tuple[str, bool]]:
    """Each file asked for, and whether it is there."""
    return [(nome, (alvo.parent / nome).exists())
            for nome in pedidos(exercicio)]


def ha_resposta(exercicio, alvo: Path) -> bool:
    """Whether any of the files is there, even as it came."""
    return any((alvo.parent / nome).is_file() for nome in pedidos(exercicio))


def esta(ha: bool) -> str:
    """Beside the name of a file, in the list of the ones asked for."""
    return L("está", "there", "présent") if ha else \
        L("falta", "missing", "manque")


def _marcador(subject: Path) -> dict:
    """What ft42 noted down in this folder. Empty if it is missing or broken."""
    try:
        dados = json.loads(le(subject / MARCADOR))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def em_subject(pasta: Path) -> tuple[str, Path] | None:
    """The exercise `subject/` shows: its id and where its answer goes."""
    dados = _marcador(pasta / "subject")
    eid, onde = dados.get("id"), dados.get("resposta")
    if not (isinstance(eid, str) and isinstance(onde, str) and onde):
        return None
    if Path(onde).is_absolute() or ".." in Path(onde).parts:
        return None
    return eid, pasta / onde


def e_do_exame(pasta: Path, prova: Prova) -> bool:
    """Whether `subject/` is this exam's. By where the answer goes, because the
    same exercise is also trained, in `rendu/`."""
    visto = em_subject(pasta)
    return visto is not None \
        and visto[1].parent.parent == pasta / prova.respostas


def aberto_em(pasta: Path) -> float:
    """When the exercise in `subject/` was last opened (epoch), or 0."""
    try:
        return (pasta / "subject" / MARCADOR).stat().st_mtime
    except OSError:
        return 0.0


def abriu_agora(pasta: Path) -> None:
    """Notes the hour, also when `subject/` was already this exercise's.

    With this machine's clock, the one the attempts are stored with: a network
    folder writes files with the server's.
    """
    agora = time.time()
    with suppress(OSError):
        os.utime(pasta / "subject" / MARCADOR, (agora, agora))


def preparado(pasta: Path, exercicio, alvo: Path | None = None) -> bool:
    """Whether `subject/` is this exercise's, with the answer in this place.

    The menu and `ft42 drill` share the folder: opening an exam from the menu in
    the middle of a session changes `subject/`, and resuming has to notice.
    """
    alvo = alvo or resposta(pasta, exercicio)
    return em_subject(pasta) == (exercicio.id, alvo) \
        and (pasta / "subject" / "subject.txt").is_file() \
        and alvo.parent.is_dir() \
        and (not tem_varios(exercicio)
             or _diz_todos(pasta, exercicio, alvo))


def _diz_todos(pasta: Path, exercicio, alvo: Path) -> bool:
    """Whether the `subject.txt` ft42 left there is today's: an exercise may
    have come to ask for more files since."""
    escritos = _marcador(pasta / "subject").get("escritos")
    texto = _enunciado(exercicio, alvo, pasta)
    return isinstance(escritos, dict) and escritos.get("subject.txt") == \
        hashlib.sha256(texto.encode("utf-8", "surrogateescape")).hexdigest() \
        and all((alvo.parent / nome).parent.is_dir()
                for nome in pedidos(exercicio))


def _comando(resto: str, pasta: Path) -> str:
    """`ft42 drill …` as it works for this folder: with `--dir` if it is not
    the usual one."""
    return f"ft42 drill {resto}".rstrip() + (
        "" if pasta == trabalho.usual() else f" --dir {shlex.quote(str(pasta))}")


def comando_do_exame(rank: str, pasta: Path) -> str:
    """What to type for the timed exam. `ft42 exam` has no `--dir`."""
    return (f"ft42 exam --rank {rank}" if pasta == trabalho.usual()
            else _comando(f"--exam --rank {rank}", pasta))


def comando_do_treino(exercicio, pasta: Path, em_ficheiro: bool) -> str:
    """What to type to open it. By its id: the number on the screen is its
    place in a list. `ft42 shell` has no `--dir`, and `drill` goes on with the
    file that folder is at."""
    if em_ficheiro and pasta != trabalho.usual():
        return _comando("", pasta)
    return f"ft42 shell {exercicio.id.removeprefix('shell/')}"


def para_voltar(comando: str) -> str:
    """What brings the person back to where they were, on closing ft42."""
    return L("Para voltares:", "To come back:", "Pour revenir :") \
        + f"\n  {comando}"


def _enunciado(exercicio, alvo: Path, pasta: Path) -> str:
    """The text of `subject.txt`."""
    onde = shlex.quote(str(onde_escrever(exercicio, alvo)))
    corrige = _comando("--grade", pasta)
    rodape = [
        "",
        "-" * 80,
        L(f"Escreve estes ficheiros em: {onde}",
          f"Write these files in: {onde}",
          f"Écris ces fichiers dans : {onde}") + "".join(
              f"\n    {nome}" for nome in pedidos(exercicio))
        if tem_varios(exercicio) else
        L(f"Conserta este ficheiro: {onde}", f"Repair this file: {onde}",
          f"Répare ce fichier : {onde}") if e_para_consertar(exercicio) else
        L(f"Escreve a resposta em: {onde}",
          f"Write your answer in: {onde}",
          f"Écris ta réponse dans : {onde}"),
    ]
    importa = o_que_importa(exercicio)
    if importa:
        rodape.append(importa[0].upper() + importa[1:] + ".")
    permitidas = getattr(exercicio, "allowed", None)
    if permitidas:
        rodape.append(L("Funções permitidas: ", "Allowed functions: ",
                        "Fonctions autorisées : ") + ", ".join(permitidas))
    rodape.append(L(f"Para corrigir: enter no ft42, ou `{corrige}`.",
                    f"To grade: enter in ft42, or `{corrige}`.",
                    f"Pour corriger : entrée dans ft42, ou `{corrige}`."))
    return (f"{exercicio.title}\n\n{exercicio.statement.strip()}\n"
            + "\n".join(rodape) + "\n")


def o_que_importa(exercicio) -> str:
    """What a Python exercise lets you import, in a few words; empty where
    there is no such rule, and in the exams, whose statement already says it.

    `typing`, `collections.abc` and `sys` always pass, and are only named when
    the exercise is about them.
    """
    permitidos = getattr(exercicio, "allowed_imports", None)
    if permitidos is None or ranks.em_python(exercicio.id):
        return ""
    if not permitidos:
        return L("sem imports", "no imports", "aucun import")
    return L("podes importar: ", "you can import: ", "tu peux importer : ") \
        + ", ".join(permitidos)


def prepara(ctx, pasta: Path, exercicio,
            de: str = "rendu") -> Path | None:
    """Puts the exercise in `subject/` and creates the answer folder.

    Returns where the previous `subject/` was kept, if it had something ft42
    did not write; `None` when there was nothing to keep. On an `OSError`,
    `subject/` stays as it was.

    The new folder is built aside and moved in whole, so that neither a full
    disk nor another ft42 at the same time leaves half of one.
    """
    alvo = resposta(pasta, exercicio, de)
    nova = pasta / f".subject.{os.getpid()}"
    try:
        trabalho.cria(pasta)
        #: Of a process that died with this number. ft42 only builds here: no
        #: folder of the person's ever has this name.
        shutil.rmtree(nova, ignore_errors=True)
        nova.mkdir()
        escritos = {}
        for nome, texto in {
            "subject.txt": _enunciado(exercicio, alvo, pasta),
            **(getattr(exercicio, "given", None) or {}),
        }.items():
            dados = texto.encode("utf-8", "surrogateescape")
            destino = nova / nome
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(dados)
            escritos[nome] = hashlib.sha256(dados).hexdigest()
        alvo.parent.mkdir(parents=True, exist_ok=True)
        poe_os_iniciais(exercicio, alvo)
        #: Last: a folder without it is one ft42 does not touch.
        grava(nova / MARCADOR, json.dumps({
            "id": exercicio.id,
            "resposta": alvo.relative_to(pasta).as_posix(),
            "escritos": escritos,
        }, indent=1) + "\n")
        return _troca(pasta, nova)
    except OSError as erro:
        if erro.filename is None:
            erro.filename = str(pasta)
        raise
    finally:
        shutil.rmtree(nova, ignore_errors=True)


def _troca(pasta: Path, nova: Path) -> Path | None:
    """Puts `nova` in the place of `subject/`, without deleting to make room.

    The old one changes name first. Cut in the middle, that leaves a folder in
    sight with everything in it, never a deleted one.
    """
    subject = pasta / "subject"
    afastadas: list[Path] = []
    try:
        for _ in range(20):
            velha = _afasta(pasta)
            if velha is not None:
                afastadas.append(velha)
            try:
                os.rename(nova, subject)
                break
            except OSError as erro:
                #: Another ft42 put its own there in the meantime.
                if erro.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                    raise
        else:
            raise OSError(errno.EBUSY, os.strerror(errno.EBUSY), str(subject))
    except OSError:
        if afastadas and not os.path.lexists(subject):
            with suppress(OSError):
                os.rename(afastadas[-1], subject)
                afastadas.pop()
        raise
    finally:
        guardadas = [p for p in afastadas if not _apaga_o_que_e_nosso(p)]
    return guardadas[0] if guardadas else None


def _afasta(pasta: Path) -> Path | None:
    """Renames `subject/` to `subject-<exercício>`, or to the next free name."""
    visto = em_subject(pasta)
    nome = f"subject-{visto[1].parent.name}" if visto else "subject-old"
    for n in itertools.count(1):
        destino = pasta / (nome if n == 1 else f"{nome}-{n}")
        if os.path.lexists(destino):
            continue
        try:
            os.rename(pasta / "subject", destino)
            return destino
        except FileNotFoundError:
            return None
        except OSError as erro:
            #: Another ft42 took the name between the two lines.
            if erro.errno not in (errno.EEXIST, errno.ENOTEMPTY,
                                  errno.ENOTDIR, errno.EISDIR):
                raise


def _apaga_o_que_e_nosso(velha: Path) -> bool:
    """Deletes a `subject/` that is exactly as ft42 wrote it.

    With one file changed or added, nothing is touched. And it goes file by
    file, never `rmtree`: whatever appears there in the meantime makes the
    last `rmdir` fail, and stays.
    """
    escritos = _marcador(velha).get("escritos")
    if not isinstance(escritos, dict) or velha.is_symlink():
        return False
    ficheiros, pastas = [], []
    for raiz, subpastas, nomes in os.walk(velha):
        for nome in subpastas:
            caminho = Path(raiz, nome)
            dentro = caminho.relative_to(velha).as_posix() + "/"
            if caminho.is_symlink() \
                    or not any(e.startswith(dentro) for e in escritos):
                return False
            pastas.append(caminho)
        for nome in nomes:
            caminho = Path(raiz, nome)
            if caminho != velha / MARCADOR and not _e_igual(
                    caminho, escritos.get(
                        caminho.relative_to(velha).as_posix())):
                return False
            ficheiros.append(caminho)
    with suppress(OSError):
        for caminho in ficheiros:
            caminho.unlink()
        for caminho in reversed(pastas):
            caminho.rmdir()
        velha.rmdir()
    return not velha.exists()


def _e_igual(caminho: Path, soma) -> bool:
    if soma is None or caminho.is_symlink() or not caminho.is_file():
        return False
    try:
        return hashlib.sha256(le(caminho)).hexdigest() == soma
    except OSError:
        return False


def poe_os_iniciais(exercicio, alvo: Path) -> None:
    """Puts the starter files in the answer, each only if it is not there yet,
    and the folders of the files asked for.

    They appear whole and never over another: `link` refuses if, meanwhile, the
    person or another ft42 created the file.
    """
    partidas = _iniciais(exercicio)
    if not tem_varios(exercicio):
        if partidas:
            _poe_se_nao_houver(alvo, partidas[exercicio.filename])
        return
    for nome in pedidos(exercicio):
        caminho = repositorio.dentro(alvo.parent, nome)
        if caminho is None:
            continue  # a link of the person's: nothing is written out there
        caminho.parent.mkdir(parents=True, exist_ok=True)
        if nome in partidas:
            _poe_se_nao_houver(caminho, partidas[nome])


def _poe_se_nao_houver(alvo: Path, dados: bytes) -> bool:
    """The file whole, and only if there is none there. Whether it was put."""
    if os.path.lexists(alvo):
        return False
    temporario = alvo.with_name(f".{alvo.name}.{os.urandom(4).hex()}")
    try:
        with open(temporario, "xb") as ficheiro:
            ficheiro.write(dados)
            ficheiro.flush()
            os.fsync(ficheiro.fileno())
        try:
            os.link(temporario, alvo)
        except FileExistsError:
            return False
        except OSError:
            #: A filesystem without hard links.
            if os.path.lexists(alvo):
                return False
            os.rename(temporario, alvo)
        return True
    except OSError as erro:
        #: «No space left on device» does not say where.
        erro.filename = str(alvo)
        raise
    finally:
        temporario.unlink(missing_ok=True)


def leva_para_treino(ctx, prova: Prova, eid: str) -> bool:
    """Copies what was written in the exam to `rendu/`, to go on practising.

    Never over an answer that was already there: that one is the person's too.
    `False` also when nothing was written in the exam.
    """
    exercicio = ctx.by_id[eid]
    escrita = resposta(prova.pasta, exercicio, prova.respostas)
    if not ha_resposta(exercicio, escrita) \
            or intacto(exercicio, escrita):
        return False
    alvo = resposta(prova.pasta, exercicio)
    if tem_varios(exercicio):
        return _leva_a_pasta(exercicio, escrita.parent, alvo.parent)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    return _poe_se_nao_houver(alvo, le(escrita))


def _leva_a_pasta(exercicio, de: Path, para: Path) -> bool:
    """The files asked for, all of them or none: half an answer would look like
    the person's own. Not when there is anything in `para`."""
    para.parent.mkdir(parents=True, exist_ok=True)
    nova = para.with_name(f".{para.name}.{os.urandom(4).hex()}")
    try:
        nova.mkdir()
        for nome in pedidos(exercicio):
            caminho = repositorio.dentro(de, nome)
            if caminho is None:
                raise SaiDaPasta(de / nome)
            try:
                dados = le(caminho)
            except (FileNotFoundError, NotADirectoryError):
                continue
            (nova / nome).parent.mkdir(parents=True, exist_ok=True)
            _poe_se_nao_houver(nova / nome, dados)
        try:
            #: The system only does this over nothing, or an empty folder.
            os.rename(nova, para)
        except OSError as erro:
            if erro.errno in (errno.EEXIST, errno.ENOTEMPTY, errno.ENOTDIR):
                return False
            raise
        return True
    finally:
        shutil.rmtree(nova, ignore_errors=True)


def a_mesma(exercicio, uma: Path, outra: Path) -> bool:
    """Whether the files asked for are the same in the two answers."""
    def soma(alvo: Path, nome: str) -> str | None:
        caminho = repositorio.dentro(alvo.parent, nome)
        try:
            return caminho and hashlib.sha256(le(caminho)).hexdigest()
        except (FileNotFoundError, NotADirectoryError):
            return None
    return all(soma(uma, nome) == soma(outra, nome)
               for nome in pedidos(exercicio))


def _comeca_do_zero(exercicio, alvo: Path) -> Path | None:
    """Puts the answer aside, to review without it. Where it went; `None` if
    nothing was written in it. Of several files, all that is in the folder."""
    if tem_varios(exercicio):
        partidas, pasta = _iniciais(exercicio), alvo.parent
        if trabalho.mudanca_a_meio(pasta) is None and (
                intacto(exercicio, alvo) or not any(
                    (pasta / nome).is_file() and (pasta / nome).stat().st_size
                    for nome in pedidos(exercicio))):
            return None

        def nosso(caminho: Path) -> bool:
            try:
                return le(caminho) == partidas.get(caminho.name)
            except OSError:
                return False
        return trabalho.poe_a_pasta_de_lado(pasta, nosso)
    if not os.path.lexists(alvo) or intacto(exercicio, alvo) \
            or alvo.is_file() and not alvo.stat().st_size:
        return None
    return trabalho.poe_de_lado(alvo)


def _mexida(ctx, sessao: Sessao, exercicio) -> bool:
    """Whether the answer was touched since it passed."""
    alvo, datas = resposta(sessao.pasta, exercicio), []
    for nome in pedidos(exercicio):
        with suppress(OSError):
            datas.append((alvo.parent / nome).stat().st_mtime)
    if not datas:
        return False
    return max(datas) > (ctx.progress.last_pass(exercicio.id) or 0)


def guardada(onde: Path | str) -> str:
    """The line that says where the previous `subject/` is."""
    return L(f"O `subject/` anterior está em `{onde}`.",
             f"The previous `subject/` is in `{onde}`.",
             f"L'ancien `subject/` est dans `{onde}`.")


# ---------------------------------------------------------------------------
#  Changing the folder
# ---------------------------------------------------------------------------


def muda(ctx, destino: Path) -> trabalho.Copia:
    """Takes the answers to `destino`, and uses that one from now on.

    On an error (`OSError`, `ExameADecorrer`, `JaAMudar`, or Ctrl-C) the folder
    in use is the same as before, with everything in it.
    """
    with trabalho.trinco():
        return _muda(ctx, destino)


def _muda(ctx, destino: Path) -> trabalho.Copia:
    agora = trabalho.onde()
    origem = agora.pasta
    if agora.manda not in ("rule", "saved"):
        raise ValueError(f"the folder is decided by {agora.manda}")
    if not os.path.isdir(origem):
        trabalho.recomeca(destino)
        return trabalho.Copia()
    if trabalho.exame_a_decorrer(origem):
        raise trabalho.ExameADecorrer(origem)
    if os.path.exists(destino) and os.path.samefile(origem, destino):
        trabalho.guarda(destino)
        return trabalho.Copia()
    de, para = origem.resolve(), destino.resolve()
    if de in para.parents or para in de.parents:
        raise OSError(errno.EINVAL, L(
            "uma pasta está dentro da outra", "one folder is inside the other",
            "un dossier est dans l'autre"), str(destino))
    #: Its `.exame.json` would be put aside, and the exam would stop counting.
    if trabalho.exame_a_decorrer(destino):
        raise trabalho.ExameADecorrer(destino)
    #: Before the first file: cut in the middle, `work/` would have half of the
    #: answers, and the rule would choose it.
    trabalho.guarda(origem)
    visto, aberto = em_subject(origem), aberto_em(origem)
    destino.mkdir(parents=True, exist_ok=True)
    if not os.path.lexists(origem / ".git") \
            or trabalho.git_nosso(origem / ".git"):
        trabalho.protege(destino)
    velha = _afasta(destino)
    if velha is not None:
        _apaga_o_que_e_nosso(velha)
    feito = trabalho.copia(origem, destino)
    trabalho.protege(destino)
    if trabalho.exame_a_decorrer(origem):
        raise trabalho.ExameADecorrer(origem)
    trabalho.guarda(destino, perguntado=True)
    #: `subject.txt` says where to write, and it was the old folder.
    if visto is not None and visto[0] in ctx.by_id:
        try:
            prepara(ctx, destino, ctx.by_id[visto[0]],
                    visto[1].parent.parent.name)
            os.utime(destino / "subject" / MARCADOR, (aberto, aberto))
        except OSError:
            #: Without the note, opening the exercise writes it again.
            with suppress(OSError):
                (destino / "subject" / MARCADOR).unlink()
    return feito
