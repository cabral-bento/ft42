#!/usr/bin/env python3
"""Lê um subject da 42 em PDF e escreve os **factos** do contrato.

    python3 tools/ler_subject.py ~/Downloads/en.subject.pdf

Não guarda o enunciado nem o reproduz: o que sai daqui são nomes, protótipos,
funções permitidas, regras do Makefile e limites — o contrato que o motor
precisa de impor. O PDF fica onde está e não entra no repositório.

A regra desta ferramenta é **não inventar**. O que ela não conseguir ler com
certeza aparece na secção `CONFIRMAR À MÃO`, e não no TOML.

Precisa do `pdftotext` (poppler-utils), que não é uma dependência do ft42: é
uma ferramenta de quem constrói o conteúdo, não de quem o usa.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess as sp
import sys
from dataclasses import dataclass, field
from pathlib import Path

#  Os campos de uma caixa de função, tal como os subjects os escrevem.
CAMPOS = (
    "Program name",
    "Function name",
    "Function Name",
    "Prototype",
    "Turn-in directory",
    "Files to turn in",
    "Files to Submit",
    "Parameters",
    "Return value",
    "Return Value",
    "External functs.",
    "External functions",
    "External Function",
    "Libft authorized",
    "Description",
)

CANONICO = {
    "program name": "programa",
    "function name": "nome",
    "prototype": "prototipo",
    "turn-in directory": "pasta",
    "files to turn in": "ficheiros",
    "files to submit": "ficheiros",
    "parameters": "parametros",
    "return value": "retorno",
    "external functs.": "externas",
    "external functions": "externas",
    "external function": "externas",
    "libft authorized": "libft",
    "description": "descricao",
}

INICIO_CAMPO = re.compile(
    r"^\s{2,}(" + "|".join(re.escape(c) for c in CAMPOS) + r")\s{2,}(.*)$"
)


@dataclass
class Funcao:
    """Uma caixa do subject. Sem `nome` mas com `programa`, é a do projeto."""

    programa: str = ""
    nome: str = ""
    prototipo: str = ""
    externas: str = ""
    ficheiros: str = ""
    retorno: str = ""
    libft: str = ""
    pasta: str = ""
    linha: int = 0

    @property
    def permitidas(self) -> list[str]:
        """As funções externas que o subject permite a **esta** função."""
        texto = self.externas.strip().rstrip(".")
        if not texto or texto.lower() in {"none", "no", "-", "aucune"}:
            return []
        return [p.strip() for p in re.split(r"[,;]| and ", texto) if p.strip()]


@dataclass
class Subject:
    titulo: str = ""
    subtitulo: str = ""
    versao: str = ""
    funcoes: list[Funcao] = field(default_factory=list)
    regras_make: list[str] = field(default_factory=list)
    produz: str = ""
    ficheiros: str = ""
    avisos: list[str] = field(default_factory=list)
    permitidas: list[str] = field(default_factory=list)
    libft_autorizada: bool = False
    tarefas: list = field(default_factory=list)
    exemplos: list = field(default_factory=list)
    """Os `$> python3 …` de um subject sem exercícios numerados."""
    linguagem: str = "c"
    linter: str = ""
    imports: list[str] = field(default_factory=list)
    requer_readme: bool = False
    requer_norma: bool = False
    proibe_relink: bool = False
    regra_bonus: bool = False
    defines: list[str] = field(default_factory=list)
    padrao_cpp: str = ""


# ---------------------------------------------------------------------------
#  Extrair o texto
# ---------------------------------------------------------------------------


def texto_do_pdf(pdf: Path) -> str:
    if not shutil.which("pdftotext"):
        sys.exit("falta o `pdftotext`: instala o poppler-utils (apt install poppler-utils)")
    if not pdf.is_file():
        sys.exit(f"não encontro o PDF: {pdf}")
    saida = sp.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        capture_output=True, text=True, check=False,
    )
    if saida.returncode != 0 or not saida.stdout.strip():
        sys.exit(f"o `pdftotext` não leu nada de {pdf.name}: {saida.stderr.strip()[:200]}")
    return saida.stdout


# ---------------------------------------------------------------------------
#  Ler as caixas de função, respeitando as colunas
# ---------------------------------------------------------------------------


def le_funcoes(linhas: list[str]) -> tuple[list[Funcao], list[str]]:
    """Cada caixa é uma tabela de duas colunas que se estende por várias linhas.

    Uma linha nova de campo começa com a etiqueta; o que vem indentado depois
    pertence ao campo anterior. É por isso que não serve um `grep`: o protótipo
    do `ft_substr` ocupa duas linhas e a segunda não tem etiqueta nenhuma.
    """
    funcoes: list[Funcao] = []
    avisos: list[str] = []
    actual: Funcao | None = None
    campo = ""
    for numero, linha in enumerate(linhas, 1):
        achado = INICIO_CAMPO.match(linha)
        if achado:
            etiqueta = CANONICO.get(achado.group(1).strip().lower(), "")
            valor = achado.group(2).strip()
            if etiqueta in {"nome", "programa"}:
                if actual and (actual.nome or actual.programa):
                    funcoes.append(actual)
                actual = Funcao(linha=numero)
                setattr(actual, etiqueta, valor)
                campo = etiqueta
                continue
            if actual is None:
                continue
            campo = etiqueta
            if etiqueta and hasattr(actual, etiqueta):
                setattr(actual, etiqueta, valor)
            continue
        if actual is None or not campo or campo in {"nome", "programa"}:
            continue
        if not linha.strip():
            campo = ""
            continue
        #  continuação: a coluna da direita, com ou sem marca de lista
        if linha.startswith(" " * 8) and hasattr(actual, campo):
            linha = linha.replace("\u2022", " ")
            anterior = getattr(actual, campo)
            setattr(actual, campo, (anterior + " " + linha.strip()).strip())
    if actual and (actual.nome or actual.programa):
        funcoes.append(actual)
    for f in funcoes:
        if f.nome and not f.prototipo:
            avisos.append(f"a função {f.nome} (linha {f.linha}) ficou sem protótipo")
    return funcoes, avisos


def limpa_prototipo(bruto: str) -> str:
    """Corta o que a coluna arrastou e normaliza os espaços."""
    texto = " ".join(bruto.split())
    for corte in ("Files to Submit", "Files to turn in", "Turn-in directory",
                  "Parameters", "Return value", "Return Value",
                  "External functs.", "External Function", "Description"):
        pos = texto.find(corte)
        if pos > 0:
            texto = texto[:pos]
    texto = texto.strip()
    if texto.endswith("-"):
        texto = texto[:-1].strip()
    if texto and not texto.endswith(";"):
        texto += ";"
    return texto


# ---------------------------------------------------------------------------
#  O segundo formato: `Exercise N: Nome` com campos de dois pontos
#
#  Os subjects novos (os de Python, os de LLM) não usam as caixas de duas
#  colunas: escrevem `Directory:`, `Files to Submit:` e `Authorized:` em
#  linhas próprias, e dão o comportamento esperado em doctests. Esses doctests
#  são a parte valiosa: são casos de teste escritos por quem fez o exercício.
# ---------------------------------------------------------------------------


CAMPO_DOIS_PONTOS = re.compile(
    r"^\s*(Directory|Files to Submit|Files to submit|Files to turn in"
    r"|Authorized|Authorised|Forbidden|Turn-in directory)\s*:\s*(.*)$"
)
TITULO_EXERCICIO = re.compile(r"^\s*Exercise\s+(\d+)\s*:\s*(.+?)\s*$")
INDICE = re.compile(r"\.\s*\.\s*\.|\s{3,}\d{1,3}\s*$")


@dataclass
class Tarefa:
    """Um exercício de um subject do segundo formato."""

    numero: int
    nome: str
    pasta: str = ""
    ficheiros: list[str] = field(default_factory=list)
    autorizadas: list[str] = field(default_factory=list)
    exemplos: list[str] = field(default_factory=list)
    linha: int = 0


def _lista(valor: str) -> list[str]:
    return [p.strip() for p in re.split(r"[,;]", valor) if p.strip()]


def _ruido(linha: str) -> bool:
    """O cabeçalho e o número de página que o PDF mete a meio de um exemplo."""
    texto = linha.strip()
    return (re.fullmatch(r"\d{1,3}", texto) is not None
            or re.search(r"\S\s{12,}\S", linha) is not None)


def le_exemplos(linhas: list[str]) -> list[str]:
    """Os exemplos `$> …` de um subject inteiro, com a saída que mostram."""
    exemplos: list[str] = []
    actual: list[str] = []
    for linha in linhas:
        texto = linha.strip()
        if texto.startswith("$>"):
            if actual:
                exemplos.append("\n".join(actual))
            actual = [texto]
        elif actual:
            if not texto:
                exemplos.append("\n".join(actual))
                actual = []
            elif not _ruido(linha):
                actual.append(texto)
    if actual:
        exemplos.append("\n".join(actual))
    return exemplos


def _texto_toml(valor: str) -> str:
    return '"' + valor.replace("\\", "\\\\").replace('"', '\\"') + '"'


def caso_toml(exemplo: str, prefixo: str) -> list[str]:
    """Um exemplo como `[[...caso]]`: o comando (ou a função) e a saída.

    Sai sempre com `exato = false`: o leitor não sabe se a saída depende do
    acaso. Marca-se `exato = true` à mão, depois de confirmar no subject.
    """
    import shlex

    primeira, *resto = exemplo.splitlines()
    saida = "\n".join(resto)
    linhas = ["", f"[[{prefixo}caso]]"]
    if primeira.startswith(">>>"):
        achado = re.fullmatch(r"([A-Za-z_]\w*)\(\)", primeira[3:].strip())
        if not achado:
            return []
        linhas.append(f'funcao = "{achado.group(1)}"')
    else:
        try:
            partes = shlex.split(primeira[2:].strip())
        except ValueError:
            return []
        if not partes:
            return []
        linhas.append("comando = [" + ", ".join(_texto_toml(p) for p in partes)
                      + "]")
    if "'''" in saida:
        return []
    linhas.append("saida = '''\n" + saida + "\n'''")
    linhas.append("exato = false")
    return linhas


def le_tarefas(linhas: list[str]) -> list[Tarefa]:
    tarefas: list[Tarefa] = []
    actual: Tarefa | None = None
    doctest: list[str] = []
    #: O campo cuja lista acabou numa vírgula: a linha seguinte continua-o.
    #: O PDF parte listas compridas em duas linhas, e a segunda perdia-se —
    #: `set.intersection()` deixava de estar autorizado sem ninguém saber.
    continua: str | None = None

    def fecha_doctest() -> None:
        if actual is not None and doctest:
            actual.exemplos.append("\n".join(doctest))
        doctest.clear()

    for numero, linha in enumerate(linhas, 1):
        titulo = TITULO_EXERCICIO.match(linha)
        if titulo and not INDICE.search(linha):
            fecha_doctest()
            actual = Tarefa(numero=int(titulo.group(1)),
                            nome=titulo.group(2).strip(), linha=numero)
            tarefas.append(actual)
            continue
        if actual is None:
            continue
        campo = CAMPO_DOIS_PONTOS.match(linha)
        if continua and not campo and linha.strip():
            mais = _lista(linha.strip())
            if continua == "files":
                actual.ficheiros += mais
            else:
                actual.autorizadas += mais
            continua = continua if linha.rstrip().endswith(",") else None
            continue
        continua = None
        if campo:
            fecha_doctest()
            etiqueta = campo.group(1).lower()
            valor = campo.group(2).strip()
            if etiqueta.startswith(("directory", "turn-in")):
                actual.pasta = valor
            elif etiqueta.startswith("files"):
                actual.ficheiros = _lista(valor)
                continua = "files" if valor.endswith(",") else None
            elif etiqueta.startswith(("authorized", "authorised")):
                actual.autorizadas = _lista(valor)
                continua = "authorized" if valor.endswith(",") else None
            continue
        if linha.strip().startswith((">>>", "$>")):
            fecha_doctest()
            doctest.append(linha.strip())
            continue
        if doctest and _ruido(linha):
            continue
        if doctest:
            if linha.strip():
                doctest.append(linha.strip())
            else:
                fecha_doctest()
    fecha_doctest()
    return [t for t in tarefas if t.ficheiros or t.exemplos]


# ---------------------------------------------------------------------------
#  As regras comuns
# ---------------------------------------------------------------------------


def le_regras(texto: str, s: Subject) -> None:
    baixo = texto.lower()
    s.requer_norma = ("norminette" in baixo
                      or "in accordance with the norm" in baixo
                      or "conformément à la norme" in baixo)
    s.proibe_relink = "relink" in baixo
    s.regra_bonus = "bonus rule" in baixo
    s.requer_readme = "readme.md" in baixo

    achado = re.search(r"Version:\s*([\d.]+)", texto)
    if achado:
        s.versao = achado.group(1)

    if re.search(r"Python\s*3", texto):
        s.linguagem = "python"
    if "flake8" in baixo:
        s.linter = "flake8"
    elif "norminette" in baixo:
        s.linter = "norminette"
    #  os capítulos de imports autorizados dos subjects de Python
    achado = re.search(r"Authorized Imports\s*\n(.*?)\n\s*(?:IV\.|V\.|Chapter|Forbidden)",
                       texto, re.S)
    if achado:
        s.imports = [linha.strip(" \u2022\t")
                     for linha in achado.group(1).splitlines()
                     if linha.strip(" \u2022\t")][:12]

    #  "your Makefile must contain at least the rules $(NAME), all, clean, ..."
    achado = re.search(r"rules?\s+((?:\$\(NAME\)|all|clean|fclean|re|bonus|,|\s|and)+)",
                       texto)
    if achado:
        cru = achado.group(1).replace("$(NAME)", "NAME")
        s.regras_make = [
            r for r in re.split(r"[,\s]+and\s+|[,\s]+", cru)
            if r in {"NAME", "all", "clean", "fclean", "re", "bonus"}
        ]

    #  o que o make tem de produzir
    for padrao in (r"\b(lib[a-z_]*\.a)\b", r"program named\s+`?([a-z_0-9]+)`?",
                   r"Expected files?\s*:\s*([A-Za-z_0-9.]+)"):
        achado = re.search(padrao, texto)
        if achado:
            s.produz = achado.group(1)
            break

    achado = re.search(r"Files to (?:Submit|turn in)\s{2,}(.+)", texto)
    if achado:
        s.ficheiros = " ".join(achado.group(1).split())

    s.defines = sorted(set(re.findall(r"-D\s*([A-Z_][A-Z_0-9]*)", texto)))
    achado = re.search(r"-std=(c\+\+\d+)", texto)
    if achado:
        s.padrao_cpp = achado.group(1)


# ---------------------------------------------------------------------------
#  Escrever
# ---------------------------------------------------------------------------


def toml_de(s: Subject) -> str:
    linhas: list[str] = []
    ident = re.sub(r"[^a-z0-9]+", "_", s.titulo.lower()).strip("_")
    linhas.append("#  Factos lidos do subject. O enunciado não é guardado nem reproduzido.")
    linhas.append("")
    linhas.append("[subject]")
    linhas.append(f'id = "{ident}"')
    linhas.append(f'name = "{s.titulo}"')
    linhas.append(f'version = "{s.versao or "?"}"')
    if s.produz:
        linhas.append(f'produces = "{s.produz}"')
    linhas.append(f"norm = {str(s.requer_norma).lower()}")
    if s.regra_bonus:
        linhas.append("bonus_rule = true")
    if s.regras_make:
        regras = ", ".join(f'"{r.lower().replace("name", "all")}"'
                           for r in s.regras_make if r != "NAME")
        linhas.append(f"make_rules = [{regras}]")
    if s.defines:
        linhas.append("defines = [" + ", ".join(f'"{d}"' for d in s.defines) + "]")
    if s.padrao_cpp:
        linhas.append(f'std = "{s.padrao_cpp}"')
    if s.permitidas:
        linhas.append("allowed = [" + ", ".join(f'"{p}"' for p in s.permitidas) + "]")
    if s.libft_autorizada:
        linhas.append("#  o subject autoriza a tua libft dentro deste projeto")

    if s.linguagem != "c":
        linhas.append(f'linguagem = "{s.linguagem}"')
    if s.linter:
        linhas.append(f'linter = "{s.linter}"')
    if s.imports:
        linhas.append("#  imports que o subject autoriza:")
        for i in s.imports:
            linhas.append(f"#    {i}")

    for tarefa in s.tarefas:
        linhas.append("")
        linhas.append("[[exercicio]]")
        linhas.append(f"numero = {tarefa.numero}")
        linhas.append(f'nome = "{tarefa.nome}"')
        if tarefa.pasta:
            linhas.append(f'pasta = "{tarefa.pasta}"')
        if tarefa.ficheiros:
            linhas.append("ficheiros = ["
                          + ", ".join(f'"{f}"' for f in tarefa.ficheiros) + "]")
        if tarefa.autorizadas:
            linhas.append("autorizadas = ["
                          + ", ".join(f'"{a}"' for a in tarefa.autorizadas) + "]")
        for exemplo in tarefa.exemplos[:8]:
            linhas += caso_toml(exemplo, "exercicio.")
    if not s.tarefas:
        for exemplo in s.exemplos[:20]:
            linhas += caso_toml(exemplo, "")

    obrigatorias = [f for f in s.funcoes if f.prototipo]
    if obrigatorias:
        linhas.append("")
        linhas.append("prototypes = [")
        for f in obrigatorias:
            linhas.append(f'  "{limpa_prototipo(f.prototipo)}",')
        linhas.append("]")
        linhas.append("")
        linhas.append("#  O subject diz, por função, o que ela pode usar de fora.")
        linhas.append("[allowed_por_funcao]")
        for f in obrigatorias:
            permitidas = ", ".join(f'"{p}"' for p in f.permitidas)
            linhas.append(f"{f.nome} = [{permitidas}]")
    return "\n".join(linhas) + "\n"


def main() -> int:
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("pdf", type=Path)
    analisador.add_argument("--toml", type=Path,
                            help="onde escrever; sem isto, imprime")
    args = analisador.parse_args()

    texto = texto_do_pdf(args.pdf)
    linhas = texto.splitlines()
    s = Subject()
    uteis = [linha.strip() for linha in linhas[:12] if linha.strip()]
    if uteis:
        s.titulo = uteis[0]
        if len(uteis) > 1:
            s.subtitulo = uteis[1]
    le_regras(texto, s)
    s.tarefas = le_tarefas(linhas)
    if not s.tarefas:
        s.exemplos = le_exemplos(linhas)
    caixas, s.avisos = le_funcoes(linhas)
    s.funcoes = [c for c in caixas if c.nome]
    for caixa in caixas:
        if caixa.nome:
            continue
        if caixa.programa and not s.produz:
            s.produz = " ".join(caixa.programa.split())
        if caixa.externas and not s.permitidas:
            s.permitidas = caixa.permitidas
        if caixa.ficheiros and not s.ficheiros:
            s.ficheiros = " ".join(caixa.ficheiros.split())
        if caixa.libft:
            s.libft_autorizada = caixa.libft.strip().lower().startswith(("yes", "oui"))
    #  nos subjects sem caixa de projeto, o `External Function` aparece solto
    if not s.permitidas:
        achado = re.search(r"External Functions?\s*\n+\s*[\u2022*-]?\s*(.+?)\n\s*\n",
                           texto, re.S)
        if achado:
            cru = achado.group(1).replace("\u2022", " ")
            s.permitidas = [p.strip() for p in re.split(r"[,;\n]", cru)
                            if p.strip() and " " not in p.strip()]

    saida = toml_de(s)
    if args.toml:
        args.toml.write_text(saida)
        print(f"escrito: {args.toml}")
    else:
        print(saida)

    print("#  ---------------------------------------------------------------")
    print(f"#  {args.pdf.name}: {s.titulo} — versão {s.versao or '?'}")
    print(f"#  {len(s.funcoes)} funções com caixa, "
          f"{len([f for f in s.funcoes if f.prototipo])} com protótipo")
    print(f"#  {len(s.tarefas)} exercícios com ficheiros, "
          f"{sum(len(t.exemplos) for t in s.tarefas)} doctests, "
          f"linguagem {s.linguagem}")
    print("#")
    print("#  CONFIRMAR À MÃO:")
    for aviso in s.avisos:
        print(f"#    - {aviso}")
    if not s.produz:
        print("#    - não consegui ler o que o make tem de produzir")
    if not s.regras_make:
        print("#    - não consegui ler as regras do Makefile")
    if s.requer_readme:
        print("#    - exige README.md na raiz (regra nova nas versões 19.x)")
    if s.proibe_relink:
        print("#    - proíbe relink (o motor já verifica)")
    print("#    - a divisão entre obrigatório e bónus não é inferida: decide-a tu")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
