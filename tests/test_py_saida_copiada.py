"""Python: who copies the output fails, and right code still passes.

`tools/saida_copiada_py.tsv` has one line for each exercise, written by the
script of the same name. Here is the proof of the ones that were closed. With a
single case, or cases that all gave the same, a `print` of that output passed.
For each: right answers written in another way pass, the first like a student
who only got to that lesson, the last unusual; the copied output and a likely
mistake do not.
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "tools")]

import saida_copiada  # noqa: E402
import saida_copiada_py  # noqa: E402

from ft42.core import traducao  # noqa: E402
from ft42.core.cpack import load_c_pack  # noqa: E402
from ft42.core.pyex import PyRunner, load_py_pack  # noqa: E402

PACK = {e.id[7:]: e for e in load_py_pack() if e.id.startswith("python/")}

CERTAS = {
    "046": ["""
idades = {"ana": 30, "bo": 25}
n = input()
i = input()
i = int(i)
primeira = idades["ana"]
idades[n] = i
print(primeira)
print(idades)
print(len(idades))
""", """
idades = {"ana": 30, "bo": 25}
idades |= {input(): int(input())}
print(idades.get("ana"), dict(idades.items()), sum(1 for _ in idades), sep="\\n")
"""],
    "049": ["""
precos = {"pao": 1, "leite": 2, "ovos": 3}
p = input()
v = int(input())
precos[p] = v
for c in sorted(precos):
    print(c + "=" + str(precos[c]))
""", """
precos = {"pao": 1, "leite": 2, "ovos": 3}
precos.update({input(): input()})
print("\\n".join(map("=".join, sorted((c, str(v)) for c, v in precos.items()))))
"""],
    "050": ["""
precos = {"pao": 1, "leite": 2}
p = input()
v = int(input())
precos[p] = v
chaves = list(precos)
chaves.sort()
print(chaves)
total = 0
for c in precos:
    total = total + precos[c]
print(total)
if "ovos" in precos:
    print("sim")
else:
    print("nao")
""", """
precos = dict(pao=1, leite=2, **{input(): int(input())})
print([*sorted(precos)], sum(precos[c] for c in precos),
      ("nao", "sim")[precos.get("ovos") is not None], sep="\\n")
"""],
    "054": ["""
a = [1, 2]
n = int(input())
b = list(a)
b.append(n)
print(a)
print(b)
""", """
a = [1, 2]
print(a, [*a, int(input())], sep="\\n")
"""],
    "059": ["""
m = [[1, 2], [3], [], [4, 5]]
nova = []
for t in input().split():
    nova.append(int(t))
m.append(nova)
tudo = []
for linha in m:
    for x in linha:
        tudo.append(x)
print(tudo)
""", """
m = [[1, 2], [3], [], [4, 5]]
print(sum(m + [list(map(int, input().split()))], []))
"""],
    "078": ["""
import sys
m = []
for linha in sys.stdin:
    m.append(linha.split())
for j in range(len(m[0])):
    texto = ""
    for i in range(len(m)):
        if i > 0:
            texto = texto + " "
        texto = texto + m[i][j]
    print(texto)
""", """
m = []
while True:
    try:
        m += [input().split()]
    except EOFError:
        break
for coluna in zip(*m):
    print(*coluna)
"""],
    "106": ["""
texto = "um\\ndois\\ntres"
nova = input()
texto = texto + "\\n" + nova
linhas = texto.split("\\n")
print(len(linhas))
print(linhas)
""", """
texto = "um\\ndois\\ntres"
texto = f"{texto}\\n{input()}\\n"
print(texto.count("\\n"), texto.splitlines(), sep="\\n")
"""],
    "120": ["""
m = [[1, 2], [3], [], [4, 5]]
nova = []
for t in input().split():
    nova.append(int(t))
m.append(nova)
print([x for linha in m for x in linha])
""", """
m = [[1, 2], [3], [], [4, 5]] + [[int(t) for t in input().split()]]
print([l[i] for l in m for i in range(len(l))])
"""],
    "132": ["""
import sys
m = []
for linha in sys.stdin:
    nova = []
    for t in linha.split():
        nova.append(int(t))
    m.append(nova)
r = []
for c in zip(*m):
    r.append(list(c))
print(r)
""", """
print(list(map(list, zip(*(map(int, l.split()) for l in open(0))))))
"""],
    "134": ["""
precos = {"pao": 1, "leite": 2}
p = input()
precos[p] = int(input())
novo = {}
for c, v in precos.items():
    novo[v] = c
print(novo)
""", """
precos = {"pao": 1, "leite": 2}
precos.setdefault(input(), int(input()))
print(dict(zip(precos.values(), precos)))
"""],
    "152": ["""
n = 1
with open("dados.txt") as f:
    for linha in f:
        print(str(n) + ": " + linha, end="")
        n += 1
""", """
print(*(f"{i + 1}: {l}" for i, l in
        enumerate(open("dados.txt").read().splitlines())), sep="\\n")
"""],
    "153": ["""
linhas = 0
palavras = 0
letras = 0
with open("texto.txt") as f:
    for linha in f:
        linhas += 1
        palavras += len(linha.split())
        letras += len(linha)
print(linhas)
print(palavras)
print(letras)
""", """
t = open("texto.txt").read()
print(t.count("\\n"), len(t.split()), sum(1 for _ in t), sep="\\n")
"""],
    "156": ["""
from pathlib import Path
if Path("dados.txt").exists():
    print("sim")
else:
    print("nao")
if Path("ausente.txt").exists():
    print("sim")
else:
    print("nao")
""", """
import pathlib
aqui = {p.name for p in pathlib.Path().iterdir()}
print(*("sim" if n in aqui else "nao" for n in ("dados.txt", "ausente.txt")),
      sep="\\n")
"""],
    "157": ["""
from pathlib import Path
texto = input()
p = Path(texto)
print(p.name)
print(p.stem)
print(p.suffix)
print(p.parent)
print(p.with_suffix(".o"))
""", """
import pathlib
p = pathlib.PurePosixPath(input())
print(p.parts[-1], p.stem, p.suffix, "/".join(p.parts[:-1]),
      p.parent / (p.stem + ".o"), sep="\\n")
"""],
    "158": ["""
from pathlib import Path
t = Path("dados.txt").read_text()
Path("copia.txt").write_text(t)
c = Path("copia.txt").read_text()
print(c, end="")
""", """
import pathlib
de, para = map(pathlib.Path, ("dados.txt", "copia.txt"))
para.write_text(de.read_text())
print(*para.read_text().splitlines(), sep="\\n")
"""],
    "160": ["""
with open("notas.csv") as f:
    for linha in f:
        partes = linha.strip().split(",")
        print(partes[0] + ": " + str(int(partes[1]) + 1))
""", """
for l in open("notas.csv").read().split():
    n, _, v = l.partition(",")
    print(n, -~int(v), sep=": ")
"""],
    "162": ["""
import json
nome = input()
notas = []
for t in input().split():
    notas.append(int(t))
dados = {"nome": nome, "notas": notas}
with open("d.json", "w") as f:
    json.dump(dados, f)
with open("d.json") as f:
    lido = json.load(f)
print(lido["nome"])
print(sum(lido["notas"]))
""", """
import json
from pathlib import Path
f = Path("d.json")
f.write_text(json.dumps(dict(nome=input(), notas=[*map(int, input().split())])))
nome, notas = json.loads(f.read_bytes()).values()
print(nome, sum(notas), sep="\\n")
"""],
    "163": ["""
with open("entrada.txt") as e:
    with open("saida.txt", "w") as s:
        for linha in e:
            linha = linha.strip()
            if linha != "":
                s.write(linha.upper() + "\\n")
with open("saida.txt") as f:
    for linha in f:
        print(linha, end="")
""", """
linhas = [l for l in open("entrada.txt").read().upper().split("\\n") if l]
with open("saida.txt", "w+") as f:
    print(*linhas, sep="\\n", file=f)
    f.seek(0)
    print(f.read(), end="")
"""],
    "164": ["""
vezes = {}
with open("texto.txt") as f:
    for p in f.read().lower().split():
        if p in vezes:
            vezes[p] += 1
        else:
            vezes[p] = 1
pares = []
for p in vezes:
    pares.append((-vezes[p], p))
pares.sort()
for n, p in pares:
    print(p, -n)
""", """
t = open("texto.txt").read().casefold().split()
for p in sorted(sorted(set(t)), key=t.count, reverse=True):
    print(f"{p} {t.count(p)}")
"""],
    "194": ["""
import random
n = int(input())
random.seed(n)
print(random.randint(1, 100))
print(random.randint(1, 100))
print(random.randint(1, 100))
""", """
import random
r = random.Random(int(input()))
print(*[r.randint(1, 100) for _ in "abc"], sep="\\n")
"""],
    "203": ["""
import sys
from pathlib import Path
base = Path("dados").resolve()
for linha in sys.stdin:
    nome = linha.strip()
    final = (base / nome).resolve()
    if final == base or base in final.parents:
        print("ok " + nome)
    else:
        print("recusado " + nome)
""", """
import sys
def dentro(nome):
    fundo = 0
    pilha = ["dados"]
    if nome.startswith("/"):
        return False
    for parte in nome.split("/"):
        if parte == "..":
            if not pilha:
                return False
            pilha.pop()
        elif parte not in ("", "."):
            pilha.append(parte)
    return pilha[:1] == ["dados"]
for nome in sys.stdin.read().splitlines():
    print("ok" if dentro(nome) else "recusado", nome)
""", """
import os.path
import sys
b = os.path.abspath("dados")
for l in sys.stdin:
    n = l.rstrip("\\n")
    f = os.path.normpath(os.path.join(b, n))
    print("ok" if os.path.commonpath([b, f]) == b else "recusado", n)
"""],
    "099": ["""
nome = input()
if nome[0] == ".":
    print("oculto")
elif nome[-2:] == ".c":
    print("fonte")
elif nome[-2:] == ".h":
    print("cabecalho")
else:
    print("outro")
""", """
n = input()
print("oculto" if n[:1] == "." else
      {"c": "fonte", "h": "cabecalho"}.get(n.rpartition(".")[2] if "." in n else "",
                                           "outro"))
"""],
    "016": ["""
a, b, c = float(input()), float(input()), float(input())
soma = a + b
print(soma, soma == c, abs(soma - c) < 1e-9, sep="\\n")
""", """
import sys
a, b, c = map(float, sys.stdin.read().split())
if a + b == c:
    igual = True
else:
    igual = False
print(f"{a + b}\\n{igual}\\n{abs(c - (b + a)) < 0.000000001}")
""", """
def le():
    return float(input().strip())
a = le()
b = le()
c = le()
print(b + a)
print(not a + b != c)
print(-1e-9 < a + b - c < 1e-9)
"""],
    "018": ["""
n = int(input())
t = input()
print(bool(0))
print(bool(n))
print(bool(-1))
print(bool(""))
print(bool(t))
print(bool([]))
print(bool([n]))
print(bool(None))
""", """
import sys
n, t = sys.stdin.read().split("\\n")[:2]
n = int(n)
print(*map(bool, (0, n, -1, "", t, [], [n], None)), sep="\\n")
""", """
import sys
n = int(sys.stdin.readline())
t = sys.stdin.readline().rstrip("\\n")
for v in 0, n, -1, "", t, [], [n], None:
    if v:
        print("True")
    else:
        print("False")
sys.exit()
"""],
    "020": ["""
a = input().split()
b = input().split()
print(a == b, a is b, None == None, None is None, sep="\\n")
""", """
import sys
a, b = [linha.split() for linha in sys.stdin]
print(f"{a == b}\\n{a is b}")
print("True\\nTrue")
""", """
def le():
    palavras = []
    for p in input().split(" "):
        palavras.append(p)
    return palavras
a, b = le(), le()
print(not a != b)
print(id(a) == id(b))
print(None == None)
print(None is None)
"""],
    "036": ["""
base = [1, 2]
extra = []
for t in input().split():
    extra.append(int(t))
um = list(base)
um.append(extra)
print(um)
dois = list(base)
dois.extend(extra)
print(dois)
""", """
import sys
extra = list(map(int, sys.stdin.read().split()))
print([1, 2, extra], [1, 2, *extra], sep="\\n")
""", """
base = [1, 2]
extra = [int(t) for t in input().split(" ")]
um, dois = base.copy(), base.copy()
um += [extra]
dois += extra
print(f"{um}\\n{dois}")
"""],
    "037": ["""
n = int(input())
lista = [0, 1, 2, n]
print(lista)
print(lista.pop())
print(lista)
""", """
import sys
lista = [1, 2, int(sys.stdin.read())]
lista = [0] + lista
print(lista, lista[-1], lista[:-1], sep="\\n")
""", """
lista = [1, 2]
lista.append(int(input()))
lista[:0] = [0]
print(f"{lista}")
fim = lista.pop(len(lista) - 1)
print(str(fim))
print(f"{lista}")
"""],
    "042": ["""
n = int(input())
a = [1, 2]
a.append(n)
print(a)
b = []
for i in range(n):
    b.append(0)
print(b)
print(len(b) + 2)
""", """
import sys
n = int(sys.stdin.readline())
print([1, 2, n], [0 for _ in range(n)], n + 2, sep="\\n")
""", """
def zeros(n):
    return n * [0]
n = int(input().strip())
print(f"{[1, 2] + [n]}\\n{zeros(n)}\\n{len(zeros(n) + [1, 2])}")
raise SystemExit
"""],
    "043": ["""
m = [[1, 2, 3], [4, 5, 6]]
i = int(input())
j = int(input())
linha = m[i]
print(len(m))
print(len(linha))
print(linha[j])
""", """
import sys
m = [[1, 2, 3], [4, 5, 6]]
i, j = map(int, sys.stdin.read().split())
print(len(m), len(m[-1]), m[i][j], sep="\\n")
""", """
m = [[1, 2, 3], [4, 5, 6]]
onde = [int(input()) for _ in range(2)]
linhas = colunas = 0
for linha in m:
    linhas += 1
    colunas = max(colunas, len(linha))
print(f"{linhas}\\n{colunas}\\n{m[onde[0]][onde[1]]}")
"""],
    "044": ["""
n = int(input())
t = (n, 2, 3)
lista = []
for x in t:
    lista.append(x)
print(t[0])
print(len(t))
print(lista)
""", """
import sys
t = (int(sys.stdin.read()), 2, 3)
print(t[0], len(t), [*t], sep="\\n")
""", """
t = int(input()), 2, 3
primeiro, *resto = t
print(f"{primeiro}\\n{1 + len(resto)}\\n{[x for x in t]}")
"""],
    "053": ["""
n = int(input())
a = [1, 2]
b = a
b.append(n)
print(a)
print(a)
""", """
import sys
a = b = [1, 2]
b += [int(sys.stdin.readline())]
print(a, b, sep="\\n")
""", """
def main():
    a = [1, 2]
    b = a
    b.append(int(input().strip()))
    for lista in (a, b):
        print(f"{lista}")
main()
"""],
    "055": ["""
import copy
a = int(input())
b = int(input())
m = [[1, 2], [3, 4]]
s = m.copy()
s[0][0] = a
p = copy.deepcopy(m)
p[0][0] = b
print(m)
print(s)
print(p)
""", """
from copy import copy, deepcopy
import sys
m = [[1, 2], [3, 4]]
copias = copy(m), deepcopy(m)
for c, n in zip(copias, sys.stdin.read().split()):
    c[0][0] = int(n)
print(m, *copias, sep="\\n")
""", """
m = [[1, 2], [3, 4]]
s = list(m)
p = [linha[:] for linha in m]
s[0][0], p[0][0] = int(input()), int(input())
print(f"{m}\\n{s}\\n{p}")
"""],
    "109": ["""
p = input()
print("a", p, sep="\\t")
print("\\\\")
print('"' + p + '"')
""", """
import sys
p = sys.stdin.read().strip()
print(f"a\\t{p}\\n\\\\\\n\\"{p}\\"")
""", """
p = input()
print("a" + chr(9) + p, chr(92), chr(34) + p + chr(34), sep=chr(10))
"""],
    "110": ["""
p = input()
print("c:")
print(p)
print("c:\\\\n" + p)
""", """
import sys
p = sys.stdin.readline().strip()
print(f"c:\\n{p}")
print(fr"c:\\n{p}")
""", """
p = input()
print("c:\\n", p, sep="")
print("c:", "n" + p, sep=chr(92))
"""],
    "121": ["""
n = int(input())
boa = []
for i in range(2):
    boa.append([0] * 3)
boa[0][0] = n
print(boa)
ma = [[0] * 3] * 2
ma[0][0] = n
print(ma)
""", """
import sys
n = int(sys.stdin.read())
print([[n, 0, 0], [0, 0, 0]], [[n, 0, 0]] * 2, sep="\\n")
""", """
def muda(m, n):
    m[0][0] = n
    return m
n = int(input())
print(f"{muda([[0] * 3 for _ in range(2)], n)}\\n{muda([[0] * 3] * 2, n)}")
"""],
    "125": ["""
numeros = []
for t in input().split():
    numeros.append(int(t))
g = (x for x in numeros)
a = sum(g)
b = sum(g)
print(a)
print(b)
""", """
import sys
g = (int(t) for t in sys.stdin.read().split())
print(sum(g), sum(g), sep="\\n")
""", """
g = map(int, input().split())
total = 0
for x in g:
    total += x
print(f"{total}\\n{sum(g)}")
"""],
    "154": ["""
a = input()
b = input()
f = open("saida.txt", "w")
f.write(a + "\\n" + b)
f.close()
f = open("saida.txt")
print(f.read())
f.close()
""", """
import sys
with open("saida.txt", "w") as f:
    for linha in sys.stdin:
        f.write(linha)
with open("saida.txt") as f:
    for linha in f:
        print(linha.rstrip("\\n"))
""", """
with open("saida.txt", "w") as f:
    print(input(), input(), sep="\\n", file=f)
with open("saida.txt") as f:
    print(*f.readlines(), sep="", end="")
"""],
    "155": ["""
a = input()
b = input()
f = open("registo.txt", "w")
f.write(a)
f.close()
f = open("registo.txt", "a")
f.write("\\n" + b)
f.close()
print(open("registo.txt").read())
""", """
import sys
for modo, palavra in zip("wa", sys.stdin.read().split()):
    with open("registo.txt", modo) as f:
        print(palavra, file=f)
with open("registo.txt") as f:
    sys.stdout.writelines(f)
""", """
def junta(texto, modo):
    with open("registo.txt", modo) as f:
        f.write(f"{texto}\\n")
junta(input(), "w")
junta(input(), "a")
with open("registo.txt") as f:
    for linha in f.read().splitlines():
        print(linha)
"""],
    "161": ["""
f = open("saida.csv", "w")
f.write("nome,quadrado")
for t in input().split():
    f.write("\\n" + t + "," + str(int(t) ** 2))
f.write("\\n")
f.close()
print(open("saida.csv").read(), end="")
""", """
import sys
linhas = ["nome,quadrado"]
linhas += [f"{n},{n * n}" for n in map(int, sys.stdin.read().split())]
with open("saida.csv", "w") as f:
    f.write("\\n".join(linhas) + "\\n")
with open("saida.csv") as f:
    print(*map(str.strip, f), sep="\\n")
""", """
def quadrado(n):
    return n * n
with open("saida.csv", "w+") as f:
    print("nome", "quadrado", sep=",", file=f)
    for t in input().split():
        print(int(t), quadrado(int(t)), sep=",", file=f)
    f.seek(0)
    print(f.read(), end="")
"""],
    "198": ["""
import threading
n = int(input())
contador = 0
lock = threading.Lock()
def soma():
    global contador
    for i in range(n):
        lock.acquire()
        contador = contador + 1
        lock.release()
a = threading.Thread(target=soma)
b = threading.Thread(target=soma)
a.start()
b.start()
a.join()
b.join()
print(contador)
""", """
import sys
from threading import Lock, Thread
def soma(caixa, lock, n):
    while n:
        with lock:
            caixa["n"] += 1
        n -= 1
caixa, lock = {"n": 0}, Lock()
fios = [Thread(target=soma, args=(caixa, lock, int(sys.argv[1] if sys.argv[1:]
        else 0) or n)) for n in [int(sys.stdin.read())] * 2]
[f.start() for f in fios]
[f.join() for f in fios]
print(f"{caixa['n']}")
""", """
import threading
class Conta(threading.Thread):
    total = 0
    lock = threading.Lock()
    def __init__(self, n):
        super().__init__()
        self.n = n
    def run(self):
        for _ in range(self.n):
            with Conta.lock:
                Conta.total += 1
n = int(input())
fios = Conta(n), Conta(n)
for f in fios:
    f.start()
for f in fios:
    f.join()
print(Conta.total)
"""],
    "205": ["""
import os
texto = input()
f = os.open("segredo.txt", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
os.write(f, texto.encode())
os.close(f)
print(oct(os.stat("segredo.txt").st_mode & 0o777))
try:
    os.open("segredo.txt", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
except FileExistsError:
    print("ja existe")
""", """
import os
import sys
def abre(nome, modo):
    return os.open(nome, modo, 0o600)
with open("segredo.txt", "x", opener=abre) as f:
    f.write(sys.stdin.read())
print(f"0o{os.stat('segredo.txt').st_mode & 0o777:o}")
try:
    open("segredo.txt", "x", opener=abre)
except OSError:
    print("ja existe")
""", """
import os
import stat
def cria(texto):
    try:
        fd = os.open("segredo.txt", os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return "ja existe"
    with open(fd, "w") as f:
        print(texto, file=f)
        return oct(stat.S_IMODE(os.fstat(fd).st_mode))
texto = input()
print(cria(texto), cria(texto), sep="\\n")
"""],
    "210": ["""
import secrets
n = int(input())
a = secrets.token_hex(n)
b = secrets.token_hex(n)
print(len(a))
if a == b:
    print(False)
else:
    print(True)
bom = True
for c in a:
    if c not in "0123456789abcdef":
        bom = False
print(bom)
""", """
import secrets
import sys
n = int(sys.stdin.readline())
a, b = (secrets.token_bytes(n).hex() for _ in range(2))
print(len(a), not a == b, set(a) <= set("abcdef0123456789"), sep="\\n")
""", """
from secrets import token_hex
n = int(input())
dois = {token_hex(n), token_hex(n)}
a = dois.pop()
print(f"{len(a)}\\n{len(dois) == 1}\\n{a.strip('0123456789abcdef') == ''}")
"""],
    # The statement of these is the one of before: only a case or two more.
    "004": ["""
n = 0
try:
    while True:
        n = n + len(input().split())
except EOFError:
    print(n)
""", """
import sys
n = 0
for linha in sys.stdin:
    for p in linha.split():
        n += 1
print(f"{n}")
""", """
import sys
dentro = n = 0
for c in sys.stdin.read():
    if c.isspace():
        dentro = 0
    elif not dentro:
        dentro = 1
        n += 1
print(n)
"""],
    "006": ["""
import sys
if len(sys.argv) == 2:
    print(sys.argv[1])
else:
    sys.stderr.write("uso: prog <texto>\\n")
    sys.exit(1)
""", """
import sys
try:
    _, texto = sys.argv
except ValueError:
    sys.exit("uso: prog <texto>")
print(texto)
""", """
from sys import argv, stderr
def main(args):
    if len(args) != 1:
        print("uso: prog <texto>", file=stderr)
        return 1
    print(*args)
    return 0
raise SystemExit(main(argv[1:]))
"""],
    "028": ["""
n = int(input())
v = 1
for i in range(n):
    v = v * 2
print(v)
print(len(str(v)))
""", """
import sys
v = 1 << int(sys.stdin.read())
print(v, len(f"{v}"), sep="\\n")
""", """
v = pow(2, int(input()))
print(v)
casas = 0
while v:
    v //= 10
    casas += 1
print(casas)
"""],
    "033": ["""
p = input().split()
meio = []
for i in range(1, len(p) - 1):
    meio.append(p[i])
print(" ".join(meio))
""", """
import sys
print(*sys.stdin.readline().split()[1:-1])
""", """
p = input().split()
if len(p) <= 2:
    print("")
else:
    p.pop()
    p.pop(0)
    print(*p, sep=" ")
"""],
    "066": ["""
n = int(input())
while n >= 1:
    print(n)
    n = n - 1
""", """
import sys
print(*range(int(sys.stdin.read()), 0, -1), sep="\\n")
""", """
for i in reversed(range(1, int(input()) + 1)):
    print(f"{i}")
"""],
    "070": ["""
linha = input()
while linha != "fim":
    print(linha.upper())
    linha = input()
""", """
import sys
for linha in sys.stdin:
    if linha.strip() == "fim":
        sys.exit()
    print(linha.upper(), end="")
""", """
for linha in iter(input, "fim"):
    print(f"{linha.upper()}")
"""],
    "076": ["""
n = int(input())
i = 1
while i <= n:
    if i % 3 == 0 and i % 5 == 0:
        print("FizzBuzz")
    elif i % 5 == 0:
        print("Buzz")
    elif i % 3 == 0:
        print("Fizz")
    else:
        print(i)
    i += 1
""", """
import sys
print("\\n".join("Fizz" * (not i % 3) + "Buzz" * (not i % 5) or str(i)
                for i in range(1, int(sys.stdin.read()) + 1)))
""", """
def diz(i):
    texto = ""
    if i % 3 == 0:
        texto += "Fizz"
    if i % 5 == 0:
        texto += "Buzz"
    return texto or i
print(*map(diz, range(1, int(input()) + 1)), sep="\\n")
"""],
    "082": ["""
n = int(input())
for i in range(1, n + 1):
    for j in range(1, n + 1):
        print(str(i * j).rjust(4), end="")
    print()
""", """
import sys
n = range(1, int(sys.stdin.read()) + 1)
print("\\n".join("".join("%4d" % (i * j) for j in n) for i in n))
""", """
n = int(input())
for i in range(1, n + 1):
    linha = ""
    for v in range(i, i * n + 1, i):
        linha = linha + f"{v:>4}"
    print(linha)
"""],
    "093": ["""
t = input()
print(t.upper())
print(t.lower())
partes = []
for p in t.split():
    partes.append(p[0].upper() + p[1:].lower())
print(" ".join(partes))
print(t[0].upper() + t[1:].lower())
""", """
import sys
t = sys.stdin.read()
print(t.upper(), t.lower(), t.title(), t.capitalize(), sep="", end="")
""", """
t = input()
for f in str.upper, str.lower, str.title, str.capitalize:
    print(f"{f(t)}")
"""],
    "094": ["""
t = input()
print("[" + t.strip() + "]")
print("[" + t.lstrip() + "]")
print("[" + t.rstrip() + "]")
""", """
import sys
t = sys.stdin.read().rstrip("\\n")
print(*(f"[{x}]" for x in (t.strip(), t.lstrip(), t.rstrip())), sep="\\n")
""", """
def esquerda(t):
    while t[:1] == " ":
        t = t[1:]
    return t
t = input()
direita = esquerda(t[::-1])[::-1]
for x in esquerda(direita), esquerda(t), direita:
    print("[", x, "]", sep="")
"""],
    "114": ["""
n = input()
r = ""
for i in range(len(n)):
    if i < len(n) - 4:
        r = r + "*"
    else:
        r = r + n[i]
print(r)
""", """
import sys
n = sys.stdin.read().strip()
print(n[-4:].rjust(len(n), "*"))
""", """
n = input()
print("*" * (len(n) - 4), n[-4:], sep="")
"""],
    "168": ["""
linha = input()
try:
    n = int(linha)
    print("ok")
except ValueError:
    print("falhou")
finally:
    print("fim")
""", """
import sys
def tenta(t):
    try:
        int(t)
        return "ok"
    except ValueError:
        return "falhou"
print(tenta(sys.stdin.read()), "fim", sep="\\n")
""", """
r = "falhou"
try:
    int(input())
    r = "ok"
except Exception:
    pass
finally:
    print(f"{r}\\nfim")
"""],
    "174": ["""
nome = input()
try:
    f = open(nome)
    print(f.read(), end="")
    f.close()
except FileNotFoundError:
    print("sem ficheiro")
""", """
import sys
try:
    with open(sys.stdin.readline().strip()) as f:
        sys.stdout.writelines(f)
except OSError:
    print("sem ficheiro")
""", """
def conteudo(nome):
    try:
        with open(nome) as f:
            return f.read().splitlines()
    except FileNotFoundError:
        return ["sem ficheiro"]
for linha in conteudo(input()):
    print(linha)
"""],
    "201": ["""
import sys
t = input()
try:
    n = int(t)
except ValueError:
    n = 0
if n >= 1 and n <= 100:
    print(n + n)
else:
    print("tem de ser um inteiro de 1 a 100", file=sys.stderr)
    sys.exit(2)
""", """
import sys
try:
    n = int(sys.stdin.read())
    if n not in range(1, 101):
        raise ValueError(n)
except ValueError as e:
    sys.stderr.write(f"erro: {e}\\n")
    raise SystemExit(2)
print(f"{2 * n}")
""", """
import sys
def valida(t):
    t = t.strip()
    if not t.isdigit() or not 0 < int(t) < 101:
        print("nao", file=sys.stderr)
        sys.exit(2)
    return int(t)
print(valida(input()) * 2)
sys.exit(0)
"""],
}

#: A likely mistake: what the reference has, and what is there instead.
ERROS = {
    "046": ("int(input())", "input()"),
    "049": ("sorted(precos.items())", "precos.items()"),
    "050": ("sorted(precos.keys())", "list(precos.keys())"),
    "054": ("a[:]", "a"),
    "059": ("plana.extend(linha)", "plana.append(linha)"),
    "078": ("range(colunas)", "range(linhas)"),
    "106": ('"\\n" + input()', "input()"),
    "120": ("[x for linha in m for x in linha]", "[linha for linha in m]"),
    "132": ("list(coluna)", "coluna"),
    "134": ("{valor: chave", "{chave: valor"),
    "152": (".rstrip()", ""),
    "153": ("conteudo.split()", 'conteudo.split(" ")'),
    "156": ("Path(nome).exists()", 'nome == "dados.txt"'),
    "157": ("print(p.parent)", 'print("src")'),
    "158": (', end=""', ""),
    "160": ("int(nota) + 1", "nota"),
    "162": ('sum(lido["notas"])', 'lido["notas"]'),
    "163": ("if linha.strip():", "if linha:"),
    "164": ("(-p[1], p[0])", "-p[1]"),
    "194": ("int(input())", "input()"),
    "203": ("alvo.is_relative_to(base)", "str(alvo).startswith(str(base))"),
    "099": ('''if nome.startswith("."):
    print("oculto")
elif nome.endswith(".c"):
    print("fonte")
elif nome.endswith(".h"):
    print("cabecalho")
''', '''if nome.endswith(".c"):
    print("fonte")
elif nome.endswith(".h"):
    print("cabecalho")
elif nome.startswith("."):
    print("oculto")
'''),
    "016": ("abs(a + b - c)", "(a + b - c)"),
    "018": ('"", t, [], [n]', '"", t, [], []'),
    "020": ("print(a is b)", "print(a == b)"),
    "036": ("com_extend.extend(extra)", "com_extend.append(extra)"),
    "037": ("lista.pop()", "lista.pop(0)"),
    "042": ("print([0] * n)", "print([0 * n])"),
    "043": ("m[i][j]", "m[j][i]"),
    "044": ("print(list(t))", "print(t)"),
    "053": ("b = a", "b = a[:]"),
    "055": ("copy.deepcopy(m)", "m[:]"),
    "109": ('"a\\t"', '"a "'),
    "110": ('r"c:', '"c:'),
    "121": ("[[0] * 3 for _ in range(2)]", "[[0] * 3] * 2"),
    "125": ("(x for x in numeros)", "[x for x in numeros]"),
    "154": ('primeira + "\\n"', "primeira"),
    "155": ('"a"', '"w"'),
    "161": ("{n * n}", "{n * 2}"),
    "198": ("contador += 1", "contador = 1"),
    "205": ("ficheiro.write(segredo", 'ficheiro.write("chave"'),
    "210": ("print(len(a))", "print(n)"),
    "004": ("sys.stdin.read()", "sys.stdin.readline()"),
    "006": ("len(sys.argv) != 2", "len(sys.argv) < 2"),
    "028": ("2 ** n", "2 * n"),
    "033": ("[1:-1]", "[1:]"),
    "066": ("range(n, 0, -1)", "range(n, 1, -1)"),
    "070": ("    if linha == \"fim\":\n        break\n    print(linha.upper())",
            "    print(linha.upper())\n    if linha == \"fim\":\n        break"),
    "076": ("i % 15 == 0", "i % 15 == 1"),
    "082": (":4d", ":3d"),
    "093": ("linha.title()", "linha.capitalize()"),
    "094": ("linha.lstrip()", "linha.strip()"),
    "114": ("numero[-4:]", "numero[:4]"),
    "168": ("finally:\n    print(\"fim\")", ""),
    "174": (', end=""', ', end="."'),
    "201": ("<= 100", "< 100"),
}


def corrige(eid: str, resposta: str):
    return PyRunner(PACK[eid]).check(resposta)


@pytest.mark.parametrize("eid", CERTAS)
def test_a_referencia_passa_limpa(eid):
    r = corrige(eid, PACK[eid].solution)
    assert r.resolvido and not r.findings, r.findings


@pytest.mark.parametrize("eid, codigo", [
    pytest.param(eid, c, id=f"{eid}-{n}")
    for eid, certas in CERTAS.items() for n, c in enumerate(certas)])
def test_uma_certa_escrita_de_outra_forma_passa(eid, codigo):
    r = corrige(eid, codigo)
    assert r.resolvido, r.findings


@pytest.mark.parametrize("eid", CERTAS)
def test_a_saida_copiada_chumba(eid, tmp_path):
    """Of any of the cases, and not only of the first."""
    ex = PACK[eid]
    for n, caso in enumerate(ex.cases):
        pasta = tmp_path / str(n)
        pasta.mkdir()
        for nome, texto in {**ex.given, **caso.files}.items():
            (pasta / nome).write_text(texto)
        fixa = PyRunner(ex)._run(ex.solution, caso, pasta).stdout
        if fixa:
            assert not corrige(eid, f"print({fixa!r}, end='')").ok, caso.label()


@pytest.mark.parametrize("eid", ["016", "161", "174", "006", "136", "180"])
def test_a_tabela_do_que_se_ve_passava_e_chumba(eid):
    """One of each kind; `tools/saida_copiada_py.py` runs all of them."""
    ex = PACK[eid]
    agora = PyRunner(ex).check(saida_copiada_py.copia(ex))
    assert not agora.resolvido and not agora.not_student_fault
    um = replace(ex, cases=ex.cases[:1])
    assert PyRunner(um).check(saida_copiada_py.copia(um)).resolvido


def test_a_tabela_tem_todos_e_cada_excecao_diz_porque():
    linhas = saida_copiada.le(saida_copiada_py.TABELA)
    assert linhas.pop("exercise") == saida_copiada.CABECA.split("\t")
    assert set(linhas) == {f"python/{eid}" for eid in PACK}
    abertos = {eid[7:]: c[3] for eid, c in linhas.items() if c[2] == "passes"}
    assert abertos and all(abertos.values())
    assert not abertos.keys() & CERTAS.keys()


#: These had several cases already, but the same result came out of them, or of
#: the ones the statement shows. This is the one that closed each of them.
FECHA = {
    "004": "ola mundo\n", "006": ("bom dia",), "028": "64\n",
    "033": "um dois tres\n", "066": "6\n", "070": "um\nbom dia\nadeus\nfim\n",
    "076": "31\n", "082": "7\n", "093": "bom DIA ana\n",
    "094": "   bom dia \n", "114": "98765432\n", "168": "-7\n",
    "174": {"existe.txt": "outro conteudo\nem duas linhas\n"}, "201": "60\n",
}


def test_os_fechados_continuam_com_o_caso_que_os_fechou():
    """The copy only runs in a few here, and the table would still say no."""
    assert not [i for i, quer in FECHA.items() if quer not in [
        v for c in PACK[i].cases for v in (c.args, c.stdin, c.files)]]
    assert not [i for i in CERTAS.keys() - FECHA.keys() if all(
        saida_copiada_py._mostrado(c, PACK[i]) and not c.files
        for c in PACK[i].cases[1:])]


@pytest.mark.parametrize("eid", ERROS)
def test_um_erro_provavel_chumba(eid):
    certo, errado = ERROS[eid]
    assert PACK[eid].solution.count(certo) == 1
    assert not corrige(eid, PACK[eid].solution.replace(certo, errado)).ok


# -- what an explanation says that happens ---------------------------------

@pytest.mark.parametrize("troca, sai, citada", [
    (("inicio = !e_alfanumerico(str[i]);", "inicio = (str[i] == ' ');"),
     "42mots Quarante-deux", "Quarante-deux"),
    (("(c >= '0' && c <= '9')", "0"), "42Mots Quarante-Deux", "42Mots"),
])
def test_strcapitalize_falha_onde_a_explicacao_diz(troca, sai, citada, tmp_path):
    ex = next(e for e in load_c_pack() if e.id == "exame/013-ft_strcapitalize")
    errada = ex.solution.replace(*troca)
    assert errada != ex.solution
    (tmp_path / "main.c").write_text(ex.given["main.c"])
    (tmp_path / "r.c").write_text(errada)
    subprocess.run(["cc", "main.c", "r.c", "-o", "r"], cwd=tmp_path, check=True)
    saida = subprocess.run(["./r"], cwd=tmp_path, capture_output=True, text=True,
                           timeout=10).stdout
    assert f"? {sai}]" in saida
    for lang in ("pt", "en"):
        assert f"`{citada}`" in traducao.localiza(ex, lang).explanation


def test_a_linha_do_erro_do_make_e_a_que_a_explicacao_diz():
    from ft42.core.trilhos import TRILHOS

    ex = next(e for t in TRILHOS for e in t.carrega() if e.id == "make/197")
    linha = ex.solution.strip("\n").splitlines().index("\t./$(TESTE)") + 1
    for lang in ("pt", "en"):
        assert f"[Makefile:{linha}: test]" in traducao.localiza(ex, lang).explanation


@pytest.mark.parametrize("eid", [
    eid for eid, ex in PACK.items()
    if "read(), end=" in ex.solution or "read_text(), end=" in ex.solution])
def test_uma_linha_a_mais_no_fim_diz_se_antes_e_depois(eid):
    """`print(f.read())` is what everybody writes first."""
    ex = PACK[eid]
    r = corrige(eid, ex.solution.replace('(), end=""', "()"))
    assert "linha vazia a mais" in r.sorted_findings()[0].title
    assert "linhas em branco a mais" in " ".join(ex.statement.split())
    assert "extra blank lines" in " ".join(
        traducao.localiza(ex, "en").statement.split())
