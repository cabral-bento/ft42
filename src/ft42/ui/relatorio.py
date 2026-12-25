"""The first finding of a report: its lines on the exercise's card, and all of
it below. The exercise's screen and `ft42 drill --grade` draw it here.
"""

from __future__ import annotations

import dataclasses
import itertools
import os
import re
import textwrap

from ..core.chamada import em_linhas
from ..core.idioma import L
from ..core.trilhos import procura
from ..core.verdict import Report, separa_chamada
from .comando import parte as parte_o_comando
from .screen import (
    PASTA_DE_CORRER, Canvas, display_width, reflow, torna_visivel, truncate)


def culpa(fault) -> str:
    return fault.rotulo


def _em_linhas(texto: str, largura: int, limite: int = 2) -> list[str]:
    """The text wrapped to `limite` lines; what is left over is cut."""
    linhas = textwrap.wrap(texto, largura) or [""]
    if len(linhas) > limite:
        linhas[limite - 1:] = [" ".join(linhas[limite - 1:])]
    return [truncate(linha, largura) for linha in linhas]


#: gcc, then clang; and what each linker (GNU, then macOS) says before that.
_RESUMO_DO_LINKER = re.compile(
    r"ld returned \d+ exit status|linker command failed")
_CAUSA_DO_LINKER = re.compile(
    r"undefined reference to|multiple definition of|cannot find -l"
    r"|referenced from:|duplicate symbol")


def _linhas_da_prova(finding, largura: int, limite: int = 10) -> list[str]:
    """The evidence of a finding that is not a comparison of outputs.

    It is the compiler's error, the interpreter's message, the arguments the
    program crashed with. It was kept and never shown: the screen said «read the
    compiler's first error» and there was no error to read.
    """
    texto = PASTA_DE_CORRER.sub("", torna_visivel(finding.evidence))
    linhas: list[str] = []
    for linha in texto.expandtabs(4).splitlines():
        if not linha.strip() or linha.strip() in finding.why:
            continue
        if linha[0] != " " and display_width(linha) > largura:
            linhas += textwrap.wrap(linha, largura, subsequent_indent="  ")
        else:
            #: The source and the `^` under it: wrapping them would point at
            #: the wrong place.
            linhas.append(truncate(linha, largura))
    if len(linhas) <= limite:
        return linhas
    #: The compiler's first error is the one that matters; in a traceback, it
    #: is the last line.
    if "Traceback" in texto:
        return ["…"] + linhas[-limite:]
    return linhas[:limite] + ["…"]


def _e_comando(ident: str) -> bool:
    """Whether what is run in this exercise is a shell command, and not a call
    of the function the person wrote."""
    trilho = procura(ident)
    return trilho is not None and trilho.lingua_de(ident) == "shell"


def primeiro_erro(finding, largura: int, comando: bool = False) -> list[str]:
    """Where it went wrong, in two lines at most, for the top of the screen.

    The whole evidence is drawn below. Here goes the line that differs, the
    compiler's error or the reason, whichever this finding has. A call too long
    for the title goes first, whole, and then the two values.
    """
    call, finding = _separa(finding, largura)
    if call:
        return _a_chamada_e_o_resto(call, finding, largura, comando)
    prova = torna_visivel(finding.evidence)
    contexto, comparou, obtido = prova.partition("--- obtido:")
    if comparou:
        pares = itertools.zip_longest(
            contexto.partition("esperado:")[2].strip("\n").split("\n"),
            obtido.strip("\n").split("\n"), fillvalue="")
        for quis, veio in pares:
            #: A space or a newline too many cannot be seen side by side: that
            #: one is said in words, by `why`.
            if quis.rstrip() == veio.rstrip():
                continue
            rotulos = (L("esperado ", "expected ", "attendu  "),
                       L("obtido   ", "got      ", "obtenu   "))
            cabe = largura - len(rotulos[0])
            #: The two cut at the same place, with the difference in sight.
            inicio = len(os.path.commonprefix([quis, veio]))
            inicio = inicio - cabe // 2 if inicio > cabe - 12 else 0
            return [rotulo + truncate(
                        ("…" + linha[inicio:] if inicio else linha)
                        or L("(nada)", "(nothing)", "(rien)"), cabe)
                    for rotulo, linha in zip(rotulos, (quis, veio))]
    porque = _em_linhas(torna_visivel(finding.why), largura)
    if comparou:
        return porque
    linhas = [linha.strip() for linha in PASTA_DE_CORRER.sub(
        "", prova).splitlines()]
    linhas = [linha for linha in linhas if linha and linha not in finding.why]
    #: The linker's own `error:` only says that it failed: the cause is above.
    erro = next((linha for linha in linhas if "error:" in linha
                 and not _RESUMO_DO_LINKER.search(linha)), "") \
        or next((linha for linha in linhas if _CAUSA_DO_LINKER.search(linha)),
                "")
    if erro:
        return _em_linhas(erro, largura)
    if len(porque) < 2 and linhas:
        #: In a traceback, with or without its title, the error comes last.
        pilha = linhas[0].startswith(("Traceback", 'File "'))
        porque.append(truncate(linhas[-1 if pilha else 0], largura))
    return porque


def _separa(finding, largura: int):
    """The call, and the finding without it. Without the values too, when the
    title is one line of this screen and has the three."""
    call, resto = separa_chamada(finding.evidence)
    if not call:
        return "", finding
    contexto, comparou, valores = resto.partition("esperado:")
    if display_width(torna_visivel(finding.title)) <= largura and all(
            dito.strip("\n") in finding.title
            for dito in (call, *valores.partition("--- obtido:")[::2])):
        call, resto = "", contexto if comparou else resto
    return torna_visivel(call), dataclasses.replace(finding, evidence=resto)


def _blocos(call: str, finding, largura: int,
            comando: bool = False) -> list[tuple[str, list[str]]]:
    """The call and the two values, each with its name, in lines of this screen
    that can still be copied. A command that cannot be in such lines, or in as
    many as the card has, is under the card (`desenha`)."""
    nomes = [L("comando", "command", "commande") if comando
             else L("chamada", "call", "appel"), L("esperado", "expected", "attendu"),
             L("obtido", "got", "obtenu")]
    quis, comparou, veio = torna_visivel(
        finding.evidence.partition("esperado:")[2]).partition("--- obtido:")
    textos = [call] + ([quis.strip("\n"), veio.strip("\n")] if comparou else [])
    blocos = [(nome, [parte for linha in texto.split("\n")
                      for parte in em_linhas(linha, largura, display_width)])
              for nome, texto in zip(nomes, textos)]
    if comando:
        blocos[0] = nomes[0], _comando_no_cartao(call, largura) or [
            L("está inteiro aqui em baixo", "it is whole, just below",
              "en entier ci-dessous")]
    return blocos


def _comando_no_cartao(call: str, largura: int) -> list[str] | None:
    linhas = parte_o_comando(call, largura, display_width)
    return linhas if linhas and len(linhas) <= _LINHAS_NO_CARTAO[0] else None


#: What a call and each value may take of the card, on the left and in height.
_NOME_NO_CARTAO = 9
_LINHAS_NO_CARTAO = {0: 6, 1: 3, 2: 3}


def _no_cartao(blocos: list[tuple[str, list[str]]]) -> list[str] | None:
    """The blocks for the card, or `None` if they do not all fit whole."""
    if any(len(linhas) > _LINHAS_NO_CARTAO[n]
           for n, (_, linhas) in enumerate(blocos)):
        return None
    return [(nome if n == 0 else "").ljust(_NOME_NO_CARTAO) + linha
            for nome, linhas in blocos for n, linha in enumerate(linhas)]


def _a_chamada_e_o_resto(call: str, finding, largura: int,
                         comando: bool = False) -> list[str]:
    blocos = _blocos(call, finding, largura - _NOME_NO_CARTAO, comando)
    vistas = _no_cartao(blocos)
    if vistas is None:
        #: Whole below, under the card; here, the start of the call and the
        #: lines where the values part ways.
        difere = next((n for n, (a, b) in enumerate(zip(
            blocos[1][1], blocos[2][1])) if a != b), 0) \
            if len(blocos) > 1 else 0
        vistas = []
        for n, (nome, linhas) in enumerate(blocos):
            cabe = _LINHAS_NO_CARTAO[n]
            de = max(0, min(difere - 1, len(linhas) - cabe)) if n else 0
            corte = linhas[de:de + cabe]
            if de + cabe < len(linhas):
                corte[-1] = truncate(corte[-1] + " …", largura - _NOME_NO_CARTAO)
            vistas += [(nome if i == 0 else "").ljust(_NOME_NO_CARTAO) + linha
                       for i, linha in enumerate(corte)]
    if len(blocos) == 1:
        return vistas + primeiro_erro(finding, largura, comando)
    return vistas + (_em_linhas(torna_visivel(finding.why), largura)
                     if finding.why else [])


def _escreve_o_comando(ctx, canvas: Canvas, call: str, inteiro: bool) -> None:
    """The command, to copy. `inteiro`: the card has no room for it, and what
    does not fit in a line starts at column 0, for the terminal to fold it and
    still copy one line."""
    canvas.raw("    " + ctx.palette.grey(L("comando:", "command:",
                                           "commande :")))
    linhas = None if inteiro else parte_o_comando(
        call, canvas.width - 7, display_width)
    for linha in linhas or ():
        canvas.raw("      " + linha)
    if not linhas:
        canvas.raw(call)


def desenha(ctx, canvas: Canvas, report: Report,
                 titulo: bool = True) -> None:
    """The first finding, whole. Without `titulo`, the card is above: it has the
    title already, and what it shows whole is not said again."""
    #: `resolvido` and not `ok`: with the reference not compiling, `ok` is true
    #: (nothing blames the student) and the screen said «✔ correct 0/0 cases»
    #: to someone who had not even been evaluated. It is the exercise's finding
    #: that has to appear — and it does, in the loop below, with the fault in parentheses.
    if report.resolvido:
        canvas.raw("  " + ctx.palette.green(ctx.palette.bold(
            L("✔ correcto", "✔ correct", "✔ correct")))
                   + ctx.palette.grey(f"   {report.passed_cases}/"
                                      f"{report.total_cases} "
                                      + L("casos", "cases", "cas")))
        return

    comando = _e_comando(report.target)
    for finding in report.sorted_findings():
        nome = torna_visivel(finding.title)
        cartao = [] if titulo else primeiro_erro(finding, canvas.width - 3,
                                                  comando)
        call, finding = _separa(finding, canvas.width - 3)

        def dito(texto: str, no_cartao=" ".join(" ".join(cartao).split())
                 ) -> bool:
            return " ".join(texto.split()) in no_cartao

        if not titulo:
            pass
        elif finding.fault.blames_student:
            canvas.raw("  " + ctx.palette.red(ctx.palette.bold("✘ " + nome)))
        else:
            canvas.raw("  " + ctx.palette.amber(
                ctx.palette.bold("⚠ " + nome))
                + ctx.palette.grey(f"  [{culpa(finding.fault)}]"))
        #: Neutralized too: the shell's quote what the command wrote.
        if finding.why and not dito(torna_visivel(finding.why)):
            canvas.text(torna_visivel(finding.why), indent="    ")
        if finding.fix:
            for line in reflow(torna_visivel(finding.fix), canvas.width,
                               "    "):
                canvas.raw(line)
        cabe = canvas.width - 3 - _NOME_NO_CARTAO
        no_cartao = bool(cartao) and call and _no_cartao(_blocos(
            call, finding, cabe, comando)) is not None
        if call and comando and not (
                cartao and _comando_no_cartao(call, cabe)):
            _escreve_o_comando(ctx, canvas, call, bool(cartao))
        blocos = _blocos(call, finding, canvas.width - 7) \
            if call and not no_cartao else []
        if blocos and not comando:
            canvas.raw("    " + ctx.palette.grey(L("chamada:", "call:",
                                                   "appel :")))
            for line in blocos[0][1]:
                canvas.raw("      " + line)
        if "--- obtido:" in finding.evidence:
            #: The evidence carries a program's output: the escape sequences are
            #: neutralized before going to the terminal (see V3).
            expected, _, got = torna_visivel(
                finding.evidence).partition("--- obtido:")
            #: What comes before `esperado:` is how the case was run (arguments,
            #: input). It appeared inside the expected block, as if it were the program's output.
            contexto, marca, resto = expected.partition("esperado:")
            if marca:
                expected = resto
                if contexto.strip():
                    for line in reflow(contexto.strip(), canvas.width, "    "):
                        canvas.raw(ctx.palette.grey(line))
            um_so = [p.replace("esperado:", "").strip("\n") for p in
                     (expected, got)]
            if cartao and not any("\n" in p for p in um_so) and [
                    linha.split(maxsplit=1)[1:] for linha in cartao] == [
                    [p.strip()] for p in um_so]:
                break  # one line each, and the two are in the card, whole
            if no_cartao:
                break  # the card has the call and the two values, whole
            if blocos:
                expected, got = ("\n".join(b[1]) for b in blocos[1:])
            #: Of a call, all: it was already cut to what matters.
            limite = None if blocos else 5
            canvas.raw("    " + ctx.palette.grey(L("esperado:", "expected:",
                                                   "attendu :")))
            for line in expected.replace("esperado:", "").strip().splitlines()[:limite]:
                canvas.raw("      " + ctx.palette.green(line))
            canvas.raw("    " + ctx.palette.grey(L("obtido:", "got:",
                                                   "obtenu :")))
            shown = got.strip().splitlines()[:limite] or [L("(nada)", "(nothing)",
                                                       "(rien)")]
            for line in shown:
                canvas.raw("      " + ctx.palette.red(line))
        elif finding.fault.blames_student:
            linhas = _linhas_da_prova(finding, canvas.width - 6)
            if not all(map(dito, linhas)):
                for line in linhas:
                    canvas.raw("      " + ctx.palette.red(line))
        break  # one error at a time; more does not help learning
