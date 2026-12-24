"""Wrong Python answers that used to pass, because the case that shows the
mistake was missing.

Each row is one exercise: the wrong answers have to fail, and the right ones,
written differently from the reference, have to pass. What the program prints
cannot tell whether the function or class asked for exists, so that is not
tested here.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.verdict import Severity  # noqa: E402
from ft42.core.pyex import PyRunner, load_py_pack  # noqa: E402

PACK = {e.id: e for e in load_py_pack()}

#: A right answer to each exercise, but for LIMITES, where the mistake goes.
VALIDADOR = """
import sys
boas = mas = 0
for linha in sys.stdin:
    campos = linha.strip().split(",")
    try:
        nome, nota = campos
        if not (LIMITES):
            raise ValueError
    except ValueError:
        print("linha recusada", file=sys.stderr)
        mas += 1
    else:
        print(nome, int(nota))
        boas += 1
print("validas:", boas)
print("invalidas:", mas)
sys.exit(1 if mas else 0)
"""

IDADE = """
import json
import sys
try:
    d = json.load(sys.stdin)
    nome, idade = d["nome"], d["idade"]
    certo = (type(nome) is str and nome != "" and type(idade) is int
             and LIMITES)
except (ValueError, KeyError, TypeError):
    certo = False
if not certo:
    sys.exit("invalido")
print("ok", nome, idade)
"""

CONFIG = """
import sys
lido = {}
for linha in sys.stdin.read().splitlines():
    linha = linha.strip()
    if linha == "" or linha[0] == "#":
        continue
    if "=" not in linha:
        sys.exit("falta o =")
    chave, valor = (p.strip() for p in linha.split("=", 1))
    if chave in lido:
        sys.exit("repetida")
    if chave == "porta":
        certo = valor.isdecimal() and LIMITES
    elif chave == "host":
        certo = len(valor.split()) == 1 and len(valor) > 0
    elif chave == "debug":
        certo = valor == "true" or valor == "false"
    else:
        certo = False
    if not certo:
        sys.exit("linha errada")
    lido[chave] = valor
if "porta" not in lido:
    sys.exit("falta a porta")
print("\\n".join(f"{c}={lido[c]}" for c in sorted(lido)))
"""

DOBRO = """
import sys
try:
    n = int(input())
    if not (LIMITES):
        raise ValueError
except ValueError:
    print("recusado", file=sys.stderr)
    sys.exit(2)
print(n + n)
"""


NOTA = """
def nota(valor):
    if LIMITES:
        return valor
    raise ValueError("nota fora do intervalo: " + str(valor))
try:
    resposta = nota(int(input()))
except ValueError as e:
    resposta = e
print(resposta)
"""

PROPRIA = """
class NotaInvalida(Exception):
    def __init__(self, valor):
        super().__init__("nota fora do intervalo: %d" % valor)
def nota(valor):
    if LIMITES:
        return valor
    raise NotaInvalida(valor)
try:
    linhas = ["ok", nota(int(input()))]
except NotaInvalida as e:
    linhas = [type(e).__name__, e]
print(*linhas, sep="\\n")
"""

ALUNOS = """
import sys
class Aluno:
    def __init__(self, linha):
        self.nome, nota = linha.strip().split(",")
        self.nota = int(nota)
alunos = [Aluno(linha) for linha in sys.stdin if linha.strip()]
ORDENA
for a in alunos:
    print(f"{a.nome} {a.nota}")
"""

CONTA = """
import sys
class SaldoInsuficiente(Exception):
    pass
class Conta:
    def __init__(self, saldo=0):
        self.saldo = saldo
    def depositar(self, valor):
        if not valor > 0:
            raise ValueError("deposito")
        self.saldo = self.saldo + valor
    def retirar(self, valor):
        if not (LIMITES):
            raise SaldoInsuficiente("saldo")
        self.saldo = self.saldo - valor
    def __str__(self):
        return "saldo: " + str(self.saldo)
c = Conta()
for linha in sys.stdin.read().splitlines():
    try:
        comando, *resto = linha.split()
        if comando == "mostra":
            print(c)
        else:
            {"dep": c.depositar, "ret": c.retirar}[comando](int(resto[0]))
    except (SaldoInsuficiente, ValueError, KeyError, IndexError) as e:
        print("recusado:", repr(e), file=sys.stderr)
print(c)
"""


def _com(modelo: str, limites: str) -> str:
    return modelo.replace("LIMITES", limites)


#: id -> (wrong answers, right answers)
RESPOSTAS: dict[str, tuple[dict[str, str], tuple[str, str]]] = {
    "python/027": (
        {"equal at the end": """
a, b, c = (int(input()) for _ in range(3))
print("sim" if a < b <= c else "nao")
"""},
        ("""
a, b, c = [int(input()) for _ in range(3)]
print("sim" if a < b and b < c else "nao")
""", """
n = [int(input()), int(input()), int(input())]
if n == sorted(set(n)):
    print("sim")
else:
    print("nao")
""")),
    "python/039": (
        {"looks inside the text": """
linha = input()
print("sim" if input() in linha else "nao")
"""},
        ("""
linha = input().split()
print("sim" if linha.count(input()) else "nao")
""", """
palavras = input().split()
alvo = input()
resposta = "nao"
for p in palavras:
    if p == alvo:
        resposta = "sim"
print(resposta)
""")),
    "python/051": (
        {"order of arrival": """
p = list(dict.fromkeys(input().split()))
print(len(p))
print(*p)
"""},
        ("""
p = sorted(set(input().split()))
print(len(p), " ".join(p), sep="\\n")
""", """
vistas = []
for p in input().split():
    if p not in vistas:
        vistas.append(p)
vistas.sort()
print(len(vistas))
print(*vistas)
""")),
    "python/094": (
        {"right side left as it was": """
l = input()
print(f"[{l.strip()}]")
print(f"[{l.lstrip()}]")
print(f"[{l}]")
""", "left side cleaned on both": """
l = input()
print(f"[{l.strip()}]")
print(f"[{l.strip()}]")
print(f"[{l.rstrip()}]")
"""},
        ("""
l = input()
for limpa in (l.strip(), l.lstrip(), l.rstrip()):
    print("[" + limpa + "]")
""", """
l = input()
a = l
while a.startswith(" "):
    a = a[1:]
b = l
while b.endswith(" "):
    b = b[:-1]
print("[%s]" % a.rstrip())
print("[%s]" % a)
print("[%s]" % b)
""")),
    "python/117": (
        {"zero counted as positive": """
print([int(x) for x in input().split() if int(x) >= 0])
"""},
        ("""
print(list(filter(lambda n: n > 0, map(int, input().split()))))
""", """
bons = []
for x in input().split():
    if int(x) >= 1:
        bons.append(int(x))
print(bons)
""")),
    "python/123": (
        {"sorted as text": """
print(*sorted({str(len(p)) for p in input().split()}))
"""},
        ("""
print(*sorted(set(map(len, input().split()))))
""", """
t = []
for p in input().split():
    if len(p) not in t:
        t.append(len(p))
t.sort()
print(" ".join(map(str, t)))
""")),
    "python/126": (
        {"five letters are enough": """
p = input().split()
print(any(len(x) >= 5 for x in p))
print(all(x.islower() for x in p))
"""},
        ("""
p = input().split()
print(any(len(x) >= 6 for x in p))
print(all(x == x.lower() for x in p))
""", """
p = input().split()
print(max(len(x) for x in p) > 5)
print(not any(x != x.lower() for x in p))
""")),
    "python/169": (
        {"20 refused": _com(NOTA, "0 <= valor < 20")},
        (_com(NOTA, "0 <= valor <= 20"),
         _com(NOTA, "valor in range(21)"))),
    "python/170": (
        {"0 and 20 refused": _com(PROPRIA, "0 < valor < 20"),
         "0 refused": _com(PROPRIA, "0 < valor <= 20"),
         "20 refused": _com(PROPRIA, "0 <= valor < 20")},
        (_com(PROPRIA, "0 <= valor <= 20"),
         _com(PROPRIA, "valor in range(21)"))),
    "python/178": (
        {"zero refused": _com(VALIDADOR, "0 < int(nota) <= 20")},
        (_com(VALIDADOR, "0 <= int(nota) <= 20"),
         _com(VALIDADOR, "int(nota) in range(21)"))),
    "python/191": (
        {"grade sorted as text": ALUNOS.replace("ORDENA", """
alunos.sort(key=lambda a: a.nome)
alunos.sort(key=lambda a: str(a.nota), reverse=True)
""")},
        (ALUNOS.replace("ORDENA", """
alunos.sort(key=lambda a: a.nome)
alunos.sort(key=lambda a: a.nota, reverse=True)
"""), ALUNOS.replace("ORDENA", """
alunos = sorted(alunos, key=lambda a: (100 - a.nota, a.nome))
"""))),
    "python/192": (
        {"cannot empty the account": _com(CONTA, "valor < self.saldo")},
        (_com(CONTA, "valor <= self.saldo"),
         _com(CONTA, "self.saldo - valor >= 0"))),
    "python/201": (
        {"1 and 100 refused": _com(DOBRO, "1 < n < 100"),
         "1 refused": _com(DOBRO, "1 < n <= 100"),
         "100 refused": _com(DOBRO, "1 <= n < 100")},
        (_com(DOBRO, "1 <= n <= 100"), _com(DOBRO, "n in range(1, 101)"))),
    "python/208": (
        {"no upper limit": _com(IDADE, "idade >= 0"),
         "150 refused": _com(IDADE, "0 <= idade < 150"),
         "0 refused": _com(IDADE, "0 < idade <= 150")},
        (_com(IDADE, "0 <= idade <= 150"),
         _com(IDADE, "idade in range(151)"))),
    "python/212": (
        {"no upper limit": _com(CONFIG, "int(valor) >= 1"),
         "65535 refused": _com(CONFIG, "1 <= int(valor) < 65535")},
        (_com(CONFIG, "1 <= int(valor) <= 65535"),
         _com(CONFIG, "int(valor) in range(1, 65536)"))),
}

ERRADAS = [pytest.param(eid, codigo, id=f"{eid[7:]}-{nome.replace(' ', '-')}")
           for eid, (erradas, _) in RESPOSTAS.items()
           for nome, codigo in erradas.items()]
CERTAS = [pytest.param(eid, codigo, id=f"{eid[7:]}-{n}")
          for eid, (_, certas) in RESPOSTAS.items()
          for n, codigo in enumerate(certas, 1)]


@pytest.mark.parametrize("eid, codigo", ERRADAS)
def test_a_errada_chumba(eid, codigo):
    r = PyRunner(PACK[eid]).check(codigo)
    assert not r.ok, f"{eid}: a wrong answer passes"
    #: Failed by what it prints, or by what the function gives, and not by
    #: crashing or by an import.
    assert [a.severity for a in r.findings] == [Severity.FAIL]
    if PACK[eid].signature:
        assert r.findings[0].title.startswith(
            tuple(c.call for c in PACK[eid].cases if c.call))
        return
    assert re.match("Saída diferente|Different output|Código de saída|"
                    "Different exit code", r.findings[0].title), \
        r.findings[0].title


@pytest.mark.parametrize("eid, codigo", CERTAS)
def test_a_certa_passa(eid, codigo):
    r = PyRunner(PACK[eid]).check(codigo)
    assert r.ok, [(a.title, a.evidence) for a in r.findings]


@pytest.mark.parametrize("eid", RESPOSTAS)
def test_a_referencia_passa(eid):
    assert PyRunner(PACK[eid]).check(PACK[eid].solution).ok
