"""Ctrl-C stops the grading and nothing else, and a line that is not an answer
is not graded.

What each door says when there is no verdict is the table of `test_duas_portas`.
Here it is a real terminal of 80x24, with the attempts read from the disk.
"""

from __future__ import annotations

import contextlib
import dataclasses
import os
import signal
import sqlite3
import time
from pathlib import Path

import pytest

from ft42 import app, correcao, rendu, respostas
from ft42.core import corretor, idioma, runner
from ft42.core.trilhos import em_ficheiro
from ft42.core.verdict import Report
from ft42.ui import exercicio
from ft42.ui.screen import Palette
from terminal24 import desenha, ft42

C = "exame/020-fizzbuzz"
PARADA = {"pt": "Paraste a correção: não conta como tentativa.",
          "en": "You stopped the grading: it does not count as an attempt.",
          "fr": "Tu as arrêté la correction : cela ne compte pas comme"}
NAO_E = {"pt": "`{}` não é um comando, por isso não conta como tentativa.",
         "en": "`{}` is not a command, so it does not count as an attempt.",
         "fr": "`{}` n'est pas une commande : cela ne compte pas comme"}


def tentativas(home: Path) -> list[tuple]:
    base = home / ".ft42" / "progress.db"
    with contextlib.closing(sqlite3.connect(base)) as con:
        return con.execute("SELECT exercise, passed FROM attempts "
                           "ORDER BY id").fetchall()


def vivos(nome: str) -> list[int]:
    """The processes with `nome` in their command, whoever started them."""
    achados = []
    for pasta in Path("/proc").glob("[0-9]*"):
        with contextlib.suppress(OSError):
            if nome.encode() in (pasta / "cmdline").read_bytes():
                achados.append(int(pasta.name))
    return achados


def espera_por(condicao, prazo: float = 15) -> bool:
    fim = time.monotonic() + prazo
    while not condicao():
        if time.monotonic() > fim:
            return False
        time.sleep(0.02)
    return True


def texto(vt) -> str:
    return " ".join(" ".join(vt.linhas()).split())


def cartao(vt) -> list[str]:
    """What is above the message, which is what the screen is about."""
    linhas = vt.linhas()
    fim = next((n for n, linha in enumerate(linhas)
                if linha.startswith((" › ", "──"))), len(linhas))
    return [linha for linha in linhas[:fim] if linha]


@pytest.mark.parametrize("lang", ["pt", "en", "fr"])
def test_o_ctrl_c_para_so_a_correcao(tmp_path, lang):
    """`shell 5`, an answer that takes 30 s, Ctrl-C: the same screen, no
    attempt, nothing left running; and the next answer is graded."""
    #: A time of its own, so as not to mistake somebody else's `sleep`.
    dorme = f"30.0{os.getpid()}{lang.encode().hex()}".translate(
        str.maketrans("abcdef", "123456"))
    with ft42("--lang", lang, "shell", "5", home=tmp_path) as s:
        s.le()
        antes = cartao(s.vt)
        s.envia(f"sleep {dorme}\r")
        assert espera_por(lambda: vivos(dorme))
        assert s.tecla("\x03"), "ft42 closed"
        #: The same, but for the message, which takes line 3.
        assert cartao(s.vt)[3:] == antes[3:]
        assert PARADA[lang] in texto(s.vt)
        assert espera_por(lambda: not vivos(dorme), 3)
        assert tentativas(tmp_path) == []
        s.linha("cat poema.txt")
        assert tentativas(tmp_path) == [("shell/005", 1)]


@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
def test_o_ctrl_c_no_exercicio_de_um_ficheiro(tmp_path):
    """What the card said had failed was another answer: it goes away."""
    alvo = tmp_path / "ft42-rendu" / "rendu" / "fizzbuzz" / "fizzbuzz.c"
    with ft42("--lang", "pt", "shell", C, home=tmp_path) as s:
        s.le()
        alvo.write_text("int\tmain(void)\n{\n\treturn (0);\n}\n")
        s.linha()
        assert "✘" in texto(s.vt)
        alvo.write_text("int\tmain(void)\n{\n\tvolatile int i = 0;\n"
                        "\twhile (1)\n\t\ti = !i;\n}\n")
        s.envia("\r")
        time.sleep(1)  # it is compiling, or running: both are the grading
        assert s.tecla("\x03"), "ft42 closed"
        assert PARADA["pt"] in texto(s.vt) and "✘" not in texto(s.vt)
        assert tentativas(tmp_path) == [(C, 0)]


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    idioma.define("pt")
    with app.Context(tmp_path / ".ft42" / "progress.db",
                     palette=Palette(enabled=False), lang="pt") as ctx:
        yield ctx


@pytest.fixture
def com_ctrl_c():
    """As on a terminal: a suite started in the background has it ignored."""
    antes = signal.signal(signal.SIGINT, signal.default_int_handler)
    yield
    signal.signal(signal.SIGINT, antes)


def test_o_segundo_ctrl_c_nao_corta_a_limpeza(ctx, com_ctrl_c, monkeypatch):
    """The first one stops the answer; pressing it again while its processes
    are stopped and its folder deleted would leave them behind."""
    limpo = []

    def corrige(*_):
        try:
            os.kill(os.getpid(), signal.SIGINT)
            time.sleep(1)
        finally:
            os.kill(os.getpid(), signal.SIGINT)
            limpo.append(True)

    antes = signal.getsignal(signal.SIGINT)
    monkeypatch.setattr(corretor, "corrige", corrige)
    with pytest.raises(correcao.Parada):
        correcao.corrige(ctx, ctx.by_id["shell/005"], "pwd", 1)
    assert limpo and signal.getsignal(signal.SIGINT) is antes


def test_um_ctrl_c_que_o_python_engoliu(ctx, com_ctrl_c, monkeypatch):
    """Raised inside a `__del__` it goes nowhere: it stops all the same."""
    def corrige(*_):
        with contextlib.suppress(KeyboardInterrupt):
            os.kill(os.getpid(), signal.SIGINT)
            time.sleep(1)
        return Report("x")

    monkeypatch.setattr(corretor, "corrige", corrige)
    with pytest.raises(correcao.Parada):
        correcao.corrige(ctx, ctx.by_id["shell/005"], "pwd", 1)
    assert ctx.progress.stats("shell/005").attempts == 0


@pytest.mark.parametrize("ignorado", [True, False], ids=["ignored", "thread"])
def test_onde_nao_ha_ctrl_c_corrige_na_mesma(ctx, com_ctrl_c, monkeypatch, ignorado):
    """In the background it is ignored, and stays so; and only the main thread
    may set it."""
    import threading

    monkeypatch.setattr(corretor, "corrige", lambda *_: (
        ignorado and os.kill(os.getpid(), signal.SIGINT), Report("x"))[1])
    feito = []

    def vai():
        with correcao._para_com_ctrl_c():
            feito.append(corretor.corrige())

    antes = signal.getsignal(signal.SIGINT)
    if ignorado:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            with contextlib.suppress(KeyboardInterrupt):
                vai()
        finally:
            signal.signal(signal.SIGINT, antes)
    else:
        fio = threading.Thread(target=vai)
        fio.start()
        fio.join()
    assert len(feito) == 1


@pytest.mark.parametrize("lang", ["pt", "en", "fr"])
def test_o_que_nao_e_resposta_nao_conta(tmp_path, lang):
    """A search and the number of a list, typed where the answer goes: at once
    or after an enter. A command written with its path is an answer."""
    with ft42("--lang", lang, "shell", "5", home=tmp_path) as s:
        s.le()
        for escrito in ("/arrays", "12", "7"):
            s.linha(escrito)
            assert NAO_E[lang].format(escrito).replace("`", "") \
                in texto(s.vt), escrito
            s.linha()
            s.linha(escrito)
            assert NAO_E[lang].format(escrito).replace("`", "") \
                in texto(s.vt), escrito
        assert tentativas(tmp_path) == []
        s.linha("/bin/ls")
        assert "✘" in texto(s.vt)
        assert tentativas(tmp_path) == [("shell/005", 0)]
        #: And what had failed is still what there is to put right.
        s.linha("/arrays")
        assert "✘" in texto(s.vt)
        s.linha("/bin/cat poema.txt")
        assert tentativas(tmp_path) == [("shell/005", 0), ("shell/005", 1)]


def test_so_e_engano_o_que_nunca_e_resposta(ctx):
    shell = ctx.by_id["shell/005"]
    for escrito in ("/arrays", " /ponteiros ", "/arrays em c", "/ficheiros-é",
                    "/bin", "7", "12", " 2024 "):
        assert correcao.engano(shell, escrito), escrito
    for escrito in ("/bin/ls", "/bin/l?", "/b*/ls", "/nada/ls", "/a|cat",
                    "/x || pwd", "/x;pwd", "$((7))", "7z", "12 || pwd", "-7",
                    "echo 12", "/a\npwd", "12\npwd", "/", ""):
        assert not correcao.engano(shell, escrito), escrito


def test_so_uma_procura_ouve_falar_da_procura(ctx):
    shell = ctx.by_id["shell/005"]
    assert "Para procurar" in correcao.engano(shell, "/arrays")
    assert "Para procurar" not in correcao.engano(shell, "12")


def test_o_que_a_maquina_corre_e_resposta(ctx, tmp_path, monkeypatch):
    """A program can be called `12`."""
    programa = tmp_path / "12"
    programa.write_text("#!/bin/sh\n")
    programa.chmod(0o755)
    monkeypatch.setattr(correcao.jail, "CAMINHO", str(tmp_path))
    assert not correcao.engano(ctx.by_id["shell/005"], "12")
    assert correcao.engano(ctx.by_id["shell/005"], "13")


def test_num_ficheiro_tudo_e_resposta(ctx):
    """It was written and saved: it is graded, whatever it is."""
    de_ficheiro = [e for e in ctx.by_id.values() if em_ficheiro(e)]
    assert len(de_ficheiro) > 500
    assert not [e.id for e in de_ficheiro if correcao.engano(e, "12")]


def test_nenhuma_referencia_e_engano(ctx):
    respostas = [e for e in ctx.by_id.values() if not em_ficheiro(e)]
    assert len(respostas) > 200
    assert not [e.id for e in respostas if correcao.engano(e, e.solution)]


def test_um_engano_nao_fecha_a_solucao(ctx):
    """Nothing was handed in: the screen stays as it was."""
    e = ctx.by_id["shell/005"]
    for _ in range(3):
        ctx.progress.record(e.id, passed=False, seconds=1)
    *_, aberta, depois = desenha(ctx, exercicio.abre(ctx, e),
                                 ["h", "y", "/arrays"])
    assert "cat poema.txt" in texto(aberta)
    assert "cat poema.txt" in texto(depois)


@pytest.mark.parametrize(("pistas", "ditas"), [
    ("um dois", ["um", "dois", "dois", "dois"]),
    #: The ones no failure had shown come with the last, as on the screen.
    ("um dois tres quatro", ["um", "dois", "tres quatro", "tres quatro"])])
@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
def test_a_ultima_pista_fica(ctx, capsys, pistas, ditas):
    e = dataclasses.replace(ctx.by_id[C], hints=tuple(pistas.split()))
    alvo = respostas.resposta(ctx.pasta, e)
    alvo.parent.mkdir(parents=True)
    for n, dita in enumerate(ditas, 1):
        alvo.write_text(f"int\tmain(void)\n{{\n\treturn ({n});\n}}\n")
        capsys.readouterr()
        assert rendu.corrige(ctx, alvo, e, 0) is False
        visto = capsys.readouterr().out
        lidas = visto.partition("pista:")[2].partition("Já podes")[0]
        assert " ".join(lidas.split()).startswith(dita), (n, visto)
        assert ("Já podes ver a solução" in visto) is (n >= 3)
        #: And it is noted down as seen, with the next attempt.
        assert ctx.progress.help_since_last_pass(C) \
            == pistas.split().index(dita.split()[-1]) + 1


@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
def test_o_grade_diz_como_ver_a_solucao(tmp_path):
    """At the third failure; and doing what it says shows it."""
    with ft42("--lang", "pt", "shell", C, home=tmp_path) as s:
        s.le()
    alvo = tmp_path / "ft42-rendu" / "rendu" / "fizzbuzz" / "fizzbuzz.c"
    for n in range(1, 4):
        alvo.write_text(f"int\tmain(void)\n{{\n\treturn ({n});\n}}\n")
        with ft42("--lang", "pt", "drill", "--grade", home=tmp_path) as s:
            s.le(pronto=lambda _: False)
            assert s.fecha() == 1
            assert (s.vt.onde(f"ft42 shell {C}") > 0) is (n == 3)
    with ft42("--lang", "pt", "shell", C, home=tmp_path) as s:
        s.le()
        s.linha("h")
        assert "Queres ver a solução?" in texto(s.vt)
        s.linha("y")
        assert s.vt.onde("SOLUÇÃO")
