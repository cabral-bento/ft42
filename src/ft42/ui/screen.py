"""Screen drawing: width, colours, frame, breadcrumbs and key bar.

Everything drawn goes through here, so the screens do not have to think about
widths or colours. The subtle part is the width: `len()` lies.
"""

from __future__ import annotations

import itertools
import os
import re
import shlex
import shutil
import sys
import textwrap
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from ..core.idioma import L
from .tema import SIMPLES, Tema, codigos, quantas_cores

MIN_WIDTH = 40
MAX_WIDTH = 78
#: What comes before a name in a list: the sign and the number.
MARGEM = 8


# ---------------------------------------------------------------------------
#  Display width
# ---------------------------------------------------------------------------


def char_width(char: str) -> int:
    """Columns a character takes in the terminal.

    `len()` counts code points, not columns, and gets it wrong two ways:

    - a combining accent (the `~` of `ã` in NFD) is a code point but takes zero
      columns, because it is drawn over the previous letter;
    - a wide emoji (such as U+1F512, a lock) is one code point but takes two columns.

    With `len()`, any frame containing accents or emoji comes out crooked. It is
    the plan's N4 risk, and it had already shown up in practice.
    """
    if unicodedata.combining(char):
        return 0
    category = unicodedata.category(char)
    if category in ("Mn", "Me", "Cf"):
        return 0
    if category == "Cc":
        return 0
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return 2
    # The pictographic emoji fall outside Unicode's "wide" categories but
    # nearly all terminals draw them two columns wide.
    code = ord(char)
    if (
        0x1F300 <= code <= 0x1FAFF
        or 0x1F000 <= code <= 0x1F0FF
        # The 2600–27BF block mixes width-1 symbols (✔ ✘ ✓) with width-2
        # emoji, so the width-1 ones are listed explicitly.
        or (0x2600 <= code <= 0x27BF and code not in (0x2713, 0x2714, 0x2718))
    ):
        return 2
    return 1


def display_width(text: str) -> int:
    """Columns the text takes, ignoring the ANSI escape codes."""
    total = 0
    index = 0
    length = len(text)
    while index < length:
        if text[index] == "\x1b":
            # Skips the whole escape sequence: \x1b[...m
            end = text.find("m", index)
            index = length if end == -1 else end + 1
            continue
        total += char_width(text[index])
        index += 1
    return total


def _curto(caminho) -> str:
    """A path as it is typed in a shell: the home as `~`, which makes it fit on
    a line, and quotes when it has spaces."""
    texto, casa = str(caminho), str(Path.home())
    if texto.startswith(casa + "/"):
        return "~/" + shlex.quote(texto[len(casa) + 1:])
    return shlex.quote(texto)


def torna_visivel(texto: str) -> str:
    """Replaces control characters with their escaped form, apart from the tab.

    A student's output (or someone else's project's) is embedded in a finding's
    evidence and written to the terminal. A `\\x1b[2J` cleared the screen, a
    `\\x1b]0;...` changed the title, a `\\r` rewrote the line: a test program
    injected sequences into the terminal of whoever viewed the diff. Here, each
    control character (C0, DEL and C1) becomes visible text (`\\x1b`, `\\r`,
    ...), as `repr` already did in the Python engine. The tab stays, which is
    harmless and helps reading.
    """
    saida: list[str] = []
    for ch in texto:
        codigo = ord(ch)
        if ch == "\t" or ch == "\n":
            saida.append(ch)
        elif codigo < 0x20 or codigo == 0x7F or 0x80 <= codigo <= 0x9F:
            saida.append(repr(ch)[1:-1])
        else:
            saida.append(ch)
    return "".join(saida)


def truncate(text: str, limit: int, ellipsis: str = "…") -> str:
    """Cuts the text to `limit` columns, measuring for real.

    A colour code takes no column and stays whole, also after the cut: what was
    turned on is turned off.
    """
    if display_width(text) <= limit:
        return text
    room = limit - display_width(ellipsis)
    out: list[str] = []
    cut = False
    for parte in re.split(r"(\x1b[^m]*m)", text):
        if parte.startswith("\x1b"):
            out.append(parte)
            continue
        for char in "" if cut else parte:
            room -= char_width(char)
            if room < 0:
                cut = True
                out.append(ellipsis)
                break
            out.append(char)
    return "".join(out)


def pad(text: str, width: int, align: str = "left") -> str:
    """Pads the text to `width` columns, measuring for real."""
    gap = width - display_width(text)
    if gap <= 0:
        return text
    if align == "right":
        return " " * gap + text
    if align == "center":
        left = gap // 2
        return " " * left + text + " " * (gap - left)
    return text + " " * gap


# ---------------------------------------------------------------------------
#  Colours
# ---------------------------------------------------------------------------


#: The mark a line starts with, and the rest of it.
_MARCA = re.compile(r"(\s*[^A-Za-z0-9À-ÿ\s]+(?=\s|$))?(.*)", re.DOTALL)


class Palette:
    """Colours, which turn themselves off when there is no terminal.

    Colour is never the only difference between two states — there is always a
    symbol or a word saying the same. It is the N5 risk.
    """

    def __init__(self, enabled: bool | None = None) -> None:
        if enabled is None:
            enabled = sys.stdout.isatty() and "NO_COLOR" not in os.environ \
                and os.environ.get("TERM") != "dumb"
        self.enabled = enabled
        self.veste("terminal")

    def veste(self, nome: str) -> None:
        """Puts on the colours of a theme. Only on the application screen:
        elsewhere the background is the terminal's, and stays so."""
        base, self.codigos = codigos(nome, quantas_cores())
        self.base = f"\x1b[0;{base}m" if base and self.enabled else ""
        """What every line is written on; empty when nothing is painted."""

    def _wrap(self, code: str, text: str) -> str:
        if not (self.enabled and code):
            return text
        return f"\x1b[{code}m{text}{self.base or chr(27) + '[0m'}"

    def _papel(self, papel: str, t: str) -> str:
        """Text that says something with its colour.

        On a background that is not ours, the mark takes the colour and the
        words go in bold: red on most terminals is below the contrast that text
        needs (2.1 to 3.5, for a minimum of 4.5), and yellow on a white one is
        worse. Bold is in the colour the person reads with.
        """
        codigo = self.codigos[papel]
        if self.base or not self.enabled:
            return self._wrap(codigo, t)
        negrito, fim = "\x1b[1m", "\x1b[0m"
        if t.startswith(negrito) and t.endswith(fim):
            t = t[len(negrito):-len(fim)]
        if not any(ch.isalnum() for ch in t):
            return self._wrap(codigo, t)
        marca, palavras = _MARCA.match(t).groups()
        return (self._wrap(codigo, marca) if marca else "") \
            + self._wrap("1", palavras)

    def bold(self, t: str) -> str:
        return self._wrap("1", t)

    def dim(self, t: str) -> str:
        return self._wrap(self.codigos["detalhe"], t)

    grey = dim

    def green(self, t: str) -> str:
        return self._papel("certo", t)

    def red(self, t: str) -> str:
        return self._papel("erro", t)

    def amber(self, t: str) -> str:
        return self._papel("aviso", t)

    def cyan(self, t: str) -> str:
        return self._papel("realce", t)

    def code(self, t: str) -> str:
        """Code and keys: always words, even when they are only symbols."""
        return self._wrap(self.codigos["aviso"] if self.base else "1", t)


# ---------------------------------------------------------------------------
#  Composing a screen
# ---------------------------------------------------------------------------


def terminal_width() -> int:
    """Usable width, between the minimum and the maximum.

    Handles narrow terminals and resizing, because it is measured at each draw
    and not stored. N3 risk.
    """
    columns = shutil.get_terminal_size((MAX_WIDTH, 24)).columns
    return max(MIN_WIDTH, min(columns, MAX_WIDTH))


#: A space that `textwrap` does not break. Used to keep a `` `code with
#: spaces` `` on a single line: the emphasis is rendered AFTER reflow (the ANSI
#: codes count zero columns and would fool the measurement), so a pair of
#: backticks split by the wrap stopped matching and the marks showed on screen.
_NAO_CORTA = "\u00a0"
#: And a hyphen: a command cut in the middle of a name cannot be copied.
_HIFEN = "\ue02d"
#: And a colour, while the text is wrapped: this character, and those after it.
_UMA_COR = 0xE100
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _protege_codigo(texto: str, largura: int) -> str:
    """Replaces what `textwrap` breaks at inside `` `...` ``. What does not
    fit on one line breaks at its spaces, or it would at any letter."""
    def inteiro(m) -> str:
        codigo = f"`{m.group(1).replace('-', _HIFEN)}`"
        #: With what is stuck to it: a full stop goes along to the next line.
        antes = texto[:m.start()].rpartition(" ")[2]
        depois = texto[m.end():].partition(" ")[0]
        if len(antes) + len(codigo) + len(depois) <= largura:
            codigo = codigo.replace(" ", _NAO_CORTA)
        return codigo

    return _CODE.sub(inteiro, texto)


#: The delimiters worth rebalancing when the wrap cuts them. The italic `*` is
#: left out on purpose: a loose asterisk in a sentence («2 * 3») would be read
#: as an opening, and the patch was worse than the problem.
_PARES = ("**", "`")


def _abertura_pendente(linha: str, pares: tuple[str, ...]) -> str:
    """Which delimiters stay open at the end of this line, in the order they
    opened: `"**"`, `` "`" `` or `` "**`" `` (code inside bold).

    Inside code everything is literal — including the `**` of `` `**kwargs` ``.
    The first version only tracked one delimiter at a time and, inside a bold,
    did not see the backticks: that `**` closed the bold, and the
    `python-funcoes` page showed `***args` and loose backticks on screen.
    """
    codigo = negrito = False
    indice = 0
    while indice < len(linha):
        if "`" in pares and linha[indice] == "`":
            codigo = not codigo
            indice += 1
        elif (not codigo and "**" in pares
              and linha.startswith("**", indice)):
            negrito = not negrito
            indice += 2
        else:
            indice += 1
    return ("**" if negrito else "") + ("`" if codigo else "")


def _fora_do_codigo(texto: str) -> str:
    return re.sub(r"`[^`]*`", "", texto)


def _equilibra(pedacos: list[str]) -> list[str]:
    """Closes and reopens the emphasis the wrap cut in half.

    The emphasis is rendered **after** reflow — the ANSI escape codes count zero
    columns and would fool the measurement — and it is rendered line by line. A
    `**like this**` that the wrap split had its opening on one line and its
    close on the other: neither matched, and the asterisks appeared raw on
    screen. It is what the `make/030` statement showed.

    It is only touched when the paragraph has the delimiter **in an even
    count**: that way a loose asterisk or backtick in the text stays as it is,
    instead of opening a pair that never existed. The `**` are counted outside
    the code.
    """
    texto = " ".join(pedacos)
    contagem = {"`": texto.count("`"),
                "**": _fora_do_codigo(texto).count("**")}
    pares = tuple(par for par in _PARES
                  if contagem[par] and contagem[par] % 2 == 0)
    if not pares:
        return pedacos
    saida: list[str] = []
    aberto = ""
    for pedaco in pedacos:
        linha = aberto + pedaco
        aberto = _abertura_pendente(linha, pares)
        #: It is closed in the reverse order of how it opened: the code before the bold.
        fecho = ("`" if aberto.endswith("`") else "") + \
            ("**" if aberto.startswith("**") else "")
        saida.append(linha + fecho)
    return saida


def _corta(linha: str, largura: int) -> str:
    """`truncate` for a line that still has its marks of emphasis."""
    cortada = truncate(linha, largura)
    aberto = _abertura_pendente(cortada, _PARES)
    if _abertura_pendente(linha, _PARES):
        return cortada  # it had a loose one before: it is text
    return cortada + aberto[::-1]


def linhas_por_verificar(faltas, largura: int, porque: bool = True,
                         arranjo: bool = True) -> list[str]:
    """What the grader did not check, as `ft42 project` writes it: what, why
    and what to do about it, under a heading. Nothing when nothing is missing.

    A script seen in two cases is said once.
    """
    textos = []
    for falta in faltas:
        texto = torna_visivel(falta.what)
        if falta.why and porque:
            texto += " — " + torna_visivel(falta.why)
        if falta.fix and arranjo:
            texto = f"{texto.rstrip('.')}. {torna_visivel(falta.fix)}"
        textos.append(texto)
    linhas = []
    for texto in dict.fromkeys(textos):
        for i, linha in enumerate(reflow(texto, largura - 1, "   ")):
            linhas.append((" " if i == 0 else "   ") + linha[3:])
    if linhas:
        linhas.insert(0, " " + L("ficou por verificar:", "not checked:",
                                 "reste à vérifier :"))
    return linhas


#: The temporary folder an answer ran in, which says nothing to who reads it.
PASTA_DE_CORRER = re.compile(
    r"[^\s\"'(:]*/ft42-[a-z]+-[^/\s]+/(?:(?:usr|trabalho)/)?")


def _o_que_fazer(achado) -> str:
    """The compiler's first warning, with its line; or what the grader says."""
    dito = next((linha for linha in achado.evidence.splitlines()
                 if "warning:" in linha), "")
    return PASTA_DE_CORRER.sub("", dito) or achado.fix or achado.why


def linhas_de_aviso(nome: str, achados, largura: int) -> list[str]:
    """What the grader has to say about an answer that passed (a forgotten
    `print`, a changed argument), with the exercise's name: it is read when the
    next one is already on the screen.

    Five lines at most, two each: the new statement has to stay in sight.
    """
    textos = dict.fromkeys(
        " ".join(torna_visivel(
            f"{nome}: {a.title.rstrip('.')}. {_o_que_fazer(a)}").split())
        for a in achados)
    linhas = []
    for texto in list(textos)[:2]:
        dela = reflow(texto, largura - 1, "   ")
        if len(dela) > 2:
            dela[1] = truncate(dela[1] + " " + dela[2].strip(), largura - 2)
            if not dela[1].endswith("…"):
                dela[1] += "…"
        linhas += [" ⚠ " + dela[0][3:], *dela[1:2]]
    mais = len(textos) - 2
    if mais > 0:
        linhas.append("   " + L(f"e mais {mais}", f"and {mais} more",
                                f"et {mais} de plus"))
    return linhas


def reflow(text: str, width: int, indent: str = "") -> list[str]:
    """Reflows the text, joining each paragraph before cutting it.

    Code lines, lists and tables pass intact. Reflowing line by line leaves the
    text choppy, which in a text that exists to teach is a serious defect.

    `textwrap` counts a colour as if it were text, and those of a theme are
    long: each one goes through it as a single character.
    """
    if "\x1b" in text:
        cores = list(dict.fromkeys(_ANSI.findall(text)))
        for n, cor in enumerate(cores):
            text = text.replace(cor, chr(_UMA_COR + n))
        linhas = reflow(text, width, indent)
        for n, cor in enumerate(cores):
            linhas = [li.replace(chr(_UMA_COR + n), cor) for li in linhas]
        return linhas
    #: `textwrap` counts `⚠` as one column, where some terminals use two.
    room = max(width - display_width(indent)
               - (display_width(text[:1]) - len(text[:1])), 20)
    out: list[str] = []
    paragraph: list[str] = []

    def item(line: str, marker: str) -> None:
        """A list item, wrapped with a hanging indent.

        Before it passed **intact** and a long item ran off the margin. Wrapping
        it as normal prose lost the indent and the continuation stuck to the
        margin, which makes a three-line item look like three items.
        """
        pendente = indent + " " * display_width(marker)
        espaco = max(width - display_width(pendente), 20)
        pedacos = _equilibra(
            textwrap.wrap(line[len(marker):].strip(), espaco) or [""])
        out.append(indent + marker + pedacos[0])
        out.extend(pendente + pedaco for pedaco in pedacos[1:])

    def flush() -> None:
        if paragraph:
            joined = _protege_codigo(" ".join(paragraph), room)
            out.extend(
                indent + line.replace(_NAO_CORTA, " ").replace(_HIFEN, "-")
                for line in _equilibra(textwrap.wrap(joined, room))
            )
            paragraph.clear()

    for line in text.strip("\n").split("\n"):
        stripped = line.lstrip()
        #: Code, tables, quotes and box-character drawings pass intact:
        #: wrapping them ruins them.
        verbatim = (
            line.startswith("    ")
            or stripped.startswith(("|", "#", ">", "└", "├", "│"))
        )
        #: Lists, on the contrary, wrap with a hanging indent.
        marcador = ""
        if stripped.startswith(("- ", "* ")):
            marcador = stripped[:2]
        elif stripped[:2].rstrip(".").isdigit() and stripped[1:2] in (".", ")"):
            marcador = stripped[:3] if stripped[2:3] == " " else stripped[:2]
        if not line.strip():
            flush()
            out.append("")
        elif verbatim:
            flush()
            out.append(indent + line)
        elif marcador:
            flush()
            item(stripped, marcador)
        else:
            paragraph.append(stripped)
    flush()
    return out


_BOLD = re.compile(r"\*\*(.+?)\*\*")
_CODE = re.compile(r"`([^`]+)`")


#: `*like this*`, but not a loose `*` nor the bold `**`, which already ran
#: before. As in markdown, the opening asterisk sticks to the next word and the
#: closing one to the previous: `2 * 3 * 4` in a sentence is not italic.
_ITALIC = re.compile(r"(?<!\*)\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*(?!\*)")

#: Marks where each code piece was while the emphasis runs around it.
_GUARDA = "\x00{}\x00"
_GUARDADO = re.compile(r"\x00(\d+)\x00")


def inline(text: str, palette: Palette) -> str:
    """Renders the emphasis of the light markdown used in the content.

    `**like this**` becomes bold, `*like this*` becomes dim and `` `like this` ``
    becomes amber. Only these three: the content uses nothing more, and a full
    markdown renderer would be far more code for no gain.

    Italic was added later: the pages use it for technical terms (`*globbing*`,
    `*double free*`, `*recursive*`) and the asterisks appeared raw on screen.
    Bold runs **first**, otherwise the italic `*` would eat half of each `**`.

    **Code stays out of the emphasis.** It used to run last, and italic saw the
    asterisks inside it: `` `char *`, `p + 1` … `int *` `` lost the two `*` and
    dimmed what was in between, `` `*p` `` became `p` and `` `a*b*c` `` became
    `abc` — in C, the asterisk is half the meaning. Now each code piece is set
    aside first and comes back at the end, intact.
    """
    guardados: list[str] = []

    def guarda(m: re.Match) -> str:
        guardados.append(m.group(1))
        return _GUARDA.format(len(guardados) - 1)

    text = _CODE.sub(guarda, text)
    text = _BOLD.sub(lambda m: palette.bold(m.group(1)), text)
    text = _ITALIC.sub(lambda m: palette.dim(m.group(1)), text)
    return _GUARDADO.sub(
        lambda m: palette.code(guardados[int(m.group(1))]), text)


@dataclass(frozen=True, slots=True)
class Faixa:
    """What a screen says in the band: what happened, or what comes next, and
    under it what to press now."""

    texto: str
    fazer: tuple[str, ...] = ()
    """The most important first: they are left out from the end. A key goes
    between `**`."""
    genero: str = "seguir"
    """A key of `SINAIS`."""
    resultado: bool = False
    """Of an answer: a message does not take its place."""
    curto: str = ""
    """In place of a `texto` that does not fit, which then goes whole to the
    start of the body. Without it, what does not fit is cut."""


#: Each kind of band: its sign, and the role of its colour. Only what happened
#: has a sign: one on every screen says nothing.
SINAIS = {
    "seguir": ("", "realce"),
    "certo": ("✔", "certo"),
    "errado": ("✘", "erro"),
    "avisa": ("⚠", "aviso"),
    "informa": ("", "realce"),
    "exame": ("", "aviso"),
}


def com_sinal(palette: Palette, genero: str, texto: str) -> str:
    """The text after the sign of its kind, if that kind has one."""
    sinal, papel = SINAIS[genero]
    return f"{palette._papel(papel, sinal)} {texto}" if sinal else texto


#: What the sign of a line says: the role of its colour, and the drawing.
_MARCAS = {
    "seguir": ("realce", lambda tema: "→"),
    "feito": ("certo", lambda tema: tema.marca_feito),
    "tentado": ("aviso", lambda tema: tema.marca_tentado),
}


def _legenda(sinal: str) -> str:
    return {"seguir": L("a seguir", "next", "ensuite"),
            "feito": L("feito", "done", "fait"),
            "tentado": L("tentado", "tried", "essayé")}[sinal]


def marca(palette: Palette, tema: Tema, sinal: str) -> str:
    if not sinal:
        return " "  # still to do
    papel, desenho = _MARCAS[sinal]
    return palette._papel(papel, desenho(tema))


def andamento(feitos: int, total: int) -> str:
    """The sign of something that has several parts to do."""
    return ("feito" if 0 < total <= feitos else
            "tentado" if feitos else "")


class Linha(NamedTuple):
    """A line of a list. Each list of ft42 is made of these."""

    numero: int | str
    """What is typed to open it; empty when it does not open."""
    nome: str
    contas: tuple[str, ...] = ()
    """Short, and never cut: `3/12`."""
    detalhe: str = ""
    """What helps to choose. Beside the counts it is left out when it does not
    fit; with none, it goes on the line below."""
    sinal: str = ""
    """A key of `_MARCAS`, or an icon."""
    nota: str = ""
    """A warning, on a line of its own under the name."""


class Canvas:
    """Accumulates a screen's lines and draws it at once.

    Drawing at once avoids the screen appearing in pieces, and lets everything
    be measured against the same width.
    """

    def __init__(
        self,
        palette: Palette | None = None,
        width: int | None = None,
        tema: "Tema | None" = None,
    ) -> None:
        self.palette = palette or Palette()
        self.width = width or terminal_width()
        #: The look is data: rules, arrows, marks and icons. A screen is drawn
        #: the same in both themes and comes out different, with no `if` in between.
        self.tema = tema or SIMPLES
        self.lines: list[str] = []
        self.selecionaveis: list[tuple[str, int]] = []
        """The list lines that can be chosen with the arrows: the key that opens
        them (the number) and the line's index. `lista` registers them by
        itself, so any numbered list gains a cursor with nothing more."""
        self.legenda: dict[str, str] = {}
        """What each sign drawn by a list means, for the rule at the bottom."""
        self.nomes: dict[str, str] = {}
        """The name of each line that can be chosen, by its key."""

    # -- blocks ------------------------------------------------------------

    def blank(self, count: int = 1) -> "Canvas":
        self.lines.extend([""] * count)
        return self

    def raw(self, line: str = "") -> "Canvas":
        self.lines.append(line)
        return self

    def rule(self, char: str | None = None) -> "Canvas":
        return self._rule(char if char is not None else self.tema.regua_fina)

    def _rule(self, char: str) -> "Canvas":
        self.lines.append(self.palette.grey(char * self.width))
        return self

    @staticmethod
    def _is_table_row(line: str) -> bool:
        stripped = line.strip()
        return stripped.startswith("|") and stripped.endswith("|")

    @staticmethod
    def _cells(line: str) -> list[str]:
        return [c.strip() for c in line.strip().strip("|").split("|")]

    @staticmethod
    def _is_separator(line: str) -> bool:
        return all(set(c) <= set("-: ") and c for c in Canvas._cells(line))

    def _table(self, rows: list[str], indent: str, markup: bool) -> None:
        """Draws a markdown table, wrapping it if it does not fit.

        Tables are half the value of the library pages, and a table cannot be
        reflowed like prose: the columns lose their meaning. But in a narrow
        terminal it ran off the margin and misaligned the rest of the page.

        So: **if it fits, it stays as it is**; if it does not fit, each line
        becomes the first field and, below and indented, the explanation. The
        column alignment is lost and readability is gained — and nothing of the
        content is lost.
        """
        corpo = [r for r in rows if not self._is_separator(r)]
        if not corpo:
            return
        celulas = [self._cells(r) for r in corpo]
        #: A header of empty cells (`| | |`) is not a header: it is a markdown
        #: trick for not having one. Printing it gave a blank line pretending to
        #: be a title.
        tem_cabecalho = len(celulas) > 1 and any(c for c in celulas[0])
        if len(celulas) > 1 and not any(c for c in celulas[0]):
            celulas = celulas[1:]
            corpo = corpo[1:]
            tem_cabecalho = False

        #: The emphasis is rendered **before** measuring. The first version
        #: measured the text with the `*` and only then removed them, and each
        #: line with an italic term came out two characters misaligned.
        def render(campo: str) -> str:
            return inline(campo, self.palette) if markup else campo

        prontas = [[render(c) for c in linha] for linha in celulas]
        colunas = max(len(c) for c in prontas)
        larguras = [
            max(display_width(c[i]) if i < len(c) else 0 for c in prontas)
            for i in range(colunas)
        ]
        #: `indent` + columns + two spaces between each pair.
        precisa = display_width(indent) + sum(larguras) + 2 * (colunas - 1)
        if precisa <= self.width:
            #: Aligned, and **without the pipes**: they were raw markdown
            #: appearing on screen, and the table already reads by its columns.
            for n, campos in enumerate(prontas):
                partes = [
                    pad(campos[i] if i < len(campos) else "", larguras[i])
                    for i in range(colunas)
                ]
                linha = indent + "  ".join(partes).rstrip()
                if n == 0 and tem_cabecalho:
                    self.lines.append(self.palette.grey(linha))
                else:
                    self.lines.append(linha)
            return

        for n, campos in enumerate(celulas):
            if not campos:
                continue
            primeiro, *resto = campos
            if n == 0 and tem_cabecalho:
                #: The table header becomes a section label.
                titulo = ", ".join(c for c in campos if c)
                if titulo:
                    #: The label wraps too. Three columns with long names
                    #: — «what you write, what happens, what you wanted» —
                    #: overflowed the margin at 40 columns, and a line that
                    #: overflows misaligns the whole page from there on.
                    for parte in reflow(titulo, self.width, indent):
                        self.lines.append(self.palette.grey(parte))
                continue
            #: The first cell wraps too: there was one, in `compilar.fr`, 40
            #: columns wide.
            for parte in reflow(primeiro, self.width, indent):
                self.lines.append(render(parte))
            for extra in resto:
                if not extra:
                    continue
                for parte in reflow(extra, self.width, indent + "    "):
                    self.lines.append(render(parte) if markup else parte)

    def text(self, body: str, indent: str = " ", markup: bool = True) -> "Canvas":
        """Writes a block of text, reflowed and with the emphasis rendered.

        The statements and explanations are written in light markdown, so
        without this `**enter**` and `` `pwd` `` appeared literally on screen.
        The rendering is done **after** reflow, because the ANSI escape codes
        count zero columns and would fool the measurement.
        """
        linhas = reflow(body, self.width, indent)
        i = 0
        while i < len(linhas):
            line = linhas[i]
            #: Code goes as it was written: `int (*f)(int)` lost its asterisks
            #: to the italic, and `# include` its hash to the titles. What a
            #: list item wraps to is indented by three at the most.
            if line[len(indent):].startswith("    "):
                self.lines.append(line)
                i += 1
                continue
            if self._is_table_row(line):
                bloco = []
                while i < len(linhas) and self._is_table_row(linhas[i]):
                    bloco.append(linhas[i])
                    i += 1
                self._table(bloco, indent, markup)
                continue
            i += 1
            if not markup:
                self.lines.append(line)
                continue
            stripped = line.lstrip()
            # The library pages' sections are `## Title`. Without this they
            # appeared literally, with the hashes in view.
            #: `reflow` leaves the lines starting with `#` intact, on purpose —
            #: it does not want to chop them. But a long title ran off the
            #: margin in a narrow terminal, and those were the tool's last 30
            #: overflows. It is wrapped here, now that we know it is a title.
            if stripped.startswith("## "):
                for parte in reflow(stripped[3:].strip(), self.width, indent):
                    self.lines.append(self.palette.bold(parte))
            elif stripped.startswith("# "):
                for parte in reflow(stripped[2:].strip(), self.width, indent):
                    self.lines.append(self.palette.bold(parte))
            else:
                self.lines.append(inline(line, self.palette))
        return self

    def entry(self, tag: str, body: str, gap: int = 2) -> "Canvas":
        """A label and a text that wraps, aligned below the label.

        `raw` does not wrap, and a version list written with it overflowed at
        any width as soon as the descriptions grew. This reflows the text in the
        width that remains and aligns the continuation with the first line.
        """
        recuo = " " * (2 + display_width(tag) + gap)
        espaco = max(self.width - display_width(recuo), 1)
        linhas = reflow(body, self.width, recuo) or [""]
        #: An unbreakable word larger than the remaining space cannot be
        #: wrapped: `reflow` lets it pass and the line overflows. On a narrow
        #: screen that breaks the alignment of everything after, so it is cut.
        #: With `020-search_and_replace` in a list at 40 columns, it is exactly
        #: what happened.
        #: The marks of the emphasis take no column; and one that lost its
        #: closing half to the cut gets it back, or it would be read as it is.
        linhas = [ln if display_width(re.sub(r"\*\*|`", "", ln)) <= espaco
                  else _corta(ln, espaco) for ln in map(str.lstrip, linhas)]
        self.lines.append(
            f"  {self.palette.amber(tag)}{' ' * gap}"
            + inline(linhas[0], self.palette)
        )
        for linha in linhas[1:]:
            self.lines.append(recuo + inline(linha, self.palette))
        return self

    def title(self, text: str) -> "Canvas":
        #: Wraps, with indent: a long page title ran off the margin in a narrow
        #: terminal, and those were the tool's last overflows.
        for parte in reflow(text, self.width, " "):
            self.lines.append(self.palette.bold(parte))
        return self

    def label(self, text: str) -> "Canvas":
        for parte in reflow(text[:1].upper() + text[1:], self.width, " "):
            self.lines.append(self.palette.bold(parte))
        return self

    def header(self, nomes: list[str], formas: tuple[str, ...],
               alerta: bool = False) -> "Canvas":
        """Where I am, and the count (or, with `alerta`, the exam's clock).

        One line. Where the path does not fit it is cut in the middle: the
        first name and the last one say where you are. `formas` is the same
        count, from the longest to the shortest: the first that leaves the path
        whole, or else its two ends.
        """
        def junta(partes: list[str]) -> str:
            return f" {self.tema.seta} ".join(partes)

        nomes = ["ft42", *nomes]
        cortes = [nomes, *([*nomes[:n], "…", nomes[-1]]
                           for n in range(len(nomes) - 2, 0, -1))]
        livre = self.width - 3
        partes, conta = next(
            ((c, f) for corte in (cortes[:1], cortes) for f in formas
             for c in corte
             if display_width(junta(c)) + display_width(f) <= livre),
            (cortes[-1], formas[-1]))
        antes = junta(partes[:-1]) + f" {self.tema.seta} " \
            if len(partes) > 1 else ""
        fim = truncate(partes[-1], max(
            livre - display_width(antes) - display_width(conta), 4))
        vazio = self.width - 1 - display_width(antes + fim + conta)
        cor = self.palette.amber if alerta else self.palette.dim
        self.lines.append(
            " " + self.palette.bold("ft42") + self.palette.dim(antes[4:])
            + self.palette.bold(fim) * bool(antes) + " " * vazio + cor(conta))
        return self._rule(self.tema.regua)

    def cabe_na_faixa(self, texto: str) -> bool:
        return "\n" not in texto and display_width(texto) <= self.width - 4

    def faixa(self, faixa: Faixa, enter: str = "",
              logo: tuple[str, ...] = ()) -> "Canvas":
        """The band, on lines 3 and 4 of every screen, and the empty line 5.
        The only place that draws it: called again, it is written over.

        `enter` is said when nothing in `faixa.fazer` fits. The logo goes on
        its right, and not at all if something would have to be cut for it.
        """
        #: The sign may take two columns.
        livre, fazer = self.width - 4, ""
        for parte in faixa.fazer:
            junto = fazer + " " * 5 * bool(fazer) + parte
            if display_width(junto.replace("**", "")) > livre:
                break
            fazer = junto
        if not fazer:
            fazer = enter or "".join(faixa.fazer[:1])
            if display_width(fazer.replace("**", "")) > livre:
                fazer = truncate(fazer.replace("**", ""), livre)
        texto = truncate(faixa.texto, livre)
        linhas = [
            " " + com_sinal(self.palette, faixa.genero,
                            self.palette.bold(texto)),
            " " + re.sub(
                r"\*\*(.+?)\*\*",
                lambda m: self.palette.cyan(self.palette.bold(m[1])), fazer),
            ""]
        if logo:
            onde = self.width - display_width(logo[0])
            if all(display_width(linha) + 2 <= onde for linha in linhas):
                linhas = [pad(linha, onde) + self.palette.amber(parte)
                          for linha, parte in zip(linhas, logo)]
        self.lines[2:5] = linhas
        return self

    def keybar(self, entries: list[tuple[str, str]],
               nota: str = "") -> "Canvas":
        """Key bar. It is what spares you from memorizing anything.

        It packs into as many lines as needed. No key can be cut off: if the bar
        does not show a key, the person has to memorize it, and that is exactly
        what we wanted to avoid. The first version split into two halves and, at
        40 columns, still overflowed — caught by a test that measures every line.

        `nota` goes on the rule: the lines in sight, without taking one.
        """
        self.rule()
        if nota:
            fina = self.tema.regua_fina
            self.lines[-1] = self.palette.dim(
                f"{fina * 2} {nota} "
                + fina * (self.width - 4 - display_width(nota)))
        parts = [f"{self.palette.code(key)} {label}" for key, label in entries]
        room = self.width - 1
        current: list[str] = []
        for part in parts:
            candidate = current + [part]
            if current and display_width("  ".join(candidate)) > room:
                self.lines.append(" " + "  ".join(current))
                current = [part]
            else:
                current = candidate
        if current:
            self.lines.append(" " + "  ".join(current))
        return self

    def nota_da_legenda(self, corpo: list[str]) -> str:
        """The signs that are in `corpo`, for the rule under it."""
        linhas = [re.sub(r"\x1b[^m]*m", "", linha) for linha in corpo]
        nota = ""
        for sinal, quer_dizer in self.legenda.items():
            junto = f"{nota}{'   ' * bool(nota)}{sinal} {quer_dizer}"
            if display_width(junto) <= self.width - 5 and any(
                    linha[2:3] == sinal or linha.endswith(f" {sinal}")
                    for linha in linhas):
                nota = junto
        return nota

    def _colunas(self, itens: list[Linha], titulo: str,
                 cabecas: tuple[str, ...], ate: int) -> tuple[list[int], int]:
        """Where each count ends, and the most columns a name may take.

        The names come first: a column of counts is dropped before a name is
        cut, but the last one stays.
        """
        nomes = max((display_width(i.nome) for i in itens), default=0)
        contas = [max(map(display_width, coluna)) for coluna in itertools
                  .zip_longest(*(i.contas for i in itens), fillvalue="")]
        if not contas:
            return [], self.width - MARGEM
        heads = [*map(display_width, cabecas), *[0] * len(contas)]

        def fins(ate: int, vao: int) -> list[int]:
            fim = max(ate, MARGEM + nomes + vao + contas[0],
                      1 + display_width(titulo) + vao + heads[0])
            return list(itertools.accumulate(
                (vao + max(c, h) for c, h in zip(
                    contas[1:], heads[1:])), initial=fim))

        for tentativa in (ate, 3), (0, 3), (0, 2):
            onde = fins(*tentativa)
            if onde[-1] <= self.width:
                return onde, nomes
        return [self.width], self.width - contas[0] - 2 - MARGEM

    def lista(self, linhas: list[Linha | str], titulo: str = "",
              cabecas: tuple[str, ...] = (), ate: int = 0,
              legenda: dict[str, str] | None = None) -> "Canvas":
        """The only function that draws a list: sign on column 3, number on 5,
        name on 9, counts aligned on the right, each under its `cabecas`.

        A `str` among the lines is a heading, or an empty line. `ate` is the
        column where the first count ends, when there is room: lists that are
        seen one after the other keep it in the same place. `legenda` says what
        a sign means here, where it is not what it usually means.
        """
        itens = [i for i in linhas if not isinstance(i, str)]
        fins, nomes = self._colunas(itens, titulo, cabecas, ate)
        cor = self.palette
        if titulo:
            cabeca = " " + titulo[:1].upper() + titulo[1:]
            if fins and cabecas:
                cabeca = truncate(
                    cabeca, fins[0] - display_width(cabecas[0]) - 2)
            for texto, fim in zip(cabecas, fins):
                cabeca = pad(cabeca, fim - display_width(texto)) + texto
            self.lines.append(cor.grey(truncate(cabeca, self.width)))
        detalhes = max((display_width(i.detalhe) for i in itens), default=0)
        onde = 3 + (fins[-1] if fins else MARGEM + max(
            (display_width(i.nome) for i in itens), default=0))
        #: Below this the detail cannot be read on the same line.
        ao_lado = self.width - onde >= min(18, detalhes)
        ditas = legenda or {}
        for sinal, (_, desenho) in _MARCAS.items():
            if any(i.sinal == sinal for i in itens):
                self.legenda[desenho(self.tema)] = ditas.get(sinal) \
                    or _legenda(sinal)
        for item in linhas:
            if isinstance(item, str):
                self.lines.append(item and cor.grey(
                    " " + truncate(item, self.width - 1)))
                continue
            sinal = item.sinal
            if sinal in _MARCAS:
                sinal = marca(cor, self.tema, sinal)
            numero = str(item.numero)
            if numero:
                self.selecionaveis.append((numero, len(self.lines)))
                self.nomes[numero] = _ANSI.sub("", item.nome)
            linha = (pad(sinal, 3, "right") + " " + pad(cor.bold(numero), 3)
                     + " " + truncate(item.nome, nomes if item.contas
                                      else self.width - MARGEM))
            for conta, fim in zip(item.contas, fins):
                linha = pad(linha, fim - display_width(conta)) + conta
            if item.detalhe and ao_lado:
                linha = pad(linha, onde) + cor.grey(
                    truncate(item.detalhe, self.width - onde))
            self.lines.append(linha.rstrip(" "))
            em_baixo = reflow(item.detalhe, self.width, " " * MARGEM) \
                if item.detalhe and not (ao_lado or fins) else []
            self.lines += [" " * MARGEM + cor.grey(truncate(
                parte.strip(), self.width - MARGEM)) for parte in em_baixo]
            if item.nota:
                self.lines.append(" " * MARGEM + truncate(
                    item.nota, self.width - MARGEM))
        if "—" in ditas and any("—" in i.contas for i in itens):
            self.legenda["—"] = ditas["—"]
        return self

    def destaca(self, indice: int) -> None:
        """Marks the `indice` line of the selectable ones with the arrow cursor.

        The first column of every list is empty; the cursor takes it, so
        nothing moves when it passes.
        """
        if not 0 <= indice < len(self.selecionaveis):
            return
        _, n = self.selecionaveis[indice]
        linha = self.lines[n]
        self.lines[n] = self.palette.cyan(
            self.palette.bold(self.tema.seta)) + linha[1:]

    def segments(self, parts: list[str], gap: str = "   ") -> "Canvas":
        """Status segments on one line, dropping what does not fit.

        Three segments joined with fixed spaces overflowed in a narrow terminal,
        and a line that runs off the margin misaligns everything after. Now they
        join while they fit.
        """
        atual: list[str] = []
        for parte in [p for p in parts if p]:
            tentativa = [*atual, parte]
            largura = 1 + display_width(gap.join(tentativa))
            if atual and largura > self.width:
                self.lines.append(" " + inline(gap.join(atual), self.palette))
                atual = [parte]
            else:
                atual = tentativa
        if atual:
            self.lines.append(" " + inline(gap.join(atual), self.palette))
        #: A single segment larger than the width has nowhere to drop to, and
        #: ran off the margin. It is cut: the alternative is to misalign the screen.
        self.lines = [
            linha if display_width(linha) <= self.width
            else truncate(linha, self.width)
            for linha in self.lines
        ]
        return self

    # -- output ------------------------------------------------------------

    def render(self) -> str:
        texto = "".join(
            #: Only right under the row it goes on from: scrolling cuts there.
            linha if n and getattr(linha, "antes", None) is self.lines[n - 1]
            else "\n" * bool(n) + linha for n, linha in enumerate(self.lines))
        if getattr(self.tema, "so_ascii", False):
            from .tema import so_ascii

            texto = so_ascii(texto)
        return texto

    def show(self, clear: bool = True) -> None:
        #  Clears even without colours when there is a terminal: on the
        #  application screen, a draw that does not clear sits over the previous one.
        from .terminal import LIMPAR, interativo

        if clear and (self.palette.enabled or interativo()):
            #: The reset first: the terminal clears with the colour it has, and
            #: leaving a painted theme kept its background in patches.
            print("\x1b[0m" + self.palette.base + LIMPAR, end="")
        print(self.render())
