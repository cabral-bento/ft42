"""Testes dos 50 exercícios de Makefile.

O mesmo contrato do pack de shell: cada referência passa o seu próprio teste,
as respostas erradas são apanhadas, e os conceitos ligam-se à escada.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.content import DEFAULT_PACKS, load_concepts  # noqa: E402
from ft42.core.curriculum import Curriculum, Learner, Level  # noqa: E402
from ft42.core.makeex import MakeRunner, _uses_spaces_for_indent  # noqa: E402
from ft42.core.makepack import (  # noqa: E402
    MakePackError,
    as_items,
    load_exercises,
    load_make_pack,
)


#: Carregado ao importar: o `parametrize` precisa do numero antes de a
#: fixture existir, e a suite tem de correr a referencia de **todos**.
PACK = load_make_pack()


@pytest.fixture(scope="module")
def pack():
    return PACK


@pytest.fixture(scope="module")
def curriculum(pack):
    from ft42.core.shellpack import as_items as shell_items, load_shell_pack

    return Curriculum.build(
        load_concepts(DEFAULT_PACKS / "curriculum.toml"),
        [*shell_items(load_shell_pack()), *as_items(pack)],
    )


# ===========================================================================
#  O pack está completo
# ===========================================================================


def test_o_pack_so_cresce(pack):
    """O alvo é 200 (docs/CONTEUDO.md); o que não pode regredir é o que já há."""
    assert len(pack) >= 50


def test_ids_sequenciais(pack):
    assert [e.id for e in pack] == [
        f"make/{n:03d}" for n in range(1, len(pack) + 1)
    ]


def test_dificuldade_nao_anda_para_tras(pack):
    niveis = [e.level for e in pack]
    assert niveis[0] == Level.INICIANTE
    assert all(a <= b for a, b in zip(niveis, niveis[1:]))


def test_nenhum_nivel_fica_com_um_exercicio_solitario(pack):
    """Derivado do conteúdo: era uma contagem exacta por nível, e cada lote
    novo obrigava a editar os números em vez de verificar a invariante."""
    from collections import Counter

    contagem = Counter(e.level for e in pack)
    assert Level.INICIANTE in contagem
    for nivel, quantos in contagem.items():
        assert quantos >= 4, f"nível {nivel.value}: só {quantos}"


def test_todos_tem_enunciado_solucao_explicacao_e_pistas(pack):
    for exercise in pack:
        assert len(exercise.statement.strip()) > 40, exercise.id
        assert exercise.solution.strip(), exercise.id
        assert len(exercise.explanation.strip()) > 80, \
            f"{exercise.id}: a solução sem explicação não ensina"
        assert exercise.hints, f"{exercise.id}: sem pistas"


def test_solucoes_usam_tab_nao_espacos(pack):
    """Um Makefile de referência indentado com espaços não funcionaria."""
    for exercise in pack:
        assert not _uses_spaces_for_indent(exercise.solution), exercise.id


# ===========================================================================
#  O oráculo está correcto
# ===========================================================================


@pytest.mark.parametrize("index", range(len(PACK)))
def test_referencia_passa(pack, index):
    exercise = pack[index]
    report = MakeRunner(exercise).check(exercise.solution)
    assert report.ok, (
        f"{exercise.id} ({exercise.title}): "
        + "; ".join(f"{f.title}: {f.why}" for f in report.findings)
    )
    assert report.passed_cases == report.total_cases


def test_makefile_vazio_e_recusado(pack):
    report = MakeRunner(pack[0]).check("   \n ")
    assert not report.ok
    assert "vazio" in report.findings[0].title.lower()


def test_indentacao_com_espacos_e_explicada(pack):
    """A mensagem do make — 'missing separator' — não ajuda nada."""
    report = MakeRunner(pack[0]).check("ola:\n    echo ola > ola.txt")
    assert not report.ok
    finding = report.findings[0]
    assert "espaços" in finding.title
    assert "TAB" in finding.why


def test_deteta_espacos_so_quando_nao_ha_tabs():
    assert _uses_spaces_for_indent("a:\n    cmd")
    assert not _uses_spaces_for_indent("a:\n\tcmd")
    # Um Makefile que mistura, mas com tabs nas receitas, funciona.
    assert not _uses_spaces_for_indent("a:\n\tcmd \\\n    continuado")
    assert not _uses_spaces_for_indent("VAR = 1\n\na:\n\tcmd")


# ===========================================================================
#  Erros típicos são apanhados, com a explicação certa
# ===========================================================================


def test_apanha_dependencia_em_falta(pack):
    """Sem dependência, o alvo nunca reage a uma alteração da fonte.

    É um erro silencioso: compila à primeira e depois ignora tudo.
    """
    exercise = next(e for e in pack if e.id == "make/004")
    report = MakeRunner(exercise).check(
        "programa:\n\tcc -Wall -Wextra -Werror main.c -o programa"
    )
    assert not report.ok
    finding = report.findings[0]
    assert "dependência" in finding.fix


def test_apanha_relink(pack):
    """O nome do alvo diferente do ficheiro criado é a causa número um.

    O exercício 004 é onde isto aparece isolado: o alvo chama-se `prog` mas a
    receita produz `programa`, por isso o make nunca o encontra e refaz sempre.
    """
    exercise = next(e for e in pack if e.id == "make/004")
    report = MakeRunner(exercise).check(
        "prog: main.c\n\tcc -Wall -Wextra -Werror main.c -o programa\n"
    )
    assert not report.ok
    assert any("relink" in f.title for f in report.findings), \
        [f.title for f in report.findings]


def test_apanha_objectos_em_falta(pack):
    """Compilar tudo de uma vez em vez de objectos separados é outro efeito."""
    exercise = next(e for e in pack if e.id == "make/022")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.c util.c\n"
        "\tcc -Wall -Wextra -Werror main.c util.c -o programa\n"
    )
    assert not report.ok


def test_apanha_recompilacao_a_mais(pack):
    """Cada .o deve depender apenas do seu .c."""
    exercise = next(e for e in pack if e.id == "make/015")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.o util.o\n\tcc main.o util.o -o programa\n\n"
        "main.o util.o: main.c util.c\n"
        "\tcc -Wall -Wextra -Werror -c main.c -o main.o\n"
        "\tcc -Wall -Wextra -Werror -c util.c -o util.o\n"
    )
    assert not report.ok


def test_apanha_phony_em_falta(pack):
    """Com um ficheiro chamado `clean`, a receita não corre sem .PHONY."""
    exercise = next(e for e in pack if e.id == "make/019")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.o\n\tcc main.o -o programa\n\n"
        "main.o: main.c\n\tcc -Wall -Wextra -Werror -c main.c -o main.o\n\n"
        "clean:\n\trm -f main.o\n"
    )
    assert not report.ok


def test_apanha_fclean_incompleto(pack):
    exercise = next(e for e in pack if e.id == "make/017")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.o util.o\n\tcc main.o util.o -o programa\n\n"
        "main.o: main.c\n\tcc -Wall -Wextra -Werror -c main.c -o main.o\n\n"
        "util.o: util.c\n\tcc -Wall -Wextra -Werror -c util.c -o util.o\n\n"
        "clean:\n\trm -f main.o util.o\n\n"
        "fclean: clean\n"
    )
    assert not report.ok
    assert any("apagou" in f.title or "efeito" in f.title for f in report.findings)


def test_apanha_ordem_dos_alvos(pack):
    """O primeiro alvo do ficheiro é o que `make` sozinho faz."""
    exercise = next(e for e in pack if e.id == "make/002")
    report = MakeRunner(exercise).check(
        "segundo:\n\techo b > b.txt\n\nprimeiro:\n\techo a > a.txt\n"
    )
    assert not report.ok


def test_aceita_solucao_alternativa_com_o_mesmo_efeito(pack):
    """Sem variáveis, mas o efeito é igual: tem de passar."""
    exercise = next(e for e in pack if e.id == "make/008")
    report = MakeRunner(exercise).check(
        "all: programa\n\n"
        "programa: main.c\n\tcc -Wall -Wextra -Werror main.c -o programa\n"
    )
    assert report.ok, "comparar o efeito tem de aceitar qualquer forma correcta"


# ===========================================================================
#  Integração com a escada
# ===========================================================================


def test_conceitos_existem(curriculum, pack):
    """Derivado do conteúdo: o currículo deste teste é construído com os itens
    de shell **e** de Makefile, e os dois trilhos crescem."""
    from ft42.core.shellpack import load_shell_pack

    assert len(curriculum.items) == len(pack) + len(load_shell_pack())


def test_os_cinquenta_sao_alcancaveis_por_ordem(curriculum, pack):
    """Fazendo-os de 1 a 50, cada um está destrancado quando chega a sua vez.

    O trilho de Makefile parte do `compilar`, que vem do trilho de shell, por
    isso declara-se esse primeiro — é o que a pessoa teria feito.
    """
    aprendiz = Learner(curriculum)
    aprendiz.declare("compilar")
    for exercise in pack:
        assert aprendiz.can_do(exercise.id), (
            f"{exercise.id} trancado quando chega a sua vez: "
            f"{aprendiz.why_locked(exercise.id)}"
        )
        aprendiz.record_pass(exercise.id)


def test_fazer_os_cinquenta_cobre_os_conceitos_de_make(curriculum, pack):
    aprendiz = Learner(curriculum)
    aprendiz.declare("compilar")
    aprendiz.declare("header")
    for exercise in pack:
        aprendiz.record_pass(exercise.id)

    esperados = {
        "make-alvo", "make-dependencia", "make-objetos", "make-limpeza",
        "make-phony", "makefile", "makefile-variaveis", "make-automaticas",
        "make-padrao", "make-recursivo", "biblioteca-estatica",
    }
    assert esperados <= aprendiz.mastered


def test_o_trilho_certo_avalia_o_exercicio(tmp_path):
    """Um exercício de Makefile tem de ser avaliado pelo MakeRunner."""
    from ft42 import app
    from ft42.core.makeex import MakeRunner as MR
    from ft42.core.shellex import ShellRunner as SR
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        assert isinstance(ctx.runner_for(ctx.by_id["make/001"]), MR)
        assert isinstance(ctx.runner_for(ctx.by_id["shell/001"]), SR)


# ===========================================================================
#  Erros de conteúdo
# ===========================================================================


def test_sem_casos(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 1\n'
        'statement = "s"\nsolution = "a:\\n\\ttrue"\n'
    )
    with pytest.raises(MakePackError, match="pelo menos um"):
        load_exercises(path)


def test_sem_solucao(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 1\n'
        'statement = "s"\n[[exercise.case]]\n'
    )
    with pytest.raises(MakePackError, match="falta 'solution'"):
        load_exercises(path)


def test_comparacao_desconhecida(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 1\n'
        'statement = "s"\nsolution = "a:\\n\\ttrue"\n'
        '[[exercise.case]]\ncompare = ["telepatia"]\n'
    )
    with pytest.raises(MakePackError, match="não sei comparar"):
        load_exercises(path)


def test_erro_identifica_o_exercicio(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/9"\ntitle = "T"\nlevel = 99\n'
        'statement = "s"\nsolution = "a:\\n\\ttrue"\n[[exercise.case]]\n'
    )
    with pytest.raises(MakePackError, match="exercício 'x/9'"):
        load_exercises(path)
