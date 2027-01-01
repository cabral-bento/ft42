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
- **The height**: a screen that does not fit the window is cut, and `n`/`p`
  show the rest. Without this, anything past the height scrolled off the top.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
from pathlib import Path

from ..core.progress import PASTA as _PASTA  # noqa: E402

HISTORICO = _PASTA / "historico"
#: How many entries are kept. Enough for a week of exercises.
TAMANHO_HISTORICO = 1000

ENTRAR = "\x1b[?1049h\x1b[H"
SAIR = "\x1b[0m\x1b[?1049l"
LIMPAR = "\x1b[H\x1b[2J"
#: What a program that died halfway leaves behind: colours, a hidden cursor, and
#: the mouse and the paste arriving as text.
REPOR = ("\x1b[0m\x1b[?25h\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1006l"
         "\x1b[?2004l")

_ANSI = re.compile(r"(\x1b\[[0-9;]*m)")


def interativo() -> bool:
    """Whether there is a person on the other side: input and output on a terminal."""
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def altura() -> int:
    return shutil.get_terminal_size((80, 24)).lines


def colunas() -> int:
    return shutil.get_terminal_size((80, 24)).columns


class Ecra:
    """Opens and closes the application screen. Used with `with`.

    The `__exit__` always runs — Ctrl-C, an error, or a normal exit — so the
    terminal never gets stuck in the alternate screen.
    """

    aberto = False
    """Whether the alternate screen is open. Of the class: there is only one
    terminal."""

    def __init__(self, ativo: bool) -> None:
        self.ativo = ativo
        self.readline = None

    def __enter__(self) -> "Ecra":
        if self.ativo:
            sys.stdout.write(ENTRAR)
            sys.stdout.flush()
            Ecra.aberto = True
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
            Ecra.aberto = False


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
    """A single-letter key (`b`, `1`, `n`) does not go to the history.

    The up arrow is for going back to an answer or a search, not for scrolling
    through fifty `b` and `enter`. Nor is the same line saved twice in a row.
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


def descarta_teclas() -> None:
    """Throws away what was typed and not read yet.

    For after something slow: an impatient enter during a correction is not
    another answer.
    """
    try:
        import termios
    except ImportError:
        return
    try:
        termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
    except (OSError, ValueError, AttributeError, termios.error):
        pass  # the input is not a terminal


def le(prompt: str) -> str | None:
    """Reads a line. `None` when the person interrupts (Ctrl-C or Ctrl-D)."""
    try:
        texto = input(prompt_para_readline(prompt) if interativo() else prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    esquece_teclas(texto)
    return texto


class Segue(str):
    """A row that goes on from the one above it, which is full. Written with no
    newline in between, the terminal knows they are one line, and copies one."""

    antes: str = ""


def dobra(linha: str, colunas: int) -> list[str]:
    """The rows a line takes on a terminal with this many columns.

    Code does not reflow, and a line wider than the terminal takes two rows.
    The cut counts lines: the rows nobody counted pushed the top of the screen
    out of sight, and scrolling never showed them.
    """
    from .screen import char_width

    partes, coluna, cheias = [""], 0, set()
    for pedaco in _ANSI.split(linha):
        if pedaco.startswith("\x1b"):
            partes[-1] += pedaco
            continue
        for ch in pedaco:
            largura = char_width(ch)
            if ch == "\t":
                largura = min(8 - coluna % 8, max(1, colunas - coluna))
                ch = " " * largura
            if coluna + largura > colunas:
                #: A wide letter that did not fit leaves a hole in the row.
                if coluna == colunas:
                    cheias.add(len(partes))
                partes.append("")
                coluna = 0
            partes[-1] += ch
            coluna += largura
    for n in sorted(cheias):
        partes[n] = Segue(partes[n])
        partes[n].antes = partes[n - 1]
    return partes


class Janela:
    """Cuts a screen's body to the terminal's height.

    The header and the key bar always stay; the middle shows a slice, and a
    line says which slice it is. The position is saved per screen: returning to
    a screen returns to where you were.
    """

    def __init__(self) -> None:
        self.inicio: dict[int, int] = {}
        #: What was last shown: first line, the one after the last, and total.
        self.vista: dict[int, tuple[int, int, int]] = {}
        #: Where the next slice has to **end**, when going up. How many lines
        #: fit is only known on drawing it: a message in the footer takes some.
        self.acaba: dict[int, int] = {}

    def corta(self, ecra_id: int, corpo: list[str], cabem: int
              ) -> tuple[list[str], bool]:
        """The slice of the body that fits, and whether there was more than that."""
        acaba = self.acaba.pop(ecra_id, None)
        total = len(corpo)
        if cabem < 3 or total <= cabem:
            self.inicio.pop(ecra_id, None)
            self.vista[ecra_id] = (0, total, total)
            return corpo, False
        visiveis = cabem
        inicio = (self.inicio.get(ecra_id, 0) if acaba is None
                  else acaba - visiveis)
        inicio = max(0, min(inicio, total - visiveis))
        fim = inicio + visiveis
        self.inicio[ecra_id] = inicio
        self.vista[ecra_id] = (inicio, fim, total)
        return corpo[inicio:fim], True

    def no_fim(self, ecra_id: int) -> bool:
        """Whether the shown slice is already the last (or there was no cut)."""
        _, fim, total = self.vista.get(ecra_id, (0, 0, 0))
        return fim >= total

    def no_topo(self, ecra_id: int) -> bool:
        return self.inicio.get(ecra_id, 0) == 0

    def avanca(self, ecra_id: int, passo: int) -> None:
        self.inicio[ecra_id] = self.inicio.get(ecra_id, 0) + passo

    def recua(self, ecra_id: int, passo: int) -> None:
        self.inicio[ecra_id] = max(0, self.inicio.get(ecra_id, 0) - passo)

    def pagina_abaixo(self, ecra_id: int) -> None:
        """The next slice starts on the line after the last one shown."""
        self.inicio[ecra_id] = self.vista[ecra_id][1]

    def pagina_acima(self, ecra_id: int) -> None:
        """The next slice ends on the line before the first one shown."""
        self.acaba[ecra_id] = self.vista[ecra_id][0]

    def ao_topo(self, ecra_id: int) -> None:
        self.inicio.pop(ecra_id, None)
        self.acaba.pop(ecra_id, None)

    def ao_fim(self, ecra_id: int) -> None:
        self.acaba[ecra_id] = sys.maxsize

    def esquece(self, vivos: set[int]) -> None:
        """Drops the screens that left the stack.

        The key is `id(screen)`, which Python gives again to another object: a
        new screen opened where an old one had been left.
        """
        for guardado in (self.inicio, self.vista, self.acaba):
            for ecra_id in guardado.keys() - vivos:
                del guardado[ecra_id]

    def mostra(self, ecra_id: int, linha: int, cabem: int) -> None:
        """Scrolls the minimum for the body's `linha` to come into view.

        The arrow cursor can go below what fits; without this, it stayed
        hidden beneath the cut."""
        visiveis = cabem
        if visiveis < 1:
            return
        inicio = self.inicio.get(ecra_id, 0)
        if linha < inicio:
            self.inicio[ecra_id] = linha
        elif linha >= inicio + visiveis:
            self.inicio[ecra_id] = linha - visiveis + 1


# ---------------------------------------------------------------------------
#  The editor
# ---------------------------------------------------------------------------


def editor() -> tuple[str, ...] | None:
    """The command of the person's editor, or `None` when there is not one.

    `$VISUAL`, `$EDITOR`, and only then the usual ones, first the one that
    says on the screen how to leave it. What does not exist or
    does not read as a command is skipped: the key bar names the one that is
    left, so a typo is seen before it matters.
    """
    for valor in (os.environ.get("VISUAL", ""), os.environ.get("EDITOR", ""),
                  "nano", "vim", "vi"):
        try:
            partes = shlex.split(valor)
        except ValueError:  # a quote that never closes
            continue
        caminho = shutil.which(partes[0]) if partes else None
        if caminho:
            #: Absolute: it runs in the answer's folder and not in this one.
            return (os.path.abspath(caminho), *partes[1:])
    return None


def edita(comando: tuple[str, ...], alvo: Path, aviso: str = "") -> int:
    """Lends the terminal to the editor and waits for it. Returns its exit code.

    The editor stays in ft42's process group, so Ctrl-Z stops both and `fg`
    brings both back. A Ctrl-C typed there also reaches ft42, which has to
    outlive it: with a function that does nothing, because an ignored signal
    would be ignored by the editor too.

    `aviso` is what stays in sight while it is open, and it is for the ones that
    open a window elsewhere: `vim` and `nano` draw over it. It goes on the
    alternate screen, which stays open, so that nothing is left on the terminal.

    An `OSError` is the editor not starting. Whatever happens, the terminal
    comes back as it was lent.
    """
    modo = _modo()
    antes = {s: signal.signal(s, lambda *_: None)
             for s in (signal.SIGINT, signal.SIGQUIT)}
    #: The window closed: the editor hears it too, and saves what it can. ft42
    #: would kill it before that on its own way out (`cli.fecha_com_ordem`).
    antes |= {s: signal.signal(s, signal.SIG_DFL)
              for s in (signal.SIGHUP, signal.SIGTERM)
              if callable(signal.getsignal(s))}
    codigo = -1
    try:
        sys.stdout.write(("\x1b[0m" + LIMPAR if Ecra.aberto else "")
                         + aviso + "\n")
        sys.stdout.flush()
        #: The environment goes explicitly: `readline` puts the size of the
        #: window in the inherited one, and `nano` believed it after a resize.
        codigo = subprocess.call([*comando, str(alvo)], cwd=alvo.parent,
                                 env=dict(os.environ))
    finally:
        _repoe_o_modo(modo)
        #: An editor that died did not leave its own alternate screen.
        sys.stdout.write((SAIR if codigo else "") + REPOR
                         + (ENTRAR if Ecra.aberto else ""))
        sys.stdout.flush()
        for sinal, quem in antes.items():
            signal.signal(sinal, quem or signal.SIG_DFL)
    return codigo


def _modo() -> list | None:
    import termios

    try:
        return termios.tcgetattr(sys.stdin.fileno())
    except (OSError, ValueError, AttributeError, termios.error):
        return None  # the input is not a terminal


def _repoe_o_modo(modo: list | None) -> None:
    """Puts the mode back, and drops what was typed and nobody read."""
    if modo is None:
        return
    import termios

    try:
        termios.tcsetattr(sys.stdin.fileno(), termios.TCSAFLUSH, modo)
    except (OSError, ValueError, termios.error):
        pass  # the terminal is gone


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
    `b` are still typed and ended with enter, with echo and backspace, as on a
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
