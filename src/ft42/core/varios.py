"""An answer with several files: which ones are asked for, and reading them.

Most exercises ask for one file, and their answer is its text. One with `asked`
wants others besides `filename`, and its answer is a dictionary, from the name
to the text. This is the only place that knows both forms and reads the folder;
without `asked`, it is the reading of always.

Only what the statement asks for is read, as in a delivery at 42. A `.c` left at
its side does no harm, and is named, for the screen to say it was not used.
"""

from __future__ import annotations

import errno
import os
from pathlib import Path
from typing import NamedTuple

from . import repositorio
from .gravar import NaoSeLe, le_texto
from .idioma import L

Resposta = str | dict[str, str]
"""The text of the only file, or of each one by its name."""

#: What looks like part of an answer. The rest (`a.out`, notes) is not said.
_FONTES = (".c", ".h", ".py")


class SaiDaPasta(NaoSeLe):
    """A link that leads out of the exercise's folder: to a file that is not
    part of the answer."""

    def __init__(self, caminho: Path) -> None:
        OSError.__init__(
            self, errno.EINVAL,
            L("é uma ligação para fora da pasta do exercício",
              "it is a link that leads out of the exercise's folder",
              "c'est un lien qui sort du dossier de l'exercice"), str(caminho))
        self.grande = False


class Lida(NamedTuple):
    """What was in the folder."""

    resposta: Resposta
    faltam: tuple[str, ...] = ()
    """The ones asked for that are not there. `filename` can be one."""
    de_fora: tuple[str, ...] = ()
    """The sources at their side that nobody asked for: only the names."""


def pedidos(exercicio) -> tuple[str, ...]:
    """The files the statement asks for: `filename`, and then the others."""
    return (exercicio.filename,
            *(a.name for a in getattr(exercicio, "asked", None) or ()))


def referencia(exercicio) -> Resposta:
    """The reference solution, as an answer."""
    outros = getattr(exercicio, "asked", None)
    if not outros:
        return exercicio.solution
    return {exercicio.filename: exercicio.solution,
            **{a.name: a.solution for a in outros}}


def ficheiros(exercicio, resposta: Resposta) -> dict[str, str]:
    """The answer by names, in the order of `pedidos`, and nothing besides
    those: a name is a path where a tester writes."""
    if isinstance(resposta, str):
        return {exercicio.filename: resposta}
    return {nome: resposta[nome] for nome in pedidos(exercicio)
            if nome in resposta}


def limpa(resposta: Resposta) -> Resposta:
    """Without the half letters that a terminal which is not in UTF-8 gives,
    and that cannot be written to a file."""
    if isinstance(resposta, str):
        return resposta.encode("utf-8", "replace").decode("utf-8")
    return {nome: limpa(texto) for nome, texto in resposta.items()}


def le_resposta(exercicio, alvo: Path) -> Lida:
    """Reads the answer whose main file goes in `alvo`.

    One that is missing is said in `faltam`. Any other that cannot be read is
    an `OSError` with its name: that answer was not seen, and does not count.
    """
    if not getattr(exercicio, "asked", None):
        return Lida(le_texto(alvo))
    textos, faltam = {}, []
    for nome in pedidos(exercicio):
        caminho = repositorio.dentro(alvo.parent, nome)
        if caminho is None:
            raise SaiDaPasta(alvo.parent / nome)
        try:
            textos[nome] = le_texto(caminho)
        except (FileNotFoundError, NotADirectoryError):
            faltam.append(nome)
    return Lida(textos, tuple(faltam), _de_fora(exercicio, alvo.parent))


def _de_fora(exercicio, pasta: Path) -> tuple[str, ...]:
    """The sources in the folders of the answer that are not asked for."""
    nomes = pedidos(exercicio)
    achados = []
    for sub in sorted({Path(nome).parent for nome in nomes}):
        try:
            if repositorio.dentro(pasta, sub) is None:
                continue
            with os.scandir(pasta / sub) as entradas:
                achados += [(sub / e.name).as_posix() for e in entradas
                            if e.name.endswith(_FONTES)
                            and not e.name.startswith(".") and e.is_file()]
        except OSError:
            continue  # only something to say: it does not stop the grading
    return tuple(sorted(map(repositorio.mostravel, set(achados) - set(nomes))))
