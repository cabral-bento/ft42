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
}

#: name: (what is wrong, a piece of the reference, what a student writes there)
#: or (what is wrong, the whole answer).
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
    if len(troca) == 2:
        assert PACK[nome].solution.count(troca[0]) == 1
        resposta = PACK[nome].solution.replace(*troca)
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


def test_the_rank_is_open_only_when_every_level_has_enough():
    """Six are not enough: with one per level, the rank stays closed."""
    ids = [e.id for e in PACK.values()]
    cheios = all(sum(i.startswith(f"exame-py/03{n}") for i in ids) >= 3
                 for n in range(1, 7))
    assert ("03" in ranks.com_exame(ids)) is cheios
