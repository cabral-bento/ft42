"""`ft42 rendu`: o exercício numa pasta, a resposta no editor, como no examshell."""

from __future__ import annotations

import json

import pytest

from ft42.cli import main
from ft42.core import idioma


@pytest.fixture(autouse=True)
def em_ingles(tmp_path, monkeypatch):
    from ft42 import app

    monkeypatch.setattr(app, "CONFIG", tmp_path / "nunca-escolhida")
    idioma.define("en")


@pytest.fixture()
def pasta(tmp_path):
    return tmp_path / "rendu-sessao"


def _corre(capsys, tmp_path, pasta, *args):
    codigo = main(["--db", str(tmp_path / "p.db"), "--no-color",
                   "rendu", "--dir", str(pasta), *args])
    return codigo, capsys.readouterr().out


def _solucao(eid):
    from ft42.core.cpack import load_c_pack

    return {e.id: e for e in load_c_pack()}[eid].solution


def test_comecar_cria_as_duas_pastas(capsys, tmp_path, pasta):
    codigo, out = _corre(capsys, tmp_path, pasta, "--status")
    assert codigo == 0
    assert (pasta / "subject" / "subject.txt").is_file()
    assert (pasta / "rendu" / "first_word").is_dir()
    enunciado = (pasta / "subject" / "subject.txt").read_text()
    assert "Assignment name  : first_word" in enunciado
    assert "rendu/first_word/first_word.c" in enunciado
    assert "first_word" in out
    assert json.loads((pasta / ".sessao.json").read_text())["actual"] \
        == "exame/020-first_word"


def test_sem_resposta_diz_onde_a_criar(capsys, tmp_path, pasta):
    codigo, out = _corre(capsys, tmp_path, pasta, "--grade")
    assert codigo == 2
    assert "create" in out and "first_word.c" in out


def test_uma_resposta_errada_fica_e_mostra_o_esperado(capsys, tmp_path, pasta):
    _corre(capsys, tmp_path, pasta, "--status")
    alvo = pasta / "rendu" / "first_word" / "first_word.c"
    alvo.write_text('#include <unistd.h>\nint main(void)\n'
                    '{\n\twrite(1, "x\\n", 2);\n\treturn (0);\n}\n')
    codigo, out = _corre(capsys, tmp_path, pasta, "--grade")
    assert codigo == 1
    assert "expected:" in out and "got:" in out
    assert "arguments:" in out.split("expected:")[0]
    #: O exercício não muda, e o ficheiro continua lá para ser corrigido.
    assert json.loads((pasta / ".sessao.json").read_text())["actual"] \
        == "exame/020-first_word"
    assert alvo.is_file()


def test_uma_resposta_certa_da_os_parabens_e_passa_ao_seguinte(
        capsys, tmp_path, pasta):
    _corre(capsys, tmp_path, pasta, "--status")
    alvo = pasta / "rendu" / "first_word" / "first_word.c"
    alvo.write_text(_solucao("exame/020-first_word"))
    codigo, out = _corre(capsys, tmp_path, pasta, "--grade")
    assert codigo == 0
    assert "Well done" in out
    sessao = json.loads((pasta / ".sessao.json").read_text())
    assert sessao["actual"] != "exame/020-first_word"
    assert "first_word" not in (pasta / "subject" / "subject.txt").read_text()[:40]
    #: A resposta antiga fica: a pasta é permanente.
    assert alvo.read_text() == _solucao("exame/020-first_word")


def test_next_salta_e_a_sessao_retoma(capsys, tmp_path, pasta):
    _corre(capsys, tmp_path, pasta, "--status")
    _corre(capsys, tmp_path, pasta, "--next")
    actual = json.loads((pasta / ".sessao.json").read_text())["actual"]
    assert actual != "exame/020-first_word"
    _, out = _corre(capsys, tmp_path, pasta, "--status")
    assert json.loads((pasta / ".sessao.json").read_text())["actual"] == actual


def test_o_rank_e_o_trilho_escolhem_o_conjunto(capsys, tmp_path, pasta):
    _corre(capsys, tmp_path, pasta, "--rank", "3", "--status")
    sessao = json.loads((pasta / ".sessao.json").read_text())
    assert sessao["rank"] == "03" and sessao["actual"].startswith("exame/03")
    assert (pasta / "subject" / "get_next_line.h").is_file() \
        or sessao["actual"] != "exame/031-broken_gnl"
    _corre(capsys, tmp_path, pasta, "--track", "python", "--status")
    sessao = json.loads((pasta / ".sessao.json").read_text())
    assert sessao["actual"].startswith("python/")


def test_a_sessao_interactiva(capsys, tmp_path, pasta, monkeypatch):
    import io
    import sys

    _corre(capsys, tmp_path, pasta, "--status")
    (pasta / "rendu" / "first_word" / "first_word.c").write_text(
        _solucao("exame/020-first_word"))
    monkeypatch.setattr(sys, "stdin", io.StringIO("subject\ngrademe\nquit\n"))
    codigo, out = _corre(capsys, tmp_path, pasta)
    assert codigo == 0
    assert "Assignment name" in out
    assert "Well done" in out
