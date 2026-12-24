"""A Python function graded by what it returns, and not by what it prints."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import idioma  # noqa: E402
from ft42.core.curriculum import Level  # noqa: E402
from ft42.core.pyex import (  # noqa: E402
    PyCase, PyExercise, PyPackError, PyRunner, load_exercises)
from ft42.core.verdict import Fault, Severity  # noqa: E402


def exercicio(solution: str, *cases: PyCase, signature: str = "def f(x):",
              **mais) -> PyExercise:
    return PyExercise(
        id="python/999", title="t", level=Level.BASE, statement="s",
        solution=solution, filename="f.py", cases=cases, signature=signature,
        **mais)


def corrige(ex: PyExercise, resposta: str):
    return PyRunner(ex).check(resposta)


LETRAS = exercicio(
    "def conta_letras(texto):\n    return len(texto)\n",
    PyCase(call='conta_letras("abc")'), PyCase(call='conta_letras("")'),
    signature="def conta_letras(texto: str) -> int:")
CERTA = "def conta_letras(texto):\n    return len(texto)\n"


# -- the same value or not: the table at the top of `chamada.py` --------------

@pytest.mark.parametrize("devolve, esperado, obtido, passa", [
    ("", "1", "True", False),
    ("", "True", "1", False),
    ("float", "2.0", "2", True),
    ("", "2", "2.0", True),
    ("int", "2", "2.0", False),
    ("int | float", "2", "2.0", True),
    ("list[int]", "[2]", "[2.0]", False),
    ("", "2", "2.1", False),
    ("", "2**60 + 1", "float(2**60)", False),
    ("", "10**400", "10**400 + 1", False),
    ("", "10**400", "10**400", True),
    ("float", "0.3", "0.1 + 0.2", True),
    ("float", "0.333", "1 / 3", False),
    ("float", "1e23", "10**23", True),
    ("float", "1e23", "10**400", False),
    ("", "10**23", "1e23", False),
    ("float", "0.0", "-0.0", True),
    ("float", "float('nan')", "float('inf') - float('inf')", True),
    ("float", "float('inf')", "float('-inf')", False),
    ("", "'1'", "1", False),
    ("", "None", "'None'", False),
    ("", "b'a'", "bytearray(b'a')", True),
    ("", "b'a'", "'a'", False),
    ("dict", "{'a': 1, 'b': 2}", "{'b': 2, 'a': 1}", True),
    ("dict", "{'a': 1}", "__import__('collections').Counter('a')", True),
    ("dict", "{'a': 1}", "{'a': 2}", False),
    ("dict", "{1: 'a'}", "{True: 'a'}", False),
    ("dict", "{'a': [0.3]}", "{'a': [0.1 + 0.2]}", True),
    ("set", "{1, 2}", "frozenset([2, 1])", True),
    ("set", "{1, 2}", "[1, 2]", False),
    ("", "[1, 2]", "{1, 2}", False),
    ("", "(1, 2)", "[1, 2]", True),
    ("tuple[int, int]", "(1, 2)", "[1, 2]", False),
    ("", "[1, 2]", "(1, 2)", True),
    ("list[int]", "[1, 2]", "(1, 2)", False),
    ("", "[0, 1]", "(i for i in range(2))", True),
    ("list[int]", "[0, 1]", "range(2)", False),
    ("", "iter([0, 1])", "[0, 1]", True),
    ("Iterator[int]", "iter([0, 1])", "[0, 1]", False),
    ("Iterator[int]", "iter([0, 1])", "(i for i in (0, 1))", True),
    ("", "(1, 2)",
     "__import__('collections').namedtuple('P', 'x y')(1, 2)", True),
    ("", "[1, 2]", "[1, 2, 3]", False),
    ("", "[1, 2]", "[2, 1]", False),
    ("", "1", "object()", False),
    ("", "'a'", "'a '", False),
])
def test_a_tabela_da_igualdade(devolve, esperado, obtido, passa):
    seta = f" -> {devolve}" if devolve else ""
    ex = exercicio(
        f"def f(x):\n    return {esperado}\n", PyCase(call="f(0)"),
        signature=f"def f(x){seta}:")
    r = corrige(ex, f"def f(x):\n    return {obtido}\n")
    if passa:
        assert r.resolvido, r.findings
    else:
        assert not r.ok
        assert r.findings[0].title.startswith("f(0) devolveu"), r.findings


# -- the answer that is right whatever is around it ---------------------------

@pytest.mark.parametrize("a_volta", [
    CERTA + "print(conta_letras(input()))\n",
    "n = int(input())\n" + CERTA + "print(n)\n",
    CERTA + "def main():\n    print(conta_letras(input('? ')))\nmain()\n",
    CERTA + "if __name__ == '__main__':\n    print(conta_letras(input()))\n",
    CERTA + "import sys\nsys.exit(3)\n",
    CERTA + "raise ValueError('fim')\n",
    "print('x' * 20_000_000)\n" + CERTA,
    "import os\nos._exit(0)\n" + CERTA,
    CERTA + "while True:\n    try:\n        input()\n    except:\n        pass\n",
    "from __future__ import annotations\ndef conta_letras(t: Nada) -> Nada:\n"
    "    return len(t)\n",
    "conta_letras = len\n",
    "class C:\n    def __call__(self, t):\n        return len(t)\n"
    "conta_letras = C()\n",
    "def list(): pass\ndef len(): pass\n"
    "def conta_letras(t):\n    return sum(1 for _ in t)\n",
    "import threading, time\n" + CERTA
    + "threading.Thread(target=time.sleep, args=(60,)).start()\n",
], ids=range(14))
def test_o_que_esta_a_volta_nao_estraga_a_funcao(a_volta):
    r = corrige(LETRAS, a_volta)
    assert r.resolvido, r.findings
    assert not r.findings


def test_um_print_a_mais_avisa_e_nao_chumba():
    r = corrige(LETRAS, "def conta_letras(t):\n    print('aqui', t)\n"
                        "    return len(t)\n")
    assert r.resolvido and r.exit_code == 0
    (aviso,) = r.findings
    assert aviso.severity is Severity.WARN
    assert aviso.title == ("A tua função também escreve no ecrã; tira isso "
                           "antes de entregar")
    idioma.define("en")
    r = corrige(LETRAS, "def conta_letras(t):\n    print(t)\n    return len(t)\n")
    assert r.findings[0].title.startswith("Your function also writes")


def test_mudar_o_argumento_avisa_e_so_um_caso_que_o_ve_chumba():
    troca = "def f(x):\n    x.sort()\n    return x\n"
    ex = exercicio("def f(x):\n    return sorted(x)\n", PyCase(call="f([2, 1])"))
    r = corrige(ex, troca)
    assert r.resolvido
    assert [f.title for f in r.findings] == [
        "f([2, 1]) altera o argumento que recebe"]
    ex = exercicio("def f(x):\n    return sorted(x)\n",
                   PyCase(setup="v = [2, 1]\nf(v)", call="v"))
    r = corrige(ex, troca)
    assert r.findings[0].title == "v devolveu [1, 2], esperava [2, 1]"
    assert "f(v)" in r.findings[0].evidence


# -- the wrong ones, and what they are told -----------------------------------

@pytest.mark.parametrize("resposta, titulo, dito", [
    ("def conta_letras(t):\n    return len(t) - 1\n",
     'conta_letras("abc") devolveu 2, esperava 3', "enunciado"),
    ("def conta_letras(t):\n    return len(t) / 1\n",
     'conta_letras("abc") devolveu 3.0, esperava 3', "//"),
    ("def conta_letras(t):\n    print(len(t))\n",
     'conta_letras("abc") devolveu None, esperava 3', "return"),
    ("def conta_letras(t):\n    len(t)\n",
     'conta_letras("abc") devolveu None, esperava 3', "return"),
    ("pass", "Falta a função `conta_letras`", "não a define"),
    ("print(3)\nprint(0)\n", "Falta a função `conta_letras`", "print"),
    ("def contaLetras(t):\n    return len(t)\n",
     "Falta a função `conta_letras`", "contaLetras"),
    ("if __name__ == '__main__':\n    def conta_letras(t):\n"
     "        return len(t)\n", "Falta a função `conta_letras`", "dentro de"),
    ("def conta_letras():\n    return 3\n",
     'conta_letras("abc") parou com um erro: TypeError', "parâmetros"),
    ("def conta_letras(t):\n    return t[9]\n",
     'conta_letras("abc") parou com um erro: IndexError', "linha 2"),
    ("def conta_letras(t):\n    return int(input())\n",
     'conta_letras("abc") parou com um erro: EOFError', "input()"),
    ("def conta_letras(t):\n    exit()\n",
     'conta_letras("abc") acabou com o programa em vez de devolver', "exit"),
    ("import os\ndef conta_letras(t):\n    os._exit(0)\n",
     'conta_letras("abc") acabou com o programa em vez de devolver', "exit"),
    ("def conta_letras(t):\n    while True:\n        print(t)\n",
     'Não para de escrever: conta_letras("abc")', "MiB"),
    ("def conta_letras(t):\n    return (0 for _ in iter(int, 1))\n",
     'conta_letras("abc") devolveu um valor que não acaba', "cem mil"),
    ("def conta_letras(t):\n    return conta_letras\n",
     'conta_letras("abc") devolveu <function>, esperava 3', "parêntesis"),
    ("return 3\n", "Não é Python válido", "ler"),
    ("def conta_letras(t):\n    return 3\n",
     'conta_letras("") devolveu 3, esperava 0', "enunciado"),
], ids=range(18))
def test_a_errada_chumba_e_diz_porque(resposta, titulo, dito):
    r = corrige(LETRAS, resposta)
    assert not r.ok and len(r.findings) == 1
    assert r.findings[0].title == titulo
    assert dito in r.findings[0].why


def test_uma_funcao_que_nao_acaba(monkeypatch):
    monkeypatch.setattr("ft42.core.pyex.CASE_TIMEOUT", 2.0)
    r = corrige(LETRAS, "def conta_letras(t):\n    while True:\n        pass\n")
    assert not r.ok
    assert r.findings[0].title == 'Não terminou: conta_letras("abc")'


def test_a_assinatura_pedida_vem_na_mensagem():
    r = corrige(LETRAS, "print(3)")
    assert "`def conta_letras(texto: str) -> int:`" in r.findings[0].fix


def test_um_valor_grande_compara_se_todo_e_mostra_se_a_volta():
    ex = exercicio("def f(x):\n    return list(range(x))\n",
                   PyCase(call="f(20_000)"))
    r = corrige(ex, "def f(x):\n    v = list(range(x))\n    v[19_000] = -7\n"
                    "    return v\n")
    assert not r.ok
    assert "-7" in r.findings[0].evidence
    assert "19000" in r.findings[0].evidence
    assert len(r.findings[0].evidence) < 1000


@pytest.mark.parametrize("devolve, titulo", [
    ("1 << 50_000_000", "f(0) devolveu um número grande demais"),
    ("'x' * 2_000_000", "f(0) devolveu um texto grande demais"),
    ("[0] * 2_000_000", "f(0) devolveu um valor que não acaba"),
])
def test_um_valor_grande_demais_diz_o_que_e(devolve, titulo):
    ex = exercicio("def f(x):\n    return 1\n", PyCase(call="f(0)"))
    r = corrige(ex, f"def f(x):\n    return {devolve}\n")
    assert [a.title for a in r.findings] == [titulo]


@pytest.mark.parametrize("esperado, obtido, passa", [
    ("{frozenset('%d %d' % (i, i * i)) | {i} for i in range(800)}",
     "{frozenset({i} | set('%d %d' % (i, i * i))) for i in range(799, -1, -1)}",
     True),
    ("{(i, i * 0.3) for i in range(800)}",
     "{(i, i * 0.1 + i * 0.2) for i in range(800)}", True),
    ("{i: {str(i), 'a', 'b'} for i in range(800)}",
     "{float(i): {'b', 'a', str(i)} for i in range(799, -1, -1)}", True),
    ("{frozenset({i, -i - 1}) for i in range(800)}",
     "{frozenset({i, -i - 1 - (i == 700)}) for i in range(800)}", False),
], ids=["conjuntos", "somas", "dicionario", "um errado"])
def test_um_conjunto_grande_compara_se_por_dentro(esperado, obtido, passa):
    ex = exercicio(f"def f(x):\n    return {esperado}\n", PyCase(call="f(0)"))
    r = corrige(ex, f"def f(x):\n    return {obtido}\n")
    assert r.resolvido is passa and r.ok is passa


# -- what the student's file may be ------------------------------------------

def test_nada_do_que_se_diz_rebenta_o_ecra():
    """Half a character (`\\ud800`) cannot be written on any terminal."""
    for corpo in (r"raise ValueError('MAU \ud800')",
                  r"raise type('E\ud800', (Exception,), {})('x')",
                  r"return type('C\ud800', (), {})()",
                  r"return 'a\ud800'",
                  r"__import__('sys').stdout.buffer.write(b'\xff\xed\xa0\x80')"):
        for ex in (LETRAS, RECUSA):
            nome = "f" if ex is RECUSA else "conta_letras"
            r = corrige(ex, f"def {nome}(x):\n    {corpo}\n")
            assert not r.ok
            for a in r.findings:
                (a.title + a.why + a.fix + a.evidence).encode("utf-8")


def test_a_marca_bom_no_inicio_nao_e_um_erro():
    """`python3` runs the file, so ft42 grades it: as a function and as a
    program."""
    assert corrige(LETRAS, "\ufeff" + CERTA).resolvido
    assert "contaLetras" in corrige(
        LETRAS, "\ufeffdef contaLetras(t): pass\n").findings[0].why
    programa = PyExercise(
        id="python/999", title="t", level=Level.BASE, statement="s",
        solution="print(3)", filename="f.py", cases=(PyCase(),),
        allowed_imports=())
    assert corrige(programa, "\ufeffprint(3)\n").resolvido
    assert not corrige(programa, "\ufeffimport os\nprint(3)\n").ok


@pytest.mark.parametrize("nome", [
    "signal", "json", "ast", "re", "enum", "types", "warnings", "inspect",
    "collections", "functools", "dataclasses", "os", "conta"])
def test_o_nome_do_ficheiro_nao_tapa_a_biblioteca(nome):
    solucao = ("import dataclasses, re\n"
               "@dataclasses.dataclass\nclass P:\n    x: 'int' = 1\n"
               "def f(x):\n    \"\"\"Diz.\"\"\"\n"
               "    return re.sub('a', 'b', x) * P().x\n")
    ex = PyExercise(
        id="python/999", title="t", level=Level.BASE, statement="s",
        solution=solucao, filename=f"{nome}.py", signature="def f(x):",
        cases=(PyCase(call="f('aa')"),))
    r = corrige(ex, solucao)
    assert r.resolvido, r.findings


def test_explicar_o_que_falta_nao_escreve_avisos(recwarn):
    r = corrige(LETRAS, 'X = "\\d"\n')
    assert not r.ok and not recwarn.list


@pytest.mark.parametrize("nome", ["calendar", "enum", "conta"])
def test_uma_dataclass_num_ficheiro_com_nome_da_biblioteca(nome):
    solucao = ("from __future__ import annotations\nimport re\n"
               "from dataclasses import dataclass, fields\n"
               "@dataclass(slots=True)\nclass P:\n    x: int = 1\n"
               "    y: P | None = None\n"
               "def f(x):\n    return P(x).x + len(fields(P))\n")
    ex = PyExercise(
        id="python/999", title="t", level=Level.BASE, statement="s",
        solution=solucao, filename=f"{nome}.py", signature="def f(x):",
        cases=(PyCase(call="f(2)"),))
    r = corrige(ex, solucao)
    assert r.resolvido, r.findings


def test_o_ruido_junto_do_zero_num_conjunto_grande():
    ex = exercicio("def f(x):\n    return {(0.0, i) for i in range(800)}\n",
                   PyCase(call="f(0)"))
    certa = "def f(x):\n    return {((-1) ** i * 1e-17, i%s) for i in range(800)}\n"
    assert corrige(ex, certa % "").resolvido
    assert not corrige(ex, certa % " + (i == 799)").ok


# -- many calls in one case ---------------------------------------------------

DIVIDE = exercicio(
    "def f(a, b):\n    return a // b, a % b\n",
    PyCase(call="f(a, b)", each="a in range(30) for b in (1, 4, 7)"),
    signature="def f(a, b):")


@pytest.mark.parametrize("corpo, titulo", [
    ("return divmod(a, b)", ""),
    ("return (a // b, a % b) if a < 21 else (0, a)",
     "f(21, 1) devolveu (0, 21), esperava (21, 0)"),
    ("return divmod(a, b) if b != 7 else 1 // 0",
     "f(0, 7) parou com um erro: ZeroDivisionError"),
    ("import os\n    return divmod(a, b) if a < 9 else os._exit(0)",
     "f(9, 1) acabou com o programa em vez de devolver"),
    ("while a == 9: print(a)\n    return divmod(a, b)",
     "Não para de escrever: f(9, 1)"),
    ("while a == 9: print(a)\n    return divmod(a, b) if a != 5 else a",
     "f(5, 1) devolveu 5, esperava (5, 0)"),
], ids=["certa", "valor", "erro", "acaba", "sem fim", "a primeira"])
def test_diz_qual_das_chamadas_falhou(corpo, titulo):
    r = corrige(DIVIDE, f"def f(a, b):\n    {corpo}\n")
    assert [a.title for a in r.findings] == ([titulo] if titulo else [])
    assert r.resolvido is not bool(titulo)


def test_o_que_corre_antes_tambem_leva_os_valores():
    ex = exercicio("def f(x):\n    return sorted(x)\n", PyCase(
        setup="v = [t, n]  # é\nw = 'ção', f(v), n", call="(v, w[2], 'n')",
        each="(n, t) in ((1, 'b'), (2, 'a'))"), signature="def f(x):")
    assert corrige(exercicio(
        "def f(x):\n    return list(x)\n", *ex.cases), "def f(x):\n"
        "    return x[:]\n").resolvido
    ex = exercicio("def f(x):\n    return x\n", PyCase(
        call="f(n ** 2) + f(n)", each="n in (-3,)"))
    r = corrige(ex, "def f(x):\n    return 0\n")
    assert r.findings[0].title == "f((-3) ** 2) + f(-3) devolveu 0, esperava 6"
    ex = exercicio("def f(x):\n    return x\n", PyCase(
        setup="r = 'ção', f(n)", call="r[1] + len('n')", each="n in (3, 40)"))
    r = corrige(ex, "def f(x):\n    return min(x, 9)\n")
    assert r.findings[0].title == "r[1] + len('n') devolveu 10, esperava 41"
    assert "r = 'ção', f(40)" in r.findings[0].evidence


def test_um_print_so_numa_das_chamadas_avisa_uma_vez():
    r = corrige(DIVIDE, "def f(a, b):\n    if a > 27: print(a)\n"
                        "    return divmod(a, b)\n")
    assert r.resolvido and len(r.findings) == 1


@pytest.mark.parametrize("each", ["a in ()", "a in nada", "a in (1, 0)"])
def test_um_each_estragado_nao_e_culpa_do_aluno(each):
    ex = exercicio("def f(x):\n    return 1 / x\n", PyCase(call="f(a)", each=each))
    r = corrige(ex, ex.solution)
    assert r.findings[0].fault is Fault.EXERCISE and not r.resolvido


# -- exceptions ---------------------------------------------------------------

RECUSA = exercicio(
    "def f(x):\n    if x < 0:\n        raise ValueError(f'mau: {x}')\n"
    "    return x\n",
    PyCase(call="f(-1)", raises="ValueError", message=True), PyCase(call="f(2)"))


@pytest.mark.parametrize("corpo, titulo", [
    ("if x < 0: raise ValueError('mau: %d' % x)\n    return x", ""),
    ("class Meu(ValueError): pass\n"
     "    if x < 0: raise Meu(f'mau: {x}')\n    return x", ""),
    ("return x", "f(-1) devolveu -1, esperava a exceção ValueError"),
    ("raise KeyError(x)", "f(-1) levantou KeyError, esperava ValueError"),
    ("raise ValueError('nao')", "f(-1): a mensagem de ValueError é outra"),
], ids=["outra forma", "uma filha", "devolve", "outra", "outro texto"])
def test_a_excecao_pedida(corpo, titulo):
    r = corrige(RECUSA, f"def f(x):\n    {corpo}\n")
    assert [f.title for f in r.findings] == ([titulo] if titulo else [])
    assert r.resolvido is not bool(titulo)


# -- the exercise's own mistakes are never the student's ----------------------

@pytest.mark.parametrize("solution, caso", [
    ("def f(x):\n    pass\n", PyCase(call="f(1)")),
    ("def f(x):\n    return object()\n", PyCase(call="f(1)")),
    ("def f(x):\n    return [object()]\n", PyCase(call="f(1)")),
    ("def f(x):\n    raise ValueError\n", PyCase(call="f(1)")),
    ("def f(x):\n    return 1\n", PyCase(call="f(1)", raises="ValueError")),
    ("def g(x):\n    return 1\n", PyCase(call="f(1)")),
    ("def f(x):\n    return iter(int, 1)\n", PyCase(call="f(1)")),
], ids=["muda", "objeto", "objeto dentro", "levanta", "nao levanta",
        "outro nome", "sem fim"])
def test_uma_referencia_estragada_nao_e_culpa_do_aluno(solution, caso):
    r = corrige(exercicio(solution, caso), solution)
    assert r.findings[0].fault is Fault.EXERCISE
    assert r.ok and not r.resolvido


@pytest.mark.parametrize("mais", [
    dict(cases=()),
    dict(cases=(PyCase(call="f(1)"),), signature=""),
    dict(cases=(PyCase(),), signature="def f(x):"),
    dict(cases=(PyCase(call="f(1"),), signature="def f(x):"),
    dict(cases=(PyCase(call="g(1)"),), signature="def f(x):"),
    dict(cases=(PyCase(call="f(1)"),), signature="f(x)"),
    dict(cases=(PyCase(files={"f.py": ""}),)),
    dict(cases=(PyCase(),), solution=" "),
])
def test_um_exercicio_mal_escrito_e_recusado(mais):
    base = dict(id="python/999", title="t", level=Level.BASE, statement="s",
                solution="x = 1", filename="f.py")
    with pytest.raises(ValueError):
        PyExercise(**{**base, **mais})


@pytest.mark.parametrize("caso", [
    'cal = "f(1)"', 'call = "f(1)"\neach = "range(3)"', 'each = "n in (1,)"', 'call = 3', 'raises = "ValueError"',
    'call = "f(1)"\nargs = ["1"]', 'files = {"../x" = ""}',
    'files = {"/x" = ""}', 'args = [1]', 'call = "f(1)"\nmessage = true',
])
def test_um_caso_mal_escrito_diz_o_exercicio(tmp_path, caso):
    pack = tmp_path / "x.toml"
    pack.write_text(
        '[[exercise]]\nid = "python/999"\ntitle = "t"\nlevel = 1\n'
        'statement = "s"\nsolution = "def f(x): return 1"\n'
        'filename = "f.py"\nsignature = "def f(x):"\n'
        '[[exercise.case]]\ncall = "f(1)"\n[[exercise.case]]\n' + caso + "\n")
    with pytest.raises(PyPackError, match="python/999"):
        load_exercises(pack)


# -- files, and writing on purpose --------------------------------------------

def test_cada_caso_tem_os_seus_ficheiros():
    ex = PyExercise(
        id="python/999", title="t", level=Level.BASE, statement="s",
        solution="print(len(open('d/n.txt').read()), open('g').read())",
        filename="f.py", given={"g": "geral"},
        cases=(PyCase(files={"d/n.txt": "abc"}),
               PyCase(files={"d/n.txt": "a", "g": "deste"}), PyCase(
                   files={"d/n.txt": ""})))
    assert corrige(ex, ex.solution).resolvido
    r = corrige(ex, "print(len(open('d/n.txt').read()), 'geral')")
    assert not r.ok
    assert "ficheiro d/n.txt: 'a'" in r.findings[0].evidence
    assert "ficheiro g: 'deste'" in r.findings[0].evidence


def test_uma_funcao_que_existe_para_escrever():
    ex = exercicio("def f(x):\n    print('*' * x)\n",
                   PyCase(call="f(3)", prints=True))
    assert corrige(ex, "def f(x):\n    for _ in range(x):\n"
                       "        print('*', end='')\n    print()\n").resolvido
    r = corrige(ex, "def f(x):\n    return '*' * x\n")
    assert not r.ok
    r = corrige(ex, "def f(x):\n    print('*' * x + ' ')\n")
    assert r.findings[0].title == "Saída diferente: f(3)"


def test_o_valor_esperado_nao_esta_ao_alcance_da_resposta():
    """Nothing the answer reads by accident has the reference in it."""
    ex = exercicio("def f(x):\n    return 'segredo-7f3a'\n", PyCase(call="f(1)"))
    r = corrige(ex, (
        "import os, sys\n"
        "def f(x):\n"
        "    visto = [open(os.path.join(d, n), errors='replace').read()\n"
        "             for d, _, ns in os.walk('..') for n in ns]\n"
        "    visto += [str(sys.argv), str(dict(os.environ)), str(os.listdir())]\n"
        "    visto += [str(vars(sys.modules['__main__']))]\n"
        "    return str('segredo-' + '7f3a' in ''.join(visto))\n"))
    assert r.findings[0].title == "f(1) devolveu 'False', esperava 'segredo-7f3a'"
