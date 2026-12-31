"""The library by subject, and from a page to the exercises that teach it.

It opened on page 1 of 7, with four languages mixed, and a page led nowhere.
"""

from __future__ import annotations

import re

import pytest
from terminal24 import caminho, desenha, ft42
from test_percurso_ecras import LINGUAS, abre_ctx, casa  # noqa: F401

from ft42 import app, prova
from ft42.core import ranks
from ft42.core.library import le_assuntos
from ft42.core.ordem import OrdemError
from ft42.ui import biblioteca, exercicio, keys, nav, screens, tema, temas
from ft42.ui.screen import Palette

SEM_EXERCICIOS = {"terminal", "caminhos", "header", "python-ambiente"}


def da_lista(vt) -> list[str]:
    return [l for l in vt.linhas()[4:] if re.match(r"..\S \d+ ", l)]


def lido(vt) -> str:
    return " ".join(" ".join(vt.linhas()).split())


# ---------------------------------------------------------------------------
#  The file
# ---------------------------------------------------------------------------


def test_cada_pagina_esta_num_so_assunto(abre_ctx):  # noqa: F811
    """`le_assuntos` refuses one in two, and a subject with more than ten."""
    ctx = abre_ctx()
    assuntos = ctx.library.assuntos
    assert len(assuntos) == 11, "`grupo` of a theme goes from 1 to 11"
    assert sorted(p for a in assuntos for p in a.paginas) \
        == ctx.library.concepts


UM = 'pt = "Um"\nen = "One"\nfr = "Un"\npaginas = ["a"]\n'


@pytest.mark.parametrize("texto, porque", [
    (UM.replace('fr = "Un"\n', ""), "assunto 1: pt, en e fr"),
    (UM.replace("One", "O" * 41), "assunto 1: pt, en e fr"),
    (UM.replace('"a"', ""), "assunto 1: 'paginas' é uma lista de 1 a 10"),
    (UM.replace('["a"]', '"a"'), "assunto 1: 'paginas' é uma lista"),
    (UM.replace('"a"', ", ".join(f'"p{n}"' for n in range(11))),
     "assunto 1: 'paginas' é uma lista de 1 a 10"),
    (f"{UM}[[assunto]]\n{UM}", "'a' está nos assuntos 1 e 2"),
    ("[[assunto]]\n".join(UM.replace('"a"', f'"p{n}"') for n in range(12)),
     "mais de 11 assuntos"),
    ("pt = ", ""),
])
def test_um_assunto_mal_escrito_diz_o_que_tem(tmp_path, texto, porque):
    (tmp_path / "ordem").mkdir()
    (tmp_path / "ordem" / "biblioteca.toml").write_text(
        f"[[assunto]]\n{texto}", encoding="utf-8")
    with pytest.raises(OrdemError,
                       match=re.escape(f"biblioteca.toml: {porque}")):
        le_assuntos(tmp_path)


# ---------------------------------------------------------------------------
#  The screens
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cor", [False, True])
@pytest.mark.parametrize("lang", LINGUAS)
def test_os_assuntos_e_as_paginas_cabem_num_ecra(
        casa, lang, cor):  # noqa: F811
    with app.Context(casa / "p.db", palette=Palette(cor), lang=lang) as ctx:
        assuntos = ctx.library.assuntos
        for logo in ("segment", "none"):
            ctx.escolhe("logo", logo)
            for desenho in tema.TEMAS:
                ctx.escolhe("tema", desenho)
                vt, avisado = desenha(ctx, biblioteca.LibraryIndex(), ["l"])
                for visto in (vt, avisado):
                    assert [a.nome in l for a, l in zip(
                        assuntos, da_lista(visto))] == [True] * 11
                    assert visto.rolou == 0
                #: With the message, only the line under the list may go.
                assert vt.onde("/malloc")
                assert not vt.onde(ctx.t("tecla.mais_texto"))
        for a in assuntos:
            vt, = desenha(ctx, biblioteca.EcraAssunto(a))
            linhas = da_lista(vt)
            assert len(linhas) == len(a.paginas) and vt.rolou == 0
            for cid, linha in zip(a.paginas, linhas):
                assert ctx.page_for(cid).title in linha
                assert re.search("[—-]$" if cid in SEM_EXERCICIOS
                                 else r" 0/\d+$", linha)
            assert not vt.onde(ctx.t("tecla.mais_texto"))


@pytest.mark.parametrize("cols, rows", [(40, 24), (80, 12), (40, 12)])
@pytest.mark.parametrize("lang", LINGUAS)
def test_num_terminal_pequeno_chega_se_a_todos(
        abre_ctx, lang, cols, rows):  # noqa: F811
    ctx = abre_ctx(lang)
    for teclas, quantos in ((["7"], 11), (["7", "1"], 10)):
        numeros = set()
        for vt in desenha(ctx, screens.Home(), [*teclas, *["n"] * 20],
                          cols=cols, rows=rows)[len(teclas):]:
            assert max(map(len, vt.linhas())) <= cols
            #: As with the themes: with both, ft42 writes the screen whole.
            assert vt.rolou == 0 or (cols, rows) == (40, 12)
            assert vt.onde(ctx.t("tecla.voltar")) and vt.onde("  >")
            numeros |= {l.split()[1] for l in da_lista(vt)}
        if (cols, rows) != (40, 12):
            assert numeros == {str(n) for n in range(1, quantos + 1)}


def test_do_menu_a_qualquer_pagina_sao_tres_escolhas(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    for n, a in enumerate(ctx.library.assuntos, 1):
        for m, cid in enumerate(a.paginas, 1):
            vt = desenha(ctx, screens.Home(), ["7", str(n), str(m)])[-1]
            #: A long path is cut in the middle, and never at the ends.
            assert re.match(rf"ft42 › (Biblioteca › ({a.nome}|…)|…) › ",
                            caminho(vt)), caminho(vt)
            assert vt.onde(f"conceito: {cid}")
    assert caminho(desenha(ctx, screens.Home(), [
        "7", "8", "1", "b", "b", "b"])[-1]) == "ft42"
    for teclas in (["12"], ["8", "10"]):
        assert desenha(ctx, biblioteca.LibraryIndex(), teclas)[-1].onde(
            "Esse número não está na lista.")


def test_o_que_ja_se_sabe_tem_marca(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    pipes = ctx.library.assuntos[1]
    ctx.learner.declare(*pipes.paginas, with_prerequisites=False)
    vt, dentro = desenha(ctx, biblioteca.LibraryIndex(), ["2"])
    assert [l[2] for l in da_lista(vt)] == list("·✔·········")
    assert {l[2] for l in da_lista(dentro)} == {"✔"}


def test_a_conta_e_a_dos_resolvidos(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    n, assunto = next((n, a) for n, a in enumerate(ctx.library.assuntos, 1)
                      if "struct" in a.paginas)
    ids = [e.id for e in ctx.exercises if "struct" in e.teaches]
    ctx.progress.record(ids[0], passed=True)
    ctx.progress.record(ids[1], passed=False)
    _, vt = desenha(ctx, biblioteca.LibraryIndex(), [str(n)])
    linha = da_lista(vt)[assunto.paginas.index("struct")]
    assert linha.endswith(f" 1/{len(ids)}")


def test_a_conta_sai_antes_de_cortar_um_nome(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    vt, dentro = desenha(ctx, biblioteca.LibraryIndex(), ["1"], cols=40, rows=60)
    a = ctx.library.assuntos[0]
    for cid, linha in zip(a.paginas, da_lista(dentro)):
        #: Cut only when the name alone does not fit.
        assert ctx.page_for(cid).title in linha or len(linha) >= 39
    assert "sem exercícios" not in lido(dentro)
    assert not re.search(r"\d/\d", " ".join(da_lista(dentro)))
    assert all(x.nome in l for x, l in zip(
        ctx.library.assuntos, da_lista(vt)))


def test_a_legenda_do_traco_so_com_um_na_lista(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    for a in ctx.library.assuntos:
        vt, = desenha(ctx, biblioteca.EcraAssunto(a))
        assert bool(vt.onde("— sem exercícios")) \
            == bool(SEM_EXERCICIOS.intersection(a.paginas))


# ---------------------------------------------------------------------------
#  From a page to the exercises
# ---------------------------------------------------------------------------


def carrega(ctx, pagina, accao=keys.Act.DEFAULT) -> nav.Step:
    assert pagina.entra(ctx) is nav.STAY
    return pagina.on_key(ctx, accao)


def test_enter_em_cada_pagina_abre_um_exercicio_ou_o_tema(
        abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    for n, a in enumerate(ctx.library.assuntos, 1):
        for cid in a.paginas:
            pagina = biblioteca.LibraryPage(cid)
            passo = carrega(ctx, pagina)
            ids = tuple(e.id for e in ctx.exercises if cid in e.teaches)
            assert bool(ids) == (cid not in SEM_EXERCICIOS)
            if ids:
                assert passo.screen.exercise.id == ids[0]
                assert passo.screen.filas == (ids,)
                assert pagina.treino \
                    == f"treinar isto (0 de {len(ids)} feitos)"
            else:
                assert passo.screen.tema.grupo == n
                assert "não tem exercícios" in passo.message
                assert pagina.treino.startswith("sem exercícios")


def test_a_fila_e_a_da_pagina_ate_ao_fim(abre_ctx):  # noqa: F811
    """Two done and one skipped: the first to solve, then the others, in order
    and none left out. Then it says that they are all done."""
    ctx = abre_ctx()
    ids = [e.id for e in ctx.exercises if "struct" in e.teaches]
    assert len(ids) > 3
    ctx.progress.record(ids[2], passed=True)
    ctx.progress.record(ids[0], passed=True)
    pagina = biblioteca.LibraryPage("struct")
    passo = carrega(ctx, pagina)
    assert pagina.treino == f"treinar isto (2 de {len(ids)} feitos)"
    vistos = []
    for _ in range(len(ids) - 2):
        vistos.append(passo.screen.exercise.id)
        ctx.progress.record(vistos[-1], passed=True)
        passo = passo.screen._ao_seguinte(ctx)
    assert vistos == [i for i in ids if i not in (ids[0], ids[2])]
    assert passo is None, "after the last one, another subject"
    passo = carrega(ctx, pagina)
    assert passo.screen is None and "todos os exercícios" in passo.message
    #: The last one alone, which `next_after` never gives after itself.
    outro = [e.id for e in ctx.exercises if "ponteiro-funcao" in e.teaches]
    for eid in outro[:-1]:
        ctx.progress.record(eid, passed=True)
    assert carrega(ctx, biblioteca.LibraryPage("ponteiro-funcao")) \
        .screen.exercise.id == outro[-1]


def test_quem_comeca_do_zero_nao_vai_da_pagina_para_o_rank_02(
        abre_ctx):  # noqa: F811
    """`main` opened on an exam exercise of rank 02, by a wrong label."""
    ctx = abre_ctx()
    for cid in ctx.library.concepts:
        passo = carrega(ctx, biblioteca.LibraryPage(cid))
        if cid not in SEM_EXERCICIOS:
            lista = ranks.lista_de(passo.screen.exercise.id)
            assert lista in ("", "exame/01"), cid
    main = carrega(ctx, biblioteca.LibraryPage("main")).screen.exercise
    assert main.level.value <= 2


def test_o_ultimo_da_pagina_nao_leva_a_outro_assunto(abre_ctx):  # noqa: F811
    """It went on to another subject without a word, under the page's name."""
    ctx = abre_ctx()
    pagina, exercicio, fim, volta, enter = desenha(
        ctx, screens.Home(), ["7", "1", "2", "", "ls -lh", "b", ""])[3:]
    assert "ft42 › Biblioteca › " in caminho(exercicio)
    assert caminho(fim) == caminho(exercicio)
    assert fim.onde("E acabaste os exercícios desta página. b volta a ela.")
    assert not fim.onde("tudo o que havia")
    assert fim.onde("✔") and not fim.onde("A seguir:")
    assert fim.onde("b voltar")
    assert caminho(volta) == caminho(pagina)
    #: All done: the bar offers nothing, and enter says why.
    assert pagina.onde("treinar isto") and not volta.onde("treinar isto")
    assert "todos os exercícios que ensinam isto" in lido(enter)


def test_saltar_o_ultimo_da_pagina_volta_a_ela(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    pagina, _, volta = desenha(
        ctx, screens.Home(), ["7", "1", "2", "", "s"])[3:]
    assert caminho(volta) == caminho(pagina)
    assert "Não há outro exercício por resolver nesta página." in lido(volta)
    assert volta.onde("treinar isto (0 de 1 feitos)")


def test_o_que_nao_se_avalia_aqui_fica_para_o_fim(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    ids = [e.id for e in ctx.exercises if "struct" in e.teaches]
    pagina = biblioteca.LibraryPage("struct")
    #: Only the last one can be graded here.
    ctx.por_avaliar = set(ids[:-1])
    passo = carrega(ctx, pagina)
    assert passo.screen.exercise.id == ids[-1]
    #: Then the others, still before another subject; and asked for again, too.
    ctx.progress.record(ids[-1], passed=True)
    assert passo.screen._ao_seguinte(ctx).screen.exercise.id == ids[0]
    assert carrega(ctx, pagina).screen.exercise.id == ids[0]


def test_o_par_de_um_feito_ainda_e_da_pagina(abre_ctx):  # noqa: F811
    """What repeats one already solved comes last, but before the page ends."""
    ctx = abre_ctx()
    cid, um, outro = next(
        (cid, um, outro) for outro, um in ctx._repete.items()
        for cid in ctx.library.concepts
        if {um, outro} <= {e.id for e in ctx.exercises if cid in e.teaches})
    for e in ctx.exercises:
        if cid in e.teaches and e.id not in (um, outro):
            ctx.progress.record(e.id, passed=True)
    passo = carrega(ctx, biblioteca.LibraryPage(cid))
    assert passo.screen.exercise.id == um
    ctx.progress.record(um, passed=True)
    assert passo.screen._ao_seguinte(ctx).screen.exercise.id == outro


def test_aberta_de_um_exercicio_volta_a_ele(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    antes, pagina, enter, volta = desenha(
        ctx, exercicio.abre(ctx, ctx.by_id["make/030"]), ["l", "", "b"])
    assert pagina.onde("conceito: ") and not pagina.onde("treinar")
    assert not pagina.onde("enter ")
    assert enter.onde("conceito: ")
    assert "Vieste de um exercício: b volta a ele." in lido(enter)
    assert volta.linhas()[1] == antes.linhas()[1]


def test_l_num_tema_abre_o_assunto_dele(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    for lista in ("shell", "make", "exame/01", "python"):
        for t in ctx.temas(lista):
            passo = temas.UmTema(lista, t).on_key(ctx, keys.Act.LIBRARY)
            assert passo.screen.assunto \
                is ctx.library.assuntos[t.grupo - 1]
    *_, no_tema, assunto, volta = desenha(
        ctx, screens.Home(), ["2", "8", "l", "b"])
    assert no_tema.onde("l ler sobre isto")
    assert caminho(assunto).endswith("› Terminal e ficheiros")
    assert caminho(volta) == caminho(no_tema)


def test_l_num_tema_sem_assuntos_abre_a_biblioteca(abre_ctx):  # noqa: F811
    """Packs with no `biblioteca.toml`."""
    ctx = abre_ctx()
    ctx.library.assuntos = ()
    vt = desenha(ctx, screens.Home(), ["2", "8", "l"])[-1]
    assert caminho(vt).endswith("› Biblioteca")


def test_fechada_durante_o_exame(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    prova.Prova.comeca(ctx, ctx.pasta, "02", 60)
    assert ctx.sem_ajuda
    tema_8 = temas.UmTema("shell", ctx.temas("shell")[7])
    for ecra, tecla in ((screens.Home(), "7"), (tema_8, "l")):
        antes, depois = desenha(ctx, ecra, [tecla])
        assert "não há biblioteca, como na escola" in lido(depois)
        assert caminho(depois) == caminho(antes)


def test_o_comando_abre_a_pagina_e_o_treino(casa):  # noqa: F811
    """In a real process, with the arrows too."""
    with ft42("--lang", "pt", "read", "ponteiro", home=casa) as s:
        s.le()
        assert s.vt.onde("enter treinar isto (0 de ")
        s.linha("b")
        assert len(da_lista(s.vt)) == 11
        s.linha("8")
        s.linha("1")
        s.linha("")
        assert s.vt.onde("Responde") or s.vt.onde("Escreve")
        s.linha("b")
        assert s.vt.onde("conceito: ponteiro")
