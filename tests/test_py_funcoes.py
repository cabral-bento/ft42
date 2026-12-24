"""The exercises that ask for a function are graded by the function.

They used to be graded by what the whole program printed, and an answer without
the function asked for passed. Each one here: the reference, two right answers
written in another way (the second is unusual), and the wrong ones that used to
pass or that only know the examples.
"""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.pyex import PyExercise, PyRunner, load_py_pack  # noqa: E402

PACK = {e.id: e for e in load_py_pack()}


def corrige(ex: PyExercise, resposta: str):
    return PyRunner(ex).check(resposta)


#: Right answers written in another way; the last one of each is unusual.
CERTAS = {
    "python/010": ["""
import sys
def mediana(numeros):
    copia = list(numeros)
    copia.sort()
    n = len(copia)
    if n == 0:
        return None
    if n % 2 == 1:
        return copia[n // 2]
    return (copia[n // 2] + copia[n // 2 - 1]) / 2
m = mediana([float(x) for x in sys.stdin])
print("vazio" if m is None else f"{m:g}")
""", """
def mediana(numeros):
    v = sorted(map(float, numeros))
    return (v[~(len(v) // 2)] + v[len(v) // 2]) / 2 if v else None
import sys
if __name__ == "__main__":
    m = mediana(sys.stdin.read().split())
    print("vazio" if m is None else int(m) if m.is_integer() else m)
"""],
    "python/143": ["""
def dividir(a, b):
    return a // b, a % b


q, r = dividir(int(input()), int(input()))
print(q)
print(r)
""", """
dividir = lambda a, b: list(divmod(a, b))
print(*dividir(*[int(input()) for _ in "ab"]), sep="\\n")
"""],
    "python/148": ["""
def contador():
    n = 0

    def proximo():
        nonlocal n
        n += 1
        return n
    return proximo


c = contador()
print(c())
print(c())
print(c())
""", """
def contador():
    return iter(range(1, 10**9)).__next__
c = contador()
for _ in range(3):
    print(c())
"""],
    "python/150": ["""
def ordenada(lista):
    return sorted(lista)


def ordenar(lista):
    lista.sort()


dados = [3, 1, 2]
print(ordenada(dados))
print(dados)
print(ordenar(dados))
print(dados)
""", """
def ordenar(lista):
    lista[:] = ordenada(lista)
def ordenada(lista):
    if not lista:
        return []
    p, *r = lista
    return (ordenada([x for x in r if x < p]) + [p]
            + ordenada([x for x in r if x >= p]))
if __name__ == "__main__":
    dados = [3, 1, 2]
    for f in ordenada, ordenar:
        print(f(dados), dados, sep="\\n")
"""],
    "python/169": ["""
def nota(valor):
    if not 0 <= valor <= 20:
        raise ValueError(f"nota fora do intervalo: {valor}")
    return valor


try:
    print(nota(int(input())))
except ValueError as e:
    print(e)
""", """
class Fora(ValueError):
    def __str__(self):
        return "nota fora do intervalo: %d" % self.args
def nota(valor):
    if valor in range(21):
        return valor
    raise Fora(valor)
def main():
    try:
        print(nota(int(input())))
    except ValueError as e:
        print(e)
main()
"""],
    "python/192": ["""
import sys


class SaldoInsuficiente(Exception):
    pass


class Conta:
    def __init__(self, saldo=0):
        self.saldo = saldo

    def depositar(self, valor):
        if valor <= 0:
            raise ValueError("valor invalido")
        self.saldo += valor

    def retirar(self, valor):
        if valor > self.saldo:
            raise SaldoInsuficiente("saldo insuficiente")
        self.saldo -= valor

    def __str__(self):
        return f"saldo: {self.saldo}"


conta = Conta()
for linha in sys.stdin:
    p = linha.split()
    try:
        if len(p) == 2 and p[0] == "dep":
            conta.depositar(int(p[1]))
        elif len(p) == 2 and p[0] == "ret":
            conta.retirar(int(p[1]))
        elif p == ["mostra"]:
            print(conta)
        else:
            print("comando invalido", file=sys.stderr)
    except (ValueError, SaldoInsuficiente) as e:
        print(e, file=sys.stderr)
print(conta)
""", """
import sys
class SaldoInsuficiente(Exception): ...
class Conta:
    def __init__(self, saldo=0):
        self._movimentos = [saldo]
    def depositar(self, valor):
        if not valor > 0:
            raise ValueError
        self._movimentos.append(valor)
    def retirar(self, valor):
        if sum(self._movimentos) - valor < 0:
            raise SaldoInsuficiente
        self._movimentos.append(-valor)
    def __str__(self):
        return "saldo: " + str(sum(self._movimentos))
def main():
    c = Conta()
    faz = {"dep": c.depositar, "ret": c.retirar, "mostra": lambda: print(c)}
    for linha in sys.stdin:
        nome, *resto = linha.split()
        try:
            faz[nome](*map(int, resto))
        except Exception as e:
            print("erro", repr(e), file=sys.stderr)
    print(c)
main()
"""],
}

#: Only the examples of the statement, or of the program's cases; and the
#: mistakes that a program alone does not show.
ERRADAS = {
    "python/010": ["""
def mediana(numeros):
    return {3: 2, 4: 2.5, 0: None, 1: 7, 5: 5}[len(numeros)]
""", """
import sys
v = sorted(float(x) for x in sys.stdin)
n = len(v)
if not v:
    print("vazio")
else:
    print(f"{(v[n // 2] + v[(n - 1) // 2]) / 2:g}")
""", """
import sys
def mediana(numeros):
    numeros.sort()
    n = len(numeros)
    if not n:
        return None
    return (numeros[n // 2] + numeros[(n - 1) // 2]) / 2
if __name__ == "__main__":
    m = mediana([float(x) for x in sys.stdin])
    print("vazio" if m is None else f"{m:g}")
"""],
    "python/143": ["""
def dividir(a, b):
    print(a // b)
    print(a % b)


dividir(int(input()), int(input()))
""", """
def dividir(a, b):
    return (3, 1) if a == 7 else (2, 0)
print(*dividir(int(input()), int(input())), sep="\\n")
"""],
    "python/148": ["print(1)\nprint(2)\nprint(3)\n", """
n = 0
def contador():
    def soma():
        global n
        n += 1
        return n
    return soma
c = contador()
print(c())
print(c())
print(c())
"""],
    "python/150": ["print([1, 2, 3], [3, 1, 2], None, [1, 2, 3], sep='\\n')\n", """
def ordenada(lista):
    return [1, 2, 3]
def ordenar(lista):
    lista[:] = [1, 2, 3]
dados = [3, 1, 2]
print(ordenada(dados))
print(dados)
print(ordenar(dados))
print(dados)
"""],
    "python/169": ["""
v = int(input())
print(v if 0 <= v < 20 else f"nota fora do intervalo: {v}")
""", """
v = int(input())
print(v if 0 <= v <= 20 else f"nota fora do intervalo: {v}")
""", """
def nota(valor):
    if 0 <= valor <= 20:
        return valor
    return f"nota fora do intervalo: {valor}"
print(nota(int(input())))
"""],
    "python/192": ["""
import sys
s = 0
for l in sys.stdin:
    p = l.split()
    if p[0] == "dep" and int(p[1]) > 0:
        s += int(p[1])
    elif p[0] == "ret" and int(p[1]) <= s:
        s -= int(p[1])
    elif p[0] == "mostra":
        print(f"saldo: {s}")
    else:
        print("erro", file=sys.stderr)
print(f"saldo: {s}")
""", """
class SaldoInsuficiente(Exception):
    pass
class Conta:
    def __init__(self, saldo=0):
        self.saldo = saldo
    def __str__(self):
        return "saldo: 0"
print("saldo: 70\\nsaldo: 70")
"""],
}


#: A table of the values in sight, and other answers that fit few cases.
ERRADAS["python/010"].append("""
import sys
def mediana(numeros):
    v = sorted(numeros)
    fixas = {(1, 2, 3): 2, (1, 2, 3, 4): 2.5, (): None, (7,): 7, (5, 5, 5): 5,
             (-4, -4, 2.5, 10): -0.75}
    return fixas.get(tuple(v), 0)
if __name__ == "__main__":
    m = mediana([float(x) for x in sys.stdin])
    print("vazio" if m is None else f"{m:g}")
""")
ERRADAS["python/143"].append("""
def dividir(a, b):
    return {7: (3, 1), 10: (2, 0), 3: (0, 3)}.get(a)
print(*dividir(int(input()), int(input())), sep="\\n")
""")
ERRADAS["python/148"].append("""
def contador():
    return iter([1, 2, 3, 4]).__next__
c = contador()
print(c())
print(c())
print(c())
""")
ERRADAS["python/150"].append("""
def ordenada(lista):
    return [1, 2, 3]
def ordenar(lista):
    lista.sort()
dados = [3, 1, 2]
print(ordenada(dados))
print(dados)
print(ordenar(dados))
print(dados)
""")
ERRADAS["python/169"].append("""
def nota(v):
    if v in (50, -1, 21):
        raise ValueError(f"nota fora do intervalo: {v}")
    return v
try:
    print(nota(int(input())))
except ValueError as e:
    print(e)
""")
#: The balance kept in the class: two accounts share it.
ERRADAS["python/192"].append(CERTAS["python/192"][0].replace(
    "self.saldo", "Conta.saldo"))


def pares(tabela):
    return [pytest.param(eid, codigo, id=f"{eid[7:]}-{n}")
            for eid, codigos in tabela.items()
            for n, codigo in enumerate(codigos)]


@pytest.mark.parametrize("eid, codigo", pares(CERTAS))
def test_uma_certa_escrita_de_outra_forma_passa(eid, codigo):
    r = corrige(PACK[eid], codigo)
    assert r.resolvido, r.findings


@pytest.mark.parametrize("eid, codigo", pares(ERRADAS))
def test_a_errada_dos_seis_chumba(eid, codigo):
    assert not corrige(PACK[eid], codigo).ok


@pytest.mark.parametrize("eid", ERRADAS)
def test_pass_chumba(eid):
    assert not corrige(PACK[eid], "pass").ok


@pytest.mark.parametrize("eid", ERRADAS)
def test_so_escrever_a_saida_chumba(eid, tmp_path):
    """The output of the reference, copied: it is what used to pass."""
    ex = PACK[eid]
    programa = [c for c in ex.cases if not getattr(c, "call", "")]
    copiada = {c.stdin: PyRunner(ex)._run(ex.solution, c, tmp_path).stdout
               for c in programa}
    r = corrige(ex, f"print({copiada!r}[open(0).read()], end='')\n")
    assert not r.ok and "Falta" in r.findings[0].title


def test_a_referencia_passa_tres_vezes_e_em_paralelo():
    todos = [PACK[eid] for eid in ERRADAS for _ in range(3)]
    with ThreadPoolExecutor(3) as em_paralelo:
        for r in em_paralelo.map(lambda ex: corrige(ex, ex.solution), todos):
            assert r.resolvido and not r.findings, r.findings


@pytest.mark.parametrize("eid, certo, errado, titulo", [
    ("python/010", "    meio = len", "    if len(v) == 5: return 1\n    meio = len",
     "mediana([0, 7, 4, 1, 8]) devolveu 1, esperava 4"),
    ("python/143", "return a // b, a % b",
     "return (a // b, a % b) if a > b or a == 3 else (a, 0)",
     "dividir(1, 4) devolveu (1, 0), esperava (0, 1)"),
    ("python/148", "return total", "return min(total, 9)",
     "c() devolveu 9, esperava 10"),
    ("python/150", "return sorted(lista)",
     "return sorted(lista) if 9 not in lista else [9]",
     "ordenada([4, 9, -9, 7]) devolveu [9], esperava [-9, 4, 7, 9]"),
    ("python/169", "0 <= valor <= 20", "0 <= valor <= 24 or valor == 50",
     "nota(21) devolveu 21, esperava a exceção ValueError"),
    ("python/192", "self.saldo -= valor", "self.saldo -= min(valor, 50) % 23",
     "str(c) devolveu"),
])
def test_diz_a_chamada_que_falhou_com_os_valores(eid, certo, errado, titulo):
    """A student cannot type `dividir(a, b)`, nor find it in a list of ninety."""
    solucao = PACK[eid].solution
    assert certo in solucao
    if eid == "python/010":
        errado = errado.replace("len(v)", "len(ordenados)")
    if eid == "python/169":
        solucao = solucao.replace("not 0 <= valor <= 20", "not (0 <= valor <= 20)")
        errado = "0 <= valor <= 24"
    r = corrige(PACK[eid], solucao.replace(certo, errado))
    assert r.findings[0].title.startswith(titulo), r.findings
