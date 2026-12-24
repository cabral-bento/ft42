"""The command that installs what is missing, on Debian and Ubuntu.

The packages are in `packs/ferramentas.tsv`, and nowhere else: `instalar.sh`
reads the same table, before there is a Python.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterable
from functools import lru_cache

from .content import DEFAULT_PACKS

TABELA = DEFAULT_PACKS / "ferramentas.tsv"


@lru_cache(maxsize=1)
def _tabela() -> dict[str, tuple[str, str]]:
    """tool -> (package in apt, the command when apt does not have it)."""
    linhas = [linha.split("\t") for linha
              in TABELA.read_text(encoding="utf-8").splitlines()
              if linha and not linha.startswith("#")]
    return {nome: (pacote, *outro, "")[:2] for nome, pacote, *outro in linhas}


def comando(faltam: Iterable[str]) -> str:
    """What to type to have these tools: one command per line, `apt` first."""
    tabela, faltam = _tabela(), dict.fromkeys(faltam)
    pacotes, outros = [], []
    for nome in (*(n for n in tabela if n in faltam),
                 *(n for n in faltam if n not in tabela)):
        pacote, outro = tabela.get(nome, (nome, ""))
        if outro:
            outros.append(outro)
        if not outro or shutil.which(outro.split()[0]) is None:
            pacotes.append(pacote)
    apt = ["sudo apt install " + " ".join(dict.fromkeys(pacotes))]
    return "\n".join(apt * bool(pacotes) + outros)
