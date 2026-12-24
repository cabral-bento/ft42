"""The exercises of the rank 03 exam, in Python: fair, and not fooled.

For each one: the reference three times, two right answers written in another
way (the second is unusual), and the wrong ones: `pass`, one that only knows the
examples of the statement, and at least two mistakes a student makes.
"""

from __future__ import annotations

import re

import pytest

from ft42.core import exames, ranks, traducao
from ft42.core.pyex import PyRunner

PACK = {e.id.split("-", 2)[2]: e for e in exames.load_exames_py()}

#: name: right answers written in another way; the last one is unusual.
CERTAS = {
    "maior_salto": ["""
def maior_salto(leituras: list[int]) -> int:
    return max([b - a for a, b in zip(leituras, leituras[1:])] + [0])
""", """
def maior_salto(leituras, melhor=0):
    if len(leituras) < 2:
        return melhor
    a, b, *_ = leituras
    return maior_salto(leituras[1:], max(melhor, b - a))
"""],
    "etiqueta": ["""
def etiqueta(nome: str, largura: int) -> str:
    if len(nome) <= largura:
        return nome
    fim = (largura - 1) // 2
    inicio = largura // 2
    return nome[:inicio] + "." + (nome[-fim:] if fim > 0 else "")
""", """
def etiqueta(nome, largura):
    letras = list(nome)
    if len(letras) > largura:
        while len(letras) >= largura:
            letras.pop(largura // 2)
        letras.insert(largura // 2, ".")
    return "".join(letras)
"""],
    "melhor_lugar": ["""
def melhor_lugar(fila: str, grupo: int) -> int:
    espacos = []
    i = 0
    while i < len(fila):
        if fila[i] == "#":
            i += 1
            continue
        j = i
        while j < len(fila) and fila[j] == ".":
            j += 1
        if j - i >= grupo:
            espacos.append((j - i, i))
        i = j
    if not espacos:
        return -1
    return min(espacos)[1]
""", """
def melhor_lugar(fila, grupo):
    cercada = "#" + fila + "#"
    for tamanho in range(grupo, len(fila) + 1):
        onde = cercada.find("#" + "." * tamanho + "#")
        if onde >= 0:
            return onde
    return -1
"""],
    "junta_compras": ["""
def junta_compras(linhas: list[str]) -> list[str]:
    final = []
    for linha in linhas:
        primeira, *resto = linha.split()
        try:
            n = int(primeira)
        except ValueError:
            n = 1
            resto = [primeira] + resto
        produto = " ".join(resto)
        for item in final:
            if item[1].lower() == produto.lower():
                item[0] += n
                break
        else:
            final.append([n, produto])
    return [str(n) + " " + produto for n, produto in final]
""", """
def junta_compras(linhas):
    todos = []
    for linha in linhas:
        p = linha.split()
        n = int(p.pop(0)) if p[0].isdecimal() else 1
        todos += [" ".join(p)] * n
    baixos = [t.casefold() for t in todos]
    return [f"{baixos.count(b)} {t}" for i, (t, b) in
            enumerate(zip(todos, baixos)) if baixos.index(b) == i]
"""],
    "deixa_cair": ["""
def deixa_cair(grelha: list[str]) -> list[str]:
    g = [list(linha) for linha in grelha]
    mudou = True
    while mudou:
        mudou = False
        for i in range(len(g) - 1):
            for c in range(len(g[i])):
                if g[i][c] == "o" and g[i + 1][c] == ".":
                    g[i][c], g[i + 1][c] = ".", "o"
                    mudou = True
    return ["".join(linha) for linha in g]
""", """
def deixa_cair(grelha):
    colunas = ["#".join("".join(sorted(parte)) for parte in
                        "".join(coluna).split("#"))
               for coluna in zip(*grelha)]
    return ["".join(linha) for linha in zip(*colunas)]
"""],
    "maior_folga": ["""
def maior_folga(marcacoes: list[str], abre: str, fecha: str) -> str:
    def m(h):
        a, b = h.split(":")
        return int(a) * 60 + int(b)

    def h(m):
        return f"{m // 60:02d}:{m % 60:02d}"

    pares = []
    for marcacao in marcacoes:
        a, b = marcacao.split("-")
        a, b = max(m(a), m(abre)), min(m(b), m(fecha))
        if a < b:
            pares.append((a, b))
    pares.sort()
    folgas = []
    livre = m(abre)
    for a, b in pares:
        folgas.append((livre, a))
        livre = max(livre, b)
    folgas.append((livre, m(fecha)))
    a, b = max(folgas, key=lambda f: f[1] - f[0])
    return f"{h(a)}-{h(b)}" if b > a else ""
""", """
def maior_folga(marcacoes, abre, fecha):
    horas = [f"{h:02}:{m:02}" for h in range(24) for m in range(60)]
    dia = ["." if abre <= h < fecha else "#" for h in horas] + ["#"]
    for marcacao in marcacoes:
        de, ate = map(horas.index, marcacao.split("-"))
        dia[de:ate] = "#" * (ate - de)
    series = "".join(dia).split("#")
    maior = max(series, key=len)
    if not maior:
        return ""
    de = "".join(dia).index(maior)
    return horas[de] + "-" + horas[de + len(maior)]
"""],
    "gritos": ["""
def gritos(frase: str) -> int:
    return len([p for p in frase.split(" ") if p == p.upper() and len(p) >= 2])
""", """
def gritos(frase):
    total = tamanho = 0
    grande = True
    for letra in frase + " ":
        if letra == " ":
            total += grande and tamanho > 1
            tamanho, grande = 0, True
        else:
            tamanho += 1
            grande = grande and letra != letra.lower()
    return int(total)
"""],
    "paginas_completas": ["""
def paginas_completas(caderneta: list[list[int]]) -> list[int]:
    return [i + 1 for i in range(len(caderneta)) if all(caderneta[i])]
""", """
def paginas_completas(caderneta):
    numeros = list(range(len(caderneta), 0, -1))
    return [n for n in map(lambda p: numeros.pop() * (min(p) > 0), caderneta)
            if n]
"""],
    "luzes": ["""
def luzes(quantas: int, toques: list[int]) -> list[int]:
    return [n for n in range(1, quantas + 1) if toques.count(n) % 2 == 1]
""", """
def luzes(quantas, toques):
    acesas = set()
    for n in toques:
        acesas ^= {n}
    return sorted(acesas & set(range(1, quantas + 1)))
"""],
    "dia_mais_chuvoso": ["""
def dia_mais_chuvoso(chuva: list[list[int]]) -> int:
    if chuva == []:
        return 0
    totais = [sum(dia) for dia in zip(*chuva)]
    return totais.index(max(totais)) + 1
""", """
def dia_mais_chuvoso(chuva):
    dias = range(len(chuva[0]) if chuva else 0)
    return -min(((-sum(t[d] for t in chuva), d) for d in dias),
                default=(0, -1))[1] * -1 + 1
"""],
    "sossego": ["""
def sossego(sala: list[str]) -> int:
    if not sala:
        return 0
    largura = len(sala[0]) + 2
    s = ["." * largura] + ["." + li + "." for li in sala] + ["." * largura]
    total = 0
    for i in range(1, len(s) - 1):
        for c in range(1, largura - 1):
            perto = s[i][c] + s[i - 1][c] + s[i + 1][c] + s[i][c - 1:c + 2]
            if "P" not in perto:
                total += 1
    return total
""", """
def sossego(sala):
    casas = {(i, c): x for i, li in enumerate(sala) for c, x in enumerate(li)}
    maus = {(i + a, c + b) for (i, c), x in casas.items() if x == "P"
            for a, b in ((0, 0), (0, 1), (1, 0), (0, -1), (-1, 0))}
    return len(set(casas) - maus)
"""],
    "rascunho": ["""
def rascunho(comandos: list[str]) -> str:
    texto = ""
    antes = []
    depois = []
    for c in comandos:
        if c == "desfaz":
            if antes:
                depois.append(texto)
                texto = antes.pop()
        elif c == "refaz":
            if depois:
                antes.append(texto)
                texto = depois.pop()
        else:
            antes.append(texto)
            depois.clear()
            texto = "" if c == "limpa" else texto + c[1:]
    return texto
""", """
def rascunho(comandos):
    passos, n = [], 0
    for c in comandos:
        if c == "desfaz":
            n -= n > 0
        elif c == "refaz":
            n += n < len(passos)
        else:
            passos[n:] = [c]
            n += 1
    feitos = passos[:n]
    while "limpa" in feitos:
        feitos = feitos[feitos.index("limpa") + 1:]
    return "".join(c[1:] for c in feitos)
"""],
    "carrossel": ["""
def carrossel(bilhetes: list[int], lugares: int) -> list[int]:
    fila = [[i, b] for i, b in enumerate(bilhetes)]
    final = {}
    volta = 1
    while len(fila) > 0:
        voltam = []
        for _ in range(min(lugares, len(fila))):
            i, b = fila.pop(0)
            if b == 1:
                final[i] = volta
            else:
                voltam.append([i, b - 1])
        fila += voltam
        volta += 1
    return [final[i] for i in range(len(bilhetes))]
""", """
def carrossel(bilhetes, lugares, volta=1, fila=None):
    if fila is None:
        fila = [(i, b) for i, b in enumerate(bilhetes)]
    if not fila:
        return [0] * len(bilhetes)
    andam = fila[:lugares]
    fica = fila[lugares:] + [(i, b - 1) for i, b in andam if b > 1]
    resto = carrossel(bilhetes, lugares, volta + 1, fica)
    for i, b in andam:
        if b == 1:
            resto[i] = volta
    return resto
"""],
    "robo": ["""
def robo(sala: list[str], ordens: str) -> tuple[int, int]:
    for i in range(len(sala)):
        for j in range(len(sala[i])):
            if sala[i][j] == ">":
                l, c = i, j
    virado = "direita"
    a_direita = {"direita": "baixo", "baixo": "esquerda",
                 "esquerda": "cima", "cima": "direita"}
    a_esquerda = {b: a for a, b in a_direita.items()}
    for o in ordens:
        if o == "D":
            virado = a_direita[virado]
        elif o == "E":
            virado = a_esquerda[virado]
        elif virado == "direita":
            if c + 1 < len(sala[0]) and sala[l][c + 1] != "#":
                c += 1
        elif virado == "esquerda":
            if c > 0 and sala[l][c - 1] != "#":
                c -= 1
        elif virado == "baixo":
            if l + 1 < len(sala) and sala[l + 1][c] != "#":
                l += 1
        elif l > 0 and sala[l - 1][c] != "#":
            l -= 1
    return (l, c)
""", """
def robo(sala, ordens):
    chao = {complex(c, i): x for i, li in enumerate(sala)
            for c, x in enumerate(li) if x != "#"}
    onde = [z for z in chao if chao[z] == ">"][0]
    passo = 1
    for o in ordens:
        passo *= {"D": 1j, "E": -1j, "F": 1}[o]
        if o == "F" and onde + passo in chao:
            onde += passo
    return int(onde.imag), int(onde.real)
"""],
    "preenche": ["""
def preenche(carta: str, dados: dict[str, str]) -> str:
    final = ""
    i = 0
    while i < len(carta):
        if carta[i] != "{":
            final += carta[i]
            i += 1
            continue
        fim = carta.index("}", i)
        partes = carta[i + 1:fim].split("|")
        if partes[0] in dados:
            final += dados[partes[0]]
        elif len(partes) == 2:
            final += partes[1]
        else:
            final += carta[i:fim + 1]
        i = fim + 1
    return final
""", """
def preenche(carta, dados):
    inicio, *bocados = carta.split("{")
    pares = [b.split("}") for b in bocados]
    return inicio + "".join(
        dados.get(dentro.split("|")[0],
                  dentro[dentro.find("|") + 1:] if "|" in dentro
                  else "{%s}" % dentro) + fora for dentro, fora in pares)
"""],
    "subordinados": ["""
def subordinados(chefes: dict[str, str]) -> dict[str, int]:
    def conta(quem):
        total = 0
        for pessoa, chefe in chefes.items():
            if chefe == quem:
                total += 1 + conta(pessoa)
        return total

    return {pessoa: conta(pessoa) for pessoa in chefes}
""", """
def subordinados(chefes):
    abaixo = {p: set() for p in chefes}
    for _ in chefes:
        for p, chefe in chefes.items():
            if chefe:
                abaixo[chefe] |= {p} | abaixo[p]
    return dict(sorted((p, len(a)) for p, a in abaixo.items()))
"""],
    "gasta_vale": ["""
def gasta_vale(precos: list[int], vale: int) -> int:
    if not precos:
        return 0
    sem = gasta_vale(precos[1:], vale)
    if precos[0] > vale:
        return sem
    return max(sem, precos[0] + gasta_vale(precos[1:], vale - precos[0]))
""", """
def gasta_vale(precos, vale):
    bits = 1
    for p in precos:
        bits |= bits << p
    return (bits & ((1 << (vale + 1)) - 1)).bit_length() - 1
"""],
    "onde_cabe": ["""
def onde_cabe(tabuleiro: list[str], peca: list[str]) -> int:
    formas = []
    for _ in range(4):
        if peca not in formas:
            formas.append(peca)
        nova = []
        for c in range(len(peca[0])):
            linha = ""
            for i in range(len(peca) - 1, -1, -1):
                linha += peca[i][c]
            nova.append(linha)
        peca = nova
    total = 0
    for forma in formas:
        for i in range(len(tabuleiro) - len(forma) + 1):
            for c in range(len(tabuleiro[0]) - len(forma[0]) + 1):
                cabe = True
                for a in range(len(forma)):
                    for b in range(len(forma[0])):
                        if forma[a][b] == "#" and tabuleiro[i + a][c + b] == "#":
                            cabe = False
                if cabe:
                    total += 1
    return total
""", """
def onde_cabe(tabuleiro, peca):
    livres = {complex(i, c) for i, li in enumerate(tabuleiro)
              for c, x in enumerate(li) if x == "."}
    casas = [complex(i, c) for i, li in enumerate(peca)
             for c, x in enumerate(li) if x == "#"]
    postas = set()
    for giro in (1, 1j, -1, -1j):
        for livre in livres:
            posta = frozenset(livre + (z - casas[0]) * giro for z in casas)
            if posta <= livres:
                postas.add(posta)
    return len(postas)
"""],
}

#: name: (what is wrong, a piece of the reference, what a student writes there,
#: and maybe another such pair) or (what is wrong, the whole answer).
ERRADAS = {
    "maior_salto": [
        ("counts the drops", "leituras[i] - leituras[i - 1]",
         "abs(leituras[i] - leituras[i - 1])"),
        ("starts at 0 and meets the last one", "range(1, ", "range("),
        ("largest minus smallest", """
def maior_salto(leituras: list[int]) -> int:
    return max(leituras) - min(leituras) if leituras else 0
"""),
        ("negative when it never rises", """
def maior_salto(leituras: list[int]) -> int:
    return max([b - a for a, b in zip(leituras, leituras[1:])], default=0)
"""),
        ("breaks with nothing", """
def maior_salto(leituras: list[int]) -> int:
    return max(0, max(b - a for a, b in zip(leituras, leituras[1:])))
"""),
    ],
    "etiqueta": [
        ("trims the name", "    if len(nome) <=",
         "    nome = nome.strip()\n    if len(nome) <="),
        ("minus zero", "nome[len(nome) - fim:]", "nome[-fim:]"),
        ("cuts the one that fits exactly", "<= largura", "< largura"),
        ("the end gets the extra one", "(largura - 1) // 2", "largura // 2"),
        ("the dot is not counted", "largura - 1 - fim", "largura - fim"),
    ],
    "melhor_lugar": [
        ("forgets the last gap", 'fila + "#"', "fila"),
        ("the rightmost wins a tie", "tamanho < menor", "tamanho <= menor"),
        ("the first where it fits", """
def melhor_lugar(fila: str, grupo: int) -> int:
    return fila.find("." * grupo)
"""),
        ("the largest gap", """
def melhor_lugar(fila: str, grupo: int) -> int:
    maior = max(fila.split("#"), key=len)
    return fila.find(maior) if len(maior) >= grupo else -1
"""),
    ],
    "junta_compras": [
        ("shows the name in lower case", "= nome\n", "= chave\n"),
        ("upper case makes another product", "nome.lower()", "nome"),
        ("in alphabetical order", "for chave in nomes]",
         "for chave in sorted(nomes)]"),
        ("splits at each space", "linha.split()", 'linha.split(" ")'),
        ("one digit only", "palavras[0].isdigit()",
         "len(palavras[0]) == 1 and palavras[0].isdigit()"),
        ("only the first word of the product", '" ".join(palavras)',
         "palavras[0]"),
    ],
    "deixa_cair": [
        ("goes through the shelves", "livre = i - 1", "pass"),
        ("one pass, from the top", """
def deixa_cair(grelha: list[str]) -> list[str]:
    g = [list(linha) for linha in grelha]
    for i in range(len(g) - 1):
        for c in range(len(g[i])):
            if g[i][c] == "o" and g[i + 1][c] == ".":
                g[i][c], g[i + 1][c] = ".", "o"
    return ["".join(linha) for linha in g]
"""),
        ("falls one place only", """
def deixa_cair(grelha: list[str]) -> list[str]:
    g = [list(linha) for linha in grelha]
    for i in range(len(g) - 2, -1, -1):
        for c in range(len(g[i])):
            if g[i][c] == "o" and g[i + 1][c] == ".":
                g[i][c], g[i + 1][c] = ".", "o"
    return ["".join(linha) for linha in g]
"""),
        ("breaks with no rows", "len(grelha[0]) if grelha else 0",
         "len(grelha[0])"),
    ],
    "maior_folga": [
        ("forgets to sort", "sorted(marcacoes)", "marcacoes"),
        ("a short one inside a long one", "max(ocupado_ate, fim)", "fim"),
        ("the last tie wins", "tamanho > maior", "tamanho >= max(maior, 1)"),
        ("forgets the time after the last one", ' + [f"{fecha}-{fecha}"]', ""),
        ("goes past closing time", "min(inicio, fecha)", "inicio"),
        ("hours as decimal numbers", "int(hora[:2]) * 60 + int(hora[3:])",
         'float(hora.replace(":", "."))'),
    ],
    "gritos": [
        ("one letter counts", "len(palavra) > 1 and ", ""),
        ("a capital at the start is enough", "palavra.isupper()",
         "palavra[0].isupper()"),
        ("a repeated one counts once", "frase.split()", "set(frase.split())"),
        ("accents are not letters", "palavra.isupper()",
         "all('A' <= c <= 'Z' for c in palavra)"),
        ("spaces make words", "len(palavra) > 1 and palavra.isupper()",
         "palavra.isupper() or not palavra"),
        ("counts letters", "total += 1", "total += len(palavra)"),
    ],
    "paginas_completas": [
        ("counts from 0", "enumerate(caderneta, 1)", "enumerate(caderneta)"),
        ("a repeated sticker spoils the page", "0 not in pagina",
         "all(n == 1 for n in pagina)"),
        ("one sticker is enough", "0 not in pagina", "sum(pagina)"),
        ("the number of the first equal page", "append(numero)",
         "append(caderneta.index(pagina) + 1)"),
        ("only looks at the first place", "0 not in pagina", "pagina[0]"),
    ],
    "luzes": [
        ("a touch only turns on", "not acesa[numero]", "True"),
        ("a negative one changes another", "1 <= numero <= quantas",
         "numero <= quantas"),
        ("breaks above the last", "1 <= numero <= quantas", "1 <= numero"),
        ("forgets the last light", "range(1, quantas + 1)",
         "range(1, quantas)"),
        ("light 0 exists", """
def luzes(quantas: int, toques: list[int]) -> list[int]:
    return [n for n in range(quantas + 1) if toques.count(n) % 2]
"""),
        ("in the order of the touches", """
def luzes(quantas: int, toques: list[int]) -> list[int]:
    acesas = []
    for n in toques:
        if n in acesas:
            acesas.remove(n)
        elif 1 <= n <= quantas:
            acesas.append(n)
    return acesas
"""),
    ],
    "dia_mais_chuvoso": [
        ("the last tie wins", "total > maior", "total >= maior"),
        ("counts from 0", "melhor = dia + 1", "melhor = dia"),
        ("it never rained", "maior = -1", "maior = 0", "melhor = 1",
         "melhor = 0"),
        ("breaks with no towns", "    if not chuva:\n        return 0\n", ""),
        ("the largest value, not the total", "total += terra[dia]",
         "total = max(total, terra[dia])"),
        ("the rainiest town", """
def dia_mais_chuvoso(chuva: list[list[int]]) -> int:
    totais = [sum(terra) for terra in chuva]
    return totais.index(max(totais)) + 1 if totais else 0
"""),
    ],
    "sossego": [
        ("minus one is the last row", "0 <= i < len(sala)", "i < len(sala)"),
        ("minus one is the last column", "0 <= c < len(sala[i])",
         "c < len(sala[i])"),
        ("breaks at the edge", "0 <= i < len(sala)", "0 <= i"),
        ("the diagonals count", "ocupado(i, c - 1), ocupado(i, c + 1)]",
         "ocupado(i, c - 1), ocupado(i, c + 1),\n"
         "                       ocupado(i - 1, c - 1), ocupado(i + 1, c + 1),"
         "\n                       ocupado(i - 1, c + 1), "
         "ocupado(i + 1, c - 1)]"),
        ("a taken one can be quiet", 'lugar == "." and ', ""),
        ("only left and right", "ocupado(i - 1, c), ocupado(i + 1, c),", ""),
    ],
    "rascunho": [
        ("a new step keeps the undone ones",
         "textos = textos[:agora + 1] + [novo]", "textos.insert(agora + 1, novo)"),
        ("undoes before the start", "max(agora - 1, 0)", "agora - 1"),
        ("redoes after the end", "min(agora + 1, len(textos) - 1)",
         "agora + 1"),
        ("a clear with no text is no step",
         'novo = "" if comando == "limpa" else textos[agora] + comando[1:]',
         'novo = "" if comando == "limpa" else textos[agora] + comando[1:]\n'
         "            if novo == textos[agora]:\n                continue"),
        ("a written `limpa` erases", 'comando == "limpa"',
         'comando.endswith("limpa")'),
        ("the spaces are cut", "comando[1:]", "comando[1:].strip()"),
        ("looks inside the text written", 'comando == "desfaz"',
         '"desfaz" in comando'),
        ("a clear cannot be undone", "textos = textos[:agora + 1] + [novo]",
         "textos = textos[:agora + 1] + [novo]\n"
         '            if comando == "limpa":\n'
         '                textos = [""] * len(textos)'),
    ],
    "carrossel": [
        ("twice on the same ride", """
def carrossel(bilhetes: list[int], lugares: int) -> list[int]:
    restam = list(bilhetes)
    ultima = [0] * len(bilhetes)
    fila = list(range(len(bilhetes)))
    volta = 0
    while fila:
        volta += 1
        for _ in range(lugares):
            if fila:
                p = fila.pop(0)
                restam[p] -= 1
                if restam[p]:
                    fila.append(p)
                else:
                    ultima[p] = volta
    return ultima
"""),
        ("stays seated until the end", "fila.append(pessoa)",
         "fila.insert(0, pessoa)"),
        ("counts from 0", "volta = 0", "volta = -1"),
        ("they come back in reverse", "for pessoa in sentados",
         "for pessoa in sentados[::-1]"),
        ("everybody rides every time", "fila[:lugares]", "fila[:]",
         "fila[lugares:]", "[]"),
        ("in the order they leave", "ultima[pessoa] = volta",
         "ultima.append(volta)", "[0] * len(bilhetes)", "[]"),
    ],
    "robo": [
        ("left for right", "(virado + 1)", "(virado - 1 + 0)",
         "(virado - 1) %", "(virado + 1) %"),
        ("minus one is the last row", "0 <= i < len(sala)", "i < len(sala)"),
        ("minus one is the last column", "0 <= c < len(sala[0])",
         "c < len(sala[0])"),
        ("goes through the furniture", 'sala[i][c] != "#"', "True"),
        ("stops at the first bump", "linha, coluna = i, c\n",
         "linha, coluna = i, c\n            else:\n                break\n"),
        ("column first", "return linha, coluna", "return coluna, linha"),
        ("a list and not a tuple", "return linha, coluna",
         "return [linha, coluna]"),
        ("the start is not free", 'sala[i][c] != "#"', 'sala[i][c] == "."'),
        ("turning also moves", "        else:\n            i =",
         "        if True:\n            i ="),
    ],
    "preenche": [
        ("replaces in the whole letter", """
def preenche(carta: str, dados: dict[str, str]) -> str:
    for nome in dados:
        while "{" + nome + "|" in carta:
            i = carta.index("{" + nome + "|")
            carta = carta[:i] + dados[nome] + carta[carta.index("}", i) + 1:]
        carta = carta.replace("{" + nome + "}", dados[nome])
    while "|" in carta:
        i = carta.index("|")
        carta = (carta[:carta.rindex("{", 0, i)]
                 + carta[i + 1:carta.index("}", i)]
                 + carta[carta.index("}", i) + 1:])
    return carta
"""),
        ("an empty value is missing", "if nome in dados",
         "if dados.get(nome)"),
        ("an empty text is no text", "elif barra", "elif texto"),
        ("the unknown one goes away", '"{" + nome + "}"', '""'),
        ("the unknown one loses the braces", '"{" + nome + "}"', "nome"),
        ("trims the text", "valor = texto", "valor = texto.strip()"),
        ("trims the name", "if nome in dados",
         "nome = nome.strip()\n        if nome in dados"),
        ("ignores case", "if nome in dados",
         "nome = nome.lower()\n        if nome in dados"),
        ("only the first gap", "while", "if"),
    ],
    "subordinados": [
        ("only the direct ones", "chefe = chefes[chefe]", 'chefe = ""'),
        ("leaves out who manages nobody", "return total",
         "return {p: n for p, n in total.items() if n}"),
        ("trusts the order", """
def subordinados(chefes: dict[str, str]) -> dict[str, int]:
    total = {p: 0 for p in chefes}
    for p, chefe in reversed(chefes.items()):
        if chefe:
            total[chefe] += 1 + total[p]
    return total
"""),
        ("trusts the other order", """
def subordinados(chefes: dict[str, str]) -> dict[str, int]:
    total = {p: 0 for p in chefes}
    for p, chefe in chefes.items():
        if chefe:
            total[chefe] += 1 + total[p]
    return total
"""),
        ("counts the person too", "pessoa: 0", "pessoa: 1"),
        ("no boss is a person", "total = {pessoa: 0 for pessoa in chefes}",
         'total = {pessoa: 0 for pessoa in chefes}\n    total[""] = 0'),
        ("only two levels", "while chefe:\n            total[chefe] += 1\n",
         "for _ in range(2):\n            if not chefe:\n                break\n"
         "            total[chefe] += 1\n"),
    ],
    "gasta_vale": [
        ("the most expensive first", """
def gasta_vale(precos: list[int], vale: int) -> int:
    gasto = 0
    for p in sorted(precos, reverse=True):
        if gasto + p <= vale:
            gasto += p
    return gasto
"""),
        ("the cheapest first", """
def gasta_vale(precos: list[int], vale: int) -> int:
    gasto = 0
    for p in sorted(precos):
        if gasto + p <= vale:
            gasto += p
    return gasto
"""),
        ("the same item twice", """
def gasta_vale(precos: list[int], vale: int) -> int:
    pode = [True] + [False] * vale
    for soma in range(1, vale + 1):
        pode[soma] = any(p <= soma and pode[soma - p] for p in precos)
    return max(s for s in range(vale + 1) if pode[s])
"""),
        ("equal prices are one item", "in precos:", "in set(precos):"),
        ("never spends it all", "<= vale", "< vale"),
        ("the most expensive first, from each one", """
def gasta_vale(precos: list[int], vale: int) -> int:
    precos = sorted(precos, reverse=True)
    melhor = 0
    for i in range(len(precos)):
        gasto = 0
        for p in precos[i:]:
            if gasto + p <= vale:
                gasto += p
        melhor = max(melhor, gasto)
    return melhor
"""),
        ("two items at most", """
def gasta_vale(precos: list[int], vale: int) -> int:
    precos = precos + [0, 0]
    somas = [a + b for i, a in enumerate(precos) for b in precos[i + 1:]]
    return max(s for s in somas if s <= vale)
"""),
        ("only neighbours in the list", """
def gasta_vale(precos: list[int], vale: int) -> int:
    n = len(precos)
    return max([0] + [sum(precos[i:j]) for i in range(n)
                      for j in range(i + 1, n + 1)
                      if sum(precos[i:j]) <= vale])
"""),
    ],
    "onde_cabe": [
        ("does not rotate", "range(4)", "range(1)"),
        ("half the rotations", "range(4)", "range(2)"),
        ("counts the same places twice",
         "maneiras.add(tuple(sorted(lugares)))",
         "maneiras.add((len(maneiras), 0))"),
        ("mirrors instead of rotating", "zip(*peca[::-1])", "zip(*peca)"),
        ("the holes need a free place", 'if letra == "#"', "if letra"),
        ("misses the last corner",
         "len(tabuleiro[0]) - len(peca[0]) + 1", "len(tabuleiro[0]) - len(peca[0])"),
        ("does not look at the board", 'tabuleiro[a][b] == "."', "True"),
        ("mirrors too", """
def onde_cabe(tabuleiro: list[str], peca: list[str]) -> int:
    maneiras = set()
    for n in range(8):
        for i in range(len(tabuleiro) - len(peca) + 1):
            for c in range(len(tabuleiro[0]) - len(peca[0]) + 1):
                sitio = [(i + k, c + m) for k, linha in enumerate(peca)
                         for m, x in enumerate(linha) if x == "#"]
                if all(tabuleiro[a][b] == "." for a, b in sitio):
                    maneiras.add(tuple(sorted(sitio)))
        peca = ["".join(x) for x in zip(*peca[::-1])]
        if n == 3:
            peca = peca[::-1]
    return len(maneiras)
"""),
    ],
}


def corrige(nome: str, resposta: str):
    return PyRunner(PACK[nome]).check(resposta)


def exemplos(nome: str) -> list[tuple[str, str]]:
    """The `>>>` of the statement: the call, and what it says comes back."""
    linhas = [linha.strip() for linha in PACK[nome].statement.splitlines()]
    return [(linha[4:], linhas[i + 1]) for i, linha in enumerate(linhas)
            if linha.startswith(">>> ")]


def so_os_exemplos(nome: str) -> str:
    casos = "".join(
        f"    if args == ({chamada[len(nome) + 1:-1]},):\n"
        f"        return {valor}\n"
        for chamada, valor in exemplos(nome))
    return f"def {nome}(*args):\n{casos}    return {exemplos(nome)[-1][1]}\n"


CERTOS = [pytest.param(nome, codigo, id=f"{nome}-{n}")
          for nome, codigos in CERTAS.items()
          for n, codigo in enumerate(codigos)]
ERRADOS = [pytest.param(nome, *erro[1:], id=f"{nome}-{erro[0]}")
           for nome, erros in ERRADAS.items() for erro in erros]


def test_the_tables_have_every_exercise():
    assert set(PACK) == set(CERTAS) == set(ERRADAS)


@pytest.mark.parametrize("nome", PACK)
def test_the_reference_passes_three_times(nome):
    for _ in range(3):
        r = corrige(nome, PACK[nome].solution)
        assert r.resolvido and not r.findings, r.findings


@pytest.mark.parametrize("nome, codigo", CERTOS)
def test_right_written_in_another_way_passes(nome, codigo):
    r = corrige(nome, codigo)
    assert r.resolvido and not r.findings, r.findings


@pytest.mark.parametrize("nome, troca", [
    pytest.param(p.values[0], p.values[1:], id=p.id) for p in ERRADOS])
def test_a_mistake_of_a_student_fails(nome, troca):
    resposta = troca[0]
    if len(troca) > 1:
        resposta = PACK[nome].solution
        for certo, errado in zip(troca[::2], troca[1::2]):
            assert resposta.count(certo) == 1, certo
            resposta = resposta.replace(certo, errado)
    r = corrige(nome, resposta)
    assert not r.ok, r.findings


@pytest.mark.parametrize("nome", PACK)
def test_pass_and_only_the_examples_fail(nome):
    assert not corrige(nome, "pass").ok
    assinatura = PACK[nome].signature
    assert not corrige(nome, f"{assinatura}\n    pass\n").ok
    r = corrige(nome, so_os_exemplos(nome))
    assert not r.ok and "devolveu" in r.findings[0].title, r.findings


@pytest.mark.parametrize("nome", PACK)
def test_the_statement_says_what_the_grader_asks(nome):
    """The examples are true, are graded, and are the same in both languages."""
    ex = PACK[nome]
    en = traducao.localiza(ex, "en")
    assert en is not ex and en.statement != ex.statement
    assert "Sem imports." in " ".join(ex.statement.split())
    assert "No imports." in " ".join(en.statement.split())
    for e in (ex, en):
        assert f"\n    {ex.signature}\n" in e.statement
        assert len(e.hints) == 3 and e.explanation
        #: A screen of 80x24, with a line for the prompt of the pager.
        assert len(e.statement.strip().splitlines()) <= 23
        assert max(map(len, e.statement.splitlines())) <= 79
    ditos = re.findall(r"^    .*$", ex.statement, re.M)
    assert ditos == re.findall(r"^    .*$", en.statement, re.M)
    espaco: dict = {}
    exec(ex.solution, espaco)
    chamadas = [c.call for c in ex.cases]
    assert 2 <= len(exemplos(nome)) <= 4
    for chamada, valor in exemplos(nome):
        assert repr(eval(chamada, espaco)) == valor
        assert chamada in chamadas
    assert ex.title == nome and ex.allowed_imports == ()
    assert sum(bool(c.each) for c in ex.cases) >= 1


def test_the_rank_is_open_and_the_ids_are_in_its_order():
    ids = [e.id for e in PACK.values()]
    niveis = [int(i[len("exame-py/03")]) for i in ids]
    assert niveis == sorted(niveis)
    assert all(niveis.count(n) >= 3 for n in range(1, 7))
    assert "03" in ranks.com_exame(ids)
