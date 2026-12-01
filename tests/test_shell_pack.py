"""Testes dos 50 exercícios de shell.

Três coisas têm de ser verdade para o pack ser utilizável:

1. cada solução de referência passa o seu próprio teste — senão o oráculo está
   errado e o aluno é reprovado por acertar;
2. respostas erradas são detectadas — senão o exercício não ensina nada;
3. os conceitos referidos existem no currículo — senão a progressão não liga.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.content import load_concepts, DEFAULT_PACKS  # noqa: E402
from ft42.core.curriculum import Curriculum, Learner, Level  # noqa: E402
from ft42.core.progress import Progress  # noqa: E402
from ft42.core.shellex import ShellRunner, guidance_for  # noqa: E402
from ft42.core.shellpack import (  # noqa: E402
    ShellPackError,
    as_items,
    load_exercises,
    load_shell_pack,
)


#: Carregado ao importar, porque o `parametrize` precisa do número **antes**
#: de a fixture existir: a suite tem de correr a referência de **todos** os
#: exercícios, não dos primeiros N. Era um `range(50)` escrito à mão, e com o
#: pack a crescer isso deixaria os novos sem oráculo verificado.
PACK = load_shell_pack()


@pytest.fixture(scope="module")
def pack():
    return PACK


@pytest.fixture(scope="module")
def curriculum(pack):
    return Curriculum.build(
        load_concepts(DEFAULT_PACKS / "curriculum.toml"), as_items(pack)
    )


# ===========================================================================
#  O pack está completo e bem formado
# ===========================================================================


def test_o_pack_so_cresce(pack):
    """O alvo é 200 (docs/CONTEUDO.md). O que não pode regredir é o que já
    existe."""
    assert len(pack) >= 80


def test_ids_sequenciais_sem_falhas(pack):
    """Derivado do tamanho: um lote novo entra no fim e o teste acompanha."""
    assert [e.id for e in pack] == [
        f"shell/{n:03d}" for n in range(1, len(pack) + 1)
    ]


def test_sobe_do_zero_sem_andar_para_tras(pack):
    niveis = [e.level for e in pack]
    assert niveis[0] == Level.ZERO
    # Monótono: um exercício nunca é mais fácil que o anterior.
    assert all(a <= b for a, b in zip(niveis, niveis[1:])), \
        "a dificuldade anda para trás a meio do pack"


def test_nenhum_nivel_fica_com_um_exercicio_solitario(pack):
    """Derivado do conteúdo: cada nível que existe tem substância.

    Era uma contagem exacta por nível, escrita à mão — e cada lote novo
    obrigava a editar quatro números em vez de verificar uma invariante.
    """
    from collections import Counter
    contagem = Counter(e.level for e in pack)
    assert Level.ZERO in contagem
    for nivel, quantos in contagem.items():
        assert quantos >= 4, f"nível {nivel.value}: só {quantos}"


def test_todos_tem_enunciado_solucao_e_explicacao(pack):
    for exercise in pack:
        assert len(exercise.statement.strip()) > 40, f"{exercise.id}: enunciado curto"
        assert exercise.solution.strip(), f"{exercise.id}: sem solução"
        assert len(exercise.explanation.strip()) > 80, \
            f"{exercise.id}: explicação curta — a solução sem explicação não ensina"


def test_todos_tem_pistas_progressivas(pack):
    """A primeira falha dá uma pista vaga, não a resposta."""
    sem_pistas = [e.id for e in pack if not e.hints]
    assert sem_pistas == [], f"sem pistas: {sem_pistas}"


def test_cada_exercicio_tem_pelo_menos_um_caso(pack):
    for exercise in pack:
        assert exercise.cases, exercise.id


# ===========================================================================
#  O oráculo está correcto
# ===========================================================================


@pytest.mark.parametrize("index", range(len(PACK)))
def test_solucao_de_referencia_passa(pack, index):
    """O teste mais importante do pack.

    Se a referência falhar o seu próprio teste, o exercício reprova quem acerta —
    e era exactamente esse o falso FAIL que medimos na francinette.
    """
    exercise = pack[index]
    report = ShellRunner(exercise).check(exercise.solution)
    assert report.ok, (
        f"{exercise.id} ({exercise.title}): "
        + "; ".join(f"{f.title}: {f.why}" for f in report.findings)
    )
    assert report.passed_cases == report.total_cases


def test_resposta_vazia_e_recusada(pack):
    report = ShellRunner(pack[0]).check("   \n  ")
    assert not report.ok
    assert "vazia" in report.findings[0].title.lower()


@pytest.mark.parametrize(
    "exercise_id,errada",
    [
        ("shell/001", "ls"),                    # comando errado
        ("shell/003", "ls"),                    # falta o -a
        ("shell/005", "ls poema.txt"),          # lista em vez de mostrar
        ("shell/006", "touch trabalhos"),       # ficheiro em vez de pasta
        ("shell/010", "rm manter.txt"),         # apaga o ficheiro errado
        ("shell/011", "rm temporario"),         # falta o -r
        ("shell/014", "echo 'primeira linha'"),  # esquece a redireção
        ("shell/015", "echo 'segunda linha' > registo.txt"),  # > em vez de >>
        ("shell/017", "wc -l lista.txt"),       # imprime o nome também
        ("shell/019", "head -5 numeros.txt"),   # número errado de linhas
        ("shell/022", "uniq votos.txt"),        # falta ordenar antes
        ("shell/029", "grep '#' config.txt"),   # não inverte
        ("shell/037", "sed 's/acucar/mel/' receita.txt"),  # falta o g
        ("shell/039", "sort acessos.txt | uniq -c"),  # falta ordenar pela contagem
    ],
)
def test_resposta_errada_e_detectada(pack, exercise_id, errada):
    exercise = next(e for e in pack if e.id == exercise_id)
    report = ShellRunner(exercise).check(errada)
    assert not report.ok, f"{exercise_id} aceitou a resposta errada {errada!r}"


@pytest.mark.parametrize(
    "exercise_id,alternativa",
    [
        ("shell/005", "cat < poema.txt"),       # outra forma de mostrar
        ("shell/017", "cat lista.txt | wc -l"),  # pipe em vez de redireção
        ("shell/018", "ls -1 | wc -l"),          # -1 explícito
        ("shell/027", "grep 'aprovado' alunos.txt"),  # com aspas
    ],
)
def test_resposta_alternativa_correcta_e_aceita(pack, exercise_id, alternativa):
    """Não há uma só forma certa de resolver um problema em shell.

    Comparar com o oráculo em vez de com texto fixo é o que permite aceitar
    qualquer resposta que produza o mesmo efeito.
    """
    exercise = next(e for e in pack if e.id == exercise_id)
    report = ShellRunner(exercise).check(alternativa)
    assert report.ok, (
        f"{exercise_id} recusou a resposta válida {alternativa!r}: "
        + "; ".join(f.why for f in report.findings)
    )


# ===========================================================================
#  Integração com a escada de progressão
# ===========================================================================


def test_conceitos_referidos_existem(curriculum):
    """Validado ao construir o currículo; prende-se aqui explicitamente."""
    assert len(curriculum.items) == len(PACK)


def test_quem_nao_sabe_nada_ve_so_o_primeiro(curriculum):
    aprendiz = Learner(curriculum)
    aprendiz.declare("terminal")  # abriu o terminal, nada mais
    passos = [i.id for i in aprendiz.next_steps(limit=50, kind="exercise")]
    assert passos[0] == "shell/001"
    assert "shell/050" not in passos


def test_os_cinquenta_sao_alcancaveis_por_ordem(curriculum, pack):
    """Fazendo-os de 1 a 50, cada um está desbloqueado quando chega a sua vez.

    Se falhar, há um exercício que exige um conceito que nenhum anterior ensina —
    e o aluno ficava preso sem saber porquê.
    """
    aprendiz = Learner(curriculum)
    aprendiz.declare("terminal")
    for exercise in pack:
        assert aprendiz.can_do(exercise.id), (
            f"{exercise.id} está trancado quando chega a sua vez: "
            f"{aprendiz.why_locked(exercise.id)}"
        )
        aprendiz.record_pass(exercise.id)


def test_fazer_os_cinquenta_cobre_os_conceitos_de_shell(curriculum, pack):
    aprendiz = Learner(curriculum)
    aprendiz.declare("terminal")
    for exercise in pack:
        aprendiz.record_pass(exercise.id)

    esperados = {
        "navegar", "ver-ficheiros", "criar-apagar", "ajuda",
        "redireccao", "pipe", "permissoes", "variavel-shell", "write",
        "procurar", "glob", "script-shell", "argumentos",
    }
    assert esperados <= aprendiz.mastered
    assert aprendiz.level >= Level.BASE


# ===========================================================================
#  Mostrar a solução só depois de três falhas
# ===========================================================================


def test_solucao_escondida_nas_duas_primeiras_falhas(pack, tmp_path):
    exercise = pack[0]
    with Progress(tmp_path / "p.db") as progress:
        progress.record(exercise.id, passed=False)
        guia = guidance_for(exercise, progress)
        assert not guia.reveals_solution
        assert guia.attempts_left == 2
        assert guia.hint == exercise.hints[0]

        progress.record(exercise.id, passed=False)
        guia = guidance_for(exercise, progress)
        assert not guia.reveals_solution
        assert guia.attempts_left == 1
        assert guia.hint == exercise.hints[1], "a pista devia ficar mais concreta"


def test_solucao_revelada_a_terceira_falha(pack, tmp_path):
    exercise = pack[0]
    with Progress(tmp_path / "p.db") as progress:
        for _ in range(3):
            progress.record(exercise.id, passed=False)
        guia = guidance_for(exercise, progress)

        assert guia.reveals_solution
        assert guia.solution == exercise.solution
        assert guia.explanation == exercise.explanation
        assert progress.was_revealed(exercise.id)


def test_quem_acerta_logo_nunca_ve_a_solucao(pack, tmp_path):
    exercise = pack[0]
    with Progress(tmp_path / "p.db") as progress:
        progress.record(exercise.id, passed=True)
        assert not guidance_for(exercise, progress).reveals_solution


# ===========================================================================
#  Erros de conteúdo são apanhados com o id na mensagem
# ===========================================================================


def test_exercicio_sem_casos(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 0\n'
        'statement = "s"\nsolution = "true"\n'
    )
    with pytest.raises(ShellPackError, match="pelo menos um"):
        load_exercises(path)


def test_exercicio_sem_solucao(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 0\n'
        'statement = "s"\n[[exercise.case]]\n'
    )
    with pytest.raises(ShellPackError, match="falta 'solution'"):
        load_exercises(path)


def test_erro_identifica_o_exercicio(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/9"\ntitle = "T"\nlevel = 99\n'
        'statement = "s"\nsolution = "true"\n[[exercise.case]]\n'
    )
    with pytest.raises(ShellPackError, match="exercício 'x/9'"):
        load_exercises(path)


def test_comparacao_desconhecida_e_recusada(tmp_path):
    path = tmp_path / "x.toml"
    path.write_text(
        '[[exercise]]\nid = "x/1"\ntitle = "T"\nlevel = 0\n'
        'statement = "s"\nsolution = "true"\n'
        '[[exercise.case]]\ncompare = ["telepatia"]\n'
    )
    with pytest.raises(ShellPackError, match="não sei comparar"):
        load_exercises(path)
