"""Scrolling what does not fit: every line is seen, and none by accident twice.

A 96-line statement on a 24-line terminal is read fourteen lines at a time. The
step was half the terminal's height, whatever was showing: with a message in
the footer, ten lines were shown and the next page began at the thirteenth.
"""

from __future__ import annotations

import os
import pty
import re
import select

import pytest

from ft42 import app
from ft42.core import idioma
from ft42.ui import nav, screens, terminal
from ft42.ui.screen import Palette
from terminal24 import desenha, ft42

TAMANHOS = [(80, 24), (80, 50), (40, 24), (120, 24)]
TOTAL = 150
AVISO = ("Ainda não há resposta. Cria `~/ft42-rendu/rendu/ft_strcpy/ft_strcpy.c`"
         " no teu editor e carrega enter outra vez.")


class Texto(nav.Base):
    """Numbered lines. Some are wider than a narrow terminal, like code is."""

    crumb = "texto"

    def draw(self, ctx, canvas) -> None:
        for n in range(1, TOTAL + 1):
            canvas.raw(f" L{n:03d}" + ("\tcódigo;" * 7 if n % 10 == 0 else ""))

    def on_key(self, ctx, action):
        """`8`: a message too long for the band, which goes to the body."""
        return nav.stay(AVISO) if action == 8 else nav.STAY


class Raiz(nav.Base):
    """Opens a **new** text at each `1`, like a list opens exercises."""

    def draw(self, ctx, canvas) -> None:
        canvas.raw(" raiz")

    def on_key(self, ctx, action):
        return nav.push(Texto()) if action == 1 else nav.STAY


@pytest.fixture
def ctx(tmp_path):
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="pt") as contexto:
        yield contexto


def numeros(vt) -> list[int]:
    assert vt.rolou == 0, "o topo do ecrã saiu por cima"
    return [int(m.group(1)) for linha in vt.linhas()
            if (m := re.match(r" L(\d+)", linha))]


@pytest.mark.parametrize("aviso", ["", AVISO], ids=["sem", "com aviso"])
@pytest.mark.parametrize("cols,rows", TAMANHOS)
def test_n_mostra_todas_as_linhas(ctx, cols, rows, aviso):
    """Down with `n` and back up with `a`, with a message halfway each time."""
    def percorre(teclas, aviso=""):
        vistos = desenha(ctx, Texto(), teclas, aviso, cols, rows)
        return [numeros(vt) for vt in vistos]

    #: `8` stays in place, and its message takes lines away.
    desce = percorre(["n", "8"] + ["n"] * 40, aviso)
    assert desce[1][0] == desce[2][0] and len(desce[2]) < len(desce[1])
    paginas = [desce[0], *desce[2:]]
    fim = next(i for i, p in enumerate(paginas) if p[-1] == TOTAL)
    assert paginas[0][0] == 1
    for antes, depois in zip(paginas, paginas[1:fim]):
        assert depois[0] == antes[-1] + 1
    assert paginas[fim][0] <= paginas[fim - 1][-1] + 1, "saltou linhas"
    #: One more, at most: the last line may be folded, with the end below.
    assert paginas[-1] == paginas[fim + 1], "no fim, `n` não sai do sítio"

    sobe = percorre(["n"] * 40 + ["8"] + ["p"] * 40)[41:]
    fim = next(i for i, p in enumerate(sobe) if p[0] == 1)
    for antes, depois in zip(sobe, sobe[1:fim]):
        assert depois[-1] == antes[0] - 1
    assert sobe[fim][-1] >= sobe[fim - 1][0] - 1, "saltou linhas"


def test_num_terminal_baixo_a_mensagem_nao_salta_linhas(ctx):
    """With no room for both, the message is shown with the start of the text:
    `n` goes on from what was seen, any other key goes back to the place, and
    what is under the message is not taken for read."""
    so_o_texto = [numeros(vt) for vt in desenha(ctx, Texto(), ["n"], "", 40, 15)]
    _, longe, vt, depois, volta = desenha(
        ctx, Texto(), ["n", "8", "n", "p"], "", 40, 15)
    assert numeros(longe) == so_o_texto[1]
    assert vt.linhas()[5][1:6] == AVISO.replace("*", "")[:5] and vt.rolou == 0
    visto = numeros(vt)
    assert numeros(depois)[0] == (visto[-1] + 1 if visto else 1)
    assert numeros(volta)[0] == 1
    *_, vt = desenha(ctx, Texto(), ["n", "8", "9"], "", 40, 15)
    assert numeros(vt) == so_o_texto[1]


@pytest.mark.parametrize("cols,rows", TAMANHOS)
def test_pgdn_no_fim_fica_no_fim(ctx, cols, rows):
    """PgDn never scrolled text: it always went back to the first line."""
    com_n = desenha(ctx, Texto(), ["n"] * 40 + ["p"] * 40, "", cols, rows)
    com_pg = desenha(ctx, Texto(), [terminal.PAG_BAIXO] * 40
                     + [terminal.PAG_CIMA] * 40, "", cols, rows)
    assert [numeros(vt) for vt in com_pg] == [numeros(vt) for vt in com_n]
    assert numeros(com_pg[40])[-1] == TOTAL
    assert numeros(com_pg[-1])[0] == 1


def test_um_ecra_novo_comeca_no_topo(ctx, monkeypatch):
    """The position is saved by `id()`, which Python gives again to another
    object: leaving a text halfway made a later one open halfway.

    Python reuses it when it pleases. Here it always does, for the texts, and
    there is never more than one on the stack.
    """
    monkeypatch.setattr(app, "id", raising=False, value=lambda o: (
        1 if isinstance(o, Texto) else id(o)))
    vistos = desenha(ctx, Raiz(), ["1", "n", "b"] * 3)
    assert [numeros(vt)[0] for vt in vistos[1::3]] == [1] * 3
    assert all(numeros(vt)[0] > 1 for vt in vistos[2::3])


def test_o_cursor_das_setas_nao_prende_a_janela(ctx):
    """With an item marked, `n` was pulled back to it and the rest of the menu
    was never seen. Paging leaves the cursor behind; ↓ marks one in sight."""
    vistos = desenha(ctx, screens.Home(), [terminal.BAIXO, "n", terminal.BAIXO],
                     rows=16)
    assert vistos[1].onde("›   1"), vistos[1].linhas()
    fim = vistos[2]
    assert fim.onde("10  Definições"), fim.linhas()
    assert fim.onde("enter continuar"), "enter deixou de ser do marcado"
    assert vistos[3].onde("10  Definições") and vistos[3].onde("abrir")


@pytest.mark.parametrize("desce,sobe", [
    ("n", "p"), (terminal.PAG_BAIXO, terminal.PAG_CIMA),
    (terminal.DIREITA, "p")], ids=["n", "pgdn", "direita"])
def test_uma_lista_baixa_ve_se_toda_uma_pagina_de_cada_vez(
        ctx, desce, sobe):
    """Twelve items do not fit in 20 lines: PgDn and → skipped the last ones,
    and `p` skipped them on the way back. Now the page is what fits, and each
    press brings the next one."""
    itens = [e.title for e in ctx.track("shell")]
    ecra = screens.Track("shell", "shell")
    vistos = desenha(ctx, ecra, [desce, desce, sobe, sobe], rows=20)
    seguinte = 0
    for vt in vistos[:3]:
        n = sum(1 for li in vt.linhas() if re.match(r"  . \d+ ", li))
        assert 3 <= n < 12
        for titulo in itens[seguinte:seguinte + n]:
            assert vt.onde(titulo[:60]), titulo
        seguinte += n
    assert vistos[3].linhas() == vistos[1].linhas()
    assert vistos[4].linhas() == vistos[0].linhas()


@pytest.mark.parametrize("lingua", idioma.IDIOMAS)
def test_as_teclas_dizem_o_que_falta_ver(tmp_path, lingua):
    """«next» on a statement read as «next exercise». And each key is only on
    the bar while it has something to show."""
    mais, acima, proxima = (
        idioma.TEXTOS[c][idioma.IDIOMAS.index(lingua)]
        for c in ("tecla.mais_texto", "tecla.texto_acima", "tecla.proxima"))
    idioma.define(lingua)
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang=lingua) as ctx:
        vistos = desenha(ctx, Texto(), ["n"] * 40)
        lista = desenha(ctx, screens.Track("shell", "shell"))[0]
    tem = [(bool(vt.onde(f"n {mais}")), bool(vt.onde(f"p {acima}")))
           for vt in (vistos[0], vistos[1], vistos[-1])]
    assert tem == [(True, False), (True, True), (False, True)]
    assert lista.onde(f"n {proxima}") and not lista.onde(f"n {mais}")


def test_entra_corre_ao_chegar_e_nao_ao_desenhar(ctx):
    """What a screen does outside itself runs once per arrival, also on coming
    back to it, and may send the person to another screen."""
    chegadas = []

    class Conta(Raiz):
        def entra(self, ctx):
            chegadas.append("raiz")
            return nav.stay("cheguei")

    vistos = desenha(ctx, Conta(), ["z", "z", "1", "n", "b"])
    assert chegadas == ["raiz", "raiz"]
    assert [bool(vt.onde("cheguei")) for vt in vistos] == [
        True, False, False, False, False, True]

    class Desvia(nav.Base):
        def entra(self, ctx):
            return nav.replace(Texto())

    assert numeros(desenha(ctx, Desvia())[0])[0] == 1

    class Sai(nav.Base):
        def entra(self, ctx):
            return nav.QUIT

    assert desenha(ctx, Sai()) == []


def test_uma_palavra_chega_ao_ecra_e_pode_levar_ao_topo(ctx):
    """`grademe` on a screen that takes keys; the verdict is at the top."""
    class Corrige(Texto):
        def on_text(self, ctx, text):
            if text == "grademe":
                return nav.Step(nav.Outcome.STAY, topo=True)
            return super().on_text(ctx, text)

    vistos = desenha(ctx, Corrige(), ["n", "n", "outra", "grademe"])
    assert vistos[3].onde("Não conheço 'outra'")
    assert numeros(vistos[3])[0] == numeros(vistos[2])[0] > 1
    assert numeros(vistos[4])[0] == 1


def test_descarta_as_teclas_por_ler(monkeypatch, tmp_path):
    """Three impatient enters during a correction are not three answers."""
    mestre, escravo = pty.openpty()
    try:
        with open(escravo, closefd=False) as entrada:
            monkeypatch.setattr("sys.stdin", entrada)
            os.write(mestre, b"\n\n\n")
            assert select.select([escravo], [], [], 2)[0]
            terminal.descarta_teclas()
            assert not select.select([escravo], [], [], 0.1)[0]
    finally:
        os.close(mestre)
        os.close(escravo)
    #: Without a terminal there is nothing to discard, and nothing breaks.
    with open(tmp_path / "vazio", "w+") as entrada:
        monkeypatch.setattr("sys.stdin", entrada)
        terminal.descarta_teclas()


@pytest.mark.parametrize("cols,rows", TAMANHOS)
def test_num_terminal_a_serio(tmp_path, cols, rows):
    """The same with the real program: a statement with `n`, a menu with PgDn."""
    def faixa(s):
        assert s.vt.rolou == 0
        m = re.search(r"(\d+) more lines?: n", "\n".join(s.vt.linhas()))
        return int(m.group(1)) if m else 0

    with ft42("--lang", "en", "shell", "exame/023-flood_fill", home=tmp_path,
              cols=cols, rows=rows) as s:
        assert s.le()
        vistas = [faixa(s)]
        #: How many are left goes down to none, and never up.
        while vistas[-1]:
            assert s.linha("n")
            vistas.append(faixa(s))
            assert vistas[-1] < vistas[-2]
        assert s.linha("q") is False

    if rows >= 24 and cols >= 80:
        return  # the whole menu fits
    with ft42("--lang", "en", home=tmp_path, cols=cols, rows=rows) as s:
        assert s.le()
        for _ in range(6):
            assert s.tecla("\x1b[6~")
        assert faixa(s) == 0
        assert s.linha("q") is False
