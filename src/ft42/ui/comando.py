"""A shell command in lines of the screen that can still be copied and run.

A line only ends where the shell takes a `\\` at its end: between two words, and
never inside quotes, where the spaces of the next line would enter the text.
"""

from __future__ import annotations

import re
from collections.abc import Callable

#: `case x in a)` closes a parenthesis nobody opened: inside a `$(` it would
#: look like the end of it.
_CASE = re.compile(r"\bcase\b")
_EXTGLOB = "?*+@!"


def _espacos(comando: str) -> list[tuple[int, int]] | None:
    """The runs of spaces a line can end at, or `None` when the command is not
    understood: guessing would give a line that does something else."""
    if "\n" in comando or _CASE.search(comando) and "$(" in comando:
        return None
    #: What is open: `'`, `"`, a backquote, `(`, `{` of `${`, `@` of `@(a|b)`.
    aberto: list[str] = []
    onde: list[tuple[int, int]] = []
    i, fim = 0, len(comando)
    while i < fim:
        ch, topo = comando[i], aberto[-1] if aberto else ""
        dois = comando[i:i + 2]
        if topo == "'":
            i = comando.find("'", i)
            if i < 0:
                return None
            aberto.pop()
        elif ch == "\\":
            i += 1
        elif topo == "`":
            if ch == "`":
                aberto.pop()
        elif dois in ("$(", "${"):
            aberto.append(dois[1])
            i += 1
        elif ch == "`":
            aberto.append(ch)
        elif ch == '"':
            if topo == '"':
                aberto.pop()
            else:
                aberto.append(ch)
        elif topo == '"':
            pass
        elif dois == "$'":
            texto = re.compile(r"\$'(?:[^'\\]|\\.)*'").match(comando, i)
            if texto is None:
                return None
            i = texto.end() - 1
        elif ch == "'":
            if topo == "{" and '"' in aberto:
                return None  # there it may be a letter like the others
            aberto.append(ch)
        elif ch == "}" and topo == "{":
            aberto.pop()
        elif ch == "(":
            aberto.append("@" if i and comando[i - 1] in _EXTGLOB else "(")
        elif ch == ")":
            if topo in ("(", "@"):
                aberto.pop()
        elif ch == "#" and topo != "{" and (
                not i or comando[i - 1] in " \t;&|("):
            #: A comment goes to the end of the line, and takes a `\` with it.
            return None if aberto else onde
        elif ch in " \t" and not set(aberto) - {"("}:
            j = i
            while j < fim and comando[j] in " \t":
                j += 1
            onde.append((i, j))
            i = j - 1
        i += 1
    return None if aberto else onde


def parte(comando: str, largura: int,
          mede: Callable[[str], int] = len) -> list[str] | None:
    """`comando` in lines of `largura` columns, or `None` if it has a piece
    wider than that: then it can only be copied whole."""
    if "\n" not in comando and mede(comando) <= largura:
        return [comando]
    onde = _espacos(comando)
    if onde is None:
        return None
    linhas, inicio, cabe = [], 0, None
    for i, j in (*onde, (len(comando), len(comando))):
        #: The last line has no ` \` at its end.
        resto = 2 if i < len(comando) else 0
        if mede(comando[inicio:i]) + resto > largura:
            if cabe is None:
                return None
            linhas.append(comando[inicio:cabe[0]] + " \\")
            inicio = cabe[1]
            if mede(comando[inicio:i]) + resto > largura:
                return None
        cabe = i, j
    return [*linhas, comando[inicio:]]
