"""As melhorias de docs/MELHORIAS.md que não são do `rendu`."""

from __future__ import annotations

import json

import pytest

from ft42.cli import main
from ft42.core import idioma


@pytest.fixture(autouse=True)
def sem_config(tmp_path, monkeypatch):
    from ft42 import app

    monkeypatch.setattr(app, "CONFIG", tmp_path / "nunca-escolhida")


def _corre(capsys, tmp_path, *args):
    codigo = main(["--db", str(tmp_path / "p.db"), "--no-color", "--no-clear",
                   *args])
    cap = capsys.readouterr()
    return codigo, cap.out + cap.err


@pytest.mark.parametrize("ingles,portugues", [
    (["read", "pointers"], ["ler", "ponteiros"]),
    (["path", "libft"], ["percurso", "libft"]),
    (["declare", "--level", "1"], ["declarar", "--nivel", "1"]),
])
def test_os_comandos_tem_nome_ingles(capsys, tmp_path, ingles, portugues):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    a = _corre(capsys, tmp_path / "a", "--lang", "en", *ingles)
    b = _corre(capsys, tmp_path / "b", "--lang", "en", *portugues)
    #: O `read` sem terminal sai com 1 nos dois casos: o que importa é
    #: que os dois nomes façam exactamente o mesmo.
    assert a == b and a[1].strip()


def test_a_ajuda_mostra_primeiro_o_nome_da_lingua(capsys, tmp_path):
    with pytest.raises(SystemExit):
        main(["--lang", "en", "--help"])
    assert "path (percurso)" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["--lang", "pt", "--help"])
    assert "percurso (path)" in capsys.readouterr().out


def test_declarar_responde_na_lingua_pedida(capsys, tmp_path):
    _, out = _corre(capsys, tmp_path, "--lang", "pt", "declarar", "--nivel", "1")
    assert "conceito(s) declarado(s)" in out


def test_next_mostra_o_trilho(capsys, tmp_path):
    _, out = _corre(capsys, tmp_path, "--lang", "en", "next")
    assert "shell/001" in out


def test_progresso_exporta_e_importa_sem_duplicar(capsys, tmp_path):
    from ft42.core.progress import Progress

    with Progress(tmp_path / "p.db") as p:
        p.record("shell/001", passed=False)
        p.record("shell/001", passed=True)
        p.declare("pipe")
    ficheiro = tmp_path / "p.json"
    assert _corre(capsys, tmp_path, "progress", "--export", str(ficheiro))[0] == 0
    dados = json.loads(ficheiro.read_text())
    assert len(dados["attempts"]) == 2
    outra = tmp_path / "outra"
    outra.mkdir()
    for esperado in ("2 new", "0 new"):
        codigo = main(["--db", str(outra / "p.db"), "--lang", "en",
                       "progress", "--import", str(ficheiro)])
        assert codigo == 0 and esperado in capsys.readouterr().out
    with Progress(outra / "p.db") as p:
        assert p.stats("shell/001").solved
        assert "pipe" in p.declarations()


def test_importar_lixo_falha_com_mensagem(capsys, tmp_path):
    lixo = tmp_path / "lixo.json"
    lixo.write_text('{"x": 1}')
    codigo, out = _corre(capsys, tmp_path, "--lang", "en", "progress",
                         "--import", str(lixo))
    assert codigo == 1 and "could not import" in out


def test_o_127_explica_se_e_mostra_o_erro():
    from ft42.core.shellex import ShellRunner
    from ft42.core.shellpack import load_shell_pack

    idioma.define("en")
    exercicio = {e.id: e for e in load_shell_pack()}["shell/002"]
    achado = ShellRunner(exercicio).check("lss").sorted_findings()[0]
    assert "command not found" in achado.fix
    assert "`lss: command not found`" in achado.fix


def test_o_aspecto_ascii_nao_desenha_nada_fora_do_ascii(capsys, tmp_path,
                                                         monkeypatch):
    from ft42.ui import tema

    monkeypatch.setattr(tema, "CONFIG", tmp_path / "tema")
    (tmp_path / "tema").write_text("ascii")
    for comando in (["progress"], ["list"], ["next"], ["read", "pointers"]):
        _, out = _corre(capsys, tmp_path, "--lang", "en", *comando)
        fora = {c for c in out if ord(c) > 127}
        assert not fora, (comando, fora)


def test_o_max_e_testado_com_numeros_e_nao_com_frases():
    """O importador tinha dado ao `max` os casos do `first_word`: frases que o
    `atoi` lê como comprimento 0. Qualquer `max` que devolvesse 0 passava."""
    from ft42.core.cpack import load_c_pack

    exercicio = {e.id: e for e in load_c_pack()}["exame/021-max"]
    assert all(c.args and c.args[0].lstrip("-").isdigit()
               for c in exercicio.cases)
    assert any(int(c.args[0]) > 1 for c in exercicio.cases)
