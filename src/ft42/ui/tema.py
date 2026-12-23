"""The look: what is drawn, since the font is not ours.

A terminal program **cannot** change the font — the emulator chooses it. What it
can choose is what it draws with it: the rules, the separators, the icons and
whether or not there is a logo.

Three choices, each one a table: what is drawn (`TEMAS`), the colours (`CORES`)
and the logo (`LOGOS`). Of the drawings, the difference is deliberately visible:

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
from dataclasses import dataclass, field, replace
from pathlib import Path

#: Where the preference lives. Next to the language, outside the repository.
from ..core.progress import PASTA as _PASTA  # noqa: E402
from ..core.trilhos import TRILHOS  # noqa: E402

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
    "┣╸  ┃ ┗━┫┏━┛",
    "╹   ╹   ╹┗━╸",
)

#: The logos, all of three lines: they take the place of the header, and no more.
LOGOS: dict[str, tuple[str, ...]] = {
    "none": (),
    "heavy": LOGO,
    "double": ("╔═══╦═╦ ╦╔═╗",
               "╠═  ║ ╚═╣╔═╝",
               "╩   ╩   ╩╚══"),
    "round": ("╭─╴╶┬╴╷ ╷╭─╮",
              "├╴  │ ╰─┤╭─╯",
              "╵   ╵   ╵╰─╴"),
    "block": ("█▀▀ ▀█▀ █ █ ▀▀█",
              "█▀   █  ▀▀█ █▀▀",
              "▀    ▀    ▀ ▀▀▀"),
    "segment": (" _           _ ",
                "|_  |_  |_|  _|",
                "|   |_    | |_ "),
}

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
        **{t.nome: t.icone for t in TRILHOS},
        "path": "::",
        "biblioteca": "[]",
        "projetos": "##",
        "progresso": "%%",
        "definicoes": "<>",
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
    "√": "V", "▀": "#", "▄": "#", "╴": "-", "╶": "-", "╷": ".", "╵": "'",
    "╦": "+", "╩": "+",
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


@dataclass(frozen=True, slots=True)
class Cores:
    """The colours of a theme, by what they say.

    With a background of its own, the seven colours are in hexadecimal and are
    measured against it (`test_aspeto.py`). Without one, the background is the
    terminal's and nobody knows which: only the marks take a colour, and the
    words keep the one the person already reads with.
    """

    descricao: tuple[str, str, str]
    fundo: str = ""
    texto: str = ""
    certo: str = ""
    erro: str = ""
    aviso: str = ""
    realce: str = ""
    detalhe: str = ""
    basico: dict[str, str] = field(default_factory=dict)
    """What changes in 16 colours, where the background is not painted."""


#: The codes for when the background is the terminal's.
BASICO = {"certo": "32", "erro": "31", "aviso": "33", "realce": "36",
          "detalhe": "2"}

CORES = {
    "terminal": Cores(("as do teu terminal", "the ones of your terminal",
                       "celles de ton terminal")),
    "night": Cores(("escuro, azulado", "dark, bluish", "sombre, bleuté"),
                   "1a1b26", "c8d3f5", "9ece6a", "ff9e9e", "e0af68", "7dcfff",
                   "a9b1d6"),
    "paper": Cores(("claro, como papel", "light, like paper",
                    "clair, comme du papier"),
                   "faf6ec", "2b2b2b", "1f5f1f", "9b1c1c", "704300", "005078",
                   "55504a"),
    "contrast": Cores(("alto contraste", "high contrast", "contraste élevé"),
                      "000000", "ffffff", "5fff5f", "ffafaf", "ffff5f",
                      "5fffff", "d7d7d7",
                      dict.fromkeys(BASICO, "1") | {"erro": "1;7",
                                                    "detalhe": ""}),
    "safe": Cores(("para daltonismo: certo azul, errado laranja",
                   "for colour blindness: right blue, wrong orange",
                   "pour daltonisme : juste bleu, faux orange"),
                  "121212", "eeeeee", "87bfff", "ffa53d", "f0e08a", "d0d0ff",
                  "b8b8b8", {"certo": "34", "erro": "33", "aviso": "1"}),
    "gruvbox": Cores(("escuro, tons de terra", "dark, earthy",
                      "sombre, tons de terre"),
                     "282828", "ebdbb2", "b8bb26", "ff8f7a", "fabd2f",
                     "8ec07c", "c5b69a"),
    "dracula": Cores(("escuro, cores vivas", "dark, vivid colours",
                      "sombre, couleurs vives"),
                     "282a36", "f8f8f2", "50fa7b", "ff9494", "ffb86c",
                     "8be9fd", "b9bfd8"),
    "nord": Cores(("escuro, tons frios", "dark, cold tones",
                   "sombre, tons froids"),
                  "2e3440", "eceff4", "b1cf9b", "f0b0b6", "ebcb8b", "88c0d0",
                  "c3cad8"),
    "phosphor": Cores(("verde, como os ecrãs antigos",
                       "green, like the old screens",
                       "vert, comme les vieux écrans"),
                      "0a140a", "6cff6c", "b8ffb8", "ffc24d", "d7ff5f",
                      "5fffd7", "52c452", dict.fromkeys(BASICO, "32")
                      | {"erro": "1;7", "detalhe": "2"}),
}


def rgb(hexa: str) -> tuple[int, ...]:
    return tuple(bytes.fromhex(hexa))


def rgb256(n: int) -> tuple[int, ...]:
    """A colour from 16 to 255 of the 256: a cube, and then the greys."""
    if n >= 232:
        return (8 + 10 * (n - 232),) * 3
    n -= 16
    return tuple(v and 55 + 40 * v for v in (n // 36, n // 6 % 6, n % 6))


def mais_perto(hexa: str) -> int:
    alvo = rgb(hexa)
    return min(range(16, 256), key=lambda n: sum(
        (a - b) ** 2 for a, b in zip(alvo, rgb256(n))))


def quantas_cores() -> int:
    """How many colours the terminal says it has: 2**24, 256 or 16."""
    termo = os.environ.get("TERM", "")
    #: `screen` inherits the variable from the terminal it runs in, and does
    #: not always know what to do with those colours.
    if os.environ.get("COLORTERM") in ("truecolor", "24bit") \
            and not termo.startswith("screen"):
        return 1 << 24
    return 256 if "256color" in termo else 16


def codigos(nome: str, quantas: int) -> tuple[str, dict[str, str]]:
    """What a theme writes: its base (text and background), and each colour."""
    cores = CORES.get(nome, CORES["terminal"])
    if not cores.fundo or quantas < 256:
        return "", BASICO | cores.basico

    def cor(sitio: int, hexa: str) -> str:
        if quantas == 256:
            return f"{sitio};5;{mais_perto(hexa)}"
        return ";".join(map(str, (sitio, 2, *rgb(hexa))))

    return (f"{cor(38, cores.texto)};{cor(48, cores.fundo)}",
            {papel: cor(38, getattr(cores, papel)) for papel in BASICO})


#: What can be chosen. Each choice is a one-line file with the name of the key.
ESCOLHAS: dict[str, dict] = {"tema": TEMAS, "cores": CORES, "logo": LOGOS}


def guardado(campo: str, default: str = "") -> str:
    """The saved choice; `default` when there is none, or it is gone."""
    try:
        valor = CONFIG.with_name(campo).read_text(
            encoding="utf-8", errors="replace").strip()
    except (OSError, ValueError):
        return default
    return valor if valor in ESCOLHAS[campo] else default


def guarda(campo: str, nome: str) -> None:
    if nome not in ESCOLHAS[campo]:
        raise ValueError(f"{campo} desconhecido: {nome}")
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.with_name(campo).write_text(nome + "\n", encoding="utf-8")
    except OSError:
        #: Not being able to save the preference is no reason for the program to stop.
        pass


def tema_guardado(default: str = "simples") -> str:
    """The chosen drawing, or the sober one."""
    do_ambiente = os.environ.get("FT42_TEMA", "").strip()
    return do_ambiente if do_ambiente in TEMAS else guardado("tema", default)


def rotulo(nome: str) -> str:
    """A look's name as shown, in the active language.

    The `nome` is what is saved in `~/.ft42/tema` and does not change with the
    language; `simples` appeared like that in the English menu.
    """
    from ..core.idioma import L

    if nome == "simples":
        return L("simples", "simple", "simple")
    if nome == "none":
        return L("nenhum", "none", "aucun")
    return nome


def carrega(nome: str | None = None, logo: str = "") -> Tema:
    """The drawing, with the chosen logo; without one chosen, its own."""
    tema = TEMAS.get(nome or tema_guardado(), SIMPLES)
    if not logo:
        return tema
    if logo != "none" and tema.so_ascii:
        #: The only one that is still a logo without the box strokes.
        logo = "segment"
    return replace(tema, logo=LOGOS[logo])
