"""Desenho de ecrãs: largura, cores, moldura, migalhas e barra de teclas.

Tudo o que se desenha passa por aqui, para que os ecrãs não tenham de pensar em
larguras nem em cores. A parte subtil é a largura: `len()` mente.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import textwrap
import unicodedata

MIN_WIDTH = 40
MAX_WIDTH = 78


# ---------------------------------------------------------------------------
#  Largura de exibição
# ---------------------------------------------------------------------------


def char_width(char: str) -> int:
    """Colunas que um caractere ocupa no terminal.

    `len()` conta pontos de código, não colunas, e erra de duas formas:

    - um acento combinante (o `~` de `ã` em NFD) é um ponto de código mas ocupa
      zero colunas, porque se desenha sobre a letra anterior;
    - um emoji como `🔒` é um ponto de código mas ocupa duas colunas.

    Com `len()`, qualquer moldura que contenha acentos ou emoji fica torta. É o
    risco N4 do plano, e já tinha aparecido na prática.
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
    # Os emoji pictográficos ficam fora das categorias "largas" do Unicode mas
    # quase todos os terminais desenham-nos com duas colunas.
    code = ord(char)
    if (
        0x1F300 <= code <= 0x1FAFF
        or 0x1F000 <= code <= 0x1F0FF
        # O bloco 2600–27BF mistura símbolos de largura 1 (✔ ✘ ✓) com emoji
        # de largura 2, por isso os de largura 1 saem explicitamente.
        or (0x2600 <= code <= 0x27BF and code not in (0x2713, 0x2714, 0x2718))
    ):
        return 2
    return 1


def display_width(text: str) -> int:
    """Colunas que o texto ocupa, ignorando os códigos de escape ANSI."""
    total = 0
    index = 0
    length = len(text)
    while index < length:
        if text[index] == "\x1b":
            # Salta a sequência de escape inteira: \x1b[...m
            end = text.find("m", index)
            index = length if end == -1 else end + 1
            continue
        total += char_width(text[index])
        index += 1
    return total


def truncate(text: str, limit: int, ellipsis: str = "…") -> str:
    """Corta o texto a `limit` colunas, medindo a sério."""
    if display_width(text) <= limit:
        return text
    room = limit - display_width(ellipsis)
    out: list[str] = []
    used = 0
    for char in text:
        width = char_width(char)
        if used + width > room:
            break
        out.append(char)
        used += width
    return "".join(out) + ellipsis


def pad(text: str, width: int, align: str = "left") -> str:
    """Enche o texto até `width` colunas, medindo a sério."""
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
#  Cores
# ---------------------------------------------------------------------------


class Palette:
    """Cores, que se desligam sozinhas quando não há terminal.

    A cor nunca é a única diferença entre dois estados — há sempre um símbolo ou
    uma palavra a dizer o mesmo. É o risco N5.
    """

    def __init__(self, enabled: bool | None = None) -> None:
        if enabled is None:
            enabled = sys.stdout.isatty() and "NO_COLOR" not in os.environ
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        return f"\x1b[{code}m{text}\x1b[0m" if self.enabled else text

    def bold(self, t: str) -> str:
        return self._wrap("1", t)

    def dim(self, t: str) -> str:
        return self._wrap("2", t)

    def green(self, t: str) -> str:
        return self._wrap("32", t)

    def red(self, t: str) -> str:
        return self._wrap("31", t)

    def amber(self, t: str) -> str:
        return self._wrap("33", t)

    def cyan(self, t: str) -> str:
        return self._wrap("36", t)

    def grey(self, t: str) -> str:
        return self._wrap("90", t)


# ---------------------------------------------------------------------------
#  Composição de um ecrã
# ---------------------------------------------------------------------------


def terminal_width() -> int:
    """Largura útil, entre o mínimo e o máximo.

    Lida com terminais estreitos e com redimensionamento, porque é medida a cada
    desenho e não guardada. Risco N3.
    """
    columns = shutil.get_terminal_size((MAX_WIDTH, 24)).columns
    return max(MIN_WIDTH, min(columns, MAX_WIDTH))


def reflow(text: str, width: int, indent: str = "") -> list[str]:
    """Reflui o texto, juntando cada parágrafo antes de o cortar.

    Linhas de código, listas e tabelas passam intactas. Refluir linha a linha
    deixa o texto picado, o que num texto que existe para ensinar é um defeito
    a sério.
    """
    room = max(width - display_width(indent), 20)
    out: list[str] = []
    paragraph: list[str] = []

    def flush() -> None:
        if paragraph:
            joined = " ".join(paragraph)
            out.extend(indent + line for line in textwrap.wrap(joined, room))
            paragraph.clear()

    for line in text.strip("\n").split("\n"):
        stripped = line.lstrip()
        verbatim = (
            line.startswith("    ")
            or stripped.startswith(("|", "- ", "* ", "#", ">", "└", "├", "│"))
            or (stripped[:2].rstrip(".").isdigit() and stripped[1:2] in (".", ")"))
        )
        if not line.strip():
            flush()
            out.append("")
        elif verbatim:
            flush()
            out.append(indent + line)
        else:
            paragraph.append(stripped)
    flush()
    return out


_BOLD = re.compile(r"\*\*(.+?)\*\*")
_CODE = re.compile(r"`([^`]+)`")


def inline(text: str, palette: Palette) -> str:
    """Renderiza a ênfase do markdown leve usado no conteúdo.

    `**assim**` fica em negrito e `` `assim` `` fica em âmbar. Só estes dois: o
    conteúdo não usa mais nada, e um renderizador de markdown completo seria
    muito mais código para nenhum ganho.
    """
    text = _BOLD.sub(lambda m: palette.bold(m.group(1)), text)
    return _CODE.sub(lambda m: palette.amber(m.group(1)), text)


class Canvas:
    """Acumula as linhas de um ecrã e desenha-o de uma vez.

    Desenhar de uma vez evita o ecrã a aparecer aos pedaços, e permite medir
    tudo contra a mesma largura.
    """

    def __init__(self, palette: Palette | None = None, width: int | None = None) -> None:
        self.palette = palette or Palette()
        self.width = width or terminal_width()
        self.lines: list[str] = []

    # -- blocos ------------------------------------------------------------

    def blank(self, count: int = 1) -> "Canvas":
        self.lines.extend([""] * count)
        return self

    def raw(self, line: str = "") -> "Canvas":
        self.lines.append(line)
        return self

    def rule(self, char: str = "─") -> "Canvas":
        self.lines.append(self.palette.grey(char * self.width))
        return self

    def text(self, body: str, indent: str = " ", markup: bool = True) -> "Canvas":
        """Escreve um bloco de texto, refluído e com a ênfase renderizada.

        Os enunciados e as explicações são escritos em markdown leve, por isso
        sem isto apareciam literalmente `**enter**` e `` `pwd` `` no ecrã.
        A renderização é feita **depois** de refluir, porque os códigos de
        escape ANSI contam zero colunas e enganariam a medição.
        """
        for line in reflow(body, self.width, indent):
            if not markup:
                self.lines.append(line)
                continue
            stripped = line.lstrip()
            # As secções das páginas da biblioteca são `## Título`. Sem isto
            # apareciam literalmente, com os cardinais à vista.
            if stripped.startswith("## "):
                self.lines.append(
                    indent + self.palette.grey(stripped[3:].strip().upper())
                )
            elif stripped.startswith("# "):
                self.lines.append(
                    indent + self.palette.bold(stripped[2:].strip())
                )
            else:
                self.lines.append(inline(line, self.palette))
        return self

    def entry(self, tag: str, body: str, gap: int = 2) -> "Canvas":
        """Uma etiqueta e um texto que dobra, alinhado por baixo da etiqueta.

        O `raw` não dobra, e uma lista de versões escrita com ele transbordava
        em qualquer largura assim que as descrições cresceram. Isto refluí o
        texto na largura que sobra e alinha a continuação com a primeira linha.
        """
        recuo = " " * (2 + display_width(tag) + gap)
        espaco = max(self.width - display_width(recuo), 1)
        linhas = reflow(body, self.width, recuo) or [""]
        #: Uma palavra indivisível maior que o espaço que sobra não pode ser
        #: dobrada: o `reflow` deixa-a passar e a linha transborda. Num ecrã
        #: estreito isso quebra o alinhamento de tudo o que vem depois, por isso
        #: corta-se. Com `020-search_and_replace` numa lista a 40 colunas, é
        #: exactamente o que acontecia.
        linhas = [truncate(ln.lstrip(), espaco) for ln in linhas]
        self.lines.append(
            f"  {self.palette.amber(tag)}{' ' * gap}"
            + inline(linhas[0], self.palette)
        )
        for linha in linhas[1:]:
            self.lines.append(recuo + inline(linha, self.palette))
        return self

    def title(self, text: str) -> "Canvas":
        self.lines.append(" " + self.palette.bold(text))
        return self

    def label(self, text: str) -> "Canvas":
        self.lines.append(" " + self.palette.grey(text.upper()))
        return self

    def header(self, status: str, crumbs: list[str]) -> "Canvas":
        """Cabeçalho fixo: quem sou e como vou, depois onde estou."""
        name = self.palette.amber(self.palette.bold("ft42"))
        room = self.width - display_width("ft42") - 2
        self.lines.append(f" {name}{pad('', max(room - display_width(status), 1))}"
                          f"{self.palette.dim(truncate(status, room))}")

        if crumbs:
            trail = crumbs[:-1]
            here = crumbs[-1]
            prefix = "".join(f"{c} › " for c in trail)
            line = truncate(prefix + here, self.width - 2)
            if trail and prefix in line:
                shown = self.palette.grey(prefix) + line[len(prefix):]
            else:
                shown = line
            self.lines.append(" " + shown)
        self.rule("═")
        return self

    def keybar(self, entries: list[tuple[str, str]]) -> "Canvas":
        """Barra de teclas. É o que dispensa decorar qualquer coisa.

        Empacota em tantas linhas quantas forem necessárias. Nenhuma tecla pode
        ser cortada fora: se a barra não mostrar uma tecla, a pessoa tem de a
        decorar, e era precisamente isso que queríamos evitar. A primeira versão
        partia em duas metades e, a 40 colunas, ainda passava — apanhado por um
        teste que mede todas as linhas.
        """
        self.rule()
        parts = [f"{self.palette.amber(key)} {label}" for key, label in entries]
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

    def rows(self, items: list[tuple[str, str, str]]) -> "Canvas":
        """Lista de três colunas: marca, chave, descrição.

        A margem é contada a partir do molde real da linha —
        `"  " + marca + " " + chave + "  "` — e não estimada. A primeira versão
        subtraía 4 em vez de 5 e passava uma coluna em terminais estreitos, o
        que partia a moldura. Um teste a 40 e 50 colunas apanhou-o.
        """
        key_width = max((display_width(k) for _, k, _ in items), default=0)
        for mark, key, label in items:
            prefix = f"  {mark} {pad(key, key_width)}  "
            room = self.width - display_width(prefix)
            self.lines.append(prefix + truncate(label, max(room, 8)))
        return self

    def bar(self, done: int, total: int, cells: int = 12) -> str:
        filled = int(round(cells * done / total)) if total else 0
        return self.palette.green("█" * filled) + self.palette.grey("░" * (cells - filled))

    # -- saída -------------------------------------------------------------

    def render(self) -> str:
        return "\n".join(self.lines)

    def show(self, clear: bool = True) -> None:
        if clear and self.palette.enabled:
            print("\x1b[2J\x1b[H", end="")
        print(self.render())
