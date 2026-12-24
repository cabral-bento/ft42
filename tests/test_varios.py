"""`core/varios.py`: which files an answer has, and reading them safely."""

from __future__ import annotations

import os
from types import SimpleNamespace as Coisa

import pytest

from ft42.core.gravar import NaoSeLe, le_texto
from ft42.core.varios import (SaiDaPasta, ficheiros, le_resposta, limpa,
                              pedidos, referencia)

UM = Coisa(filename="ft_x.c", solution="int x;\n")
TRES = Coisa(filename="lista.c", solution="C", asked=(
    Coisa(name="lista.h", solution="H", starter=""),
    Coisa(name="soma.c", solution="S", starter="")))
PACOTE = Coisa(filename="principal.py", solution="P", asked=(
    Coisa(name="loja/__init__.py", solution="", starter=""),))


def _escreve(pasta, **textos):
    for nome, texto in textos.items():
        (pasta / nome.replace("_h", ".h").replace("_c", ".c")).write_text(texto)


def test_o_que_se_pede_e_a_referencia():
    assert pedidos(UM) == ("ft_x.c",)
    assert pedidos(TRES) == ("lista.c", "lista.h", "soma.c")
    assert referencia(UM) == "int x;\n"
    assert referencia(TRES) == {"lista.c": "C", "lista.h": "H", "soma.c": "S"}


def test_os_ficheiros_vao_por_ordem_e_so_os_pedidos():
    assert ficheiros(UM, "t") == {"ft_x.c": "t"}
    dados = ficheiros(TRES, {"../fora.c": "x", "soma.c": "s", "lista.c": "c"})
    assert list(dados.items()) == [("lista.c", "c"), ("soma.c", "s")]


def test_limpa_as_meias_letras_nas_duas_formas():
    assert limpa("a\udcff") == "a?"
    assert limpa({"a.c": "\udcff", "b.c": "é"}) == {"a.c": "?", "b.c": "é"}


def test_um_so_ficheiro_e_a_leitura_de_sempre(tmp_path):
    """Also through a link that leads out, and with the same errors."""
    fora = tmp_path / "fora.c"
    fora.write_bytes(b"a\r\nb\xff")
    (tmp_path / "p").mkdir()
    alvo = tmp_path / "p" / "ft_x.c"
    with pytest.raises(FileNotFoundError):
        le_resposta(UM, alvo)
    alvo.symlink_to(fora)
    (tmp_path / "p" / "outro.c").write_text("")
    assert le_resposta(UM, alvo) == (le_texto(fora), (), ())


def test_diz_os_que_faltam_e_os_que_ninguem_pediu(tmp_path):
    alvo = tmp_path / "lista.c"
    assert le_resposta(TRES, tmp_path / "nada" / "lista.c") == (
        {}, pedidos(TRES), ())
    _escreve(tmp_path, lista_h="h", soma_c="", teste_c="x")
    (tmp_path / "notas.txt").write_text("x")
    (tmp_path / ".lista.c.swp.c").write_text("x")
    (tmp_path / "pasta.c").mkdir()
    lida = le_resposta(TRES, alvo)
    #: The main one can be the one missing; an empty file is there.
    assert lida == ({"lista.h": "h", "soma.c": ""}, ("lista.c",), ("teste.c",))


def test_um_pacote_tem_pasta(tmp_path):
    alvo = tmp_path / "principal.py"
    alvo.write_text("p")
    (tmp_path / "loja").write_text("a file where the folder goes")
    assert le_resposta(PACOTE, alvo).faltam == ("loja/__init__.py",)
    (tmp_path / "loja").unlink()
    (tmp_path / "loja").mkdir()
    (tmp_path / "loja" / "__init__.py").write_text("")
    (tmp_path / "loja" / "extra.py").write_text("")
    (tmp_path / "outra").mkdir()
    (tmp_path / "outra" / "longe.py").write_text("")
    assert le_resposta(PACOTE, alvo) == (
        {"principal.py": "p", "loja/__init__.py": ""}, (), ("loja/extra.py",))


def test_uma_ligacao_para_fora_nao_se_le(tmp_path):
    (tmp_path / "segredo").write_text("SEGREDO")
    pasta = tmp_path / "p"
    pasta.mkdir()
    alvo = pasta / "lista.c"
    _escreve(pasta, lista_c="c", soma_c="s")
    (pasta / "lista.h").symlink_to(tmp_path / "segredo")
    with pytest.raises(SaiDaPasta) as erro:
        le_resposta(TRES, alvo)
    assert erro.value.filename == str(pasta / "lista.h")
    #: Inside the folder it is a file like the others; and the folder itself
    #: can be reached through a link.
    (pasta / "lista.h").unlink()
    (pasta / "lista.h").symlink_to("soma.c")
    (tmp_path / "atalho").symlink_to(pasta)
    assert le_resposta(TRES, tmp_path / "atalho" / "lista.c").resposta == {
        "lista.c": "c", "lista.h": "s", "soma.c": "s"}


def test_uma_pasta_ligada_para_fora_tambem_nao(tmp_path):
    (tmp_path / "fora").mkdir()
    (tmp_path / "fora" / "__init__.py").write_text("SEGREDO")
    pasta = tmp_path / "p"
    pasta.mkdir()
    (pasta / "loja").symlink_to(tmp_path / "fora")
    with pytest.raises(SaiDaPasta):
        le_resposta(PACOTE, pasta / "principal.py")


@pytest.mark.parametrize("como", ["fifo", "zero", "grande", "pasta", "volta"])
def test_o_que_nao_e_um_ficheiro_nao_prende(tmp_path, como):
    _escreve(tmp_path, lista_c="c", soma_c="s")
    mau = tmp_path / "lista.h"
    if como == "fifo":
        os.mkfifo(mau)
    elif como == "zero":
        mau.symlink_to("/dev/zero")
    elif como == "grande":
        mau.write_bytes(b"a" * ((1 << 20) + 1))
    elif como == "volta":
        mau.symlink_to("lista.h")
    else:
        mau.mkdir()
    with pytest.raises(OSError if como == "volta" else NaoSeLe) as erro:
        le_resposta(TRES, tmp_path / "lista.c")
    assert erro.value.filename == str(mau)
    assert getattr(erro.value, "grande", False) == (como == "grande")
