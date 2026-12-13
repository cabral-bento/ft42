"""O que uma travessia completa da aplicação encontrou, para não voltar.

A travessia abriu todos os ecrãs alcançáveis a partir do início (922, nas três
línguas e em 40, 80 e 120 colunas), submeteu a cada um dos 788 exercícios a
resposta certa e três erradas, correu cada comando da linha de comandos, e
mutou as referências de exame para ver que alterações os testes deixavam
passar. Cada teste aqui é um achado dessa travessia.
"""

from __future__ import annotations

import pytest

from ft42.cli import main
from ft42.core import idioma


@pytest.fixture(autouse=True)
def lingua_inglesa(tmp_path, monkeypatch):
    """Como quem nunca escolheu: tudo em inglês."""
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
#  O desenho: o código não perde os asteriscos
# ===========================================================================


@pytest.mark.parametrize("texto, esperado", [
    #: A página da aritmética de ponteiros mostrava «With a char , p + 1».
    ("With a `char *`, `p + 1` walks 1 byte. With an `int *`, 4.",
     "With a char *, p + 1 walks 1 byte. With an int *, 4."),
    ("a `*p` b", "a *p b"),
    ("`x * y`", "x * y"),
    ("`a*b*c`", "a*b*c"),
    #: Fora do código a ênfase continua a funcionar.
    ("the *globbing* term", "the globbing term"),
    ("**bold** and `ls`", "bold and ls"),
    #: Um asterisco solto numa frase não é itálico.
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
    """`escreve o ficheiro palindromo_recursivo.c` passava das 40 colunas."""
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
    """Com a referência a não compilar, o ecrã dizia «✔ correct 0/0 cases»."""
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
#  A linha de comandos
# ===========================================================================


def test_um_valor_invalido_nao_e_um_comando_desconhecido(capsys):
    codigo, _, err = _corre(capsys, "lingua", "xx")
    assert codigo == 2
    assert "unknown command" not in err
    assert "'xx' is not one of the possible values: pt, en, fr" in err


def test_uma_opcao_global_mal_escrita_e_apontada(capsys):
    """`--lnag en` queixava-se do comando `en`."""
    codigo, _, err = _corre(capsys, "--lnag", "en", "list")
    assert codigo == 2
    assert "unknown option '--lnag'" in err
    assert "did you mean --lang?" in err


def test_um_numero_invalido_vem_na_lingua_pedida(capsys):
    _, _, err = _corre(capsys, "--lang", "pt", "declarar", "--nivel", "x")
    assert "invalid int value" not in err
    assert "'x' não serve para --nivel" in err


def test_o_rank_aceita_um_digito(capsys, monkeypatch):
    from ft42 import app, cli

    vistos = []
    monkeypatch.setattr(app, "run", lambda ctx, ecra, **_: vistos.append(ecra) or 0)
    codigo, out, err = _corre(capsys, "--no-clear", "exame", "--rank", "2",
                              "--minutos", "1")
    assert codigo == 0, err
    assert "no rank 2" not in out + err
    assert vistos and vistos[0].name == "exame/02"


@pytest.mark.parametrize("pedido, conceito", [
    ("ponteiros", "ponteiro"),   # o nome original, em português
    ("pointers", "ponteiro"),    # o nome em inglês
    ("ponteiro", "ponteiro"),
    ("loops", "ciclo"),
    ("recursion", "recursao"),
])
def test_ler_encontra_pelo_nome_nas_duas_linguas(pedido, conceito, tmp_path):
    """Em inglês, `ler ponteiros` abria a aritmética de ponteiros."""
    from ft42 import app, cli
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="en") as ctx:
        achado, candidatos = cli.resolver_conceito(ctx, pedido)
    assert (achado, candidatos) == (conceito, [])


# ===========================================================================
#  Os avaliadores: uma resposta errada não pode passar
# ===========================================================================


@pytest.fixture(scope="module")
def make_pack():
    from ft42.core.makepack import load_make_pack

    return {e.id: e for e in load_make_pack()}


@pytest.mark.parametrize("eid", ["make/011", "make/076", "make/149",
                                 "make/172", "make/184"])
def test_um_makefile_partido_nao_falha_pela_razao_certa(make_pack, eid):
    """Nestes o make tem de falhar — e um Makefile partido também falha.

    Só se comparava o código de saída e o efeito; agora compara-se a
    mensagem que o fez parar.
    """
    from ft42.core.makeex import MakeRunner

    for errado in ("all\n\techo sem dois pontos\n", "all:\n\t@echo nada\n"):
        relatorio = MakeRunner(make_pack[eid]).check(errado)
        assert not relatorio.resolvido, (eid, errado)


def test_a_razao_ignora_os_numeros_de_linha(make_pack):
    """A mesma regra noutra linha do Makefile continua a passar."""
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
    ("echo errado", False),           # passava: a árvore não via permissões
    ("chmod -x correr.sh", False),
])
def test_dar_permissao_de_execucao_e_verificado(chmod, resposta, passa):
    from ft42.core.shellex import ShellRunner

    assert ShellRunner(chmod).check(resposta).resolvido is passa


@pytest.fixture(scope="module")
def exames():
    from ft42.core.cpack import load_c_pack

    return {e.id: e for e in load_c_pack()}


#: Os exercícios dos ranks 03 a 05 que corriam um único caso sem argumentos
#: nem entrada. Cada um tem agora casos tirados dos exemplos do enunciado.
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
    #: Um caso de entrada vazia é bem-vindo (o GNL tem um); o que não pode
    #: voltar é **só** haver esse.
    assert sum(1 for c in casos if c.args or c.stdin) >= 4


@pytest.mark.parametrize("eid, mutacao", [
    #: Mutantes que passavam com o caso vazio e agora têm de ser apanhados.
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
    """`./powerset 0 1 -1` tem de dar a linha vazia **e** `1 -1`; a
    referência importada tinha um atalho que só dava a primeira."""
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
    (("1 3 0 2", "2 0 3 1"), True),     # a mesma coisa
    (("2 0 3 1", "1 3 0 2"), True),     # outra ordem: o enunciado aceita
    (("1 3 0 2",), False),              # falta uma solução
    (("1 3 0 2", "2 0 3 1", "1 3 0 2"), False),  # uma repetida
    (("1 3 0 2", "2 0 3 9"), False),    # uma errada
])
def test_lines_compara_sem_ordem(resposta, passa):
    """O n_queens, o rip e o powerset dizem «a ordem não importa»."""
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
