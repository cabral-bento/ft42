"""The emulator the screen tests trust: it has to see what a terminal shows.

If it kept a line that scrolled off the top, or joined a path split in two,
every screen test would pass with the person seeing something else.
"""

from __future__ import annotations

import os
import sys

import pytest

from terminal24 import PROMPT, Sessao, Vt, desenha, ft42

#: Thirty lines and the prompt: seven do not fit in 24.
TRINTA = "".join(f"linha {n:02d}\r\n" for n in range(1, 31)) + PROMPT


def test_o_que_passa_das_24_linhas_nao_se_ve():
    vt = Vt()
    vt.escreve(TRINTA)
    assert vt.onde("linha 07") == 0, "saiu por cima e conta como visível"
    assert vt.onde("linha 08") == 1
    assert vt.onde("linha 30") == 23
    assert vt.linha_do_cursor() == PROMPT
    assert vt.rolou == 7


def test_num_processo_a_serio_tambem_nao(tmp_path):
    """The same on a real pseudo-terminal, which also has to be 24x80."""
    programa = ("import os; print(os.get_terminal_size());"
                "[print(f'linha {n:02d}') for n in range(1, 31)];"
                f"input({PROMPT!r})")
    with Sessao(sys.executable, "-c", programa, cwd=tmp_path) as s:
        assert s.le()
        assert "columns=80, lines=24" in s.bruto
        assert s.vt.onde("linha 07") == 0
        assert s.vt.onde("linha 30") == 23
        assert s.linha() is False, "o programa acabou"
        assert s.fecha() == 0


def test_um_texto_partido_em_duas_linhas_nao_conta():
    """A path that breaks at column 80 is not one that can be copied."""
    vt = Vt()
    vt.escreve(" " * 70 + "~/ft42-rendu/rendu")
    assert vt.onde("~/ft42-ren") == 1
    assert vt.onde("~/ft42-rendu/rendu") == 0


def test_oitenta_colunas_certas_nao_abrem_outra_linha():
    """The ruler takes the 80 columns: a line break after it is only one."""
    vt = Vt()
    vt.escreve("═" * 80 + "\r\nfim")
    assert vt.onde("fim") == 2


def test_limpar_e_voltar_do_ecra_da_aplicacao():
    """What was on the terminal comes back; what ft42 drew does not stay."""
    vt = Vt()
    vt.escreve("$ ft42\r\n\x1b[?1049h\x1b[H\x1b[31mmenu\x1b[0m")
    assert (vt.onde("$ ft42"), vt.onde("menu")) == (0, 1)
    vt.escreve("\x1b[H\x1b[2Joutro")
    assert (vt.onde("menu"), vt.onde("outro")) == (0, 1)
    vt.escreve("\x1b[?1049l$ ")
    assert (vt.onde("$ ft42"), vt.onde("outro")) == (1, 0)


def test_uma_sequencia_que_nao_conhece_e_um_erro():
    """Ignoring it would show a screen the terminal does not have."""
    with pytest.raises(ValueError, match="unknown"):
        Vt().escreve("\x1b[5;10r")


def test_uma_sequencia_partida_entre_duas_leituras():
    vt = Vt()
    for pedaco in ("abc\x1b", "[", "2", "J\x1b[Hd"):
        vt.escreve(pedaco)
    assert vt.linhas()[0] == "d"


@pytest.mark.parametrize("lingua", ["pt", "en", "fr"])
def test_em_memoria_ve_se_o_mesmo_que_no_terminal(tmp_path, lingua):
    """`desenha` is only worth it if it shows what the real command shows.

    The menu fits in 24 lines, whole; the list of a track is the second screen.
    """
    from ft42 import app
    from ft42.ui import screens
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=True),
                     lang=lingua) as ctx:
        memoria = desenha(ctx, screens.Home(), ["2"])

    with ft42("--lang", lingua, home=tmp_path) as s:
        assert s.le()
        terminal = [s.vt.copia()]
        assert s.linha("2")
        terminal.append(s.vt.copia())
        assert s.linha("q") is False
        assert s.fecha() == 0

    assert [vt.linhas() for vt in memoria] == [vt.linhas() for vt in terminal]
    assert [vt.rolou for vt in memoria] == [0, 0]
    assert memoria[0].onde("    9   ")
    assert memoria[0].linhas() != memoria[1].linhas()
    assert os.listdir(tmp_path / ".ft42"), "a home do teste não foi usada"
