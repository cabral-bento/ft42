"""The four Python exercises of `13-consolidar.toml`.

For each one: a right answer written in an unusual way passes; the typical
mistakes, the empty file, the copied output and the answer to another exercise
fail, and fail because of what they print.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.pyex import PyRunner, load_py_pack  # noqa: E402
from ft42.core.verdict import Severity  # noqa: E402

IDS = ("python/213", "python/214", "python/215", "python/216")
PACK = {e.id: e for e in load_py_pack()}

CERTAS = {
    #: The days become a text of 1s and 0s, and the streaks are its pieces.
    "python/213": """
import sys
dias = sys.stdin.read().split()[:-1]
marcas = "".join("1" if int(d) > 19 else "0" for d in dias)
serie = max(marcas.split("0"), key=len)
print("dias:", len(serie))
if serie:
    print("desde:", marcas.index(serie) + 1)
""",
    #: Running totals instead of a slice for each house.
    "python/214": """
from itertools import accumulate
b = list(map(int, input().split()))
k = int(input())
n = len(b)
ate = [0, *accumulate(b)]
print(" ".join(str(ate[min(n, i + k + 1)] - ate[max(0, i - k)])
               for i in range(n)))
""",
    #: Read backwards: the first time a book shows up is the one that counts.
    "python/215": """
import sys
vistos, pares = set(), []
for linha in reversed(sys.stdin.read().split()):
    livro, _, estante = linha.partition(":")
    if livro not in vistos:
        vistos.add(livro)
        pares.append((estante, livro))
anterior = None
for estante, livro in sorted(pares):
    if estante == anterior:
        print(",", livro, end="")
    else:
        print("" if anterior is None else "\\n", estante, ": ", livro,
              sep="", end="")
    anterior = estante
if pares:
    print()
""",
    #: No list of parts: the text is eaten from both ends.
    "python/216": """
import re
nome = " ".join(input().split()).title()
meio = re.sub(r"(?<= )(Da|Das|De|Do|Dos|E) (?=.)", "", nome)
print(re.sub(r"(?<= )(\\w)\\w*(?= )", r"\\1.", meio))
""",
}


def _troca(eid: str, *pares: tuple[str, str]) -> str:
    """The reference with one mistake put in."""
    codigo = PACK[eid].solution
    for velho, novo in pares:
        assert codigo.count(velho) == 1, (eid, velho)
        codigo = codigo.replace(velho, novo)
    return codigo


ERRADAS = {
    "python/213": {
        "20 does not count": _troca("python/213", (">= MINIMO", "> MINIMO")),
        "the last of the tied": _troca(
            "python/213", ("if seguidos > melhor", "if seguidos >= melhor")),
        "never starts over": _troca(
            "python/213", ("            seguidos = 0", "            pass")),
        "only closes on a bad day": """
dia = seguidos = melhor = desde = 0
while (linha := input()) != "fim":
    dia += 1
    if int(linha) >= 20:
        seguidos += 1
    else:
        if seguidos > melhor:
            melhor, desde = seguidos, dia - seguidos
        seguidos = 0
print("dias:", melhor)
if melhor:
    print("desde:", desde)
""",
        "always prints the start": _troca(
            "python/213", ("if melhor > 0", "if True")),
    },
    "python/214": {
        "negative start": _troca(
            "python/214", ("max(0, i - alcance)", "i - alcance")),
        "reach not inclusive": _troca(
            "python/214", ("i + alcance + 1", "i + alcance")),
        "writes over the list": _troca(
            "python/214",
            ("totais = []", "totais = barulhos"),
            ("totais.append(sum(barulhos[inicio:i + alcance + 1]))",
             "totais[i] = sum(barulhos[inicio:i + alcance + 1])")),
        "the street is a circle": """
b = [int(n) for n in input().split()]
k = int(input())
print(*[sum(b[j % len(b)] for j in range(i - k, i + k + 1))
        for i in range(len(b))])
""",
        "only the next-door ones": _troca(
            "python/214", ("alcance = int(input())",
                           "alcance = min(1, int(input()))")),
    },
    "python/215": {
        "stays on every shelf": """
import sys
estantes = {}
for linha in sys.stdin:
    livro, estante = linha.strip().split(":")
    estantes.setdefault(estante, set()).add(livro)
for estante in sorted(estantes):
    print(f"{estante}: {', '.join(sorted(estantes[estante]))}")
""",
        "shows the empty shelves": """
import sys
estantes = {}
for linha in sys.stdin:
    livro, estante = linha.strip().split(":")
    for livros in estantes.values():
        livros.discard(livro)
    estantes.setdefault(estante, set()).add(livro)
for estante in sorted(estantes):
    print(f"{estante}: {', '.join(sorted(estantes[estante]))}")
""",
        "the first shelf wins": _troca(
            "python/215", ("onde[livro] = estante",
                           "onde.setdefault(livro, estante)")),
        "books in input order": _troca(
            "python/215", ("sorted(estantes[estante])", "estantes[estante]")),
        "shelves in input order": _troca(
            "python/215", ("in sorted(estantes)", "in estantes")),
    },
    "python/216": {
        "one word comes out twice": _troca(
            "python/216", ("len(palavras) < 2", "len(palavras) < 1")),
        "uppercase links stay": _troca(
            "python/216", ("palavra.lower() not in", "palavra not in")),
        "links go at the ends too": _troca(
            "python/216",
            ("encurta(input().split())",
             "encurta([p for p in input().split() "
             "if p.lower() not in LIGACOES])")),
        "anything that starts with d or e": _troca(
            "python/216", ("palavra.lower() not in LIGACOES",
                           "palavra[0].lower() not in 'de'")),
        "some of the links are missing": _troca(
            "python/216", ('"das", "de", "do", ', "")),
        "a link is any short word": _troca(
            "python/216", ("palavra.lower() not in LIGACOES",
                           "len(palavra) > 3")),
        "the case is left alone": _troca(
            "python/216", ("palavras[-1].capitalize()", "palavras[-1]")),
    },
}


def _corrige(eid: str, codigo: str):
    return PyRunner(PACK[eid]).check(codigo)


def _chumba_pela_saida(eid: str, codigo: str) -> None:
    r = _corrige(eid, codigo)
    assert not r.ok, f"{eid}: a wrong answer passes"
    assert [a.severity for a in r.findings] == [Severity.FAIL]
    assert r.findings[0].title.startswith(
        ("Saída diferente", "Different output")), r.findings[0].title


@pytest.mark.parametrize("eid", IDS)
def test_a_certa_invulgar_passa(eid):
    r = _corrige(eid, CERTAS[eid])
    assert r.ok, [(a.title, a.evidence) for a in r.findings]


@pytest.mark.parametrize(
    "eid, erro", [(eid, erro) for eid in IDS for erro in ERRADAS[eid]])
def test_a_errada_chumba(eid, erro):
    _chumba_pela_saida(eid, ERRADAS[eid][erro])


@pytest.mark.parametrize("eid", IDS)
def test_a_vazia_chumba(eid):
    assert not _corrige(eid, "").ok
    _chumba_pela_saida(eid, "pass\n")


#: What the statement shows after the arrow.
EXEMPLO = {
    "python/213": "dias: 3\ndesde: 5",
    "python/214": "6 6 3 2",
    "python/215": "sul: atlas, contos, mapas",
    "python/216": "Joana M. C. Reis",
}


@pytest.mark.parametrize("eid", IDS)
def test_a_saida_copiada_chumba(eid):
    for linha in EXEMPLO[eid].splitlines():
        assert linha in PACK[eid].statement
    codigo = f"print({EXEMPLO[eid]!r})\n"
    r = _corrige(eid, codigo)
    assert not r.ok
    #: It is the right output for the first case: the second one stops it.
    segundo = PACK[eid].cases[1].stdin.split("\n")[0]
    assert f"stdin: {segundo}" in r.findings[0].title


@pytest.mark.parametrize("eid", IDS)
def test_a_resposta_de_outro_nao_passa(eid):
    for outro in IDS:
        if outro != eid:
            assert not _corrige(eid, PACK[outro].solution).ok, outro
