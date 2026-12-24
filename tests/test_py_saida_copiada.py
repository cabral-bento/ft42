"""Python exercises whose expected output used to be always the same.

With a single case, a `print` of that output passed. Each one now has cases with
different answers: from the input, or from another file. For each: right answers
written in another way pass, the first like a student who only got to that
lesson, the last unusual; the copied output and a likely mistake do not.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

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
        assert fixa
        assert not corrige(eid, f"print({fixa!r}, end='')").ok, caso.label()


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
