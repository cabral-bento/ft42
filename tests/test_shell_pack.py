"""Tests for the 50 shell exercises.

Three things have to be true for the pack to be usable:

1. each reference solution passes its own test — otherwise the oracle is wrong
   and the student is failed for getting it right;
2. wrong answers are detected — otherwise the exercise teaches nothing;
3. the referenced concepts exist in the curriculum — otherwise the progression does not connect.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.content import load_concepts, DEFAULT_PACKS  # noqa: E402
from ft42.core.curriculum import Curriculum, Learner, Level  # noqa: E402
from ft42.core.progress import Progress  # noqa: E402
from ft42.core.shellex import ShellRunner, guidance_for  # noqa: E402
from ft42.core.trilhos import do_nome  # noqa: E402
from ft42.core.shellpack import (  # noqa: E402
    ShellPackError,
    as_items,
    load_exercises,
    load_shell_pack,
)


#: Loaded at import time, because `parametrize` needs the number **before** the
#: fixture exists: the suite has to run the reference of **all** the exercises,
#: not the first N. It was a hand-written `range(50)`, and with the pack growing
#: that would leave the new ones without a verified oracle.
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
#  The pack is complete and well formed
# ===========================================================================


def test_o_pack_so_cresce(pack):
    """The target is 200 (docs/CONTENT.md). What cannot regress is what already
    exists."""
    assert len(pack) >= 80


def test_nenhum_id_desaparece(pack):
    """In any order (`packs/ordem/`): progress is stored by id, so an exercise
    that leaves is archived, and a new one takes the next number."""
    assert {e.id for e in pack} == {
        f"shell/{n:03d}" for n in range(1, len(pack) + 1)
    }


def test_sobe_do_zero_sem_andar_para_tras(pack):
    niveis = [e.level for e in pack]
    assert niveis[0] == Level.ZERO
    # Monotonic in each part of each theme: an exercise is never easier than
    # the previous one. From a theme to the next it starts again.
    nivel = dict(zip((e.id for e in pack), niveis))
    for tema in do_nome("shell").temas():
        for parte in (tema.base, tema.fundo):
            assert all(nivel[a] <= nivel[b]
                       for a, b in zip(parte, parte[1:])), \
                f"a dificuldade anda para trás a meio de {tema.pt}"


def test_nenhum_nivel_fica_com_um_exercicio_solitario(pack):
    """Derived from the content: each level that exists has substance.

    It was an exact count per level, hand-written — and each new batch forced
    editing four numbers instead of checking an invariant.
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
    """The first failure gives a vague hint, not the answer."""
    sem_pistas = [e.id for e in pack if not e.hints]
    assert sem_pistas == [], f"sem pistas: {sem_pistas}"


def test_cada_exercicio_tem_pelo_menos_um_caso(pack):
    for exercise in pack:
        assert exercise.cases, exercise.id


# ===========================================================================
#  The oracle is correct
# ===========================================================================


@pytest.mark.parametrize("index", range(len(PACK)))
def test_solucao_de_referencia_passa(pack, index):
    """The pack's most important test.

    If the reference fails its own test, the exercise fails whoever gets it
    right — and that was exactly the false FAIL we measured in francinette.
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
        ("shell/001", "ls"),                    # wrong command
        ("shell/003", "ls"),                    # missing the -a
        ("shell/005", "ls poema.txt"),          # lists instead of showing
        ("shell/006", "touch trabalhos"),       # file instead of folder
        ("shell/010", "rm manter.txt"),         # deletes the wrong file
        ("shell/011", "rm temporario"),         # missing the -r
        ("shell/014", "echo 'primeira linha'"),  # forgets the redirection
        ("shell/015", "echo 'segunda linha' > registo.txt"),  # > instead of >>
        ("shell/017", "wc -l lista.txt"),       # prints the name too
        ("shell/019", "head -5 numeros.txt"),   # wrong number of lines
        ("shell/022", "uniq votos.txt"),        # missing a sort first
        ("shell/029", "grep '#' config.txt"),   # does not invert
        ("shell/037", "sed 's/acucar/mel/' receita.txt"),  # missing the g
        ("shell/039", "sort acessos.txt | uniq -c"),  # missing a sort by count
    ],
)
def test_resposta_errada_e_detectada(pack, exercise_id, errada):
    exercise = next(e for e in pack if e.id == exercise_id)
    report = ShellRunner(exercise).check(errada)
    assert not report.ok, f"{exercise_id} aceitou a resposta errada {errada!r}"


@pytest.mark.parametrize(
    "exercise_id,alternativa",
    [
        ("shell/005", "cat < poema.txt"),       # another way of showing
        ("shell/017", "cat lista.txt | wc -l"),  # pipe instead of redirection
        ("shell/018", "ls -1 | wc -l"),          # explicit -1
        ("shell/027", "grep 'aprovado' alunos.txt"),  # with quotes
    ],
)
def test_resposta_alternativa_correcta_e_aceita(pack, exercise_id, alternativa):
    """There is no single right way to solve a problem in shell.

    Comparing against the oracle instead of against fixed text is what lets any
    answer that produces the same effect be accepted.
    """
    exercise = next(e for e in pack if e.id == exercise_id)
    report = ShellRunner(exercise).check(alternativa)
    assert report.ok, (
        f"{exercise_id} recusou a resposta válida {alternativa!r}: "
        + "; ".join(f.why for f in report.findings)
    )


# ===========================================================================
#  Integration with the progression ladder
# ===========================================================================


def test_conceitos_referidos_existem(curriculum):
    """Validated when building the curriculum; pinned down here explicitly."""
    assert len(curriculum.items) == len(PACK)


def test_quem_nao_sabe_nada_ve_so_o_primeiro(curriculum):
    aprendiz = Learner(curriculum)
    aprendiz.declare("terminal")  # opened the terminal, nothing more
    passos = [i.id for i in curriculum.available(
        aprendiz.mastered, kind="exercise")]
    assert passos[0] == "shell/001"
    assert "shell/050" not in passos


def test_os_cinquenta_sao_alcancaveis_por_ordem(curriculum, pack):
    """Doing them from 1 to 50, each is unlocked when its turn comes.

    If it fails, there is an exercise that requires a concept no earlier one
    teaches — and the student got stuck without knowing why.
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

    #: `write` is not one of them: it is the C function.
    assert "write" not in aprendiz.mastered
    esperados = {
        "navegar", "ver-ficheiros", "criar-apagar", "ajuda",
        "redireccao", "pipe", "permissoes", "variavel-shell",
        "procurar", "glob", "script-shell", "argumentos",
    }
    assert esperados <= aprendiz.mastered
    assert aprendiz.level >= Level.BASE


# ===========================================================================
#  Show the solution only after three failures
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


@pytest.mark.parametrize("quantas", range(6))
@pytest.mark.parametrize("falhas", [1, 2, 3, 5])
def test_todas_as_pistas_se_veem_ate_a_solucao(pack, tmp_path, quantas,
                                               falhas):
    """In order, and the solution at the same failure as ever."""
    pistas = tuple(f"pista {n}" for n in range(quantas))
    exercise = replace(pack[0], hints=pistas, reveal_after=falhas)
    vistas = []
    with Progress(tmp_path / "p.db") as progress:
        for n in range(1, falhas + 1):
            progress.record(exercise.id, passed=False)
            guia = guidance_for(exercise, progress)
            assert guia.reveals_solution == (n == falhas)
            vistas += [p for p in guia.hint.split("\n\n")
                       if p and p not in vistas]
    assert tuple(vistas) == pistas


def test_quem_acerta_logo_nunca_ve_a_solucao(pack, tmp_path):
    exercise = pack[0]
    with Progress(tmp_path / "p.db") as progress:
        progress.record(exercise.id, passed=True)
        assert not guidance_for(exercise, progress).reveals_solution


# ===========================================================================
#  Content errors are caught with the id in the message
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
