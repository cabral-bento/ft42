"""The card with what the real graders say, one wrong answer per exercise.

`test_cartao` proves that the card fits with the worst verdict there can be.
This one proves that the real ones say something on it: the compiler's error,
the line that differs or the reason, and never an empty space under the ✘.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from ft42 import app, respostas
from ft42.ui import exercicio
from ft42.ui.screen import Palette
from terminal24 import PROMPT, desenha

#: Wrong in every exercise of the track.
ERRADAS = {
    "exame": "int main(void)\n{\n\treturn (0)\n}\n",
    "make": "all:\n\t@echo nada\n",
    "python": "x = 1\n",
    "shell": "false",
}
PARTES = [("exame", n, 4) for n in range(4)] + [
    ("make", 0, 2), ("make", 1, 2), ("python", 0, 1), ("shell", 0, 1)]

PROGRAMA = ("#include <stdio.h>\n#include <unistd.h>\n"
            "int main(void)\n{\n%s\n\treturn (0);\n}\n")
#: What goes wrong in a program that compiles, and what tells it apart.
MODOS = {
    "saída errada": "\tESCREVE;",
    "crash": "\tvolatile int *p = 0;\n\t*p = 1;",
    "ciclo calado": "\twhile (1)\n\t\t;",
    "ciclo a escrever": "\twhile (1)\n\t\tESCREVE;",
}


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="pt") as contexto:
        yield contexto


def corrige(ctx, pares) -> list:
    """The real verdicts, two at a time."""
    with ThreadPoolExecutor(2) as fila:
        return list(fila.map(
            lambda par: ctx.runner_for(par[0]).check(par[1]), pares))


def cartao(ctx, monkeypatch, e, codigo, relatorio) -> list[str]:
    """The screen after that verdict: the ✘ of the band, and the lines under
    it down to the path of the file, or to the statement."""
    class Feito:
        def check(self, _):
            return relatorio

    monkeypatch.setattr(app.Context, "runner_for", lambda *_: Feito())
    if getattr(e, "filename", ""):
        alvo = respostas.resposta(ctx.pasta, e)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(codigo)
        codigo = ""
    vt = desenha(ctx, exercicio.abre(ctx, e), [codigo])[1]
    linhas = vt.linhas()
    assert vt.rolou == 0 and linhas[vt.y] == PROMPT, e.id
    assert linhas[2].startswith(" ┃ ✘ "), f"{e.id}: {linhas[2]}"
    if getattr(e, "filename", ""):
        pasta = respostas.resposta(ctx.pasta, e).relative_to(ctx.pasta.parent)
        fim = linhas.index(f" Ficheiro  ~/{pasta}")
        assert fim <= 10, e.id
        return [linhas[2], *linhas[5:fim + 1]]
    return [linhas[2], *linhas[5:linhas.index("", 5)]]


def erro_do(linhas: list[str]) -> str:
    """The indented lines of the card, without the path: the first error."""
    return "\n".join(l.strip() for l in linhas[1:]
                     if l.startswith("   ") and "~/ft42-rendu" not in l)


@pytest.mark.parametrize("trilho, parte, partes", PARTES)
def test_uma_resposta_errada_em_cada_exercicio(ctx, monkeypatch, trilho,
                                               parte, partes):
    #: The exams have both languages, told apart by the id.
    pares = [(e, ERRADAS["python" if e.id.startswith("exame-py/") else trilho])
             for e in ctx.track(trilho)[parte::partes]]
    for (e, errada), relatorio in zip(pares, corrige(ctx, pares)):
        assert not relatorio.resolvido, f"{e.id}: a resposta errada passou"
        erro = erro_do(cartao(ctx, monkeypatch, e, errada, relatorio))
        assert erro, f"{e.id}: o cartão não diz o que falhou"
        if errada == ERRADAS["exame"]:
            assert f"{e.filename}:3" in erro and "error:" in erro, (e.id, erro)


@pytest.mark.parametrize("rank", ["01", "02", "03", "04", "05", "06"])
def test_cada_tipo_de_erro_por_rank(ctx, monkeypatch, rank):
    #: One whose answer is a program: a `main` given would call something else.
    e = next(e for e in ctx.track(f"exame/{rank}")
             if "main(" in e.solution and "main.c" not in e.given)
    escreve = ("putchar('z')" if "putchar" in (e.allowed or ())
               else 'write(1, "z\\n", 2)')
    pares = [(e, PROGRAMA % corpo.replace("ESCREVE", escreve))
             for corpo in MODOS.values()]
    vistos = {}
    for modo, (_, codigo), relatorio in zip(MODOS, pares, corrige(ctx, pares)):
        linhas = cartao(ctx, monkeypatch, e, codigo, relatorio)
        assert erro_do(linhas), (e.id, modo)
        assert "error:" not in erro_do(linhas), (e.id, modo, "não compilou")
        vistos[modo] = "\n".join(linhas[:-1])
    assert "SIGSEGV" in vistos["crash"], vistos
    #: The one that never stops writing can read like a wrong output.
    del vistos["ciclo a escrever"]
    assert len(set(vistos.values())) == 3, vistos
