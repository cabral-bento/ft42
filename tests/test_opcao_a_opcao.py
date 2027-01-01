"""What an interaction specialist found by pressing every key, 2026-12-24.

One test for each defect, on the 24x80 terminal the student has.
"""

from __future__ import annotations

import contextlib
import json
import re
import sqlite3
import time
from pathlib import Path

import pytest

from ft42 import app, correcao, rendu, respostas
from ft42.core import idioma
from ft42.core.content import DEFAULT_PACKS
from ft42.core.verdict import Finding, Report, Severity
from ft42.ui import caminho, exercicio, screens
from ft42.ui.paginate import Page
from ft42.ui.screen import Canvas, Palette
from terminal24 import desenha, ft42

LINGUAS = ("pt", "en", "fr")


@pytest.fixture
def casa(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    return tmp_path


@pytest.fixture
def abre_ctx(casa):
    with contextlib.ExitStack() as pilha:
        def abre(lang="pt"):
            idioma.define(lang)
            return pilha.enter_context(app.Context(
                casa / "p.db", palette=Palette(enabled=False), lang=lang))
        yield abre


def pronto(vt) -> bool:
    return vt.linha_do_cursor().rstrip() in ("  >", "  $", "  .")


def tentativas(casa: Path) -> list:
    with contextlib.closing(sqlite3.connect(
            casa / ".ft42" / "progress.db")) as base:
        return base.execute("SELECT exercise, passed FROM attempts"
                            " ORDER BY id").fetchall()


# ===========================================================================
#  The answer line
# ===========================================================================


@pytest.mark.parametrize("letra, sinal", [
    ("b", "O que queres fazer"), ("m", "O que queres fazer"),
    ("h", " Pista"), ("s", "Saltaste"), ("?", "ajuda")])
def test_uma_letra_da_barra_na_linha_da_resposta(tmp_path, letra, sinal):
    """`b` was graded: «b: command not found», and three opened the solution."""
    with ft42("--lang", "pt", "shell", "4", home=tmp_path) as s:
        s.le()
        s.linha("", pronto=pronto)
        assert s.vt.linha_do_cursor().rstrip() == "  $"
        dito = s.vt.onde("ou sair se")
        s.linha(letra)
        assert tentativas(tmp_path) == []
        assert s.vt.onde(sinal), "\n".join(s.vt.linhas())
        assert dito, "and the line says how to leave it"


def test_q_sai_da_linha_da_resposta(tmp_path):
    with ft42("--lang", "pt", "shell", "1", home=tmp_path) as s:
        s.le()
        s.linha("", pronto=pronto)
        assert s.linha("q", pronto=pronto) is False
    assert tentativas(tmp_path) == []


def test_os_dois_comandos_um_por_linha(tmp_path):
    """`shell/004` asks for this, and the first enter was already graded."""
    with ft42("--lang", "pt", "shell", "4", home=tmp_path) as s:
        s.le()
        dito = s.vt.onde("escreve a primeira linha e carrega enter")
        s.linha("cd projetos", pronto=pronto)
        assert tentativas(tmp_path) == []
        assert dito
        assert s.vt.linha_do_cursor().rstrip() == "  ."
        assert s.vt.onde("enter sem nada para corrigir")
        s.linha("pwd", pronto=pronto)
        assert tentativas(tmp_path) == []
        s.linha("")
        assert s.vt.onde("✔ Certo: 4 ")
    assert tentativas(tmp_path) == [("shell/004", 1)]


@pytest.mark.parametrize("antes, colado", [
    ("", "cd projetos\r\rpwd\r"), ("", "cd projetos\r\r\rpwd"),
    ("", "#!/bin/bash\r\rcd projetos\r\rpwd\r"),
    #: On the line `$`. With no marks around it: ft42 turns them off, and a
    #: terminal sends them only to who asks.
    ("\r", "cd projetos\r\rpwd")],
    ids=["enter", "no enter", "script", "on the line"])
def test_colar_uma_resposta_com_linhas_vazias(tmp_path, antes, colado):
    """The first empty line graded what was above it, and each of the rest was
    one more failed attempt."""
    with ft42("--lang", "pt", "shell", "4", home=tmp_path) as s:
        s.le()
        if antes:
            s.tecla(antes, pronto=pronto)
        s.envia(colado)
        time.sleep(1)
        assert tentativas(tmp_path) == []
        if not colado.endswith("\r"):
            s.envia("\r")
            time.sleep(0.5)
        s.linha("")
        assert s.vt.onde("✔ Certo: 4 "), "\n".join(s.vt.linhas())
    assert tentativas(tmp_path) == [("shell/004", 1)]


def test_a_meio_da_resposta_a_letra_sai_e_diz_o_que_havia(tmp_path):
    with ft42("--lang", "pt", "shell", "4", home=tmp_path) as s:
        s.le()
        s.linha("cd projetos", pronto=pronto)
        s.linha("b")
        assert tentativas(tmp_path) == []
        assert s.vt.onde("O que queres fazer")
        assert s.vt.onde("cd projetos")


def test_nenhuma_resposta_certa_se_perde(abre_ctx, monkeypatch):
    """Every solution of the shell, line by line, comes out as it went in."""
    for lang in ("pt", "en"):
        ctx = abre_ctx(lang)
        comandos = [e for e in ctx.track("shell") if not e.filename]
        assert len(comandos) > 200
        for e in comandos:
            linhas = e.solution.strip().split("\n")
            fila = iter([*linhas[1:], "", ""])
            monkeypatch.setattr(exercicio, "_le_linha", lambda _: next(fila))
            ecra = exercicio.Exercise(e)
            assert exercicio._read_lines(
                ctx, first=linhas[0], varias=ecra.varias_linhas,
                extra=ecra.extra_keys()) == "\n".join(linhas), e.id
            assert not exercicio._e_tecla(linhas[0]), e.id


@pytest.mark.parametrize("linhas", [
    ["cat > f <<'FIM'", "b", "h", "FIM"],
    ["b() { pwd; }", "b"],
    ["echo 'a", "b", "c'"],
])
def test_uma_letra_que_e_da_resposta(abre_ctx, monkeypatch, linhas):
    ctx, fila = abre_ctx(), iter([*linhas[1:], ""])
    ecra = exercicio.Exercise(ctx.by_id["shell/004"])
    monkeypatch.setattr(exercicio, "_le_linha", lambda _: next(fila))
    assert exercicio._read_lines(ctx, first=linhas[0], varias=True,
                               extra=ecra.extra_keys()) == "\n".join(linhas)


def test_um_guiao_com_linhas_vazias(abre_ctx, monkeypatch):
    """The first empty line cut it in half, and half a script was graded."""
    guiao = ["#!/bin/bash", "", "echo a", "FIM"]
    fila = iter([*guiao, ""])
    monkeypatch.setattr(exercicio, "_le_linha", lambda _: next(fila))
    assert exercicio._read_lines(abre_ctx(), first="cat > f <<'FIM'") \
        == "\n".join(["cat > f <<'FIM'", *guiao])


def test_um_guiao_sem_fim_nao_prende_ninguem(abre_ctx, monkeypatch):
    fila = iter(["#!/bin/bash", "", ""])
    monkeypatch.setattr(exercicio, "_le_linha", lambda _: next(fila))
    assert exercicio._read_lines(abre_ctx(), first="cat > f <<'FIM'") \
        == "cat > f <<'FIM'\n#!/bin/bash"


def test_o_que_o_shell_corre_continua_a_ser_resposta():
    for comando in ("[", ":", ".", "!", "1"):
        assert not exercicio._e_tecla(comando), comando


# ===========================================================================
#  After passing
# ===========================================================================


@pytest.mark.parametrize("lang", LINGUAS)
@pytest.mark.parametrize("feito, novo", [
    ("shell/003", "shell/004"), ("make/001", "make/002")])
def test_o_enunciado_novo_vem_antes_da_explicacao(abre_ctx, lang, feito, novo):
    """16 of the 25 lines were about the one that had passed."""
    ctx = abre_ctx(lang)
    antes, depois = ctx.by_id[feito], ctx.by_id[novo]
    ecra = exercicio.Exercise(depois, "✔ x", antes.explanation.strip())
    *vistos, = desenha(ctx, ecra, ["n"] * 6)
    primeira = re.sub(r"[`*]", "", depois.statement.strip().split("\n")[0])
    assert vistos[0].onde(primeira[:40]), "\n".join(vistos[0].linhas())
    #: And the explanation is announced, in sight or by the rule that says how
    #: much there is below; and still all there.
    titulo = {"pt": "Do que acabaste de passar",
              "en": "About the one you passed",
              "fr": "Sur celui que tu as réussi"}[lang]
    assert any(vt.onde(titulo) for vt in vistos)
    assert vistos[0].onde(titulo) or re.search(r"── .*\d+ .*: n ─", "\n".join(
        vistos[0].linhas()))
    fim = re.sub(r"[`*]", "", antes.explanation.strip()).split()[-1]
    assert any(vt.onde(fim) for vt in vistos)


# ===========================================================================
#  Lists
# ===========================================================================


def paginas(vistos) -> list[str]:
    return ["".join(re.findall(r"(?:página|page) (\d+)/",
                               "\n".join(vt.linhas()))) for vt in vistos]


@pytest.mark.parametrize("rows", [24, 30])
@pytest.mark.parametrize("ecra", [
    lambda: screens.Track("shell", "shell"),
    lambda: screens.Track("make", "makefile"),
    lambda: screens.Track("python", "python"),
    lambda: screens.EcraRank("02")._lista,
    caminho.Percurso, lambda: screens.Search("make")],
    ids=["shell", "make", "python", "rank", "percurso", "procura"])
def test_um_toque_uma_pagina(abre_ctx, ecra, rows):
    ctx = abre_ctx()
    ecra = ecra()
    if callable(ecra):
        ecra = ecra(ctx).screen
    primeiro, = desenha(ctx, ecra, rows=rows)
    n = ecra.page.pages
    vistos = desenha(ctx, ecra, ["n"] * n + ["p"] * n, rows=rows)
    ida = [str(i + 1) for i in range(n)]
    #: Around the end, and back.
    assert paginas(vistos) == [*ida, ida[0], *ida[::-1]]
    #: And nothing is left behind: every number of every page is in sight.
    numeros = []
    for vt in vistos[:n]:
        numeros += [int(m[1]) for li in vt.linhas()
                    if (m := re.match(r"  \S? +(\d+) ", li))]
        assert not vt.onde("── linhas ")
    #: They go on from one page to the next: each is a place in the list.
    assert numeros == list(range(1, ecra.page.total + 1))


def test_o_percurso_conta_projetos(abre_ctx):
    """It said «lines 1–16 of 17» with 27 projects."""
    ctx = abre_ctx()
    vt, = desenha(ctx, caminho.Percurso())
    assert vt.onde(f"de {len(ctx.projetos)}, página 1/")
    assert not vt.onde("── linhas ")


def test_as_paginas_acabam_onde_acaba_o_ecra():
    pagina = Page(list("aaabbbbbbc"), altura=lambda x, acima: 1 + (x != acima))
    assert pagina.pages == 1
    assert pagina.cabe_em(4) and pagina.visible == list("aaa")
    assert not pagina.cabe_em(4)
    juntas = []
    for _ in range(pagina.pages):
        assert pagina.linhas_a_vista <= 4
        juntas += pagina.visible
        pagina.next()
    assert juntas == list("aaabbbbbbc") and pagina.index == 0
    pagina.focus("c")
    assert pagina.visible[-1] == "c"
    pagina.cabe_em(6)
    assert "c" in pagina.visible, "another height keeps the place"


# ===========================================================================
#  The same file, graded again
# ===========================================================================


def test_o_mesmo_ficheiro_nao_conta_duas_vezes(abre_ctx, casa):
    """Three enters in a row opened the solution."""
    ctx = abre_ctx()
    e = ctx.by_id["make/001"]
    alvo = respostas.resposta(ctx.pasta, e)
    alvo.parent.mkdir(parents=True)
    alvo.write_text("nada\n")
    vistos = desenha(ctx, exercicio.Exercise(e), ["", "", ""])
    assert ctx.progress.stats(e.id).attempts == 1
    assert not ctx.progress.may_reveal_solution(e.id, e.reveal_after)
    assert not vistos[1].onde("não contou")
    assert all(vt.onde("não contou") for vt in vistos[2:])
    assert vistos[-1].onde("✘"), "what is wrong stays in sight"

    #: Closed and opened again, and from the command line, the same.
    outro = abre_ctx()
    desenha(outro, exercicio.Exercise(e), [""])
    assert rendu.corrige(outro, alvo, e, time.monotonic()) is False
    assert outro.progress.stats(e.id).attempts == 1
    alvo.write_text("nada ainda\n")
    desenha(outro, exercicio.Exercise(e), [""])
    assert outro.progress.stats(e.id).attempts == 2
    alvo.write_text(e.solution)
    desenha(outro, exercicio.Exercise(e), [""])
    assert outro.progress.stats(e.id).solved


def test_o_mesmo_ficheiro_que_agora_passa_fica_gravado(abre_ctx, monkeypatch):
    """It failed because of something on the machine, that is now there."""
    ctx = abre_ctx()
    e = ctx.by_id["make/001"]
    with monkeypatch.context() as m:
        m.setattr(ctx.runner_for(e).__class__, "check", lambda self, _: Report(
            "x", [Finding(severity=Severity.FAIL, title="x")], 0, 1))
        correcao.avalia(ctx, e, e.solution, 1)
    assert not ctx.progress.stats(e.id).solved
    correcao.avalia(ctx, e, e.solution, 1)
    assert ctx.progress.stats(e.id).solved


# ===========================================================================
#  Where one was
# ===========================================================================


def test_o_salto_sobrevive_a_fechar(abre_ctx):
    ctx = abre_ctx()
    ctx.progress.record("shell/002", passed=False)
    desenha(ctx, exercicio.Exercise(ctx.by_id["shell/002"]), ["s"])
    aqui = ctx.para_continuar().id
    assert aqui != "shell/002"
    assert abre_ctx().para_continuar().id == aqui


@pytest.mark.parametrize("dados", [
    "", "[]", "{", '{"em": "x", "exercicio": "shell/003"}',
    '{"em": 1, "exercicio": 3}', '{"em": NaN, "exercicio": "shell/003"}',
    json.dumps({"em": time.time() + 9e6, "exercicio": "shell/003"}),
    '{"em": 1, "exercicio": "shell/que-nao-ha"}',
    f'{{"em": -{"9" * 400}, "exercicio": "shell/003"}}', "[" * 200_000],
    ids=range(10))
def test_um_salto_estragado_nao_impede_de_abrir(abre_ctx, casa, dados):
    (casa / "salto.json").write_text(dados)
    assert abre_ctx().para_continuar().id == "shell/001"


# ===========================================================================
#  The rest
# ===========================================================================


def test_nenhum_exemplo_tem_o_nome_de_uma_pessoa():
    com_nome = [p for p in DEFAULT_PACKS.rglob("*")
                if p.suffix in (".md", ".toml")
                and "cabral" in p.read_text(encoding="utf-8").lower()]
    assert com_nome == []


@pytest.mark.parametrize("lang", LINGUAS)
def test_o_menu_a_40_colunas(abre_ctx, lang):
    vt, = desenha(abre_ctx(lang), screens.Home(), cols=40)
    assert not vt.onde("**"), "\n".join(vt.linhas())
    assert vt.onde("9  ")


def test_o_enfase_cortado_fecha():
    canvas = Canvas(palette=Palette(enabled=False), width=30)
    canvas.entry("search_and_replace", "**" + "x" * 30 + "** `aa bb`")
    assert canvas.lines[0].endswith("…")
    assert "*" not in "".join(canvas.lines), canvas.lines


def test_o_enunciado_diz_que_sao_so_os_nomes(abre_ctx):
    """`ls -l` lists the contents of the folder too, and fails."""
    assert "só os nomes" in abre_ctx("pt").by_id["shell/002"].statement
    assert "only the names" in abre_ctx("en").by_id["shell/002"].statement
