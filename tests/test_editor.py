"""The `e` key: the person's own editor, on this terminal, and back.

Whoever has a single terminal had to quit ft42 to write the answer. The editors
here are scripts of a few lines, written by each test: they write a file, fail,
die or leave the terminal in a mess, and none waits for anybody.
"""

from __future__ import annotations

import itertools
import os
import re
import shlex
import sys
import termios
from pathlib import Path

import pytest

from ft42 import app
from ft42.ui import exercicio, terminal
from terminal24 import PROMPT, RAIZ, Sessao, desenha, ft42
from test_cartao import (  # noqa: F401  the first two are fixtures
    abre_ctx, casa, ERRADO, LINGUAS, confere_a_falha, confere_ao_abrir,
    escreve, ficheiro, linha_do_caminho)

C = "exame/020-ft_strlen"
ALVO = "ft42-rendu/rendu/ft_strlen/ft_strlen.c"
#: Longer than any other, and with what must not reach the terminal.
COMPRIDO = "o-meu-editor-" * 12 + "\x1b[2J"


def programa(pasta: Path, nome: str, *linhas: str) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    feito = pasta / nome
    feito.write_text("\n".join(("#!/bin/sh", *linhas)) + "\n")
    feito.chmod(0o755)
    return feito


def abre_no_terminal(casa, *linhas, eid=C, **como):
    """The exercise on a real terminal, with an editor that does `linhas`."""
    ed = programa(casa / "os meus", "ed-falso", *linhas)
    return ft42("--lang", "pt", "shell", eid, home=casa,
                extra={"VISUAL": shlex.quote(str(ed))}, **como)


#: What starts the body of the screen of a file, and what its band says when
#: there is nothing else to say: none of these is a message.
DO_CARTAO = re.compile(r" {2,}|— | (Ficheiro|File|Fichier|Pasta|Folder|Dossier"
                       r"|Pista|Solução|Rank|Do que acabaste)\b|──")
DA_FAIXA = re.compile(r" (✔|✘|⚠|Escreve a resposta|Write the answer"
                      r"|Écris la réponse|Exame|Já tens um|You already have an|Tu as déjà un"
                      r"|A seguir: )")


def no_fundo(vt) -> str:
    """The message on the screen, on one line: under the band, or in it."""
    linhas = vt.linhas()
    corpo = list(itertools.takewhile(bool, linhas[5:]))
    if corpo and not DO_CARTAO.match(corpo[0]):
        return " ".join(" ".join(corpo).split())
    return "" if DA_FAIXA.match(linhas[2]) else linhas[2].strip()


# ===========================================================================
#  Which editor
# ===========================================================================


@pytest.mark.parametrize("visual, editor, ha, qual", [
    ("a --wait", "b", "a b vim", ("a", "--wait")),
    ("", "b", "a b vim", ("b",)),
    ("  ", "b", "b vim", ("b",)),
    ("nao-existe", "b", "b vim", ("b",)),
    ("'a", "b", "a b vim", ("b",)),
    ("a b' c", "nao-existe -n", "a b vim nano vi", ("nano",)),
    (None, None, "vi nano vim", ("nano",)),
    (None, None, "vi vim", ("vim",)),
    (None, None, "vi", ("vi",)),
    ("a", "''", "", None),
])
def test_que_editor(tmp_path, monkeypatch, visual, editor, ha, qual):
    """`$VISUAL`, `$EDITOR`, `nano`, `vim`, `vi`: the first one that exists."""
    for nome in ha.split():
        programa(tmp_path, nome)
    monkeypatch.setenv("PATH", str(tmp_path))
    for var, valor in (("VISUAL", visual), ("EDITOR", editor)):
        if valor is None:
            monkeypatch.delenv(var, raising=False)
        else:
            monkeypatch.setenv(var, valor)
    assert terminal.editor() == (
        qual and (str(tmp_path / qual[0]), *qual[1:]))


def test_que_editor_com_caminho(tmp_path, monkeypatch):
    """Quotes for a path with spaces, and a relative one made absolute: it is
    in the answer's folder that it runs."""
    ed = programa(tmp_path / "os meus", "ed")
    monkeypatch.setenv("VISUAL", f"'{ed}' -n '+ 1'")
    assert terminal.editor() == (str(ed), "-n", "+ 1")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VISUAL", "'os meus/ed'")
    assert terminal.editor() == (str(ed),)


# ===========================================================================
#  There and back
# ===========================================================================


@pytest.mark.parametrize("eid, alvo", [
    (C, ALVO),
    ("make/007", "ft42-rendu/rendu/make-007/Makefile"),
])
def test_e_abre_o_ficheiro_certo_e_volta(casa, eid, alvo):
    """The same exercise, no attempt spent; and it is enter that grades."""
    with app.Context(casa / "x.db", lang="pt") as ctx:
        e = ctx.by_id[eid]
        (casa / "certo").write_text(e.solution)
    diz = casa / "diz"
    with abre_no_terminal(
            casa, "test -t 0 && test -t 1 && t=tty",
            f'{{ echo "$#:$1"; pwd; echo $t; stty -a | grep -ow -e -*icanon; '
            f'echo "$LINES$COLUMNS"; }} > {diz}',
            f'cp {casa}/certo "$1"', eid=eid) as s:
        s.le()
        assert s.vt.onde("e abrir no ed-falso")
        s.linha("e")
        assert (casa / alvo).read_text() == e.solution
        assert diz.read_text().splitlines() == [
            f"1:{casa / alvo}", str((casa / alvo).parent), "tty", "icanon",
            ""]
        assert s.vt.onde(e.title) and s.vt.onde(f"~/{alvo}")
        assert not no_fundo(s.vt) and "✘" not in s.vt.linhas()[2]
        s.linha("", limite=60)
        dito, = (l for l in s.vt.linhas() if "✔ Certo: " in l)
        assert dito.endswith(f" {e.title}")
        s.linha("q")
        assert s.fecha() == 0


def test_o_erro_sai_do_cartao_quando_o_ficheiro_muda(abre_ctx, casa,
                                                     monkeypatch):
    """The error is of the file that was graded, and not of the new one."""
    ctx = abre_ctx()
    e = ctx.by_id[C]
    escreve(ctx, e, ERRADO)
    for linha, fica in (("sleep 0", True), ('cp "$1" x; cat x > "$1"', True),
                        ('echo outra >> "$1"', False)):
        monkeypatch.setenv("VISUAL", shlex.quote(str(
            programa(casa, "ed-falso", linha))))
        *_, falhou, voltou = desenha(ctx, exercicio.abre(ctx, e), ["", "e"])
        assert falhou.onde("✘ caso 1")
        assert bool(voltou.onde("✘ caso 1")) == fica, linha
        if not fica:
            assert voltou.onde("Escreve a resposta") == 3


def test_sem_editor_diz_o_que_fazer(abre_ctx, monkeypatch, tmp_path):
    """The card is the one without the key, and `e` says what to install."""
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.delenv("VISUAL")
    for lang in LINGUAS:
        ctx = abre_ctx(lang)
        aberto, depois = desenha(ctx, exercicio.abre(ctx, ctx.by_id[C]), ["e"])
        confere_ao_abrir(aberto, ctx.by_id[C])
        for vt in (aberto, depois):
            assert linha_do_caminho(vt, ctx.by_id[C]) <= 12
            assert not re.search(r"\b(tecla e|e key|touche e)\b",
                                 " ".join(vt.linhas()))
        assert not no_fundo(aberto)
        for nome in ("vim", "nano", "$EDITOR"):
            assert nome in no_fundo(depois), (lang, nome)


def test_sem_pasta_nao_se_abre_o_editor(abre_ctx, casa, monkeypatch):
    """It would only say it cannot save after everything is typed."""
    (casa / "ft42-rendu").write_text("um ficheiro")
    monkeypatch.setenv("VISUAL", str(programa(
        casa, "ed-falso", f"touch {casa}/correu")))
    ctx = abre_ctx()
    *_, vt = desenha(ctx, exercicio.abre(ctx, ctx.by_id[C]), ["e"])
    assert vt.onde("⚠ Não consegui usar") and not no_fundo(vt)
    assert not (casa / "correu").exists()


def test_so_num_ficheiro_e_num_terminal(abre_ctx, monkeypatch):
    """In the shell what is typed is the answer; in a pipe there is no terminal
    to lend."""
    ctx = abre_ctx()

    def teclas(eid):
        return {k.key for k in exercicio.abre(ctx, ctx.by_id[eid]).extra_keys()}

    monkeypatch.setattr(terminal, "interativo", lambda: True)
    assert "e" in teclas(C) and "e" not in teclas("shell/001")
    monkeypatch.setattr(terminal, "interativo", lambda: False)
    assert "e" not in teclas(C)


@pytest.mark.parametrize("lang, frase", [
    ("pt", "A resposta está aberta no ed-falso. O ft42 espera"),
    ("en", "Your answer is open in ed-falso. ft42 waits"),
    ("fr", "Ta réponse est ouverte dans ed-falso. ft42 attend")])
@pytest.mark.parametrize("janela", [True, False])
def test_o_que_se_ve_enquanto_o_editor_esta_aberto(casa, lang, frase, janela):
    """One that opens a window elsewhere, and one that takes the terminal over.

    The first left the shell in sight, as if ft42 had closed. And neither leaves
    anything behind: the terminal ends as if `e` had never been pressed.
    """
    abre, fecha = ("", "") if janela else (
        r"\033[?1049h\033[H\033[2Jo meu ecra\n", r"\033[?1049l")
    ed = programa(casa / "os meus", "ed-falso", f"printf '{abre}'", "read x",
                  f"printf '{fecha}'")
    no_fim = []
    for teclas in ("e", ""):
        with Sessao("sh", "-c", f"echo antes; {shlex.quote(sys.executable)} "
                    f"{shlex.quote(str(RAIZ / 'bin' / 'ft42'))} --lang {lang} "
                    f"shell {C}; echo depois; read x",
                    env=dict(os.environ, HOME=str(casa), TERM="xterm-256color",
                             VISUAL=shlex.quote(str(ed)))) as s:
            s.le()
            if teclas:
                visto = frase if janela else "o meu ecra"
                s.linha("e", pronto=lambda vt: vt.onde(visto), calma=0)
                linhas = [l for l in s.vt.linhas() if l]
                assert linhas[0].startswith(" " * janela + visto)
                assert "Ctrl-C" in " ".join(linhas) or not janela
                assert len(linhas) <= 2, linhas
                s.linha("")
                assert s.vt.onde("ft_strlen.c") and not s.vt.onde(visto)
                assert s.vt._normal, "ft42 is on its own screen again"
            s.linha("q", pronto=lambda vt: vt.onde("depois"), calma=0)
            no_fim.append(s.vt.linhas())
    assert no_fim[0] == no_fim[1] and no_fim[0][0] == "antes"


# ===========================================================================
#  When it goes wrong
# ===========================================================================


@pytest.mark.parametrize("fim, diz", [
    ("exit 3", "saiu com o código 3"),
    ("kill -9 $$", "morto pelo sinal 9"),
])
def test_um_editor_que_falha_nao_parte_o_terminal(casa, fim, diz):
    """Raw mode, hidden cursor, mouse on, red, and its own screen still open."""
    modos = "?1000 ?1002 ?1003 ?1006 ?2004"
    with abre_no_terminal(
            casa, 'printf gravado > "$1"', "stty raw -echo",
            r"printf '\033[?1049h\033[2J\033[31m\033[?25l'"
            + "".join(rf"'\033[{m}h'" for m in modos.split()), fim) as s:
        s.le()
        antes, escrito = termios.tcgetattr(s.fd), len(s.bruto)
        s.linha("e")
        assert termios.tcgetattr(s.fd) == antes
        assert diz in no_fundo(s.vt)
        assert (casa / ALVO).read_text() == "gravado"
        #: The last word on each mode is ft42's.
        depois = s.bruto[escrito:]
        for modo in modos.split():
            assert depois.rfind(f"{modo}l") > depois.rfind(f"{modo}h") >= 0
        assert depois.rfind("?25h") > depois.rfind("?25l") >= 0
        assert depois.rfind("\x1b[0m") > depois.rfind("\x1b[31m") >= 0
        #: The next key works, and leaving gives the terminal back.
        s.linha("n")
        assert s.vt.onde("p texto acima")
        s.linha("q")
        assert s.bruto.rfind("?1049l") > s.bruto.rfind("?1049h")
        assert termios.tcgetattr(s.fd)[3] & termios.ICANON
        assert termios.tcgetattr(s.fd)[3] & termios.ECHO
        assert s.fecha() == 0


def test_um_editor_que_nao_arranca(casa):
    """It exists and can be run, but the system does not know how."""
    with abre_no_terminal(casa) as s:
        (casa / "os meus" / "ed-falso").write_bytes(b"\0\0\0\0")
        s.le()
        s.linha("e")
        assert "Não consegui abrir o ed-falso" in no_fundo(s.vt)
        s.linha("q")
        assert s.fecha() == 0


@pytest.mark.parametrize("tecla, sinal", [("\x03", 2), ("\x1c", 3)])
def test_ctrl_c_no_editor_nao_fecha_o_ft42(casa, tecla, sinal):
    """The editor dies of it, which an ignored signal would not do; ft42 stays,
    and its own Ctrl-C still closes it afterwards."""
    with abre_no_terminal(casa, "ulimit -c 0; echo pronto",
                          "exec sleep 60") as s:
        s.le()
        s.linha("e", pronto=lambda vt: vt.onde("pronto"))
        s.tecla(tecla, limite=20)
        assert f"morto pelo sinal {sinal}" in no_fundo(s.vt)
        assert s.vt.onde("ft_strlen")
        assert s.tecla("\x03") is False
        assert s.fecha() == 0


def test_o_que_se_escreve_a_mais_nao_corrige(casa):
    """Enters typed while the editor closes are not answers."""
    with abre_no_terminal(casa, "stty raw -echo; echo pronto; sleep 1.2",
                          'printf x > "$1"') as s:
        s.le()
        s.linha("e", pronto=lambda vt: vt.onde("pronto"))
        s.envia("\r\r\r")
        s.le()
        assert s.vt.onde("Escreve a resposta") == 3
        s.linha("q")


@pytest.mark.parametrize("lang, frase", [
    ("pt", "Abriu noutra janela?"), ("en", "another window?"),
    ("fr", "une autre fenêtre ?")])
def test_um_editor_que_volta_logo(abre_ctx, casa, monkeypatch, lang, frase):
    """`code` comes back at once, with nothing saved: where did it go?"""
    ctx = abre_ctx(lang)
    e = ctx.by_id[C]
    for linha, avisa in ((":", True), ('echo x > "$1"', False),
                         ("sleep 1.1", False)):
        monkeypatch.setenv("VISUAL", str(programa(casa, "ed-falso", linha)))
        _, vt = desenha(ctx, exercicio.abre(ctx, e), ["e"])
        assert (frase in no_fundo(vt)) == avisa, linha
        assert bool(no_fundo(vt)) == avisa, linha
        confere_ao_abrir(vt, e)


# ===========================================================================
#  The card
# ===========================================================================


@pytest.mark.parametrize("lang", LINGUAS)
def test_com_o_nome_mais_comprido_o_cartao_cabe(abre_ctx, casa, monkeypatch,
                                                lang):
    """One in nine of them all, on opening and after the worst failure."""
    monkeypatch.setenv("VISUAL", shlex.quote(str(programa(casa, COMPRIDO))))
    ctx = abre_ctx(lang)
    for e in [e for e in ctx.exercises if ficheiro(e)][::9]:
        escreve(ctx, e, ERRADO)
        aberto, falhou = desenha(ctx, exercicio.abre(ctx, e), [""])
        confere_ao_abrir(aberto, e)
        confere_a_falha(falhou, e)
        for vt in (aberto, falhou):
            assert re.search(r"  e .*o-meu-editor", " ".join(
                vt.linhas()[20:22])), vt.linhas()


@pytest.mark.parametrize("cols", [40, 60, 120])
def test_em_qualquer_largura(abre_ctx, casa, monkeypatch, cols):
    monkeypatch.setenv("VISUAL", shlex.quote(str(programa(casa, COMPRIDO))))
    ctx = abre_ctx()
    vt, = desenha(ctx, exercicio.abre(ctx, ctx.by_id[C]), cols=cols, rows=60)
    assert vt.linhas()[vt.y] == PROMPT and vt.onde("e abrir no o-meu")
    assert max(map(len, vt.linhas())) <= cols
