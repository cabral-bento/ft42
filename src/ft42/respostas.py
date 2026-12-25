"""Where the answer of an exercise is, and whether something was written in it.

The folders are in `rendu.py`, and grading what is here is `correcao.py`.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from . import trabalho
from .core import ranks, repositorio
from .core.gravar import grava, le
from .core.idioma import L
from .core.trilhos import TRILHOS
from .core.varios import pedidos

#: The tracks a session can go through. It only takes what is answered in a
#: file (`rendu._conjunto`): a shell command is typed on the exercise's screen.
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
    session of the version before did not note it: see `rendu._mexida`."""
    return sessao.revista == exercicio.id \
        and (ctx.progress.last_pass(exercicio.id) or 0) <= sessao.desde


def a_rever(ctx, exercicio) -> bool:
    """Whether this one is solved, and being done again for the review."""
    sessao = Sessao(ctx.pasta)
    return sessao.modo == "revisao" and sessao.actual == exercicio.id \
        and _ja_a_rever(ctx, sessao, exercicio)
