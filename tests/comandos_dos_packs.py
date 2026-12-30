"""The programs an exercise calls, read from its text.

It is no shell: it looks at the words where a command goes, after taking out
quotes, comments and what a file is given. A name too many is seen at once in
`test_falta_a_ferramenta`. What it does not see: a program inside quotes, as in
`sh -c 'jq .'` or a script written with `printf`, and one whose name is in a
variable. An exercise with those says it itself, in `precisa`.
"""

from __future__ import annotations

import re

_FICHEIRO = re.compile(
    r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n[ \t]*\2(?=\n|$)", re.DOTALL)
_ASPAS = re.compile(r"'[^']*'|\"(?:[^\"$]|\$\([^()]*\)|\$)*\"")
_LIXO = [(re.compile(padrao, re.DOTALL | re.MULTILINE), por) for padrao, por in (
    (r"(^|\s)#[^\n]*", r"\1"),                      # comments
    (r"\w+\+?=\([^()]*\)", ""),                     # a list
    (r"\$?\(\(.*?\)\)", "0"), (r"\$\{[^}]*\}", "$V"),
    (r"\[\[.*?\]\]", "true"),
    (r"^\s*[^\s()]+\)(?=\s)", ""),                  # `start)` in a `case`
    (r"\d*[<>]+&?\s*[^\s;|&()]*", " "))]            # redirections
_ANTES = {"if", "then", "else", "elif", "while", "until", "do", "!", "time"}
_CORREM_OUTRO = {"xargs", "-exec", "env", "exec", "command", "timeout", "nice"}
_NOME = re.compile(r"[a-z][\w+.-]*")

_DO_MAKE = {"CC": "cc", "CXX": "c++", "AR": "ar", "RM": "rm -f", "MAKE": "make"}


def de_shell(texto: str) -> set[str]:
    """The names, without the functions the text itself defines."""
    return _palavras(texto) - set(
        re.findall(r"^\s*(\w+)\s*\(\)", texto, re.MULTILINE))


def _palavras(texto: str) -> set[str]:
    achados: set[str] = set()
    texto = texto.replace("\\\n", " ")
    for ficheiro in _FICHEIRO.finditer(texto):
        if ficheiro[4].startswith("#!"):
            achados |= de_shell(ficheiro[4])
        elif "akefile" in ficheiro[3] + texto[:ficheiro.start()].rpartition(
                "\n")[2]:
            achados |= de_makefile(ficheiro[4])
    texto = re.sub(r"\\.", "_", _FICHEIRO.sub(r" \3", texto))
    for citado in _ASPAS.findall(texto):
        if citado[0] == '"':
            for dentro in re.findall(r"\$\(([^()]*)\)", citado):
                achados |= _palavras(dentro)
    texto = _ASPAS.sub("$Q", texto)
    for padrao, por in _LIXO:
        texto = padrao.sub(por, texto)
    for comando in re.split(r"[;|&\n(){}`]", texto):
        palavras = comando.split()
        while palavras and (palavras[0] in _ANTES
                            or re.match(r"\w+\+?=", palavras[0])):
            palavras.pop(0)
        achados.update(palavras[:1])
        for n, palavra in enumerate(palavras):
            if palavra in _CORREM_OUTRO:
                achados.update([p for p in palavras[n + 1:]
                                if not re.match(r"[-\d]|\w+=", p)][:1])
    return {a for a in achados if _NOME.fullmatch(a)}


def de_makefile(texto: str) -> set[str]:
    """The recipes, and the `$(shell ...)`."""
    texto = texto.replace("\\\n", " ")
    valores = {**_DO_MAKE, **dict(re.findall(
        r"^(\w+)\s*[:?]?=[ \t]*(.*)$", texto, re.MULTILINE))}
    for _ in range(4):
        texto = re.sub(r"\$[({](\w+)[)}]",
                       lambda m: valores.get(m[1], "$V"), texto)
    achados: set[str] = set()

    def chamada(m: re.Match) -> str:
        """`$(shell ...)` runs something. The others are make's functions."""
        if m[1].startswith("shell "):
            achados.update(_palavras(m[1].removeprefix("shell ")))
        return "$V"

    antes = ""
    while antes != texto:                           # from the inside out
        antes, texto = texto, re.sub(
            r"(?<!\$)\$\(([^()]*)\)", chamada, texto)
    for receita in re.findall(r"^\t[-@+ ]*(.*)$", texto, re.MULTILINE):
        achados |= _palavras(re.sub(r"\$[@<^*?+]", "$V", receita)
                             .replace("$$", "$"))
    return achados


def do_exercicio(e) -> set[str]:
    le = de_makefile if e.id.startswith("make/") else de_shell
    achados = le(e.solution) | le(e.starter)
    for caso in e.cases:
        for texto in (caso.setup, getattr(caso, "cena", ""),
                      *getattr(caso, "steps", ()),
                      *getattr(caso, "verifica", ())):
            achados |= de_shell(texto)
    return achados
