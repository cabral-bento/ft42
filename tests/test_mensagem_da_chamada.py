"""The call that failed and the two values, in the first screen, to copy.

In an exam there is nothing else to go by: «returned another value», with the
call cut in half, left the student with nothing to try.
"""

from __future__ import annotations

import ast
import json
import re
import shutil

import pytest

from ft42 import app, prova
from ft42.core import chamada, exames, idioma
from ft42.core.pyex import PyRunner
from ft42.ui import screens
from ft42.ui.screen import Palette
from terminal24 import desenha
from test_cartao import casa  # noqa: F401  a fixture
from test_exame_python import PACK

ROTULOS = {"pt": ("chamada", "esperado", "obtido"),
           "en": ("call", "expected", "got"),
           "fr": ("appel", "attendu", "obtenu")}


@pytest.fixture
def um(casa, monkeypatch, tmp_path):  # noqa: F811
    """`ctx` where `dobro` returns what it is given, tried with one call."""
    ctxs = []

    def com(call: str, lang: str = "pt"):
        pasta = tmp_path / f"pack{len(ctxs)}"
        pasta.mkdir()
        texto = (PACK / "rank03.toml").read_text()
        bloco, resto = texto.split("\n[[exercise]]", 2)[1:]
        antes = bloco.split("[[exercise.case]]")[0]
        antes = re.sub(r"(?s)solution = \"\"\".*?\"\"\"",
                       'solution = """\ndef dobro(*n):\n    return n[0]\n"""',
                       antes)
        antes = re.sub(r"signature = .*", 'signature = "def dobro(*n):"', antes)
        (pasta / "rank03.toml").write_text(
            texto.split("\n[[exercise]]", 1)[0] + "\n[[exercise]]" + antes
            + f"[[exercise.case]]\ncall = {json.dumps(call)}\n\n"
            + "\n[[exercise]]" + resto)
        for outro in PACK.iterdir():
            if outro.name != "rank03.toml":
                shutil.copy(outro, pasta)
        monkeypatch.setattr(exames, "PASTA_PY", pasta)
        idioma.define(lang)
        ctx = app.Context(casa / f"p{len(ctxs)}.db",
                          palette=Palette(enabled=False), lang=lang)
        ctxs.append(ctx)
        return ctx, ctx.by_id["exame-py/031-dobro"]
    yield com
    for ctx in ctxs:
        ctx.close()


def falha(ctx, e, modo: str, corpo: str):
    """The first screen after a wrong answer, with nothing else pressed."""
    if modo == "exame":
        prova.Prova.comeca(ctx, ctx.pasta, "03", 180)
        ficheiro = ctx.pasta / ".exame.json"
        dados = json.loads(ficheiro.read_text())
        dados["exercicios"][0] = e.id
        ficheiro.write_text(json.dumps(dados))
        ecra = screens.abre(ctx, e)
    else:
        ecra = screens.Exercise(e)
    alvo = ecra._alvo(ctx)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(f"def dobro(*n):\n    return {corpo}\n")
    return desenha(ctx, ecra, [""])[-1]


def campo(vt, rotulos, nome: str) -> str:
    """What is on the right of a name, over as many lines as it takes: what a
    person selects with the mouse."""
    linhas = vt.linhas()
    onde = [i for i, linha in enumerate(linhas)
            if linha.strip().startswith(nome + " ")]
    assert onde, f"no «{nome}» in sight:\n" + "\n".join(linhas[3:14])
    n = onde[0]
    dito = [linhas[n][12:]]
    for linha in linhas[n + 1:]:
        if linha[:12].strip():
            break
        dito.append(linha[12:])
    return "\n".join(dito).strip()


CHAMADAS = [
    "dobro(['11:00-12:30', '09:30-10:15', '12:50-14:00'], '09:00', '13:00')",
    "dobro(['12 Pão  de   Forma', 'uvas', '  pão de forma', 'pão', '10  UVAS'])",
    "dobro(['um texto  comprido que não cabe numa só linha deste terminal, "
    "nem com muito boa vontade'], {'a': (1, 2), 'b': \"it's\"}, 3)",
    "dobro([[n, n + 1, [n]] for n in range(0, 4) if n not in (100, 200, 300)])",
]


@pytest.mark.parametrize("modo", ["exame", "treino"])
@pytest.mark.parametrize("lang", ["pt", "en", "fr"])
@pytest.mark.parametrize("call", CHAMADAS)
def test_a_chamada_e_os_dois_valores_no_primeiro_ecra(um, modo, lang, call):
    ctx, e = um(call, lang)
    vt = falha(ctx, e, modo, "[*n[0][:-1], 'x']")
    assert vt.rolou == 0
    chama, quer, veio = (campo(vt, ROTULOS[lang], r) for r in ROTULOS[lang])
    assert "…" not in chama + quer + veio
    dado = eval(call, {"dobro": lambda *n: n})
    assert eval(chama, {"dobro": lambda *n: n}) == dado
    assert ast.literal_eval(quer) == dado[0]
    assert ast.literal_eval(veio) == [*dado[0][:-1], "x"]


def test_o_que_cabe_no_titulo_fica_no_titulo(um):
    ctx, e = um("dobro('a  b')")
    vt = falha(ctx, e, "exame", "1")
    assert vt.onde(" ✘ dobro('a  b') devolveu 1, esperava 'a  b'")
    assert not vt.onde("chamada ")


def test_um_erro_tambem_mostra_a_chamada_inteira(um):
    ctx, e = um(CHAMADAS[0])
    vt = falha(ctx, e, "exame", "1 // 0")
    assert vt.onde(" ✘ dobro(…) parou com um erro: ZeroDivisionError")
    assert vt.onde("ZeroDivisionError: ")
    chama = campo(vt, ROTULOS["pt"], "chamada")
    assert ast.dump(ast.parse(chama)) == ast.dump(ast.parse(CHAMADAS[0]))


def test_so_o_que_e_mesmo_grande_se_corta_a_volta_da_diferenca(um):
    ctx, e = um("dobro(list(range(5000)))")
    vt = falha(ctx, e, "exame", "[*range(4000), -7, *range(4001, 5000)]")
    assert vt.rolou == 0 and vt.onde("-7")
    assert "4000" in campo(vt, ROTULOS["pt"], "esperado")


def test_o_mesmo_no_ft42_drill_grade(um):
    """There the title comes with the rest, and not in a card."""
    ctx, e = um(CHAMADAS[1])
    tela = ctx.canvas()
    relatorio = PyRunner(e).check("def dobro(*n):\n    return [1]\n")
    screens._draw_report(ctx, tela, relatorio)
    escrito = "\n".join(tela.lines)
    assert "chamada:" in escrito and "'12 Pão  de   Forma'" in escrito
    assert "[1]" in escrito


@pytest.mark.parametrize("codigo", [
    *CHAMADAS, "f(" + ", ".join(map(str, range(90))) + ")",
    "f('" + "a" * 300 + "')", "f(b'" + "x" * 200 + "', x=" + repr("\n" * 90) + ")",
    "f((-3) ** 2) + f(-3)", "{'k': [" + "'v', " * 40 + "]}", "f()",
])
@pytest.mark.parametrize("largura", [30, 66])
def test_partida_em_linhas_continua_a_ser_o_mesmo_python(codigo, largura):
    linhas = chamada.em_linhas(codigo, largura)
    assert max(map(len, linhas)) <= largura
    assert ast.dump(ast.parse("\n".join(linhas), mode="eval")) == ast.dump(
        ast.parse(codigo, mode="eval"))
