"""Nobody who already uses ft42 loses anything by updating it.

Ana used the version of 8508d6c. What she had is in `dados/aluno_de_antes/`,
and the numbers here are the ones that version showed her. A change that makes
one of these tests fail is taking something from a real person: what changes is
the code, or a migration is missing. How ft42 is asked is in `aluno_de_antes`.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from aluno_de_antes import (AGORA, DADOS, DEPOIS, EXPORTADO, abre, corre,
                            monta, olha)
from terminal24 import Vt

DELA = DADOS / "casa" / "ft42-rendu"


def escrito(caminho: str) -> str:
    return (DELA / caminho).read_text(encoding="utf-8")


#: What is in the progress, and in an export of it.
PROGRESSO = {
    "solved": {"shell": 5, "make": 2, "python": 2, "exame": 4},
    #: Attempts, how many passed, and when it was last solved.
    "history": {
        "shell/001": [1, 1, "2026-03-02 09:05"],
        "shell/002": [1, 1, "2026-03-02 09:10"],
        "shell/003": [1, 1, "2026-03-02 09:15"],
        "shell/004": [3, 1, "2026-03-02 09:30"],
        "shell/005": [3, 0, ""],
        "shell/006": [4, 1, "2026-03-02 10:05"],
        "make/001": [1, 1, "2026-03-04 14:05"],
        "make/002": [1, 1, "2026-03-04 14:10"],
        "make/003": [2, 0, ""],
        "python/001": [1, 1, "2026-03-05 10:05"],
        "python/002": [1, 1, "2026-03-05 10:10"],
        "python/003": [1, 0, ""],
        "exame/011-ft_putchar": [2, 1, "2026-03-06 16:10"],
        "exame/020-first_word": [2, 1, "2026-03-08 18:05"],
        "exame/020-ft_strlen": [1, 1, "2026-03-10 18:05"],
        "exame/021-ft_strcmp": [1, 1, "2026-03-10 18:10"],
        "exame/022-hidenp": [1, 0, ""],
    },
    #: The first was never solved; the second was, after seeing it.
    "solutions seen": ["shell/005", "shell/006"],
    "concepts declared": [
        "ajuda", "array", "caminhos", "ciclo", "compilar", "condicao",
        "criar-apagar", "depurar", "editor", "escopo", "funcao", "leak",
        "main", "malloc", "navegar", "operadores", "ponteiro", "recursao",
        "stack-heap", "terminal", "tipos"],
    #: The declared ones, and what the solved exercises teach.
    "concepts known": [
        "ajuda", "array", "ascii", "caminhos", "ciclo", "compilar",
        "condicao", "criar-apagar", "depurar", "editor", "escopo", "funcao",
        "leak", "main", "make-alvo", "malloc", "navegar", "operadores",
        "ponteiro", "python-base", "recursao", "stack-heap", "string",
        "terminal", "tipos", "ver-ficheiros", "write"],
    #: It was 4, only for having solved `python/001`: since 2.3.0 the concepts
    #: of Python are at the level of their exercises. Malloc gives her this one.
    "level": 3,
    "last exercise": ["exame/022-hidenp", "2026-03-10 18:15"],
}

#: `first_word` is there twice: done in the first exam, unfinished in training.
RESPOSTAS = {
    "rendu make/001": escrito("rendu/make-001/Makefile"),
    "rendu make/002": escrito("rendu/make-002/Makefile"),
    "rendu make/003": escrito("rendu/make-003/Makefile"),
    "rendu python/001": escrito("rendu/python-001/ola.py"),
    "rendu python/002": escrito("rendu/python-002/eco.py"),
    "rendu python/003": escrito("rendu/python-003/soma.py"),
    "rendu exame/011-ft_putchar": escrito("rendu/ft_putchar/ft_putchar.c"),
    "rendu exame/020-first_word": escrito("rendu/first_word/first_word.c"),
    "exam-1 exame/020-first_word": escrito("exam-1/first_word/first_word.c"),
    "exam-1 exame/021-union": escrito("exam-1/union/union.c"),
    "exam-2 exame/020-ft_strlen": escrito("exam-2/ft_strlen/ft_strlen.c"),
    "exam-2 exame/021-ft_strcmp": escrito("exam-2/ft_strcmp/ft_strcmp.c"),
    "exam-2 exame/022-hidenp": escrito("exam-2/hidenp/hidenp.c"),
}
SORTEADOS = ["exame/020-ft_strlen", "exame/021-ft_strcmp",
             "exame/022-hidenp", "exame/023-rostring"]

NO_EXAME = {
    **PROGRESSO,
    "language": "fr",
    "look": "ascii",
    #: The only place where a shell answer stays.
    "typed": ["pwd", "ls", "ls -a", "mkdir -p a/b", "6"],
    "enter opens": "exame/022-hidenp",
    "exam": {"exercises": SORTEADOS, "levels passed": 2, "running": True,
             "seconds left": 35 * 60, "ended": ""},
    "answers": RESPOSTAS,
    "answers, opened again": RESPOSTAS,
    #: Whatever the folder is called, what she wrote is still in her home.
    "her files": {f"ft42-rendu/{nome}": True for nome in (
        "exam-1/first_word/first_word.c", "exam-1/union/union.c",
        "exam-2/ft_strcmp/ft_strcmp.c", "exam-2/ft_strlen/ft_strlen.c",
        "exam-2/hidenp/hidenp.c", "rendu/first_word/first_word.c",
        "rendu/ft_putchar/ft_putchar.c", "rendu/make-001/Makefile",
        "rendu/make-002/Makefile", "rendu/make-003/Makefile",
        "rendu/notas.txt", "rendu/python-001/ola.py",
        "rendu/python-002/eco.py", "rendu/python-003/soma.py",
        "subject/rascunho.txt")},
}
DEPOIS_DO_EXAME = {
    **{k: v for k, v in NO_EXAME.items() if k != "her files"},
    "enter opens": "make/003",
    "exam": {"exercises": SORTEADOS, "levels passed": 2, "running": False,
             "ended": "2026-03-10 18:40"},
}


def perdas(visto: dict, tinha: dict) -> list[str]:
    """What she had and no longer has, one line for each thing.

    Having more is not a loss: a page or an exercise that teaches another
    concept may give her that one too, and raise her level.
    """
    faltam = []
    for que, antes in tinha.items():
        agora = visto[que]
        if que == "level":
            if agora < antes:
                faltam.append(f"level: was {antes}, is {agora}")
        elif isinstance(antes, dict):
            faltam += [f"{que}: {k}: was {v!r:.90}, is {agora.get(k)!r:.90}"
                       for k, v in antes.items() if agora.get(k) != v]
        elif que.startswith(("concepts", "solutions")):
            faltam += [f"{que}: {c} is gone" for c in antes if c not in agora]
        elif agora != antes:
            faltam.append(f"{que}: was {antes!r}, is {agora!r}")
    return faltam


def nada_se_perdeu(visto: dict, tinha: dict) -> None:
    faltam = perdas(visto, tinha)
    assert not faltam, "Ana lost:\n  " + "\n  ".join(faltam)


# ---------------------------------------------------------------------------
#  She updates ft42 and opens it
# ---------------------------------------------------------------------------


def dois_ecras(casa, agora: float) -> tuple[Vt, Vt]:
    """What she sees on opening ft42, and after pressing enter there."""
    with abre(casa, agora) as s:
        s.le()
        inicio = s.vt.copia()
        s.linha()
        return inicio, s.vt.copia()


def test_in_the_middle_of_an_exam_nothing_is_lost(tmp_path):
    casa = monta(tmp_path)
    inicio, exercicio = dois_ecras(casa, AGORA)
    nada_se_perdeu(olha(casa), NO_EXAME)
    assert inicio.onde("Examen du rank 02, niveau 3/4, reste 35 min, fin 19:00") == 1, \
        "\n".join(inicio.linhas())
    assert exercicio.onde("hidenp.c"), "\n".join(exercicio.linhas())


def test_after_the_exam_nothing_is_lost(tmp_path):
    casa = monta(tmp_path, exame_acabado=True)
    inicio, exercicio = dois_ecras(casa, DEPOIS)
    nada_se_perdeu(olha(casa, DEPOIS), DEPOIS_DO_EXAME)
    assert inicio.linhas()[0].endswith(" 13 faits"), \
        "\n".join(inicio.linhas())
    assert exercicio.onde("Makefile"), "\n".join(exercicio.linhas())


def test_her_export_gives_everything_back_on_another_machine(tmp_path):
    corre(tmp_path, "progress", "--import", EXPORTADO)
    nada_se_perdeu(olha(tmp_path), PROGRESSO)


def test_her_export_over_her_own_progress_counts_nothing_twice(tmp_path):
    casa = monta(tmp_path)
    corre(casa, "progress", "--import", EXPORTADO)
    nada_se_perdeu(olha(casa), NO_EXAME)


# ---------------------------------------------------------------------------
#  And these tests notice: one thing broken at a time
# ---------------------------------------------------------------------------


def sql(comando: str):
    def estraga(casa):
        conn = sqlite3.connect(casa / ".ft42" / "progress.db")
        assert conn.execute(comando).rowcount > 0
        conn.commit()
        conn.close()
    return estraga


def apaga(caminho: str):
    return lambda casa: (casa / caminho).unlink()


def no_exame(**campos):
    def estraga(casa):
        ficheiro = casa / "ft42-rendu" / ".exame.json"
        ficheiro.write_text(json.dumps(
            {**json.loads(ficheiro.read_text()), **campos}))
    return estraga


def muda_a_pasta(casa) -> None:
    (casa / "ft42-rendu").rename(casa / "ft42")


def troca_as_duas(casa) -> None:
    """The answer of the exam over the one of the training."""
    shutil.copy(casa / "ft42-rendu/exam-1/first_word/first_word.c",
                casa / "ft42-rendu/rendu/first_word/first_word.c")


def importa_so_metade(casa) -> None:
    dados = json.loads(EXPORTADO.read_text(encoding="utf-8"))
    dados["attempts"] = [t for t in dados["attempts"]
                         if t["exercise"] != "make/002"]
    (casa / "half.json").write_text(json.dumps(dados))
    (casa / ".ft42" / "progress.db").unlink()
    corre(casa, "progress", "--import", casa / "half.json")


ESTRAGOS = {
    "a solved exercise": (
        sql("DELETE FROM attempts WHERE exercise = 'python/002'"),
        "solved: python: was 2, is 1"),
    "a failed attempt": (
        sql("DELETE FROM attempts WHERE id = 7"),
        "history: shell/005: was [3, 0, ''], is [2, 0, '']"),
    "a date": (
        sql("UPDATE attempts SET at = at + 86400 WHERE id = 1"),
        "history: shell/001"),
    "a solution seen": (
        sql("DELETE FROM revealed WHERE exercise = 'shell/006'"),
        "solutions seen: shell/006 is gone"),
    "a declared concept": (
        sql("DELETE FROM declared WHERE concept = 'recursao'"),
        "concepts known: recursao is gone"),
    "the level": (
        sql("DELETE FROM declared"), "level: was 3, is 2"),
    "the whole progress": (
        apaga(".ft42/progress.db"), "solved: shell: was 5, is 0"),
    "the language": (apaga(".ft42/lang"), "language: was 'fr', is 'en'"),
    "the look": (apaga(".ft42/tema"), "look: was 'ascii', is 'simples'"),
    "the history": (apaga(".ft42/historico"), "typed: was"),
    "an answer": (
        apaga("ft42-rendu/rendu/make-003/Makefile"),
        "answers: rendu make/003: was"),
    "an answer under another": (
        troca_as_duas, "answers: rendu exame/020-first_word: was"),
    "a note of hers": (
        apaga("ft42-rendu/rendu/notas.txt"),
        "her files: ft42-rendu/rendu/notas.txt"),
    "the folder's name": (muda_a_pasta, "answers: exam-1 exame/021-union"),
    "the exam": (
        apaga("ft42-rendu/.exame.json"), "exam: running: was True, is None"),
    "a level of the exam": (
        no_exame(nivel=1), "exam: levels passed: was 2, is 1"),
    "the exam's clock": (
        no_exame(fim=AGORA + 3600), "exam: seconds left: was 2100, is 3600"),
    "an attempt of the export": (
        importa_so_metade, "history: make/002: was"),
}


@pytest.fixture(scope="module")
def estragadas(tmp_path_factory):
    """Each damage in a home of its own, and what was missed in each."""
    def uma(nome: str) -> list[str]:
        casa = monta(tmp_path_factory.mktemp("casa"))
        try:
            ESTRAGOS[nome][0](casa)
            return perdas(olha(casa), NO_EXAME)
        except AssertionError as erro:  # only this one fails, and says why
            return [str(erro)]

    with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as varias:
        return dict(zip(ESTRAGOS, varias.map(uma, ESTRAGOS)))


@pytest.mark.parametrize("nome", ESTRAGOS)
def test_a_loss_is_noticed_and_named(estragadas, nome):
    esperado = ESTRAGOS[nome][1]
    assert any(linha.startswith(esperado) for linha in estragadas[nome]), \
        "\n".join([f"nobody missed {nome}; what was said:",
                   *estragadas[nome]])
