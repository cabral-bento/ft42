"""Eight Python statements that did not say everything.

A student who followed them to the letter could fail: the rule was only in the
reference. Each one now says its rule, in both languages.
"""

from __future__ import annotations

import pytest

from ft42.core import traducao
from ft42.core.pyex import PyRunner, load_py_pack

PACK = {e.id: e for e in load_py_pack()}

#: id: (rule in Portuguese, rule in English, an answer that follows the
#: statement and is not the reference, an answer the old statement allowed)
REGRAS = {
    "python/010": (
        "Sem nenhum número na entrada, imprime `vazio`.",
        "With no numbers in the input, it prints `vazio`.",
        """
import sys


def mediana(numeros):
    copia = list(numeros)
    copia.sort()
    n = len(copia)
    if n == 0:
        return None
    if n % 2 == 1:
        return copia[n // 2]
    return (copia[n // 2 - 1] + copia[n // 2]) / 2


numeros = [int(linha) for linha in sys.stdin]
print(mediana(numeros) if numeros else "vazio")
""",
        """
import sys


def mediana(numeros):
    if not numeros:
        return None
    ordenados = sorted(numeros)
    meio = len(ordenados) // 2
    if len(ordenados) % 2:
        return ordenados[meio]
    return (ordenados[meio - 1] + ordenados[meio]) / 2


print(mediana([int(linha) for linha in sys.stdin]))
"""),
    "python/038": (
        "Imprime a lista tal como o Python a mostra: a b c b b -> ['a', 'c', 'b']",
        "Print the list as Python shows it: a b c b b -> ['a', 'c', 'b']",
        """
palavras = input().split()
try:
    del palavras[palavras.index(input())]
except ValueError:
    pass
print(palavras)
""",
        """
palavras = input().split()
alvo = input()
if alvo in palavras:
    palavras.remove(alvo)
print(*palavras)
"""),
    "python/040": (
        "Imprime as listas tal como o Python as mostra: `['ana', 'bo', 'cid']`.",
        "Print the lists as Python shows them: `['ana', 'bo', 'cid']`.",
        """
palavras = input().split()
ordenada = sorted(palavras)
print(ordenada, palavras, sep="\\n")
palavras.sort()
print(str(palavras))
""",
        """
palavras = input().split()
print(*sorted(palavras))
print(*palavras)
palavras.sort()
print(*palavras)
"""),
    "python/077": (
        "Uma linha vazia salta-se: não se imprime nada para ela.",
        "An empty line is skipped: nothing is printed for it.",
        """
import sys

for linha in sys.stdin:
    if linha.strip():
        print(sum(int(x) for x in linha.split()))
""",
        """
import sys

for linha in sys.stdin:
    print(sum(int(x) for x in linha.split()))
"""),
    "python/100": (
        "um caractere ou um pedaço de texto. Imprime quantas vezes aparece, sem "
        "contar sobreposições: em `aaa`, o `aa` aparece uma vez.",
        "a character or a piece of text. Print how many times it appears, "
        "without counting overlaps: in `aaa`, `aa` appears once.",
        """
texto = input()
alvo = input()
vezes = 0
i = 0
while i < len(texto):
    if texto[i:i + len(alvo)] == alvo:
        vezes += 1
        i += len(alvo)
    else:
        i += 1
print(vezes)
""",
        """
texto = input()
alvo = input()
vezes = 0
for c in texto:
    if c == alvo:
        vezes += 1
print(vezes)
"""),
    "python/139": (
        "Imprime cada resultado logo depois da chamada, antes de fazer a "
        "seguinte: uma lista por linha, tal como o Python a mostra.",
        "Print each result right after its call, before making the next one: "
        "one list per line, as Python shows it.",
        """
def mal(item, lista=[]):
    lista += [item]
    return lista


def bem(item, lista=None):
    lista = [] if lista is None else lista
    lista.append(item)
    return lista


for funcao in (mal, bem):
    for item in (1, 2):
        print(funcao(item))
""",
        """
def mal(item, lista=[]):
    lista.append(item)
    return lista


def bem(item, lista=None):
    if lista is None:
        lista = []
    lista.append(item)
    return lista


a = mal(1)
b = mal(2)
c = bem(1)
d = bem(2)
print(a, b, c, d, sep="\\n")
"""),
    "python/172": (
        "Um número negativo conta a partir do fim, como no Python: `-1` é a "
        "última palavra.",
        "A negative number counts from the end, as in Python: `-1` is the last "
        "word.",
        """
palavras = input().split()
try:
    escolhida = palavras[int(input())]
except IndexError:
    escolhida = "fora"
print(escolhida)
""",
        """
palavras = input().split()
posicao = int(input())
try:
    if posicao < 0:
        raise IndexError
    print(palavras[posicao])
except IndexError:
    print("fora")
"""),
    "python/187": (
        "O `Cao` chama-se `rex`.",
        "The `Cao` is called `rex`.",
        """
class Animal:
    def __init__(self, nome):
        self.nome = nome

    def fala(self):
        return "..."


class Cao(Animal):
    def fala(self):
        return "woof"


bicho, rex = Animal("gato"), Cao("rex")
print(bicho.fala(), rex.fala(), rex.nome, sep="\\n")
""",
        """
class Animal:
    def __init__(self, nome):
        self.nome = nome

    def fala(self):
        return "..."


class Cao(Animal):
    def fala(self):
        return "woof"


print(Animal("gato").fala())
cao = Cao("bobi")
print(cao.fala())
print(cao.nome)
"""),
}


@pytest.mark.parametrize("ident", REGRAS)
def test_o_enunciado_diz_a_regra_que_o_corretor_exige(ident):
    pt, en, segue, permitida_antes = REGRAS[ident]
    e = PACK[ident]
    assert PyRunner(e).check(segue).ok, "follows the statement and fails"
    # While this one fails, the statement has to say why.
    assert not PyRunner(e).check(permitida_antes).ok
    for lang, regra in (("pt", pt), ("en", en)):
        dito = " ".join(traducao.localiza(e, lang).statement.split())
        assert regra in dito, (lang, dito)
