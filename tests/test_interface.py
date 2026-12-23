"""The terminal as an application, the errors that help, and `ft42 project`.

Three requests that came together: the program has to open as an application
(one screen, no scrolling back, with arrows), a mistake has to give a short
hint instead of a traceback or a wall of text, and the project tester has to be
tunable by options — the first, watching the tests run one by one.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.cli import main  # noqa: E402
from ft42.ui import terminal  # noqa: E402


@pytest.fixture(autouse=True)
def lingua_inglesa(tmp_path, monkeypatch):
    """Like someone who never chose: the interface comes in English."""
    from ft42 import app

    monkeypatch.setattr(app, "CONFIG", tmp_path / "nunca-escolhida")


def _corre(capsys, *args: str) -> tuple[int, str, str]:
    with pytest.raises(SystemExit) as saida:
        main(list(args))
    out, err = capsys.readouterr()
    return saida.value.code, out, err


# ===========================================================================
#  Command-line errors: one line, a suggestion, where the help is
# ===========================================================================


def test_um_comando_com_um_erro_de_escrita_tem_sugestao(capsys):
    codigo, out, err = _corre(capsys, "projet")
    assert codigo == 2
    assert "unknown command 'projet'" in err
    assert "did you mean project?" in err
    assert "--help" in err
    assert "usage:" not in err, "a parede do argparse ficou para trás"
    assert out == ""


def test_uma_opcao_do_subcomando_tem_sugestao_do_subcomando(capsys):
    """The unknown option reaches the top parser, which only knows the
    globals: `--verbse` suggested `--versao`."""
    codigo, _, err = _corre(capsys, "project", "--verbse")
    assert codigo == 2
    assert "unknown option '--verbse'" in err
    assert "did you mean --verbose?" in err


def test_sem_nada_parecido_nao_inventa_sugestao(capsys):
    _, _, err = _corre(capsys, "zzzzzzzz")
    assert "did you mean" not in err


def test_os_erros_vem_na_lingua_pedida(capsys):
    _, _, err = _corre(capsys, "--lang", "pt", "projet")
    assert "não conheço o comando 'projet'" in err
    assert "querias dizer project?" in err


def test_um_erro_interno_e_uma_linha_e_nao_um_traceback(capsys, monkeypatch):
    from ft42 import cli

    def rebenta(_args):
        raise RuntimeError("disco cheio")

    monkeypatch.setattr(cli, "_main", rebenta)
    assert main(["list"]) == 1
    err = capsys.readouterr().err
    assert "something went wrong: RuntimeError: disco cheio" in err
    assert "--debug" in err
    assert "Traceback" not in err


def test_com_debug_o_erro_interno_sai_inteiro(monkeypatch):
    from ft42 import cli

    def rebenta(_args):
        raise RuntimeError("disco cheio")

    monkeypatch.setattr(cli, "_main", rebenta)
    with pytest.raises(RuntimeError):
        main(["--debug", "list"])


def test_ctrl_c_sai_em_silencio(capsys, monkeypatch):
    from ft42 import cli

    def interrompe(_args):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "_main", interrompe)
    assert main(["list"]) == 130
    out, err = capsys.readouterr()
    assert out == "" and err.strip() == ""


# ===========================================================================
#  The application screen
# ===========================================================================


def _indicador(a, b, n):
    return f"[{a}-{b}/{n}]"


def test_o_que_cabe_nao_e_cortado():
    janela = terminal.Janela()
    corpo = [f"l{i}" for i in range(5)]
    assert janela.corta(1, corpo, 10, _indicador) == (corpo, False)
    assert janela.no_fim(1) and janela.no_topo(1)


def test_o_que_nao_cabe_e_cortado_com_a_indicacao_de_onde_se_esta():
    janela = terminal.Janela()
    corpo = [f"l{i}" for i in range(30)]
    fatia, cortado = janela.corta(1, corpo, 10, _indicador)
    assert cortado and len(fatia) == 10
    assert fatia[:9] == corpo[:9] and fatia[-1] == "[1-9/30]"
    assert not janela.no_fim(1)

    janela.avanca(1, 100)
    fatia, _ = janela.corta(1, corpo, 10, _indicador)
    assert fatia[-2] == "l29", "avançar para lá do fim pára na última fatia"
    assert fatia[-1] == "[22-30/30]"
    assert janela.no_fim(1)

    janela.recua(1, 1000)
    assert janela.no_topo(1)


def test_cada_ecra_guarda_a_sua_posicao():
    janela = terminal.Janela()
    corpo = [str(i) for i in range(30)]
    janela.corta(1, corpo, 10, _indicador)
    janela.avanca(1, 5)
    janela.corta(2, corpo, 10, _indicador)
    assert janela.corta(1, corpo, 10, _indicador)[0][0] == "5"
    assert janela.corta(2, corpo, 10, _indicador)[0][0] == "0"


def test_as_cores_do_prompt_ficam_invisiveis_para_o_readline():
    """Without the markers, readline counts the colour codes as columns and the
    cursor goes out of alignment when using the arrows."""
    cor = "\x1b[33m  > \x1b[0m"
    assert terminal.prompt_para_readline(cor) == \
        "\x01\x1b[33m\x02  > \x01\x1b[0m\x02"
    assert terminal.prompt_para_readline("  > ") == "  > "


def test_as_teclas_de_uma_letra_nao_entram_no_historico():
    readline = pytest.importorskip("readline")
    readline.clear_history()
    for linha in ("ls -la", "v", "1", "ls -la", "cat ficheiro"):
        readline.add_history(linha)
        terminal.esquece_teclas(linha)
    historico = [readline.get_history_item(i + 1)
                 for i in range(readline.get_current_history_length())]
    assert historico == ["ls -la", "cat ficheiro"]
    readline.clear_history()


def test_fora_de_um_terminal_nao_ha_ecra_alternativo(capsys):
    with terminal.Ecra(ativo=False):
        pass
    assert "\x1b[?1049" not in capsys.readouterr().out


def test_o_ecra_alternativo_fecha_mesmo_com_um_erro(capsys, tmp_path,
                                                    monkeypatch):
    monkeypatch.setattr(terminal, "HISTORICO", tmp_path / "historico")
    with pytest.raises(ValueError):
        with terminal.Ecra(ativo=True):
            raise ValueError
    out = capsys.readouterr().out
    assert out.startswith(terminal.ENTRAR)
    assert out.endswith(terminal.SAIR), "o terminal ficava preso"


# ===========================================================================
#  ft42 project
# ===========================================================================


def test_o_comando_chama_se_project(capsys):
    assert main(["--no-color", "project", "--list-phases"]) == 0
    out = capsys.readouterr().out
    for fase in ("deliverables", "build", "norm", "program", "clean"):
        assert fase in out
    assert "always runs" in out


def test_projeto_ja_nao_e_um_comando(capsys):
    codigo, _, err = _corre(capsys, "projeto")
    assert codigo == 2
    assert "did you mean project?" in err


@pytest.mark.parametrize("args,procura", [
    (["/nao/existe/mesmo"], "does not exist"),
    (["--only", "biuld"], "did you mean build?"),
    (["--skip", "nrom"], "did you mean norm?"),
    (["--subject", "libtf"], "did you mean libft?"),
])
def test_os_enganos_do_project_dao_uma_dica(capsys, args, procura):
    assert main(["--no-color", "project", *args]) == 2
    err = capsys.readouterr().err
    assert procura in err
    assert "Traceback" not in err


def test_um_ficheiro_em_vez_de_uma_pasta(capsys, tmp_path):
    ficheiro = tmp_path / "x.c"
    ficheiro.write_text("int main(void){return 0;}\n")
    assert main(["--no-color", "project", str(ficheiro)]) == 2
    assert "is a file, not a folder" in capsys.readouterr().err


def test_uma_pasta_sem_projeto_sugere_o_subject(capsys, tmp_path):
    assert main(["--no-color", "project", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert "did not recognise" in err
    assert "--subject" in err


def _push_swap_rapido(pasta: Path) -> Path:
    """A push_swap that only compiles: enough for the outer phases."""
    pasta.mkdir()
    (pasta / "main.c").write_text("int main(void)\n{\n\treturn (0);\n}\n")
    (pasta / "Makefile").write_text(
        "NAME = push_swap\n\nall: $(NAME)\n\n$(NAME): main.c\n"
        "\tcc -Wall -Wextra -Werror main.c -o $(NAME)\n\n"
        "clean:\n\trm -f main.o\n\nfclean: clean\n\trm -f $(NAME)\n\n"
        "re: fclean all\n\n.PHONY: all clean fclean re\n")
    return pasta


def test_quiet_e_so_o_veredito(capsys, tmp_path):
    alvo = _push_swap_rapido(tmp_path / "ps")
    main(["--no-color", "project", str(alvo), "--subject", "push_swap",
          "--only", "readme", "-q"])
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 1, out
    assert "would fail" in out[0], "falta-lhe o README"


def test_json_para_maquinas(capsys, tmp_path):
    alvo = _push_swap_rapido(tmp_path / "ps")
    codigo = main(["--no-color", "project", str(alvo), "--subject",
                   "push_swap", "--only", "readme", "--json"])
    dados = json.loads(capsys.readouterr().out)
    assert dados["subject"] == "push_swap"
    assert dados["exit_code"] == codigo
    assert any("README" in f["title"] for f in dados["findings"])
    assert {"severity", "title", "why", "fix", "evidence"} <= \
        set(dados["findings"][0])


def test_verbose_mostra_as_fases_a_correr(capsys, tmp_path):
    alvo = _push_swap_rapido(tmp_path / "ps")
    main(["--no-color", "project", str(alvo), "--subject", "push_swap",
          "--only", "readme", "-v", "--no-notes"])
    out = capsys.readouterr().out
    assert "▸ readme" in out, "a fase com um achado abre um bloco"
    assert "✔ deliverables" in out, "a fase calada fica numa linha"
    assert "README.md" in out
    assert "→ " in out, "a dica de cada achado vem com uma seta"
    assert "▸ program" not in out and "✔ program" not in out, \
        "--only deixou o programa de fora"
    assert "phases you did not ask for" in out, "e o ecrã di-lo"


def test_min_esconde_e_diz_quantos(capsys, tmp_path):
    alvo = _push_swap_rapido(tmp_path / "ps")
    main(["--no-color", "project", str(alvo), "--subject", "push_swap",
          "--only", "readme", "--min", "fail", "--no-notes"])
    out = capsys.readouterr().out
    assert "below --min hidden" in out


# ===========================================================================
#  The engine: chosen phases, stop at the first failure, events
# ===========================================================================


def test_os_eventos_chegam_por_ordem(tmp_path):
    from ft42.core.project import evaluate, load_subjects

    alvo = _push_swap_rapido(tmp_path / "ps")
    eventos = []
    evaluate(alvo, load_subjects()["push_swap"], only={"readme"},
             listener=lambda *e: eventos.append(e[0] if e[0] != "phase"
                                                else f"phase:{e[1]}"))
    fases = [e for e in eventos if e.startswith("phase:")]
    assert fases == ["phase:deliverables", "phase:readme", "phase:build"], \
        "as bloqueantes correm sempre; o resto só o que --only pede"
    assert eventos.count("phase_end") == 3
    assert "finding" in eventos


def test_fail_fast_para_na_primeira_fase_que_falha(tmp_path):
    from ft42.core.project import evaluate, load_subjects

    alvo = _push_swap_rapido(tmp_path / "ps")
    fases = []
    evaluate(alvo, load_subjects()["push_swap"], fail_fast=True,
             listener=lambda *e: e[0] == "phase" and fases.append(e[1]))
    #  Without a README, the readme phase leaves a block and stops there.
    assert fases[-1] == "readme", fases


def test_o_relatorio_avisa_cada_caso():
    from ft42.core.verdict import Report

    vistos = []
    report = Report(target="x", listener=lambda *e: vistos.append(e))
    report.case("um", True, "3 operações")
    report.case("dois", False, "não ordena")
    assert (report.passed_cases, report.total_cases) == (1, 2)
    assert vistos[0] == ("case", "um", True, "3 operações", None)
    assert vistos[1][:3] == ("case", "dois", False)
