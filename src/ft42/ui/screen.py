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

from .tema import SIMPLES, Tema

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


def torna_visivel(texto: str) -> str:
    """Troca caracteres de controlo pela sua forma escapada, à parte do tab.

    O output de um aluno (ou de um projeto de outra pessoa) é embutido na
    evidência de um achado e escrito no terminal. Um `\\x1b[2J` limpava o
    ecrã, um `\\x1b]0;...` mudava o título, um `\\r` reescrevia a linha: um
    programa de teste injectava sequências no terminal de quem via o diff.
    Aqui, cada caractere de controlo (C0, DEL e C1) vira texto visível
    (`\\x1b`, `\\r`, ...), como o `repr` já fazia no motor de Python. O tab
    fica, que é inofensivo e ajuda a ler.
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


#: Um espaço que o `textwrap` não corta. Usa-se para manter um `` `codigo com
#: espacos` `` numa linha só: a enfase e renderizada DEPOIS de refluir (os
#: codigos ANSI contam zero colunas e enganariam a medicao), por isso um par de
#: backticks partido pela dobra deixava de casar e os sinais apareciam no ecra.
_NAO_CORTA = "\u00a0"


def _protege_codigo(texto: str) -> str:
    """Troca os espacos dentro de `` `...` `` por um espaco que nao se corta."""
    return _CODE.sub(
        lambda m: "`" + m.group(1).replace(" ", _NAO_CORTA) + "`", texto
    )


#: Os delimitadores que vale a pena reequilibrar quando a dobra os corta. O
#: `*` do itálico fica de fora de propósito: um asterisco solto numa frase
#: («2 * 3») seria lido como abertura, e o remendo era pior que o problema.
_PARES = ("**", "`")


def _abertura_pendente(linha: str, pares: tuple[str, ...]) -> str:
    """Que delimitadores ficam abertos no fim desta linha, pela ordem em que
    abriram: `"**"`, `` "`" `` ou `` "**`" `` (código dentro de negrito).

    Dentro de código tudo é literal — também o `**` de `` `**kwargs` ``. A
    primeira versão só seguia um delimitador de cada vez e, dentro de um
    negrito, não via os backticks: esse `**` fechava o negrito, e a página
    `python-funcoes` mostrava `***args` e backticks soltos no ecrã.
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
    """Fecha e reabre a ênfase que a dobra cortou ao meio.

    A ênfase é renderizada **depois** de refluir — os códigos de escape ANSI
    contam zero colunas e enganariam a medição — e é renderizada linha a
    linha. Um `**assim**` que a dobra partisse ficava com a abertura numa linha
    e o fecho na outra: nenhuma das duas casava, e os asteriscos apareciam em
    bruto no ecrã. Era o que o enunciado do `make/030` mostrava.

    Só se mexe quando o parágrafo tem o delimitador **em número par**: assim um
    asterisco ou um backtick solto no texto fica como está, em vez de abrir um
    par que nunca existiu. Os `**` contam-se fora do código.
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
        #: Fecha-se ao contrário de como abriu: o código antes do negrito.
        fecho = ("`" if aberto.endswith("`") else "") + \
            ("**" if aberto.startswith("**") else "")
        saida.append(linha + fecho)
    return saida


def reflow(text: str, width: int, indent: str = "") -> list[str]:
    """Reflui o texto, juntando cada parágrafo antes de o cortar.

    Linhas de código, listas e tabelas passam intactas. Refluir linha a linha
    deixa o texto picado, o que num texto que existe para ensinar é um defeito
    a sério.
    """
    room = max(width - display_width(indent), 20)
    out: list[str] = []
    paragraph: list[str] = []

    def item(line: str, marker: str) -> None:
        """Um item de lista, dobrado com recuo pendente.

        Antes passava **intacto** e um item longo saía da margem. Dobrá-lo como
        prosa normal perdia o recuo e a continuação colava-se à margem, o que
        faz um item de três linhas parecer três itens.
        """
        pendente = indent + " " * display_width(marker)
        espaco = max(width - display_width(pendente), 20)
        pedacos = _equilibra(
            textwrap.wrap(line[len(marker):].strip(), espaco) or [""])
        out.append(indent + marker + pedacos[0])
        out.extend(pendente + pedaco for pedaco in pedacos[1:])

    def flush() -> None:
        if paragraph:
            joined = _protege_codigo(" ".join(paragraph))
            out.extend(
                indent + line.replace(_NAO_CORTA, " ")
                for line in _equilibra(textwrap.wrap(joined, room))
            )
            paragraph.clear()

    for line in text.strip("\n").split("\n"):
        stripped = line.lstrip()
        #: Código, tabelas, citações e desenhos com caracteres de caixa passam
        #: intactos: dobrá-los estraga-os.
        verbatim = (
            line.startswith("    ")
            or stripped.startswith(("|", "#", ">", "└", "├", "│"))
        )
        #: Listas, pelo contrário, dobram com recuo pendente.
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


#: `*assim*`, mas não um `*` solto nem o `**` do negrito, que já correu antes.
#: Como no markdown, o asterisco de abertura cola-se à palavra seguinte e o de
#: fecho à anterior: `2 * 3 * 4` numa frase não é itálico.
_ITALIC = re.compile(r"(?<!\*)\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*(?!\*)")

#: Marca onde estava cada pedaço de código enquanto a ênfase corre à volta.
_GUARDA = "\x00{}\x00"
_GUARDADO = re.compile(r"\x00(\d+)\x00")


def inline(text: str, palette: Palette) -> str:
    """Renderiza a ênfase do markdown leve usado no conteúdo.

    `**assim**` fica em negrito, `*assim*` fica esmaecido e `` `assim` `` fica em
    âmbar. Só estes três: o conteúdo não usa mais nada, e um renderizador de
    markdown completo seria muito mais código para nenhum ganho.

    O itálico foi acrescentado depois: as páginas usam-no para os termos
    técnicos (`*globbing*`, `*double free*`, `*recursive*`) e os asteriscos
    apareciam em bruto no ecrã. O negrito corre **primeiro**, senão o `*` do
    itálico comia metade de cada `**`.

    **O código fica de fora da ênfase.** Corria por último, e o itálico
    via os asteriscos de dentro dele: `` `char *`, `p + 1` … `int *` `` perdia
    os dois `*` e esmaecia o que estava no meio, `` `*p` `` ficava `p` e
    `` `a*b*c` `` ficava `abc` — em C, o asterisco é metade do sentido. Agora
    cada pedaço de código é posto de lado antes e volta no fim, intacto.
    """
    guardados: list[str] = []

    def guarda(m: re.Match) -> str:
        guardados.append(m.group(1))
        return _GUARDA.format(len(guardados) - 1)

    text = _CODE.sub(guarda, text)
    text = _BOLD.sub(lambda m: palette.bold(m.group(1)), text)
    text = _ITALIC.sub(lambda m: palette.dim(m.group(1)), text)
    return _GUARDADO.sub(
        lambda m: palette.amber(guardados[int(m.group(1))]), text)


class Canvas:
    """Acumula as linhas de um ecrã e desenha-o de uma vez.

    Desenhar de uma vez evita o ecrã a aparecer aos pedaços, e permite medir
    tudo contra a mesma largura.
    """

    def __init__(
        self,
        palette: Palette | None = None,
        width: int | None = None,
        tema: "Tema | None" = None,
    ) -> None:
        self.palette = palette or Palette()
        self.width = width or terminal_width()
        #: O aspecto é dados: réguas, setas, marcas e ícones. Um ecrã desenha-se
        #: igual nos dois temas e sai diferente, sem um `if` pelo meio.
        self.tema = tema or SIMPLES
        self.lines: list[str] = []
        self.selecionaveis: list[tuple[str, int]] = []
        """As linhas de lista que se podem escolher com as setas: a tecla que
        as abre (o número) e o índice da linha. `rows` e `options` registam-nas
        sozinhas, por isso qualquer lista numerada ganha cursor sem mais nada."""

    # -- blocos ------------------------------------------------------------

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
        """Desenha uma tabela de markdown, dobrando-a se não couber.

        As tabelas são metade do valor das páginas da biblioteca, e uma tabela
        não se pode refluir como prosa: as colunas perdem o sentido. Mas num
        terminal estreito ela passava da margem e desalinhava o resto da página.

        Por isso: **se couber, fica como está**; se não couber, cada linha passa
        a ser o primeiro campo e, por baixo e recuada, a explicação. Perde-se o
        alinhamento em colunas e ganha-se a legibilidade — e nada se perde do
        conteúdo.
        """
        corpo = [r for r in rows if not self._is_separator(r)]
        if not corpo:
            return
        celulas = [self._cells(r) for r in corpo]
        #: Um cabeçalho de células vazias (`| | |`) não é um cabeçalho: é um
        #: truque de markdown para não ter um. Imprimi-lo dava uma linha em
        #: branco a fingir de título.
        tem_cabecalho = len(celulas) > 1 and any(c for c in celulas[0])
        if len(celulas) > 1 and not any(c for c in celulas[0]):
            celulas = celulas[1:]
            corpo = corpo[1:]
            tem_cabecalho = False

        #: Renderiza-se a ênfase **antes** de medir. A primeira versão media o
        #: texto com os `*` e só depois os removia, e cada linha com um termo em
        #: itálico ficava dois caracteres desalinhada.
        def render(campo: str) -> str:
            return inline(campo, self.palette) if markup else campo

        prontas = [[render(c) for c in linha] for linha in celulas]
        colunas = max(len(c) for c in prontas)
        larguras = [
            max(display_width(c[i]) if i < len(c) else 0 for c in prontas)
            for i in range(colunas)
        ]
        #: `indent` + colunas + dois espaços entre cada par.
        precisa = display_width(indent) + sum(larguras) + 2 * (colunas - 1)
        if precisa <= self.width:
            #: Alinhada, e **sem os pipes**: eram markdown em bruto a aparecer
            #: no ecrã, e a tabela já se lê pelas colunas.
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
                #: O cabeçalho da tabela vira um rótulo da secção.
                titulo = " · ".join(c for c in campos if c)
                if titulo:
                    #: O rótulo também dobra. Três colunas com nomes longos
                    #: — «what you write · what happens · what you wanted» —
                    #: passavam da margem a 40 colunas, e uma linha que
                    #: transborda desalinha a página toda a partir dali.
                    for parte in reflow(titulo.upper(), self.width, indent):
                        self.lines.append(self.palette.grey(parte))
                continue
            #: A primeira célula também dobra: havia uma, no `compilar.fr`,
            #: com 40 colunas de largura.
            for parte in reflow(primeiro, self.width, indent):
                self.lines.append(render(parte))
            for extra in resto:
                if not extra:
                    continue
                for parte in reflow(extra, self.width, indent + "    "):
                    self.lines.append(render(parte) if markup else parte)

    def text(self, body: str, indent: str = " ", markup: bool = True) -> "Canvas":
        """Escreve um bloco de texto, refluído e com a ênfase renderizada.

        Os enunciados e as explicações são escritos em markdown leve, por isso
        sem isto apareciam literalmente `**enter**` e `` `pwd` `` no ecrã.
        A renderização é feita **depois** de refluir, porque os códigos de
        escape ANSI contam zero colunas e enganariam a medição.
        """
        linhas = reflow(body, self.width, indent)
        i = 0
        while i < len(linhas):
            line = linhas[i]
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
            # As secções das páginas da biblioteca são `## Título`. Sem isto
            # apareciam literalmente, com os cardinais à vista.
            #: O `reflow` deixa as linhas que começam por `#` intactas, de
            #: propósito — não as quer picar. Mas um título longo passava da
            #: margem num terminal estreito, e eram os 30 últimos transbordos
            #: da ferramenta. Dobra-se aqui, já depois de saber que é um título.
            if stripped.startswith("## "):
                for parte in reflow(stripped[3:].strip().upper(),
                                    self.width, indent):
                    self.lines.append(self.palette.grey(parte))
            elif stripped.startswith("# "):
                for parte in reflow(stripped[2:].strip(), self.width, indent):
                    self.lines.append(self.palette.bold(parte))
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
        #: Dobra, com recuo: um título de página longo saía da margem num
        #: terminal estreito, e eram os últimos transbordos da ferramenta.
        for parte in reflow(text, self.width, " "):
            self.lines.append(self.palette.bold(parte))
        return self

    def label(self, text: str) -> "Canvas":
        for parte in reflow(text.upper(), self.width, " "):
            self.lines.append(self.palette.grey(parte))
        return self

    def logo(self) -> "Canvas":
        """O logótipo, se o tema tiver um e couber.

        A 40 colunas ainda cabe (tem 12); abaixo disso não se desenha, porque
        um logótipo cortado é pior do que nenhum.
        """
        if not self.tema.tem_logo:
            return self
        largura = max(display_width(linha) for linha in self.tema.logo)
        if largura + 2 > self.width:
            return self
        for linha in self.tema.logo:
            self.lines.append(" " + self.palette.amber(linha))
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
            prefix = "".join(f"{c} {self.tema.seta} " for c in trail)
            line = truncate(prefix + here, self.width - 2)
            if trail and prefix in line:
                shown = self.palette.grey(prefix) + line[len(prefix):]
            else:
                shown = line
            self.lines.append(" " + shown)
        self._rule(self.tema.regua)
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
            if key:
                self.selecionaveis.append((key, len(self.lines)))
            self.lines.append(prefix + truncate(label, max(room, 8)))
        return self

    def destaca(self, indice: int) -> None:
        """Marca a linha `indice` das selecionáveis com o cursor das setas.

        As listas começam todas por dois espaços de margem; o cursor ocupa-os,
        por isso nada se mexe de lugar quando ele passa.
        """
        if not 0 <= indice < len(self.selecionaveis):
            return
        _, n = self.selecionaveis[indice]
        linha = self.lines[n]
        cursor = self.palette.cyan(self.palette.bold(self.tema.seta)) + " "
        self.lines[n] = cursor + (linha[2:] if linha.startswith("  ")
                                  else linha)

    def options(
        self, items: list[tuple[str, str, str, str, bool]]
    ) -> "Canvas":
        """Um menu numerado: marca, número, título e detalhe.

        Os títulos ficam numa coluna alinhada, e o detalhe na seguinte — mas só
        enquanto o detalhe tiver espaço para ser lido. Num terminal estreito,
        alinhar à largura do título mais comprido deixaria o detalhe reduzido a
        três letras e um «…», por isso aí ele desce para a linha de baixo,
        recuado. O menu é a primeira coisa que se lê na ferramenta.

        O detalhe é texto simples: a ênfase não se renderiza aqui de propósito,
        porque o detalhe é todo esmaecido e um `código` em âmbar dentro de uma
        linha esmaecida discute com ela.
        """
        key_width = max((display_width(k) for _, k, _, _, _ in items), default=0)
        prefixos = {}
        for mark, key, _, _, _ in items:
            prefixos[key] = f"  {mark} {pad(key, key_width)}  "
        margem = max((display_width(v) for v in prefixos.values()), default=0)
        titulo_width = max((display_width(t) for _, _, t, _, _ in items),
                           default=0)
        #: Abaixo disto o detalhe deixa de caber na mesma linha de forma legível.
        espaco = self.width - margem - titulo_width - 2
        lado_a_lado = espaco >= 18

        #: Cortar **antes** de colorir: o `truncate` conta caracteres e um
        #: código de escape ANSI não ocupa colunas nenhumas no ecrã, por isso
        #: cortar texto já colorido mede a mais e pode partir a sequência ao
        #: meio — o que deixa um `[1m` à vista.
        def estilo(texto: str, apagado: bool) -> str:
            return (self.palette.grey(texto) if apagado
                    else self.palette.bold(texto))

        for mark, key, title, detail, dim in items:
            prefixo = prefixos[key]
            if key:
                self.selecionaveis.append((key, len(self.lines)))
            if not detail:
                self.lines.append(
                    prefixo + estilo(truncate(title, self.width - margem), dim))
                continue
            if lado_a_lado:
                self.lines.append(
                    prefixo
                    + pad(estilo(truncate(title, titulo_width), dim),
                          titulo_width)
                    + "  " + self.palette.grey(truncate(detail, espaco))
                )
                continue
            self.lines.append(
                prefixo + estilo(truncate(title, self.width - margem), dim))
            recuo = " " * margem
            for linha in reflow(detail, self.width, recuo):
                self.lines.append(
                    recuo
                    + self.palette.grey(
                        truncate(linha.lstrip(), self.width - margem))
                )
        return self

    def bar(self, done: int, total: int, cells: int = 12) -> str:
        filled = int(round(cells * done / total)) if total else 0
        return self.palette.green("█" * filled) + self.palette.grey("░" * (cells - filled))

    def segments(self, parts: list[str], gap: str = "   ") -> "Canvas":
        """Segmentos de estado numa linha, descendo o que não couber.

        Três segmentos juntos com espaços fixos transbordavam num terminal
        estreito, e uma linha que passa da margem desalinha tudo o que vem
        depois. Agora juntam-se enquanto couberem.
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
        #: Um segmento sozinho maior que a largura não tem onde descer, e
        #: passava da margem. Corta-se: a alternativa é desalinhar o ecrã.
        self.lines = [
            linha if display_width(linha) <= self.width
            else truncate(linha, self.width)
            for linha in self.lines
        ]
        return self

    def meter(self, tag: str, label: str, done: int, total: int) -> "Canvas":
        """Uma linha de medidor: etiqueta, rótulo, barra e contagem.

        O rótulo e a barra **encolhem com a largura**. A primeira versão tinha
        um `ljust(18)` e uma barra de 12 células fixos, o que dava 41 colunas e
        transbordava em qualquer terminal de 40 — e o bloco inteiro de seis
        níveis transbordava de uma vez.
        """
        contagem = f"{done}/{total}"
        #: `  N ` + rótulo + ` ` + barra + ` ` + contagem
        espaco = self.width - 4 - 2 - display_width(contagem)
        barra = max(6, min(12, espaco // 2))
        rotulo_w = max(6, espaco - barra)
        rotulo = truncate(label, rotulo_w).ljust(rotulo_w)
        self.lines.append(
            f"  {tag} {self.palette.grey(rotulo)}"
            f" {self.bar(done, total, barra)} {contagem}"
        )
        return self

    # -- saída -------------------------------------------------------------

    def render(self) -> str:
        texto = "\n".join(self.lines)
        if getattr(self.tema, "so_ascii", False):
            from .tema import so_ascii

            texto = so_ascii(texto)
        return texto

    def show(self, clear: bool = True) -> None:
        #  Limpa também sem cores quando há um terminal: no ecrã de aplicação,
        #  um desenho que não limpa fica por cima do anterior.
        from .terminal import LIMPAR, interativo

        if clear and (self.palette.enabled or interativo()):
            print(LIMPAR, end="")
        print(self.render())
