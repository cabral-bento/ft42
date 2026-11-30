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


@pytest.fixture(scope="module")
def pack():
    return load_c_pack()


@pytest.fixture(scope="module")
def strlen(pack):
    return next(e for e in pack if e.id.endswith("ft_strlen"))


# ===========================================================================
#  O pack importou bem
# ===========================================================================


def test_setenta_exercicios(pack):
    assert len(pack) == 70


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


@pytest.mark.parametrize("index", range(70))
def test_referencia_passa(pack, index):
    """O teste que importa: a referência passa o seu próprio teste.

    Se falhar, o exercício reprova quem acerta.
    """
    exercise = pack[index]
    report = CRunner(exercise).check(exercise.solution)
    assert report.ok, (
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
