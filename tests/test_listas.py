"""Every list of ft42: one grid, and numbers that open what they stand beside.

Sign on column 3, number on 5, name on 9, counts aligned on the right. All of
it is read from an emulated terminal, as the person sees it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

import terminal24
from ft42.contexto import Context
from ft42.core.library import LANGS
from ft42.ui import biblioteca, screens, temas
from ft42.ui.screen import Palette, display_width, truncate
from ft42.ui.tema import NOMES

SRC = Path(__file__).resolve().parents[1] / "src" / "ft42"
LINHA = re.compile(r"(.{3}) (\d+) ")
CONTA = re.compile(r"(?<=  )(?:\d+/\d+|[—-]|\d+)(?=  |$)")
#: One way to each list, from the menu.
LISTAS = [
    [], ["1"], ["1", "1"], ["2"], ["2", "1"], ["2", "13"], ["4"], ["6"],
    ["6", "2"], ["6", "2", "3"], ["7"], ["7", "1"], ["9"], ["10"],
    ["10", "1"], ["10", "2"], ["/make"], ["/make", "n"], ["/make", "n", "n"],
    ["/mini_serv"],
]


@pytest.fixture
def abre_ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "work"))
    abertos = []

    def abre(cor: bool = False, lang: str = "pt", tema: str = "simples"):
        ctx = Context(tmp_path / "p.db", palette=Palette(enabled=cor),
                      lang=lang)
        abertos.append(ctx)
        ctx.set_lang(lang)
        ctx.set_tema(tema)
        return ctx

    yield abre
    for ctx in abertos:
        ctx.close()


def _usa(ctx) -> None:
    """Some done, some failed: every sign and every list of the progress."""
    for eid in ("shell/001", "shell/002", "shell/004", "python/001"):
        ctx.progress.record(eid, passed=True)
    for eid in ("shell/003", "make/001"):
        ctx.progress.record(eid, passed=False)
    ctx.reload_learner()


def _numeradas(vt) -> dict[int, str]:
    """What is beside each number, on this screen."""
    return {int(m[2]): linha[8:] for linha in vt.linhas()[5:]
            if (m := LINHA.match(linha))}


def _abre(ctx, *teclas, cols: int = 80):
    return terminal24.desenha(ctx, screens.Home(), teclas, cols=cols)[-1]


def _no_topo(vt) -> str:
    return terminal24.caminho(vt).split(" › ")[-1]


# ===========================================================================
#  The number that is seen is the one that is typed
# ===========================================================================


@pytest.mark.parametrize("lista", [
    ["2", "1"], ["2", "13"], ["6", "2", "3"], ["/ficheiro"], ["1"]])
def test_o_decimo_segundo_chama_se_12_e_12_abre_o(abre_ctx, lista):
    """On the second page the numbers began again at 1; and the same exercise
    was 1 on the list and 013 on its own screen."""
    ctx, vistas, pagina = abre_ctx(), {}, []
    while 14 not in vistas:
        vt = _abre(ctx, *lista, *pagina)
        assert not set(vistas) & set(_numeradas(vt))
        vistas |= _numeradas(vt)
        pagina.append("n")
    assert list(vistas) == list(range(1, len(vistas) + 1))
    for n in (2, 12, 14):
        #: From the first page, whichever page it is on.
        aberto = _no_topo(_abre(ctx, *lista, str(n)))
        nome = re.split(r"  +", vistas[n])[0]
        assert aberto in (f"{n} {nome}", nome), (lista, n)


def test_o_topo_a_lista_e_a_faixa_dao_o_mesmo_numero(abre_ctx):
    ctx = abre_ctx()
    for lista, nome in ((["2", "1"], ctx.temas("shell")[0].nome),
                        (["2", "13"], "Lista completa")):
        nomes = _numeradas(_abre(ctx, *lista))
        vt = _abre(ctx, *lista, "1", "pwd")
        assert vt.linhas()[2] == f" ✔ Certo: 1 {nomes[1]}"
        assert " agora o 2: " in vt.linhas()[3]
        assert terminal24.caminho(vt) == f"ft42 › Shell › {nome} › 2 {nomes[2]}"
        ctx.progress.reset("shell/001")


def test_o_seguinte_de_outro_tema_tem_o_numero_do_dele(abre_ctx):
    ctx = abre_ctx()
    um, dois = ctx.temas("shell")[:2]
    for eid in um.ids[1:]:
        ctx.progress.record(eid, passed=True)
    vt = _abre(ctx, "2", "1", "1", "pwd")
    primeiro = ctx.by_id[dois.ids[0]].title
    assert terminal24.caminho(vt) == f"ft42 › Shell › {dois.nome} › 1 {primeiro}"
    assert _numeradas(_abre(ctx, "2", "2"))[1] == primeiro


def test_sem_lista_por_tras_nao_ha_numero(abre_ctx):
    """On a project, a page or a rank, that number opens another thing."""
    ctx = abre_ctx()
    for teclas in (["1", "1", ""], ["7", "1", "2", ""], ["6", "2", ""]):
        antes = _abre(ctx, *teclas[:-1])
        vt = _abre(ctx, *teclas)
        assert terminal24.caminho(vt).split(" › ")[1] \
            == terminal24.caminho(antes).split(" › ")[1]
        assert _no_topo(vt) in {e.title for e in ctx.exercises}, teclas


def test_o_filtro_esconde_e_nao_muda_os_numeros(abre_ctx):
    ctx = abre_ctx()
    ctx.progress.record("shell/001", passed=True)
    todos = _numeradas(_abre(ctx, "2", "13"))
    por_fazer = _numeradas(_abre(ctx, "2", "13", "f"))
    assert 1 in todos and 1 not in por_fazer
    for n in set(todos) & set(por_fazer):
        assert todos[n] == por_fazer[n]
    assert _no_topo(_abre(ctx, "2", "13", "f", "2")) == f"2 {todos[2]}"


def test_f_so_filtra(abre_ctx):
    """It opened the whole list on the themes, which has its own number now."""
    ctx = abre_ctx()
    vt = _abre(ctx, "2")
    assert _numeradas(vt)[len(ctx.temas("shell")) + 1] == "Lista completa"
    assert " f " not in " ".join(vt.linhas()[20:22])
    assert _no_topo(_abre(ctx, "2", "f")) == "Shell"
    assert _no_topo(_abre(ctx, "2", "13")) == "Lista completa"


def test_o_id_antigo_abre_o_mesmo_exercicio(abre_ctx):
    """Whoever wrote `python/001` down still gets there."""
    ctx = abre_ctx()
    assert ctx.resolve("1", "shell").id == ctx.resolve("shell/001").id
    for eid in ("shell/001", "python/001", "make/014"):
        aberto = _no_topo(_abre(ctx, f"/{eid}", "1"))
        assert aberto == f"1 {ctx.by_id[eid].title}"


def test_cada_linha_do_progresso_abre_o_que_diz(abre_ctx):
    ctx = abre_ctx()
    _usa(ctx)
    ctx.progress.record("shell/080", passed=True)
    ctx.reload_learner()
    ecra = screens.ProgressScreen()
    #: Read from the screen: the number is the one the person types.
    vistas = _numeradas(terminal24.desenha(ctx, ecra, rows=60)[0])
    nomes = [vistas[n].split("   ")[0].strip()
             for n in range(1, max(vistas) + 1)]
    assert nomes == [nome for *_, linhas in ecra._listas(ctx)
                     for nome, *_ in linhas]
    lacunas = [c.name[0].upper() + c.name[1:] for c in ctx.learner.gaps()[:5]]
    assert lacunas and nomes[5:5 + len(lacunas)] == lacunas
    assert nomes[-1].endswith(("(Shell)", "(Makefile)"))
    for n, nome in enumerate(nomes, 1):
        aberto = ecra.on_key(ctx, n).screen
        esperado = (screens.Exames, temas.Temas) if n <= 5 else (
            biblioteca.LibraryPage, biblioteca.ConceptScreen
        ) if n <= 5 + len(lacunas) else screens.nav.Base
        assert isinstance(aberto, esperado), nome
        if n > 5 + len(lacunas):
            assert nome.startswith(f"{aberto.exercise.title} (")
    contas = [linha[1] for linha in ecra._listas(ctx)[0][2]]
    assert sum(int(c.split("/")[1]) for c in contas) == ctx.total
    assert ecra.on_key(ctx, len(nomes) + 1).screen is None


# ===========================================================================
#  One grid
# ===========================================================================


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("tema", NOMES)
@pytest.mark.parametrize("cols", [40, 60, 80, 120])
def test_todas_as_listas_na_grelha_e_inteiras(abre_ctx, cols, tema, lang):
    """In colour and without it the same is read: a colour code that was cut
    ate the next letters, or left its own on the screen."""
    ctx, a_cores = (abre_ctx(cor, lang, tema) for cor in (False, True))
    _usa(ctx)
    a_cores.reload_learner()
    for teclas in LISTAS:
        onde = cols, tema, lang, teclas
        vt = _abre(ctx, *teclas, cols=cols)
        assert vt.linhas() == _abre(a_cores, *teclas, cols=cols).linhas(), onde
        assert vt.rolou == 0, onde
        corpo = [li for li in vt.linhas()[5:] if LINHA.match(li)]
        assert corpo, onde
        fins = set()
        for linha in corpo:
            numero = LINHA.match(linha)[2]
            assert linha.index(numero) == 4, (onde, linha)
            assert linha[7] == " " != linha[8], (onde, linha)
            assert display_width(linha) <= min(cols, 78), (onde, linha)
            fins.add(tuple(m.end() for m in CONTA.finditer(linha, 9)))
        #: Rows with a count end it on the same columns.
        assert len(fins - {()}) <= 1 or teclas == ["9"], (onde, fins)


@pytest.mark.parametrize("cols", [40, 60, 80, 120])
@pytest.mark.parametrize("lang", LANGS)
def test_nenhuma_conta_se_perde(abre_ctx, lang, cols):
    ctx = abre_ctx(lang=lang)
    _usa(ctx)
    for n, tema in enumerate(ctx.temas("shell")[:11], 1):
        linha = _numeradas(_abre(ctx, "2", cols=cols))[n].split()
        assert ctx.conta(tema.base) in linha
        assert cols < 80 or ctx.conta(tema.fundo) in linha
    menu = _numeradas(_abre(ctx, cols=cols))
    for n, (nome, *_) in enumerate(screens.MENU, 2):
        assert screens._conta_do_menu(ctx, nome) in menu[n].split()


def test_cortar_deixa_as_cores_inteiras():
    texto = "ab\x1b[1mcdef\x1b[0m gh\x1b[2mij\x1b[0m"
    for largura in range(1, 12):
        cortado = truncate(texto, largura)
        sem_cor = re.sub(r"\x1b\[\d+m", "", cortado)
        assert "\x1b" not in sem_cor and "[" not in sem_cor
        assert display_width(cortado) == len(sem_cor) == min(largura, 11)
        #: What was turned on is turned off.
        assert cortado.count("\x1b[0m") == 2


def test_uma_so_funcao_desenha_listas():
    for ficheiro in SRC.rglob("*.py"):
        assert not re.search(r"canvas\.(rows|options|meter)\(|"
                             r"def (rows|options|meter)\(",
                             ficheiro.read_text()), ficheiro


# ===========================================================================
#  What the signs mean, on the rule
# ===========================================================================


def test_a_legenda_so_tem_os_sinais_do_ecra(abre_ctx):
    ctx = abre_ctx()
    assert _abre(ctx, "2").linhas()[19].startswith(
        "── → a seguir ──")
    _usa(ctx)
    assert _abre(ctx, "2", "1").linhas()[19].startswith(
        "── ✔ feito   … tentado ──")
    for teclas in ([], ["6"], ["9"], ["10"]):
        assert set(_abre(ctx, *teclas).linhas()[19]) == {"─"}, teclas
    #: On a low terminal, the ones of the lines in sight.
    vistas = [vt.linhas() for vt in terminal24.desenha(
        ctx, screens.Home(), ["2", "n", "n"], rows=16)]
    regua = next(li for li in vistas[-1][5:] if li.startswith("──"))
    assert not any(li[2:3] == "→" for li in vistas[-1])
    assert set(regua) == {"─"}, regua
    #: With lines below, how many and the key, and not the signs.
    assert _abre(ctx, "1", "1").linhas()[19].startswith("── mais ")
