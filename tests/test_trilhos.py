"""The table of tracks: who loads, who grades, and an unknown one is an error."""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

import pytest

from ft42 import app, rendu
from ft42.core import idioma, trilhos
from ft42.core.percurso import lingua_de
from ft42.core.trilhos import TRILHOS, TrilhoDesconhecido
from ft42.ui import tema

FONTE = Path(app.__file__).parent


@pytest.fixture(scope="module")
def ctx(tmp_path_factory):
    with app.Context(tmp_path_factory.mktemp("t") / "p.db", lang="pt") as c:
        yield c


def test_cada_trilho_da_tabela_serve_do_menu_ao_corretor(ctx):
    """Everything a track needs, walking the table and not a list of names."""
    prefixos = [p for t in TRILHOS for p in t.prefixos]
    assert len(set(prefixos)) == len(prefixos)
    assert [t[0] for t in app.TRACK_SPECS] == [t.nome for t in TRILHOS]
    for t in TRILHOS:
        exercicios = ctx.track(t.nome)
        assert exercicios, t.nome
        assert {e.id.split("/")[0] for e in exercicios} <= set(t.prefixos)
        assert [i.id for i in t.itens(exercicios)] \
            == [e.id for e in exercicios]
        corretor = ctx.runner_for(exercicios[0])
        assert corretor.exercise is exercicios[0]
        assert corretor.__class__.__name__ == t.corretor.split(":")[1]
        assert lingua_de(exercicios[0].id) == t.lingua
        assert tema.carrega("nerd").icones[t.nome] == t.icone
        for chave in (t.titulo, t.detalhe):
            for lingua in ("pt", "en", "fr"):
                assert idioma.t(chave, lingua) != chave
        assert (t.nome in rendu.EM_FICHEIRO) == t.em_ficheiro \
            == hasattr(exercicios[0], "filename")


@pytest.mark.parametrize("ident", ["linux/001", "shell", "nada/001", "", "/001"])
def test_um_trilho_desconhecido_e_um_erro_e_nao_shell(ctx, ident):
    """`linux/001` went to the shell grader, and nobody was told."""
    falso = dataclasses.replace(ctx.track("shell")[0], id=ident or "x")
    with pytest.raises(TrilhoDesconhecido, match="nenhum trilho"):
        ctx.runner_for(falso)
    assert trilhos.procura(ident) is None
    with pytest.raises(TrilhoDesconhecido):
        ctx.track(ident if ident != "shell" else "linux")


def test_um_trilho_pode_ter_ids_de_dois_prefixos(monkeypatch, tmp_path):
    """The C one will: the old ones say their rank and level in the id, and the
    new ones must never look like exam ones."""
    exame = trilhos.do_nome("exame")
    a, b, *_ = exame.carrega()
    novo = dataclasses.replace(b, id="c/001-novo")
    dois = dataclasses.replace(exame, prefixos=("exame", "c"))
    monkeypatch.setitem(trilhos._POR_NOME, "exame", dois)
    monkeypatch.setitem(trilhos._POR_PREFIXO, "c", dois)
    monkeypatch.setitem(trilhos._POR_PREFIXO, "exame", dois)
    monkeypatch.setattr(app, "TRILHOS", (dois,))
    monkeypatch.setattr(trilhos.Trilho, "carrega", lambda self: [a, novo])
    #: It has only two exercises: the queue of ranks 03 to 05 is Python.
    with app.Context(tmp_path / "p.db", lang="pt") as ctx:
        assert [e.id for e in ctx.track("exame")] == [a.id, novo.id]
        assert [e.id for e in ctx.track("exame/" + a.id[6:8])] == [a.id]
        assert ctx.next_after(ctx.by_id[a.id]).id == novo.id
        assert ctx.next_after(ctx.by_id[novo.id]).id == a.id
        assert type(ctx.runner_for(ctx.by_id[novo.id])).__name__ == "CRunner"
        assert lingua_de(novo.id) == "c"


def test_uma_sessao_com_um_trilho_que_nao_ha_volta_ao_inicio(tmp_path):
    (tmp_path / ".sessao.json").write_text(json.dumps(
        {"trilho": "linux", "actual": "linux/001", "modo": "ordem"}))
    sessao = rendu.Sessao(tmp_path)
    assert sessao.trilho == "" and sessao.modo == "ordem"


def test_ninguem_escolhe_o_trilho_pelo_id_fora_da_tabela():
    """Nine places in six files knew the tracks, and two failed in silence."""
    corta = re.compile(r"""\.id\.startswith\(["'](shell|make|python)/"""
                       r"""|load_(shell|make|c|py)_pack\(\)""")
    for ficheiro in (*FONTE.glob("*.py"), *(FONTE / "ui").glob("*.py")):
        assert not corta.search(ficheiro.read_text(encoding="utf-8")), ficheiro
