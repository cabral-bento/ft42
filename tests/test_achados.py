"""What a full traversal of the application found, so it does not come back.

The traversal opened every screen reachable from the start (922, in the three
languages and at 40, 80 and 120 columns), submitted to each of the 838
exercises the right answer and three wrong ones, ran every command-line
command, and mutated the exam references to see which changes the tests let
through. Each test here is a finding from that traversal.
"""

from __future__ import annotations

import pytest

from ft42.cli import main
from ft42.core import idioma


@pytest.fixture(autouse=True)
def lingua_inglesa(tmp_path, monkeypatch):
    """Like someone who never chose: everything in English."""
    from ft42 import app

    monkeypatch.setattr(app, "CONFIG", tmp_path / "nunca-escolhida")
    idioma.define("en")


def _corre(capsys, *args: str) -> tuple[int, str, str]:
    try:
        codigo = main(list(args))
    except SystemExit as saida:
        codigo = saida.code
    out, err = capsys.readouterr()
    return codigo, out, err


# ===========================================================================
#  The drawing: the code does not lose the asterisks
# ===========================================================================


@pytest.mark.parametrize("texto, esperado", [
    #: The pointer-arithmetic page showed «With a char , p + 1».
    ("With a `char *`, `p + 1` walks 1 byte. With an `int *`, 4.",
     "With a char *, p + 1 walks 1 byte. With an int *, 4."),
    ("a `*p` b", "a *p b"),
    ("`x * y`", "x * y"),
    ("`a*b*c`", "a*b*c"),
    #: Outside code, the emphasis still works.
    ("the *globbing* term", "the globbing term"),
    ("**bold** and `ls`", "bold and ls"),
    #: A loose asterisk in a sentence is not italics.
    ("2 * 3 * 4", "2 * 3 * 4"),
])
def test_o_codigo_fica_de_fora_da_enfase(texto, esperado):
    from ft42.ui.screen import Palette, inline

    assert inline(texto, Palette(enabled=False)) == esperado


def test_negrito_a_volta_de_codigo_continua_a_funcionar():
    from ft42.ui.screen import Palette, inline

    cor = Palette(enabled=True)
    saida = inline("**`ls`**", cor)
    assert "ls" in saida and "`" not in saida and "*" not in saida


def test_o_nome_do_aspecto_vem_na_lingua_activa():
    from ft42.ui.tema import rotulo

    assert rotulo("simples") == "simple"
    idioma.define("pt")
    assert rotulo("simples") == "simples"
    assert rotulo("nerd") == "nerd"


def test_a_linha_do_ficheiro_dobra_num_ecra_estreito(tmp_path):
    """`escreve o ficheiro palindromo_recursivo.c` went past 40 columns."""
    from ft42 import app
    from ft42.ui import screens
    from ft42.ui.screen import Canvas, Palette, display_width

    idioma.define("pt")
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="pt") as ctx:
        ecra = screens.Exercise(ctx.by_id["exame/017-palindromo_recursivo"])
        canvas = Canvas(Palette(enabled=False), width=40)
        ecra.draw(ctx, canvas)
    largas = [l for l in canvas.lines[:4] if display_width(l) > 40]
    assert largas == []


def test_exercicio_mal_configurado_nao_aparece_como_correcto(tmp_path):
    """With the reference not compiling, the screen said «✔ correct 0/0 cases»."""
    from ft42 import app
    from ft42.core.verdict import Fault, Finding, Report, Severity
    from ft42.ui import screens
    from ft42.ui.screen import Canvas, Palette

    relatorio = Report(target="x")
    relatorio.add(Finding(severity=Severity.BLOCKER, fault=Fault.EXERCISE,
                          title="The reference solution does not compile"))
    assert relatorio.ok and not relatorio.resolvido
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="en") as ctx:
        canvas = Canvas(Palette(enabled=False), width=80)
        screens._draw_report(ctx, canvas, relatorio)
    desenho = canvas.render()
    assert "correct" not in desenho
    assert "does not compile" in desenho


# ===========================================================================
#  The command line
# ===========================================================================


def test_um_valor_invalido_nao_e_um_comando_desconhecido(capsys):
    codigo, _, err = _corre(capsys, "language", "xx")
    assert codigo == 2
    assert "unknown command" not in err
    assert "'xx' is not one of the possible values: pt, en, fr" in err


def test_uma_opcao_global_mal_escrita_e_apontada(capsys):
    """`--lnag en` complained about the `en` command."""
    codigo, _, err = _corre(capsys, "--lnag", "en", "list")
    assert codigo == 2
    assert "unknown option '--lnag'" in err
    assert "did you mean --lang?" in err


def test_um_numero_invalido_vem_na_lingua_pedida(capsys):
    _, _, err = _corre(capsys, "--lang", "pt", "declare", "--level", "x")
    assert "invalid int value" not in err
    assert "'x' não serve para --level" in err


def test_o_rank_aceita_um_digito(capsys, monkeypatch):
    from ft42 import rendu

    #: The exam delegates to the drill's exam flow; `--rank 2` must reach it as
    #: the two-digit "02" the ids use.
    vistos = []
    monkeypatch.setattr(rendu, "cmd_rendu",
                        lambda ctx, args: vistos.append(args) or 0)
    codigo, out, err = _corre(capsys, "--no-clear", "exam", "--rank", "2",
                              "--minutes", "1")
    assert codigo == 0, err
    assert "no rank 2" not in out + err
    assert vistos and vistos[0].track == "exame" and vistos[0].rank == "02"


@pytest.mark.parametrize("pedido, conceito", [
    ("ponteiros", "ponteiro"),   # the original name, in Portuguese
    ("pointers", "ponteiro"),    # the name in English
    ("ponteiro", "ponteiro"),
    ("loops", "ciclo"),
    ("recursion", "recursao"),
])
def test_ler_encontra_pelo_nome_nas_duas_linguas(pedido, conceito, tmp_path):
    """In English, `ler ponteiros` opened pointer arithmetic."""
    from ft42 import app, cli
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="en") as ctx:
        achado, candidatos = cli.resolver_conceito(ctx, pedido)
    assert (achado, candidatos) == (conceito, [])


# ===========================================================================
#  The evaluators: a wrong answer cannot pass
# ===========================================================================


@pytest.fixture(scope="module")
def make_pack():
    from ft42.core.makepack import load_make_pack

    return {e.id: e for e in load_make_pack()}


@pytest.mark.parametrize("eid", ["make/011", "make/076", "make/149",
                                 "make/172", "make/184"])
def test_um_makefile_partido_nao_falha_pela_razao_certa(make_pack, eid):
    """In these, make has to fail — and a broken Makefile also fails.

    Only the exit code and the effect were compared; now the message that
    stopped it is compared too.
    """
    from ft42.core.makeex import MakeRunner

    for errado in ("all\n\techo sem dois pontos\n", "all:\n\t@echo nada\n"):
        relatorio = MakeRunner(make_pack[eid]).check(errado)
        assert not relatorio.resolvido, (eid, errado)


def test_a_razao_ignora_os_numeros_de_linha(make_pack):
    """The same rule on another line of the Makefile still passes."""
    from ft42.core.makeex import MakeRunner

    exercicio = make_pack["make/149"]
    noutro_sitio = "\n\n# o alvo mais abaixo\n" + exercicio.solution
    assert MakeRunner(exercicio).check(noutro_sitio).resolvido


def test_o_relatorio_do_make_vem_em_ingles(make_pack):
    from ft42.core.makeex import MakeRunner

    relatorio = MakeRunner(make_pack["make/011"]).check(
        "all\n\techo sem dois pontos\n")
    titulo = relatorio.sorted_findings()[0].title
    assert "step 1" in titulo and "passo" not in titulo
    assert MakeRunner(make_pack["make/011"]).check("  ").findings[0].title \
        == "empty Makefile"


@pytest.fixture(scope="module")
def chmod():
    from ft42.core.shellpack import load_shell_pack

    return {e.id: e for e in load_shell_pack()}["shell/023"]


@pytest.mark.parametrize("resposta, passa", [
    ("chmod +x correr.sh", True),
    ("chmod u+x correr.sh", True),
    ("chmod 755 correr.sh", True),
    ("echo errado", False),           # passed: the tree did not see permissions
    ("chmod -x correr.sh", False),
])
def test_dar_permissao_de_execucao_e_verificado(chmod, resposta, passa):
    from ft42.core.shellex import ShellRunner

    assert ShellRunner(chmod).check(resposta).resolvido is passa


@pytest.fixture(scope="module")
def exames():
    from ft42.core.cpack import load_c_pack

    return {e.id: e for e in load_c_pack()}


#: The rank 03 to 05 exercises that ran a single case with no arguments or
#: input. Each now has cases taken from the statement's examples.
TESTADOS_A_SERIO = (
    "exame/031-broken_gnl", "exame/031-filter", "exame/032-n_queens",
    "exame/032-permutations", "exame/032-powerset", "exame/032-rip",
    "exame/032-tsp", "exame/042-argo", "exame/042-vbc", "exame/052-bsq",
    "exame/052-life",
)


@pytest.mark.parametrize("eid", TESTADOS_A_SERIO)
def test_os_casos_tem_entrada(exames, eid):
    casos = exames[eid].cases
    assert len(casos) >= 5
    #: An empty-input case is welcome (GNL has one); what cannot come back is
    #: having **only** that one.
    assert sum(1 for c in casos if c.args or c.stdin) >= 4


@pytest.mark.parametrize("eid, mutacao", [
    #: Mutants that passed with the empty case and now have to be caught.
    ("exame/032-permutations", ("== 0", "!= 0")),
    ("exame/032-tsp", ("if (d < *min)", "if (d > *min)")),
    ("exame/042-vbc", ("valor *= fator(p);", "valor += fator(p);")),
    ("exame/031-filter", ("write(1, \"*\", 1)", "write(1, \"#\", 1)")),
])
def test_uma_referencia_alterada_e_apanhada(exames, eid, mutacao):
    from ft42.core.cex import CRunner

    exercicio = exames[eid]
    antes, depois = mutacao
    if antes not in exercicio.solution:
        pytest.skip(f"a referência de {eid} já não tem {antes!r}")
    mutante = exercicio.solution.replace(antes, depois, 1)
    assert not CRunner(exercicio).check(mutante).resolvido


def test_powerset_mostra_o_subconjunto_que_anula_o_alvo_zero(exames):
    """`./powerset 0 1 -1` has to give the empty line **and** `1 -1`; the
    imported reference had a shortcut that only gave the first."""
    import tempfile
    from pathlib import Path

    from ft42.core import runner

    exercicio = exames["exame/032-powerset"]
    with tempfile.TemporaryDirectory() as tmp:
        fonte = Path(tmp) / "powerset.c"
        fonte.write_text(exercicio.solution)
        binario = runner.compile_c([fonte], Path(tmp) / "p", cwd=Path(tmp))
        assert binario.ok, binario.log
        zero = runner.run([str(binario.binary), "0", "1", "-1"], timeout=10)
        nada = runner.run([str(binario.binary), "7", "3", "8", "2"], timeout=10)
    assert sorted(zero.stdout.splitlines()) == ["", "1 -1"]
    assert nada.stdout == ""


def _imprime(*linhas: str) -> str:
    corpo = "".join(f'\tprintf("%s\\n", "{l}");\n' for l in linhas)
    return "#include <stdio.h>\nint\tmain(void)\n{\n" + corpo + "\treturn (0);\n}\n"


@pytest.mark.parametrize("resposta, passa", [
    (("1 3 0 2", "2 0 3 1"), True),     # the same thing
    (("2 0 3 1", "1 3 0 2"), True),     # another order: the statement accepts it
    (("1 3 0 2",), False),              # a solution is missing
    (("1 3 0 2", "2 0 3 1", "1 3 0 2"), False),  # a repeated one
    (("1 3 0 2", "2 0 3 9"), False),    # a wrong one
])
def test_lines_compara_sem_ordem(resposta, passa):
    """n_queens, rip and powerset say «order does not matter»."""
    from ft42.core.cex import CCase, CExercise, CRunner

    exercicio = CExercise(
        id="x/1", title="t", level=2, statement="e" * 50,
        solution=_imprime("1 3 0 2", "2 0 3 1"), filename="x.c",
        given={}, cases=(CCase(compare=("lines", "status")),),
    )
    assert CRunner(exercicio).check(_imprime(*resposta)).resolvido is passa


def test_stdout_continua_a_exigir_a_ordem():
    from ft42.core.cex import CCase, CExercise, CRunner

    exercicio = CExercise(
        id="x/1", title="t", level=2, statement="e" * 50,
        solution=_imprime("a", "b"), filename="x.c",
        given={}, cases=(CCase(),),
    )
    assert not CRunner(exercicio).check(_imprime("b", "a")).resolvido
