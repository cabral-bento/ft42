"""What the band and the key bar say is what the keys do, in the cases where
they did not: with an exam running, with a line marked, with a question open.

Everything is read from an emulated terminal, as the person sees it.
"""

from __future__ import annotations

import os
import re
import shlex

import pytest

import terminal24
from ft42 import app, cli, rendu
from ft42.contexto import Context
from ft42.core.library import LANGS
from ft42.prova import Prova, relogio
from ft42.ui import exercicio, screens, terminal
from ft42.ui.exercicio import ExercicioDeExame, abre
from ft42.ui.screen import Canvas, Linha, Palette
from ft42.ui.terminal import BAIXO, CIMA, ESCAPE, PAG_BAIXO

VOLTA = {"pt": ("Exame a decorrer: ", "voltar ao exame"),
         "en": ("Exam running: ", "back to the exam"),
         "fr": ("Examen en cours : ", "revenir à l'examen")}
#: Its answer has two lines; the other one, only one.
VARIAS, UMA = "shell/121", "shell/001"


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "work"))
    with Context(tmp_path / "p.db", palette=Palette(enabled=False),
                 lang="pt") as aberto:
        yield aberto


def _anda(ctx, *teclas, ecra=None, cols: int = 80):
    return terminal24.desenha(ctx, ecra or screens.Home(), teclas, cols=cols)


def _barra(vt) -> str:
    """The key bar, whole, on one line."""
    linhas = vt.linhas()
    de = max(n for n, li in enumerate(linhas) if li.startswith("──"))
    return " ".join(" ".join(linhas[de + 1:-2]).split())


# -- with an exam running --------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_com_um_exame_enter_volta_a_ele_em_todas_as_listas(ctx, lang):
    """The rank, the ranks, the progress and the tracks offered a practice, and
    enter opened it with the exam's clock on top."""
    ctx.set_lang(lang)
    prova = Prova.comeca(ctx, ctx.pasta, "03", 60)
    titulo, (decorre, volta) = ctx.by_id[prova.actual].title, VOLTA[lang]
    for teclas in ([], ["6"], ["6", "3"], ["6", "4"], ["6", "6"], ["6", "1"],
                   ["9"], ["2"], ["2", "1"], ["2", "13"], ["1", "1"]):
        *_, vt, exame = _anda(ctx, *teclas, "")
        assert vt.linhas()[2:4] == [f" {decorre}{titulo}", f" enter  {volta}"
                                    ], teclas
        assert f"enter {volta}" in _barra(vt), teclas
        assert re.fullmatch(rf"ft42 › .*03.* › {titulo}",
                            terminal24.caminho(exame)), teclas
        assert f"enter {volta}" in " ".join(" ".join(
            _anda(ctx, *teclas, "?")[-1].linhas()).split()), teclas
    #: The practice opens by its number, with nothing of the exam's.
    treino = _anda(ctx, "6", "3", "1")[-1]
    assert "Rank 03" in treino.linhas()[0] and titulo not in treino.linhas()[0]


@pytest.mark.parametrize("lang, exame", [
    ("pt", "exame"), ("en", "exam"), ("fr", "examen")])
@pytest.mark.parametrize("cols", [40, 60, 80, 120])
def test_no_treino_o_relogio_diz_que_e_do_exame(ctx, lang, exame, cols):
    ctx.set_lang(lang)
    prova = Prova.comeca(ctx, ctx.pasta, "03", 180)
    vt = _anda(ctx, "2", "1", "1", cols=cols)[-1]
    topo = vt.linhas()[0]
    assert exame in topo.lower() and vt.rolou == 0 and len(topo) <= cols
    assert re.search(r"\d\d:\d\d$", topo) and "› 1 " in topo
    assert set(vt.linhas()[1]) == {"─"}, "one line"
    assert all(exame in forma.lower() for forma in relogio(prova, False))


@pytest.mark.parametrize("lang", LANGS)
def test_com_um_exame_nada_anuncia_a_ajuda_que_ele_fecha(ctx, lang):
    ctx.set_lang(lang)
    treinos = [[UMA], [UMA, "ls"], [VARIAS], ["python/001"]]
    antes = [_barra(_anda(ctx, *t, ecra=abre(ctx, ctx.by_id[eid]))[-1])
             for eid, *t in treinos]
    assert all(re.search(r"\bh \S.*\bl \S", b) for b in antes)
    #: A hint already open closes too, and is not on the band.
    aberta = abre(ctx, ctx.by_id[UMA])
    _anda(ctx, "h", ecra=aberta)
    Prova.comeca(ctx, ctx.pasta, "03", 60)
    for eid, *teclas in treinos:
        vt = _anda(ctx, *teclas, ecra=abre(ctx, ctx.by_id[eid]))[-1]
        assert not re.search(r"\b[hl] \S", _barra(vt)), eid
        assert "h  " not in vt.linhas()[3], eid
    assert "enter" in _anda(ctx, ecra=aberta)[0].linhas()[3]
    assert not re.search(r"\bl \S", _barra(_anda(ctx, "2", "1")[-1]))
    vt = _anda(ctx, "/ponteiros", "1")[-1]
    assert vt.linhas()[3].strip() and "l  " not in vt.linhas()[3]
    #: Typed all the same, the screen still says why not.
    vt = _anda(ctx, "h", ecra=abre(ctx, ctx.by_id[UMA]))[-1]
    assert vt.onde({"pt": "Tens um exame", "en": "You have an exam",
                    "fr": "Tu as un examen"}[lang])
    fechada = {"pt": "fechada até o exame acabar",
               "en": "closed until the exam is over",
               "fr": "fermée jusqu'à la fin de l'examen"}[lang]
    assert _anda(ctx)[0].onde(fechada) == _anda(ctx)[0].onde("    7   ")


# -- with a line marked ----------------------------------------------------


@pytest.mark.parametrize("em_exame", [False, True])
def test_com_uma_linha_marcada_a_faixa_diz_o_nome_dela(ctx, em_exame):
    """It said «Next: X» over «enter open», which opened another thing."""
    if em_exame:
        Prova.comeca(ctx, ctx.pasta, "03", 60)
    for teclas in ([], ["2"], ["2", "1"], ["6"], ["9"]):
        *_, vt, aberto = _anda(ctx, *teclas, BAIXO, BAIXO, "")
        linha, = (li for li in vt.linhas()[5:19] if li.startswith("› "))
        nome = re.split(r"\s{2,}", linha[8:])[0]
        assert vt.linhas()[2:4] == [f" {nome}", " enter  abrir"], teclas
        assert terminal24.caminho(aberto).endswith(nome), teclas
    #: What happened keeps the line, and is not covered by moving about.
    vt = _anda(ctx, "2", BAIXO, "k")[-1]
    assert "Não conheço 'k'" in vt.linhas()[2] and vt.onde("› → 1 ")


# -- an answer of several lines --------------------------------------------


@pytest.mark.parametrize("lang, solucao, pista", [
    ("pt", "ver a solução", "pista"), ("en", "see the solution", "hint"),
    ("fr", "voir la solution", "indice")])
def test_a_ajuda_cabe_sempre_na_faixa(ctx, lang, solucao, pista):
    ctx.set_lang(lang)
    for eid in (VARIAS, UMA):
        vistos = _anda(ctx, "ls", "ls /", "ls -a",
                       ecra=abre(ctx, ctx.by_id[eid]))
        assert vistos[0].linhas()[3].endswith(f"     h  {pista}"), eid
        assert vistos[-1].linhas()[2].startswith(" ✘"), eid
        assert vistos[-1].linhas()[3].endswith(f"     h  {solucao}"), eid
        ctx.progress.record(eid, passed=True)
        feito = _anda(ctx, ecra=abre(ctx, ctx.by_id[eid]))[0]
        assert feito.linhas()[2].startswith(" ✔"), eid
        assert feito.linhas()[3].endswith(f"     h  {pista}"), eid


@pytest.mark.parametrize("lang, faixa, tecla, aberta", [
    ("pt", "escreve a primeira linha e carrega enter",
     "enter escrever a primeira linha",
     "Escreve um comando por linha. Enter sem nada: corrigir, ou sair se "
     "ainda não escreveste."),
    ("en", "type the first line and press enter", "enter type the first line",
     "Type one command per line. Enter alone: grade, or leave if you have not "
     "typed anything yet."),
    ("fr", "écris la première ligne, puis enter",
     "enter écrire la première ligne",
     "Écris une commande par ligne. Entrée seule : corriger, ou sortir si tu "
     "n'as encore rien écrit.")])
def test_varias_linhas_dizem_uma_so_coisa_do_enter(
        ctx, capsys, monkeypatch, lang, faixa, tecla, aberta):
    ctx.set_lang(lang)
    vt = _anda(ctx, ecra=abre(ctx, ctx.by_id[VARIAS]))[0]
    assert vt.linhas()[3].startswith(f" {faixa}   ")
    assert tecla in _barra(vt)
    monkeypatch.setattr(exercicio, "_le_linha", lambda _: "")
    assert exercicio._read_lines(ctx, varias=True) == ""
    assert " ".join(capsys.readouterr().out.split()) == aberta


# -- a question ------------------------------------------------------------


@pytest.mark.parametrize("lang, qual", [
    ("pt", "Terminar o exame? Não há volta"),
    ("en", "End the exam? You cannot return"),
    ("fr", "Finir l'examen ? C'est sans retour")])
def test_uma_pergunta_so_tem_duas_respostas(ctx, lang, qual):
    ctx.set_lang(lang)
    prova = Prova.comeca(ctx, ctx.pasta, "02", 60)
    exame = ExercicioDeExame(ctx.by_id[prova.actual], prova)
    antes = _anda(ctx, ecra=exame)[0].linhas()
    for outra in ("n", "p", "b", "m", "q", "", "finish", "?", "/", "grademe",
                  "7", BAIXO, CIMA, ESCAPE, PAG_BAIXO):
        vistos = _anda(ctx, "finish", outra, ecra=exame)
        assert len(vistos) == 3, f"{outra!r} closed ft42"
        _, pergunta, depois = vistos
        assert pergunta.linhas()[2] == f" {qual}"
        assert len(qual) <= 36, "whole at 40 columns too"
        assert _barra(pergunta) == " ".join(
            pergunta.linhas()[3].split()), "the bar says what the band says"
        assert not re.search(r": n ─", pergunta.linhas()[19])
        assert depois.linhas()[1:] == antes[1:], outra
        assert ctx.prova is not None, outra
    _anda(ctx, "finish", "Y ", ecra=exame)
    assert ctx.prova is None


@pytest.mark.parametrize("eid, certa", [
    (UMA, "pwd"),
    (VARIAS, "chmod 755 script.sh; ls -l script.sh | cut -d' ' -f1")])
def test_a_resposta_escrita_com_a_pergunta_aberta_nao_se_perde(
        ctx, eid, certa):
    """It was thrown away with no word. With several lines only the first was,
    so the rest was graded alone: a right answer failed, and counted."""
    erra = ("ls", "ls /", "ls -a", "h")
    for outra in ("n", "", BAIXO, "não", "NO ", "non", "sim", "yes", "oui"):
        feitas = ctx.progress.stats(eid).attempts
        vistos = _anda(ctx, *erra, outra, ecra=abre(ctx, ctx.by_id[eid]))
        assert _barra(vistos[-2]).startswith("y "), "the question is open"
        assert not _barra(vistos[-1]).startswith("y ")
        assert ctx.progress.stats(eid).attempts == feitas + 3, outra
    antes = ctx.progress.stats(eid).attempts
    vistos = _anda(ctx, *erra, certa, ecra=abre(ctx, ctx.by_id[eid]))
    assert vistos[-1].linhas()[2].startswith(" ✔")
    assert ctx.progress.stats(eid).attempts == antes + 4


# -- the small ones --------------------------------------------------------


def test_sem_editor_escolhido_abre_se_o_nano(tmp_path, monkeypatch):
    """In `vim` a beginner does not know how to leave."""
    for nome in ("vi", "vim", "nano", "meu"):
        (tmp_path / nome).write_text("#!/bin/sh\n")
        (tmp_path / nome).chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.delenv("EDITOR", raising=False)
    assert terminal.editor() == (os.path.join(tmp_path, "nano"),)
    monkeypatch.setenv("EDITOR", "vim -n")
    assert terminal.editor() == (os.path.join(tmp_path, "vim"), "-n")
    monkeypatch.setenv("VISUAL", "meu")
    assert terminal.editor() == (os.path.join(tmp_path, "meu"),)


def test_o_nome_marcado_perde_a_cor_que_tinha_na_lista():
    """Its colour ends in a reset, which took the bold of the band with it."""
    cores = Palette(enabled=True)
    canvas = Canvas(cores, 80)
    canvas.lista([Linha(1, "nome  " + cores.grey("antigo"))])
    assert canvas.nomes == {"1": "nome  antigo"}


def test_h_com_a_pista_aberta_fecha_a(ctx):
    abre_, pista, fechada, outra = _anda(
        ctx, "h", "h", "h", ecra=abre(ctx, ctx.by_id[UMA]))
    assert pista.onde(" Pista") == 6 and "h fechar a pista" in _barra(pista)
    assert fechada.linhas() == abre_.linhas()
    assert outra.linhas() == pista.linhas()


def test_uma_pista_aberta_sai_da_faixa_quando_comeca_um_exame(ctx):
    """An exam started in another terminal: the band announced `h` with it."""
    def comeca():
        Prova.comeca(ctx, ctx.pasta, "02", 60)

    antes = _anda(ctx, "h", ecra=exercicio.Exercise(ctx.by_id[UMA]))[-1]
    vt = _anda(ctx, "h", comeca, "?", "b",
               ecra=exercicio.Exercise(ctx.by_id[UMA]))[-1]
    assert antes.onde("Tens a pista") == 3
    assert not vt.onde("Tens a pista") and not vt.onde(" Pista")


def test_num_exame_o_aviso_dos_conceitos_nao_manda_a_biblioteca(ctx):
    tarde = exercicio.Exercise(ctx.by_id["shell/200"])
    def visto():
        return " ".join("\n".join(terminal24.desenha(
            ctx, tarde, rows=60)[0].linhas()).split())

    assert "abre a página do conceito" in visto()
    Prova.comeca(ctx, ctx.pasta, "02", 60)
    assert "isto costuma vir depois" not in visto()


def test_procurar_a_partir_de_uma_procura_toma_o_lugar_dela(ctx):
    *_, segunda, volta = _anda(ctx, "/malloc", "/ponteiros", "b")
    assert terminal24.caminho(segunda) == "ft42 › Procura: ponteiros"
    assert terminal24.caminho(volta) == "ft42"


@pytest.mark.parametrize("lang, numero", [
    ("pt", "número"), ("en", "number"), ("fr", "numéro")])
def test_a_ajuda_nao_diz_que_so_ha_nove(ctx, lang, numero):
    ctx.set_lang(lang)
    vt = _anda(ctx, "2", "?")[-1]
    assert vt.onde(f" {numero} ") and not vt.onde("1-9")


@pytest.mark.parametrize("lang", LANGS)
def test_nenhuma_descricao_do_menu_e_dos_exames_se_corta(ctx, lang):
    ctx.set_lang(lang)
    for vt in _anda(ctx, "6"):
        assert "…" not in "\n".join(vt.linhas()), vt.linhas()
    #: Rank 01 has its own line in the menu, and 06 has nothing to train.
    assert re.search(r"ranks 02 (a|to|à) 05,", "\n".join(
        _anda(ctx)[0].linhas()))


def test_em_ingles_um_tema_e_um_topic(ctx):
    ctx.set_lang("en")
    assert _anda(ctx, "2")[-1].linhas()[5].startswith(" Topic ")
    assert _anda(ctx, "1")[-1].onde("gradeable = ft42 knows how to grade it")


# -- a long message --------------------------------------------------------


@pytest.mark.parametrize("cols, rows", [(40, 24), (60, 16), (80, 16)])
@pytest.mark.parametrize("lang", LANGS)
def test_uma_mensagem_comprida_nao_empurra_o_topo(ctx, lang, cols, rows):
    """It went over the body, out of what scrolls: with no room left, the
    terminal scrolled and took the clock, the band and the message."""
    ctx.set_lang(lang)
    prova = Prova.comeca(ctx, ctx.pasta, "02", 60)
    exame = ctx.by_id[prova.actual]
    casos = [(abre(ctx, exame), ["", "finish"]), (abre(ctx, exame), ["finish"]),
             (abre(ctx, exame), ["", "12"]), (abre(ctx, exame), ["next"]),
             (screens.EcraRank("02"), [BAIXO, "abacaxi"]),
             (exercicio.Exercise(ctx.by_id[UMA]), ["ls", "h"])]
    for ecra, teclas in casos:
        for vt in terminal24.desenha(ctx, ecra, teclas, cols=cols, rows=rows):
            tudo = "\n".join(vt.linhas())
            assert vt.rolou == 0 and vt.onde("  >"), (teclas, tudo)
            assert vt.linhas()[0].startswith(" ft42 ") and re.match(
                "[─═]", vt.linhas()[1]), (teclas, tudo)
            assert vt.linhas()[2].strip() and vt.linhas()[3].strip(), tudo


@pytest.mark.parametrize("cols, rows", [(40, 24), (80, 16)])
def test_a_mensagem_comprida_e_o_comeco_do_corpo(ctx, cols, rows):
    """Seen with no key pressed, also from the end of a statement or with the
    last of a list marked; and the rest of it is scrolled as the body is."""
    Prova.comeca(ctx, ctx.pasta, "02", 60)
    ecra = abre(ctx, ctx.by_id[ctx.no_exame()])
    *_, vt = terminal24.desenha(ctx, ecra, ["n", "n", "next"], cols=cols,
                                rows=rows)
    assert vt.linhas()[5].startswith(" No exame não se salta")
    *_, vt = terminal24.desenha(ctx, screens.EcraRank("02"),
                                [CIMA, "abacaxi" * 9], cols=cols, rows=rows)
    assert vt.linhas()[5].startswith(" Não conheço")


@pytest.mark.parametrize("lang", LANGS)
def test_a_instrucao_de_uma_lista_cabe_a_quarenta_colunas(ctx, lang):
    ctx.set_lang(lang)
    for teclas in (["6"], ["7"], ["10"], ["2", "1"]):
        vt = _anda(ctx, *teclas, cols=40)[-1]
        assert "…" not in vt.linhas()[3], vt.linhas()[3]


# -- the command that comes back -------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("eid", ["shell/019", "make/007", "python/001", ""])
def test_o_comando_que_se_mostra_abre_o_mesmo(ctx, lang, eid, capsys,
                                              monkeypatch, tmp_path):
    """The number on the screen is a place in a list, and the command takes the
    one of the id. On leaving, and in the help."""
    ctx.set_lang(lang)
    eid = eid or Prova.comeca(ctx, ctx.pasta, "02", 60).actual
    ajuda = terminal24.desenha(ctx, abre(ctx, ctx.by_id[eid]), ["?"])[-1]
    capsys.readouterr()
    rendu.despede(ctx)
    comando = capsys.readouterr().out.splitlines()[-1].strip()
    assert comando.startswith("ft42 ") and ajuda.onde(comando)
    abertos = []
    monkeypatch.setattr(app, "run", lambda ctx, raiz, clear=True, outros=():
                        abertos.extend(outros) or 0)
    assert cli.main(["--db", str(tmp_path / "p.db"), "--lang", lang,
                     *shlex.split(comando)[1:]]) == 0
    #: The exam's asks nothing new: enter goes to the one that is running.
    vt = terminal24.desenha(ctx, abertos[-1], [""] * bool(ctx.prova))[-1]
    assert terminal24.caminho(vt).endswith(ctx.by_id[eid].title)
