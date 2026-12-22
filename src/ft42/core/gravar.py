"""Writing a file whole, or not at all.

`write_text` empties the file and only then writes: a full disk, or a process
killed in between, left the session cut in half where a good one had been.
"""

from __future__ import annotations

import os
from pathlib import Path


def grava(alvo: Path, texto: str) -> None:
    """Writes `texto` to `alvo`. If it fails, what was there stays as it was."""
    #: In the same folder, because a rename does not cross filesystems; and
    #: with a random part, because the home can be the same on two machines.
    temporario = alvo.with_name(f".{alvo.name}.{os.urandom(4).hex()}")
    try:
        with open(temporario, "x", encoding="utf-8") as ficheiro:
            ficheiro.write(texto)
            ficheiro.flush()
            os.fsync(ficheiro.fileno())
        os.replace(temporario, alvo)
    except BaseException as erro:
        temporario.unlink(missing_ok=True)
        if isinstance(erro, OSError) and erro.filename is None:
            #: «No space left on device» does not say where.
            erro.filename = str(alvo)
        raise
