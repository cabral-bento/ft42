"""O aspecto: o que se desenha, já que a fonte não é nossa.

Um programa de terminal **não** pode trocar a fonte — quem a escolhe é o
emulador. O que ele pode escolher é o que desenha com ela: as réguas, os
separadores, os ícones e se há ou não um logótipo.

São dois temas, e a diferença é deliberadamente visível:

`simples` desenha com o que qualquer terminal tem desde sempre.
`nerd` desenha com os traços pesados do bloco de desenho do Unicode, com um
logótipo em arte ASCII e com ícones de dois caracteres por trilho.

O que **não** se usa: os glifos das Nerd Fonts (as de ``, `` e companhia).
São bonitos e dependem de a pessoa ter instalado uma fonte específica; sem ela
aparecem caixas vazias, e um ecrã cheio de caixas é pior do que um ecrã sóbrio.
Tudo o que o tema `nerd` desenha existe no Unicode normal e tem largura um.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

#: Onde fica a preferência. Ao lado da língua, fora do repositório.
from ..core.progress import PASTA as _PASTA  # noqa: E402

CONFIG = _PASTA / "tema"

NOMES = ("simples", "nerd", "ascii")


@dataclass(frozen=True, slots=True)
class Tema:
    """O que desenhar. Dados, não código: trocar de tema não muda lógica."""

    nome: str
    regua: str
    """O traço do cabeçalho."""
    regua_fina: str
    """O traço do rodapé e das separações leves."""
    seta: str
    """O separador do caminho: `início › percurso`."""
    marca_feito: str
    marca_tentado: str
    marca_acima: str
    marca_por_fazer: str
    logo: tuple[str, ...] = ()
    """As linhas do logótipo, ou vazio para não desenhar nenhum."""
    icones: dict[str, str] = field(default_factory=dict)
    """Dois caracteres por trilho, para a vista bater certo em qualquer fonte."""
    so_ascii: bool = False
    """Trocar no fim todos os símbolos fora do ASCII (ver `ASCII`)."""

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

#: O logótipo em traço pesado. Quatro glifos — f, t, 4, 2 — em três linhas.
#: Tudo largura um, sem depender de fonte nenhuma.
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

#: Para os terminais que desenham mal as réguas e as marcas — o `screen`
#: antigo, algumas consolas das máquinas da 42. Os temas só cobrem as réguas
#: e as marcas, mas há símbolos espalhados pelo código (`✘`, `⚠`, as barras do
#: progresso): em vez de os caçar um a um, o `Canvas` traduz tudo no fim.
#: Cada símbolo passa a **um** carácter, para os alinhamentos não mudarem.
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
    "≠": "#", "≤": "<", "≥": ">", "±": "+", "÷": "/", "…": "~", "✅": "+", "❌": "x", "²": "2", "₂": "2",
    "√": "V",
})


def so_ascii(texto: str) -> str:
    """O texto no aspecto `ascii`: os símbolos conhecidos pela tabela, os
    outros (emojis, por exemplo) por `?`. As letras acentuadas ficam — são
    texto, e qualquer terminal UTF-8 as desenha; o problema eram os traços."""
    import unicodedata

    texto = texto.translate(ASCII)
    if texto.isascii():
        return texto
    saida = []
    for ch in texto:
        if ch.isascii() or unicodedata.category(ch)[0] == "L":
            saida.append(ch)
        elif unicodedata.category(ch) in ("Mn", "Me", "Cf"):
            continue  # selectores de variação, junções: não ocupam lugar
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
    """O tema escolhido, ou o sóbrio. Um ficheiro de uma linha basta."""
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
        #: Não poder guardar a preferência não é razão para o programa parar.
        pass


def rotulo(nome: str) -> str:
    """O nome de um aspecto como se mostra, na língua activa.

    O `nome` é o que se guarda em `~/.ft42/tema` e não muda com a língua;
    `simples` aparecia assim no menu inglês.
    """
    from ..core.idioma import L

    if nome == "simples":
        return L("simples", "simple", "simple")
    return nome


def carrega(nome: str | None = None) -> Tema:
    return TEMAS.get(nome or tema_guardado(), SIMPLES)
