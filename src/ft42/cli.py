"""ft42's command line.

After phase 1, this file only starts up and routes. Before it had 491 lines
with drawing, keyboard reading and screen logic mixed together; now the drawing
is in `ui/screen.py`, the keys in `ui/keys.py`, the navigation in `ui/nav.py`,
the screens in `ui/screens.py`, and the exercise in `ui/exercicio.py`.

The subcommands still exist for whoever already knows what they want, but none
is required: `ft42` alone opens the home screen, and `enter` starts working.
"""

from __future__ import annotations

import contextlib
import argparse
import os
import select
import sqlite3
import sys
import time
from pathlib import Path

from . import app, contexto, project_cli, rendu, respostas
from .core.idioma import L, plural
from .core import corretor, jail, ranks, runner
from .core.ferramentas import instalacao
from .core.trilhos import do_id
from .prova import em_curso
from .ui import biblioteca, exercicio, keys, screens, terminal
from .ui.screen import Canvas, Palette, reflow
from .ui.temas import do_trilho


# ---------------------------------------------------------------------------
#  Query commands, which do not enter the interactive loop
# ---------------------------------------------------------------------------


def cmd_doctor(ctx: app.Context) -> int:
    canvas = ctx.canvas()
    palette = ctx.palette
    canvas.label(L("ferramentas", "tools", "outils"))

    needed = {
        "bash": L("correr os exercícios de shell", "run the shell exercises"),
        "cc": L("compilar C", "compile C"),
        "make": L("projetos com Makefile", "projects with a Makefile"),
        "norminette": L("verificar a Norma", "check the Norm"),
        "valgrind": L("segunda opinião sobre fugas, à mão",
                      "a second opinion on leaks, by hand"),
        "git": L("cópia que respeita o .gitignore",
                 "a copy that respects .gitignore"),
        "bwrap": L("isolar a execução das respostas",
                   "isolate the running of answers"),
    }
    missing = []
    largura = max(len(t) for t in needed)
    for tool, why in needed.items():
        tem = runner.tool_available(tool)
        if not tem:
            missing.append(tool)
        marca = palette.green("✔") if tem else palette.red("✘")
        canvas.entry(f"{marca} {tool.ljust(largura)}", why)

    #: ASan is not a binary on the PATH: it is a compiler capability plus
    #: `libasan`. Without it `-fsanitize=address` fails to link and the memory
    #: phase silently did nothing — so it is probed.
    if runner.sanitizer_works():
        canvas.entry(f"{palette.green('✔')} {'sanitizer'.ljust(largura)}",
                     L("detectar fugas e acessos inválidos "
                       "(-fsanitize=address)",
                       "detect leaks and invalid accesses "
                       "(-fsanitize=address)"))
    else:
        missing.append("sanitizer")
        canvas.entry(f"{palette.red('✘')} {'sanitizer'.ljust(largura)}",
                     L("sem ele, os erros de memória não são procurados",
                       "without it, memory errors are not looked for",
                       "sans lui, les erreurs de mémoire ne sont pas "
                       "cherchées"))

    canvas.blank().label(L("segurança", "safety", "sécurité"))
    mark = palette.green("✔") if jail.available().is_real else palette.amber("⚠")
    canvas.entry(mark, jail.describe())

    canvas.blank().label(L("ambiente", "environment", "environnement"))
    canvas.entry("python    ", sys.version.split()[0])
    #: Derived from the tracks, so a new track enters here without touching
    #: this. The first version had the three names written by hand, and the
    #: Python one was left out of the summary without anyone noticing.
    partes = [f"{len(ctx.track(nome))} " + L("de", "of", "de")
              + f" {ctx.t(rotulo)}"
              for nome, rotulo, _ in contexto.TRACK_SPECS]
    canvas.entry(L("conteúdo  ", "content   ", "contenu   "),
                 " + ".join(partes))
    from .core.library import LANGS
    from .version import VERSION

    traduzidas = sum(
        1 for c in ctx.library.concepts for lang in LANGS
        if ctx.library.is_translated(c, lang)
    )
    canvas.entry(L("escada    ", "ladder    ", "échelle   "),
                 f"{len(ctx.curriculum.concepts)} "
                 + L("conceitos", "concepts", "concepts"))
    paginas = len(ctx.library.for_lang(ctx.lang))
    canvas.entry(L("biblioteca", "library   ", "bibliothèque"),
                 L(f"{paginas} páginas em {ctx.lang}, {traduzidas} nas três "
                   "línguas",
                   f"{paginas} pages in {ctx.lang}, {traduzidas} across the "
                   "three languages"))
    canvas.entry(L("versão    ", "version   ", "version   "), f"ft42 {VERSION}")
    canvas.entry(L("progresso ", "progress  ", "progrès   "),
                 str(ctx.progress.path))

    if missing:
        antes, comandos, depois = instalacao(missing)
        canvas.blank()
        canvas.text(
            L("Em falta: ", "Missing: ", "Manquant : ") + ", ".join(missing)
            + f". {antes}",
            indent="  ",
        )
        #: Never wrapped: a command is copied whole.
        for linha in comandos:
            canvas.raw("    " + linha)
        if depois:
            canvas.text(depois, indent="  ")
    canvas.blank()
    canvas.show(clear=False)
    return 1 if missing else 0


def cmd_list(ctx: app.Context) -> int:
    """A full listing, for whoever wants to see it all at once or pipe it."""
    canvas = ctx.canvas()
    titulo = None
    for exercise in ctx.exercises:
        dele = (f"{ctx.t(do_id(exercise.id).titulo)} — "
                f"{ctx.titulo_na_lista(exercise)}")
        if dele != titulo:
            titulo = dele
            canvas.blank().raw(" " + ctx.palette.grey(titulo))
        number = exercise.id.split("/")[1]
        #: `mark` already returns the padlock of a locked exercise. Adding
        #: another at the end showed it twice on the same line, and the one at
        #: the end was not even aligned in a column.
        notas = (ranks.marca(exercise.id, ctx.lang),
                 ranks.ressalva(exercise.id, ctx.lang))
        canvas.entry(f"{ctx.mark(exercise)} {number}", "  ".join(
            [exercise.title, *(ctx.palette.grey(n) for n in notas if n)]))
    canvas.blank()
    canvas.raw(f" {ctx.palette.grey(L('resolvidos', 'solved', 'résolus'))} "
               f"{ctx.palette.green(str(ctx.solved))}/{ctx.total}")
    if ctx.nota_dos_arquivados:
        canvas.raw(f" {ctx.palette.grey(ctx.nota_dos_arquivados)}")
    canvas.blank()
    canvas.show(clear=False)
    return 0


def cmd_next(ctx: app.Context) -> int:
    canvas = ctx.canvas()
    level = ctx.learner.level
    completed = ctx.learner.level_completed
    canvas.raw(" " + L("estás no nível", "you are at level",
                       "tu es au niveau")
               + f" {ctx.palette.bold(str(level.value))} — {level.label}")
    #: Level 0 is solid too, and it is falsy.
    solido = completed.label if completed is not None else L(
        "nenhum ainda", "none yet", "aucun encore")
    canvas.raw(" " + ctx.palette.grey(
        L("último nível sólido: ", "last solid level: ",
          "dernier niveau solide : ") + solido))
    canvas.blank().label(L("a seguir", "next", "ensuite"))
    steps = ctx.proximos()
    if not steps:
        canvas.raw(ctx.palette.grey("   " + L("nada pendente",
                                              "nothing pending",
                                              "rien en attente")))
    for item in steps:
        #: The whole id: `001 Where am I?` and `001 The first target` side by
        #: side did not say which track each was from.
        marca = ranks.marca(item.id, ctx.lang)
        if item.id == ctx.no_exame():
            marca = ctx.t("tecla.voltar_ao_exame")
        canvas.raw(f"   {ctx.palette.amber(item.id)}  {item.title}"
                   + (f"  {ctx.palette.grey(marca)}" if marca else ""))
    gaps = ctx.learner.gaps()
    if gaps:
        canvas.blank().label(L("lacunas atrás", "gaps behind",
                               "lacunes derrière"))
        for concept in gaps[:5]:
            canvas.raw(f"   {ctx.palette.grey('·')} {concept.name}")
    canvas.blank()
    canvas.show(clear=False)
    return 0


def cmd_declarar(ctx: app.Context, args) -> int:
    """Declare what you already know, and unlock what depends on it.

    The ladder exists so that a beginner sees **one** next step. For whoever
    already knows, it was a cage: the engine always knew how to declare
    concepts and there was no way to do it, nor anything that stored the
    declaration.

    This is not cheating: what is declared does not count as earned in the
    progress numbers, and a declared exercise can still be done.
    """
    palette = ctx.palette

    if args.esquecer and args.tudo:
        quantas = ctx.progress.forget_all()
        print(" " + L(
            f"{quantas} " + plural(quantas, "declaração apagada",
                                    "declarações apagadas", "pt"),
            f"{quantas} " + plural(quantas, "declaration",
                                    "declarations", "en") + " removed"))
        return 0

    alvos: list[str] = []
    if args.nivel is not None:
        from .core.curriculum import Level

        try:
            nivel = Level(args.nivel)
        except ValueError:
            print(palette.red(" " + L(
                f"o nível {args.nivel} não existe (0 a 5)",
                f"level {args.nivel} does not exist (0 to 5)")))
            return 1
        alvos = [c.id for c in ctx.curriculum.concepts.values()
                 if c.level <= nivel]

    procura = keys.LETRAS[keys.Act.SEARCH]
    for pedido in args.conceito:
        encontrado = _conceito_pedido(ctx, pedido, args.esquecer)
        if encontrado is None:
            print(palette.red(" " + L(
                f"não reconheço o conceito {pedido!r}",
                f"I do not recognise the concept {pedido!r}")))
            print(palette.grey("   " + L(
                f"`ft42 progress` lista a escada; `{procura}` procura pelo "
                "nome",
                f"`ft42 progress` lists the ladder; `{procura}` searches by "
                "name",
                f"`ft42 progress` liste l'échelle ; `{procura}` cherche par "
                "nom")))
            return 1
        alvos.append(encontrado)

    if not alvos:
        return mostrar_declaracoes(ctx)

    if args.esquecer:
        quantas = ctx.progress.forget(*alvos)
        print(" " + L(f"{quantas} de {len(alvos)} já não estão declarados",
                      f"{quantas} of {len(alvos)} are no longer declared"))
        return 0

    fecho = _com_pre_requisitos(ctx, alvos)

    antes = len([e for e in ctx.exercises if ctx.learner.can_do(e.id)])
    novos = ctx.progress.declare(*sorted(fecho))
    #: In the same language: without `lang`, the new context read the saved one
    #: and changed the program's mid-way — `--lang pt declarar` answered in English.
    depois_ctx = app.Context(ctx.progress.path, palette=palette,
                             lang=ctx.lang)
    try:
        depois = len([e for e in depois_ctx.exercises
                      if depois_ctx.learner.can_do(e.id)])
    finally:
        depois_ctx.close()

    _mostrar_declaracao(ctx, novos, antes, depois)
    return 0


def _com_pre_requisitos(ctx: app.Context, alvos: list[str]) -> set[str]:
    """The targets plus everything they require.

    It drags the prerequisites along: whoever says they know pointers knows
    variables, and forcing them to declare both is bureaucracy.
    """
    fecho = set(alvos)
    pilha = list(alvos)
    while pilha:
        atual = pilha.pop()
        conceito = ctx.curriculum.concepts.get(atual)
        if conceito is None:
            continue
        for anterior in conceito.requires:
            if anterior not in fecho:
                fecho.add(anterior)
                pilha.append(anterior)
    return fecho


def _mostrar_declaracao(ctx: app.Context, novos: int, antes: int,
                        depois: int) -> None:
    """Say how many concepts were declared and what it opened up."""
    palette = ctx.palette
    canvas = ctx.canvas()
    canvas.blank()
    canvas.raw("  " + palette.green(L(
        f"✔ {novos} " + plural(novos, "conceito declarado",
                                "conceitos declarados", "pt")
        + ", com os pré-requisitos",
        f"✔ {novos} " + plural(novos, "concept", "concepts", "en")
        + " declared, with their prerequisites")))
    canvas.blank()
    canvas.text(L(
        f"Exercícios ao teu alcance: **{antes}** → **{depois}**.",
        f"Exercises within your reach: **{antes}** → **{depois}**."),
        indent="  ",
    )
    canvas.blank()
    canvas.text(L(
        "Para desfazer: `ft42 declare --forget <conceito>`, ou "
        "`--forget --all`.",
        "To undo: `ft42 declare --forget <concept>`, or "
        "`--forget --all`.",
        "Pour annuler : `ft42 declare --forget <notion>`, ou "
        "`--forget --all`."),
        indent="  ",
    )
    canvas.blank()
    canvas.show(clear=False)


def mostrar_declaracoes(ctx: app.Context) -> int:
    """What is declared, when nothing is asked for."""
    declaradas = sorted(ctx.progress.declarations())
    canvas = ctx.canvas()
    if not declaradas:
        canvas.text(L(
            "Não declaraste nada. Se já sabes uma parte, diz-lho e o que dela "
            "depende destranca:",
            "You have declared nothing. If you already know a part, say so "
            "and what depends on it opens up:"),
            indent="  ",
        )
        canvas.blank()
        canvas.raw("  " + ctx.palette.bold(L("ft42 declare makefile",
                                             "ft42 declare makefile")))
        canvas.raw("  " + ctx.palette.bold(L("ft42 declare --level 2",
                                             "ft42 declare --level 2")))
        canvas.blank()
        canvas.text(L(
            "Isto não é batota: o que declaras não conta como conquistado nos "
            "números, e podes fazer os exercícios de qualquer forma.",
            "This is not cheating: what you declare does not count as earned "
            "in the numbers, and you can do the exercises anyway."),
            indent="  ",
        )
    else:
        canvas.label(L(
            f"{len(declaradas)} " + plural(len(declaradas),
                                            "conceito declarado",
                                            "conceitos declarados", "pt"),
            f"{len(declaradas)} " + plural(len(declaradas), "concept",
                                            "concepts", "en")
            + " declared"))
        for cid in declaradas:
            conceito = ctx.curriculum.concepts.get(cid)
            canvas.entry(cid, conceito.name if conceito
                         else L("(desconhecido)", "(unknown)", "(inconnu)"))
    canvas.blank()
    canvas.show(clear=False)
    return 0


def _conceito_pedido(ctx: app.Context, pedido: str, esquecer: bool):
    """The concept of `declare`; and to forget, also one that is saved as
    declared and ft42 no longer has.

    That one by its whole name: a guess would forget another concept, which has
    it in the middle of its own.
    """
    from .ui import search as _search

    alvo = _search.fold(pedido.strip())
    for cid in sorted(ctx.progress.declarations()) if esquecer else ():
        if cid not in ctx.curriculum.concepts and _search.fold(cid) == alvo:
            return cid
    return resolver_conceito_qualquer(ctx, pedido)


def resolver_conceito_qualquer(ctx: app.Context, pedido: str) -> str | None:
    """A ladder concept, with or without a library page.

    `ler` only resolves concepts **with a page**; here any one serves, because
    declaring what you know does not depend on there being written theory.
    """
    from .ui import search as _search

    alvo = pedido.strip()
    if alvo in ctx.curriculum.concepts:
        return alvo
    folded = _search.fold(alvo)
    ids = list(ctx.curriculum.concepts)
    passagens = (
        [c for c in ids if _search.fold(c) == folded],
        [c for c in ids
         if _search.fold(ctx.curriculum.concepts[c].name) == folded],
        [c for c in ids if folded in _search.fold(c)],
        [c for c in ids
         if folded in _search.fold(ctx.curriculum.concepts[c].name)],
    )
    if not any(passagens):
        passagens = ([c for c in ids if _search.na_escrita_de_hoje(
            alvo, _search.fold(f"{c} {ctx.curriculum.concepts[c].name}"))],)
    for achados in passagens:
        if len(achados) == 1:
            return achados[0]
    return None


def _abre(ctx: app.Context, clear: bool, *ecras) -> int:
    """Opens a screen where the menu would open it: with the menu behind, so
    that the keys that go back lead somewhere."""
    return app.run(ctx, screens.Home(), clear, ecras)


def cmd_exame(ctx: app.Context, rank: str, minutos: int | None,
              clear: bool = True) -> int:
    """`ft42 exam`: the timed exam, on the screen the menu opens.

    One exercise per level, against the clock. The answer is written in the
    person's own editor, in a file, and enter grades it: typing a whole C file
    at a terminal prompt was a maze.

    The ranks with no exam (`Context.com_exame`) open their screen, which says
    so and gives what there is to train.
    """
    #: `--rank 2` is rank 02: the ids have two digits, whoever types does not
    #: have to know that.
    rank = rendu._normaliza_rank(rank)
    do_rank = ranks.do(rank)
    if do_rank is None:
        numeros = [r.numero for r in ranks.RANKS]
        print(ctx.palette.red(" " + L(f"não há exercícios do rank {rank}",
                                      f"there are no rank {rank} exercises")))
        print(ctx.palette.grey("   " + L("disponíveis: ", "available: ",
                                         "disponibles : ") + ", ".join(numeros)))
        return 1

    if rank not in ctx.com_exame:
        #: One already running is not taken away from whoever is in it.
        prova = em_curso(ctx, ctx.pasta)
        if prova is None or prova.rank != rank:
            rendu._para_o_ecra(ctx, respostas.Sessao(ctx.pasta).deixa_o_exame())
            return _abre(ctx, clear, screens.Exames(), screens.EcraRank(rank))

    return rendu.abre_o_exame(ctx, rank, minutos, clear)


def resolver_conceito(
    ctx: app.Context, pedido: str
) -> tuple[str | None, list[str]]:
    """Which page the user meant to open.

    In four passes, from the most precise to the most tolerant. The tolerance is
    not an extra: `ft42 read ponteiros` has to open the `ponteiro` page, and this
    project's own README gave that example while the command failed.

    Returns `(concept, [])` when it is unambiguous, and `(None, candidates)`
    when there is more than one — so the options can be shown instead of just refusing.
    """
    from .ui import search as _search

    alvo = pedido.strip()
    if ctx.library.has(alvo):
        return alvo, []

    folded = _search.fold(alvo)
    conceitos = list(ctx.library.concepts)

    #: The names in the active language **and** in the original: in English the
    #: `ponteiro` concept is called "pointers", and `ler ponteiros` stopped
    #: matching the name and fell into `aritmetica-ponteiros`, which has it in the id.
    originais = {c.id: c.name for c in getattr(ctx, "_conceitos", [])}

    def nomes(c: str) -> list[str]:
        return [_search.fold(n) for n in
                {ctx.curriculum.concepts[c].name, originais.get(c, "")} if n]

    #: From the most precise to the most tolerant:
    #: 1. the exact id after normalizing;
    #: 2. the exact **name** -- it is what makes `ler ponteiros` open the
    #:    `ponteiro` concept, whose name is literally "ponteiros". Without this
    #:    pass, the request fell to the next and gave three candidates, because
    #:    "ponteiros" is also in "aritmética de ponteiros" and in "ponteiros
    #:    para ponteiros";
    #: 3. the id or the name **start** with the request -- it is what tells the
    #:    page *about* a subject from the ones that mention it. `ler ciclos`
    #:    opened "ciclos (while, for)" until the Python track brought a concept
    #:    called "Python: condições e ciclos": the request started giving two
    #:    candidates and the command stopped resolving. Whoever asks about a
    #:    subject wants the page that starts with it;
    #: 4. the request is in the id or in the name;
    #: 5. the id is in the request (catches other plurals);
    #: 6. the request in the spelling of before 1990: `excepções`;
    #: 7. a common prefix of at least four letters.
    passagens = (
        [c for c in conceitos if _search.fold(c) == folded],
        [c for c in conceitos if folded in nomes(c)],
        [c for c in conceitos
         if _search.fold(c).startswith(folded)
         or any(n.startswith(folded) for n in nomes(c))],
        [c for c in conceitos
         if folded in _search.fold(c) or any(folded in n for n in nomes(c))],
        [c for c in conceitos if _search.fold(c) in folded],
        [c for c in conceitos
         if _search.na_escrita_de_hoje(
             alvo, " ".join([_search.fold(c), *nomes(c)]))],
        [c for c in conceitos
         if len(folded) >= 4 and _search.fold(c)[:4] == folded[:4]],
    )
    for achados in passagens:
        if len(achados) == 1:
            return achados[0], []
        if achados:
            return None, sorted(achados)
    return None, []


def cmd_percurso(ctx: app.Context, projeto: str = "") -> int:
    """The Common Core by milestone, or a project's path.

    `ft42 path` shows the map; `ft42 path libft` shows what libft
    assumes you know, with the pages and the exercises that train it.
    """
    canvas = ctx.canvas()
    if not ctx.projetos:
        canvas.raw(" " + L("o índice dos projetos está vazio",
                           "the project index is empty")).blank().show(
                               clear=False)
        return 1

    if projeto:
        alvo = next((p for p in ctx.projetos
                     if projeto.lower() in (p.id, p.nome.lower(), p.pasta)), None)
        if alvo is None:
            canvas.raw(" " + L("não conheço o projeto", "I do not know the "
                               "project", "je ne connais pas le projet")
                       + f" {ctx.palette.bold(projeto)}")
            canvas.raw(" " + ctx.palette.grey(L(
                "`ft42 path` lista os que conheço",
                "`ft42 path` lists the ones I know",
                "`ft42 path` liste ceux que je connais")))
            canvas.blank().show(clear=False)
            return 1
        plano = ctx.caminho(alvo)
        canvas.raw(f" {ctx.palette.bold(alvo.etiqueta)}  "
                   + ctx.palette.grey(f"milestone {alvo.milestone:02d} · "
                                      + L("versão", "version") + f" "
                                      f"{alvo.versao}"
                                      + (" · " + L("produz", "produces")
                                         + f" {alvo.produz}"
                                         if alvo.produz else "")))
        if alvo.nota:
            canvas.raw(" " + ctx.palette.grey(alvo.nota_lida))
        canvas.blank().label(L("o que pressupõe que saibas",
                               "what it assumes you know",
                               "ce qu'il suppose que tu saches"))
        for etapa in plano.etapas:
            feitos = sum(1 for i in etapa.exercicios
                         if ctx.progress.stats(i).solved)
            detalhe = []
            if etapa.pagina:
                detalhe.append(L("página", "page", "page"))
            if etapa.exercicios:
                detalhe.append(f"{feitos}/{len(etapa.exercicios)}")
            antigos = sum(map(ranks.antigo, etapa.exercicios))
            if antigos:
                detalhe.append(ctx.t("rank.antigos", quantos=antigos))
            if not detalhe:
                detalhe.append(L("sem material ainda", "no material yet",
                                 "pas encore de matériel"))
            canvas.entry(L("nível", "level", "niveau") + f" {int(etapa.nivel)}",
                         f"{etapa.nome}  "
                         + ctx.palette.grey(" · ".join(detalhe)))
        seguinte = ctx.no_projeto(plano)
        canvas.blank()
        canvas.raw(f" {ctx.palette.grey(L('caminho', 'path', 'chemin'))} "
                   f"{ctx.palette.green(str(plano.resolvidos(ctx.progress)))}"
                   f"/{plano.total_exercicios}"
                   f"   {ctx.palette.grey(L('manual', 'manual'))} "
                   f"{plano.total_paginas}")
        if seguinte is not None:
            marca = ranks.marca(seguinte.id, ctx.lang)
            canvas.raw(" " + ctx.palette.grey(L("a seguir: ", "next: ",
                                                "ensuite : "))
                       + ctx.palette.amber(seguinte.id)
                       + (ctx.palette.grey("  " + marca) if marca else ""))
        canvas.blank().show(clear=False)
        return 0

    for milestone, projetos in ctx.milestones().items():
        canvas.blank().raw(" " + ctx.palette.grey(f"milestone {milestone:02d}"))
        for alvo in projetos:
            plano = ctx.caminho(alvo)
            feitos = plano.resolvidos(ctx.progress)
            total = plano.total_exercicios
            partes = [alvo.lingua or "—", f"v{alvo.versao}"]
            if total:
                partes.append(f"{feitos}/{total}")
            if alvo.contrato:
                partes.append(L("avaliável", "testable", "évaluable"))
            canvas.entry(f"  {alvo.id}", ctx.palette.grey(" · ".join(partes)))
    canvas.blank()
    canvas.raw(" " + ctx.palette.grey(L(
        "`ft42 path <projeto>` mostra o caminho de um deles",
        "`ft42 path <project>` shows the path to one of them",
        "`ft42 path <projet>` montre le chemin vers l'un d'eux")))
    canvas.blank()
    canvas.show(clear=False)
    return 0


def _pergunta_do_reset(ident: str, quantas: int) -> str:
    if not quantas:
        return L(f"Não há tentativas em {ident}, mas já viste uma pista ou a "
                 "solução. Apagar esse registo? Não dá para voltar atrás. "
                 "y apaga, enter deixa ficar:",
                 f"There are no attempts at {ident}, but you have seen a hint "
                 "or the solution. Erase that record? This cannot be undone. "
                 "y erases, enter keeps it:",
                 f"Aucune tentative pour {ident}, mais tu as déjà vu un indice "
                 "ou la solution. Effacer cette trace ? C'est irréversible. "
                 "y efface, entrée la garde :")
    if quantas == 1:
        return L(f"Apagar a tentativa de {ident}? Não dá para voltar atrás. "
                 "y apaga, enter deixa ficar:",
                 f"Erase the attempt at {ident}? This cannot be undone. "
                 "y erases, enter keeps it:",
                 f"Effacer la tentative de {ident} ? C'est irréversible. "
                 "y efface, entrée la garde :")
    return L(f"Apagar as {quantas} tentativas de {ident}? Não dá para voltar "
             "atrás. y apaga, enter deixa ficar:",
             f"Erase the {quantas} attempts at {ident}? This cannot be undone. "
             "y erases, enter keeps them:",
             f"Effacer les {quantas} tentatives de {ident} ? C'est "
             "irréversible. y efface, entrée les garde :")


SEM_NINGUEM = 1.0
"""Seconds a script has to send its answer, when nobody is at a terminal."""


def _resposta(ctx: app.Context, pergunta: str, ci: bool) -> str:
    """What is typed, or sent by a script. Empty when nothing comes: with
    `--ci`, or with no terminal, it does not wait for a person."""
    *antes, ultima = reflow(pergunta, ctx.canvas().width - 2, " ")
    for linha in antes:
        print(linha)
    if terminal.interativo() and not ci:
        return (terminal.le(f"{ultima} ") or "").strip()
    print(ultima, flush=True)
    try:
        if select.select([sys.stdin], [], [], SEM_NINGUEM)[0]:
            #: Not `readline`: it would wait for the end of half a line.
            dito = os.read(sys.stdin.fileno(), 1024).decode(errors="replace")
            return dito.partition("\n")[0].strip()
    except (OSError, ValueError, TypeError):
        pass  # the input is closed
    return ""


def cmd_reset(ctx: app.Context, token: str, ci: bool = False) -> int:
    numero = token.strip()
    ids = [i for i in ctx.by_id if i.endswith(f"/{int(numero):03d}")] \
        if numero.isdecimal() else []
    if len(ids) > 1:
        ctx.canvas().text(L(
            f"Há mais de um exercício {int(numero):03d}: {', '.join(ids)}. Não "
            f"apaguei nada. Escreve qual: ft42 reset {ids[1]}",
            f"There is more than one exercise {int(numero):03d}: "
            f"{', '.join(ids)}. I erased nothing. Say which: "
            f"ft42 reset {ids[1]}",
            f"Il y a plusieurs exercices {int(numero):03d} : {', '.join(ids)}. "
            f"Je n'ai rien effacé. Précise lequel : ft42 reset {ids[1]}"),
            indent=" ").show(clear=False)
        return 1
    exercise = ctx.resolve(ids[0] if ids else token)
    if exercise is None:
        print(ctx.palette.red(" " + L(f"não encontrei {token!r}",
                                      f"I did not find {token!r}")))
        return 1
    ident = exercise.id
    quantas = ctx.progress.stats(ident).attempts
    if not quantas and not ctx.progress.viu_ajuda(ident):
        print(" " + L(f"{ident} ainda não tem tentativas.",
                      f"{ident} has no attempts yet.",
                      f"{ident} n'a pas encore de tentatives."))
        return 0
    if _resposta(ctx, _pergunta_do_reset(ident, quantas),
                 ci).lower() != "y":
        print(" " + L("Não apaguei nada.", "I erased nothing.",
                      "Je n'ai rien effacé."))
        return 1
    ctx.progress.reset(ident)
    print(" " + L(f"histórico de {ident} apagado",
                  f"history of {ident} erased",
                  f"historique de {ident} effacé"))
    return 0


# ---------------------------------------------------------------------------
#  Launcher
# ---------------------------------------------------------------------------


class Parser(argparse.ArgumentParser):
    """`argparse` with errors that help.

    The original prints the whole usage and one line of technical English
    («invalid choice: 'projet' (choose from 'shell', 'percurso', …)»), and
    exits. This one says what it did not understand, proposes the closest one
    that exists, and reminds where the help is. The subcommands inherit it:
    `add_subparsers` creates them with the class of whoever asks for them.
    """

    #: The arguments being read. `main` may receive them from its caller (the
    #: tests), so one cannot look at `sys.argv`.
    argv: list[str] = []

    def error(self, message: str):  # noqa: D102
        import re

        from .core.idioma import t

        lang = _lingua_antes_de_ler(Parser.argv)
        palavra = ""
        opcoes: list[str] = []
        linha = message
        escolha = re.search(
            #  `.*?`: Python 3.15 puts «, maybe you meant …?» before the list.
            r"argument ([^:]+): invalid choice: '([^']*)'.*? \(choose from (.*)\)",
            message)
        if escolha:
            argumento, palavra = escolha.group(1), escolha.group(2)
            #  Quoted up to Python 3.11, unquoted from 3.12 on.
            opcoes = [o.strip(" '") for o in escolha.group(3).split(",")]
            if argumento != "command":
                #: `ft42 language xx` said «I do not know the command 'xx'» — the
                #: command exists, it is the value that does not.
                linha = t("erro.valor", lang, nome=palavra,
                          validos=", ".join(opcoes))
            else:
                linha = t("erro.comando", lang, nome=palavra)
                #: `ft42 --lnag en`: argparse skips the option it does not know
                #: and complains about `en`, which lands in the command's place.
                #: The mistake is the option, and it is the one spoken of.
                conhecidas = self._todas_as_opcoes()
                errada = next(
                    (a for a in Parser.argv
                     if a.startswith("-") and a.split("=")[0] not in conhecidas),
                    None)
                if errada is not None:
                    palavra = errada.split("=")[0]
                    opcoes = conhecidas
                    linha = t("erro.opcao", lang, nome=palavra)
        tipo = re.search(r"argument ([^:]+): invalid \w+ value: '([^']*)'",
                         message)
        if tipo:
            #: `ft42 declare --level x`: argparse's sentence came raw, in
            #: technical English, in any language.
            linha = t("erro.valor_opcao", lang, nome=tipo.group(2),
                      opcao=tipo.group(1))
        resto = re.search(r"unrecognized arguments: (.*)", message)
        if resto:
            palavra = resto.group(1).split()[0]
            opcoes = self._todas_as_opcoes()
            linha = (t("erro.opcao", lang, nome=palavra)
                     if palavra.startswith("-")
                     else t("erro.argumentos", lang, resto=resto.group(1)))
        #: argparse prefixes its own messages with an English «argument».
        linha = re.sub(r"^argument (-[^:]*): ", r"\1: ", linha)
        perto = _mais_perto(palavra, opcoes) if palavra else []
        print(f" ft42: {linha}", file=sys.stderr)
        if perto:
            print("   " + t("erro.talvez", lang, sugestao=perto[0]),
                  file=sys.stderr)
        print("   " + t("erro.ajuda", lang), file=sys.stderr)
        raise SystemExit(2)


    def _todas_as_opcoes(self) -> list[str]:
        """This parser's options and those of the subcommand that was typed.

        An unknown option of a subcommand arrives here, at the top one, which
        only knows the globals: `ft42 project --verbse` proposed `--versao`.
        """
        opcoes = list(self._option_string_actions)
        sub = self._subparsers._group_actions[0].choices \
            if self._subparsers else {}
        usados = [a for a in Parser.argv if a in sub]
        for nome in usados[:1]:
            opcoes = list(sub[nome]._option_string_actions) + opcoes
        return opcoes


def _mais_perto(palavra: str, opcoes: list[str]) -> list[str]:
    """The most similar option; in a tie, the one that comes first.

    `difflib.get_close_matches` breaks ties by text: `--minuts` gave `--minutos`
    in English, because «o» comes after «e». The lists already come with the
    active language's name first, so the first one is kept.
    """
    import difflib

    melhor, nota = None, 0.5
    for opcao in opcoes:
        r = difflib.SequenceMatcher(None, palavra, opcao).ratio()
        if r > nota or (melhor is None and r >= nota):
            melhor, nota = opcao, r
    return [melhor] if melhor else []


def _lingua_antes_de_ler(argv: list[str]) -> str:
    """The language for the argument errors, which come before there is a context."""
    if "--lang" in argv:
        i = argv.index("--lang")
        if i + 1 < len(argv) and argv[i + 1] in contexto.LANGS:
            return argv[i + 1]
    return contexto.saved_lang()


#: The user-facing command and flag names are English only. The help text and
#: the library stay multilingual (pt/en/fr) through `L()` and `--lang`; a few
#: internal `dest=` attributes keep their original Portuguese spelling, since
#: they are code, not names the user types.
def build_parser() -> argparse.ArgumentParser:
    parser = Parser(
        prog="ft42",
        description=L("Prática e testes para o percurso da 42. "
                      "Sem argumentos, abre o menu.",
                      "Practice and testing for the 42 curriculum. "
                      "With no arguments, opens the menu."),
        epilog=L("Usar bem o ft42: ", "Using ft42 well: ",
                 "Bien utiliser ft42 : ")
        + "https://github.com/cabral-bento/ft42/blob/main/USAGE.md",
    )
    parser.add_argument("--db", type=Path, default=None,
                        help=L("ficheiro de progresso alternativo", "an alternative progress file"))
    parser.add_argument("--no-color", action="store_true",
                        help=L("desligar as cores", "turn colours off"))
    parser.add_argument("--no-clear", action="store_true",
                        help=L("não limpar o ecrã entre desenhos", "do not clear the screen between drawings"))
    parser.add_argument("--width", type=int, default=None,
                        help=L("forçar a largura, para testar o desenho", "force the width, to test the drawing"))
    parser.add_argument("--lang", choices=("pt", "en", "fr"), default=None,
                        help=L("língua da biblioteca nesta execução", "the language for this run"))
    parser.add_argument("--version", dest="versao", action="store_true",
                        help=L("mostrar a versão e o que mudou", "show the version and what changed"))
    parser.add_argument("--ci", action="store_true",
                        help=L("modo não interativo: avalia, imprime e sai", "non-interactive mode: evaluate, print and exit"))
    parser.add_argument("--debug", action="store_true",
                        help=L("mostrar o erro completo quando algo corre mal", "show the full error when something goes wrong"))

    subparsers = parser.add_subparsers(dest="command")
    shell_parser = subparsers.add_parser(
        "shell", help=L("abrir um exercício de shell (número, id ou título)", "open a shell exercise (number, id or title)"))
    shell_parser.add_argument("exercise", nargs="?")
    path_parser = subparsers.add_parser(
        "path", help=L("o Common Core por milestone, ou um projeto", "the Common Core by milestone, or one project"))
    path_parser.add_argument("projeto", nargs="?", default="", metavar="PROJECT",
                             help=L("id, nome ou pasta (ex. libft, py00)", "id, name or folder (e.g. libft, py00)"))
    subparsers.add_parser("list", help=L("listar todos os exercícios", "list every exercise"))
    subparsers.add_parser("next", help=L("o nível e o que fazer a seguir", "your level and what to do next"))
    prog = subparsers.add_parser("progress", help=L("progresso detalhado", "detailed progress"))
    prog_accao = prog.add_mutually_exclusive_group()
    prog_accao.add_argument(
        "--export", type=Path, metavar="FILE",
        help=L("grava o progresso num JSON, para o levar para outra máquina",
               "save your progress to a JSON file, to take to another machine",
               "enregistre la progression dans un JSON, pour une autre "
               "machine"))
    prog_accao.add_argument(
        "--import", dest="importar", type=Path, metavar="FILE",
        help=L("junta um progresso exportado a este (não duplica)",
               "merge an exported progress into this one (no duplicates)",
               "fusionne une progression exportée (sans doublons)"))
    subparsers.add_parser(
        "doctor",
        help=L("ferramentas, segurança e conteúdo (com --ci valida os packs)", "tools, safety and content (with --ci, validates the packs)"))
    lib_parser = subparsers.add_parser(
        "read", help=L("abrir uma página da biblioteca (conceito ou parte do nome)", "open a library page (concept or part of its name)"))
    lib_parser.add_argument("concept", nargs="?")
    lang_parser = subparsers.add_parser(
        "language", help=L("escolher a língua da biblioteca", "choose the language"))
    lang_parser.add_argument("lang", choices=("pt", "en", "fr"))
    decl = subparsers.add_parser(
        "declare",
        help=L("dizer que já sabes um conceito, e destrancar o que dele depende", "say you already know a concept, and open what depends on it"))
    decl.add_argument("conceito", nargs="*", metavar="CONCEPT",
                      help=L("ids ou nomes de conceitos (ver `ft42 progress`)", "concept ids or names (see `ft42 progress`)"))
    decl.add_argument("--level", dest="nivel", type=int, metavar="N",
                      help=L("declara tudo até ao nível N (0 a 5)", "declare everything up to level N (0 to 5)"))
    decl.add_argument("--forget", dest="esquecer", action="store_true",
                      help=L("retira a declaração em vez de a fazer", "remove the declaration instead of making it"))
    decl.add_argument("--all", dest="tudo", action="store_true",
                      help=L("com --forget, apaga todas as declarações", "with --forget, remove every declaration"))

    exam_parser = subparsers.add_parser(
        "exam", help=L("sessão de exame cronometrada, como a real", "a timed exam session, like the real one"))
    exam_parser.add_argument("--minutes", dest="minutos", type=rendu.duracao,
                             default=None,
                             help=L("duração da sessão (por omissão 180)", "session length (180 by default)"))
    exam_parser.add_argument("--rank", default="02",
                             help=L("de que rank (por omissão 02); um rank ainda sem exame abre o ecrã dele", "which rank (02 by default); a rank with no exam yet opens its screen", "quel rank (02 par défaut) ; un rank encore sans examen ouvre son écran"))
    project_cli.add_parser(subparsers)
    rendu.add_parser(subparsers)
    reset_parser = subparsers.add_parser(
        "reset", help=L("apagar o histórico de um exercício", "erase the history of an exercise"))
    reset_parser.add_argument("exercise")
    return parser


def cmd_progress_ficheiro(ctx: app.Context, args) -> int:
    """`ft42 progress --export` and `--import`: progress between machines."""
    import json

    if args.export:
        dados = ctx.progress.export()
        try:
            args.export.write_text(json.dumps(dados, indent=1) + "\n")
        except OSError as exc:
            print(" " + ctx.palette.red(L(
                f"não consegui escrever {args.export}: {exc.strerror}",
                f"could not write {args.export}: {exc.strerror}",
                f"impossible d'écrire {args.export} : {exc.strerror}")),
                file=sys.stderr)
            return 1
        tentativas = len(dados['attempts'])
        print(" " + L(
            f"{tentativas} " + plural(tentativas, "tentativa gravada",
                                       "tentativas gravadas", "pt")
            + f" em {args.export}",
            f"{tentativas} " + plural(tentativas, "attempt", "attempts",
                                       "en")
            + f" saved to {args.export}",
            f"{tentativas} " + plural(tentativas,
                                       "tentative enregistrée",
                                       "tentatives enregistrées", "fr")
            + f" dans {args.export}"))
        return 0
    try:
        dados = json.loads(args.importar.read_text())
        novas = ctx.progress.import_(dados)
    except (OSError, ValueError) as exc:
        print(" " + ctx.palette.red(L(
            f"não consegui importar {args.importar}: {exc}",
            f"could not import {args.importar}: {exc}",
            f"impossible d'importer {args.importar} : {exc}")),
            file=sys.stderr)
        return 1
    print(" " + L(
        f"{novas} " + plural(novas, "tentativa nova importada",
                              "tentativas novas importadas", "pt"),
        f"{novas} new " + plural(novas, "attempt", "attempts", "en")
        + " imported",
        f"{novas} " + plural(novas, "nouvelle tentative importée",
                              "nouvelles tentatives importées", "fr")))
    return 0


def cmd_versao(args, palette: Palette) -> int:
    """Without a `Context`: this loads no exercise, and opens no progress."""
    from .core import idioma
    from .ui import tema as aspeto
    from .version import CHANGELOG, CHANGELOG_EN, VERSION

    idioma.define(args.lang or contexto.saved_lang())
    canvas = Canvas(palette, args.width, tema=aspeto.carrega(
        aspeto.tema_guardado(), aspeto.guardado("logo")))
    canvas.title(f"ft42 {VERSION}")
    canvas.blank().label(L("o que mudou", "what changed", "ce qui a changé"))
    for versao, texto in CHANGELOG:
        canvas.entry(versao, L(texto, CHANGELOG_EN.get(versao, texto)))
    canvas.blank()
    canvas.show(clear=False)
    return 0


def cmd_conteudo(ctx: app.Context) -> int:
    """Validates all the packs at once. It is what a machine runs before trusting
    a new version of the content."""
    from .core import varios
    from .core.project import load_subjects
    from .core.trilhos import TRILHOS, do_id

    canvas = ctx.canvas()
    canvas.label(L("validação do conteúdo", "content validation",
                   "validation du contenu"))
    problemas = 0

    for trilho in TRILHOS:
        nome = trilho.nome
        #: The archived ones too: whoever is at one can still hand it in.
        pack = [e for e in ctx.by_id.values() if do_id(e.id) is trilho]
        falhas = []
        for exercise in pack:
            report = corretor.corrige(trilho.corrige(exercise),
                                      varios.referencia(exercise), exercise.id)
            #: `resolvido` and not `ok`: a reference that does not compile does
            #: not blame the student, and `ok` let it through — broken_gnl and
            #: tsp were like that without this validation noticing anything.
            if not report.resolvido:
                falhas.append(exercise.id)
        problemas += len(falhas)
        marca = ctx.palette.green("✔") if not falhas else ctx.palette.red("✘")
        canvas.raw(f"  {marca} {nome:<8} {len(pack) - len(falhas)}/{len(pack)}"
                   + L(" referências passam", " references pass",
                       " références passent"))
        for bad in falhas[:5]:
            canvas.raw(ctx.palette.red(f"      {bad}"))
        #: Each track takes minutes: it is shown when it finishes, instead of
        #: everything staying quiet until the end.
        canvas.show(clear=False)
        canvas.lines.clear()

    puxados = set()
    for exercise in ctx.by_id.values():
        puxados |= set(exercise.teaches) | set(exercise.requires)
    falta = ctx.library.missing(sorted(puxados), ctx.lang)
    marca = ctx.palette.green("✔") if not falta else ctx.palette.amber("⚠")
    canvas.raw(f"  {marca} {L('biblioteca', 'library'):<8} "
               f"{len(puxados) - len(falta)}/{len(puxados)} "
               + L(f"conceitos puxados têm página em {ctx.lang}",
                   f"concepts in use have a page in {ctx.lang}"))
    for bad in falta[:5]:
        canvas.raw(ctx.palette.amber(f"      {bad}"))

    paridade = ctx.library.parity_problems()
    if paridade:
        problemas += len(paridade)
        canvas.raw(f"  {ctx.palette.red('✘')} "
                   + L("paridade entre traduções", "parity between "
                       "translations"))
        for bad in paridade[:5]:
            canvas.raw(ctx.palette.red(f"      {bad}"))

    try:
        subjects = load_subjects()
        canvas.raw(f"  {ctx.palette.green('✔')} "
                   f"{L('projetos', 'projects'):<8} "
                   f"{len(subjects)} " + L(
                       plural(len(subjects), "contrato", "contratos", "pt") + ": ",
                       plural(len(subjects), "contract", "contracts", "en") + ": ")
                   + ", ".join(sorted(subjects)))
    except Exception as exc:  # noqa: BLE001
        problemas += 1
        canvas.raw(f"  {ctx.palette.red('✘')} "
                   + L("contratos: ", "contracts: ") + f"{exc}")

    canvas.blank().rule()
    if problemas:
        canvas.raw(" " + ctx.palette.red(ctx.palette.bold(L(
            f"{problemas} " + plural(problemas, "problema",
                                      "problemas", "pt") + " no conteúdo",
            f"{problemas} " + plural(problemas, "problem", "problems",
                                      "en") + " in the content"))))
    else:
        canvas.raw(" " + ctx.palette.green(ctx.palette.bold(L(
            "o conteúdo está consistente", "the content is consistent",
            "le contenu est cohérent"))))
    canvas.blank()
    canvas.show(clear=False)
    return 1 if problemas else 0


from .core.progress import (  # noqa: E402
    DEFAULT_DB, ProgressoIndisponivel, estragada, explica_estragada)


@contextlib.contextmanager
def fecha_com_ordem():
    """The terminal closed, or somebody asked ft42 to end: it goes out by the
    same way as with Ctrl-C, stopping the answer and deleting what it made.

    If that takes too long, the alarm ends it, and the answer goes with it all
    the same (`core/guarda.py`). What was ignored (`nohup`) stays ignored.
    """
    import signal
    import threading

    if threading.current_thread() is not threading.main_thread():
        yield       # only the main one may say what a signal does
        return
    pedem = [getattr(signal, nome) for nome in ("SIGHUP", "SIGTERM")
             if hasattr(signal, nome)]

    def sai(sinal: int, _onde) -> None:
        for outro in pedem:
            signal.signal(outro, signal.SIG_IGN)
        if hasattr(signal, "alarm"):
            signal.signal(signal.SIGALRM, signal.SIG_DFL)
            signal.alarm(3)
        raise SystemExit(128 + sinal)

    nossos = [s for s in pedem if signal.getsignal(s) == signal.SIG_DFL]
    for sinal in nossos:
        signal.signal(sinal, sai)
    try:
        yield
    finally:
        for sinal in nossos:
            if signal.getsignal(sinal) is sai:
                signal.signal(sinal, signal.SIG_DFL)


def main(argv: list[str] | None = None) -> int:
    """Reads the arguments and runs, without letting a traceback out.

    Three endings that are not the normal one, and none should look like a
    broken program. Ctrl-C: exits silently, like any terminal tool. Output
    closed midway (`ft42 list | head`): silently too. An unexpected error: one
    line saying what, and how to see the rest.
    """
    from .core import idioma

    Parser.argv = list(sys.argv[1:] if argv is None else argv)
    #: argparse's help and the argument errors already come out in the right language.
    idioma.define(_lingua_antes_de_ler(Parser.argv))
    args = build_parser().parse_args(argv)
    #: An answer handed in before the exam's time is over counts, and loading
    #: the exercises may take what was left.
    args.chegou = time.time()
    try:
        with fecha_com_ordem():
            return _main(args)
    except KeyboardInterrupt:
        print(file=sys.stderr)
        return 130
    except ProgressoIndisponivel as exc:
        print(f" ft42: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        #: A non-writable folder, a full disk, a file that vanished: it is not
        #: a bug in ft42, it is the system saying no. What and where is said.
        if args.debug:
            raise
        from .core.idioma import L

        if not getattr(exc, "filename", None):
            return _erro_interno(args, exc)

        print(" ft42: " + L(f"não consegui usar {exc.filename}: "
                            f"{exc.strerror or exc}",
                            f"could not use {exc.filename}: "
                            f"{exc.strerror or exc}"), file=sys.stderr)
        return 1
    except BrokenPipeError:
        #  The reader closed: there is no one to tell anything. Redirecting
        #  stdout to /dev/null avoids Python's second error on closing.
        import os

        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except OSError:
            pass
        return 141
    except Exception as exc:  # noqa: BLE001
        if args.debug:
            raise
        if isinstance(exc, sqlite3.DatabaseError) and estragada(exc):
            print(" ft42: " + explica_estragada(args.db or DEFAULT_DB, exc),
                  file=sys.stderr)
            return 1
        return _erro_interno(args, exc)


def _erro_interno(args, exc: BaseException) -> int:
    from .core.idioma import t

    lang = args.lang or contexto.saved_lang()
    print(" ft42: " + t("erro.interno", lang,
                        erro=f"{type(exc).__name__}: {exc}"),
          file=sys.stderr)
    print("   " + t("erro.debug", lang), file=sys.stderr)
    return 1


def _main(args) -> int:
    palette = Palette(enabled=False) if args.no_color else None
    if args.versao:
        return cmd_versao(args, palette or Palette())

    with app.Context(args.db, palette=palette, width=args.width,
                     lang=args.lang) as ctx:
        clear = not args.no_clear

        if args.command == "doctor":
            if args.ci:
                return cmd_conteudo(ctx)
            return cmd_doctor(ctx)
        if args.command == "path":
            return cmd_percurso(ctx, args.projeto)
        if args.command == "list":
            return cmd_list(ctx)
        if args.command == "next":
            return cmd_next(ctx)
        if args.command == "reset":
            return cmd_reset(ctx, args.exercise, args.ci)

        if args.command == "declare":
            return cmd_declarar(ctx, args)

        if args.command == "exam":
            return cmd_exame(ctx, args.rank, args.minutos, clear)

        if args.command == "drill":
            return rendu.cmd_rendu(ctx, args)
        if args.command == "project":
            return project_cli.cmd_project(ctx, args)

        if args.command == "language":
            contexto.save_lang(args.lang)
            from .core import idioma
            from .core.library import LANG_NAMES
            idioma.define(args.lang)
            print(" " + L("língua", "language", "langue")
                  + f": {LANG_NAMES[args.lang]}")
            return 0

        if args.command == "read":
            if args.concept:
                alvo, varias = resolver_conceito(ctx, args.concept)
                if alvo is None:
                    if varias:
                        print(ctx.palette.amber(
                            f" {args.concept.strip()!r} "
                            + L("dá para várias páginas:",
                                "matches several pages:",
                                "correspond à plusieurs pages :")))
                        for c in varias:
                            print(ctx.palette.grey(
                                f"   ft42 read {c}"
                                f"   ({ctx.curriculum.concepts[c].name})"))
                    else:
                        print(ctx.palette.red(" " + L(
                            "não encontrei uma página para",
                            "I did not find a page for",
                            "je n'ai pas trouvé de page pour")
                            + f" {args.concept.strip()!r}"))
                        print(ctx.palette.grey("   " + L(
                            "`ft42 read` sem argumentos abre o índice",
                            "`ft42 read` with no arguments opens the index",
                            "`ft42 read` sans argument ouvre l'index")))
                    return 1
                return _abre(ctx, clear, biblioteca.LibraryIndex(),
                             biblioteca.LibraryPage(alvo))
            return _abre(ctx, clear, biblioteca.LibraryIndex())

        if args.command == "progress":
            if args.export or args.importar:
                return cmd_progress_ficheiro(ctx, args)
            return _abre(ctx, clear, screens.ProgressScreen())

        if args.command == "shell":
            if args.exercise:
                exercise = ctx.resolve(args.exercise)
                if exercise is None:
                    print(ctx.palette.red(" " + L(
                        f"não encontrei {args.exercise!r}",
                        f"I did not find {args.exercise!r}")))
                    return 1
                #: No detour around a wall: `ft42 shell make/030` opens the
                #: exercise, and the warning goes inside it.
                return _abre(ctx, clear, exercicio.abre(ctx, exercise))
            #: With no argument, the shell track — not the menu, which is what
            #: the home screen already is.
            return _abre(ctx, clear, do_trilho(ctx, "shell", "Shell"))

        #: The first thing the tool asks a newcomer is the language. The choice
        #: was in a command (`ft42 language fr`) and, later, in a key inside the
        #: library: whoever opens it for the first time knows neither of the two
        #: and reads everything in the language someone decided for them.
        #:
        #: Once only. Whoever has already chosen lands straight in the menu, and
        #: whoever passes `--lang` has already said what they wanted.
        if args.lang is None and not contexto.lang_chosen():
            return app.run(ctx, screens.Language(primeira=True), clear=clear)
        return app.run(ctx, screens.Home(), clear=clear)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
