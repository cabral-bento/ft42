"""Runs inside the box: loads the student's file and makes one call.

ft42 never imports this module. `pyex` hands its text to `python3 -c`, with the
order as JSON and the path of the student's file, so it only uses what Python
3.10 has, and nothing of ft42.

What it writes on the real stdout, each part after a mark drawn for this run
(the student's own prints go between `L` and the last one, as they are):

- `P n`: statement `n` of the file is about to run. The last one before a dead
  process is the one that killed it;
- `S`: the file does not compile. `M`: a name that was asked for is missing;
- `C`: the values `each` gives, one list per call;
- `L`: loaded, and the calls start;
- `R` the value, `E` the exception, `G` a value too big to compare: one of them
  per call, in order.

The expected value is never here: the comparison is made outside the box.
"""

import sys

#: `python3 -c` looks for modules in the student's folder first, and there a
#: `json.py` or `signal.py` of theirs would come in the place of these.
if sys.path[:1] == [""]:
    del sys.path[0]

import __future__
import ast
import json
import os
import signal
import types
import warnings
from collections import deque
from collections.abc import Iterator

#: What a value may cost to write down: eight per element, one per character.
ORCAMENTO = 1_000_000
FUNDO = 90
#: They give their elements one by one, and are not a list.
AOS_POUCOS = (Iterator, range, deque, type({}.keys()), type({}.values()),
              type({}.items()))


class Grande(Exception):
    """A value that does not fit: endless, inside itself, or just huge. Its
    text is `numero` or `texto` when it is one of those by itself."""


def limpo(texto):
    """Without half characters (`\\ud800`), which no screen can write."""
    return str.encode(texto, "utf-8", "backslashreplace").decode("utf-8")


def arvore(valor, gasta, conta, fundo=0):
    """The value as nested lists that JSON can carry, with the types kept.

    `gasta` allows using up an iterator to see what it gives; without it, it is
    only named. A class of the student's that extends `list` counts as `list`.
    """
    conta[0] -= 8
    if conta[0] < 0 or fundo > FUNDO:
        raise Grande

    def filhos(coisas):
        return [arvore(x, gasta, conta, fundo + 1) for x in coisas]

    if valor is None:
        return ["N"]
    if isinstance(valor, bool):
        return ["b", valor]
    if isinstance(valor, int):
        conta[0] -= int.bit_length(valor) // 4
        if conta[0] < 0:
            raise Grande("" if fundo else "numero")
        return ["i", hex(int.__add__(valor, 0))]
    if isinstance(valor, float):
        return ["f", float.hex(valor)]
    if isinstance(valor, complex):
        return ["c", [float.hex(valor.real), float.hex(valor.imag)]]
    if isinstance(valor, str):
        conta[0] -= str.__len__(valor)
        if conta[0] < 0:
            raise Grande("" if fundo else "texto")
        return ["s", str.__str__(valor)]
    if isinstance(valor, (bytes, bytearray)):
        conta[0] -= len(valor)
        if conta[0] < 0:
            raise Grande
        return ["y", bytes(valor).hex()]
    if isinstance(valor, list):
        return ["l", filhos(list.__iter__(valor))]
    if isinstance(valor, tuple):
        return ["t", filhos(tuple.__iter__(valor))]
    if isinstance(valor, (set, frozenset)):
        return ["S", filhos(valor)]
    if isinstance(valor, dict):
        return ["d", [filhos(par) for par in dict.items(valor)]]
    if gasta and isinstance(valor, AOS_POUCOS) and not hasattr(valor, "fileno"):
        return ["g", limpo(type(valor).__name__), filhos(valor)]
    if isinstance(valor, type):
        return ["o", limpo(valor.__name__), "classe"]
    return ["o", limpo(type(valor).__name__),
            "funcao" if isinstance(valor, (
                types.FunctionType, types.MethodType, types.BuiltinFunctionType,
            )) else ""]


class _Argumentos(ast.NodeTransformer):
    """`f([3, 1])` becomes `f(guarda([3, 1]))`, to see later if `f` changed it."""

    def __init__(self, nomes, guarda):
        self.nomes, self.guarda = nomes, guarda

    def visit_Call(self, no):
        self.generic_visit(no)
        alvo = no.func
        if (isinstance(alvo, ast.Attribute)
                or isinstance(alvo, ast.Name) and alvo.id in self.nomes):
            no.args = [a if isinstance(a, ast.Starred) else self.embrulha(a)
                       for a in no.args]
            for chave in no.keywords:
                if chave.arg:
                    chave.value = self.embrulha(chave.value)
        return no

    def embrulha(self, valor):
        return ast.Call(ast.Name(self.guarda, ast.Load()), [valor], [])


def _erro(exc, ficheiro, fase):
    """What there is to say of an exception, without trusting its methods."""
    try:
        texto = limpo(str(exc)[:2000])
    except BaseException:
        texto = ""
    linha, passo = None, exc.__traceback__
    while passo is not None:
        if passo.tb_frame.f_code.co_filename == ficheiro:
            linha = passo.tb_lineno
        passo = passo.tb_next
    if linha is None and isinstance(exc, SyntaxError):
        linha = exc.lineno
    return {"nomes": [limpo(c.__name__) for c in type(exc).__mro__],
            "texto": texto, "linha": linha, "fase": fase}


def _escoa():
    for saida in (sys.stdout, sys.stderr, sys.__stdout__, sys.__stderr__):
        try:
            saida.flush()
        except BaseException:
            pass


def _carrega(ordem, ficheiro, nome, diz):
    """The student's file as a module, one statement at a time.

    An `input()` left at the bottom, a `sys.exit()` or a mistake in the loose
    code stops that statement only: the functions are still there. `__name__` is
    not `"__main__"`, as when a test imports the file.
    """
    with open(ficheiro, "rb") as f:
        fonte = f.read()
    try:
        corpo = ast.parse(fonte, ficheiro)
        #: Whole first: `return` outside a function is only seen here.
        compile(corpo, ficheiro, "exec", 0, True)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        diz("S", _erro(exc, ficheiro, "ler"))
        os._exit(0)
    #: `dataclass` looks for the module by name. An answer called `calendar.py`
    #: goes by another one, or it would be the `calendar` of the library too.
    if nome in sys.stdlib_module_names:
        nome += "__"
    modulo = types.ModuleType(nome)
    modulo.__file__ = ficheiro
    #: `clean` would import `inspect`, and with it half the library.
    modulo.__doc__ = ast.get_docstring(corpo, clean=False)
    sys.modules[nome] = modulo
    futuro = 0
    for no in corpo.body:
        if isinstance(no, ast.ImportFrom) and no.module == "__future__":
            for alias in no.names:
                futuro |= getattr(__future__, alias.name).compiler_flag
    primeiro = None
    for i, no in enumerate(corpo.body):
        definicao = isinstance(no, (
            ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Import,
            ast.ImportFrom))
        if i in ordem["salta"] or ordem["so_definicoes"] and not definicao:
            continue
        diz("P", i)
        try:
            exec(compile(ast.Module([no], []), ficheiro, "exec", futuro, True),
                 modulo.__dict__)
        except BaseException as exc:
            primeiro = primeiro or _erro(exc, ficheiro, "ler")
    return modulo, primeiro


def _foto(valor):
    try:
        return json.dumps(arvore(valor, False, [ORCAMENTO]))
    except (Grande, RecursionError):
        return ""


def _uma(casa, antes, chamada, conta, ficheiro):
    """One call, in names of its own: the letter to say, and what goes with it."""
    recebidos = []

    def guarda(valor):
        if isinstance(valor, (list, dict, set, bytearray)):
            recebidos.append((valor, _foto(valor)))
        return valor

    casa["__guarda"] = guarda
    fase = "antes"
    try:
        exec(antes, casa)
        fase = "chamada"
        valor = eval(chamada, casa)
        dito = "R", {
            "valor": arvore(valor, True, conta),
            "mudou": [_foto(v) != de_antes for v, de_antes in recebidos]}
    except Grande as exc:
        dito = "G", str(exc)
    except BaseException as exc:
        dito = "E", _erro(exc, ficheiro, fase)
    _escoa()
    return dito


def main():
    ordem, ficheiro = json.loads(sys.argv[1]), sys.argv[2]
    pasta, nome = os.path.split(ficheiro)
    marca, saida = ordem["marca"], os.dup(1)

    def diz(letra, coisa=None):
        dados = (marca + letra + json.dumps(coisa) + marca).encode("ascii")
        while dados:
            dados = dados[os.write(saida, dados):]

    warnings.simplefilter("ignore")
    #: An answer called `enum.py` is not the `enum` that `re` needs.
    if nome[:-3] in sys.stdlib_module_names:
        sys.path.append(pasta)
    else:
        sys.path.insert(0, pasta)
    sys.argv = [ficheiro]
    guardados = [os.dup(fd) for fd in (0, 1, 2)]
    nada = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(nada, fd)
    #: Loose code that never ends dies by itself: `P` says which it was.
    signal.signal(signal.SIGALRM, lambda *_: os._exit(1))
    signal.setitimer(signal.ITIMER_REAL, ordem["prazo"])
    modulo, primeiro = _carrega(ordem, ficheiro, nome[:-3], diz)
    signal.setitimer(signal.ITIMER_REAL, 0)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    _escoa()
    for fd, antigo in enumerate(guardados):
        os.dup2(antigo, fd)
        os.close(antigo)
    os.chdir(pasta)
    sys.argv = [ficheiro]

    faltam = [n for n in ordem["nomes"] if n not in modulo.__dict__]
    if faltam:
        diz("M", {"faltam": faltam, "erro": primeiro})
        os._exit(0)

    #: Only what was asked for: a student's own `list` or `sorted` does not get
    #: into the call.
    casa = {n: modulo.__dict__[n] for n in ordem["nomes"]}
    chamada = ast.parse(ordem["chamada"], "<call>", "eval")
    chamada = compile(ast.fix_missing_locations(
        _Argumentos(set(ordem["nomes"]), "__guarda").visit(chamada)),
        "<call>", "eval", 0, True)
    antes = compile(ordem["antes"], "<setup>", "exec", 0, True)
    nomes, conta = ordem["variam"], [ORCAMENTO]
    try:
        valores = eval(ordem["cada"], {}) if nomes else [()]
        diz("C", [[arvore(v, False, conta) for v in volta]
                  for volta in valores])
    except BaseException as exc:
        diz("L")
        diz("E", _erro(exc, ficheiro, "each"))
        os._exit(0)
    diz("L")
    for volta in valores:
        diz(*_uma({**casa, **dict(zip(nomes, volta))}, antes, chamada, conta,
                  ficheiro))
    #: Not `sys.exit`: a thread or an `atexit` of the student's stays out.
    os._exit(0)


if __name__ == "__main__":
    main()
