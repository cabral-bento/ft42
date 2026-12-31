#!/usr/bin/env python3
"""Does copying the output pass? One line per Python exercise.

    python3 tools/saida_copiada_py.py               all of them, and writes the table
    python3 tools/saida_copiada_py.py python/016    only these, and writes nothing

The copy knows what the student sees: the right result of the first case, and of
each case the statement shows. For any other input or call it repeats one of
those. It does not compute anything nor open the files it is given, and goes
through the grader the student uses.

`saida_copiada_py.tsv` keeps the result, with the columns of the table for shell
and make; the last one is written by hand, and says why a copy may pass.
"""

from __future__ import annotations

import ast
import re
import tempfile
from collections import Counter
from pathlib import Path

#: It also puts `src/` where the imports of ft42 find it.
import saida_copiada

TABELA = Path(__file__).with_suffix(".tsv")

#: What it wrote and left, for each input.
PROGRAMA = """import sys
VISTOS = {vistos!r}
chave = (tuple(sys.argv[1:]), sys.stdin.read())
saida, erros, estado, ficheiros = VISTOS.get(chave, {padrao!r})
for nome, texto in ficheiros.items():
    with open(nome, "w") as f:
        f.write(texto)
sys.stdout.write(saida)
sys.stderr.write(erros)
sys.exit(estado)
"""


def _mostrado(caso, exercicio) -> bool:
    """Whether the statement shows this case."""
    if caso.call:
        return caso.call in exercicio.statement
    return all(p in exercicio.statement
               for p in (*caso.args, caso.stdin.strip()))


def _programa(exercicio, sabe, resto, corretor, pasta) -> str:
    from ft42.core import criados

    def visto(caso):
        r = corretor._run(exercicio.solution, caso, pasta)
        feitos = criados.le_todos(pasta / "caso", caso.creates)
        return r.stdout, r.stderr, r.status, {
            n: (pasta / "caso" / n).read_text() for n in feitos}

    vistos = {}
    for caso in sabe:
        vistos.setdefault((caso.args, caso.stdin), visto(caso))
    outros = [visto(c)[0] for c in resto]
    padrao = max(vistos.values(), key=lambda v: outros.count(v[0]))
    return PROGRAMA.format(vistos=vistos, padrao=padrao)


def _funcoes(exercicio, sabe, corretor, pasta) -> str:
    """Each function gives back what a known call gave, and so does what an object
    of a class has."""
    from ft42.core import chamada

    lancador, tabela, valores = chamada.Lancador(), "", []
    for caso in sabe:
        for v in corretor._chama(lancador, exercicio.solution, caso, pasta):
            if v.letra != "R":
                continue
            valor = chamada.mostra(v.dados["valor"])
            valores.append(valor)
            no = ast.parse(chamada.com_valores(caso.call, caso.each, v.valores),
                           mode="eval").body
            if isinstance(no, ast.Call) and not caso.setup:
                no.func = ast.Name("_junta")
                tabela += f"    if pedido == {ast.unparse(no)}:\n" \
                          f"        return {valor}\n"
    padrao = Counter(valores).most_common(1)[0][0] if valores else "None"
    texto = ("def _junta(*a, **k):\n    return a, k\n\n\n"
             "def _diz(*a, **k):\n    pedido = a, k\n"
             f"{tabela}    return {padrao}\n\n\n")
    for linha in exercicio.signature.strip("\n").splitlines():
        nome = re.split(r"[(:]", linha.split()[1])[0]
        if linha.startswith("class"):
            texto += (f"{linha.rstrip().rstrip(':')}:\n"
                      "    def __init__(self, *a, **k): pass\n"
                      "    def __getattr__(self, nome): return _diz()\n")
        elif not linha[0].isspace():
            texto += f"{nome} = _diz\n"
        elif nome != "__init__":
            texto += f"    def {nome}(self, *a, **k): return _diz()\n"
    return texto


def copia(exercicio) -> str:
    from ft42.core.pyex import PyRunner

    primeiro, *outros = exercicio.cases
    sabe = [primeiro, *(c for c in outros if _mostrado(c, exercicio))]
    with tempfile.TemporaryDirectory(prefix="ft42-copia-") as raiz:
        corretor = PyRunner(exercicio)
        if primeiro.call:
            return _funcoes(exercicio, sabe, corretor, Path(raiz))
        return _programa(exercicio, sabe, [c for c in outros if c not in sabe],
                         corretor, Path(raiz))


def _exercicios() -> dict:
    from ft42.core.pyex import load_py_pack

    return {e.id: e for e in load_py_pack()}


def passa(eid: str) -> tuple[str, str, str]:
    """What happened to the copy, and why it failed."""
    from ft42.core.pyex import PyRunner

    exercicio = _exercicios()[eid]
    r = PyRunner(exercicio).check(copia(exercicio))
    if r.resolvido:
        return eid, "passes", ""
    achado = r.sorted_findings()[0]
    if r.not_student_fault:
        raise RuntimeError(f"{eid}: {achado}")
    return eid, "refused", f"{achado.title}: {achado.why}"


def main(prefixos: list[str]) -> int:
    return saida_copiada.mede(prefixos, TABELA, ("python",),
                              list(_exercicios()), passa)


if __name__ == "__main__":
    saida_copiada.arranca(main)
