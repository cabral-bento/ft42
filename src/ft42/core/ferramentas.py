"""How to install what is missing: the command on Debian and Ubuntu, and what
to say on a system that has no `apt`.

The packages are in `packs/ferramentas.tsv`, and nowhere else: `instalar.sh`
reads the same table, before there is a Python.
"""

from __future__ import annotations

import platform
import shutil
import subprocess as sp
from collections.abc import Iterable
from functools import lru_cache

from .content import DEFAULT_PACKS
from .idioma import L

TABELA = DEFAULT_PACKS / "ferramentas.tsv"


@lru_cache(maxsize=1)
def _tabela() -> dict[str, tuple[str, str]]:
    """tool -> (package in apt, the command when apt does not have it)."""
    linhas = [linha.split("\t") for linha
              in TABELA.read_text(encoding="utf-8").splitlines()
              if linha and not linha.startswith("#")]
    return {nome: (pacote, *outro, "")[:2] for nome, pacote, *outro in linhas}


@lru_cache(maxsize=1)
def sistema() -> str:
    """What `uname -s` says: `instalar.sh` asks the same program."""
    try:
        dito = sp.run(["uname", "-s"], capture_output=True, text=True,
                      timeout=5).stdout.strip()
    except (OSError, sp.SubprocessError):
        dito = ""
    return dito or platform.system()


def _pacotes_e_outros(faltam: Iterable[str]) -> tuple[list[str], list[str]]:
    tabela, faltam = _tabela(), dict.fromkeys(faltam)
    pacotes, outros = [], []
    for nome in (*(n for n in tabela if n in faltam),
                 *(n for n in faltam if n not in tabela)):
        pacote, outro = tabela.get(nome, (nome, ""))
        if outro:
            outros.append(outro)
        if not outro or shutil.which(outro.split()[0]) is None:
            pacotes.append(pacote)
    return list(dict.fromkeys(pacotes)), outros


def comando(faltam: Iterable[str]) -> str:
    """What to type to have these tools: one command per line, `apt` first.
    It goes in the middle of a sentence: outside Linux, where nobody has `apt`,
    it is only the names of the packages."""
    pacotes, outros = _pacotes_e_outros(faltam)
    apt = "sudo apt install " if sistema() == "Linux" else ""
    return "\n".join([apt + " ".join(pacotes)] * bool(pacotes) + outros)


def instalacao(faltam: Iterable[str]) -> tuple[str, list[str], str]:
    """For a screen of its own: what to say, the commands to copy, and what to
    say after them, or nothing."""
    pacotes, outros = _pacotes_e_outros(faltam)
    if sistema() != "Linux":
        return L(
            f"O ft42 só foi testado em Linux, e isto é {sistema()}: instala o "
            "que falta como se faz neste sistema.",
            f"ft42 was only tested on Linux, and this is {sistema()}: install "
            "what is missing the way this system does.",
            f"ft42 n'a été testé que sous Linux, et ceci est {sistema()} : "
            "installe ce qui manque à la façon de ce système."), outros, ""
    return (
        L("Em Debian ou Ubuntu, copia:", "On Debian or Ubuntu, copy:",
          "Sous Debian ou Ubuntu, copie :"),
        comando(faltam).splitlines(),
        L("Sem `sudo`, pede a quem trata desta máquina. O ft42 abre na mesma.",
          "Without `sudo`, ask whoever runs this machine. ft42 opens all the "
          "same.",
          "Sans `sudo`, demande à qui gère cette machine. ft42 s'ouvre quand "
          "même.") if pacotes else "")
