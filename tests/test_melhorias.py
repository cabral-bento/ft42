"""The improvements from docs/IMPROVEMENTS.md that are not the `rendu`'s."""

from __future__ import annotations

import json

import pytest

from ft42.cli import main
from ft42.core import idioma


@pytest.fixture(autouse=True)
def sem_config(tmp_path, monkeypatch):
    from ft42 import contexto

    monkeypatch.setattr(contexto, "CONFIG", tmp_path / "nunca-escolhida")


def _corre(capsys, tmp_path, *args):
    codigo = main(["--db", str(tmp_path / "p.db"), "--no-color", "--no-clear",
                   *args])
    cap = capsys.readouterr()
    return codigo, cap.out + cap.err


@pytest.mark.parametrize("args", [
    ["read", "pointers"],
    ["path", "libft"],
    ["declare", "--level", "1"],
])
def test_os_comandos_e_flags_sao_em_ingles(capsys, tmp_path, args):
    """The command and flag names are English only; they run and print."""
    (tmp_path / "a").mkdir()
    _, saida = _corre(capsys, tmp_path / "a", "--lang", "en", *args)
    assert saida.strip()


@pytest.mark.parametrize("velho", [
    ["ler", "ponteiros"], ["percurso", "libft"],
    ["declarar", "--nivel", "1"], ["exame"], ["lingua", "en"],
])
def test_os_nomes_portugueses_foram_removidos(tmp_path, velho):
    """The old Portuguese command names are gone, whatever the language."""
    with pytest.raises(SystemExit):
        main(["--db", str(tmp_path / "p.db"), "--no-color", "--no-clear",
              "--lang", "pt", *velho])


def test_a_ajuda_mostra_os_comandos_em_ingles(capsys, tmp_path):
    """Command names are English only, whatever the interface language."""
    for lang in ("en", "pt"):
        with pytest.raises(SystemExit):
            main(["--lang", lang, "--help"])
        out = capsys.readouterr().out
        assert "path" in out and "drill" in out and "exam" in out


def test_declarar_responde_na_lingua_pedida(capsys, tmp_path):
    _, out = _corre(capsys, tmp_path, "--lang", "pt", "declare", "--level", "1")
    assert "conceitos declarados" in out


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
    for comando in (["progress"], ["list"], ["next"], ["read", "pointers"],
                    ["read", "redirecao"], ["read", "argv"], ["path"]):
        _, out = _corre(capsys, tmp_path, "--lang", "en", *comando)
        #: Accented letters are text; what there cannot be are symbols.
        fora = {c for c in out if ord(c) > 127 and not c.isalpha()}
        assert not fora, (comando, fora)


def test_o_max_e_testado_com_numeros_e_nao_com_frases():
    """The importer had given `max` the `first_word` cases: phrases that `atoi`
    reads as length 0. Any `max` that returned 0 passed."""
    from ft42.core.cpack import load_c_pack

    exercicio = {e.id: e for e in load_c_pack()}["exame/021-max"]
    assert all(c.args and c.args[0].lstrip("-").isdigit()
               for c in exercicio.cases)
    assert any(int(c.args[0]) > 1 for c in exercicio.cases)


@pytest.mark.parametrize("conteudo", [
    '{"ft42": 1, "attempts": [{"exercise": "x"}]}',
    '{"ft42": 1, "attempts": 5}',
    '{"ft42": 1, "attempts": [{"exercise": "a", "passed": true, "at": 1}, 7]}',
])
def test_importar_um_ficheiro_estragado_nao_importa_metade(capsys, tmp_path,
                                                            conteudo):
    from ft42.core.progress import Progress

    ficheiro = tmp_path / "e.json"
    ficheiro.write_text(conteudo)
    codigo, out = _corre(capsys, tmp_path, "--lang", "en", "progress",
                         "--import", str(ficheiro))
    assert codigo == 1 and "damaged" in out
    with Progress(tmp_path / "p.db") as p:
        assert p.summary()["total_attempts"] == 0


def test_exportar_para_uma_pasta_que_nao_existe(capsys, tmp_path):
    codigo, out = _corre(capsys, tmp_path, "--lang", "en", "progress",
                         "--export", str(tmp_path / "nao" / "existe.json"))
    assert codigo == 1 and "could not write" in out


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_a_sugestao_de_flag_e_em_ingles(capsys, tmp_path, lang):
    """Flag names are English, so argparse's "did you mean" hint is too."""
    with pytest.raises(SystemExit):
        main(["--lang", lang, "exam", "--minuts", "3"])
    assert "--minutes?" in capsys.readouterr().err


def test_os_textos_em_ingles_mandam_para_os_comandos_ingleses(capsys,
                                                               tmp_path):
    _, out = _corre(capsys, tmp_path, "--lang", "en", "declare", "pipe")
    assert "ft42 declare --forget" in out and "declarar" not in out
