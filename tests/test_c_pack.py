"""Testes dos exercícios de exame importados do 42_examshell.

O que se importou foram os **argumentos** de teste: centenas de casos pensados
por quem escreveu os exercícios, e a única coisa difícil de recriar. O
`tester.sh` original foi descartado, porque era precisamente a parte errada — não
verificava a compilação, descartava o stderr e não distinguia um crash de um
output vazio.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.cex import CCase, CExercise, CRunner, external_symbols  # noqa: E402
from ft42.core.cpack import CPackError, as_items, load_c_pack, load_exercises  # noqa: E402
from ft42.core.curriculum import Level  # noqa: E402
from ft42.ui.screen import Palette  # noqa: E402


#  Carregado ao nível do módulo porque os testes parametrizados precisam do
#  tamanho do pack **antes** de as fixtures existirem. É também o que impede
#  que uma contagem fique escrita à mão e desactualizada quando o trilho
#  cresce: aconteceu, e os testes passaram a contar 70 exercícios durante
#  horas em que já eram 164.
PACK = load_c_pack()


@pytest.fixture(scope="module")
def pack():
    return PACK


@pytest.fixture(scope="module")
def strlen(pack):
    return next(e for e in pack if e.id.endswith("ft_strlen"))


# ===========================================================================
#  O pack importou bem
# ===========================================================================


def test_tem_exercicios_dos_dois_lados(pack):
    """Os importados dos exames e os do rank 01, escritos para o ft42."""
    importados = [e for e in pack if not e.id.startswith("exame/01")]
    proprios = [e for e in pack if e.id.startswith("exame/01")]
    assert len(importados) == 70, "os 70 importados do 42_examshell"
    assert len(proprios) >= 60, f"só {len(proprios)} no rank 01"
    assert len(pack) == len(importados) + len(proprios)


def test_centenas_de_casos(pack):
    total = sum(len(e.cases) for e in pack)
    assert total >= 400, f"só {total} casos — a importação perdeu argumentos"


def test_todos_tem_enunciado_e_referencia(pack):
    for exercise in pack:
        assert len(exercise.statement.strip()) > 40, exercise.id
        assert exercise.solution.strip(), exercise.id
        assert exercise.filename.endswith(".c"), exercise.id


def test_cobre_os_cinco_ranks(pack):
    ids = {e.id.split("/")[1][:2] for e in pack}
    assert {"02", "03", "04", "05", "06"} <= ids
    assert "01" in ids, "o rank 01 são os fundamentos que os exames pressupõem"


def test_niveis_sao_validos(pack):
    for exercise in pack:
        assert Level.BASE <= exercise.level <= Level.PERITO, exercise.id


def test_os_que_dao_main_tem_main(pack):
    com_main = [e for e in pack if e.has_main]
    assert com_main, "nenhum exercício traz main.c — a importação falhou"
    for exercise in com_main:
        # O main.c dos exames usa `int\tmain(void)`, com tab.
        assert "main(" in exercise.given["main.c"], exercise.id


# ===========================================================================
#  O oráculo está correcto
# ===========================================================================


@pytest.mark.parametrize("index", range(len(PACK)))
def test_referencia_passa(pack, index):
    """O teste que importa: a referência passa o seu próprio teste.

    Se falhar, o exercício reprova quem acerta.
    """
    exercise = pack[index]
    report = CRunner(exercise).check(exercise.solution)
    #: `resolvido` e não `ok`. O `ok` só diz que nada culpa o aluno — e uma
    #: referência que não compila não culpa ninguém: o broken_gnl (que tinha
    #: como referência o ficheiro partido) e o tsp (que tinha o esqueleto)
    #: passavam este teste há meses com «0/0 casos».
    assert report.resolvido and report.total_cases, (
        f"{exercise.id}: "
        + "; ".join(f"{f.title}: {f.why}" for f in report.findings)
    )


def test_ficheiro_vazio_e_recusado(strlen):
    report = CRunner(strlen).check("  \n ")
    assert not report.ok
    assert "vazio" in report.findings[0].title.lower()


def test_codigo_que_nao_compila(strlen):
    report = CRunner(strlen).check("int ft_strlen(char *s) { int i\n return 0; }")
    assert not report.ok
    finding = report.findings[0]
    assert "não compila" in finding.title
    assert finding.fault.blames_student
    assert "error" in finding.evidence.lower()


def test_bug_de_logica(strlen):
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i++;return (i + 1);}"
    )
    assert not report.ok
    assert "saída diferente" in report.findings[0].title


def test_segfault_e_reportado_como_crash(strlen):
    """No examshell um segfault aparecia como output vazio."""
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int *p;(void)s;p = 0;return (*p);}"
    )
    assert not report.ok
    finding = report.findings[0]
    assert "SIGSEGV" in finding.title
    assert "sanitize" in finding.fix


def test_ciclo_infinito_e_reportado(strlen):
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i=i;return (i);}"
    )
    assert not report.ok
    assert "não terminou" in report.findings[0].title


def test_resposta_correcta_passa(strlen):
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i++;return (i);}"
    )
    assert report.ok
    assert report.passed_cases == report.total_cases


# ===========================================================================
#  Funções proibidas
# ===========================================================================


def test_allowed_vazio_significa_nenhuma(strlen):
    """`Allowed functions:` sem nada é o caso mais estrito, não o mais solto.

    A primeira versão tratava a lista vazia como "sem verificação", o que
    deixava passar um `return (strlen(s));` dentro do `ft_strlen`.
    """
    assert strlen.allowed == ()
    report = CRunner(strlen).check(
        '#include <string.h>\nint\tft_strlen(char *s)'
        '{return ((int)strlen(s));}\n'
    )
    assert not report.ok
    finding = report.findings[0]
    assert "não permitida" in finding.title
    assert "strlen" in finding.title


def test_allowed_ausente_nao_verifica():
    exercise = CExercise(
        id="x/1", title="t", level=2, statement="e" * 50,
        solution="int main(void){return (0);}", filename="x.c",
        given={}, cases=(CCase(),),
    )
    assert exercise.allowed is None
    assert CRunner(exercise).check("int main(void){return (0);}").ok


def test_substituicao_do_compilador_nao_e_acusacao(pack):
    """O compilador torna `printf("x\\n")` em `puts`, e `printf("%c")` em
    `putchar`. Acusar o aluno de usar `puts` quando ele escreveu `printf` é
    acusá-lo de algo que não fez — e era isso que acontecia em 10 dos 70."""
    candidatos = [
        e for e in pack
        if e.allowed and "printf" in e.allowed
    ]
    assert candidatos, "nenhum exercício permite printf — teste inútil"
    for exercise in candidatos[:3]:
        report = CRunner(exercise).check(exercise.solution)
        assert report.ok, exercise.id


def test_nm_le_os_simbolos_externos(tmp_path):
    from ft42.core import runner

    fonte = tmp_path / "a.c"
    fonte.write_text('#include <string.h>\nint f(char *s){return ((int)strlen(s));}\n')
    objeto = tmp_path / "a.o"
    assert runner.compile_c([fonte], objeto, cwd=tmp_path,
                            extra_flags=["-c"]).ok
    assert "strlen" in external_symbols(objeto)


# ===========================================================================
#  Integração
# ===========================================================================


def test_o_trilho_certo_avalia(tmp_path):
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        exercise = next(e for e in ctx.exame)
        assert isinstance(ctx.runner_for(exercise), CRunner)
        #: Derivado dos trilhos. Um 170 fixo aqui obrigava a editar o teste
        #: sempre que um trilho novo entrasse, em vez de verificar a
        #: invariante: tudo o que está nos packs está na aplicação.
        assert len(ctx.exercises) == sum(
            len(ctx.track(nome)) for nome, _, _ in app.TRACK_SPECS
        )


def test_entram_na_escada(tmp_path):
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        assert len(ctx.curriculum.items) == len(ctx.exercises)


def test_cada_exame_tem_pagina_de_biblioteca(tmp_path):
    from ft42 import app

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        sem = [e.id for e in ctx.exame if ctx.page_concept(e) is None]
    assert sem == [], f"exames sem página associada: {sem}"


# ===========================================================================
#  Erros de conteúdo
# ===========================================================================


def test_sem_casos(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 2\n'
        'statement = "s"\nsolution = "c"\nfilename = "x.c"\n'
    )
    with pytest.raises(CPackError, match="pelo menos um"):
        load_exercises(path)


def test_filename_tem_de_ser_c(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 2\n'
        'statement = "s"\nsolution = "c"\nfilename = "x.txt"\n'
        '[[exercise.case]]\n'
    )
    with pytest.raises(CPackError, match="acabar em .c"):
        load_exercises(path)


def test_erro_identifica_o_exercicio(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/9"\ntitle = "T"\nlevel = 99\n'
        'statement = "s"\nsolution = "c"\nfilename = "x.c"\n'
        '[[exercise.case]]\n'
    )
    with pytest.raises(CPackError, match="exercício 'x/9'"):
        load_exercises(path)


def test_as_items_converte(pack):
    items = as_items(pack)
    assert len(items) == len(pack)
    assert all(i.kind == "exercise" for i in items)


def test_os_tres_trilhos_sao_percorriveis_de_ponta_a_ponta():
    """O teste que apanhou a falha estrutural.

    Os exames exigiam conceitos de C que **nenhum** trilho ensinava, por isso
    ficavam trancados para sempre. E o trilho de Makefile exigia `compilar`, que
    também ninguém ensinava — os testes de cada pack mascaravam-no porque
    declaravam o conceito antes de começar.

    Este parte só de "abri o terminal", como alguém que acaba de chegar.
    """
    from ft42.core.content import DEFAULT_PACKS, load_concepts
    from ft42.core.curriculum import Curriculum, Learner
    from ft42.core.makepack import as_items as make_items, load_make_pack
    from ft42.core.shellpack import as_items as shell_items, load_shell_pack

    shell, make, exame = load_shell_pack(), load_make_pack(), load_c_pack()
    curriculum = Curriculum.build(
        load_concepts(DEFAULT_PACKS / "curriculum.toml"),
        [*shell_items(shell), *make_items(make), *as_items(exame)],
    )

    aprendiz = Learner(curriculum)
    aprendiz.declare("terminal")
    for pack in (shell, make, exame):
        for exercise in pack:
            assert aprendiz.can_do(exercise.id), (
                f"{exercise.id} trancado quando chega a sua vez: "
                f"{aprendiz.why_locked(exercise.id)}"
            )
            aprendiz.record_pass(exercise.id)


def test_fazer_tudo_cobre_os_conceitos_de_c():
    from ft42.core.content import DEFAULT_PACKS, load_concepts
    from ft42.core.curriculum import Curriculum, Learner
    from ft42.core.makepack import as_items as make_items, load_make_pack
    from ft42.core.shellpack import as_items as shell_items, load_shell_pack

    shell, make, exame = load_shell_pack(), load_make_pack(), load_c_pack()
    curriculum = Curriculum.build(
        load_concepts(DEFAULT_PACKS / "curriculum.toml"),
        [*shell_items(shell), *make_items(make), *as_items(exame)],
    )
    aprendiz = Learner(curriculum)
    aprendiz.declare("terminal")
    for exercise in (*shell, *make, *exame):
        aprendiz.record_pass(exercise.id)

    esperados = {
        "compilar", "main", "tipos", "ciclo", "condicao", "funcao",
        "array", "string", "ponteiro", "malloc", "stack-heap",
    }
    assert esperados <= aprendiz.mastered


# ===========================================================================
#  Memory safety nos exames
# ===========================================================================


def test_o_malloc_sem_o_mais_um_e_apanhado(pack):
    """O bug nº1 do libft e dos exames, e era invisível.

    `malloc(strlen(s))` sem o `+1` dá a **saída certa** — o `'\\0'` escrito no
    byte a mais quase sempre pertence a outra coisa do mesmo programa — e não
    rebenta. Passava os 17 casos do `ft_strdup` sem uma única queixa.

    Na moulinette, esse byte pertence a outra coisa.
    """
    strdup = next(e for e in pack if e.id.endswith("021-ft_strdup"))
    report = CRunner(strdup).check(
        "#include <stdlib.h>\n\n"
        "char\t*ft_strdup(char *src)\n{\n\tchar\t*copia;\n\tint\t\ti;\n\n"
        "\ti = 0;\n\twhile (src[i])\n\t\ti++;\n"
        "\tcopia = malloc(sizeof(char) * i);\n"  # falta o + 1
        "\tif (!copia)\n\t\treturn (0);\n\ti = 0;\n\twhile (src[i])\n\t{\n"
        "\t\tcopia[i] = src[i];\n\t\ti++;\n\t}\n\tcopia[i] = '\\0';\n"
        "\treturn (copia);\n}\n"
    )
    assert not report.ok
    achado = report.findings[0]
    assert "heap-buffer-overflow" in achado.title
    assert achado.fault.blames_student
    assert achado.counts_against_student
    assert achado.evidence


def test_o_sanitizer_so_corre_depois_de_os_casos_passarem(pack):
    """Não vale correr o sanitizer sobre código que já se sabe que dá a saída
    errada: a primeira mensagem tem de ser a que importa."""
    strlen = next(e for e in pack if e.id.endswith("ft_strlen"))
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i++;return (i + 1);}"
    )
    assert not report.ok
    assert "saída diferente" in report.findings[0].title
    assert not any("memoria" in f.title.lower() for f in report.findings)


def test_a_passagem_do_sanitizer_existe():
    import inspect

    from ft42.core.cex import CRunner as R

    assert "sanitizer_works" in inspect.getsource(R._check_memory), \
        "sem a libasan, não se inventa um veredicto"
    corpo = inspect.getsource(R._memory_findings)
    assert "sanitize=True" in corpo
    assert "findings_from_memory_output" in corpo


def test_nao_compilar_com_sanitizer_nao_acusa_ninguem(pack, monkeypatch):
    """A compilação normal já passou e os casos já correram: se o build com
    sanitizer falhar, o problema é do ambiente, não do aluno."""
    from ft42.core import cex

    original = cex.runner.compile_c
    chamadas = {"n": 0}

    def falha_no_segundo(*args, **kwargs):
        if kwargs.get("sanitize"):
            chamadas["n"] += 1
            return cex.runner.Compilation(
                ok=False, log="sem libasan", binary=None, command=[])
        return original(*args, **kwargs)

    monkeypatch.setattr(cex.runner, "compile_c", falha_no_segundo)
    strlen = next(e for e in pack if e.id.endswith("ft_strlen"))
    report = CRunner(strlen).check(
        "int\tft_strlen(char *s){int i;i=0;while(s[i])i++;return (i);}"
    )
    assert report.ok
    assert chamadas["n"] >= 1, "a passagem do sanitizer nem foi tentada"


def test_os_ficheiros_dados_entram_como_harness(pack):
    """O `main.c` do exercício e a resposta vivem na mesma pasta.

    Distinguem-se pelo **nome do ficheiro**, senão um frame do `main.c` do
    enunciado seria atribuído ao aluno — e foi o que aconteceu com o `ft_split`
    e o `sandbox`.
    """
    import inspect

    from ft42.core.cex import CRunner as R

    fonte = inspect.getsource(R._memory_findings)
    assert "harness_files=list(self.exercise.given or {})" in fonte


def test_a_passagem_do_sanitizer_e_diferencial():
    """Um achado que a referência também produz é da natureza do exercício.

    Dois casos reais, dos 70: o `main.c` do `ft_split` lê além do array que
    recebe, e o `sandbox` rebenta **de propósito**, porque o exercício é
    detectar que uma função rebenta. Ambos reprovavam a própria referência.

    É o mesmo princípio do resto do ft42: nunca uma expectativa escrita à mão,
    sempre a diferença contra uma referência no mesmo ambiente.
    """
    import inspect

    from ft42.core.cex import CRunner as R

    fonte = inspect.getsource(R._check_memory)
    assert "_memory_titles" in fonte
    assert "da_referencia" in fonte


@pytest.mark.parametrize("alvo", ["023-ft_split", "041-sandbox"])
def test_as_duas_referencias_que_o_sanitizer_reprovava(pack, alvo):
    exercise = next(e for e in pack if e.id.endswith(alvo))
    report = CRunner(exercise).check(exercise.solution)
    assert report.ok, [f"{f.title}: {f.evidence[:200]}" for f in report.findings]


def test_o_main_do_exercicio_e_sempre_do_harness():
    """O `main.c` do enunciado e a resposta vivem na mesma pasta, por isso a
    classificação por diretório punha os dois como código do aluno."""
    from pathlib import Path

    from ft42.core.attribution import Attributor
    from ft42.core.verdict import Fault

    a = Attributor(
        student_roots=[Path("/tmp/x")],
        student_files=["ft_split.c"],
        harness_files=["main.c"],
    )
    assert a.classify_path("/tmp/x/main.c:28") is Fault.HARNESS
    assert a.classify_path("/tmp/x/ft_split.c:12") is Fault.STUDENT


def test_a_referencia_so_corre_sob_sanitizer_se_houver_o_que_subtrair():
    """Nada para subtrair, nada a correr.

    Correr a referência sob sanitizer **sempre** duplicava o custo, e o caso
    comum — código limpo — não precisa dela. A suíte inteira ia de 200s para
    800s por causa disto.
    """
    import inspect

    from ft42.core.cex import CRunner as R

    fonte = inspect.getsource(R._check_memory)
    #: O lado do aluno primeiro, e a saída antecipada antes da referência.
    assert fonte.index("do_aluno = self._memory_findings") < \
        fonte.index("da_referencia = self._memory_titles")
    assert "if not do_aluno:" in fonte
