"""What the four answer testers share, and the right answers they refused."""

import ast
import signal
from pathlib import Path

import pytest

from ft42.core import pyex, runner
from ft42.core.cex import CCase, CExercise, CRunner
from ft42.core.cpack import load_c_pack
from ft42.core.curriculum import Level
from ft42.core.makeex import MakeCase, MakeExercise, MakeRunner
from ft42.core.makepack import load_make_pack
from ft42.core.pyex import PyCase, PyExercise, PyRunner
from ft42.core.shellex import Case, ShellExercise, ShellRunner
from ft42.core.traducao import localiza
from ft42.core.trilhos import TRILHOS
from ft42.core.verdict import Report
from nucleo import AJUDANTE

NUCLEO = Path(runner.__file__).parent
MIL = "e" * 50


@pytest.fixture(autouse=True)
def prazo():
    """An answer that hangs the tester fails here, and not hours later."""
    def acabou(*_):
        raise TimeoutError("the tester took more than 60 s")

    antes = signal.signal(signal.SIGALRM, acabou)
    signal.alarm(60)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, antes)


def c(certa: str, resposta: str, *casos: CCase, statement: str = MIL,
      **mais) -> Report:
    return CRunner(CExercise(
        id="exame/x", title="t", level=Level.AVANCADO, statement=statement,
        solution=certa, filename="x.c", cases=casos or (CCase(),), **mais,
    )).check(resposta)


def make(certa: str, resposta: str, *steps: str, setup: str = "",
         statement: str = MIL) -> Report:
    return MakeRunner(MakeExercise(
        id="make/x", title="t", level=Level.AVANCADO, statement=statement,
        solution=certa, cases=(MakeCase(setup=setup, steps=steps),),
    )).check(resposta)


def python(certa: str, resposta: str, *casos: PyCase) -> Report:
    return PyRunner(PyExercise(
        id="python/x", title="t", level=Level.AVANCADO, statement=MIL,
        solution=certa, filename="x.py", cases=casos or (PyCase(),),
    )).check(resposta)


def shell(certa: str, resposta: str) -> Report:
    return ShellRunner(ShellExercise(
        id="shell/x", title="t", level=Level.AVANCADO, statement=MIL,
        solution=certa, cases=(Case(compare=("stdout",), timeout=8.0),),
    )).check(resposta)


# ===========================================================================
#  The same verdict in the four of them
# ===========================================================================

NADA = "int main(void)\n{\n\treturn (0);\n}\n"
#: In big pieces: with the machine busy, a line at a time runs out of time first.
SEM_FIM = {
    "c": lambda: c(NADA, "#include <unistd.h>\nint main(void)\n{\n"
                   "\tstatic char b[65536];\n\n\twhile (1)\n"
                   "\t\twrite(1, b, sizeof(b));\n}\n"),
    "shell": lambda: shell("echo a", "yes"),
    "make": lambda: make("all:\n\t@true\n", "all:\n\t@yes\n", "make"),
    "python": lambda: python("print(1)", "while True:\n    print('a' * 65536)\n"),
}


@pytest.mark.parametrize("qual", SEM_FIM)
def test_quem_nao_para_de_escrever_ouve_o_mesmo(qual):
    achado = SEM_FIM[qual]().findings[0]
    assert "para de escrever" in achado.title
    assert "MiB e foi parado" in achado.why
    assert "--- obtido:" in achado.evidence


def test_os_quatro_usam_as_mesmas_funcoes():
    """The first difference and these verdicts were once copied in each one."""
    for nome in ("cex", "shellex", "makeex", "pyex"):
        arvore = ast.parse((NUCLEO / f"{nome}.py").read_text())
        chamadas = {no.func.id for no in ast.walk(arvore)
                    if isinstance(no, ast.Call)
                    and isinstance(no.func, ast.Name)}
        assert {"porque_parou", "acabou_mal"} <= chamadas, nome
        assert not {no.name for no in ast.walk(arvore)
                    if isinstance(no, ast.FunctionDef)} & {
                        "first_difference", "_first_difference"}, nome


# ===========================================================================
#  C: the arguments, the exit code
# ===========================================================================

ECO = ("#include <stdio.h>\nint main(int argc, char **argv)\n{\n"
       "\tif (argc > 1)\n\t\tprintf(\"%s\\n\", argv[1]);\n\treturn (0);\n}\n")
CONTA = ECO.replace("argv[1]", "argc > 1 ? \"zz\" : argv[0]")


@pytest.mark.parametrize("arg", ["a`b", "$HOME", "$(echo x)", "a\"b", "a\\\\b",
                                 "it's", "!x", ""])
def test_o_argumento_chega_ao_programa_como_esta(arg):
    """Between double quotes the shell read it: the two sides got the same
    wrong argument, or did not run at all, and any answer passed."""
    escrito = arg.replace("\\", "\\\\").replace('"', '\\"')
    fixo = ECO.replace("argv[1]", f'argv ? "{escrito}" : NULL')
    caso = CCase(args=(arg,))
    assert c(ECO, fixo, caso).resolvido
    assert not c(ECO, CONTA, caso).ok


def test_os_argumentos_mostrados_podem_copiar_se():
    prova = c(ECO, CONTA, CCase(args=("a b", "$x"))).findings[0].evidence
    assert """argumentos: "a b" '$x'\n""" in prova


SAI_1 = NADA.replace("(0)", "(1)")


def test_o_codigo_de_saida_so_conta_se_o_enunciado_o_pedir():
    report = c(NADA, SAI_1)
    assert report.resolvido and not report.findings
    assert "saiu com 1" in report.unchecked[0].what
    assert c(NADA, NADA).unchecked == []


@pytest.mark.parametrize("pede", [
    "Se o ficheiro não abrir, imprime `0` e devolve 1.",
    "Sem argumentos, sai com o código 2.", "O código de saída é o do filho.",
    "your program will exit with the code 1", "exit with status 1",
    "write the error in stderr and return 1", "renvoie 1 : return 1"])
def test_o_codigo_pedido_conta(pede):
    assert not c(NADA, SAI_1, statement=pede + MIL).ok


@pytest.mark.parametrize("nao_pede", [
    "Allowed functions: write, exit", "imprima o código ASCII do primeiro",
    "visiting all the capitals and then returning to Washington"])
def test_falar_de_exit_nao_e_pedir_um_codigo(nao_pede):
    assert c(NADA, SAI_1, statement=nao_pede + MIL).resolvido


def test_com_o_main_dado_o_codigo_conta():
    """There the code is the given `main`'s: only the function changes it."""
    dado = {"main.c": "int f(void);\nint main(void)\n{\n\treturn (f());\n}\n"}
    assert not c("int f(void)\n{\n\treturn (0);\n}\n",
                 "int f(void)\n{\n\treturn (1);\n}\n", given=dado).ok


def test_um_rebentamento_continua_a_chumbar():
    assert not c(NADA, "#include <stdlib.h>\nint main(void)\n{\n\tabort();\n}"
                 "\n").ok


PEDEM_CODIGO = {
    "exame/018-conta_linhas", "exame/018-copia_ficheiro",
    "exame/018-mostra_ficheiro",
    "exame/019-le_limitado", "exame/019-valida_args", "exame/031-filter",
    "exame/032-powerset", "exame/042-argo", "exame/042-vbc",
    "exame/060-mini_serv"}


@pytest.mark.parametrize("lingua", ["pt", "en", "fr"])
def test_a_lista_dos_que_pedem_um_codigo_esta_completa(lingua):
    """A new statement that asks for it in other words has to appear here."""
    vistos = {e.id for e in (localiza(x, lingua) for x in load_c_pack())
              if e.asks_status and not e.has_main}
    assert vistos == PEDEM_CODIGO


def test_print_square_com_return_1_no_argumento_invalido():
    ex = next(e for e in load_c_pack() if e.id == "exame/012-print_square")
    mudada = ex.solution.replace("return (0);", "return (1);", 1)
    assert mudada != ex.solution
    assert CRunner(ex).check(mudada).resolvido
    assert not CRunner(ex).check(mudada.replace('"*"', '"+"')).ok


# ===========================================================================
#  Make: the `.d` files, and the missing `.PHONY`
# ===========================================================================

FONTES = "echo 'int main(void) { return (0); }' > main.c"
LIMPA = ("NAME = p\nOBJS = main.o\nall: $(NAME)\n$(NAME): $(OBJS)\n"
         "\tcc $(OBJS) -o $(NAME)\n%.o: %.c\n\tcc FLAGS -c $< -o $@\n"
         "clean:\n\trm -f $(OBJS)CLEAN\nfclean: clean\n\trm -f $(NAME)FCLEAN\n"
         ".PHONY: all clean fclean\n")


def makefile(flags: str = "", clean: str = "", fclean: str = "") -> str:
    return (LIMPA.replace("FLAGS ", flags + " " if flags else "")
            .replace("FCLEAN", fclean).replace("CLEAN", clean))


PASSOS = ("make", "make", "touch main.c", "make", "make clean", "make",
          "make fclean")


@pytest.mark.parametrize("resposta", [
    makefile("-MMD -MP", clean=" $(OBJS:.o=.d)"),
    makefile("-MMD", fclean=" *.d"),
    makefile("-MMD -MF deps/$*.d", fclean="\n\trm -rf deps").replace(
        "\tcc -MMD", "\t@mkdir -p deps\n\tcc -MMD")])
def test_os_d_a_mais_nao_chumbam(resposta):
    report = make(makefile(), resposta, *PASSOS, setup=FONTES)
    assert report.resolvido, report.findings


def test_os_d_a_mais_nao_chumbam_onde_nada_se_limpa():
    assert make(makefile(), makefile("-MMD"), "make", "make",
                setup=FONTES).resolvido


def test_os_d_por_limpar_chumbam_e_diz_se():
    achado = make(makefile(), makefile("-MMD"), *PASSOS,
                  setup=FONTES).findings[0]
    assert "passo 7" in achado.title and "`.d`" in achado.title
    assert "main.d" in achado.why


def test_so_uma_regra_de_limpeza_tem_de_apagar_os_d():
    """`uninstall` removes one file, and the objects stay too."""
    com = "uninstall:\n\trm -f copia\n"
    assert make(makefile() + com, makefile("-MMD") + com, "make",
                "make uninstall", setup=FONTES + "; touch copia").resolvido


def test_onde_os_d_se_pedem_continuam_a_contar():
    certa = makefile("-MMD", clean=" *.d")
    assert not make(certa, makefile(), "make", setup=FONTES).ok
    assert not make(certa, certa.replace("-MMD", "-MMD -MF x.d"), "make",
                    setup=FONTES).ok


def test_outro_ficheiro_a_mais_continua_a_chumbar():
    assert not make(makefile(), makefile() .replace(
        "\trm -f $(OBJS)", "\ttouch lixo.x\n\trm -f $(OBJS)"), "make",
        "make clean", setup=FONTES).ok


@pytest.mark.parametrize("numero", ["025", "037", "041", "046", "048", "049"])
def test_mmd_passa_nos_exercicios_do_pack(numero):
    """The reference, with `-MMD` added to every compilation, and cleaned."""
    ex = next(e for e in load_make_pack() if e.id == f"make/{numero}")
    linhas = []
    for linha in ex.solution.splitlines():
        if linha.startswith("\t") and " -c " in linha:
            linha = linha.replace(" -c ", " -MMD -c ")
        linhas.append(linha)
        if linha.startswith(("fclean:", "clean:")):
            linhas.append("\trm -f *.d */*.d")
    resposta = "\n".join(linhas) + "\n"
    assert "-MMD" in resposta
    report = MakeRunner(ex).check(resposta)
    assert report.resolvido, report.findings


def test_sem_phony_o_conselho_fala_do_phony():
    achado = make(makefile(), makefile().replace(".PHONY: all clean fclean",
                                                 ""),
                  "make", "touch clean fclean", "make fclean",
                  setup=FONTES).findings[0]
    assert "`fclean` não correu" in achado.title
    assert "`.PHONY: fclean`" in achado.fix and "primeiro alvo" not in achado.fix


def test_uma_dependencia_em_falta_nao_e_falta_de_phony():
    achado = make(makefile(), makefile().replace("%.o: %.c", "main.o:")
                  .replace("$<", "main.c"),
                  "make", "touch main.c", "make", setup=FONTES).findings[0]
    assert "PHONY" not in achado.fix and "dependência" in achado.fix


def test_um_ficheiro_que_a_referencia_constroi_nao_e_falta_de_phony():
    """The first rule is `main.o:`, and that is what `make` alone builds."""
    regra = "main.o: main.c\n\tcc -c main.c -o main.o\n"
    achado = make(makefile(), regra + makefile().replace(
        "%.o: %.c\n\tcc -c $< -o $@\n", ""), "make main.o", "make",
        setup=FONTES).findings[0]
    assert "PHONY" not in achado.fix and "primeiro alvo" in achado.fix


def test_mmd_passa_onde_um_passo_lista_a_pasta():
    ex = next(e for e in load_make_pack() if e.id == "make/169")
    com = ex.solution.replace(" -c ", " -MMD -c ")
    assert com != ex.solution
    assert MakeRunner(ex).check(com).resolvido
    lixo = com.replace("-MMD -c $<", "-MMD -c $< ; touch lixo.x; exit 1")
    assert not MakeRunner(ex).check(lixo).ok


@pytest.mark.parametrize("com_ajudante", [True, False])
def test_sair_com_124_nao_e_ficar_sem_tempo(com_ajudante, monkeypatch):
    if com_ajudante and not AJUDANTE.exists():
        pytest.skip("ft42-jail is not built here")
    monkeypatch.setattr(runner, "_helper",
                        lambda: AJUDANTE if com_ajudante else None)
    report = c(NADA, NADA.replace("(0)", "(124)"))
    assert report.resolvido and "124" in report.unchecked[0].what


def test_o_tempo_acabado_continua_a_dizer_se():
    achado = c(NADA, "int main(void)\n{\n\twhile (1)\n\t\t;\n}\n",
               CCase(timeout=1.0)).findings[0]
    assert "não terminou" in achado.title


# ===========================================================================
#  The words
# ===========================================================================

@pytest.mark.parametrize("sinal, diz", [
    ("TIMEOUT", "Não terminou"), ("SEGV", "memória inválida"),
    ("ABRT", "inválido"), ("FPE", "Erro aritmético: divisão por zero?")])
def test_o_que_se_diz_de_um_sinal_leva_acentos(sinal, diz):
    assert diz in runner.Result(1, "", "", sinal).diagnosis


def test_as_frases_do_corretor_levam_acentos():
    """The words that were found without them, wherever a sentence says them."""
    sem = {"nao", "memoria", "codigo", "divisao", "invalido", "invalida",
           "aritmetico", "possivel", "saida", "maquina", "titulo", "indice",
           "variavel", "endereco", "libertada e", "proprio"}
    maus = []
    for ficheiro in sorted(NUCLEO.glob("*.py")):
        arvore = ast.parse(ficheiro.read_text())
        textos = [no.args[0] for no in ast.walk(arvore)
                  if isinstance(no, ast.Call) and no.args
                  and getattr(no.func, "id", "") == "L"]
        textos += [par.elts[0] for no in ast.walk(arvore)
                   if isinstance(no, ast.Dict) for par in no.values
                   if isinstance(par, ast.Tuple) and par.elts]
        for texto in textos:
            frase = " ".join(no.value for no in ast.walk(texto)
                             if isinstance(no, ast.Constant)
                             and isinstance(no.value, str))
            if sem & set(frase.lower().replace(".", " ").split()):
                maus.append((ficheiro.name, texto.lineno, frase[:60]))
    assert not maus


# ===========================================================================
#  Python: the input of the case that failed
# ===========================================================================

SOMA = "import sys\nprint(sum(int(x) for x in sys.stdin))\n"
ENTRADA = PyCase(stdin="1\n2\n30\n")


def test_ao_chumbar_mostra_se_a_entrada_toda():
    achado = python(SOMA, "print(1)", ENTRADA).findings[0]
    contexto, _, _ = achado.evidence.partition("esperado:")
    assert contexto == "entrada: '1\\n2\\n30\\n'\n"


@pytest.mark.parametrize("resposta", [
    "raise ValueError('x')", "import sys\nprint(33)\nsys.exit(3)",
    "import os\nos.abort()"])
def test_a_entrada_tambem_vai_com_os_outros_erros(resposta):
    achado = python(SOMA, resposta, ENTRADA).findings[0]
    assert "Entrada: '1\\n2\\n30\\n'" in achado.fix


def test_uma_entrada_enorme_corta_se():
    grande = PyCase(stdin="1\n" * 5000)
    prova = python(SOMA, "print(1)", grande).findings[0].evidence
    assert "e mais 9600 caracteres" in prova and len(prova) < 1500


def test_sem_entrada_nao_se_fala_dela():
    achado = python("print(1)", "print(2)").findings[0]
    assert "entrada" not in achado.evidence + achado.fix.lower()


def test_um_python_morto_por_um_sinal_nao_e_um_ciclo():
    achado = python("print(1)", "import os\nos.abort()").findings[0]
    assert "SIGABRT" in achado.title and "ciclo" not in achado.why


def test_a_long_file_shows_where_it_differs():
    """Above 400 characters the message shows the place, not the two texts.

    That line called a name that had moved to `corretor.py`, and no other test
    reached it: ruff did.
    """
    from ft42.core.shellex import _Side, _tree_diff

    quieto = runner.Result(0, "", "")
    certo = _Side(quieto, {"notas.txt": "a" * 300})
    aluno = _Side(quieto, {"notas.txt": "a" * 299 + "b"})
    (linha,) = _tree_diff(certo, aluno)
    assert "notas.txt" in linha and "300" in linha
    assert len(linha) < 300


def test_no_exercise_gives_an_answer_less_than_ten_seconds():
    """With eight busy processes on eight processors, the slowest reference
    took 2.7 s (exame/041-sandbox, which waits for 2) and the others 1.5 at
    most. A shorter limit refuses right answers on a busy machine."""
    prazos = {(e.id, getattr(caso, "timeout", pyex.CASE_TIMEOUT))
              for t in TRILHOS for e in t.carrega() for caso in e.cases}
    assert len({ident for ident, _ in prazos}) > 800
    assert {(ident, s) for ident, s in prazos if s < 10} == set()
