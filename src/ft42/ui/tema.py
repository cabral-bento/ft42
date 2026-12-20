"""The look: what is drawn, since the font is not ours.

A terminal program **cannot** change the font — the emulator chooses it. What it
can choose is what it draws with it: the rules, the separators, the icons and
whether or not there is a logo.

There are two themes, and the difference is deliberately visible:

`simples` draws with what any terminal has always had.
`nerd` draws with the heavy strokes of the Unicode box-drawing block, with a
logo in ASCII art and with two-character icons per track.

What is **not** used: the Nerd Font glyphs (the `` , `` and company ones).
They are pretty and depend on the person having installed a specific font;
without it empty boxes appear, and a screen full of boxes is worse than a sober
screen. Everything the `nerd` theme draws exists in normal Unicode and is one
column wide.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

#: Where the preference lives. Next to the language, outside the repository.
from ..core.progress import PASTA as _PASTA  # noqa: E402

CONFIG = _PASTA / "tema"

NOMES = ("simples", "nerd", "ascii")


@dataclass(frozen=True, slots=True)
class Tema:
    """What to draw. Data, not code: changing theme does not change logic."""

    nome: str
    regua: str
    """The header rule."""
    regua_fina: str
    """The footer rule and the light separators."""
    seta: str
    """The path separator: `home › track`."""
    marca_feito: str
    marca_tentado: str
    marca_acima: str
    marca_por_fazer: str
    logo: tuple[str, ...] = ()
    """The logo lines, or empty to draw none."""
    icones: dict[str, str] = field(default_factory=dict)
    """Two characters per track, so the view lines up in any font."""
    so_ascii: bool = False
    """At the end, swap every non-ASCII symbol (see `ASCII`)."""

    @property
    def tem_logo(self) -> bool:
        return bool(self.logo)


SIMPLES = Tema(
    nome="simples",
    regua="═",
    regua_fina="─",
    seta="›",
    marca_feito="✔",
    marca_tentado="…",
    marca_acima="↑",
    marca_por_fazer="·",
)

#: The logo in heavy stroke. Four glyphs — f, t, 4, 2 — in three lines.
#: All one column wide, depending on no font at all.
LOGO = (
    "┏━╸╺┳╸╻ ╻┏━┓",
    "┣╸  ┃ ┗━┫ ━┫",
    "╹   ╹   ╹┗━┛",
)

NERD = Tema(
    nome="nerd",
    regua="━",
    regua_fina="╌",
    seta="▸",
    marca_feito="✔",
    marca_tentado="◐",
    marca_acima="▲",
    marca_por_fazer="◦",
    logo=LOGO,
    icones={
        "shell": "$_",
        "make": "=>",
        "exame": "{}",
        "python": ">>",
        "percurso": "::",
        "biblioteca": "[]",
        "projetos": "##",
        "cronometro": "()",
        "progresso": "%%",
        "lingua": "ab",
        "aspecto": "<>",
    },
)

#: For terminals that draw the rules and marks badly — old `screen`, some of the
#: 42 machines' consoles. The themes only cover the rules and the marks, but there
#: are symbols scattered through the code (`✘`, `⚠`, the progress bars): instead of
#: hunting them one by one, the `Canvas` translates everything at the end.
#: Each symbol becomes **one** character, so the alignments do not change.
ASCII = str.maketrans({
    "═": "=", "━": "=", "─": "-", "╌": "-", "›": ">", "▸": ">", "→": ">",
    "✔": "+", "✘": "x", "…": "~", "◐": "~", "↑": "^", "▲": "^", "·": ".",
    "•": "*", "◦": "o", "⚠": "!", "█": "#", "░": ".", "—": "-", "–": "-",
    "⏱": "T", "«": '"', "»": '"', "“": '"', "”": '"', "‘": "'", "’": "'",
    "≡": "=", "×": "x", "✓": "+", "│": "|", "┃": "|", "┏": "+", "┓": "+",
    "┗": "+", "┛": "+", "┣": "+", "┫": "+", "┳": "+", "┻": "+", "╸": "-",
    "╺": "-", "╹": "'", "╻": ".",
    "└": "`", "├": "|", "┤": "|", "┌": "+", "┐": "+", "┘": "'", "┬": "+",
    "┴": "+", "┼": "+", "╭": "+", "╮": "+", "╰": "`", "╯": "'", "║": "|",
    "╔": "+", "╗": "+", "╚": "+", "╝": "+", "╠": "+", "╣": "+",
    "←": "<", "↓": "v", "↔": "-", "⇒": ">", "▶": ">", "◀": "<", "▼": "v",
    "■": "#", "□": "o", "●": "*", "○": "o", "★": "*", "☆": "*", "✗": "x",
    "≠": "#", "≤": "<", "≥": ">", "±": "+", "÷": "/", "…": "~", "\u2705": "+", "\u274c": "x", "²": "2", "₂": "2",
    "√": "V",
})


def so_ascii(texto: str) -> str:
    """The text in the `ascii` look: the symbols known to the table, the
    others (emojis, for example) as `?`. Accented letters stay — they are
    text, and any UTF-8 terminal draws them; the problem was the box strokes."""
    import unicodedata

    texto = texto.translate(ASCII)
    if texto.isascii():
        return texto
    saida = []
    for ch in texto:
        if ch.isascii() or unicodedata.category(ch)[0] == "L":
            saida.append(ch)
        elif unicodedata.category(ch) in ("Mn", "Me", "Cf"):
            continue  # variation selectors, joiners: they take no space
        else:
            saida.append("?")
    return "".join(saida)

ASCII_TEMA = Tema(
    nome="ascii",
    regua="=",
    regua_fina="-",
    seta=">",
    marca_feito="+",
    marca_tentado="~",
    marca_acima="^",
    marca_por_fazer=".",
    so_ascii=True,
)

TEMAS = {"simples": SIMPLES, "nerd": NERD, "ascii": ASCII_TEMA}


def tema_guardado(default: str = "simples") -> str:
    """The chosen theme, or the sober one. A one-line file is enough."""
    do_ambiente = os.environ.get("FT42_TEMA", "").strip()
    if do_ambiente in TEMAS:
        return do_ambiente
    try:
        valor = CONFIG.read_text(encoding="utf-8", errors="replace").strip()
    except (OSError, ValueError):
        return default
    return valor if valor in TEMAS else default


def guarda_tema(nome: str) -> None:
    if nome not in TEMAS:
        raise ValueError(f"tema desconhecido: {nome}")
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(nome + "\n", encoding="utf-8")
    except OSError:
        #: Not being able to save the preference is no reason for the program to stop.
        pass


def rotulo(nome: str) -> str:
    """A look's name as shown, in the active language.

    The `nome` is what is saved in `~/.ft42/tema` and does not change with the
    language; `simples` appeared like that in the English menu.
    """
    from ..core.idioma import L

    if nome == "simples":
        return L("simples", "simple", "simple")
    return nome


def carrega(nome: str | None = None) -> Tema:
    return TEMAS.get(nome or tema_guardado(), SIMPLES)
