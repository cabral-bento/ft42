"""Testes do comando ft42.

Chamam o `main()` directamente com um ficheiro de progresso temporário, para não
tocarem no histórico real em `~/.ft42/`.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ft42.cli import main, wrap  # noqa: E402


@pytest.fixture()
def db(tmp_path) -> Path:
    return tmp_path / "progresso.db"


def run(db: Path, *args: str) -> int:
    return main(["--db", str(db), *args])


# ===========================================================================
#  Comandos não interativos
# ===========================================================================


def test_doctor_corre_e_lista_o_conteudo(db, capsys):
    code = run(db, "doctor")
    out = capsys.readouterr().out
    assert code == 0, "faltam ferramentas nesta máquina"
    assert "50 exercícios de shell" in out
    assert "79 conceitos" in out


def test_list_mostra_os_cinquenta(db, capsys):
    run(db, "list")
    out = capsys.readouterr().out
    assert "001  Onde estou?" in out
    assert "050  Um script robusto" in out
    assert "0/50" in out or "0 de 50" in out or "resolvidos: " in out


def test_list_marca_trancados(db, capsys):
    """Quem acaba de chegar tem quase tudo trancado — e o cadeado tem de aparecer."""
    run(db, "list")
    out = capsys.readouterr().out
    assert "🔒" in out


def test_next_parte_do_nivel_zero(db, capsys):
    run(db, "next")
    out = capsys.readouterr().out
    assert "nível 0" in out
    assert "Onde estou?" in out


def test_progress_mostra_a_escada(db, capsys):
    run(db, "progress")
    out = capsys.readouterr().out
    assert "começar do zero" in out
    assert "perito" in out
    assert "0 de 50" in out


def test_exercicio_inexistente_devolve_erro(db, capsys):
    assert run(db, "shell", "999") == 1
    assert "não encontrei" in capsys.readouterr().out


# ===========================================================================
#  Resolver um exercício
# ===========================================================================


def test_resposta_certa_e_aceita_e_guardada(db, capsys, monkeypatch):
    respostas = iter(["pwd", "", ":sair"])
    monkeypatch.setattr("builtins.input", lambda *_: next(respostas))

    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "CORRECTO" in out

    # E ficou registado: na listagem seguinte aparece resolvido.
    run(db, "list")
    assert "✔ 001" in capsys.readouterr().out


def test_resposta_errada_mostra_o_porque(db, capsys, monkeypatch):
    respostas = iter(["ls", "", ":sair"])
    monkeypatch.setattr("builtins.input", lambda *_: next(respostas))

    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "saída diferente" in out
    assert "esperado" in out


def test_pista_a_pedido_nao_revela_a_solucao(db, capsys, monkeypatch):
    respostas = iter([":pista", ":sair"])
    monkeypatch.setattr("builtins.input", lambda *_: next(respostas))

    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "pista:" in out
    assert "pwd" not in out.split("pista:")[1][:40], "a pista não pode dar a resposta"


def test_pedir_solucao_cedo_e_recusado(db, capsys, monkeypatch):
    respostas = iter([":solucao", ":sair"])
    monkeypatch.setattr("builtins.input", lambda *_: next(respostas))

    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "depois de" in out and "tentativa" in out


def test_solucao_aparece_a_terceira_falha(db, capsys, monkeypatch):
    respostas = iter([
        "uniq votos.txt", "",
        "sort votos.txt", "",
        "cat votos.txt", "",
        ":sair",
    ])
    monkeypatch.setattr("builtins.input", lambda *_: next(respostas))

    run(db, "shell", "22")
    out = capsys.readouterr().out
    assert "Três tentativas" in out
    assert "sort votos.txt | uniq" in out
    assert "pegadilha" in out, "a solução vem com a explicação"


def test_saltar_passa_ao_seguinte(db, capsys, monkeypatch):
    respostas = iter([":saltar", ":sair"])
    monkeypatch.setattr("builtins.input", lambda *_: next(respostas))
    assert run(db, "shell", "1") == 0


def test_reset_apaga_o_historico(db, capsys, monkeypatch):
    respostas = iter(["pwd", "", ":sair"])
    monkeypatch.setattr("builtins.input", lambda *_: next(respostas))
    run(db, "shell", "1")
    capsys.readouterr()

    run(db, "reset", "1")
    assert "apagado" in capsys.readouterr().out

    run(db, "list")
    assert "✔ 001" not in capsys.readouterr().out


def test_interrupcao_nao_estoura(db, capsys, monkeypatch):
    def interromper(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interromper)
    assert run(db, "shell", "1") == 0


# ===========================================================================
#  Formatação do texto
# ===========================================================================


def test_wrap_junta_o_paragrafo_antes_de_refluir():
    """Regressão: a primeira versão refluía linha a linha e o texto saía picado."""
    texto = "Quando abres um terminal, estás sempre dentro\nde uma pasta."
    resultado = wrap(texto)
    assert resultado.count("\n") == 0, f"devia caber numa linha: {resultado!r}"


def test_wrap_preserva_blocos_de_codigo():
    texto = "Faz assim:\n\n    sort f | uniq\n\nE pronto."
    resultado = wrap(texto)
    assert "    sort f | uniq" in resultado


def test_wrap_preserva_listas():
    texto = "Opções:\n\n- `-i` ignora\n- `-v` inverte"
    resultado = wrap(texto)
    assert "- `-i` ignora" in resultado
    assert "- `-v` inverte" in resultado


def test_wrap_separa_paragrafos():
    resultado = wrap("Primeiro parágrafo.\n\nSegundo parágrafo.")
    assert "" in resultado.split("\n")
