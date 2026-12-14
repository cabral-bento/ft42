"""Linha de comandos do ft42.

Depois da fase 1, este ficheiro só arranca e encaminha. Antes tinha 491 linhas
com desenho, leitura de teclado e lógica de ecrã misturados; agora o desenho
está em `ui/screen.py`, as teclas em `ui/keys.py`, a navegação em `ui/nav.py` e
os ecrãs em `ui/screens.py`.

Os subcomandos continuam a existir para quem já sabe o que quer, mas nenhum é
necessário: `ft42` sozinho abre o início, e `enter` começa a trabalhar.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import app, project_cli, rendu
from .core.idioma import L
from .core import jail, runner
from .ui import screens
from .ui.screen import Palette, reflow


# ---------------------------------------------------------------------------
#  Comandos de consulta, que não entram no laço interativo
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

    #: O ASan não é um binário no PATH: é uma capacidade do compilador mais a
    #: `libasan`. Sem ela o `-fsanitize=address` falha a ligar e a fase de
    #: memória ficava silenciosamente sem fazer nada — por isso sonda-se.
    if runner.sanitizer_works():
        canvas.entry(f"{palette.green('✔')} {'sanitizer'.ljust(largura)}",
                     L("detectar fugas e acessos inválidos "
                       "(-fsanitize=address)",
                       "detect leaks and invalid accesses "
                       "(-fsanitize=address)"))
    else:
        missing.append("libasan")
        canvas.entry(f"{palette.red('✘')} {'sanitizer'.ljust(largura)}",
                     L("sem a libasan, a fase de memória não corre: "
                       "`sudo apt install libasan8`",
                       "without libasan, the memory phase does not run: "
                       "`sudo apt install libasan8`"))

    canvas.blank().label(L("segurança", "safety", "sécurité"))
    mark = palette.green("✔") if jail.available().is_real else palette.amber("⚠")
    canvas.entry(mark, jail.describe())

    canvas.blank().label(L("ambiente", "environment", "environnement"))
    canvas.entry("python    ", sys.version.split()[0])
    #: Derivado dos trilhos, para um trilho novo entrar aqui sem se mexer nisto.
    #: A primeira versão tinha os três nomes escritos à mão, e o de Python ficou
    #: de fora do sumário sem ninguém notar.
    partes = [f"{len(ctx.track(nome))} " + L("de", "of", "de")
              + f" {ctx.t(rotulo)}"
              for nome, rotulo, _ in app.TRACK_SPECS]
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
        canvas.blank()
        canvas.text(
            L("Em falta: ", "Missing: ", "Manquant : ") + ", ".join(missing)
            + L(". Em Debian ou Ubuntu: ", ". On Debian or Ubuntu: ",
                ". Sous Debian ou Ubuntu : ") + "`sudo apt install "
            + " ".join("bubblewrap" if m == "bwrap" else m for m in missing) + "`.",
            indent="  ",
        )
    canvas.blank()
    canvas.show(clear=False)
    return 1 if missing else 0


def cmd_list(ctx: app.Context) -> int:
    """Listagem completa, para quem quer ver tudo de uma vez ou canalizar."""
    canvas = ctx.canvas()
    level = None
    for exercise in ctx.exercises:
        if exercise.level != level:
            level = exercise.level
            canvas.blank().raw(" " + ctx.palette.grey(
                L("nível", "level", "niveau") + f" {level.value} — "
                f"{level.label}"))
        number = exercise.id.split("/")[1]
        #: O `mark` já devolve o cadeado de um exercício trancado. Acrescentar
        #: outro no fim mostrava-o duas vezes na mesma linha, e o do fim nem
        #: ficava alinhado numa coluna.
        canvas.entry(f"{ctx.mark(exercise)} {number}", exercise.title, gap=2)
    canvas.blank()
    canvas.raw(f" {ctx.palette.grey(L('resolvidos', 'solved', 'résolus'))} "
               f"{ctx.palette.green(str(ctx.solved))}/{ctx.total}")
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
    solido = completed.label if completed else L("nenhum ainda", "none yet",
                                                 "aucun encore")
    canvas.raw(" " + ctx.palette.grey(
        L("último nível sólido: ", "last solid level: ",
          "dernier niveau solide : ") + solido))
    canvas.blank().label(L("a seguir", "next", "ensuite"))
    steps = ctx.learner.next_steps(limit=5, kind="exercise")
    if not steps:
        canvas.raw(ctx.palette.grey("   " + L("nada pendente",
                                              "nothing pending",
                                              "rien en attente")))
    for item in steps:
        #: O id inteiro: `001 Where am I?` e `001 The first target` lado a lado
        #: não diziam de que trilho era cada um.
        canvas.raw(f"   {ctx.palette.amber(item.id)}  {item.title}")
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
    """Declarar o que já se sabe, e destrancar o que disso depende.

    A escada existe para quem começa ver **um** passo seguinte. Para quem já
    sabe, era uma jaula: o motor sempre soube declarar conceitos e não havia
    forma de o fazer, nem nada que guardasse a declaração.

    Isto não é uma batota: o que se declara não conta como conquistado nos
    números do progresso, e um exercício declarado continua a poder ser feito.
    """
    palette = ctx.palette

    if args.esquecer and args.tudo:
        quantas = ctx.progress.forget_all()
        print(" " + L(f"{quantas} declaração(ões) apagada(s)",
                      f"{quantas} declaration(s) removed"))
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

    for pedido in args.conceito:
        encontrado = resolver_conceito_qualquer(ctx, pedido)
        if encontrado is None:
            print(palette.red(" " + L(
                f"não reconheço o conceito {pedido!r}",
                f"I do not recognise the concept {pedido!r}")))
            print(palette.grey("   " + L(
                "`ft42 progress` lista a escada; `/` procura pelo nome",
                "`ft42 progress` lists the ladder; `/` searches by name")))
            return 1
        alvos.append(encontrado)

    if not alvos:
        return mostrar_declaracoes(ctx)

    if args.esquecer:
        quantas = ctx.progress.forget(*alvos)
        print(" " + L(f"{quantas} de {len(alvos)} já não estão declarados",
                      f"{quantas} of {len(alvos)} are no longer declared"))
        return 0

    #: Arrasta os pré-requisitos: quem diz saber ponteiros sabe variáveis, e
    #: obrigá-lo a declarar as duas coisas é burocracia.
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

    antes = len([e for e in ctx.exercises if ctx.learner.can_do(e.id)])
    novos = ctx.progress.declare(*sorted(fecho))
    #: Na mesma língua: sem `lang`, o contexto novo lia a guardada e mudava
    #: a do programa a meio — `--lang pt declarar` respondia em inglês.
    depois_ctx = app.Context(ctx.progress.path, palette=palette,
                             lang=ctx.lang)
    try:
        depois = len([e for e in depois_ctx.exercises
                      if depois_ctx.learner.can_do(e.id)])
    finally:
        depois_ctx.close()

    canvas = ctx.canvas()
    canvas.blank()
    canvas.raw("  " + palette.green(L(
        f"✔ {novos} conceito(s) declarado(s), com os pré-requisitos",
        f"✔ {novos} concept(s) declared, with their prerequisites")))
    canvas.blank()
    canvas.text(L(
        f"Exercícios ao teu alcance: **{antes}** → **{depois}**.",
        f"Exercises within your reach: **{antes}** → **{depois}**."),
        indent="  ",
    )
    canvas.blank()
    canvas.text(L(
        "Para desfazer: `ft42 declarar --esquecer <conceito>`, ou "
        "`--esquecer --tudo`.",
        "To undo: `ft42 declare --forget <concept>`, or "
        "`--forget --all`.",
        "Pour annuler : `ft42 declare --forget <notion>`, ou "
        "`--forget --all`."),
        indent="  ",
    )
    canvas.blank()
    canvas.show(clear=False)
    return 0


def mostrar_declaracoes(ctx: app.Context) -> int:
    """O que está declarado, quando não se pede nada."""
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
        canvas.raw("  " + ctx.palette.bold(L("ft42 declarar makefile",
                                             "ft42 declare makefile")))
        canvas.raw("  " + ctx.palette.bold(L("ft42 declarar --nivel 2",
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
        canvas.label(L(f"{len(declaradas)} conceito(s) declarado(s)",
                       f"{len(declaradas)} concept(s) declared"))
        for cid in declaradas:
            conceito = ctx.curriculum.concepts.get(cid)
            canvas.entry(cid, conceito.name if conceito
                         else L("(desconhecido)", "(unknown)", "(inconnu)"))
    canvas.blank()
    canvas.show(clear=False)
    return 0


def resolver_conceito_qualquer(ctx: app.Context, pedido: str) -> str | None:
    """Um conceito da escada, com ou sem página de biblioteca.

    O `ler` só resolve conceitos **com página**; aqui qualquer um serve, porque
    declarar o que se sabe não depende de haver teoria escrita.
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
    for achados in passagens:
        if len(achados) == 1:
            return achados[0]
    return None


def cmd_exame(ctx: app.Context, rank: str, minutos: int, clear: bool) -> int:
    """Sessão de exame cronometrada.

    O exame real é cronometrado, e praticar sem relógio treina a parte errada:
    saber resolver um exercício em vinte minutos é diferente de saber resolvê-lo.
    """
    #: `--rank 2` é o rank 02: os ids têm dois dígitos, quem escreve não tem de
    #: saber isso.
    rank = rank.strip()
    if rank.isdigit():
        rank = f"{int(rank):02d}"
    pool = [e for e in ctx.exame if e.id.startswith(f"exame/{rank}")]
    if not pool:
        ranks = sorted({e.id.split("/")[1][:2] for e in ctx.exame})
        print(ctx.palette.red(" " + L(f"não há exercícios do rank {rank}",
                                      f"there are no rank {rank} exercises")))
        print(ctx.palette.grey("   " + L("disponíveis: ", "available: ",
                                         "disponibles : ") + ", ".join(ranks)))
        return 1

    #: Recusava quando nada estava ao alcance. Nada está trancado: avisa e
    #: deixa entrar, que é o que o menu também faz.
    disponivel = [e for e in pool if ctx.learner.can_do(e.id)]

    canvas = ctx.canvas()
    canvas.title(L(f"Exame rank {rank}  —  {minutos} minutos",
                   f"Exam rank {rank}  —  {minutos} minutes"))
    canvas.blank()
    quantos = (L(f"{len(disponivel)} exercício(s) ao teu alcance",
                 f"{len(disponivel)} exercise(s) within your reach")
               if disponivel else
               L(f"Os {len(pool)} exercícios deste rank vêm acima de onde "
                 "estás",
                 f"The {len(pool)} exercises of this rank come above where "
                 "you are"))
    canvas.text(L(
        f"{quantos}. O cronómetro aparece no cabeçalho e, quando acabar, a "
        "sessão termina — como no exame real. O progresso fica guardado de "
        "qualquer forma.",
        f"{quantos}. The clock shows in the header and, when it runs out, "
        "the session ends — like the real exam. Your progress is saved "
        "either way."),
        indent="  ",
    )
    canvas.blank()
    canvas.show(clear=False)

    ctx.start_clock(minutos)
    return app.run(ctx, screens.Track(f"exame/{rank}",
                                      L("exame", "exam") + f" {rank}"),
                   clear=clear)


def resolver_conceito(
    ctx: app.Context, pedido: str
) -> tuple[str | None, list[str]]:
    """Que página o utilizador quis abrir.

    Em quatro passagens, da mais precisa para a mais tolerante. A tolerância não
    é um extra: `ft42 ler ponteiros` tem de abrir a página `ponteiro`, e o
    próprio README deste projeto dava esse exemplo enquanto o comando falhava.

    Devolve `(conceito, [])` quando é inequívoco, e `(None, candidatos)` quando
    há mais do que um — para se poder mostrar as opções em vez de só recusar.
    """
    from .ui import search as _search

    alvo = pedido.strip()
    if ctx.library.has(alvo):
        return alvo, []

    folded = _search.fold(alvo)
    conceitos = list(ctx.library.concepts)

    #: Os nomes na língua activa **e** no original: em inglês o conceito
    #: `ponteiro` chama-se "pointers", e `ler ponteiros` deixava de casar com
    #: o nome e caía em `aritmetica-ponteiros`, que o tem no id.
    originais = {c.id: c.name for c in getattr(ctx, "_conceitos", [])}

    def nomes(c: str) -> list[str]:
        return [_search.fold(n) for n in
                {ctx.curriculum.concepts[c].name, originais.get(c, "")} if n]

    #: Da mais precisa para a mais tolerante:
    #: 1. o id exacto depois de normalizar;
    #: 2. o **nome** exacto -- é o que faz `ler ponteiros` abrir o conceito
    #:    `ponteiro`, cujo nome é literalmente "ponteiros". Sem esta passagem,
    #:    o pedido caía na seguinte e dava três candidatos, porque "ponteiros"
    #:    também está em "aritmética de ponteiros" e em "ponteiros para
    #:    ponteiros";
    #: 3. o id ou o nome **começam** pelo pedido -- é o que distingue a
    #:    página *de* um assunto das que o mencionam. `ler ciclos` abria
    #:    "ciclos (while, for)" até o trilho de Python trazer um conceito
    #:    chamado "Python: condições e ciclos": o pedido passou a dar dois
    #:    candidatos e o comando deixou de resolver. Quem pergunta por um
    #:    assunto quer a página que começa por ele;
    #: 4. o pedido está no id ou no nome;
    #: 5. o id está no pedido (apanha outros plurais);
    #: 6. um prefixo comum de pelo menos quatro letras.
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
         if len(folded) >= 4 and _search.fold(c)[:4] == folded[:4]],
    )
    for achados in passagens:
        if len(achados) == 1:
            return achados[0], []
        if achados:
            return None, sorted(achados)
    return None, []


def cmd_percurso(ctx: app.Context, projeto: str = "") -> int:
    """O Common Core por milestone, ou o caminho de um projeto.

    `ft42 percurso` mostra o mapa; `ft42 percurso libft` mostra o que o libft
    pressupõe que saibas, com as páginas e os exercícios que o treinam.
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
                "`ft42 percurso` lista os que conheço",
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
            if not detalhe:
                detalhe.append(L("sem material ainda", "no material yet",
                                 "pas encore de matériel"))
            canvas.entry(L("nível", "level", "niveau") + f" {int(etapa.nivel)}",
                         f"{etapa.nome}  "
                         + ctx.palette.grey(" · ".join(detalhe)))
        seguinte = plano.proximo(ctx.progress)
        canvas.blank()
        canvas.raw(f" {ctx.palette.grey(L('caminho', 'path', 'chemin'))} "
                   f"{ctx.palette.green(str(plano.resolvidos(ctx.progress)))}"
                   f"/{plano.total_exercicios}"
                   f"   {ctx.palette.grey(L('manual', 'manual'))} "
                   f"{plano.total_paginas}")
        if seguinte is not None:
            canvas.raw(" " + ctx.palette.grey(L("a seguir: ", "next: ",
                                                "ensuite : "))
                       + ctx.palette.amber(seguinte))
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
        "`ft42 percurso <projeto>` mostra o caminho de um deles",
        "`ft42 path <project>` shows the path to one of them",
        "`ft42 path <projet>` montre le chemin vers l'un d'eux")))
    canvas.blank()
    canvas.show(clear=False)
    return 0


def cmd_reset(ctx: app.Context, token: str) -> int:
    exercise = ctx.resolve(token)
    if exercise is None:
        print(ctx.palette.red(" " + L(f"não encontrei {token!r}",
                                      f"I did not find {token!r}")))
        return 1
    ctx.progress.reset(exercise.id)
    print(" " + L(f"histórico de {exercise.id} apagado",
                  f"history of {exercise.id} erased"))
    return 0


# ---------------------------------------------------------------------------
#  Arrancador
# ---------------------------------------------------------------------------


class Parser(argparse.ArgumentParser):
    """O `argparse` com erros que ajudam.

    O de origem imprime o uso inteiro e uma linha em inglês técnico
    («invalid choice: 'projet' (choose from 'shell', 'percurso', …)»), e sai.
    Este diz o que não percebeu, propõe o mais parecido que existe, e lembra
    onde está a ajuda. Os subcomandos herdam-no: o `add_subparsers` cria-os
    com a classe de quem os pede.
    """

    #: Os argumentos que se estão a ler. O `main` pode recebê-los de quem o
    #: chama (os testes), por isso não se pode olhar para o `sys.argv`.
    argv: list[str] = []

    def error(self, message: str):  # noqa: D102
        import difflib
        import re

        from .core.idioma import t

        lang = _lingua_antes_de_ler(Parser.argv)
        palavra = ""
        opcoes: list[str] = []
        linha = message
        escolha = re.search(
            r"argument ([^:]+): invalid choice: '([^']*)' \(choose from (.*)\)",
            message)
        if escolha:
            argumento, palavra = escolha.group(1), escolha.group(2)
            #  Entre aspas até ao Python 3.11, sem elas a partir do 3.12.
            opcoes = [o.strip(" '") for o in escolha.group(3).split(",")]
            if argumento != "command":
                #: `ft42 lingua xx` dizia «não conheço o comando 'xx'» — o
                #: comando existe, o valor é que não.
                linha = t("erro.valor", lang, nome=palavra,
                          validos=", ".join(opcoes))
            else:
                linha = t("erro.comando", lang, nome=palavra)
                #: `ft42 --lnag en`: o argparse salta a opção que não conhece
                #: e queixa-se do `en`, que fica no lugar do comando. O engano
                #: é a opção, e é dela que se fala.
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
            #: `ft42 declarar --nivel x`: a frase do argparse vinha crua, em
            #: inglês técnico, em qualquer língua.
            linha = t("erro.valor_opcao", lang, nome=tipo.group(2),
                      opcao=tipo.group(1))
        resto = re.search(r"unrecognized arguments: (.*)", message)
        if resto:
            palavra = resto.group(1).split()[0]
            opcoes = self._todas_as_opcoes()
            linha = (t("erro.opcao", lang, nome=palavra)
                     if palavra.startswith("-")
                     else t("erro.argumentos", lang, resto=resto.group(1)))
        perto = _mais_perto(palavra, opcoes) if palavra else []
        print(f" ft42: {linha}", file=sys.stderr)
        if perto:
            print("   " + t("erro.talvez", lang, sugestao=perto[0]),
                  file=sys.stderr)
        print("   " + t("erro.ajuda", lang), file=sys.stderr)
        raise SystemExit(2)


    def _todas_as_opcoes(self) -> list[str]:
        """As opções deste parser e as do subcomando que se escreveu.

        Uma opção desconhecida de um subcomando chega aqui, ao de cima, que só
        conhece as globais: `ft42 project --verbse` propunha `--versao`.
        """
        opcoes = list(self._option_string_actions)
        sub = self._subparsers._group_actions[0].choices \
            if self._subparsers else {}
        usados = [a for a in Parser.argv if a in sub]
        for nome in usados[:1]:
            opcoes = list(sub[nome]._option_string_actions) + opcoes
        return opcoes


def _mais_perto(palavra: str, opcoes: list[str]) -> list[str]:
    """A opção mais parecida; num empate, a que vem primeiro.

    O `difflib.get_close_matches` desempata pelo texto: `--minuts` dava
    `--minutos` em inglês, porque «o» vem depois de «e». As listas já vêm com
    o nome da língua activa primeiro, por isso fica-se com o primeiro.
    """
    import difflib

    melhor, nota = None, 0.5
    for opcao in opcoes:
        r = difflib.SequenceMatcher(None, palavra, opcao).ratio()
        if r > nota or (melhor is None and r >= nota):
            melhor, nota = opcao, r
    return [melhor] if melhor else []


def _lingua_antes_de_ler(argv: list[str]) -> str:
    """A língua para os erros de argumentos, que vêm antes de haver contexto."""
    if "--lang" in argv:
        i = argv.index("--lang")
        if i + 1 < len(argv) and argv[i + 1] in app.LANGS:
            return argv[i + 1]
    return app.saved_lang()


#: Os comandos que nasceram em português têm também um nome inglês. Os dois
#: funcionam sempre; a ajuda mostra primeiro o da língua activa. Por dentro,
#: tudo é tratado pelo nome português (`ALIASES` traduz).
NOMES = {
    "percurso": "path",
    "ler": "read",
    "lingua": "language",
    "declarar": "declare",
    "exame": "exam",
}
ALIASES = {en: pt for pt, en in NOMES.items()}


def _comando(subparsers, nome: str, **kw):
    """Um subcomando com o nome nas duas línguas, o da activa primeiro."""
    from .core import idioma

    ingles = NOMES[nome]
    if idioma.ATUAL == "pt":
        return subparsers.add_parser(nome, aliases=[ingles], **kw)
    return subparsers.add_parser(ingles, aliases=[nome], **kw)


def _opcao(parser, pt: str, en: str, **kw):
    """Uma opção com o nome nas duas línguas, o da activa primeiro."""
    from .core import idioma

    nomes = (pt, en) if idioma.ATUAL == "pt" else (en, pt)
    return parser.add_argument(*nomes, dest=pt.lstrip("-"), **kw)


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(
        prog="ft42",
        description=L("Prática e testes para o percurso da 42. "
                      "Sem argumentos, abre o início.",
                      "Practice and testing for the 42 curriculum. "
                      "With no arguments, opens the home screen."),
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
    _opcao(parser, "--versao", "--version", action="store_true",
                        help=L("mostrar a versão e o que mudou", "show the version and what changed"))
    parser.add_argument("--ci", action="store_true",
                        help=L("modo não interativo: avalia, imprime e sai", "non-interactive mode: evaluate, print and exit"))
    parser.add_argument("--debug", action="store_true",
                        help=L("mostrar o erro completo quando algo corre mal", "show the full error when something goes wrong"))

    subparsers = parser.add_subparsers(dest="command")
    shell_parser = subparsers.add_parser(
        "shell", help=L("abrir um exercício de shell (número, id ou título)", "open a shell exercise (number, id or title)"))
    shell_parser.add_argument("exercise", nargs="?")
    percurso_parser = _comando(
        subparsers, "percurso", help=L("o Common Core por milestone, ou um projeto", "the Common Core by milestone, or one project"))
    percurso_parser.add_argument("projeto", nargs="?", default="",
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
    lib_parser = _comando(
        subparsers, "ler", help=L("abrir uma página da biblioteca (conceito ou parte do nome)", "open a library page (concept or part of its name)"))
    lib_parser.add_argument("concept", nargs="?")
    lang_parser = _comando(
        subparsers, "lingua", help=L("escolher a língua da biblioteca", "choose the language"))
    lang_parser.add_argument("lang", choices=("pt", "en", "fr"))
    decl = _comando(
        subparsers, "declarar",
        help=L("dizer que já sabes um conceito, e destrancar o que dele depende", "say you already know a concept, and open what depends on it"))
    decl.add_argument("conceito", nargs="*",
                      help=L("ids ou nomes de conceitos (ver `ft42 progress`)", "concept ids or names (see `ft42 progress`)"))
    _opcao(decl, "--nivel", "--level", type=int, metavar="N",
                      help=L("declara tudo até ao nível N (0 a 5)", "declare everything up to level N (0 to 5)"))
    _opcao(decl, "--esquecer", "--forget", action="store_true",
                      help=L("retira a declaração em vez de a fazer", "remove the declaration instead of making it"))
    _opcao(decl, "--tudo", "--all", action="store_true",
                      help=L("com --esquecer, apaga todas as declarações", "with --esquecer, remove every declaration"))

    exam_parser = _comando(
        subparsers, "exame", help=L("sessão de exame cronometrada, como a real", "a timed exam session, like the real one"))
    _opcao(exam_parser, "--minutos", "--minutes", type=int, default=180,
                             help=L("duração da sessão (por omissão 180)", "session length (180 by default)"))
    exam_parser.add_argument("--rank", default="02",
                             help=L("de que rank praticar (02 a 06)", "which rank to practise (02 to 06)"))
    project_cli.add_parser(subparsers)
    rendu.add_parser(subparsers)
    reset_parser = subparsers.add_parser(
        "reset", help=L("apagar o histórico de um exercício", "erase the history of an exercise"))
    reset_parser.add_argument("exercise")
    return parser


def cmd_progress_ficheiro(ctx: app.Context, args) -> int:
    """`ft42 progress --export` e `--import`: o progresso entre máquinas."""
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
        print(" " + L(f"{len(dados['attempts'])} tentativa(s) gravadas em "
                      f"{args.export}",
                      f"{len(dados['attempts'])} attempt(s) saved to "
                      f"{args.export}",
                      f"{len(dados['attempts'])} tentative(s) enregistrées "
                      f"dans {args.export}"))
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
    print(" " + L(f"{novas} tentativa(s) nova(s) importada(s)",
                  f"{novas} new attempt(s) imported",
                  f"{novas} nouvelle(s) tentative(s) importée(s)"))
    return 0


def cmd_versao(ctx: app.Context) -> int:
    from .version import CHANGELOG, CHANGELOG_EN, VERSION

    canvas = ctx.canvas()
    canvas.title(f"ft42 {VERSION}")
    canvas.blank().label(L("o que mudou", "what changed", "ce qui a changé"))
    for versao, texto in CHANGELOG:
        canvas.entry(versao, L(texto, CHANGELOG_EN.get(versao, texto)))
    canvas.blank()
    canvas.show(clear=False)
    return 0


def cmd_conteudo(ctx: app.Context) -> int:
    """Valida todos os packs de uma vez. É o que uma máquina corre antes de
    confiar numa versão nova do conteúdo."""
    from .core.cex import CRunner
    from .core.makeex import MakeRunner
    from .core.project import load_subjects
    from .core.pyex import PyRunner
    from .core.shellex import ShellRunner

    canvas = ctx.canvas()
    canvas.label(L("validação do conteúdo", "content validation",
                   "validation du contenu"))
    problemas = 0

    for nome, pack, fabrica in (
        ("shell", ctx.shell, ShellRunner),
        ("make", ctx.make, MakeRunner),
        ("exame", ctx.exame, CRunner),
        ("python", ctx.python, PyRunner),
    ):
        falhas = []
        for exercise in pack:
            report = fabrica(exercise).check(exercise.solution)
            #: `resolvido` e não `ok`: uma referência que não compila não
            #: culpa o aluno, e o `ok` deixava-a passar — o broken_gnl e o
            #: tsp estiveram assim sem esta validação dar por nada.
            if not report.resolvido:
                falhas.append(exercise.id)
        problemas += len(falhas)
        marca = ctx.palette.green("✔") if not falhas else ctx.palette.red("✘")
        canvas.raw(f"  {marca} {nome:<8} {len(pack) - len(falhas)}/{len(pack)}"
                   + L(" referências passam", " references pass",
                       " références passent"))
        for bad in falhas[:5]:
            canvas.raw(ctx.palette.red(f"      {bad}"))
        #: Cada trilho leva minutos: mostra-se quando acaba, em vez de ficar
        #: tudo calado até ao fim.
        canvas.show(clear=False)
        canvas.lines.clear()

    puxados = set()
    for exercise in ctx.exercises:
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
                   f"{len(subjects)} " + L("contrato(s): ", "contract(s): ")
                   + ", ".join(sorted(subjects)))
    except Exception as exc:  # noqa: BLE001
        problemas += 1
        canvas.raw(f"  {ctx.palette.red('✘')} "
                   + L("contratos: ", "contracts: ") + f"{exc}")

    canvas.blank().rule()
    if problemas:
        canvas.raw(" " + ctx.palette.red(ctx.palette.bold(L(
            f"{problemas} problema(s) no conteúdo",
            f"{problemas} problem(s) in the content"))))
    else:
        canvas.raw(" " + ctx.palette.green(ctx.palette.bold(L(
            "o conteúdo está consistente", "the content is consistent",
            "le contenu est cohérent"))))
    canvas.blank()
    canvas.show(clear=False)
    return 1 if problemas else 0


from .core.progress import ProgressoIndisponivel  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Lê os argumentos e corre, sem deixar sair um traceback.

    Três finais que não são o normal, e nenhum deve parecer um programa
    partido. Ctrl-C: sai em silêncio, como qualquer ferramenta de terminal.
    A saída fechada a meio (`ft42 list | head`): também em silêncio. Um erro
    que não se esperava: uma linha a dizer o quê, e como ver o resto.
    """
    from .core import idioma

    Parser.argv = list(sys.argv[1:] if argv is None else argv)
    #: A ajuda do argparse e os erros de argumentos já saem na língua certa.
    idioma.define(_lingua_antes_de_ler(Parser.argv))
    args = build_parser().parse_args(argv)
    if getattr(args, "command", None) in ALIASES:
        args.command = ALIASES[args.command]
    try:
        return _main(args)
    except KeyboardInterrupt:
        print(file=sys.stderr)
        return 130
    except ProgressoIndisponivel as exc:
        print(f" ft42: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        #: Uma pasta sem escrita, um disco cheio, um ficheiro que desapareceu:
        #: não é um bug do ft42, é o sistema a dizer não. Diz-se o quê e onde.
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
        #  Quem lia fechou: não há a quem dizer nada. Redirigir o stdout para
        #  /dev/null evita o segundo erro do Python ao fechar.
        import os

        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except OSError:
            pass
        return 141
    except Exception as exc:  # noqa: BLE001
        if args.debug:
            raise
        return _erro_interno(args, exc)


def _erro_interno(args, exc: BaseException) -> int:
    from .core.idioma import t

    lang = args.lang or app.saved_lang()
    print(" ft42: " + t("erro.interno", lang,
                        erro=f"{type(exc).__name__}: {exc}"),
          file=sys.stderr)
    print("   " + t("erro.debug", lang), file=sys.stderr)
    return 1


def _main(args) -> int:
    palette = Palette(enabled=False) if args.no_color else None

    with app.Context(args.db, palette=palette, width=args.width,
                     lang=args.lang) as ctx:
        clear = not args.no_clear

        if args.versao:
            return cmd_versao(ctx)

        if args.command == "doctor":
            if args.ci:
                return cmd_conteudo(ctx)
            return cmd_doctor(ctx)
        if args.command == "percurso":
            return cmd_percurso(ctx, args.projeto)
        if args.command == "list":
            return cmd_list(ctx)
        if args.command == "next":
            return cmd_next(ctx)
        if args.command == "reset":
            return cmd_reset(ctx, args.exercise)

        if args.command == "declarar":
            return cmd_declarar(ctx, args)

        if args.command == "exame":
            return cmd_exame(ctx, args.rank, args.minutos, clear)

        if args.command == "rendu":
            return rendu.cmd_rendu(ctx, args)
        if args.command == "project":
            return project_cli.cmd_project(ctx, args)

        if args.command == "lingua":
            app.save_lang(args.lang)
            from .core import idioma
            from .core.library import LANG_NAMES
            idioma.define(args.lang)
            print(" " + L("língua", "language", "langue")
                  + f": {LANG_NAMES[args.lang]}")
            return 0

        if args.command == "ler":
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
                                f"   ft42 {L('ler', 'read')} {c}"
                                f"   ({ctx.curriculum.concepts[c].name})"))
                    else:
                        print(ctx.palette.red(" " + L(
                            "não encontrei uma página para",
                            "I did not find a page for",
                            "je n'ai pas trouvé de page pour")
                            + f" {args.concept.strip()!r}"))
                        print(ctx.palette.grey("   " + L(
                            "`ft42 ler` sem argumentos abre o índice",
                            "`ft42 read` with no arguments opens the index",
                            "`ft42 read` sans argument ouvre l'index")))
                    return 1
                return app.run(ctx, screens.LibraryPage(alvo), clear=clear)
            return app.run(ctx, screens.LibraryIndex(), clear=clear)

        if args.command == "progress":
            if args.export or args.importar:
                return cmd_progress_ficheiro(ctx, args)
            return app.run(ctx, screens.ProgressScreen(), clear=clear)

        if args.command == "shell":
            if args.exercise:
                exercise = ctx.resolve(args.exercise)
                if exercise is None:
                    print(ctx.palette.red(" " + L(
                        f"não encontrei {args.exercise!r}",
                        f"I did not find {args.exercise!r}")))
                    return 1
                #: Sem desvio por uma parede: `ft42 shell make/030` abre o
                #: exercício, e o aviso vai dentro dele.
                return app.run(ctx, screens.Exercise(exercise), clear=clear)
            #: Sem argumento, a lista do trilho de shell — não o menu, que
            #: é o que o início já é.
            return app.run(ctx, screens.Track("shell", "Shell"), clear=clear)

        #: A primeira coisa que a ferramenta pergunta a quem chega é a língua.
        #: A escolha estava num comando (`ft42 lingua fr`) e, mais tarde, numa
        #: tecla dentro da biblioteca: quem abre pela primeira vez não conhece
        #: nenhum dos dois e lê tudo na língua que alguém decidiu por ele.
        #:
        #: Uma vez só. Quem já escolheu cai direito no menu, e quem passa
        #: `--lang` já disse o que queria.
        if args.lang is None and not app.lang_chosen():
            return app.run(ctx, screens.Language(primeira=True), clear=clear)
        return app.run(ctx, screens.Home(), clear=clear)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
