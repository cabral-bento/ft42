"""A 24x80 terminal for the screen tests: what the person sees, nothing more.

Output in a pipe shows every line ft42 wrote, including the ones that scrolled
off the top or were cut. A test that reads it proves nothing about the screen.
Three pieces, standard library only:

- `Vt`: the emulator. It takes what a program writes and says what is visible.
- `Sessao`: a real process on a real pseudo-terminal. `ft42(...)` opens one with
  the command from this repository.
- `desenha`: the real `app._run` loop in this process, for the tests that go
  through hundreds of screens.

`Vt.onde(text)` looks for the text **inside one line**: a path split in two is
not a path anyone can copy.
"""

from __future__ import annotations

import codecs
import contextlib
import io
import os
import pty
import re
import select
import signal
import struct
import sys
import time
import unicodedata
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
#: ft42's prompt, alone on its line: the screen is drawn and waits for a key.
PROMPT = "  >"

_SEQUENCIA = re.compile(
    r"\x1b(?:\[([0-9;?]*)([@-~])|\][^\x07\x1b]*(?:\x07|\x1b\\)"
    r"|[()][A-Z0-9]|[=>])")
#: A sequence cut in half by the end of a read: the rest comes in the next one.
_INCOMPLETA = re.compile(r"\x1b(?:\[[0-9;?]*|\][^\x07\x1b]*\x1b?|[()])?\Z")
#: Modes that do not change what is drawn: cursor keys, blinking and hidden
#: cursor, meta key, mouse, bracketed paste.
_MODOS_SEM_EFEITO = {"?1", "?12", "?25", "?1000", "?1002", "?1003", "?1006",
                     "?1034", "?2004"}


class Vt:
    """The screen of a terminal, fed with what a program writes.

    It knows the sequences ft42, `bash` and `git` use. Any other one is an
    error, because guessing would make the emulator show what a terminal does
    not.
    """

    def __init__(self, cols: int = 80, rows: int = 24) -> None:
        self.cols, self.rows = cols, rows
        self.grelha = self._vazia()
        #: `x == cols` is the terminal's «pending wrap»: the line is full, and
        #: it only breaks if another character comes.
        self.x = self.y = 0
        #: Lines lost off the top since the screen was last cleared.
        self.rolou = 0
        self._resto = ""
        self._normal: tuple | None = None

    def _vazia(self) -> list[list[str]]:
        return [[" "] * self.cols for _ in range(self.rows)]

    # -- what is visible ----------------------------------------------------

    def linhas(self) -> list[str]:
        return ["".join(linha).rstrip() for linha in self.grelha]

    def linha_do_cursor(self) -> str:
        return self.linhas()[self.y]

    def onde(self, texto: str) -> int:
        """The visible line (from 1) that has the whole text, or 0."""
        return next((n for n, linha in enumerate(self.linhas(), 1)
                     if texto in linha), 0)

    def copia(self) -> "Vt":
        outro = Vt(self.cols, self.rows)
        outro.grelha = [list(linha) for linha in self.grelha]
        outro.x, outro.y, outro.rolou = self.x, self.y, self.rolou
        return outro

    # -- what arrives -------------------------------------------------------

    def escreve(self, texto: str) -> None:
        texto, self._resto = self._resto + texto, ""
        i = 0
        while i < len(texto):
            if texto[i] != "\x1b":
                self._caracter(texto[i])
                i += 1
                continue
            m = _SEQUENCIA.match(texto, i)
            if m is None:
                if _INCOMPLETA.match(texto, i):
                    self._resto = texto[i:]
                    return
                raise ValueError(f"unknown sequence: {texto[i:i + 12]!r}")
            i = m.end()
            if m.group(2):
                self._controlo(m.group(1), m.group(2))

    def _controlo(self, args: str, final: str) -> None:
        if final == "m":
            return
        if final in "hl":
            for modo in args.lstrip("?").split(";"):
                self._modo("?" * args.startswith("?") + modo, final == "h")
            return
        if not re.fullmatch(r"[0-9;]*", args) or final not in "HJKABCDG":
            raise ValueError(f"unknown sequence: ESC [ {args} {final}")
        valores = [int(v or 0) for v in args.split(";")]
        n = max(1, valores[0])
        coluna = min(self.x, self.cols - 1)
        if final == "H":
            self.y = min(n, self.rows) - 1
            self.x = min(max(1, (valores + [1])[1]), self.cols) - 1
        elif final == "J":
            self._apaga_ecra(valores[0], coluna)
        elif final == "K":
            de, ate = ((coluna, self.cols), (0, coluna + 1),
                       (0, self.cols))[valores[0]]
            self.grelha[self.y][de:ate] = [" "] * (ate - de)
        elif final == "A":
            self.y = max(0, self.y - n)
        elif final == "B":
            self.y = min(self.rows - 1, self.y + n)
        elif final == "C":
            self.x = min(self.cols - 1, coluna + n)
        elif final == "D":
            self.x = max(0, coluna - n)
        elif final == "G":
            self.x = min(n, self.cols) - 1

    def _apaga_ecra(self, que_parte: int, coluna: int) -> None:
        if que_parte == 3:
            return  # only the scrollback, which nobody is seeing
        if que_parte == 2:
            self.grelha = self._vazia()
            self.rolou = 0
            return
        linha = self.grelha[self.y]
        if que_parte == 0:
            linha[coluna:] = [" "] * (self.cols - coluna)
            resto = range(self.y + 1, self.rows)
        else:
            linha[:coluna + 1] = [" "] * (coluna + 1)
            resto = range(self.y)
        for y in resto:
            self.grelha[y] = [" "] * self.cols

    def _modo(self, modo: str, liga: bool) -> None:
        if modo in _MODOS_SEM_EFEITO:
            return
        if modo != "?1049":
            raise ValueError(f"unknown mode: {modo}")
        #: The alternate screen: on exit, the terminal comes back as it was.
        if liga and self._normal is None:
            self._normal = (self.grelha, self.x, self.y, self.rolou)
            self.grelha, self.rolou = self._vazia(), 0
        elif not liga and self._normal is not None:
            self.grelha, self.x, self.y, self.rolou = self._normal
            self._normal = None

    def _caracter(self, ch: str) -> None:
        if ch == "\r":
            self.x = 0
        elif ch == "\n":
            self._desce()
        elif ch == "\b":
            self.x = max(0, min(self.x, self.cols - 1) - 1)
        elif ch == "\t":
            self.x = min(self.cols - 1, (self.x // 8 + 1) * 8)
        elif ch in "\x00\x07":
            pass
        elif unicodedata.category(ch) == "Cc":
            raise ValueError(f"unknown control character: {ch!r}")
        elif unicodedata.category(ch) in ("Mn", "Me", "Cf"):
            #: An accent on its own joins the letter before it.
            if self.x:
                self.grelha[self.y][self.x - 1] += ch
        else:
            largura = 2 if unicodedata.east_asian_width(ch) in "WF" else 1
            if self.x + largura > self.cols:
                self.x = 0
                self._desce()
            self.grelha[self.y][self.x] = ch
            if largura == 2:
                self.grelha[self.y][self.x + 1] = ""
            self.x += largura

    def _desce(self) -> None:
        if self.y < self.rows - 1:
            self.y += 1
            return
        self.grelha.pop(0)
        self.grelha.append([" "] * self.cols)
        self.rolou += 1


class Sessao:
    """A process on a pseudo-terminal of its own, with the size already set.

    The size is set in the child **before** the `exec`: set from outside, the
    program could read it too early and draw for another one.
    """

    def __init__(self, *argv, env: dict | None = None, cwd=None,
                 cols: int = 80, rows: int = 24) -> None:
        self.vt = Vt(cols, rows)
        #: Everything it wrote, for what is no longer on the screen.
        self.bruto = ""
        self.vivo = True
        self._estado: int | None = None
        self._descodifica = codecs.getincrementaldecoder("utf-8")("replace")
        argv = [str(a) for a in argv]
        ambiente = dict(os.environ if env is None else env)
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            try:
                import fcntl
                import termios

                fcntl.ioctl(0, termios.TIOCSWINSZ,
                            struct.pack("HHHH", rows, cols, 0, 0))
                #: A terminal hands them over like this. A suite started in the
                #: background has them ignored, and the program would too.
                for sinal in (signal.SIGINT, signal.SIGQUIT):
                    signal.signal(sinal, signal.SIG_DFL)
                if cwd is not None:
                    os.chdir(cwd)
                os.execvpe(argv[0], argv, ambiente)
            finally:
                os._exit(127)

    def __enter__(self) -> "Sessao":
        return self

    def __exit__(self, *_exc) -> None:
        self.fecha()

    def _tecla_a_tecla(self) -> bool:
        """Whether the program already reads key by key.

        ft42 shows the prompt and only then changes the terminal, which throws
        away what was typed before. A key sent in between would be lost.
        """
        import termios

        try:
            return not termios.tcgetattr(self.fd)[3] & termios.ICANON
        except termios.error:
            return False

    def le(self, pronto=None, limite: float = 30,
           calma: float = 0.25) -> bool:
        """Reads until the prompt is back. `False` when the program ended.

        `pronto(vt)` says when the screen is complete; without it, it is when
        ft42's prompt is alone on the cursor's line. Never a fixed sleep.
        `calma` is how long nothing else may come: 0 for what is only on the
        screen for a moment.
        """
        pronto = pronto or (lambda vt: vt.linha_do_cursor() == PROMPT)
        fim = time.monotonic() + limite
        chegou = False
        while time.monotonic() < fim:
            ha = chegou and pronto(self.vt)
            espera = (0.005 if ha and self._tecla_a_tecla()
                      else calma if ha else 0.25)
            if not select.select([self.fd], [], [], espera)[0]:
                if ha:
                    return True
                continue
            try:
                dados = os.read(self.fd, 65536)
            except OSError:  # Linux: the other side closed
                dados = b""
            if not dados:
                self.vivo = False
                return False
            chegou = True
            texto = self._descodifica.decode(dados)
            self.bruto += texto
            self.vt.escreve(texto)
        raise TimeoutError("no prompt; the screen has:\n"
                           + "\n".join(self.vt.linhas()))

    def envia(self, texto: str) -> None:
        """Types, without waiting for the answer."""
        os.write(self.fd, texto.encode())

    def tecla(self, texto: str, **como) -> bool:
        self.envia(texto)
        return self.le(**como)

    def linha(self, texto: str = "", **como) -> bool:
        return self.tecla(texto + "\r", **como)

    def fecha(self) -> int:
        """Closes the terminal and returns the exit code (negative: signal)."""
        if self._estado is not None:
            return self._estado
        os.close(self.fd)  # hangs up: the program gets a SIGHUP
        fim = time.monotonic() + 1
        while True:
            pid, estado = os.waitpid(self.pid, os.WNOHANG)
            if pid:
                break
            if time.monotonic() > fim:
                os.kill(self.pid, signal.SIGKILL)
            time.sleep(0.01)
        self.vivo = False
        self._estado = os.waitstatus_to_exitcode(estado)
        return self._estado


def ft42(*args, home, extra: dict | None = None, **como) -> Sessao:
    """This repository's ft42 on a pseudo-terminal, with `home` as its home.

    `FT42_DIR` and `FT42_WORK` leave the environment, so that everything it
    stores goes there.
    """
    fora = ("COLUMNS", "LINES", "FT42_DIR", "FT42_WORK", "NO_COLOR")
    env = {k: v for k, v in os.environ.items() if k not in fora}
    env.update(HOME=str(home), TERM="xterm-256color",
               PYTHONDONTWRITEBYTECODE="1", **(extra or {}))
    return Sessao(sys.executable, RAIZ / "bin" / "ft42", *args, env=env,
                  **como)


def caminho(vt) -> str:
    """Where the screen says the person is, without the count beside it."""
    return re.split(r"\s{2,}", vt.linhas()[0].strip())[0]


def quadro(ctx, ecra):
    """The canvas of one screen, with its top and its band, and no loop."""
    from ft42 import app
    from ft42.ui import nav, screens

    stack, canvas = nav.Stack(screens.Home()), ctx.canvas()
    if not isinstance(ecra, screens.Home):
        stack.push(ecra)
    app._abre_o_ecra(ctx, canvas, stack, None)
    ecra.draw(ctx, canvas)
    return canvas


def desenha(ctx, ecra, teclas=(), mensagem: str = "",
            cols: int = 80, rows: int = 24) -> list[Vt]:
    """Runs the application loop in this process and returns what was seen.

    One `Vt` for each time it stopped to ask for a key: the first is the screen
    as it opens, and each of `teclas` gives one more. When they run out, the
    input closes. A function among them runs while the screen before it waits:
    it is what another terminal, or the clock, does meanwhile.

    An answer that takes several lines ends at its first: the empty line after
    it is given here. More than one is proved with `Sessao`.

    It takes milliseconds where a process takes a tenth of a second; what
    depends on the terminal itself is proved with `Sessao`.
    """
    from ft42 import app
    from ft42.ui import exercicio, terminal

    vt, saida, fila, vistos = Vt(cols, rows), io.StringIO(), list(teclas), []

    def le(prompt: str, *_):
        vt.escreve((saida.getvalue() + prompt).replace("\n", "\r\n"))
        saida.seek(0)
        saida.truncate()
        vistos.append(vt.copia())
        while fila and callable(fila[0]):
            fila.pop(0)()
        if not fila:
            return None
        tecla = fila.pop(0)
        eco = "" if isinstance(tecla, terminal.Seta) else tecla
        vt.escreve(eco + "\r\n")
        return tecla

    with mock.patch.dict(os.environ, COLUMNS=str(cols), LINES=str(rows)), \
            mock.patch.object(app, "ask", le), \
            mock.patch.object(terminal, "le_tecla", le), \
            mock.patch.object(exercicio, "_le_linha", lambda _: ""), \
            mock.patch.object(terminal, "interativo", lambda: True), \
            contextlib.redirect_stdout(saida):
        ctx.message = mensagem
        app._run(ctx, ecra, True, True)
    return vistos
