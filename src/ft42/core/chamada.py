"""A Python function graded by what it returns.

A `call` case is an expression, `media([2, 4])`, that `lancachamada` evaluates
inside the box, once with the reference and once with the answer. What comes
back is a description of each value; this module compares the two and says the
difference the way the student would write the call.

What counts as the same value. The rule behind the table: what the signature in
the statement says is required, and what it does not say is not. `-> int` was
read by the student before writing; «returns the average» leaves the type open.

| expected          | returned            | verdict                              |
|-------------------|---------------------|--------------------------------------|
| `1`               | `True`              | fails: a number is not yes or no     |
| `True`            | `1`                 | fails, the same                      |
| `2.0`             | `2`                 | passes: an int fits where a float does|
| `2`               | `2.0`               | fails only if the signature says `int` (and not `float`) |
| `0.3`             | `0.1 + 0.2`         | passes: 1e-9 relative, 1e-12 near zero|
| `0.0`             | `-0.0`              | passes                               |
| NaN               | NaN                 | passes; an infinity needs its sign   |
| `"1"`             | `1`                 | fails, and so do `None` and `"None"` |
| `b"a"`            | `bytearray(b"a")`   | passes; `"a"` does not               |
| dict              | same, another order | passes, also if it is a `Counter`    |
| set               | `frozenset`         | passes; a list does not              |
| `(1, 2)`          | `[1, 2]`            | fails only if the signature says `tuple` |
| `[1, 2]`          | `(1, 2)`            | fails only if the signature says `list` |
| `[1, 2]`          | generator, `range`  | fails only if the signature says `list` (or `tuple`) |
| generator         | list                | fails only if the signature says `Iterator` or `Generator` |
| named tuple, `IntEnum`, subclass of `list` | the plain one | passes      |
| any other object  |                     | nobody can compare it: the exercise is broken, not the answer |

An exception passes if it is the one the case asks for, or a child of it. Its
text only counts when the case says `message = true`.

An argument that the function changes, and the reference does not, is a warning
and not a failure: the statement did not say it. An exercise that does ask for
it has a case that looks: `setup = "v = [3, 1]\\nordenada(v)"`, `call = "v"`.
"""

from __future__ import annotations

import ast
import difflib
import io
import json
import math
import re
import secrets
import shlex
import tokenize
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import runner
from .idioma import L
from .verdict import CHAMADA, Fault, Finding, Severity, comparacao

#: What the box may take to read the file, before the loose code that is
#: holding it gets skipped. It is part of the time of the case.
PRAZO_DE_LER = 3.0
#: Loose statements skipped one by one before skipping all of them.
SALTOS = 3
#: A title is one line of an 80-column screen. What does not fit goes to the
#: evidence, the call and the two values, and the screen breaks them in lines.
CABE_NO_TITULO = 75
CABE_A_CHAMADA = 60
CABE_O_VALOR = 40
#: Letters of a value before it is cut around the difference, and of a call
#: before it is one nobody will copy.
CABE_NA_PROVA = 196
CABE_DA_CHAMADA = 10_000


# ---------------------------------------------------------------------------
#  What the exercise asks for
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Pedido:
    """The functions and classes asked for, from the exercise's `signature`."""

    linhas: dict[str, str]
    """Each name at the margin, with its line as the student would write it."""
    devolve: dict[str, frozenset[str]]
    """The names in the return annotation, for functions and methods."""


@lru_cache(maxsize=512)
def pedido(signature: str) -> Pedido:
    """Reads `signature`: one `def` or `class` per line, methods indented.

    Raises `ValueError` for the author of the exercise.
    """
    linhas: dict[str, str] = {}
    devolve: dict[str, frozenset[str]] = {}
    for crua in signature.splitlines():
        if not crua.strip():
            continue
        linha = crua.strip().rstrip(":").rstrip()
        try:
            corpo = ast.parse(linha + ": pass").body
        except SyntaxError:
            corpo = []
        if len(corpo) != 1 or not isinstance(
                corpo[0], (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            raise ValueError(L(
                f"'signature' tem de ter um `def` ou `class` por linha: {linha!r}",
                f"'signature' needs one `def` or `class` per line: {linha!r}"))
        no = corpo[0]
        if not crua[0].isspace():
            linhas[no.name] = linha + ":"
        if not isinstance(no, ast.ClassDef) and no.returns is not None:
            nomes = {n.id for n in ast.walk(no.returns)
                     if isinstance(n, ast.Name)}
            nomes |= {n.attr for n in ast.walk(no.returns)
                      if isinstance(n, ast.Attribute)}
            devolve[no.name] = frozenset(n.lower() for n in nomes)
    if not linhas:
        raise ValueError(L("'signature' não tem nenhum `def` nem `class`",
                           "'signature' has no `def` and no `class`"))
    return Pedido(linhas, devolve)


def verifica_caso(signature: str, call: str, setup: str) -> None:
    """That the case is Python and uses something that was asked for."""
    nomes: set[str] = set()
    for texto, modo in ((setup, "exec"), (call, "eval")):
        try:
            arvore = ast.parse(texto, mode=modo)
        except (SyntaxError, ValueError) as exc:
            raise ValueError(L(f"não é Python: {texto!r} ({exc})",
                               f"it is not Python: {texto!r} ({exc})")) from exc
        nomes |= {n.id for n in ast.walk(arvore) if isinstance(n, ast.Name)}
    if not nomes & pedido(signature).linhas.keys():
        raise ValueError(L(
            f"o caso {call!r} não usa nada do que a 'signature' pede",
            f"the case {call!r} uses nothing the 'signature' asks for"))


@lru_cache(maxsize=512)
def variam(each: str) -> list[str]:
    """The names in `a in range(3) for b in (1, 4)`: `a` and `b`."""
    if not each.strip():
        return []
    try:
        no = ast.parse(f"[0 for {each.strip()}]", mode="eval").body
    except (SyntaxError, ValueError):
        no = None
    if not isinstance(no, ast.ListComp):
        raise ValueError(L(
            f"'each' escreve-se como `n in range(5)`: {each!r}",
            f"'each' is written like `n in range(5)`: {each!r}"))
    return list(dict.fromkeys(
        n.id for g in no.generators for n in ast.walk(g.target)
        if isinstance(n, ast.Name)))


def _lista(each: str) -> str:
    nomes = variam(each)
    return f"[({', '.join(nomes)},) for {each.strip()}]" if nomes else ""


def com_valores(texto: str, each: str, valores: list) -> str:
    """`dividir(a, b)` as `dividir(0, 21)`: what the student can type."""
    dito = {nome: mostra(v) for nome, v in zip(variam(each), valores)
            if comparavel(v)}
    if not dito:
        return texto
    texto = texto.strip()
    linhas = [linha.encode() for linha in texto.splitlines()]
    arvore = ast.parse(texto)
    #: `n ** 2` with -3 is `(-3) ** 2`; in `f(n)`, `f(-3)` is enough.
    em_conta = {id(filho) for no in ast.walk(arvore) if isinstance(
        no, (ast.BinOp, ast.UnaryOp, ast.Attribute, ast.Subscript))
        for filho in ast.iter_child_nodes(no)}
    nos = [n for n in ast.walk(arvore) if isinstance(n, ast.Name)
           and isinstance(n.ctx, ast.Load) and n.id in dito]
    #: From the end, so that the places of the others do not move.
    for no in sorted(nos, key=lambda n: (n.lineno, n.col_offset), reverse=True):
        linha = linhas[no.lineno - 1]
        valor = dito[no.id]
        if id(no) in em_conta and valor[0] == "-":
            valor = f"({valor})"
        linhas[no.lineno - 1] = (linha[:no.col_offset] + valor.encode()
                                 + linha[no.end_col_offset:])
    return "\n".join(linha.decode() for linha in linhas)


def tipos_pedidos(signature: str, call: str) -> frozenset[str]:
    """The types the signature promises for this call, in lower case.

    Only for the call itself, `f(x)` or `C().f(x)`: of `f(x)[0]` or
    `len(f(x))` the signature says nothing.
    """
    no = ast.parse(call.strip(), mode="eval").body
    if not isinstance(no, ast.Call):
        return frozenset()
    nome = getattr(no.func, "id", None) or getattr(no.func, "attr", None)
    return pedido(signature).devolve.get(str(nome), frozenset())


# ---------------------------------------------------------------------------
#  Running one call
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Visto:
    """What came out of one call."""

    letra: str
    """`R` a value, `E` an exception, `G` too big, `M` a name missing, `S` not
    Python, and empty when the program died before saying."""
    dados: Any
    result: runner.Result
    """The run, with only what the call itself wrote on the stdout."""
    carregou: bool = True
    valores: list = field(default_factory=list)
    """What `each` gave to its names in this call."""

    @property
    def morreu(self) -> bool:
        return (self.result.crashed or self.result.timed_out
                or self.result.excedeu)


class Lancador:
    """Makes the calls of one file, and remembers the loose code to skip."""

    def __init__(self) -> None:
        self.salta: list[int] = []
        self.so_definicoes = False

    def chama(self, corre: Callable[[str], runner.Result],
              nomes: Sequence[str], call: str, setup: str,
              each: str = "") -> list[Visto]:
        """The calls of one case, in one run: one, or as many as `each` gives.
        `corre` runs a shell line with the file already in place.

        If the file died while being read, once more without the statement that
        killed it: a loose `os._exit(0)` or a loop without end says nothing of
        the function.
        """
        while True:
            marca = secrets.token_hex(12)
            ordem = {"marca": marca, "nomes": list(nomes), "antes": setup,
                     "chamada": call.strip(), "variam": variam(each),
                     "cada": _lista(each), "salta": self.salta,
                     "so_definicoes": self.so_definicoes,
                     "prazo": PRAZO_DE_LER}
            vistos, ultima = _le(corre(
                f"exec python3 -c {shlex.quote(_lancador())} "
                f"{shlex.quote(json.dumps(ordem))}"), marca)
            if vistos[0].carregou or ultima is None or self.so_definicoes:
                return vistos
            self.salta.append(ultima)
            self.so_definicoes = len(self.salta) > SALTOS


@lru_cache(maxsize=1)
def _lancador() -> str:
    return Path(__file__).with_name("lancachamada.py").read_text("utf-8")


def _le(result: runner.Result, marca: str) -> tuple[list[Visto], int | None]:
    """What came of each call, and the last statement of the file that started.

    A program that died has one more at the end, without a letter: the call it
    was in.
    """
    ditos: dict[str, Any] = {}
    vistos: list[Visto] = []
    escrito = ""
    def quem() -> list:
        voltas = ditos.get("C") or []
        return voltas[len(vistos)] if len(vistos) < len(voltas) else []

    #: What is between two marks is ours; what is outside, the student's.
    for i, pedaco in enumerate(result.stdout.split(marca)):
        if i % 2 == 0:
            if "L" in ditos:
                escrito += pedaco
            continue
        letra = pedaco[:1]
        try:
            dados = json.loads(pedaco[1:])
        except (ValueError, RecursionError):
            continue
        if letra in ("R", "E", "G", "M", "S"):
            #: This one ended, whatever happened to the program afterwards.
            vistos.append(Visto(letra, dados, replace(
                result, status=0, signal_name=None, excedeu=False,
                stdout=escrito), valores=quem()))
            escrito = ""
        else:
            ditos[letra] = dados
    carregou = bool(vistos) or "L" in ditos
    if len(vistos) < len(ditos.get("C") or [None]):
        vistos.append(Visto("", None, replace(result, stdout=escrito),
                            carregou, quem()))
    return vistos, ditos.get("P")


# ---------------------------------------------------------------------------
#  The same value or not
# ---------------------------------------------------------------------------


def compara(a: list, b: list, pede: frozenset[str]) -> str | None:
    """`None` if the answer's value `b` serves where `a` was expected.

    Otherwise the reason, or an empty text when the two values speak for
    themselves. See the table at the top.
    """
    x, y = a[0], b[0]
    if x in "if" and y in "if":
        return _numeros(a, b, pede)
    if x in "ltg" and y in "ltg":
        return _sequencias(a, b, pede)
    if x != y:
        return _outro_tipo(a, b)
    if x == "S":
        return None if _casam(a[1], b[1], pede) else ""
    if x == "d":
        return None if _casam(a[1], b[1], pede) else ""
    if x == "c":
        return None if all(_perto(float.fromhex(p), float.fromhex(q))
                           for p, q in zip(a[1], b[1])) else ""
    if x == "o":
        return _outro_tipo(a, b)
    return None if a == b else ""


def _perto(a: float, b: float) -> bool:
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)


def _numeros(a: list, b: list, pede: frozenset[str]) -> str | None:
    if a[0] == b[0] == "i":
        return None if a == b else ""
    x, y = _numero(a), _numero(b)
    if a[0] == b[0]:
        return None if _perto(x, y) else ""
    #: An int against a float. Above 2**53 a float skips whole numbers, and
    #: where an int is expected «close» would accept a wrong one. Where a float
    #: is, `10**23` is `1e23`.
    try:
        igual = (_perto(float(x), float(y))
                 if a[0] == "f" or abs(x) < 2 ** 53 else x == y)
    except OverflowError:
        igual = False
    if not igual:
        return ""
    if a[0] == "i" and "int" in pede and "float" not in pede:
        return L("O valor está certo, mas é um número com vírgula (`float`) e "
                 "a assinatura pede um inteiro (`int`). A divisão `/` dá sempre "
                 "`float`; a `//` entre inteiros dá `int`.",
                 "The value is right, but it is a `float` and the signature "
                 "asks for an `int`. The division `/` always gives a `float`; "
                 "`//` between integers gives an `int`.",
                 "La valeur est juste, mais c'est un `float` et la signature "
                 "demande un `int`. La division `/` donne toujours un `float` ; "
                 "`//` entre entiers donne un `int`.")
    return None


def _numero(arvore: list) -> Any:
    return (int(arvore[1], 16) if arvore[0] == "i"
            else float.fromhex(arvore[1]))


def _sequencias(a: list, b: list, pede: frozenset[str]) -> str | None:
    x, y = a[-1], b[-1]
    if len(x) != len(y):
        return ""
    for i, (um, outro) in enumerate(zip(x, y)):
        porque = compara(um, outro, pede)
        if porque is not None:
            return _la_dentro(i, um, outro, porque)
    if a[0] == b[0]:
        return None
    pedido_ = {"l": {"list"}, "t": {"tuple"}, "g": {"iterator", "generator"}}
    if not pede & pedido_[a[0]]:
        return None
    quer = {"l": "list", "t": "tuple", "g": "Iterator"}[a[0]]
    veio = {"l": "list", "t": "tuple", "g": str(b[1])}[b[0]]
    return L(f"Os elementos estão certos, mas vêm num `{veio}` e a assinatura "
             f"pede `{quer}`.",
             f"The elements are right, but they come in a `{veio}` and the "
             f"signature asks for `{quer}`.",
             f"Les éléments sont justes, mais ils sont dans un `{veio}` et la "
             f"signature demande `{quer}`.")


def _la_dentro(i: int, um: list, outro: list, porque: str) -> str:
    """The reason, with the place: `resultado[0]`. Said of the whole result, «it
    should be an `int`» was false."""
    nome = L("resultado", "result", "résultat")
    if f"`{nome}[" in porque:   # from further inside
        return porque.replace(f"`{nome}[", f"`{nome}[{i}][", 1)
    if not porque:
        return ""
    if porque == _outro_tipo(um, outro):
        quer, veio = _tipo(um), _tipo(outro)
        return L(f"Em `{nome}[{i}]` pede-se `{quer}` e vem `{veio}`.",
                 f"At `{nome}[{i}]` it should be `{quer}` and it is `{veio}`.",
                 f"À `{nome}[{i}]` il faut `{quer}` et il y a `{veio}`.")
    return L(f"Em `{nome}[{i}]`: ", f"At `{nome}[{i}]`: ",
             f"À `{nome}[{i}]` : ") + porque


def _casam(a: list, b: list, pede: frozenset[str]) -> bool:
    """Sets, and the pairs of dictionaries: the same ones, in any order."""
    if len(a) != len(b):
        return False
    faltam: dict[tuple, list] = {}
    for x in a:
        faltam.setdefault(_chave(x), []).append(x)
    sobram = []
    for y in b:
        iguais = faltam.get(_chave(y), [])
        i = next((i for i, x in enumerate(iguais) if _mesmo(x, y, pede)), None)
        if i is None:
            sobram.append(y)
        else:
            del iguais[i]
    resto = [x for iguais in faltam.values() for x in iguais]
    #: What is left fell on the other side of a rounding. Few, in an honest
    #: answer; the rest is not worth minutes of comparing.
    if len(sobram) > 300:
        return all(_mesmo(x, y, pede) for x, y in zip(
            sorted(resto, key=_chave), sorted(sobram, key=_chave)))
    for y in sobram:
        i = next((i for i, x in enumerate(resto) if _mesmo(x, y, pede)), None)
        if i is None:
            return False
        del resto[i]
    return True


def _chave(arvore: list) -> tuple:
    """The same for two values that may be the same, whatever the order of the
    sets inside, and with an order of its own between any two."""
    if isinstance(arvore[0], list):   # a pair of a dictionary
        return tuple(_chave(x) for x in arvore)
    tipo = arvore[0]
    if tipo in "if":
        numero = _numero(arvore)
        if tipo == "f":
            #: NaN is not even equal to itself.
            numero = (math.inf if math.isnan(numero)
                      else 0.0 if abs(numero) < 1e-12
                      else float(f"{numero:.12g}"))
        return (0, numero)
    if tipo in "ltg":
        return (1, "l", tuple(_chave(x) for x in arvore[-1]))
    if tipo in "Sd":
        return (1, tipo, tuple(sorted(_chave(x) for x in arvore[1])))
    return (1, tipo, tuple(str(x) for x in arvore[1:]))


def _mesmo(x: list, y: list, pede: frozenset[str]) -> bool:
    if isinstance(x[0], list):   # a pair of a dictionary
        return all(compara(p, q, pede) is None for p, q in zip(x, y))
    return compara(x, y, pede) is None


_COMO_SE_DIZ = {
    "N": "None", "b": "bool", "i": "int", "f": "float", "c": "complex",
    "s": "str", "y": "bytes", "l": "list", "t": "tuple", "S": "set",
    "d": "dict",
}


def _tipo(arvore: list) -> str:
    return _COMO_SE_DIZ.get(arvore[0]) or str(arvore[1])


def _outro_tipo(a: list, b: list) -> str:
    if b[0] == "N":
        return L("`None` é o que o Python devolve quando a função acaba sem "
                 "`return`. Confirma que todos os caminhos têm um.",
                 "`None` is what Python returns when the function ends without "
                 "a `return`. Check that every path has one.",
                 "`None` est ce que Python renvoie quand la fonction se termine "
                 "sans `return`. Vérifie que chaque chemin en a un.")
    if b[0] == "o" and b[2] == "funcao":
        return L("Devolveste a própria função, sem a chamar: faltam os "
                 "parêntesis?",
                 "You returned the function itself, without calling it: are "
                 "the parentheses missing?",
                 "Tu as renvoyé la fonction elle-même, sans l'appeler : "
                 "manque-t-il les parenthèses ?")
    quer, veio = _tipo(a), _tipo(b)
    return L(f"Pede-se um valor do tipo `{quer}` e a função devolve `{veio}`.",
             f"The value should be a `{quer}` and the function returns "
             f"`{veio}`.",
             f"La valeur doit être de type `{quer}` et la fonction renvoie "
             f"`{veio}`.")


def comparavel(arvore: list) -> bool:
    """Whether ft42 knows how to compare it: an object of a class it does not."""
    if arvore[0] == "o":
        return False
    if arvore[0] in "ltgS":
        return all(comparavel(x) for x in arvore[-1])
    if arvore[0] == "d":
        return all(comparavel(x) for par in arvore[1] for x in par)
    return True


def mostra(arvore: list) -> str:
    """The value, as Python writes it."""
    tipo = arvore[0]
    if tipo == "N":
        return "None"
    if tipo == "b":
        return str(arvore[1])
    if tipo == "i":
        #: Past 4300 digits Python refuses to write it in decimal.
        return (str(int(arvore[1], 16)) if len(arvore[1]) < 3500
                else arvore[1])
    if tipo == "f":
        return repr(float.fromhex(arvore[1]))
    if tipo == "c":
        return repr(complex(*(float.fromhex(p) for p in arvore[1])))
    if tipo == "s":
        return repr(arvore[1])
    if tipo == "y":
        return repr(bytes.fromhex(arvore[1]))
    if tipo == "o":
        return f"<{arvore[1]}>"
    if tipo == "d":
        return "{" + ", ".join(
            f"{mostra(k)}: {mostra(v)}" for k, v in arvore[1]) + "}"
    dentro = [mostra(x) for x in arvore[-1]]
    if tipo == "S":
        return "{" + ", ".join(sorted(dentro)) + "}" if dentro else "set()"
    if tipo == "t":
        return f"({dentro[0]},)" if len(dentro) == 1 else (
            "(" + ", ".join(dentro) + ")")
    corpo = "[" + ", ".join(dentro) + "]"
    return corpo if tipo == "l" else f"<{arvore[1]} {corpo}>"


# ---------------------------------------------------------------------------
#  What to say
# ---------------------------------------------------------------------------


def _curta(texto: str, cabe: int) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= cabe else texto[:cabe - 1] + "…"


def titulo_da_chamada(call: str) -> str:
    """The call, or `f(…)` when it is long. Never cut in the middle, nor with
    its spaces changed: it is there to be typed."""
    call = call.strip()
    if len(call) <= CABE_A_CHAMADA and "\n" not in call:
        return call
    nome = re.match(r"[\w.]+(?=\()", call)
    return f"{nome[0]}(…)" if nome else _curta(call, CABE_A_CHAMADA)


def em_linhas(codigo: str, largura: int,
              mede: Callable[[str], int] = len) -> list[str]:
    """`codigo` in lines that, pasted together, are still the same Python.

    It only breaks inside brackets, after a comma if it can, and a text longer
    than a line becomes several, `'one ' 'two'`, which Python joins. `mede` says
    how many columns a text takes: a Japanese letter takes two.
    """
    try:
        pedacos = _pedacos(codigo, largura, mede)
    except (tokenize.TokenError, SyntaxError, ValueError):
        return _fatias(codigo, largura, mede)
    linhas = [""]
    for pedaco, nova in pedacos:
        if nova and mede((linhas[-1] + pedaco).rstrip()) > largura:
            linhas[-1] = linhas[-1].rstrip()
            linhas.append(pedaco.lstrip())
        else:
            linhas[-1] += pedaco
    #: Nowhere to break, as in a value that is one long text.
    return [fatia for linha in linhas
            for fatia in _fatias(linha.rstrip(), largura, mede)]


def _fatias(texto: str, largura: int, mede: Callable[[str], int]) -> list[str]:
    fatias = [""]
    for letra in texto:
        if fatias[-1] and mede(fatias[-1] + letra) > largura:
            fatias.append("")
        fatias[-1] += letra
    return fatias


def _pedacos(codigo: str, largura: int,
             mede: Callable[[str], int]) -> list[tuple[str, bool]]:
    """The pieces no line breaks, and whether one may start before each."""
    pedacos: list[tuple[str, bool]] = []
    fundo, fim, junta = 0, 0, ""
    #: A long text leaves room for the brackets around it.
    do_texto = max(largura - 8, 12)
    for t in tokenize.generate_tokens(io.StringIO(codigo).readline):
        if t.type in (tokenize.NEWLINE, tokenize.ENDMARKER):
            continue
        if t.type == tokenize.ERRORTOKEN:
            raise ValueError
        texto, espaco = t.string, codigo[fim:t.start[1]]
        fim = t.end[1]
        if fundo and t.type == tokenize.STRING and mede(texto) > do_texto:
            if junta:
                pedacos.append((junta, True))
            pedacos += _texto_partido(texto, do_texto, mede)
            junta = ""
            continue
        junta += espaco + texto
        if texto in "([{":
            fundo += 1
        elif texto in ")]}":
            fundo -= 1
        #: A piece ends after a comma: `f(1, [2,` and then `3])`.
        if texto == "," and fundo:
            pedacos.append((junta, bool(pedacos)))
            junta = ""
    return [*pedacos, (junta, bool(pedacos) and junta[:1] not in ")]}")]


def _texto_partido(literal: str, largura: int,
                   mede: Callable[[str], int]) -> list[tuple[str, bool]]:
    valor, partes = ast.literal_eval(literal), []
    while valor:
        n = min(len(valor), largura)
        while n > 1 and mede(repr(valor[:n])) > largura:
            n -= 1
        partes.append((repr(valor[:n]), True))
        valor = valor[n:]
    return partes


def _so_a_volta(quer: str, veio: str) -> tuple[str, str]:
    """The two values whole; if one is really long, both around the first
    difference."""
    if max(len(quer), len(veio)) <= CABE_NA_PROVA:
        return quer, veio
    i, fim = 0, min(len(quer), len(veio))
    while i < fim and quer[i] == veio[i]:
        i += 1
    antes = CABE_NA_PROVA // 3
    inicio = i - antes if i > CABE_NA_PROVA - antes else 0

    def corta(texto: str) -> str:
        return (("…" if inicio else "") + texto[inicio:inicio + CABE_NA_PROVA]
                + ("…" if inicio + CABE_NA_PROVA < len(texto) else ""))
    return corta(quer), corta(veio)


def com_a_chamada(achado: Finding, call: str) -> Finding:
    """The finding with the call in the evidence, for the screen that has no
    room for the title."""
    if CHAMADA in achado.evidence:
        return achado
    return replace(achado, evidence=_a_chamada(call) + achado.evidence)


def _a_chamada(call: str) -> str:
    call = call.strip()
    if "\n" in call:
        call = ast.unparse(ast.parse(call, mode="eval"))
    if len(call) > CABE_DA_CHAMADA:
        call = call[:CABE_DA_CHAMADA] + "…"
    return f"{CHAMADA}{call}\n\n"


def _antes(setup: str) -> str:
    """The lines that ran before the call, for the evidence."""
    if not setup.strip():
        return ""
    return L("antes da chamada:", "before the call:", "avant l'appel :") \
        + "\n" + "\n".join(f"  {x}" for x in setup.strip().splitlines()[:8])


def _experimenta(ficheiro: str) -> str:
    return L(f"Experimenta: `python3 -i {ficheiro}`, e escreve a chamada.",
             f"Try it: `python3 -i {ficheiro}`, and type the call.",
             f"Essaie : `python3 -i {ficheiro}`, puis écris l'appel.")


def valor_diferente(call: str, setup: str, ficheiro: str, esperado: list,
                    obtido: list, porque: str, escreveu: bool) -> Finding:
    quer, veio = mostra(esperado), mostra(obtido)
    chamada = titulo_da_chamada(call)
    if obtido[0] == "N" and escreveu:
        porque = L("A função escreve no ecrã, mas não devolve nada: quem a "
                   "chama recebe `None`. Troca o `print(...)` por "
                   "`return ...`.",
                   "The function writes on the screen but returns nothing: "
                   "whoever calls it gets `None`. Change the `print(...)` to "
                   "`return ...`.",
                   "La fonction écrit à l'écran mais ne renvoie rien : celui "
                   "qui l'appelle reçoit `None`. Remplace le `print(...)` par "
                   "`return ...`.")
    titulo = L(f"{chamada} devolveu {veio}, esperava {quer}",
               f"{chamada} returned {veio}, expected {quer}",
               f"{chamada} a renvoyé {veio}, attendu {quer}")
    prova = _antes(setup)
    generico = L("O valor que a função devolve não é o que o enunciado pede.",
                 "The value the function returns is not the one the statement "
                 "asks for.",
                 "La valeur renvoyée n'est pas celle que demande l'énoncé.")
    um, outro = _so_a_volta(quer, veio)
    prova = (f"{prova}\n" if prova else "") + _a_chamada(call) \
        + f"esperado:\n{um}\n--- obtido:\n{outro}"
    if len(titulo) > CABE_NO_TITULO or chamada != call.strip():
        titulo = L(f"{chamada} devolveu outro valor",
                   f"{chamada} returned another value",
                   f"{chamada} a renvoyé une autre valeur")
        #: With the two values in sight there is nothing else to say.
        generico = ""
    return Finding(
        severity=Severity.FAIL, title=titulo,
        why=porque or generico,
        fix=_experimenta(ficheiro), evidence=prova)


def escreve_no_ecra() -> Finding:
    return Finding(
        severity=Severity.WARN,
        title=L("A tua função também escreve no ecrã; tira isso antes de "
                "entregar",
                "Your function also writes on the screen; remove that before "
                "you submit",
                "Ta fonction écrit aussi à l'écran ; enlève ça avant de "
                "rendre"),
        why=L("O valor devolvido está certo, e é isso que conta aqui.",
              "The value it returns is right, and that is what counts here.",
              "La valeur renvoyée est juste, et c'est ce qui compte ici."),
        fix=L("Procura o `print` que ficou dentro da função.",
              "Look for the `print` left inside the function.",
              "Cherche le `print` resté dans la fonction."))


def muda_o_argumento(call: str) -> Finding:
    chamada = titulo_da_chamada(call)
    return Finding(
        severity=Severity.WARN,
        title=L(f"{chamada} altera o argumento que recebe",
                f"{chamada} changes the argument it receives",
                f"{chamada} modifie l'argument reçu"),
        why=L("O valor devolvido está certo, mas quem chamou a função fica com "
              "a sua lista ou dicionário mudado, sem o ter pedido.",
              "The value it returns is right, but whoever called the function "
              "is left with their list or dictionary changed, without asking.",
              "La valeur renvoyée est juste, mais celui qui a appelé la "
              "fonction retrouve sa liste ou son dictionnaire modifié."),
        fix=L("Trabalha numa cópia: `sorted(x)` em vez de `x.sort()`, ou "
              "`x = list(x)` no início.",
              "Work on a copy: `sorted(x)` instead of `x.sort()`, or "
              "`x = list(x)` at the start.",
              "Travaille sur une copie : `sorted(x)` au lieu de `x.sort()`, ou "
              "`x = list(x)` au début."))


def falta(signature: str, dados: dict, answer: str, ficheiro: str) -> Finding:
    """The function asked for is not there: what there is, and what to write."""
    nome = dados["faltam"][0]
    linha = pedido(signature).linhas[nome]
    e_classe = linha.startswith("class")
    coisa = L("a classe", "the class", "la classe") if e_classe else L(
        "a função", "the function", "la fonction")
    return Finding(
        severity=Severity.FAIL,
        title=L(f"Falta {coisa} `{nome}`", f"{coisa.capitalize()} `{nome}` is "
                "missing", f"Il manque {coisa} `{nome}`"),
        why=_onde_ficou(nome, e_classe, answer, dados.get("erro")),
        fix=L(f"Escreve no `{ficheiro}`, encostado à margem: `{linha}`. "
              "O ft42 chama-a com valores seus e olha para o que ela devolve.",
              f"Write in `{ficheiro}`, against the margin: `{linha}`. ft42 "
              "calls it with values of its own and looks at what it returns.",
              f"Écris dans `{ficheiro}`, contre la marge : `{linha}`. ft42 "
              "l'appelle avec ses propres valeurs et regarde ce qu'elle "
              "renvoie."))


def _onde_ficou(nome: str, e_classe: bool, answer: str,
                erro: dict | None) -> str:
    from .pyex import _le as le_python

    arvore = le_python(answer)
    tipos = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    a_margem = [n for n in arvore.body if isinstance(n, tipos)]
    if any(isinstance(n, tipos) and n.name == nome for n in ast.walk(arvore)) \
            and not any(n.name == nome for n in a_margem):
        return L(f"`{nome}` existe, mas está dentro de outra coisa (de um `if`, "
                 "de outra função ou de uma classe), e de fora não se vê.",
                 f"`{nome}` exists, but it is inside something else (an `if`, "
                 "another function or a class), and cannot be seen from "
                 "outside.",
                 f"`{nome}` existe, mais à l'intérieur d'autre chose (un `if`, "
                 "une autre fonction ou une classe), et ne se voit pas de "
                 "l'extérieur.")
    #: Loose code that stops does not stop the rest: it only explains this when
    #: the file does try to define the name.
    if erro and erro["linha"] and nome in {
            getattr(n, "name", None) or getattr(n, "id", None)
            for n in ast.walk(arvore)}:
        return L(f"O ficheiro parou na linha {erro['linha']} antes de a "
                 f"definir: {_nome(erro)}.",
                 f"The file stopped at line {erro['linha']} before defining "
                 f"it: {_nome(erro)}.",
                 f"Le fichier s'est arrêté à la ligne {erro['linha']} avant de "
                 f"la définir : {_nome(erro)}.")
    do_tipo = [n.name for n in a_margem
               if isinstance(n, ast.ClassDef) == e_classe]
    parecido = difflib.get_close_matches(nome, do_tipo, 1, 0.5) or (
        do_tipo if len(do_tipo) == 1 else [])
    if parecido:
        return L(f"O teu ficheiro tem `{parecido[0]}`. O nome tem de ser "
                 f"exatamente `{nome}`, com as mesmas maiúsculas.",
                 f"Your file has `{parecido[0]}`. The name has to be exactly "
                 f"`{nome}`, with the same capitals.",
                 f"Ton fichier contient `{parecido[0]}`. Le nom doit être "
                 f"exactement `{nome}`, avec les mêmes majuscules.")
    return L("O teu ficheiro não a define. Mostrar o resultado com `print` não "
             "chega: aqui corrige-se o que se pode chamar pelo nome.",
             "Your file does not define it. Showing the result with `print` is "
             "not enough: what is graded here is what can be called by name.",
             "Ton fichier ne la définit pas. Afficher le résultat avec `print` "
             "ne suffit pas : ici, on corrige ce qui s'appelle par son nom.")


def _nome(erro: dict) -> str:
    texto = _curta(erro["texto"], 300)
    return f"{erro['nomes'][0]}: {texto}" if texto else str(erro["nomes"][0])


def levantou(call: str, setup: str, signature: str, erro: dict, answer: str,
             ficheiro: str, raises: str = "") -> Finding:
    """An exception nobody asked for, or another one than the one asked for."""
    chamada, nome = titulo_da_chamada(call), erro["nomes"][0]
    if nome == "SystemExit" and not raises:
        return acabou_o_programa(call, setup)
    linha = erro["linha"]
    prova = [_nome(erro)]
    if linha:
        prova.insert(0, f'  File "{ficheiro}", line {linha}')
        texto = answer.splitlines()[linha - 1:linha]
        prova[1:1] = [f"    {t.strip()[:200]}" for t in texto]
    if raises:
        titulo = L(f"{chamada} levantou {nome}, esperava {raises}",
                   f"{chamada} raised {nome}, expected {raises}",
                   f"{chamada} a levé {nome}, attendu {raises}")
    else:
        titulo = L(f"{chamada} parou com um erro: {nome}",
                   f"{chamada} stopped with an error: {nome}",
                   f"{chamada} s'est arrêté sur une erreur : {nome}")
    if nome == "EOFError":
        porque = L("A função chama `input()`, e aqui ninguém escreve nada: os "
                   "valores já vêm nos argumentos.",
                   "The function calls `input()`, and nobody types anything "
                   "here: the values already come as arguments.",
                   "La fonction appelle `input()`, et ici personne n'écrit "
                   "rien : les valeurs arrivent déjà en arguments.")
    elif linha is None and nome in ("TypeError", "AttributeError"):
        assinatura = "\n".join(
            x for x in signature.strip("\n").splitlines()[:8])
        prova.append(assinatura)
        porque = L("O que escreveste não aceita esta chamada. Compara os "
                   "parâmetros e os nomes com os do enunciado, em baixo.",
                   "What you wrote does not take this call. Compare the "
                   "parameters and the names with the statement's, below.",
                   "Ce que tu as écrit n'accepte pas cet appel. Compare les "
                   "paramètres et les noms avec ceux de l'énoncé, ci-dessous.")
    elif linha:
        porque = L(f"O Python parou na linha {linha} de `{ficheiro}`.",
                   f"Python stopped at line {linha} of `{ficheiro}`.",
                   f"Python s'est arrêté à la ligne {linha} de `{ficheiro}`.")
    else:
        porque = L("O Python parou a meio da chamada.",
                   "Python stopped halfway through the call.",
                   "Python s'est arrêté au milieu de l'appel.")
    if setup.strip():
        prova.insert(0, _antes(setup))
    return Finding(severity=Severity.FAIL, title=titulo, why=porque,
                   fix=_experimenta(ficheiro), evidence="\n".join(prova))


def nao_levantou(call: str, setup: str, raises: str, obtido: str,
                 ficheiro: str) -> Finding:
    chamada = titulo_da_chamada(call)
    return Finding(
        severity=Severity.FAIL,
        title=L(f"{chamada} devolveu {_curta(obtido, CABE_O_VALOR)}, esperava "
                f"a exceção {raises}",
                f"{chamada} returned {_curta(obtido, CABE_O_VALOR)}, expected "
                f"the exception {raises}",
                f"{chamada} a renvoyé {_curta(obtido, CABE_O_VALOR)}, attendu "
                f"l'exception {raises}"),
        why=L(f"Neste caso a função tem de recusar, com `raise {raises}(...)`. "
              "Quem a chama é que decide o que fazer com o erro.",
              f"In this case the function has to refuse, with "
              f"`raise {raises}(...)`. Whoever calls it decides what to do "
              "with the error.",
              f"Dans ce cas la fonction doit refuser, avec "
              f"`raise {raises}(...)`. Celui qui l'appelle décide quoi faire "
              "de l'erreur."),
        fix=_experimenta(ficheiro), evidence=_antes(setup))


def outra_mensagem(call: str, raises: str, quer: str, veio: str) -> Finding:
    return Finding(
        severity=Severity.FAIL,
        title=L(f"{titulo_da_chamada(call)}: a mensagem de {raises} é outra",
                f"{titulo_da_chamada(call)}: the message of {raises} is "
                "different",
                f"{titulo_da_chamada(call)} : le message de {raises} est "
                "différent"),
        why=L("O tipo da exceção está certo; o texto não é o do enunciado.",
              "The kind of exception is right; the text is not the one in the "
              "statement.",
              "Le type de l'exception est juste ; le texte n'est pas celui de "
              "l'énoncé."),
        fix=L("Copia o texto do enunciado, letra a letra.",
              "Copy the text from the statement, letter by letter.",
              "Copie le texte de l'énoncé, lettre par lettre."),
        evidence=comparacao(quer, veio))


def acabou_o_programa(call: str, setup: str) -> Finding:
    chamada = titulo_da_chamada(call)
    return Finding(
        severity=Severity.FAIL,
        title=L(f"{chamada} acabou com o programa em vez de devolver",
                f"{chamada} ended the program instead of returning",
                f"{chamada} a terminé le programme au lieu de renvoyer"),
        why=L("Um `exit()` ou `sys.exit()` dentro da função fecha tudo, e quem "
              "a chamou não chega a receber o valor.",
              "An `exit()` or `sys.exit()` inside the function closes "
              "everything, and whoever called it never gets the value.",
              "Un `exit()` ou `sys.exit()` dans la fonction ferme tout, et "
              "celui qui l'a appelée ne reçoit jamais la valeur."),
        fix=L("Troca-o por `return`.", "Change it to `return`.",
              "Remplace-le par `return`."),
        evidence=_antes(setup))


def grande_demais(call: str, motivo: str) -> Finding:
    chamada = titulo_da_chamada(call)
    if motivo in ("numero", "texto"):
        coisa, porque = {
            "numero": (L("um número", "a number", "un nombre"),
                       L("Tem mais de um milhão de algarismos.",
                         "It has over a million digits.",
                         "Il a plus d'un million de chiffres.")),
            "texto": (L("um texto", "a text", "un texte"),
                      L("Tem mais de um milhão de letras.",
                        "It has over a million letters.",
                        "Il a plus d'un million de lettres.")),
        }[motivo]
        return Finding(
            severity=Severity.FAIL,
            title=L(f"{chamada} devolveu {coisa} grande demais",
                    f"{chamada} returned {coisa} that is too big",
                    f"{chamada} a renvoyé {coisa} trop grand"),
            why=porque,
            fix=L("Confirma a conta, e quantas vezes o ciclo a repete.",
                  "Check the calculation, and how often the loop repeats it.",
                  "Vérifie le calcul, et combien de fois la boucle le "
                  "répète."))
    return Finding(
        severity=Severity.FAIL,
        title=L(f"{chamada} devolveu um valor que não acaba",
                f"{chamada} returned a value with no end",
                f"{chamada} a renvoyé une valeur sans fin"),
        why=L("Tem mais de cem mil elementos, ou está dentro de si próprio.",
              "It has over a hundred thousand elements, or is inside itself.",
              "Elle a plus de cent mille éléments, ou se contient elle-même."),
        fix=L("Confirma quando é que o ciclo que a constrói para.",
              "Check when the loop that builds it stops.",
              "Vérifie quand s'arrête la boucle qui la construit."))


def nao_le(erro: dict) -> Finding:
    return Finding(
        severity=Severity.BLOCKER,
        title=L("Não é Python válido", "It is not valid Python",
                "Ce n'est pas du Python valide"),
        why=L("O interpretador não consegue ler o ficheiro.",
              "The interpreter cannot read the file.",
              "L'interpréteur n'arrive pas à lire le fichier."),
        fix=L(f"Vê a linha {erro['linha'] or '?'}.",
              f"Look at line {erro['linha'] or '?'}.",
              f"Regarde la ligne {erro['linha'] or '?'}."),
        evidence=_nome(erro))


def referencia_estragada(call: str, porque: str) -> Finding:
    chamada = titulo_da_chamada(call)
    return Finding(
        severity=Severity.BLOCKER,
        title=L(f"A referência não serve: {chamada}",
                f"The reference does not work: {chamada}",
                f"La référence ne convient pas : {chamada}"),
        fault=Fault.EXERCISE,
        why=porque,
        fix=L("Isto é um bug do exercício e não conta contra ti.",
              "This is a bug in the exercise and does not count against you.",
              "C'est un bug de l'exercice et ça ne compte pas contre toi."))


def defeito_da_referencia(visto: Visto, raises: str) -> str:
    """Why the reference cannot be used to grade this case, or empty."""
    if visto.morreu or visto.letra in ("", "S", "M", "G"):
        return L("não chega a dar um valor", "it never gives a value",
                 "elle ne donne pas de valeur") + (
            f" ({visto.dados['faltam'][0]})" if visto.letra == "M" else "")
    if visto.letra == "E":
        if raises and visto.dados["fase"] == "chamada" \
                and raises in visto.dados["nomes"]:
            return ""
        return L("levanta uma exceção que o caso não declara: ",
                 "it raises an exception the case does not declare: ",
                 "elle lève une exception que le cas ne déclare pas : ") \
            + _nome(visto.dados)
    if raises:
        return L(f"devia levantar {raises} e devolve um valor",
                 f"it should raise {raises} and returns a value",
                 f"elle devrait lever {raises} et renvoie une valeur")
    if not comparavel(visto.dados["valor"]):
        return L(f"devolve um objeto que não se compara: "
                 f"{_curta(mostra(visto.dados['valor']), 80)}",
                 f"it returns an object that cannot be compared: "
                 f"{_curta(mostra(visto.dados['valor']), 80)}",
                 f"elle renvoie un objet qui ne se compare pas : "
                 f"{_curta(mostra(visto.dados['valor']), 80)}")
    return ""


#: A file name of a case: relative, and inside the folder.
_NOME_DE_FICHEIRO = re.compile(r"(?!.*(^|/)\.\.?(/|$))[^/\0][^\0]*")


def nome_de_ficheiro(nome: str) -> bool:
    return bool(_NOME_DE_FICHEIRO.fullmatch(nome)) and not nome.endswith("/")
