"""Python goes up one level at a time, and asks for nothing from C.

The order is the one of the themes (`packs/ordem/python.toml`). The level on the
screen is the one of the concepts in `packs/curriculum.toml`: all of them were at
4, and whoever solved `python/001` went from level 0 to 4.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from ft42 import app, contexto
from ft42.core import idioma, ordem, percurso
from ft42.core.content import load_concepts
from ft42.core.curriculum import Curriculum, Learner, Level
from ft42.cli import main
from ft42.core.trilhos import PACKS, TRILHOS
from ft42.ui.screen import Palette

#: The ladder of Python until 2.2.0: the level, and what each one required.
ATE_220 = {
    "python-base": (4, ("funcao", "array", "string")),
    "python-tipos": (4, ("python-base",)),
    "python-colecoes": (4, ("python-tipos",)),
    "python-controlo": (4, ("python-colecoes",)),
    "python-strings": (4, ("python-colecoes",)),
    "python-compreensoes": (4, ("python-controlo", "python-strings")),
    "python-funcoes": (4, ("python-compreensoes",)),
    "python-ficheiros": (4, ("python-funcoes",)),
    "python-excecoes": (4, ("python-ficheiros",)),
    "python-classes": (4, ("python-excecoes",)),
    "python-modulos": (4, ("python-classes",)),
    "python-ambiente": (4, ("python-base", "script-shell")),
    "python-testes": (4, ("python-ambiente",)),
    "python-concorrencia": (5, ("python-modulos",)),
}
CONCEITOS = {c.id: c for c in load_concepts(PACKS / "curriculum.toml")}
DE_PYTHON = {i: c for i, c in CONCEITOS.items() if i.startswith("python-")}
ITENS = {i.id: i for t in TRILHOS for i in t.itens(t.carrega())}
POR_ORDEM = [ITENS[i] for i in ordem.le(PACKS, "python").ids]


def test_the_level_never_goes_up_more_than_one():
    """Neither the one of the exercise nor the one the learner is at."""
    ana = Learner(Curriculum.build(list(CONCEITOS.values()),
                                   list(ITENS.values())))
    do_exercicio = da_ana = 0
    saltos = []
    for item in POR_ORDEM:
        ana.record_pass(item.id)
        if item.level > do_exercicio + 1:
            saltos.append(f"{item.id}: {do_exercicio} -> {int(item.level)}")
        if ana.level > da_ana + 1:
            saltos.append(f"who solves {item.id}: {da_ana} -> {int(ana.level)}")
        do_exercicio, da_ana = int(item.level), int(ana.level)
    assert saltos == []


def test_a_concept_is_at_the_level_of_the_first_exercise_that_teaches_it():
    """So that a level is not a number made up to pass the test above."""
    primeiro = {}
    for item in POR_ORDEM:
        for conceito in item.teaches:
            primeiro.setdefault(conceito, item)
    assert {c: int(DE_PYTHON[c].level) for c in primeiro if c in DE_PYTHON} \
        == {c: int(i.level) for c, i in primeiro.items() if c in DE_PYTHON}


def test_nothing_is_required_before_it_was_taught():
    ensinados: set[str] = set()
    cedo = []
    for item in POR_ORDEM:
        pedidos = {*item.requires, *(r for c in item.teaches if c in DE_PYTHON
                                     for r in CONCEITOS[c].requires)}
        cedo += [f"{item.id}: {c}" for c in sorted(pedidos - ensinados)]
        ensinados |= {*item.teaches}
    assert cedo == []


def test_python_requires_only_python():
    """The exam exercises in Python too, and the concepts no exercise teaches."""
    pedem = {i.id: i.requires for i in ITENS.values()
             if i.id.startswith(("python/", "exame-py/"))}
    pedem |= {c.id: c.requires for c in DE_PYTHON.values()}
    assert {quem: fora for quem, pedidos in pedem.items()
            if (fora := [c for c in pedidos if c not in DE_PYTHON])} == {}


# ---------------------------------------------------------------------------
#  Who is in C
# ---------------------------------------------------------------------------


def lista(nome: str, ate: int | None = None) -> list[str]:
    return list(ordem.le(PACKS, nome).ids)[:ate]


SHELL, MAKE = lista("shell"), lista("make")
C = [i for i in ITENS if i.startswith("exame/")]
EM_C = {
    "nothing": ([], []),
    "the first of shell": (SHELL[:1], []),
    "some of C and no shell": (C[:20], []),
    "shell and make": ([*SHELL, *MAKE], []),
    "half of C": ([*SHELL, *MAKE, *C[:80]], []),
    "all of C": ([*SHELL, *MAKE, *C], []),
    "declared up to level 3": ([], [c for c, v in CONCEITOS.items()
                                    if c not in DE_PYTHON and v.level <= 3]),
}


def ve(casa, monkeypatch, conceitos: list) -> dict:
    """What ft42 proposes to this one, and where it says they are."""
    monkeypatch.setattr(contexto, "load_concepts", lambda _: conceitos)
    with app.Context(casa / "p.db", palette=Palette(enabled=False),
                     lang="pt") as ctx:
        de_c = [p for p in ctx.projetos if p.conceitos
                and not DE_PYTHON.keys() & set(p.conceitos)]
        assert {"libft", "codexion"} <= {p.id for p in de_c}
        return {
            "next": [e.id for e in ctx.proximos(8)],
            "next of a track": [e and e.id for e in map(
                ctx.next_exercise, ("shell", "make", "exame", "python"))],
            "next of a project": {
                p.id: (e := ctx.no_projeto(ctx.caminho(p))) and e.id
                for p in de_c},
            "path of a project": {p.id: ctx.caminho(p).ids for p in de_c},
            "level": ctx.learner.level,
            "solid level": ctx.learner.level_completed,
            "gaps": [c.id for c in ctx.learner.gaps()],
        }


@pytest.fixture
def aluno(tmp_path, monkeypatch):
    """The learner of the program itself, which declares `terminal` for all."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    idioma.define("pt")
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="pt") as ctx:
        def feito(resolvidos=(), declarados=()) -> Learner:
            for ident in resolvidos:
                ctx.progress.record(ident, passed=True)
            ctx.progress.declare(*declarados)
            ctx.reload_learner()
            return ctx.learner
        yield feito


def test_who_only_does_python_never_has_a_gap_of_c(aluno):
    """Neither from `terminal`, which everybody has, nor from the recursion of
    `python/145`, which is of the ladder of C."""
    ana = aluno()
    de_fora = {}
    for item in POR_ORDEM:
        ana.record_pass(item.id)
        if fora := [c.id for c in ana.gaps() if c.id not in DE_PYTHON]:
            de_fora[item.id] = fora
    assert de_fora == {}
    assert ana.gaps() == [] and ana.level_completed is Level.AVANCADO
    #: Whoever then goes far in C has begun its ladder.
    ana.record_pass("exame/021-ft_strdup")
    assert [c.id for c in ana.gaps() if c.id not in DE_PYTHON]


@pytest.mark.parametrize("quem", [q for q in EM_C if q != "nothing"])
def test_who_is_in_c_and_begins_python_loses_nothing(aluno, quem):
    """Python that is still to come is not left behind."""
    ana = aluno(*EM_C[quem])
    antes = ana.gaps(), ana.level_completed
    ana.record_pass(POR_ORDEM[0].id)
    assert (ana.gaps(), ana.level_completed) == antes


def test_recursion_counts_in_c_for_who_does_no_python(aluno):
    """It came from C, and what is below it there was skipped."""
    ana = aluno()
    ana.declare("recursao", with_prerequisites=False)
    assert ana.gaps()


def test_the_level_zero_is_solid_too(aluno, capsys, tmp_path):
    aluno((), [c.id for c in CONCEITOS.values() if c.level is Level.ZERO])
    assert main(["--db", str(tmp_path / "p.db"), "--no-color", "--lang", "pt",
                 "next"]) == 0
    assert f"último nível sólido: {Level.ZERO.label}" in capsys.readouterr().out


@pytest.mark.parametrize("quem", EM_C)
def test_who_is_in_c_sees_the_same_as_before(tmp_path, monkeypatch, quem):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    idioma.define("pt")
    resolvidos, declarados = EM_C[quem]
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="pt") as ctx:
        for ident in resolvidos:
            ctx.progress.record(ident, passed=True)
        ctx.progress.declare(*declarados)
    antes = [replace(c, level=Level(ATE_220[c.id][0]),
                     requires=ATE_220[c.id][1]) if c.id in ATE_220 else c
             for c in CONCEITOS.values()]
    hoje = ve(tmp_path, monkeypatch, list(CONCEITOS.values()))
    assert hoje == ve(tmp_path, monkeypatch, antes)
    if quem == "declared up to level 3":
        assert hoje["solid level"] is Level.INTERMEDIO


def test_a_python_project_starts_with_what_is_simpler():
    curriculo = Curriculum.build(list(CONCEITOS.values()),
                                 list(ITENS.values()))
    projeto = next(p for p in percurso.load_projetos()
                   if p.id == "growing_code")
    niveis = [int(e.nivel) for e in
              percurso.caminho(projeto, curriculo).etapas]
    assert niveis[0] == 1 and niveis == sorted(niveis)
