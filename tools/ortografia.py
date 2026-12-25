"""Puts the Portuguese of the packs in the current spelling, with its accents.

    python3 tools/ortografia.py            # says what would change, and where
    python3 tools/ortografia.py --escreve  # changes it

It only touches what the student reads in Portuguese, and in it only words:
never code, terminal examples, file names, or the texts of other authors. The
words are in `tools/ortografia.tsv`, one per line, and a word that has two
readings (`e` and `é`) is only changed next to the words that settle it.
`test_ortografia.py` runs it: a text that would change fails the test.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Iterator
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PACKS = RAIZ / "src" / "ft42" / "packs"
TABELA = Path(__file__).with_name("ortografia.tsv")

#: Ranks 02 to 06 in C are other people's work (see NOTICE): not one byte.
IMPORTADOS = {f"exames/rank0{n}.toml" for n in range(2, 7)}

#: The keys whose text the student reads in Portuguese.
CHAVES = "title|statement|explanation|hints|name|notes|nota|pt"

_CADEIA = r'"""(?:\\.|[^\\])*?"""|"(?:\\.|[^"\\\n])*"' r"|'''.*?'''|'[^'\n]*'"
_ABRE = re.compile(rf"^[ \t]*({CHAVES})[ \t]*=[ \t]*(\[)?", re.M)
_TEXTO = re.compile(_CADEIA + r"|#[^\n]*|\]", re.S)

#: A title that is the name of a function, as in the exams.
_NOME = re.compile(r'"[a-z0-9_]+"')

#: Whole lines that are not prose: the exam header and indented code.
_LINHA_FORA = re.compile(
    r"    |\t|Assignment name|Expected files|Allowed functions")

#: A line that opens a terminal example, which goes on to the next blank line.
_TERMINAL = re.compile(r"\$>?(?:\s|$)")

#: What is not prose inside a paragraph: `code` and links.
_FORA = re.compile(
    r"(`+)(?!`).+?(?<!`)\1(?!`)|\]\([^)\n]*\)|<[^>\n]*>", re.S)

_PALAVRA = re.compile(
    r"(?<![\w./\\$%~@+-])(?<!\w\*\*)[^\W\d_]+(?:-[^\W\d_]+)*"
    r"(?![\w/\\(=]|\.\w|-\w|\*\*\w)")


def ficheiros(packs: Path = PACKS) -> list[Path]:
    """The files with Portuguese the student reads."""
    tomls = [f for f in packs.rglob("*.toml")
             if "i18n" not in f.parts and f.name != "etiquetas.toml"
             and f.relative_to(packs).as_posix() not in IMPORTADOS]
    return sorted([*tomls, *(packs / "library").glob("*.pt.md")])


def textos(fonte: str, toml: bool) -> Iterator[tuple[int, int]]:
    """Where each text the student reads starts and ends, in the file."""
    if not toml:
        yield 0, len(fonte)
        return
    pos = 0
    qualquer = re.compile(r"^[ \t]*(?:[\w-]+|\"[^\"\n]*\")[ \t]*=[ \t]*(\[)?", re.M)
    while m := qualquer.search(fonte, pos):
        le = bool(_ABRE.match(fonte, m.start()))
        pos = m.end()
        while s := _TEXTO.search(fonte, pos):
            if not m[1] and s.start() != pos:
                break
            pos = s.end()
            if s[0] == "]" or s[0][0] == "#":
                if s[0] == "]":
                    break
                continue
            if le and not (m[0].split()[0] == "title" and _NOME.fullmatch(s[0])):
                aspas = 3 if s[0][:3] in ('"""', "'''") else 1
                yield s.start() + aspas, s.end() - aspas
            if not m[1]:
                break


def prosa(texto: str) -> Iterator[tuple[int, int]]:
    """The stretches of a text that are prose."""
    paragrafo: int | None = None
    cerca = terminal = False
    pos = 0
    for linha in [*texto.splitlines(keepends=True), ""]:
        marca = linha.startswith("```")
        terminal = bool(linha.strip()) and (
            terminal or bool(_TERMINAL.match(linha)))
        fora = (cerca or marca or terminal or not linha.strip()
                or bool(_LINHA_FORA.match(linha)))
        if fora and paragrafo is not None:
            yield from _sem_codigo(texto, paragrafo, pos)
            paragrafo = None
        elif not fora and paragrafo is None:
            paragrafo = pos
        cerca ^= marca
        pos += len(linha)


def _sem_codigo(texto: str, inicio: int, fim: int) -> Iterator[tuple[int, int]]:
    for m in _FORA.finditer(texto, inicio, fim):
        yield inicio, m.start()
        inicio = m.end()
    yield inicio, fim


def tabela(ficheiro: Path = TABELA) -> dict[str, str]:
    linhas = ficheiro.read_text(encoding="utf-8").splitlines()
    return dict(x.split("\t") for x in linhas if x and x[0] != "#")


def _como(modelo: str, novo: str) -> str:
    if modelo.isupper() and len(modelo) > 1:
        return novo.upper()
    return novo[0].upper() + novo[1:] if modelo[0].isupper() else novo


class Conversor:
    def __init__(self, trocas: dict[str, str]):
        self.palavras = {a: b for a, b in trocas.items() if " " not in a}
        self.frases = [
            (re.compile(r"(?<![\w*-])" + r"\s+".join(
                f"({re.escape(p)})" for p in a.split()) + r"(?![\w-])", re.I),
             b.split())
            for a, b in trocas.items() if " " in a]

    def _palavra(self, m: re.Match) -> str:
        novo = self.palavras.get(m[0].lower())
        return _como(m[0], novo) if novo else m[0]

    def trecho(self, texto: str, inicio: int, fim: int) -> str:
        """One stretch of prose, converted; what is around it counts as well."""
        partes = []
        for m in _PALAVRA.finditer(texto, inicio, fim):
            partes += [texto[inicio:m.start()], self._palavra(m)]
            inicio = m.end()
        novo = "".join([*partes, texto[inicio:fim]])
        for padrao, palavras in self.frases:
            novo = padrao.sub(lambda m, p=palavras: self._frase(m, p), novo)
        return novo

    @staticmethod
    def _frase(m: re.Match, palavras: list[str]) -> str:
        partes, fim = [], m.start()
        for i, novo in enumerate(palavras, 1):
            partes += [m.string[fim:m.start(i)],
                       m[i] if m[i].lower() == novo else _como(m[i], novo)]
            fim = m.end(i)
        return "".join(partes)

    def texto(self, texto: str) -> str:
        partes, pos = [], 0
        for a, b in prosa(texto):
            partes += [texto[pos:a], self.trecho(texto, a, b)]
            pos = b
        return "".join([*partes, texto[pos:]])

    def ficheiro(self, fonte: str, toml: bool) -> str:
        partes, pos = [], 0
        for a, b in textos(fonte, toml):
            partes += [fonte[pos:a], self.texto(fonte[a:b])]
            pos = b
        return "".join([*partes, fonte[pos:]])


def mudancas(packs: Path = PACKS) -> Iterator[tuple[Path, str, str]]:
    """Each file that would change, with its text before and after."""
    conversor = Conversor(tabela())
    for f in ficheiros(packs):
        antes = f.read_bytes().decode()
        depois = conversor.ficheiro(antes, f.suffix == ".toml")
        if depois != antes:
            yield f, antes, depois


def main(argumentos: list[str]) -> int:
    total = 0
    for f, antes, depois in mudancas():
        for n, (a, b) in enumerate(zip(antes.split("\n"), depois.split("\n")), 1):
            if a != b:
                total += 1
                print(f"{f.relative_to(RAIZ)}:{n}\n  - {a.strip()}\n  + {b.strip()}")
        if "--escreve" in argumentos:
            f.write_bytes(depois.encode())
    print(f"{total} line(s)")
    return 1 if total and "--escreve" not in argumentos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
