"""`ft42 drill`: the exercise in a folder, the answer in the editor, as in examshell."""

from __future__ import annotations

import json
from unittest import mock

import pytest

from ft42.cli import main
from ft42.core import idioma


@pytest.fixture(autouse=True)
def em_ingles(tmp_path, monkeypatch):
    from ft42 import contexto

    monkeypatch.setattr(contexto, "CONFIG", tmp_path / "nunca-escolhida")
    idioma.define("en")


@pytest.fixture()
def pasta(tmp_path):
    return tmp_path / "rendu-sessao"


def _corre(capsys, tmp_path, pasta, *args):
    codigo = main(["--db", str(tmp_path / "p.db"), "--no-color",
                   "drill", "--dir", str(pasta), *args])
    return codigo, capsys.readouterr().out


def comeca_exame(capsys, tmp_path, pasta, *args):
    """On its screen: `--status` does not start one, it only shows it."""
    with mock.patch("builtins.input", side_effect=["", "q"]):
        assert _corre(capsys, tmp_path, pasta, "--exam", *args)[0] == 0
    codigo, out = _corre(capsys, tmp_path, pasta, "--exam", "--status")
    assert codigo == 0
    return out


def _exame(pasta, **muda):
    """The exam's file; with something in it changed, if asked."""
    dados = json.loads((pasta / ".exame.json").read_text()) | muda
    (pasta / ".exame.json").write_text(json.dumps(dados))
    return dados


def _responde(pasta):
    """The right answer to the exercise the exam is at."""
    exame = _exame(pasta)
    eid = exame["exercicios"][exame["nivel"]]
    nome = eid.split("-", 1)[1]
    (pasta / exame["respostas"] / nome / f"{nome}.c").write_text(_solucao(eid))


def _solucao(eid):
    from ft42.core.cpack import load_c_pack

    return {e.id: e for e in load_c_pack()}[eid].solution


def test_drill_e_o_nome_do_comando(tmp_path, monkeypatch):
    """The command is `drill` (English only); it runs the practice flow."""
    from ft42 import rendu

    chamado = []
    monkeypatch.setattr(rendu, "cmd_rendu",
                        lambda ctx, args: chamado.append(True) or 0)
    codigo = main(["--db", str(tmp_path / "p.db"), "--no-color", "drill", "--status"])
    assert codigo == 0
    assert chamado == [True]


@pytest.mark.parametrize("velho", ["rendu", "treino"])
def test_nomes_antigos_foram_removidos(velho, tmp_path):
    """The old French/Portuguese names are gone: the CLI rejects them."""
    with pytest.raises(SystemExit):
        main(["--db", str(tmp_path / "p.db"), "--no-color", velho, "--status"])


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
    #: The exercise does not change, and the file stays there to be graded.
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
    assert "✔ first_word passed" in out
    sessao = json.loads((pasta / ".sessao.json").read_text())
    assert sessao["actual"] != "exame/020-first_word"
    assert "first_word" not in (pasta / "subject" / "subject.txt").read_text()[:40]
    #: The old answer stays: the folder is permanent.
    assert alvo.read_text() == _solucao("exame/020-first_word")


def test_next_salta_e_a_sessao_retoma(capsys, tmp_path, pasta):
    _corre(capsys, tmp_path, pasta, "--status")
    _corre(capsys, tmp_path, pasta, "--next")
    actual = json.loads((pasta / ".sessao.json").read_text())["actual"]
    assert actual != "exame/020-first_word"
    _, out = _corre(capsys, tmp_path, pasta, "--status")
    assert json.loads((pasta / ".sessao.json").read_text())["actual"] == actual


def test_o_rank_e_o_trilho_escolhem_o_conjunto(capsys, tmp_path, pasta):
    _corre(capsys, tmp_path, pasta, "--rank", "4", "--status")
    sessao = json.loads((pasta / ".sessao.json").read_text())
    assert sessao["rank"] == "04" and sessao["actual"].startswith("exame/04")
    #: The 03 has its exam in Python, and the training starts there too.
    _corre(capsys, tmp_path, pasta, "--rank", "3", "--status")
    sessao = json.loads((pasta / ".sessao.json").read_text())
    assert sessao["rank"] == "03" and sessao["actual"].startswith("python/")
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
    assert "Assignment name" in out and "rendu>" not in out
    assert "✔ Correct: first_word" in out


def test_o_broken_gnl_comeca_com_o_ficheiro_partido(capsys, tmp_path, pasta):
    """Of whoever was at it, in C, when the rank became Python."""
    _corre(capsys, tmp_path, pasta, "--rank", "4", "--status")
    sessao = json.loads((pasta / ".sessao.json").read_text())
    sessao.update(rank="03", actual="exame/031-broken_gnl")
    (pasta / ".sessao.json").write_text(json.dumps(sessao))
    _corre(capsys, tmp_path, pasta, "--rank", "3", "--status")
    sessao = json.loads((pasta / ".sessao.json").read_text())
    assert sessao["actual"] == "exame/031-broken_gnl"
    assert (pasta / "subject" / "get_next_line.h").is_file()
    alvo = pasta / "rendu" / "broken_gnl" / "broken_gnl.c"
    partido = alvo.read_text()
    assert "BROKEN_GNL" in partido
    #: And never over what the person has already written.
    alvo.write_text("/* meu */\n")
    _corre(capsys, tmp_path, pasta, "--rank", "3", "--next")
    _corre(capsys, tmp_path, pasta, "--rank", "3", "--next")
    assert alvo.read_text() == "/* meu */\n"


def test_o_modo_exame_tem_relogio_e_sobe_por_nivel(capsys, tmp_path, pasta):
    out = comeca_exame(capsys, tmp_path, pasta, "--minutes", "30")
    assert "level 1/4" in out and "1/4, 29:" in out
    _responde(pasta)
    codigo, out = _corre(capsys, tmp_path, pasta, "--grade")
    assert codigo == 0
    assert _exame(pasta)["nivel"] == 1
    _, out = _corre(capsys, tmp_path, pasta, "--status")
    assert "level 2/4" in out


def test_o_tempo_acaba(capsys, tmp_path, pasta):
    comeca_exame(capsys, tmp_path, pasta)
    _responde(pasta)
    _exame(pasta, fim=1.0)
    codigo, out = _corre(capsys, tmp_path, pasta, "--grade")
    assert codigo == 1 and "Time is up" in out


def test_o_estado_de_um_exame_acabado(capsys, tmp_path, pasta):
    """`--status` said «level 3/2» once every level was passed."""
    comeca_exame(capsys, tmp_path, pasta)
    for _ in range(4):
        _responde(pasta)
        codigo, _ = _corre(capsys, tmp_path, pasta, "--grade")
        assert codigo == 0
    codigo, out = _corre(capsys, tmp_path, pasta, "--status")
    assert codigo == 0
    assert "Exam complete" in out and "5/4" not in out


def test_a_revisao_traz_o_que_foi_resolvido_ha_dias(capsys, tmp_path, pasta):
    import time

    from ft42.core.progress import Progress

    _, out = _corre(capsys, tmp_path, pasta, "--review", "--status")
    assert "Nothing to review" in out
    with Progress(tmp_path / "p.db") as p:
        p.record("exame/020-fizzbuzz", passed=False)
        p.record("exame/020-fizzbuzz", passed=True)
        p._conn.execute("UPDATE attempts SET at = ?", (time.time() - 9 * 86400,))
        p._conn.commit()
    codigo, out = _corre(capsys, tmp_path, pasta, "--review", "--status")
    assert codigo == 0 and "fizzbuzz" in out


def test_watch_corrige_quando_o_ficheiro_muda(capsys, tmp_path, pasta,
                                              monkeypatch):
    from ft42 import app, rendu, respostas

    _corre(capsys, tmp_path, pasta, "--status")
    alvo = pasta / "rendu" / "first_word" / "first_word.c"
    gravacoes = iter([_solucao("exame/020-first_word")])

    def dorme(_):
        #: The person saves in the editor between two rounds.
        texto = next(gravacoes, None)
        if texto is not None:
            alvo.write_text(texto)

    monkeypatch.setattr(rendu.time, "sleep", dorme)
    with app.Context(tmp_path / "p.db", lang="en") as ctx:
        sessao = respostas.Sessao(pasta)
        conjunto = rendu._conjunto(ctx, "exame", "02")
        corrida = rendu._Corrida(ctx, sessao, conjunto,
                                 ctx.by_id[sessao.actual])
        assert rendu.vigia(corrida, pausa=0, voltas=3) == 0
    out = capsys.readouterr().out
    assert "✔ first_word passed" in out
    assert json.loads((pasta / ".sessao.json").read_text())["actual"] \
        != "exame/020-first_word"


def test_um_exame_acabado_diz_que_acabou_e_recomeca_com_exam(
        capsys, tmp_path, pasta):
    comeca_exame(capsys, tmp_path, pasta)
    _exame(pasta, fim=1.0)
    codigo, out = _corre(capsys, tmp_path, pasta)
    assert codigo == 1 and out.count("Time is up") == 1
    assert "ft42 drill --exam" in out
    assert "1/4, 179:" in comeca_exame(capsys, tmp_path, pasta)
    codigo, out = _corre(capsys, tmp_path, pasta, "--in-order", "--status")
    assert json.loads((pasta / ".sessao.json").read_text())["modo"] == "ordem"
    assert "1/4" not in out


def test_minutes_sem_exam_avisa(capsys, tmp_path, pasta):
    _, out = _corre(capsys, tmp_path, pasta, "--minutes", "5", "--status")
    assert "only counts with --exam" in out
