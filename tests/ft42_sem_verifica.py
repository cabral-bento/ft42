"""The real command, with one shell exercise that does not run its script.

    python3 tests/ft42_sem_verifica.py shell shell/173

Every exercise ft42 ships runs the scripts it asks for. This takes that away
from one, to see what is said of a script nobody ran.
"""

import dataclasses
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from ft42.core import shellpack  # noqa: E402

GUIAO = "shell/173"
_CARREGA = shellpack.load_shell_pack


def sem_verifica(*args) -> list:
    return [e if e.id != GUIAO else dataclasses.replace(e, cases=tuple(
        dataclasses.replace(c, verifica=()) for c in e.cases))
        for e in _CARREGA(*args)]


if __name__ == "__main__":
    shellpack.load_shell_pack = sem_verifica
    from ft42 import cli

    sys.exit(cli.main())
