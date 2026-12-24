"""More exercises graded by the function or class they ask for.

The same proof as `test_py_funcoes.py`, for the ones converted after it: right
answers written in another way pass, and what used to pass without the function,
or only knows the examples, does not.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import traducao  # noqa: E402
from ft42.core.pyex import PyExercise, PyRunner, load_py_pack  # noqa: E402
from ft42.core.verdict import Severity  # noqa: E402

TODOS = load_py_pack()
PACK = {e.id[7:]: e for e in TODOS if e.id.startswith("python/")}


def corrige(ex: PyExercise, resposta: str):
    return PyRunner(ex).check(resposta)


PONTO = """
class Ponto:
    def __init__(self, x, y):
        self.x = x
        self.y = y
"""

#: Right answers written in another way; the last one of each is unusual.
CERTAS = {
    "008": ["""
import sys
def dobro(n):
    return n + n
def main():
    for a in sys.argv[1:]:
        print(dobro(int(a)))
if __name__ == "__main__":
    main()
""", """
from sys import argv
dobro = (2).__mul__
print(*map(dobro, map(int, argv[1:])), sep="\\n", end="\\n" if argv[1:] else "")
"""],
    "009": ["""
def eh_par(n):
    if n % 2:
        return False
    return True
print("par" if eh_par(int(input())) else "impar")
""", """
def eh_par(n: int) -> bool:
    return not n & 1
print(("impar", "par")[eh_par(int(input()))])
"""],
    "056": ["""
def juntar(lista):
    lista += [99]
v = [1, 2]
juntar(v)
print(v)
""", """
def juntar(lista):
    lista[len(lista):] = (99,)
if __name__ == "__main__":
    v = [1, 2]
    juntar(v)
    print(v)
"""],
    "136": ["""
def soma(a, b):
    total = a + b
    return total
print(soma(int(input()), int(input())))
""", """
soma = lambda *v: sum(v)
print(soma(*(int(input()) for _ in range(2))))
"""],
    "137": ["""
def com(x):
    return x + x
def sem(x):
    x * 2
    return
print(com(5), sem(5), sep="\\n")
""", """
com = lambda x: x * 2
def sem(x):
    _ = com(x)
    return None
for f in com, sem:
    print(f(5))
"""],
    "138": ["""
def saudar(nome, saudacao="ola"):
    return saudacao + ", " + nome
print(saudar("ana"), saudar("ana", "bom dia"), sep="\\n")
""", """
def saudar(nome, saudacao="ola"):
    return ", ".join((saudacao, nome))
print(saudar(nome="ana"))
print(saudar(saudacao="bom dia", nome="ana"))
"""],
    "139": ["""
def mal(item, lista=[]):
    lista += [item]
    return lista
def bem(item, lista=None):
    lista = [] if lista is None else lista
    lista.append(item)
    return lista
if __name__ == "__main__":
    for f in mal, bem:
        for i in 1, 2:
            print(f(i))
""", """
def mal(item, lista=[]):
    lista.insert(len(lista), item)
    return lista
def bem(item, lista=None):
    return mal(item, lista or [])
print(mal(1))
print(mal(2))
print(bem(1))
print(bem(2))
"""],
    "140": ["""
def total(*numeros):
    t = 0
    for n in numeros:
        t += n
    return t
print(total(1, 2, 3), total(), total(*[4, 5]), sep="\\n")
""", """
def total(*n):
    return n[0] + total(*n[1:]) if n else 0
print(total(1, 2, 3))
print(total())
print(total(*[4, 5]))
"""],
    "141": ["""
def configurar(**opcoes):
    linhas = []
    for nome, valor in sorted(opcoes.items()):
        linhas.append(nome + "=" + str(valor))
    return linhas
print("\\n".join(configurar(cor="azul", tamanho=3)))
""", """
def configurar(**kw):
    return list(map("{0[0]}={0[1]}".format, sorted(kw.items(), key=lambda p: p[0])))
print(*configurar(tamanho=3, cor="azul"), sep="\\n")
"""],
    "142": ["""
def cortar(texto, *, limite=5):
    saida = ""
    for i in range(min(limite, len(texto))):
        saida += texto[i]
    return saida
print(cortar("abcdefgh"))
print(cortar("abcdefgh", limite=3))
""", """
def cortar(texto, *, limite=5):
    return "".join(c for _, c in zip(range(limite), texto))
print(cortar("abcdefgh"), cortar("abcdefgh", limite=3), sep="\\n")
"""],
    "144": ["""
def area(lado):
    'Area de um quadrado.'
    return lado ** 2
print(area(3))
print(area.__doc__)
""", """
area = lambda lado: pow(lado, 2)
area.__doc__ = "Area de um quadrado."
print(area(3), area.__doc__, sep="\\n")
"""],
    "145": ["""
def factorial(n):
    return 1 if n == 0 else n * factorial(n - 1)
print(factorial(int(input())))
""", """
def factorial(n, feito=1):
    if n < 2:
        return feito
    return factorial(n - 1, feito * n)
if __name__ == "__main__":
    print(factorial(int(input())))
"""],
    "146": ["""
def soma(lista):
    if len(lista) == 0:
        return 0
    primeiro, *resto = lista
    return primeiro + soma(resto)
print(soma(list(map(int, input().split()))))
""", """
def soma(lista):
    return lista.pop() + soma(lista) if lista else 0
print(soma([int(x) for x in input().split()]))
"""],
    "147": ["""
def aplicar(funcao, dados):
    saida = []
    for d in dados:
        saida.append(funcao(d))
    return saida
print(aplicar(abs, [-1, 2, -3]))
print(aplicar(str, [1, 2]))
""", """
def aplicar(funcao, dados):
    return [*map(funcao, dados)]
print(aplicar(abs, [-1, 2, -3]), aplicar(str, [1, 2]), sep="\\n")
"""],
    "149": ["""
def duplicado(f):
    def dentro(*args, **kwargs):
        r = f(*args, **kwargs)
        return r + r
    return dentro
@duplicado
def cinco():
    return 5
print(cinco())
""", """
class duplicado:
    def __init__(self, f):
        self.f = f
    def __call__(self, *a, **k):
        return 2 * self.f(*a, **k)
@duplicado
def cinco():
    return 5
print(cinco())
"""],
    "170": ["""
class NotaInvalida(Exception):
    pass
def nota(valor):
    if valor < 0 or valor > 20:
        raise NotaInvalida("nota fora do intervalo: " + str(valor))
    return valor
try:
    v = nota(int(input()))
    print("ok")
    print(v)
except NotaInvalida as e:
    print(type(e).__name__)
    print(e)
""", """
class NotaInvalida(Exception):
    def __init__(self, valor):
        super().__init__(f"nota fora do intervalo: {valor}")
def nota(valor):
    if valor in range(21):
        return valor
    raise NotaInvalida(valor)
def main():
    try:
        print("ok", nota(int(input())), sep="\\n")
    except NotaInvalida as e:
        print("NotaInvalida", e, sep="\\n")
main()
"""],
    "176": ["""
def media(valores):
    assert len(valores) > 0, "a lista está vazia"
    total = 0
    for v in valores:
        total += v
    return total / len(valores)
print(media([2, 4]))
try:
    print(media([]))
except AssertionError as e:
    print(e)
""", """
def media(valores):
    n = len(valores)
    assert n, "a lista está vazia"
    return sum(v / n for v in valores)
for v in [2, 4], []:
    try:
        print(media(v))
    except AssertionError as e:
        print(e.args[0])
"""],
    "179": [PONTO + "p = Ponto(1, 2)\nprint(p.x, p.y, sep='\\n')\n", """
class Ponto:
    def __init__(self, x, y):
        self.__dict__.update(x=x, y=y)
print(*vars(Ponto(1, 2)).values(), sep="\\n")
"""],
    "180": [PONTO + """
    def soma(self):
        return sum((self.x, self.y))
print(Ponto(int(input()), int(input())).soma())
""", """
class Ponto:
    def __init__(self, *xy):
        self.xy = xy
    def soma(self):
        return self.xy[0] + self.xy[1]
print(Ponto(*[int(input()) for _ in "xy"]).soma())
"""],
    "181": [PONTO + """
    def __str__(self):
        return "(" + str(self.x) + ", " + str(self.y) + ")"
print(Ponto(1, 2))
print(Ponto(0, 0))
""", """
class Ponto:
    def __init__(self, x, y):
        self._xy = x, y
    def __str__(self):
        return str(self._xy)
for p in Ponto(1, 2), Ponto(0, 0):
    print(p)
"""],
    "182": [PONTO + """
    def __str__(self):
        return "(%d, %d)" % (self.x, self.y)
    def __repr__(self):
        return "Ponto" + str(self)
p = Ponto(1, 2)
print(p, repr(p), [p], sep="\\n")
""", """
class Ponto(tuple):
    def __new__(cls, x, y):
        return super().__new__(cls, (x, y))
    def __repr__(self):
        return "Ponto" + tuple.__repr__(self)
    def __str__(self):
        return tuple.__repr__(self)
p = Ponto(1, 2)
print(p)
print(repr(p))
print([p])
"""],
    "183": [PONTO + """
class PontoIgual:
    def __init__(self, x, y):
        self.x = x
        self.y = y
    def __eq__(self, outro):
        return self.x == outro.x and self.y == outro.y
print(Ponto(1, 2) == Ponto(1, 2), PontoIgual(1, 2) == PontoIgual(1, 2), sep="\\n")
""", PONTO + """
class PontoIgual(Ponto):
    def __eq__(self, outro):
        if not isinstance(outro, PontoIgual):
            return NotImplemented
        return vars(self) == vars(outro)
for c in Ponto, PontoIgual:
    print(c(1, 2) == c(1, 2))
"""],
    "184": ["""
class Turma:
    def __init__(self, alunos):
        self.quantos = len(alunos)
    def __len__(self):
        return self.quantos
print(len(Turma(["ana", "bo"])), len(Turma([])), sep="\\n")
""", """
class Turma(list):
    pass
print(len(Turma(["ana", "bo"])))
print(len(Turma([])))
"""],
    "185": ["""
class Turma:
    def __init__(self, alunos):
        self.alunos = list(alunos)
    def __iter__(self):
        yield from self.alunos
for a in Turma(["ana", "bo"]):
    print(a)
""", """
class Turma:
    def __init__(self, alunos):
        self.__iter = alunos.__iter__
    def __iter__(self):
        return self.__iter()
for a in Turma(["ana", "bo"]):
    print(a)
"""],
    "186": ["""
class Rectangulo:
    def __init__(self, largura, altura):
        self.largura, self.altura = largura, altura
    @property
    def area(self):
        a = self.largura * self.altura
        return a
r = Rectangulo(int(input()), int(input()))
print(r.area)
""", """
class Rectangulo:
    def __init__(self, largura, altura):
        vars(self).update(largura=largura, altura=altura)
    area = property(lambda self: self.largura * self.altura)
print(Rectangulo(int(input()), int(input())).area)
"""],
    "187": ["""
class Animal:
    def __init__(self, nome):
        self.nome = nome
    def fala(self):
        return "..."
class Cao(Animal):
    def fala(self):
        return "woof"
a, c = Animal("mia"), Cao("rex")
print(a.fala(), c.fala(), c.nome, sep="\\n")
""", """
class Animal:
    som = "..."
    def __init__(self, nome):
        self.nome = nome
    def fala(self):
        return self.som
class Cao(Animal):
    som = "woof"
    def __init__(self, nome):
        super().__init__(nome)
    fala = lambda self: self.som
print(Animal("x").fala())
rex = Cao("rex")
print(rex.fala())
print(rex.nome)
"""],
    "188": [PONTO + """
class Circulo(Ponto):
    def __init__(self, x, y, raio):
        self.raio = raio
        super().__init__(x, y)
c = Circulo(1, 2, 5)
print(c.x, c.y, c.raio, sep="\\n")
""", PONTO + """
class Circulo(Ponto):
    def __init__(self, *args):
        *xy, self.raio = args
        super(Circulo, self).__init__(*xy)
c = Circulo(1, 2, 5)
for nome in "x", "y", "raio":
    print(getattr(c, nome))
"""],
    "189": ["""
class Aluno:
    def __init__(self, nome, nota):
        self.nome = nome
        self.nota = nota
class Turma:
    def __init__(self, alunos):
        self.lista = alunos
    def __len__(self):
        return len(self.lista)
    def media(self):
        total = 0
        for a in self.lista:
            total += a.nota
        return total / len(self)
t = Turma([Aluno("ana", 15), Aluno("bo", 10)])
print(len(t), "%.1f" % t.media(), sep="\\n")
""", """
class Aluno:
    def __init__(self, nome, nota):
        self.nome, self.nota = nome, nota
class Turma:
    def __init__(self, alunos=()):
        self.alunos = []
        for a in alunos:
            self.junta(a)
    def junta(self, aluno):
        self.alunos.append(aluno)
    def media(self):
        return sum(a.nota / len(self) for a in self.alunos)
    def __len__(self):
        return sum(1 for _ in self.alunos)
t = Turma()
t.junta(Aluno("ana", 15))
t.junta(Aluno("bo", 10))
print(len(t))
print(round(t.media(), 1))
"""],
    "190": ["""
import dataclasses
@dataclasses.dataclass
class Nota:
    aluno: str
    valor: int = 0
a = Nota("ana", 15)
print(a, a == Nota("ana", 15), Nota("bo"), sep="\\n")
""", """
from dataclasses import dataclass, field
@dataclass(frozen=True, order=True)
class Nota:
    aluno: str
    valor: int = field(default=0)
for x in Nota("ana", 15), Nota("ana", 15) == Nota("ana", 15), Nota("bo"):
    print(x)
"""],
    "191": ["""
class Aluno:
    def __init__(self, nome, nota):
        self.nome = nome
        self.nota = int(nota)
alunos = []
while True:
    try:
        linha = input()
    except EOFError:
        break
    if linha:
        alunos.append(Aluno(*linha.split(",")))
alunos.sort(key=lambda a: a.nome)
alunos.sort(key=lambda a: a.nota, reverse=True)
for a in alunos:
    print(a.nome, a.nota)
""", """
import sys
class Aluno:
    def __init__(self, nome, nota):
        self.nome, self.nota = nome, nota
    def __lt__(self, outro):
        return (-self.nota, self.nome) < (-outro.nota, outro.nome)
    def __str__(self):
        return f"{self.nome} {self.nota}"
pares = (l.split(",") for l in sys.stdin.read().split())
print(*sorted(Aluno(n, int(v)) for n, v in pares), sep="\\n")
"""],
    "199": ["""
import asyncio
async def dobro(n):
    await asyncio.sleep(0)
    return n + n
async def main():
    a, b = await asyncio.gather(dobro(1), dobro(2))
    print([a, b])
if __name__ == "__main__":
    asyncio.run(main())
""", """
from asyncio import gather, run, sleep
async def dobro(n):
    return [n * 2, await sleep(0)][0]
async def main():
    print(await gather(*map(dobro, (1, 2))))
run(main())
"""],
    "200": ["""
import asyncio
async def tratar(n):
    await asyncio.sleep(n / 1000)
    return n ** 2
async def main():
    pedidos = []
    for x in input().split():
        pedidos.append(tratar(int(x)))
    print(await asyncio.gather(*pedidos))
asyncio.run(main())
""", """
import asyncio
async def tratar(n):
    return await asyncio.sleep(n / 1000, result=n * n)
async def main(numeros):
    print(await asyncio.gather(*map(tratar, numeros)))
if __name__ == "__main__":
    asyncio.run(main(map(int, input().split())))
"""],
}

#: What to change in the reference to get each wrong answer: likely mistakes,
#: and the ones that only know the examples.
TROCAS = {
    "008": [("return n * 2", "print(n * 2)"),
            ("return n * 2", "return {1: 2, 2: 4, 3: 6, 0: 0, -5: -10}.get(n)")],
    "009": [("n % 2 == 0", "n % 2 == 0 and n > 0"),
            ("return n % 2 == 0", 'return "par" if n % 2 == 0 else "impar"'),
            ("n % 2 == 0", "n in (4, 0, -2)")],
    "056": [("lista.append(99)", "lista = lista + [99]"),
            ("lista.append(99)", "lista.append(99)\n    return lista"),
            ("lista.append(99)", "lista[:] = [1, 2, 99]")],
    "136": [("return a + b", "print(a + b)"),
            ("return a + b", "return {2: 5, -5: 0}.get(a)")],
    "137": [("return x * 2", "return 10"),
            ("resultado = x * 2", "return x * 2"),
            ("return x * 2", "return x ** 2 - 15")],
    "138": [("{saudacao}, {nome}", "ola, {nome}"),
            ("{saudacao}, {nome}", "{saudacao}, ana"),
            ('{saudacao}, {nome}"', '{saudacao}, {nome}" if saudacao == "ola" '
             'else "bom dia, ana"')],
    "139": [("if lista is None:", "if False:"),
            ("lista: list[int] | None = None", "lista: list[int] = []"),
            ("    lista.append(item)\n    return lista\n\n\ndef bem",
             "    return lista + [item]\n\n\ndef bem")],
    "140": [("return sum(numeros)", "return sum(numeros) or None"),
            ("return sum(numeros)", "return {3: 6, 0: 0, 2: 9}.get(len(numeros))"),
            ("*numeros: int", "numeros=(), *_")],
    "141": [("sorted(opcoes)", "opcoes"),
            ("sorted(opcoes)", "sorted(opcoes, reverse=True)"),
            ("return [", 'return ["cor=azul", "tamanho=3"] or [')],
    "142": [(", *, limite", ", limite"),
            ("texto[:limite]", "texto[:limite + 1]"),
            ("texto[:limite]", '"abcde"[:limite]')],
    "144": [("lado * lado", "9"), ("lado * lado", "lado * 3"),
            ('    """Area de um quadrado."""\n', "")],
    "145": [("n * factorial(n - 1)", "n * (n - 1)"),
            ("return 1", "return n"),
            ("if n <= 1:", "if n in (5, 20):\n        return "
             "{5: 120, 20: 2432902008176640000}[n]\n    if True:")],
    "146": [("return 0", "return None"),
            ("lista[1:]", "lista[2:]"),
            ("if not lista:\n        return 0",
             "if len(lista) == 1:\n        return lista[0]")],
    "147": [("[funcao(x) for x in dados]", "[abs(x) for x in dados]"),
            ("[funcao(x) for x in dados]", "funcao(dados)"),
            ("[funcao(x) for x in dados]",
             '{abs: [1, 2, 3], str: ["1", "2"]}.get(funcao)'),
            ("[funcao(x) for x in dados]\n\n\nprint(aplicar(abs, [-1, 2, -3]))\n"
             "print(aplicar(str, [1, 2]))",
             "map(funcao, dados)\n\n\nprint(list(aplicar(abs, [-1, 2, -3])))\n"
             "print(list(aplicar(str, [1, 2])))")],
    "149": [("funcao(*args, **kwargs) * 2", "10"),
            ("*args: object, **kwargs: object", ""),
            ("return embrulho", "return embrulho()")],
    "170": [("raise NotaInvalida(", "return NotaInvalida("),
            ("raise NotaInvalida(", "raise ValueError("),
            ("0 <= valor <= 20", "0 <= valor < 20"),
            ("NotaInvalida(Exception)", "NotaInvalida(BaseException)")],
    "176": [('assert valores, "a lista está vazia"',
             'if not valores:\n        return "a lista está vazia"'),
            ("/ len(valores)", "/ 2"), ("/ len(valores)", "// len(valores)")],
    "179": [("self.y = y", "self.y = 2"), ("self.x", "Ponto.x"),
            ("self.x = x\n        self.y = y",
             "self.x = y\n        self.y = x")],
    "180": [("return self.x", "print(self.x + self.y)\n        return self.x"),
            ("self.x + self.y", "x + y"), ("self.x + self.y", "self.x * self.y")],
    "181": [("({self.x}, {self.y})", "({self.x},{self.y})"),
            ("return f", "print(f"), ('f"({self.x}, {self.y})"',
             '"(1, 2)" if self.x else "(0, 0)"')],
    "182": [("({self.x}, {self.y})", "(1, 2)"),
            ("def __repr__", "def repr")],
    "183": [("(self.x, self.y) == (outro.x, outro.y)", "True"),
            ("(self.x, self.y) == (outro.x, outro.y)", "self.x == outro.x"),
            ("(self.x, self.y) == (outro.x, outro.y)",
             "self.x + self.y == outro.x + outro.y")],
    "184": [("return len(self.alunos)", "return 2 if self.alunos else 0"),
            ("def __len__", "def len"), ("self.alunos", "Turma.alunos")],
    "185": [("iter(self.alunos)", "iter(set(self.alunos))"),
            ("iter(self.alunos)", 'iter(["ana", "bo"])'),
            ("self.alunos = alunos", "self.alunos = iter(alunos)")],
    "186": [("    @property\n", ""),
            ("self.largura * self.altura", "self.largura + self.altura"),
            ("self.largura * self.altura", "{3: 12, 1: 1}.get(self.largura)"),
            ("self.altura = altura\n\n    @property\n    def area(self) -> int:\n"
             "        return self.largura * self.altura",
             "self.altura = altura\n        self.feita = largura * altura\n\n"
             "    @property\n    def area(self) -> int:\n"
             "        return self.feita")],
    "187": [("Cao(Animal):", "Cao:\n    def __init__(self, nome):\n"
             "        self.nome = nome\n"),
            ('"woof"', 'print("woof")'), ("self.nome = nome", 'self.nome = "rex"')],
    "188": [("super().__init__(x, y)", "super().__init__(y, x)"),
            ("super().__init__(x, y)", "super().__init__(1, 2)"),
            ("Circulo(Ponto)", "Circulo"), ("self.raio = raio", "self.raio = 5")],
    "189": [("/ len(self.alunos)", "/ 2"), ("/ len(self.alunos)", "// len(self.alunos)"),
            ("return len(self.alunos)", "return 2"),
            ("self.alunos", "Turma.alunos"),
            ("return sum(a.nota for a in self.alunos) / len(self.alunos)",
             "return round(sum(a.nota for a in self.alunos)"
             " / len(self.alunos), 1)")],
    "190": [("valor: int = 0", "valor: int"), ("@dataclass", "@dataclass(eq=False)"),
            ("valor: int = 0", "valor = 0")],
    "191": [("self.nota = nota", "self.valor = nota"),
            ("a.nome))", "a.nome), reverse=True)")],
    "199": [("return n * 2", "return n + 2 if n == 2 else 2"),
            ("return n * 2", "print(n * 2)"), ("return n * 2", "return n * n")],
    "200": [("return n * n", "return n * 2"),
            ("return n * n", "return {3: 9, 1: 1, 2: 4, 5: 25}.get(n)")],
}


def pares(tabela):
    return [pytest.param(eid, valor, id=f"{eid}-{n}")
            for eid, valores in tabela.items()
            for n, valor in enumerate(valores)]


def test_todos_tem_prova():
    assert CERTAS.keys() == TROCAS.keys()
    assert all(len(v) >= 2 for v in (*CERTAS.values(), *TROCAS.values()))


@pytest.mark.parametrize("eid, codigo", pares(CERTAS))
def test_uma_certa_escrita_de_outra_forma_passa(eid, codigo):
    r = corrige(PACK[eid], codigo)
    assert r.resolvido, r.findings


@pytest.mark.parametrize("eid", CERTAS)
def test_a_referencia_passa_limpa(eid):
    r = corrige(PACK[eid], PACK[eid].solution)
    assert r.resolvido and not r.findings, r.findings


@pytest.mark.parametrize("eid, troca", pares(TROCAS))
def test_um_erro_provavel_chumba(eid, troca):
    certo, errado = troca
    solucao = PACK[eid].solution
    assert certo in solucao
    errada = solucao.replace(certo, errado)
    if errado.startswith("print(f"):
        errada = errada.replace('self.y})"', 'self.y})")')
    ast.parse(errada)
    assert not corrige(PACK[eid], errada).ok


@pytest.mark.parametrize("eid", CERTAS)
def test_pass_e_so_a_saida_chumbam(eid, tmp_path):
    """The output of the reference, copied: it is what used to pass."""
    ex = PACK[eid]
    assert not corrige(ex, "pass").ok
    saidas = {(c.stdin, c.args): PyRunner(ex)._run(ex.solution, c, tmp_path).stdout
              for c in ex.cases if not c.call}
    copia = (f"T = {saidas!r}\nle = open(0).read()\n"
             "print([s for (i, _), s in T.items() if i == le][0], end='')\n")
    r = corrige(ex, copia)
    assert not r.ok and "Falta" in r.findings[0].title, r.findings


# -- what the statement has to say, because the cases ask for it ----------

REGRAS = {
    "144": ("com as aspas na mesma linha do texto",
            "with the quotes on the same line as the text"),
    "170": ("escreve `nota(valor)` que devolva o valor e levante `NotaInvalida`",
            "write `nota(valor)` that returns the value and raises `NotaInvalida`"),
    "179": ("guarde os dois valores nos atributos `x` e `y`",
            "stores both values in the attributes `x` and `y`"),
    "186": ("se a `largura` mudar, a `area` muda",
            "if `largura` changes, `area` changes"),
    "189": ("devolve a média das notas, sem a arredondar",
            "returns the average of the grades, without rounding it"),
}


@pytest.mark.parametrize("eid", REGRAS)
def test_o_enunciado_diz_o_que_os_casos_pedem(eid):
    for lang, regra in zip(("pt", "en"), REGRAS[eid]):
        dito = traducao.localiza(PACK[eid], lang).statement.replace("**", "")
        assert regra in " ".join(dito.split()), (lang, dito)


# -- imports that solve nothing -------------------------------------------

@pytest.mark.parametrize("linha", [
    "from collections.abc import Callable",
    "from collections import abc",
    "import collections.abc as cabc",
    "import collections.abc\nf: collections.abc.Callable = abs",
    "import sys",
])
def test_anotar_e_ler_do_stdin_e_sempre_permitido(linha):
    ex = PACK["136"]
    assert ex.allowed_imports == ()
    assert corrige(ex, f"{linha}\n{ex.solution}").resolvido


@pytest.mark.parametrize("linha", [
    "from collections import Counter",
    "import collections",
    "import collections.abc\nc = collections.Counter",
    "import collections.abc\nc = vars(collections)",
    "from collections import abc, Counter",
    "from collections.abc import Callable\nimport collections",
    "from collections.abc import Callable\nfrom typing import Counter",
    'm = __import__("collections.abc")',
    "import statistics",
])
def test_o_resto_de_collections_nao(linha):
    r = corrige(PACK["136"], f"{linha}\n{PACK['136'].solution}")
    assert not r.ok and r.findings[0].severity is Severity.BLOCKER


def test_nos_exames_o_sys_continua_a_chumbar():
    """Their statement says there are no imports."""
    from ft42.core import exames
    ex = next(e for e in exames.load_exames_py())
    assert not corrige(ex, "import sys\n" + ex.solution).ok


@pytest.mark.parametrize("eid, codigo", [
    ("149", """
from functools import wraps
def duplicado(funcao):
    @wraps(funcao)
    def dentro(*args, **kwargs):
        return funcao(*args, **kwargs) * 2
    return dentro
@duplicado
def cinco():
    return 5
print(cinco())
"""),
    ("189", """
from dataclasses import dataclass
@dataclass
class Aluno:
    nome: str
    nota: int
@dataclass
class Turma:
    alunos: list
    def media(self):
        return sum(a.nota for a in self.alunos) / len(self.alunos)
    def __len__(self):
        return len(self.alunos)
t = Turma([Aluno("ana", 15), Aluno("bo", 10)])
print(len(t), f"{t.media():.1f}", sep="\\n")
"""),
    ("191", """
import sys
from dataclasses import dataclass
@dataclass
class Aluno:
    nome: str
    nota: int
alunos = [Aluno(n, int(v)) for n, v in (l.split(",") for l in sys.stdin)]
for a in sorted(alunos, key=lambda a: (-a.nota, a.nome)):
    print(a.nome, a.nota)
"""),
])
def test_a_forma_da_biblioteca_padrao_passa(eid, codigo):
    r = corrige(PACK[eid], codigo)
    assert r.resolvido, r.findings


def test_o_eq_da_referencia_nao_rebenta_com_outra_coisa():
    ex = PACK["183"]
    assert "return NotImplemented" in ex.solution
    sem = ex.solution.replace("""        if not isinstance(outro, PontoIgual):
            return NotImplemented
""", "")
    assert sem != ex.solution and corrige(ex, sem).resolvido


# -- a file that changes from case to case --------------------------------

@pytest.mark.parametrize("eid, certas", [
    ("151", ['for linha in open("dados.txt"):\n    print(linha, end="")\n',
             'import sys\nsys.stdout.write(open("dados.txt").read())\n'
             if "sys" in (PACK["151"].allowed_imports or ()) else
             'print(*open("dados.txt").read().splitlines(), sep="\\n")\n']),
    ("165", ["""
a = [l.strip().split(",") for l in open("notas.csv") if l.strip()]
a.sort(key=lambda p: int(p[1]), reverse=True)
w = max(len(n) for n, _ in a)
with open("relatorio.txt", "w") as f:
    for n, v in a:
        print(n.ljust(w), v.zfill(2), file=f)
    print("media: %.1f" % (sum(int(v) for _, v in a) / len(a)), file=f)
print(open("relatorio.txt").read(), end="")
"""]),
    ("193", ["from contas import dobro\nprint(dobro(21))\n",
             'import contas as c\nprint("%d" % c.dobro(21))\n']),
])
def test_a_saida_fixa_de_um_ficheiro_chumba(eid, certas, tmp_path):
    ex = PACK[eid]
    assert corrige(ex, ex.solution).resolvido
    for certa in certas:
        assert corrige(ex, certa).resolvido
    for i, (nome, texto) in enumerate(ex.given.items()):
        (tmp_path / nome).write_text(texto)
    fixa = PyRunner(ex)._run(ex.solution, ex.cases[0], tmp_path).stdout
    assert fixa
    assert not corrige(ex, f"print({fixa!r}, end='')").ok


# -- the solutions say their types ----------------------------------------

#: The first lesson on functions explains annotations. Before it, a solution
#: does not show what was not taught.
LICAO = "136"


def sem_anotacao(codigo: str) -> list[str]:
    falta = []
    for no in ast.walk(ast.parse(codigo)):
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = no.args
            todos = [*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg]
            if no.returns is None or any(
                    p is not None and p.annotation is None
                    and p.arg not in ("self", "cls") for p in todos):
                falta.append(no.name)
    return falta


def test_depois_da_licao_todas_as_solucoes_tem_anotacoes():
    """`load_py_pack` comes in the order of study."""
    ids = [e.id[7:] for e in TODOS]
    depois = TODOS[ids.index(LICAO):]
    assert "-> int" in PACK[LICAO].explanation
    assert len(depois) > 50
    falta = {e.id: n for e in depois if (n := sem_anotacao(e.solution))}
    assert not falta
