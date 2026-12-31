"""The look: the colours measured, the menu in 24 lines, the statement in sight.

The contrast is computed, as WCAG 2 does it, and not judged by eye. On the
themes that paint the background it is against that background; where the
terminal decides it, only the marks may take a colour, and what is measured is
the person's own text, and that text faint, on the `DE_FABRICA` palettes.
"""

from __future__ import annotations

import re
import statistics
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ft42 import app  # noqa: E402
from ft42.core import idioma  # noqa: E402
from ft42.ui import caminho, definicoes, exercicio, screens, tema, terminal  # noqa: E402
from ft42.ui.screen import (  # noqa: E402
    Canvas, Faixa, Palette, display_width)
from terminal24 import desenha, ft42, quadro  # noqa: E402

LINGUAS = ("pt", "en", "fr")
PINTADOS = [n for n, c in tema.CORES.items() if c.fundo]
LOGOTIPOS = [n for n in tema.LOGOS if n != "none"]
TRUECOLOR, CORES_256 = 1 << 24, 256

#: Text and background, as they come: GNOME dark and light, Ubuntu, Konsole,
#: and xterm both ways. On Tango light, which has to be picked, faint is 4.2.
DE_FABRICA = (("d0cfcc", "171421"), ("171421", "ffffff"), ("ffffff", "300a24"),
              ("fcfcfc", "232627"), ("e5e5e5", "000000"), ("000000", "ffffff"))


def _luz(cor) -> float:
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
               for v in (c / 255 for c in cor))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b) -> float:
    claro, escuro = sorted((_luz(a), _luz(b)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def _cor(codigo: str) -> tuple[int, ...]:
    """The colour of a `38;2;r;g;b` or `38;5;n`, as the terminal reads it."""
    partes = [int(n) for n in codigo.split(";")]
    return tuple(partes[2:]) if partes[1] == 2 else tema.rgb256(partes[2])


def pior(nome: str, quantas: int) -> float:
    base, papeis = tema.codigos(nome, quantas)
    texto, fundo = re.fullmatch(r"(38;.*);(48;.*)", base).groups()
    return min(contraste(_cor(c), _cor(fundo))
               for c in (texto, *papeis.values()))


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setattr(tema, "CONFIG", tmp_path / "tema")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "work"))
    monkeypatch.setenv("COLORTERM", "truecolor")
    monkeypatch.setenv("TERM", "xterm-256color")
    (tmp_path / "work").mkdir()
    with app.Context(tmp_path / "p.db", palette=Palette(True),
                     width=78, lang="pt") as c:
        yield c
    idioma.define("pt")


# -- colours ---------------------------------------------------------------


def test_sao_nove_temas_e_cinco_logotipos():
    assert len(tema.CORES) == 9 and len(LOGOTIPOS) == 5
    assert PINTADOS == [n for n in tema.CORES if n != "terminal"]


@pytest.mark.parametrize("quantas", (TRUECOLOR, CORES_256))
@pytest.mark.parametrize("nome", PINTADOS)
def test_todo_o_texto_se_le_no_fundo_do_tema(nome, quantas):
    assert pior(nome, quantas) >= 4.5


def test_o_texto_esbatido_le_se_nas_paletas_de_fabrica():
    """Faint is two thirds of the text and one of the background (VTE)."""
    for texto, fundo in DE_FABRICA:
        t, f = tema.rgb(texto), tema.rgb(fundo)
        esbatido = tuple((2 * a + b) / 3 for a, b in zip(t, f))
        assert min(contraste(t, f), contraste(esbatido, f)) >= 4.5, fundo


@pytest.mark.parametrize("nome,quantas", [("terminal", TRUECOLOR)]
                         + [(n, 16) for n in tema.CORES])
def test_sem_fundo_proprio_nenhuma_palavra_leva_cor(ctx, monkeypatch, nome,
                                                    quantas):
    if quantas == 16:
        monkeypatch.delenv("COLORTERM")
        monkeypatch.setenv("TERM", "xterm")
    ctx.escolhe("cores", nome)
    ctx.pinta = True
    ctx.veste()
    assert not ctx.palette.base
    for ecra in (screens.Home(), screens.Track(), caminho.Percurso(),
                 screens.ProgressScreen(), definicoes.EsquemaDeCores(),
                 exercicio.abre(ctx, ctx.by_id["make/010"])):
        ecra.entra(ctx)
        canvas = quadro(ctx, ecra)
        canvas.keybar([("/", "procurar"), ("?", "ajuda")])
        for cor, dito in re.findall(r"\x1b\[(3\d|9\d)m([^\x1b]*)",
                                    canvas.render()):
            assert not any(ch.isalnum() for ch in dito), (cor, dito)


def test_sem_cor_nao_sai_um_codigo_e_o_certo_distingue_se(ctx, monkeypatch):
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True, raising=False)
    for variavel, valor in (("NO_COLOR", "1"), ("TERM", "dumb")):
        with monkeypatch.context() as m:
            m.setenv(variavel, valor)
            assert not Palette().enabled
    ctx.palette = Palette(False)
    for nome in tema.CORES:
        ctx.escolhe("cores", nome)
        ctx.pinta = True
        ctx.veste()
        canvas = ctx.canvas()
        definicoes.EsquemaDeCores().draw(ctx, canvas)
        texto = canvas.render()
        assert "\x1b" not in texto and "✔" in texto and "✘" in texto
        assert "•" in next(li for li in texto.splitlines() if nome in li)


# -- choosing --------------------------------------------------------------


def _fundo(nome: str) -> str:
    return tema.codigos(nome, TRUECOLOR)[0]


def test_as_setas_mostram_e_so_o_enter_grava(ctx, tmp_path):
    vestidas = []

    def ve():
        vestidas.append((ctx.palette.base, ctx.tema.logo))

    baixo = terminal.BAIXO
    desenha(ctx, screens.Home(), ("10", "3", baixo, baixo, ve, "b", ve))
    assert _fundo("night") in vestidas[0][0] and not vestidas[1][0]
    assert not (tmp_path / "cores").exists()

    desenha(ctx, screens.Home(), ("10", "3", baixo, baixo, "", ve))
    assert _fundo("night") in vestidas[2][0]
    assert tema.guardado("cores") == "night"

    desenha(ctx, screens.Home(), ("10", "4", *[baixo] * 5, ve, "b", ve,
                                  "4", "5", ve))
    assert [v[1] for v in vestidas[3:]] == [
        tema.LOGOS["block"], (), tema.LOGOS["block"]]
    assert tema.guardado("logo") == "block"
    with app.Context(tmp_path / "p2.db", palette=Palette(False)) as outra:
        assert outra.aspeto["cores"] == "night"
        assert outra.tema.logo == tema.LOGOS["block"]


@pytest.mark.parametrize("lixo", (b"ja-nao-existe\n", b"", b"\xff\x00\x1b"))
def test_um_valor_que_ja_nao_existe_volta_ao_de_omissao(tmp_path, monkeypatch,
                                                        lixo):
    monkeypatch.setattr(tema, "CONFIG", tmp_path / "tema")
    for campo in tema.ESCOLHAS:
        (tmp_path / campo).write_bytes(lixo)
    with app.Context(tmp_path / "p.db", palette=Palette(True)) as c:
        assert c.aspeto == {"tema": "simples", "cores": "terminal", "logo": ""}
        assert desenha(c, definicoes.Logotipo())[0].onde("heavy")


def test_fora_do_ecra_de_aplicacao_nada_fica_pintado(tmp_path):
    """The shell gets its own colours back, and so does a report in it."""
    (tmp_path / ".ft42").mkdir()
    (tmp_path / ".ft42" / "cores").write_text("paper\n")
    (tmp_path / ".ft42" / "lang").write_text("pt\n")
    env = {"COLORTERM": "truecolor", "FT42_WORK": str(tmp_path / "w")}
    (tmp_path / "w").mkdir()
    with ft42(home=tmp_path, extra=env) as s:
        s.le()
        assert _fundo("paper") in s.bruto
        s.linha("q")
        s.fecha()
        saida = s.bruto.rpartition("\x1b[?1049l")
        assert saida[0].endswith("\x1b[0m") and "48;2" not in saida[2]


def test_as_cores_nao_mudam_onde_a_linha_parte(ctx):
    """A theme's codes are long, and the wrap counted them as text."""
    dito = "Ainda não há resposta: esse ficheiro não existe. " * 3
    vistos = set()
    for nome in tema.CORES:
        ctx.escolhe("cores", nome)
        vistos.add("\n".join(
            desenha(ctx, screens.Home(), mensagem=dito)[0].linhas()))
    assert len(vistos) == 1


# -- the room --------------------------------------------------------------


@pytest.mark.parametrize("lang", LINGUAS)
def test_o_menu_cabe_com_cada_logotipo(ctx, monkeypatch, lang):
    """In the worst case: the longest title, from the old curriculum, with an
    exam running or not."""
    ctx.set_lang(lang)
    antigos = [e for e in ctx.exercises if screens.ranks.marca(e.id, lang)]
    longo = max(antigos, key=lambda e: len(e.title + e.id))
    comprido = max(ctx.exercises, key=lambda e: len(e.title + e.id))
    for logo in LOGOTIPOS:
        ctx.escolhe("logo", logo)
        for desenho in tema.TEMAS:
            ctx.escolhe("tema", desenho)
            for alvo in (longo, comprido):
                monkeypatch.setattr(ctx, "para_continuar", lambda *_: alvo)
                linhas = desenha(ctx, screens.Home())[0].linhas()
                texto = "\n".join(linhas)
                usa = tema.LOGOS["segment" if desenho == "ascii" else logo]
                #: All of it, or none where it would cut the name.
                cabe = len(linhas[2]) + 2 + len(usa[0]) <= ctx.canvas().width
                partes = [p.rstrip() in texto for p in usa]
                assert alvo.title in texto, (logo, desenho)
                assert all(partes) or not cabe, (logo, desenho)
                assert "10  " + ctx.t("menu.definicoes") in texto
                assert linhas[0].startswith(" ft42 "), (logo, alvo.id)
                assert "n " + ctx.t("tecla.mais_texto") not in texto


@pytest.mark.parametrize("cols", (40, 60, 80, 120))
def test_o_cabecalho_nao_transborda_nem_corta_por_causa_do_logotipo(ctx, cols):
    ctx.width = min(cols, 78)
    for logo in tema.LOGOS:
        ctx.escolhe("logo", logo)
        for trilho in ([], ["Definições", "x" * 50]):
            com, sem = ctx.canvas(), ctx.canvas()
            for c in (com, sem):
                c.header(trilho, ("0/856 feitos",))
                c.faixa(Faixa("A seguir: " + "x" * 9 * len(trilho)),
                        logo=ctx.tema.logo if c is com else ())
                c.keybar([("q", "sair")], "mais 21 linhas: n")
            assert len(com.lines) == len(sem.lines)
            assert max(map(display_width, com.lines)) <= ctx.width
            assert ("…" in com.render()) == ("…" in sem.render())


def _enunciado_a_vista(ctx, e) -> tuple[int, int]:
    """Lines of the statement on the screen as it opens: all, and with text."""
    canvas = Canvas(Palette(False), ctx.width)
    if e.id.startswith("exame/"):
        exercicio._draw_enunciado(canvas, e.statement)
    else:
        canvas.text(e.statement, indent=" ")
    inteiro = "\n".join(li.rstrip() for li in canvas.lines).strip("\n")
    procura = inteiro.split("\n")
    ecra = [li.rstrip() for li in
            desenha(ctx, exercicio.abre(ctx, e))[0].linhas()]
    melhor: list[str] = []
    for r in range(len(ecra)):
        n = 0
        while n < len(procura) and r + n < len(ecra) \
                and ecra[r + n] == procura[n]:
            n += 1
        melhor = max(melhor, procura[:n], key=len)
    return len(melhor), sum(1 for li in melhor if li)


def test_seis_linhas_de_enunciado_em_mediana(ctx):
    """On every exercise with a file; a shell one is shorter than that and is
    whole on the screen. Blank lines are not counted."""
    ctx.palette = Palette(False)
    com_texto = [_enunciado_a_vista(ctx, e)[1] for e in ctx.exercises
                 if getattr(e, "filename", "")]
    assert len(com_texto) > 600
    assert statistics.median(com_texto) >= 6


def test_o_erro_nao_se_diz_duas_vezes(ctx):
    """The card has it at the top; the report under it adds only what is new."""
    from ft42.core.verdict import Finding, Report, Severity

    ex = ctx.by_id["make/001"]

    def ecra(**campos) -> str:
        s = exercicio.abre(ctx, ex)
        s.report = Report(target=ex.id, total_cases=1, findings=[Finding(
            severity=Severity.FAIL, title="caso 1", **campos)])
        canvas = ctx.canvas()
        s.draw(ctx, canvas)
        return canvas.render()

    curto = ecra(why="Esperava que criou ola.txt.", fix="Vê a receita.",
                 evidence="echo ola")
    assert curto.count("Esperava que criou") == 1, curto
    assert curto.count("Vê a receita.") == 1
    uma = ecra(why="", fix="", evidence="esperado:\nazul\n--- obtido:\nverde")
    assert (uma.count("azul"), uma.count("verde")) == (1, 1), uma
    #: What the card cuts or leaves out is still said whole.
    varias = ecra(why="", fix="",
                  evidence="esperado:\nazul\nrosa\n--- obtido:\nverde\nrosa")
    assert varias.count("azul") == 2 and "rosa" in varias, varias
    longa = "z" * 200
    assert ecra(why="", fix="", evidence=f"esperado:\n{longa}\n--- obtido:\nb"
                ).count("esperado") == 2


def test_sair_de_um_tema_pintado_limpa_sem_a_cor_dele(ctx, capsys, monkeypatch):
    monkeypatch.setattr("ft42.ui.terminal.interativo", lambda: True)
    ctx.canvas().text("ola").show()
    assert capsys.readouterr().out.startswith("\x1b[0m")
