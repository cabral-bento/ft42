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

from . import app
from .core import jail, runner
from .ui import screens
from .ui.screen import Palette, reflow


# ---------------------------------------------------------------------------
#  Comandos de consulta, que não entram no laço interativo
# ---------------------------------------------------------------------------


def cmd_doctor(ctx: app.Context) -> int:
    canvas = ctx.canvas()
    palette = ctx.palette
    canvas.label("ferramentas")

    needed = {
        "bash": "correr os exercícios de shell",
        "cc": "compilar C",
        "make": "projetos com Makefile",
        "norminette": "verificar a Norma",
        "valgrind": "segunda opinião sobre fugas, à mão",
        "git": "cópia que respeita o .gitignore",
        "bwrap": "isolar a execução das respostas",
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
                     "detectar fugas e acessos inválidos (-fsanitize=address)")
    else:
        missing.append("libasan")
        canvas.entry(f"{palette.red('✘')} {'sanitizer'.ljust(largura)}",
                     "sem a libasan, a fase de memória não corre: "
                     "`sudo apt install libasan8`")

    canvas.blank().label("segurança")
    mark = palette.green("✔") if jail.available().is_real else palette.amber("⚠")
    canvas.entry(mark, jail.describe())

    canvas.blank().label("ambiente")
    canvas.entry("python    ", sys.version.split()[0])
    #: Derivado dos trilhos, para um trilho novo entrar aqui sem se mexer nisto.
    #: A primeira versão tinha os três nomes escritos à mão, e o de Python ficou
    #: de fora do sumário sem ninguém notar.
    partes = [f"{len(ctx.track(nome))} de {ctx.t(rotulo)}"
              for nome, rotulo, _ in app.TRACK_SPECS]
    canvas.entry("conteúdo  ", " + ".join(partes))
    from .core.library import LANGS
    from .version import VERSION

    traduzidas = sum(
        1 for c in ctx.library.concepts for lang in LANGS
        if ctx.library.is_translated(c, lang)
    )
    canvas.entry("escada    ", f"{len(ctx.curriculum.concepts)} conceitos")
    canvas.entry("biblioteca",
                 f"{len(ctx.library.for_lang(ctx.lang))} páginas em "
                 f"{ctx.lang}, {traduzidas} nas três línguas")
    canvas.entry("versão    ", f"ft42 {VERSION}")
    canvas.entry("progresso ", str(ctx.progress.path))

    if missing:
        canvas.blank()
        canvas.text(
            "Em falta: " + ", ".join(missing)
            + ". Em Debian ou Ubuntu: `sudo apt install "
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
                f"nível {level.value} — {level.label}"))
        number = exercise.id.split("/")[1]
        #: O `mark` já devolve o cadeado de um exercício trancado. Acrescentar
        #: outro no fim mostrava-o duas vezes na mesma linha, e o do fim nem
        #: ficava alinhado numa coluna.
        canvas.entry(f"{ctx.mark(exercise)} {number}", exercise.title, gap=2)
    canvas.blank()
    canvas.raw(f" {ctx.palette.grey('resolvidos')} "
               f"{ctx.palette.green(str(ctx.solved))}/{ctx.total}")
    canvas.blank()
    canvas.show(clear=False)
    return 0


def cmd_next(ctx: app.Context) -> int:
    canvas = ctx.canvas()
    level = ctx.learner.level
    completed = ctx.learner.level_completed
    canvas.raw(f" estás no nível {ctx.palette.bold(str(level.value))} — {level.label}")
    canvas.raw(" " + ctx.palette.grey(
        f"último nível sólido: {completed.label if completed else 'nenhum ainda'}"))
    canvas.blank().label("a seguir")
    steps = ctx.learner.next_steps(limit=5, kind="exercise")
    if not steps:
        canvas.raw(ctx.palette.grey("   nada pendente"))
    for item in steps:
        canvas.raw(f"   {ctx.palette.amber(item.id.split('/')[1])}  {item.title}")
    gaps = ctx.learner.gaps()
    if gaps:
        canvas.blank().label("lacunas atrás")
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
        print(f" {quantas} declaração(ões) apagada(s)")
        return 0

    alvos: list[str] = []
    if args.nivel is not None:
        from .core.curriculum import Level

        try:
            nivel = Level(args.nivel)
        except ValueError:
            print(palette.red(f" o nível {args.nivel} não existe (0 a 5)"))
            return 1
        alvos = [c.id for c in ctx.curriculum.concepts.values()
                 if c.level <= nivel]

    for pedido in args.conceito:
        encontrado = resolver_conceito_qualquer(ctx, pedido)
        if encontrado is None:
            print(palette.red(f" não reconheço o conceito {pedido!r}"))
            print(palette.grey(
                "   `ft42 progress` lista a escada; `/` procura pelo nome"))
            return 1
        alvos.append(encontrado)

    if not alvos:
        return mostrar_declaracoes(ctx)

    if args.esquecer:
        quantas = ctx.progress.forget(*alvos)
        print(f" {quantas} de {len(alvos)} já não estão declarados")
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
    depois_ctx = app.Context(ctx.progress.path, palette=palette)
    try:
        depois = len([e for e in depois_ctx.exercises
                      if depois_ctx.learner.can_do(e.id)])
    finally:
        depois_ctx.close()

    canvas = ctx.canvas()
    canvas.blank()
    canvas.raw("  " + palette.green(
        f"✔ {novos} conceito(s) declarado(s), com os pré-requisitos"))
    canvas.blank()
    canvas.text(
        f"Exercícios ao teu alcance: **{antes}** → **{depois}**.",
        indent="  ",
    )
    canvas.blank()
    canvas.text(
        "Para desfazer: `ft42 declarar --esquecer <conceito>`, ou "
        "`--esquecer --tudo`.",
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
        canvas.text(
            "Não declaraste nada. Se já sabes uma parte, diz-lho e o que dela "
            "depende destranca:",
            indent="  ",
        )
        canvas.blank()
        canvas.raw("  " + ctx.palette.bold("ft42 declarar makefile"))
        canvas.raw("  " + ctx.palette.bold("ft42 declarar --nivel 2"))
        canvas.blank()
        canvas.text(
            "Isto não é batota: o que declaras não conta como conquistado nos "
            "números, e podes fazer os exercícios de qualquer forma.",
            indent="  ",
        )
    else:
        canvas.label(f"{len(declaradas)} conceito(s) declarado(s)")
        for cid in declaradas:
            conceito = ctx.curriculum.concepts.get(cid)
            canvas.entry(cid, conceito.name if conceito else "(desconhecido)")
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
    pool = [e for e in ctx.exame if e.id.startswith(f"exame/{rank}")]
    if not pool:
        ranks = sorted({e.id.split("/")[1][:2] for e in ctx.exame})
        print(ctx.palette.red(f" não há exercícios do rank {rank}"))
        print(ctx.palette.grey("   disponíveis: " + ", ".join(ranks)))
        return 1

    #: Recusava quando nada estava ao alcance. Nada está trancado: avisa e
    #: deixa entrar, que é o que o menu também faz.
    disponivel = [e for e in pool if ctx.learner.can_do(e.id)]

    canvas = ctx.canvas()
    canvas.title(f"Exame rank {rank}  —  {minutos} minutos")
    canvas.blank()
    quantos = (f"{len(disponivel)} exercício(s) ao teu alcance"
               if disponivel else
               f"Os {len(pool)} exercícios deste rank vêm acima de onde estás")
    canvas.text(
        f"{quantos}. O cronómetro aparece no cabeçalho e, quando acabar, a "
        "sessão termina — como no exame real. O progresso fica guardado de "
        "qualquer forma.",
        indent="  ",
    )
    canvas.blank()
    canvas.show(clear=False)

    ctx.start_clock(minutos)
    return app.run(ctx, screens.Track(f"exame/{rank}", f"exame {rank}"),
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

    def nome(c: str) -> str:
        return _search.fold(ctx.curriculum.concepts[c].name)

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
        [c for c in conceitos if nome(c) == folded],
        [c for c in conceitos
         if _search.fold(c).startswith(folded) or nome(c).startswith(folded)],
        [c for c in conceitos if folded in _search.fold(c) or folded in nome(c)],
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


def cmd_projeto(ctx: app.Context, path: Path, auditoria: bool = False) -> int:
    """Avalia um projeto. Nunca escreve no original."""
    from .core.project import audit_script, detect, evaluate, load_subjects

    palette = ctx.palette
    path = path.resolve()
    subjects = load_subjects()
    if not subjects:
        print(palette.red(" não há contratos de projeto em packs/projetos/"))
        return 1

    subject = detect(path, subjects)
    if subject is None:
        print(palette.red(f" não reconheci nenhum projeto em {path}"))
        print(palette.grey(
            "   contratos disponíveis: " + ", ".join(sorted(subjects))))
        return 1

    if auditoria:
        script = audit_script(subject)
        if script is None:
            print(palette.amber(
                f" o {subject.name} não tem script de auditoria"))
            print(palette.grey(
                "   só os projetos que se avaliam dentro de uma VM têm"))
            return 1
        print(script)
        return 0

    canvas = ctx.canvas()
    canvas.title(f"{subject.name}  —  {path.name}")
    canvas.raw(" " + palette.grey(
        f"contrato {subject.version} · "
        + ("auditoria dentro da VM" if subject.audit_only
           else "avaliado numa cópia isolada")))
    canvas.blank()
    canvas.show(clear=False)

    report = evaluate(path, subject)

    canvas = ctx.canvas()
    if report.ok and not report.findings:
        canvas.raw("  " + palette.green(palette.bold("✔ nada a apontar")))
    for finding in report.sorted_findings():
        mark, colour = {
            50: ("✘", palette.red),
            40: ("✘", palette.red),
            30: ("✘", palette.red),
            20: ("⚠", palette.amber),
            10: ("·", palette.cyan),
        }[int(finding.severity)]
        canvas.raw("  " + colour(palette.bold(f"{mark} {finding.title}")))
        #: O achado sabe o ficheiro e a linha, e nunca os imprimia: o relatório
        #: dizia "Norma: libft.h" quando tinha "libft.h:63" na mão. Saber a
        #: linha é a diferença entre corrigir e procurar.
        onde = finding.location
        if onde and onde not in finding.title:
            canvas.raw("    " + palette.cyan(onde))
        if finding.why:
            canvas.text(finding.why, indent="    ", markup=False)
        if finding.fix:
            for line in reflow(finding.fix, canvas.width, "    "):
                canvas.raw(palette.grey(line))
        if finding.evidence:
            for line in finding.evidence.splitlines()[:6]:
                canvas.raw(palette.grey("      " + line[:canvas.width - 8]))
        canvas.blank()

    counts = {
        "bloqueiam": sum(1 for f in report.findings
                         if int(f.severity) >= 50),
        "falham": sum(1 for f in report.findings
                      if 30 <= int(f.severity) < 50),
        "avisos": sum(1 for f in report.findings if int(f.severity) == 20),
        "dicas": sum(1 for f in report.findings if int(f.severity) == 10),
    }
    canvas.rule()
    veredito = (palette.green(palette.bold("a moulinette aceitaria")) if report.ok
                else palette.red(palette.bold("a moulinette rejeitaria")))
    canvas.raw(" " + veredito + palette.grey(
        "   " + " · ".join(f"{v} {k}" for k, v in counts.items() if v)))
    if subject.notes.strip():
        canvas.blank().label("nota sobre o subject")
        canvas.text(subject.notes, indent="  ")
    canvas.blank()
    canvas.show(clear=False)
    return report.exit_code


def cmd_percurso(ctx: app.Context, projeto: str = "") -> int:
    """O Common Core por milestone, ou o caminho de um projeto.

    `ft42 percurso` mostra o mapa; `ft42 percurso libft` mostra o que o libft
    pressupõe que saibas, com as páginas e os exercícios que o treinam.
    """
    canvas = ctx.canvas()
    if not ctx.projetos:
        canvas.raw(" o índice dos projetos está vazio").blank().show(clear=False)
        return 1

    if projeto:
        alvo = next((p for p in ctx.projetos
                     if projeto.lower() in (p.id, p.nome.lower(), p.pasta)), None)
        if alvo is None:
            canvas.raw(f" não conheço o projeto {ctx.palette.bold(projeto)}")
            canvas.raw(" " + ctx.palette.grey(
                "`ft42 percurso` lista os que conheço"))
            canvas.blank().show(clear=False)
            return 1
        plano = ctx.caminho(alvo)
        canvas.raw(f" {ctx.palette.bold(alvo.etiqueta)}  "
                   + ctx.palette.grey(f"milestone {alvo.milestone:02d} · "
                                      f"versão {alvo.versao}"
                                      + (f" · produz {alvo.produz}"
                                         if alvo.produz else "")))
        if alvo.nota:
            canvas.raw(" " + ctx.palette.grey(alvo.nota))
        canvas.blank().label("o que pressupõe que saibas")
        for etapa in plano.etapas:
            feitos = sum(1 for i in etapa.exercicios
                         if ctx.progress.stats(i).solved)
            detalhe = []
            if etapa.pagina:
                detalhe.append("página")
            if etapa.exercicios:
                detalhe.append(f"{feitos}/{len(etapa.exercicios)}")
            if not detalhe:
                detalhe.append("sem material ainda")
            canvas.entry(f"nível {int(etapa.nivel)}",
                         f"{etapa.nome}  "
                         + ctx.palette.grey(" · ".join(detalhe)))
        seguinte = plano.proximo(ctx.progress)
        canvas.blank()
        canvas.raw(f" {ctx.palette.grey('caminho')} "
                   f"{ctx.palette.green(str(plano.resolvidos(ctx.progress)))}"
                   f"/{plano.total_exercicios}"
                   f"   {ctx.palette.grey('manual')} {plano.total_paginas}")
        if seguinte is not None:
            canvas.raw(" " + ctx.palette.grey("a seguir: ")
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
                partes.append("avaliável")
            canvas.entry(f"  {alvo.id}", ctx.palette.grey(" · ".join(partes)))
    canvas.blank()
    canvas.raw(" " + ctx.palette.grey(
        "`ft42 percurso <projeto>` mostra o caminho de um deles"))
    canvas.blank()
    canvas.show(clear=False)
    return 0


def cmd_reset(ctx: app.Context, token: str) -> int:
    exercise = ctx.resolve(token)
    if exercise is None:
        print(ctx.palette.red(f" não encontrei {token!r}"))
        return 1
    ctx.progress.reset(exercise.id)
    print(f" histórico de {exercise.id} apagado")
    return 0


# ---------------------------------------------------------------------------
#  Arrancador
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ft42",
        description="Prática e testes para o percurso da 42. "
                    "Sem argumentos, abre o início.",
    )
    parser.add_argument("--db", type=Path, default=None,
                        help="ficheiro de progresso alternativo")
    parser.add_argument("--no-color", action="store_true",
                        help="desligar as cores")
    parser.add_argument("--no-clear", action="store_true",
                        help="não limpar o ecrã entre desenhos")
    parser.add_argument("--width", type=int, default=None,
                        help="forçar a largura, para testar o desenho")
    parser.add_argument("--lang", choices=("pt", "en", "fr"), default=None,
                        help="língua da biblioteca nesta execução")
    parser.add_argument("--versao", action="store_true",
                        help="mostrar a versão e o que mudou")
    parser.add_argument("--ci", action="store_true",
                        help="modo não interativo: avalia, imprime e sai")

    subparsers = parser.add_subparsers(dest="command")
    shell_parser = subparsers.add_parser(
        "shell", help="abrir um exercício de shell (número, id ou título)")
    shell_parser.add_argument("exercise", nargs="?")
    percurso_parser = subparsers.add_parser(
        "percurso", help="o Common Core por milestone, ou um projeto")
    percurso_parser.add_argument("projeto", nargs="?", default="",
                                 help="id, nome ou pasta (ex. libft, py00)")
    subparsers.add_parser("list", help="listar todos os exercícios")
    subparsers.add_parser("next", help="o nível e o que fazer a seguir")
    subparsers.add_parser("progress", help="progresso detalhado")
    subparsers.add_parser(
        "doctor",
        help="ferramentas, segurança e conteúdo (com --ci valida os packs)")
    lib_parser = subparsers.add_parser(
        "ler", help="abrir uma página da biblioteca (conceito ou parte do nome)")
    lib_parser.add_argument("concept", nargs="?")
    lang_parser = subparsers.add_parser(
        "lingua", help="escolher a língua da biblioteca")
    lang_parser.add_argument("lang", choices=("pt", "en", "fr"))
    decl = subparsers.add_parser(
        "declarar",
        help="dizer que já sabes um conceito, e destrancar o que dele depende")
    decl.add_argument("conceito", nargs="*",
                      help="ids ou nomes de conceitos (ver `ft42 progress`)")
    decl.add_argument("--nivel", type=int, metavar="N",
                      help="declara tudo até ao nível N (0 a 5)")
    decl.add_argument("--esquecer", action="store_true",
                      help="retira a declaração em vez de a fazer")
    decl.add_argument("--tudo", action="store_true",
                      help="com --esquecer, apaga todas as declarações")

    exam_parser = subparsers.add_parser(
        "exame", help="sessão de exame cronometrada, como a real")
    exam_parser.add_argument("--minutos", type=int, default=180,
                             help="duração da sessão (por omissão 180)")
    exam_parser.add_argument("--rank", default="02",
                             help="de que rank praticar (02 a 06)")
    proj_parser_pre = None
    proj_parser = subparsers.add_parser(
        "projeto", help="avaliar um projeto (a pasta actual, por omissão)")
    proj_parser.add_argument(
        "--auditoria", action="store_true",
        help="mostra o script de auditoria de um projeto que se audita dentro "
             "de uma VM (Born2beroot)")
    proj_parser.add_argument("path", nargs="?", default=".")
    reset_parser = subparsers.add_parser(
        "reset", help="apagar o histórico de um exercício")
    reset_parser.add_argument("exercise")
    return parser


def cmd_versao(ctx: app.Context) -> int:
    from .version import CHANGELOG, VERSION

    canvas = ctx.canvas()
    canvas.title(f"ft42 {VERSION}")
    canvas.blank().label("o que mudou")
    for versao, texto in CHANGELOG:
        canvas.entry(versao, texto)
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
    canvas.label("validação do conteúdo")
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
            if not report.ok:
                falhas.append(exercise.id)
        problemas += len(falhas)
        marca = ctx.palette.green("✔") if not falhas else ctx.palette.red("✘")
        canvas.raw(f"  {marca} {nome:<8} {len(pack) - len(falhas)}/{len(pack)}"
                   f" referências passam")
        for bad in falhas[:5]:
            canvas.raw(ctx.palette.red(f"      {bad}"))

    puxados = set()
    for exercise in ctx.exercises:
        puxados |= set(exercise.teaches) | set(exercise.requires)
    falta = ctx.library.missing(sorted(puxados), ctx.lang)
    marca = ctx.palette.green("✔") if not falta else ctx.palette.amber("⚠")
    canvas.raw(f"  {marca} {'biblioteca':<8} "
               f"{len(puxados) - len(falta)}/{len(puxados)} conceitos "
               f"puxados têm página em {ctx.lang}")
    for bad in falta[:5]:
        canvas.raw(ctx.palette.amber(f"      {bad}"))

    paridade = ctx.library.parity_problems()
    if paridade:
        problemas += len(paridade)
        canvas.raw(f"  {ctx.palette.red('✘')} paridade entre traduções")
        for bad in paridade[:5]:
            canvas.raw(ctx.palette.red(f"      {bad}"))

    try:
        subjects = load_subjects()
        canvas.raw(f"  {ctx.palette.green('✔')} {'projetos':<8} "
                   f"{len(subjects)} contrato(s): " + ", ".join(sorted(subjects)))
    except Exception as exc:  # noqa: BLE001
        problemas += 1
        canvas.raw(f"  {ctx.palette.red('✘')} contratos: {exc}")

    canvas.blank().rule()
    if problemas:
        canvas.raw(" " + ctx.palette.red(ctx.palette.bold(
            f"{problemas} problema(s) no conteúdo")))
    else:
        canvas.raw(" " + ctx.palette.green(ctx.palette.bold(
            "o conteúdo está consistente")))
    canvas.blank()
    canvas.show(clear=False)
    return 1 if problemas else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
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

        if args.command == "projeto":
            return cmd_projeto(ctx, Path(args.path), args.auditoria)

        if args.command == "lingua":
            app.save_lang(args.lang)
            from .core.library import LANG_NAMES
            print(f" língua da biblioteca: {LANG_NAMES[args.lang]}")
            return 0

        if args.command == "ler":
            if args.concept:
                alvo, varias = resolver_conceito(ctx, args.concept)
                if alvo is None:
                    if varias:
                        print(ctx.palette.amber(
                            f" {args.concept.strip()!r} dá para várias páginas:"))
                        for c in varias:
                            print(ctx.palette.grey(
                                f"   ft42 ler {c}"
                                f"   ({ctx.curriculum.concepts[c].name})"))
                    else:
                        print(ctx.palette.red(
                            f" não encontrei uma página para "
                            f"{args.concept.strip()!r}"))
                        print(ctx.palette.grey(
                            "   `ft42 ler` sem argumentos abre o índice"))
                    return 1
                return app.run(ctx, screens.LibraryPage(alvo), clear=clear)
            return app.run(ctx, screens.LibraryIndex(), clear=clear)

        if args.command == "progress":
            return app.run(ctx, screens.ProgressScreen(), clear=clear)

        if args.command == "shell":
            if args.exercise:
                exercise = ctx.resolve(args.exercise)
                if exercise is None:
                    print(ctx.palette.red(f" não encontrei {args.exercise!r}"))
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
