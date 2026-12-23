"""Writing a file whole, or not at all; reading one without being trapped.

`write_text` empties the file and only then writes: a full disk, or a process
killed in between, left the session cut in half where a good one had been.
And `read_text` trusts what it opens: in the folder where the student works, a
link to `/dev/zero` never ended and a FIFO waited forever.
"""

from __future__ import annotations

import errno
import io
import os
import stat
from pathlib import Path

from .idioma import L

#: The most that is read of a file in the student's folder.
TETO = 1 << 20


class NaoSeLe(OSError):
    """It is there, and it is not something to read: `grande` says which."""

    def __init__(self, caminho: Path, grande: bool) -> None:
        super().__init__(
            errno.EFBIG if grande else errno.EINVAL,
            L("tem mais de 1 MB", "it is over 1 MB",
              "il dépasse 1 Mo") if grande else
            L("não é um ficheiro normal", "it is not a regular file",
              "ce n'est pas un fichier normal"), str(caminho))
        self.grande = grande


def le(caminho: Path) -> bytes:
    """A file of the student's folder: regular, up to `TETO`, never waiting.

    `NaoSeLe` for the others. A link is followed. It is not `read_regular`
    because that one does not say why it failed, and here the person is told.
    """
    #: Before opening, because opening a device can already do something.
    info = os.stat(caminho)
    if not stat.S_ISREG(info.st_mode):
        raise NaoSeLe(caminho, grande=False)
    if info.st_size > TETO:
        raise NaoSeLe(caminho, grande=True)
    #: And bounded all the same: it can be swapped, or grow, in between.
    with open(os.open(caminho, os.O_RDONLY | os.O_NONBLOCK), "rb") as ficheiro:
        dados = ficheiro.read(TETO + 1) or b""
    if len(dados) > TETO:
        raise NaoSeLe(caminho, grande=True)
    return dados


def le_texto(caminho: Path) -> str:
    """The same as text, as `read_text` gives it: `\\r\\n` becomes `\\n`."""
    return io.TextIOWrapper(io.BytesIO(le(caminho)), encoding="utf-8",
                            errors="replace").read()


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
