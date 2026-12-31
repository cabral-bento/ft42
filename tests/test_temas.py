"""The themes: what opens a track, on 24x80, and the order of study they give.

Shell opened on page 1 of 20. Now it opens on twelve themes, all in sight, and
an exercise of one is followed by the next one of the same.
"""

from __future__ import annotations

import re

import pytest
from terminal24 import caminho, desenha, ft42
from test_percurso_ecras import LINGUAS, abre_ctx, casa  # noqa: F401

from ft42 import app
from ft42.core import ordem
from ft42.core.ordem import OrdemError
from ft42.core.trilhos import PACKS, do_nome
from ft42.ui import definicoes, keys, screens, tema, temas
from ft42.ui.caminho import ProjetoCaminho
from ft42.ui.screen import Palette

#: The lists with themes, by the name of `Context.track`.
LISTAS = ("shell", "make", "exame/01", "python")


# ---------------------------------------------------------------------------
#  The files
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("nome", ["shell", "make", "exame", "python"])
def test_cada_exercicio_esta_num_so_tema(nome):
    """All but the exams from rank 02 on. `ordem.le` refuses one that is there
    twice, more than twelve themes, and a name that is missing or too long."""
    dela = ordem.le(PACKS, nome)
    com_tema = [i for t in dela.temas for i in t.ids]
    carregados = {e.id for e in do_nome(nome).carrega()}
    assert len(dela.temas) == 12
    assert set(com_tema) == {i for i in carregados if not re.match(
        r"exame(-py/|/0[2-6])", i)} - set(dela.arquivados)
    #: To start with in every theme, and only then deeper in any of them.
    assert dela.ids[:len(com_tema)] == (
        *(i for t in dela.temas for i in t.base),
        *(i for t in dela.temas for i in t.fundo))


def test_nenhum_pede_o_que_ainda_nao_apareceu(abre_ctx):  # noqa: F811
    """In the order of study. What the track never teaches comes from before."""
    ctx, erradas = abre_ctx(), set()
    for nome in LISTAS:
        exercicios = ctx.track(nome)
        do_trilho = {c for e in exercicios for c in e.teaches}
        vistos = set()
        for e in exercicios:
            erradas |= {(e.id, c) for c in e.requires
                        if c in do_trilho and c not in vistos}
            vistos.update(e.teaches)
    assert not erradas


UM = 'pt = "Um"\nen = "One"\nfr = "Un"\ngrupo = 1\nbase = ["x/1"]\n'


@pytest.mark.parametrize("texto, porque", [
    (UM.replace('fr = "Un"\n', ""), "x.toml: tema 1: pt, en e fr"),
    (UM.replace("One", "O" * 41), "x.toml: tema 1: pt, en e fr"),
    (UM.replace("= 1", "= 12"), "x.toml: tema 1: 'grupo' vai de 1 a 11"),
    (UM.replace('"x/1"', ""), "x.toml: tema 1: 'base' está vazia"),
    (UM.replace('["x/1"]', '"x/1"'), "'base' tem de ser uma lista"),
    (UM + 'fundo = ["x/1"]\n', "mais de uma vez: x/1"),
    (UM.replace("x/1", "x/0"), "mais de uma vez: x/0"),
    ("\n[[tema]]\n".join(UM.replace("x/1", f"x/{n}") for n in range(1, 14)),
     "x.toml: mais de 12 temas"),
])
def test_um_tema_mal_escrito_diz_o_que_tem(tmp_path, texto, porque):
    (tmp_path / "ordem").mkdir()
    (tmp_path / "ordem" / "x.toml").write_text(
        f'ordem = ["x/0"]\narquivados = []\n[[tema]]\n{texto}',
        encoding="utf-8")
    with pytest.raises(OrdemError, match=re.escape(porque)):
        ordem.le(tmp_path, "x")


# ---------------------------------------------------------------------------
#  The screens
# ---------------------------------------------------------------------------


def dos_temas(vt) -> list[str]:
    """The lines of the themes in sight."""
    return [l for l in vt.linhas()[4:] if re.match(r"..\S \d+ ", l)]


@pytest.mark.parametrize("cor", [False, True])
@pytest.mark.parametrize("lang", LINGUAS)
def test_os_temas_cabem_todos_num_ecra(casa, lang, cor):  # noqa: F811
    with app.Context(casa / "p.db", palette=Palette(cor), lang=lang) as ctx:
        for lista in LISTAS:
            longo = max(ctx.track(lista), key=lambda e: len(e.title))
            ctx.saltou = 1.0, longo.id  # enter opens the one with most to say
            for logo in ("segment", "none"):
                ctx.escolhe("logo", logo)
                for desenho in tema.TEMAS:
                    ctx.escolhe("tema", desenho)
                    vt, = desenha(ctx, temas.do_trilho(ctx, lista, lista))
                    linhas = vt.linhas()
                    assert len(dos_temas(vt)) == 12, "\n".join(linhas)
                    assert [t.nome in linha for t, linha in zip(
                        ctx.temas(lista), dos_temas(vt))] == [True] * 12
                    assert vt.onde(ctx.t("tema.a_meio")) and vt.rolou == 0
                    assert not vt.onde("n " + ctx.t("tecla.mais_texto"))


@pytest.mark.parametrize("cols, rows", [(40, 24), (80, 12), (40, 12)])
@pytest.mark.parametrize("lang", LINGUAS)
def test_num_terminal_pequeno_chega_se_a_todos(abre_ctx, lang,  # noqa: F811
                                               cols, rows):
    ctx = abre_ctx(lang)
    for teclas in (["2"], ["2", "4"]):
        numeros = set()
        for vt in desenha(ctx, screens.Home(), [*teclas, *["n"] * 30],
                          cols=cols, rows=rows)[len(teclas):]:
            assert max(map(len, vt.linhas())) <= cols
            #: Both at once leave under three lines for the screen: ft42 then
            #: writes it whole, as it does with the menu, keys at the bottom.
            assert vt.rolou == 0 or (cols, rows) == (40, 12)
            assert vt.onde(ctx.t("tecla.voltar")) and vt.onde("  >")
            numeros |= {l.split()[1] for l in dos_temas(vt)}
        if (cols, rows) != (40, 12):
            assert numeros >= {"1", "2"}
        if len(teclas) == 1 and (cols, rows) != (40, 12):
            assert numeros == {str(n) for n in range(1, 13)}


@pytest.mark.parametrize("lang", LINGUAS)
@pytest.mark.parametrize("antigo", [False, True])
def test_o_menu_cabe_com_o_aviso_das_duas_pastas(
        abre_ctx, monkeypatch, casa, lang, antigo):  # noqa: F811
    """Ten options, and a message of three or four lines under them."""
    ctx = abre_ctx(lang)
    nova, velha = casa / "Desktop/ft42-treino", casa / "ft42-rendu"
    monkeypatch.setattr(definicoes.trabalho, "por_dizer",
                        lambda: (nova, velha))
    if antigo:
        ctx.saltou = 1.0, "exame/032-permutations"
    ultimo = f"10  {ctx.t('menu.definicoes')}"
    menu = screens.Home()
    menu.perguntou = True  # what it asks is given below
    assert (vt := desenha(ctx, menu)[0]).onde(ultimo)
    assert vt.onde(ctx.t("menu.titulo").upper()), "all of it, with no message"
    for dito in (definicoes.dois_sitios(),
                 definicoes._pergunta_se_muda(velha, nova).message,
                 definicoes._pergunta_se_recomeca(nova, velha).message):
        vt, = desenha(ctx, menu, mensagem=dito)
        assert vt.onde(ultimo) and vt.onde("1   "), "\n".join(vt.linhas())
        assert vt.onde("   enter  ") and vt.rolou == 0


def test_do_menu_a_uma_permissao_sao_tres_escolhas(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    menu, shell, tema_8, exercicio = desenha(
        ctx, screens.Home(), ["2", "8", "2"])
    assert caminho(shell) == "ft42 › Shell"
    assert caminho(tema_8) \
        == "ft42 › Shell › Permissões, ligações e arquivos"
    assert tema_8.onde("— Para começar · 0/7 feitos")
    assert exercicio.onde("Permissões em número")
    #: And back, one screen at a time.
    assert caminho(desenha(ctx, screens.Home(), [
        "2", "8", "2", "b", "b", "b"])[-1]) == "ft42"


def test_o_menu_tem_o_c_e_os_exames_ficam_com_o_resto(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    ctx.progress.record("exame/011-ft_putchar", passed=True)
    ctx.progress.record("exame/020-first_word", passed=True)
    menu, de_c = desenha(ctx, screens.Home(), ["4"])
    de_01 = len(ctx.track("exame/01"))
    assert re.search(rf"4 +C +1/{de_01} ", "\n".join(menu.linhas()))
    assert re.search(r"6 +Exames +1/88 ", "\n".join(menu.linhas()))
    assert de_c.onde("Escrever letras no ecrã")
    #: The same themes, from the line of rank 01.
    assert dos_temas(desenha(ctx, screens.Exames(), ["1"])[-1]) \
        == dos_temas(de_c)


def test_as_marcas_dizem_se_sem_cor(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    um, dois, tres = ctx.temas("shell")[:3]
    for eid in (*um.base, dois.base[0], tres.fundo[0], tres.base[0]):
        ctx.progress.record(eid, passed=True)
    ctx.saltou = 9e8, tres.base[1]
    vt, = desenha(ctx, temas.Temas("shell", "Shell"))
    linhas = dos_temas(vt)
    assert [l[2] for l in linhas[:4]] == ["✔", "…", "→", "·"]
    assert linhas[2].split()[-2:] == ["1/5", "1/6"]
    for marca in ("→ estás aqui", "✔ começo feito", "… a meio"):
        assert vt.onde(marca)


def test_f_da_a_lista_completa(abre_ctx):  # noqa: F811
    *_, vt = desenha(abre_ctx(), temas.Temas("shell", "Shell"), ["f"])
    assert caminho(vt) == "ft42 › Lista"
    assert vt.onde("de 213 ") and vt.onde(
        "— Para começar · 1. Andar e mexer em ficheiros")


def test_o_comando_abre_o_mesmo_que_o_menu(casa):  # noqa: F811
    with ft42("--lang", "pt", "shell", home=casa) as s:
        s.le()
        assert caminho(s.vt) == "ft42 › Shell" and len(
            dos_temas(s.vt)) == 12
        s.linha("8")
        assert s.vt.onde("Para começar · 0/7")


# ---------------------------------------------------------------------------
#  What comes next
# ---------------------------------------------------------------------------


def seguintes(ctx, passo, quantos: int) -> list[str]:
    """Solves this many, each on the screen the one before led to."""
    ids = [passo.screen.exercise.id]
    for _ in range(quantos):
        ctx.progress.record(ids[-1], passed=True)
        passo = passo.screen._ao_seguinte(ctx)
        ids.append(passo.screen.exercise.id)
    return ids


def test_acabar_um_abre_o_seguinte_do_mesmo_tema(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    dela = ctx.temas("shell")
    tema_4 = dela[3]
    ecra = temas.UmTema("shell", tema_4)
    #: From the third on, and what was left behind before leaving the theme.
    #: Then what is simpler and still to do, and not the theme after it.
    ids = seguintes(ctx, ecra.on_key(ctx, 3), len(tema_4.base))
    assert ids == [*tema_4.base[2:], *tema_4.base[:2], dela[0].base[0]]
    #: And in what goes deeper, the same.
    n = len(tema_4.base) + 1
    ecra.page = None
    vt = desenha(ctx, ecra)[0]
    while not any(re.match(r"..\S 1 .*" + re.escape(
            ctx.by_id[tema_4.fundo[0]].title), l) for l in vt.linhas()):
        if n <= len(ecra.page.visible):
            break
        n -= len(ecra.page.visible)
        ecra.page.next()
    assert seguintes(ctx, ecra.on_key(ctx, n), 3) == [*tema_4.fundo[:4]]


def test_enter_continua_no_tema_em_que_se_esta(abre_ctx):  # noqa: F811
    """Also after closing ft42, with one of the theme skipped on the way."""
    ctx = abre_ctx()
    tema_3 = ctx.temas("shell")[2]
    for eid in tema_3.base[1:]:
        ctx.progress.record(eid, passed=True)
    ecra = temas.Temas("shell", "Shell")
    aberto = ecra.on_key(ctx, keys.Act.DEFAULT).screen
    assert aberto.exercise.id == tema_3.base[0]
    assert "3" == next(l.split()[1] for l in dos_temas(desenha(ctx, ecra)[0])
                       if "→" in l)
    #: A theme with nothing left says where enter goes, and goes there.
    for eid in tema_3.ids:
        ctx.progress.record(eid, passed=True)
    ecra = temas.UmTema("shell", tema_3)
    seguinte = ecra.on_key(ctx, keys.Act.DEFAULT).screen.exercise
    assert desenha(ctx, ecra)[0].onde(f"{seguinte.title} (tema ")


@pytest.mark.parametrize("porta", ["menu", "temas", "tema", "lista", "numero"])
def test_todas_as_portas_ficam_no_tema(abre_ctx, porta):  # noqa: F811
    """What comes after a right answer is what the menu says after closing
    ft42, whatever the door the exercise was opened from."""
    ctx = abre_ctx()
    tema_3 = ctx.temas("shell")[2]
    *_, antes, ultimo = tema_3.base
    ctx.progress.record(antes, passed=True)
    ctx.progress.record(ultimo, passed=False)
    ecra = {"menu": screens.Home, "temas": lambda: temas.Temas("shell", "x"),
            "tema": lambda: temas.UmTema("shell", tema_3),
            "lista": lambda: screens.Track("shell", "x"),
            "numero": lambda: screens.Track("shell", "x")}[porta]()
    if porta == "numero":
        ecra._refresh(ctx)
        while ultimo not in [e.id for e in ecra.page.visible]:
            ecra.page.next()
        tecla = 1 + [e.id for e in ecra.page.visible].index(ultimo)
    else:
        tecla = keys.Act.DEFAULT
    aberto = ecra.on_key(ctx, tecla).screen
    assert aberto.exercise.id == ultimo
    ctx.progress.record(ultimo, passed=True)
    seguinte = ctx.next_after(aberto.exercise, aberto.filas)
    assert seguinte.id == tema_3.base[0] == ctx.para_continuar().id
    assert temas.UmTema("shell", tema_3).on_key(
        ctx, keys.Act.DEFAULT).screen.exercise.id == seguinte.id


def test_um_tema_com_paginas_diz_quantas(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    longo = max(ctx.temas("shell"), key=lambda t: len(t.ids))
    vt = desenha(ctx, temas.UmTema("shell", longo))[0]
    assert vt.onde(f"de {len(longo.ids)} · página 1/") and vt.rolou == 0


@pytest.mark.parametrize("lista", LISTAS)
def test_quem_comeca_comeca_no_primeiro_tema(abre_ctx, lista):  # noqa: F811
    """After some shell, C opened at theme 12: the first one whose concepts
    were all known."""
    ctx = abre_ctx()
    if lista != "shell":
        for e in ctx.track("shell")[:30]:
            ctx.progress.record(e.id, passed=True)
        ctx.reload_learner()
    aberto = temas.Temas(lista, lista).on_key(ctx, keys.Act.DEFAULT).screen
    assert aberto.exercise.id == ctx.temas(lista)[0].base[0]


def test_tudo_feito_diz_se(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    for e in ctx.track("shell"):
        ctx.progress.record(e.id, passed=True)
    antes, vt = desenha(ctx, temas.Temas("shell", "Shell"), [""])
    assert antes.onde("Já fizeste tudo") and not antes.onde("   enter  ")
    assert vt.onde("Já resolveste tudo") and len(dos_temas(vt)) == 12


@pytest.mark.parametrize("numero", [None, 1, 5])
def test_da_libft_nao_se_sai_antes_do_fim(abre_ctx, monkeypatch,  # noqa: F811
                                          numero):
    """The project let go of the learner at the first right answer. By enter,
    and by the number of a step (that opens its page, when it has one)."""
    ctx = abre_ctx()
    libft = next(p for p in ctx.projetos if p.id == "libft")
    plano = ctx.caminho(libft)
    if numero is not None:
        monkeypatch.setattr(type(ctx.library), "has", lambda *_: False)
        ctx._caminhos.clear()
        plano = ctx.caminho(libft)
    passo = ProjetoCaminho(libft).on_key(
        ctx, keys.Act.DEFAULT if numero is None else numero)
    ids = seguintes(ctx, passo, plano.total_exercicios - 1)
    #: Each one of them, and none twice.
    assert sorted(ids) == sorted(plano.ids)
