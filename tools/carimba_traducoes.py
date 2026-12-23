"""Regista o original de que cada tradução partiu.

Corre-se depois de rever uma tradução cujo original mudou (o
`test_traducao` diz quais):

    python3 tools/carimba_traducoes.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from ft42.core import traducao  # noqa: E402


def todos():
    from ft42.core.trilhos import TRILHOS

    return [e for trilho in TRILHOS for e in trilho.carrega()]


if __name__ == "__main__":
    for lang in ("en",):
        mudaram = traducao.carimba(todos(), lang)
        print(f"{lang}: {mudaram} carimbo(s) novo(s)")
