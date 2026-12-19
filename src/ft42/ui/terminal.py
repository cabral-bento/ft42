"""The terminal as an application screen, not as a paper roll.

Before, each screen was printed after the previous one with a «clear» in between:
the terminal kept everything in the scrollback, the mouse wheel brought the old
screens back, and the arrows wrote `^[[A` instead of returning to the previous
command.

Three things change that, and only when you really are in a terminal (in a pipe
or a test, everything stays as it was):

- **The alternate screen** (`\\x1b[?1049h`), the same as `vim`, `less` and
  `htop`. It opens on entry and closes on exit, and the terminal comes back
  exactly as it was. There is no scrollback to scroll to: what is gone is gone.
- **`readline`**: the side arrows move the cursor within what you are
  typing, the up and down arrows go through what you have already typed. The
  history lives in `~/.ft42/historico`, between sessions.
- **The height**: a screen that does not fit the window is cut, and `n`/`a`
  show the rest. Without this, anything past the height scrolled off the top.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

from ..core.progress import PASTA as _PASTA  # noqa: E402

HISTORICO = _PASTA / "historico"
#: How many entries are kept. Enough for a week of exercises.
TAMANHO_HISTORICO = 1000

ENTRAR = "\x1b[?1049h\x1b[H"
SAIR = "\x1b[?1049l"
LIMPAR = "\x1b[H\x1b[2J"

_ANSI = re.compile(r"(\x1b\[[0-9;]*m)")


def interativo() -> bool:
    """Whether there is a person on the other side: input and output on a terminal."""
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def altura() -> int:
    return shutil.get_terminal_size((80, 24)).lines


class Ecra:
    """Opens and closes the application screen. Used with `with`.

    The `__exit__` always runs — Ctrl-C, an error, or a normal exit — so the
    terminal never gets stuck in the alternate screen.
    """

    def __init__(self, ativo: bool) -> None:
        self.ativo = ativo
        self.readline = None

    def __enter__(self) -> "Ecra":
        if self.ativo:
            sys.stdout.write(ENTRAR)
            sys.stdout.flush()
        self.readline = _prepara_readline() if self.ativo else None
        return self

    def __exit__(self, *_exc) -> None:
        if self.readline is not None:
            try:
                HISTORICO.parent.mkdir(parents=True, exist_ok=True)
                self.readline.write_history_file(HISTORICO)
            except OSError:
                pass
        if self.ativo:
            sys.stdout.write(SAIR)
            sys.stdout.flush()


def _prepara_readline():
    """Wires up the arrows and the history. Without `readline` (Windows), carries on without them."""
    try:
        import readline
    except ImportError:
        return None
    readline.set_history_length(TAMANHO_HISTORICO)
    try:
        readline.read_history_file(HISTORICO)
    except (OSError, ValueError):
        pass
    return readline


def prompt_para_readline(prompt: str) -> str:
    """Marks the prompt's colours as invisible to `readline`.

    `readline` counts each byte of the prompt as a column. The colour codes
    take bytes and zero columns, and without these markers (`\\001`…`\\002`) the cursor
    was misaligned: the left arrow stopped in the wrong place, and a long
    line rewrote itself over the prompt.
    """
    return _ANSI.sub("\x01\\1\x02", prompt)


def esquece_teclas(texto: str) -> None:
    """A single-letter key (`v`, `1`, `n`) does not go to the history.

    The up arrow is for going back to an answer or a search, not for scrolling
    through fifty `v` and `enter`. Nor is the same line saved twice in a row.
    """
    try:
        import readline
    except ImportError:
        return
    n = readline.get_current_history_length()
    if not n:
        return
    ultima = readline.get_history_item(n)
    curta = len(texto.strip()) <= 1
    repetida = n >= 2 and readline.get_history_item(n - 1) == ultima
    if ultima == texto and (curta or repetida):
        readline.remove_history_item(n - 1)


def le(prompt: str) -> str | None:
    """Reads a line. `None` when the person interrupts (Ctrl-C or Ctrl-D)."""
    try:
        texto = input(prompt_para_readline(prompt) if interativo() else prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    esquece_teclas(texto)
    return texto


class Janela:
    """Cuts a screen's body to the terminal's height.

    The header and the key bar always stay; the middle shows a slice, and a
    line says which slice it is and how to see the rest. The position is saved
    per screen: returning to a screen returns to where you were.
    """

    def __init__(self) -> None:
        self.inicio: dict[int, int] = {}
        self.fim: dict[int, bool] = {}

    def corta(self, ecra_id: int, corpo: list[str], cabem: int,
              indicador) -> tuple[list[str], bool]:
        """The slice of the body that fits, and whether there was more than that.

        `indicador(first, last, total)` returns the line that says where you
        are; it takes one of the lines that fit.
        """
        if cabem < 3 or len(corpo) <= cabem:
            self.inicio.pop(ecra_id, None)
            self.fim[ecra_id] = True
            return corpo, False
        visiveis = cabem - 1
        inicio = self.inicio.get(ecra_id, 0)
        inicio = max(0, min(inicio, len(corpo) - visiveis))
        self.inicio[ecra_id] = inicio
        fatia = corpo[inicio:inicio + visiveis]
        fim = min(inicio + visiveis, len(corpo))
        self.fim[ecra_id] = fim >= len(corpo)
        return fatia + [indicador(inicio + 1, fim, len(corpo))], True

    def no_fim(self, ecra_id: int) -> bool:
        """Whether the shown slice is already the last (or there was no cut)."""
        return self.fim.get(ecra_id, True)

    def no_topo(self, ecra_id: int) -> bool:
        return self.inicio.get(ecra_id, 0) == 0

    def avanca(self, ecra_id: int, passo: int) -> None:
        self.inicio[ecra_id] = self.inicio.get(ecra_id, 0) + passo

    def recua(self, ecra_id: int, passo: int) -> None:
        self.inicio[ecra_id] = max(0, self.inicio.get(ecra_id, 0) - passo)

    def mostra(self, ecra_id: int, linha: int, cabem: int) -> None:
        """Scrolls the minimum for the body's `linha` to come into view.

        The arrow cursor can go below what fits; without this, it stayed
        hidden beneath the cut."""
        visiveis = cabem - 1
        if visiveis < 1:
            return
        inicio = self.inicio.get(ecra_id, 0)
        if linha < inicio:
            self.inicio[ecra_id] = linha
        elif linha >= inicio + visiveis:
            self.inicio[ecra_id] = linha - visiveis + 1


# ---------------------------------------------------------------------------
#  Arrows
# ---------------------------------------------------------------------------

#: What `le_tecla` returns for keys that are not text. They are their own
#: objects and not strings, so no typed text is confused with them.
class Seta(str):
    __slots__ = ()


CIMA, BAIXO = Seta("cima"), Seta("baixo")
ESQUERDA, DIREITA = Seta("esquerda"), Seta("direita")
PAG_CIMA, PAG_BAIXO = Seta("pag_cima"), Seta("pag_baixo")
ESCAPE = Seta("escape")

_SEQUENCIAS = {
    "[A": CIMA, "[B": BAIXO, "[C": DIREITA, "[D": ESQUERDA,
    "OA": CIMA, "OB": BAIXO, "OC": DIREITA, "OD": ESQUERDA,
    "[5~": PAG_CIMA, "[6~": PAG_BAIXO,
}


def _resto_da_sequencia(fd: int) -> str:
    """What comes after the ESC, if it comes right away (an arrow arrives all at
    once; an ESC pressed by hand arrives alone)."""
    import os
    import select

    lido = ""
    while select.select([fd], [], [], 0.03)[0]:
        lido += os.read(fd, 1).decode("ascii", "replace")
        if lido and (lido[-1].isalpha() or lido[-1] == "~") \
                and len(lido) >= 2:
            break
    return lido


def ha_setas() -> bool:
    """Whether keys can be read one by one: a terminal with `termios` (not on
    Windows). Without that, everything is still read line by line."""
    try:
        import termios  # noqa: F401
        import tty  # noqa: F401
    except ImportError:
        return False
    return interativo()


def le_tecla(prompt: str) -> str | None:
    """Reads one key at a time: the arrows come right away, the rest as a line.

    The menu screens respond to the arrows without enter; but `12`, `/pipe` or
    `v` are still typed and ended with enter, with echo and backspace, as on a
    normal line. Only on a real terminal: outside one, `le` is used.
    `None` when the person closes the input (Ctrl-D on an empty line).
    """
    import codecs
    import os
    import termios
    import tty

    fd = sys.stdin.fileno()
    antes = termios.tcgetattr(fd)
    sys.stdout.write(prompt)
    sys.stdout.flush()
    texto = ""
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    try:
        tty.setcbreak(fd)
        while True:
            byte = os.read(fd, 1)
            if not byte:
                return None
            if byte == b"\x1b":
                seq = _resto_da_sequencia(fd)
                seta = _SEQUENCIAS.get(seq) if seq else ESCAPE
                if seta is None:
                    continue
                if texto and seta is not ESCAPE:
                    continue  # mid-typing, the arrows do not navigate
                if seta is ESCAPE and texto:
                    #: Esc mid-typing erases what was typed.
                    sys.stdout.write("\b \b" * len(texto))
                    texto = ""
                    sys.stdout.flush()
                    continue
                sys.stdout.write("\n")
                return seta
            if byte in (b"\r", b"\n"):
                sys.stdout.write("\n")
                return texto
            if byte in (b"\x7f", b"\x08"):
                if texto:
                    texto = texto[:-1]
                    sys.stdout.write("\b \b")
                    sys.stdout.flush()
                continue
            if byte == b"\x03":
                raise KeyboardInterrupt
            if byte == b"\x04":
                if not texto:
                    sys.stdout.write("\n")
                    return None
                continue
            if byte == b"\x15":  # Ctrl-U: erase the line
                sys.stdout.write("\b \b" * len(texto))
                texto = ""
                sys.stdout.flush()
                continue
            caracter = decoder.decode(byte)
            if caracter and caracter.isprintable():
                texto += caracter
                sys.stdout.write(caracter)
                sys.stdout.flush()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, antes)
