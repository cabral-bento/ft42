"""Correcting what an exercise teaches takes nothing from who solved it.

ft42 does not store the concepts someone knows: it works them out of the solved
exercises and of today's labels. What 2.1.0 taught in each exercise is frozen in
`dados/aluno_210/`, with a student that version left (`gera.py` there); a label
that stops giving one of those concepts needs a `dava` in `packs/etiquetas.toml`.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
from collections import Counter
from pathlib import Path

import pytest

import aluno_de_antes
from ft42 import app, contexto, prova, respostas
from ft42.core import etiquetas, traducao
from ft42.core.content import load_concepts
from ft42.core.curriculum import Concept, Curriculum, Item, Learner, Level
from ft42.core.etiquetas import Etiquetas, EtiquetasError
from ft42.core.trilhos import PACKS, TRILHOS
from test_aluno_de_antes import nada_se_perdeu

DADOS = Path(__file__).resolve().parent / "dados" / "aluno_210"
ENSINAVA = json.loads((DADOS / "ensinava.json").read_text(encoding="utf-8"))
VISTO = json.loads((DADOS / "visto.json").read_text(encoding="utf-8"))
#: 2026-12-20 18:25 UTC: 25 minutes into his exam of 60.
AGORA = 1797791100
IMPORTADOS = {i for i in ENSINAVA if i.startswith("exame/02")}


class SoUm:
    """The progress of who solved this exercise and nothing else."""

    def __init__(self, ident: str) -> None:
        self.ident = ident

    def stats(self, ident: str):
        return self

    @property
    def solved(self) -> bool:
        return True


def perdidos() -> dict[str, list[str]]:
    """What who solved only one exercise of 2.1.0 knew then and not now, both
    on opening ft42 and on solving it in front of it."""
    conceitos = load_concepts(PACKS / "curriculum.toml")
    itens = {i.id: i for t in TRILHOS for i in t.itens(t.carrega())}
    faltam = {}
    for ident, antes in ENSINAVA.items():
        #: Only the solved one is in there, so all that is known came from it.
        so_ele = Curriculum(items={ident: itens[ident]} if ident in itens
                            else {})
        so_ele.concepts = {c.id: c for c in conceitos}
        ao_abrir = Learner.from_progress(so_ele, SoUm(ident)).mastered
        ao_passar = Learner(so_ele)
        if ident in itens:
            ao_passar.record_pass(ident)
        falta = sorted(set(antes) - (ao_abrir & ao_passar.mastered))
        if falta:
            faltam[ident] = falta
    return faltam


def test_who_solved_an_exercise_in_2_1_0_still_knows_what_it_gave():
    faltam = perdidos()
    assert not faltam, "a `dava` is missing in packs/etiquetas.toml:\n" \
        + "\n".join(f"{ident} no longer gives {', '.join(conceitos)}"
                    for ident, conceitos in faltam.items())


def test_without_what_it_gave_the_lost_concept_is_named(monkeypatch):
    """The test above is worth something: it is `dava` that makes it pass."""
    lidas = etiquetas.le(PACKS)
    monkeypatch.setattr(etiquetas, "le",
                        lambda packs: Etiquetas(lidas.ensina, {}))
    faltam = perdidos()
    assert faltam.keys() == lidas.dava.keys()
    assert "python-ambiente" in faltam["python/007"]
    assert "ciclo" in faltam["exame/020-first_word"]


# ---------------------------------------------------------------------------
#  A real home of 2.1.0
# ---------------------------------------------------------------------------


def monta(home: Path) -> Path:
    shutil.copytree(DADOS / "casa", home, dirs_exist_ok=True)
    conn = sqlite3.connect(home / ".ft42" / "progress.db")
    conn.executescript((DADOS / "progress.sql").read_text(encoding="utf-8"))
    conn.close()
    respostas = home / ".ft42" / "work"
    respostas.write_text(json.dumps(
        {**json.loads(respostas.read_text(encoding="utf-8")),
         "dir": str(home / "ft42-rendu")}), encoding="utf-8")
    aberto = AGORA - 600
    os.utime(home / "ft42-rendu" / "subject" / ".ft42.json", (aberto, aberto))
    return home


def test_a_home_of_2_1_0_opens_with_everything_in_it(tmp_path):
    casa = monta(tmp_path)
    #: `subject/` is ft42's: opening an exercise writes it again.
    escritos = {f: f.read_bytes() for onde in ("rendu", "exam-1")
                for f in (casa / "ft42-rendu" / onde).rglob("*") if f.is_file()}
    assert len(escritos) == 10
    nada_se_perdeu(aluno_de_antes.olha(casa, AGORA), VISTO)
    mudaram = [str(f) for f, antes in escritos.items()
               if not f.is_file() or f.read_bytes() != antes]
    assert mudaram == []


def test_what_is_written_today_is_what_2_1_0_and_2_2_0_read(tmp_path):
    """Whoever goes back a version goes on where they were. The two versions
    write this home the same, byte for byte."""
    pasta = monta(tmp_path) / "ft42-rendu"
    notas = (".sessao.json", ".exame.json", "subject/.ft42.json")
    antes = [(pasta / nome).read_bytes() for nome in notas]
    respostas.Sessao(pasta).guarda()
    prova.Prova.le(pasta)._guarda()
    with app.Context(tmp_path / "progress.db") as ctx:
        eid, alvo = respostas.em_subject(pasta)
        shutil.rmtree(pasta / "subject")
        respostas.prepara(ctx, pasta, ctx.by_id[eid], alvo.parent.parent.name)
    assert [(pasta / nome).read_bytes() for nome in notas[:2]] == antes[:2]
    dela, hoje = json.loads(antes[2]), json.loads(
        (pasta / notas[2]).read_bytes())
    #: The statement says where the folder is, and this one is elsewhere.
    for nota in (dela, hoje):
        assert len(nota["escritos"].pop("subject.txt")) == 64
    assert hoje == dela


def test_an_export_of_2_1_0_opens_with_everything_in_it(tmp_path):
    aluno_de_antes.corre(tmp_path, "progress", "--import",
                         DADOS / "export.json")
    do_progresso = {k: VISTO[k] for k in (
        "solved", "history", "solutions seen", "concepts declared",
        "concepts known", "level", "last exercise")}
    assert sum(do_progresso["solved"].values()) == 40
    nada_se_perdeu(aluno_de_antes.olha(tmp_path, AGORA), do_progresso)


# ---------------------------------------------------------------------------
#  The file
# ---------------------------------------------------------------------------


def test_the_file_speaks_of_what_exists():
    lidas = etiquetas.le(PACKS)
    conceitos = {c.id for c in load_concepts(PACKS / "curriculum.toml")}
    ha = {e.id for t in TRILHOS for e in t.carrega()}
    for tabela in (lidas.ensina, lidas.dava):
        assert tabela.keys() <= ha
        assert {c for deste in tabela.values() for c in deste} <= conceitos


def test_only_the_imported_ones_have_their_labels_outside_their_file():
    assert len(IMPORTADOS) == 55
    assert etiquetas.le(PACKS).ensina.keys() == IMPORTADOS


def test_a_label_outside_the_file_is_what_the_exercise_teaches():
    with app.Context(":memory:") as ctx:
        for ident, ensina in etiquetas.le(PACKS).ensina.items():
            assert ctx.by_id[ident].teaches == ensina
            assert ctx.curriculum.items[ident].teaches == ensina


def test_what_it_gave_only_counts_for_what_is_known():
    """Solving it still gives what it gave before."""
    grafo = Curriculum.build(
        [Concept("a", "a", Level.ZERO), Concept("b", "b", Level.ZERO)],
        [Item("x/1", "x", Level.ZERO, teaches=("a",), gave=("a", "b"))])
    aluno = Learner(grafo)
    aluno.declare("a")
    assert aluno.record_pass("x/1") == {"b"}
    assert aluno.mastered == {"a", "b"}


@pytest.mark.parametrize("ident, pagina", [
    ("exame/020-first_word", "string"), ("python/007", "python-ficheiros"),
    ("shell/036", "shell-filtros")])
def test_the_page_of_an_exercise_is_about_it(ident, pagina):
    with app.Context(":memory:") as ctx:
        assert ctx.page_concept(ctx.by_id[ident]) == pagina


@pytest.mark.parametrize("trilho", TRILHOS, ids=lambda t: t.nome)
@pytest.mark.parametrize("lingua", contexto.LANGS)
def test_no_two_exercises_of_a_track_have_the_same_title(trilho, lingua):
    titulos = Counter(traducao.localiza(e, lingua).title
                      for e in trilho.carrega())
    assert [t for t, n in titulos.items() if n > 1] == []


@pytest.mark.parametrize("texto", [
    '["a/1"]\nensinava = ["x"]', '["a/1"]\nensina = "x"',
    '["a/1"]\ndava = []', 'a = 1', '["a/1"', '["a/1"]'])
def test_a_broken_file_says_so(tmp_path, texto):
    (tmp_path / "etiquetas.toml").write_text(texto)
    with pytest.raises(EtiquetasError, match="etiquetas.toml"):
        etiquetas.le(tmp_path)


def test_packs_without_the_file_have_no_labels_apart(tmp_path):
    assert etiquetas.le(tmp_path) == Etiquetas()
