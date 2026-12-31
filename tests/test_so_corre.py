"""The examples of the Python projects: compared, or with the reason why not.

`tools/so_corre.tsv` has one line for each example that came without a
comparison. Here is the proof of the compared ones: right code written another
way passes, and a likely mistake fails.
"""

from __future__ import annotations

import shlex
import textwrap
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from ft42.core import pyprojeto
from ft42.core.project import load_subjects
from ft42.core.verdict import Report

TABELA = Path(__file__).parent.parent / "tools" / "so_corre.tsv"
LINHAS = [linha.split("\t") for linha in
          TABELA.read_text(encoding="utf-8").splitlines()
          if not linha.startswith("#")][1:]

CASOS = {
    (ident, f"ex{e.numero}" if e else "", caso.funcao
     or shlex.join(caso.comando)): (e, caso)
    for ident, s in load_subjects().items() if s.python is not None
    for e, casos in (*((e, e.casos) for e in s.python.exercicios),
                     (None, s.python.casos))
    for caso in casos}


def test_cada_exemplo_que_so_corre_diz_porque():
    assert all(len(linha) == 5 and all(c.strip() for c in linha)
               for linha in LINHAS)
    assert {linha[3] for linha in LINHAS} == {"compared", "not fixed"}
    assert max(Counter(tuple(linha[:3]) for linha in LINHAS).values()) == 1
    so_correm = {c for c, (_, caso) in CASOS.items() if not caso.comparado}
    assert so_correm == {tuple(linha[:3]) for linha in LINHAS
                         if linha[3] == "not fixed"}


ARGUMENTOS = """
    import sys

    print("Eu sou o", sys.argv[0])
    for a in sys.argv[1:]:
        print("->", a)
    print(f"\\x1b[1m{len(sys.argv)}\\x1b[0m ao todo")
"""
PONTOS = """
    import sys

    p = [int(a) for a in sys.argv[1:]]
    print(f"{len(p)}jogadores, {sum(p):,} pontos, media {sum(p) // len(p)}")
    print(f"de {min(p)} a {max(p)}: {max(p) - min(p):.2f}")
"""
INVENTARIO = """
    import sys

    tem = {}
    for a in sys.argv[1:]:
        nome, _, n = a.partition(":")
        if n.isdigit() and nome not in tem:
            tem[nome] = int(n)
    total = sum(tem.values())
    for nome, n in tem.items():
        print(f"{nome}: {n} ({100 * n / total:.2f}%)")
    print("total", total)
"""

#: The command, right code in other words, and what to change in it to have the
#: likely mistakes.
COMPARADOS = [
    ("python3 ft_command_quest.py", ARGUMENTOS,
     [("len(sys.argv)", "len(sys.argv) - 1"), ("sys.argv[0]", "'x'")]),
    ("python3 ft_command_quest.py hello world 42", ARGUMENTOS,
     [("len(sys.argv)", "len(sys.argv) - 1"), ("[1:]", "[1:-1]"),
      ("sys.argv[0]", "'x'")]),
    ("python3 ft_command_quest.py 'Data Quest'", ARGUMENTOS,
     [("len(sys.argv)", "len(sys.argv) - 1"), ('"->", a', "a.split()")]),
    ("python3 ft_score_analytics.py 1500 2300 1800 2100 1950", PONTOS,
     [("len(p)}j", "len(sys.argv)}j"), ("sum(p):,", "sum(p[1:]):,"),
      ("// len(p)", "// len(sys.argv)"), ("max(p) - min(p)", "p[-1] - p[0]"),
      ("{min(p)}", "{p[1]}"), ("{max(p)}", "{p[0]}")]),
    ("python3 ft_inventory_system.py sword:1 potion:5 shield:2 armor:3 "
     "helmet:1 sword:2 hello key:value", INVENTARIO,
     [(" and nome not in tem", ""), ("100 * n / total", "n / total"),
      ('"total", total', '"total", len(tem)')]),
]


def _corrige(raiz: Path, comando: str, codigo: str) -> Report:
    exercicio, caso = CASOS["data_quest", _exercicio(comando), comando]
    alvo = raiz / exercicio.caminhos[0]
    alvo.parent.mkdir(parents=True)
    alvo.write_text(textwrap.dedent(codigo))
    return pyprojeto.avalia(
        raiz, None, Report("x"), pyprojeto.ContratoPy(
            exercicios=(replace(exercicio, casos=(caso,)),)),
        only={"syntax", "examples"})


def _exercicio(comando: str) -> str:
    return next(linha[1] for linha in LINHAS if linha[2] == comando)


@pytest.mark.parametrize("comando,certa,erros", COMPARADOS,
                         ids=[c[0] for c in COMPARADOS])
def test_a_certa_invulgar_passa_e_as_erradas_chumbam(tmp_path, comando, certa,
                                                     erros):
    r = _corrige(tmp_path / "certa", comando, certa)
    assert (r.passed_cases, r.total_cases, r.student_failures) == (1, 1, [])
    for n, (antes, depois) in enumerate(erros):
        assert antes in certa
        r = _corrige(tmp_path / f"errada{n}", comando,
                     certa.replace(antes, depois))
        assert (r.passed_cases, len(r.student_failures)) == (0, 1), depois


@pytest.mark.parametrize("mostra", [
    'print(f"{len(p)} {t:,} {m:,.3f} {max(p):,} {min(p):,} {d}")',
    'print(f"{len(p)} {t:,} {m:,.1f} {max(p):,} {min(p):,} {d}")',
    'print(*(f"{v:,}" for v in (len(p), t, m, max(p), min(p), d)), sep="\\n")',
    'print(len(p), t, m, max(p), min(p), d, sep=" | ")',
    #: The separators of other countries, and the spaces that do not break.
    *(f"print(*(f'{{v:,}}'.replace(',', {sep!r}) for v in "
      "(len(p), t, int(m) if m == int(m) else m, max(p), min(p), d)), "
      "sep=' | ')" for sep in (".", "'", "_", " ", "\u202f")),
])
def test_os_milhares_escrevem_se_de_varias_formas(tmp_path, mostra):
    """Two numbers side by side are not one, and `1,930.000` is 1930."""
    comando = COMPARADOS[3][0]
    codigo = ("import sys\np = [int(a) for a in sys.argv[1:]]\n"
              "t = sum(p)\nm = t / len(p)\nd = max(p) - min(p)\n")
    assert not _corrige(tmp_path / "certa", comando,
                        codigo + mostra).student_failures
    #: An average that is near is not the average.
    assert _corrige(tmp_path / "errada", comando,
                    codigo + "m += 0.5\n" + mostra).student_failures


def test_quem_mostra_a_lista_ja_mostrou_o_maior_e_o_menor(tmp_path):
    """A limit, written in the list too: the example shows the list, and so
    nobody can tell that a line for the highest is missing."""
    r = _corrige(tmp_path, COMPARADOS[3][0], """
        import sys

        p = [int(a) for a in sys.argv[1:]]
        print(p, len(p), sum(p), sum(p) / len(p), max(p) - min(p))
    """)
    assert not r.student_failures


def test_todos_os_comparados_tem_prova():
    assert {linha[2] for linha in LINHAS if linha[3] == "compared"} \
        == {c[0] for c in COMPARADOS}
