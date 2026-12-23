"""Navigating with the arrows: the cursor, the pages and what must never happen."""

from __future__ import annotations

import pytest

from ft42 import app
from ft42.ui import keys, terminal
from ft42.ui.screen import Canvas, Palette


class _Ecra:
    def __init__(self, paginado=False):
        self._p = paginado

    def paginated(self):
        return self._p


OPCOES = [("1", 5), ("2", 6), ("3", 7)]


def test_baixo_comeca_no_primeiro_e_cima_no_ultimo():
    sel = {}
    assert app._seta(terminal.BAIXO, sel, 1, OPCOES, _Ecra(), False,
                     terminal.Janela()) == (None, None)
    assert sel[1] == 0
    sel.clear()
    app._seta(terminal.CIMA, sel, 1, OPCOES, _Ecra(), False, terminal.Janela())
    assert sel[1] == 2


def test_numa_lista_de_uma_pagina_da_a_volta():
    sel = {1: 2}
    app._seta(terminal.BAIXO, sel, 1, OPCOES, _Ecra(), False, terminal.Janela())
    assert sel[1] == 0


def test_numa_lista_paginada_as_pontas_mudam_de_pagina():
    sel = {1: 2}
    assert app._seta(terminal.BAIXO, sel, 1, OPCOES, _Ecra(True), False,
                     terminal.Janela()) == (None, keys.Act.NEXT_PAGE)
    assert sel[1] == 0
    sel = {1: 0}
    assert app._seta(terminal.CIMA, sel, 1, OPCOES, _Ecra(True), False,
                     terminal.Janela()) == (None, keys.Act.PREV_PAGE)
    assert sel[1] == -1  # the last one of the previous page


def test_direita_abre_o_marcado_e_esquerda_volta():
    assert app._seta(terminal.DIREITA, {1: 1}, 1, OPCOES, _Ecra(), False,
                     terminal.Janela()) == ("2", None)
    for seta in (terminal.ESQUERDA, terminal.ESCAPE):
        assert app._seta(seta, {}, 1, OPCOES, _Ecra(), False,
                         terminal.Janela()) == (None, keys.Act.BACK)


def test_sem_lista_as_setas_rolam_o_texto_cortado():
    janela = terminal.Janela()
    app._seta(terminal.BAIXO, {}, 1, [], _Ecra(), True, janela)
    assert janela.inicio[1] == 3


@pytest.mark.parametrize("metodo", ["rows", "options"])
def test_as_listas_registam_as_linhas_que_se_escolhem(metodo):
    canvas = Canvas(Palette(enabled=False), width=60)
    canvas.raw("cabeçalho")
    if metodo == "rows":
        canvas.rows([("", "", "— nível 0"), ("·", "1", "um"), ("·", "2", "dois")])
    else:
        canvas.options([("·", "1", "um", "", False), ("·", "2", "dois", "x", False)])
    assert [k for k, _ in canvas.selecionaveis] == ["1", "2"]
    n = canvas.selecionaveis[1][1]
    antes = canvas.lines[n]
    canvas.destaca(1)
    linha = canvas.lines[n]
    assert linha.startswith("› ") and "dois" in linha
    #: The cursor takes the margin: the line width does not change.
    assert len(linha) == len(antes)


def test_a_janela_rola_ate_ao_cursor():
    janela = terminal.Janela()
    janela.mostra(1, 30, cabem=10)
    assert janela.inicio[1] == 21
    janela.mostra(1, 5, cabem=10)
    assert janela.inicio[1] == 5


def test_fora_de_um_terminal_nao_ha_setas():
    assert not terminal.ha_setas()
