"""`ft42 drill`: practise like the examshell, with the files in a folder.

Writing a C program inside ft42's screen is not practical: there is no editor,
and each attempt starts over from scratch. The examshell solves this with two
folders, and that is what this mode does:

    ft42/work/                   or `~/ft42-rendu`: `trabalho.py` decides
        subject/                 the current exercise: subject.txt and the files
                                 the statement gives (main.c, headers)
        subject-<exercício>/     a previous one where something was changed
        rendu/<exercício>/       where the answer is written — in vim, in VS Code,
                                 whatever
        exam-1/<exercício>/      the same, for the answers of the first exam
        .sessao.json             where the training is, to resume
        .exame.json              the exam in progress (`prova.py`)

The folder is **permanent**: what is written in it is never deleted, not even in
`subject/`. ft42 notes down there what it wrote (`.ft42.json`), and only removes
that, if it is still the same; otherwise the folder just changes name. Whoever
fails fixes what is missing, instead of rewriting everything; whoever
leaves and comes back tomorrow carries on where they were.

The exercise opens on the menu's screen (`ui/screens.py`), where enter, or
`grademe`, compiles and runs the answer against the reference, like the rest of
ft42 — cases, allowed functions, sanitizer. Pass: the explanation, and the next
exercise appears in `subject/`. Fail: what was expected and what came, and the
same exercise stays waiting. Here there is the session that decides which one
is next, and what runs once and exits.

The modes say **which** exercise comes next:

- in order (default), or at random with `--random`;
- `--review`: the ones already solved some days ago, starting with the ones
  that cost most — it is what fixes what was learned;
- `--weak`: undone exercises from the concepts you fail most.

`--exam` is not one of them: it is an exam apart, that training does not touch —
one exercise drawn per level, you only go up when you pass, with a clock
(`--minutes`, 180 by default) and no hints. Its screens are in `ui/screens.py`;
here there is what is done from outside them: `--status`, `--grade`, `--watch`.

`--watch` grades by itself every time the file is saved in the editor, and
`--grade` grades once and exits (`:!ft42 drill --grade` in vim).
"""

from __future__ import annotations

import argparse
import os
import random
import shlex
import time
from contextlib import suppress
from dataclasses import replace
from pathlib import Path

from . import correcao, respostas, trabalho
from .core import ranks
from .core.idioma import L
from .core.shellex import Guidance
from .core.trilhos import em_ficheiro
from .core.varios import pedidos
from .prova import Prova, em_curso
from .ui import keys, relatorio
from .ui.screen import linhas_de_aviso, linhas_por_verificar

#: The examshell's words, whole, on the screen of an exercise. Its keys do the
#: same; `finish` is one of them.
CORRIGE = ("grademe", "grade")
SALTA = ("next", "skip", "seguinte", "suivant")
ENUNCIADO = ("subject", "enunciado", "sujet", "énoncé")
ESTADO = ("status",)
SAI = ("quit", "exit", "sair", "quitter")
#: One letter graded too, until the screens took the place of that prompt.
CORRIGIA = "g"

#: After how many days a solved exercise comes back in review.
DIAS_REVISAO = 3

#: The length of an exam, when nobody says another.
MINUTOS_EXAME = ranks.do("02").minutos


def duracao(texto: str) -> int:
    """The value of `--minutes`. Zero meant 180 and a negative one started an
    exam already out of time: neither is a length."""
    minutos = int(texto)
    if minutos < 1:
        raise argparse.ArgumentTypeError(L(
            f"'{texto}' não serve: tem de ser pelo menos 1 minuto",
            f"'{texto}' does not work: it has to be at least 1 minute",
            f"'{texto}' ne convient pas : il faut au moins 1 minute"))
    return minutos


def add_parser(subparsers) -> argparse.ArgumentParser:
    p = subparsers.add_parser(
        "drill",
        help=L("praticar como no examshell: o exercício numa pasta, a "
               "resposta no teu editor",
               "practise like the examshell: the exercise in a folder, the "
               "answer in your editor",
               "s'entraîner comme dans l'examshell : l'exercice dans un "
               "dossier, la réponse dans ton éditeur"),
    )
    p.add_argument("--rank", default=None,
                   help=L("o rank do exame (01 a 06; por omissão 02)",
                          "the exam rank (01 to 06; 02 by default)",
                          "le rank d'examen (01 à 06 ; 02 par défaut)"))
    p.add_argument("--track", choices=respostas.DA_SESSAO, default=None,
                   help=L("o trilho: exame (por omissão), make, python ou "
                          "shell (só o que se responde num ficheiro)",
                          "the track: exame (default), make, python or shell "
                          "(only what is answered in a file)",
                          "la piste : exame (par défaut), make, python ou "
                          "shell (seulement ce qui se répond dans un "
                          "fichier)"))
    usual = str(trabalho.usual()).replace("%", "%%")  # argparse formats it
    p.add_argument("--dir", type=Path, default=None,
                   help=L(f"a pasta da sessão (por omissão {usual})",
                          f"the session folder (default {usual})",
                          f"le dossier de la session (par défaut {usual})"))
    modo = p.add_mutually_exclusive_group()
    modo.add_argument("--in-order", action="store_true",
                      help=L("volta à ordem normal, depois de --random, "
                             "--review ou --weak",
                             "back to the normal order, after --random, "
                             "--review or --weak",
                             "revient à l'ordre normal, après --random, "
                             "--review ou --weak"))
    modo.add_argument("--random", action="store_true",
                      help=L("o próximo exercício ao acaso",
                             "pick the next exercise at random",
                             "l'exercice suivant au hasard"))
    modo.add_argument("--exam", action="store_true",
                      help=L("como o exame real: um sorteado por nível, só "
                             "sobe quando passa, com relógio",
                             "like the real exam: one drawn per level, you "
                             "only go up when you pass, with a clock",
                             "comme le vrai examen : un tiré par niveau, on "
                             "ne monte qu'en réussissant, avec chrono"))
    modo.add_argument("--review", action="store_true",
                      help=L(f"rever o que resolveste há mais de "
                             f"{DIAS_REVISAO} dias",
                             f"review what you solved more than "
                             f"{DIAS_REVISAO} days ago",
                             f"revoir ce que tu as résolu il y a plus de "
                             f"{DIAS_REVISAO} jours"))
    modo.add_argument("--weak", action="store_true",
                      help=L("exercícios dos conceitos onde mais falhas",
                             "exercises from the concepts you fail most",
                             "des exercices des notions où tu échoues le "
                             "plus"))
    p.add_argument("--minutes", type=duracao, default=None,
                   help=L(f"a duração no modo --exam (por omissão "
                          f"{MINUTOS_EXAME})",
                          f"the length in --exam mode (default "
                          f"{MINUTOS_EXAME})",
                          f"la durée en mode --exam (par défaut "
                          f"{MINUTOS_EXAME})"))
    accao = p.add_mutually_exclusive_group()
    accao.add_argument("--grade", action="store_true",
                       help=L("corrige uma vez e sai (0 passou, 1 falhou)",
                              "grade once and exit (0 passed, 1 failed)",
                              "corrige une fois et quitte (0 réussi, 1 "
                              "échoué)"))
    accao.add_argument("--watch", action="store_true",
                       help=L("corrige sozinho cada vez que gravas o ficheiro",
                              "grade by itself every time you save the file",
                              "corrige tout seul à chaque enregistrement"))
    accao.add_argument("--next", action="store_true",
                       help=L("salta para o exercício seguinte e sai",
                              "skip to the next exercise and exit",
                              "passe à l'exercice suivant et quitte"))
    accao.add_argument("--status", action="store_true",
                       help=L("onde está a sessão, e sai",
                              "where the session is, and exit",
                              "où en est la session, et quitte"))
    return p


# ---------------------------------------------------------------------------
#  The session
# ---------------------------------------------------------------------------


def _normaliza_rank(rank: str | None) -> str:
    rank = (rank or "02").strip()
    return f"{int(rank):02d}" if rank.isdecimal() else rank


def _conjunto(ctx, trilho: str, rank: str, actual: str = "") -> list:
    """What a session goes through. `actual` is where it is: one that is at a
    C exercise of a rank that is in Python now goes on in C."""
    do_rank = ranks.do(rank)
    if trilho == "exame" and do_rank is not None and do_rank.fila \
            and rank in ctx.com_exame and not ranks.antigo(actual):
        return [ctx.by_id[i] for i in ctx.filas(do_rank)[-1]]
    return [e for e in ctx.track(_lista(trilho, rank)) if em_ficheiro(e)]


def _acaba_em_c(ctx, sessao: respostas.Sessao, rank: str) -> bool:
    """Whether the session is in the C exercises of this rank, and still has
    something to do there."""
    if sessao.trilho not in ("", "exame") \
            or _normaliza_rank(sessao.rank) != rank \
            or not ranks.antigo(sessao.actual) \
            or ranks.lista_de(sessao.actual) != f"exame/{rank}":
        return False
    actual = ctx.by_id.get(sessao.actual)
    return actual is not None and respostas._ja_a_rever(ctx, sessao, actual) \
        or any(not _resolvido(ctx, e) for e in ctx.track(f"exame/{rank}"))


def _lista(trilho: str, rank: str) -> str:
    return f"exame/{rank}" if trilho == "exame" else trilho


def _e_da_sessao(ctx, sessao: respostas.Sessao, conjunto: list,
                 exercicio) -> bool:
    """Whether the session can be at this one: it is in its list, or was
    there until it was archived."""
    return exercicio is not None and (
        exercicio in conjunto or ctx.arquivado_de(
            _lista(sessao.trilho or "exame", _normaliza_rank(sessao.rank)),
            exercicio))


def _resolvido(ctx, exercicio) -> bool:
    return ctx.progress.stats(exercicio.id).solved


def proximo(ctx, sessao: respostas.Sessao, conjunto: list, depois_de=None):
    """The next exercise, according to the mode. `None` when there are no more.

    Never the one the exam is at: that one is done in the exam. What could not
    be graded here only comes when nothing else is left.
    """
    if sessao.modo not in ("revisao", "fraquezas", "aleatorio"):
        depois = depois_de.id if depois_de else ""
        ids = [e.id for e in conjunto]
        #: As in the menu, without leaving what the session goes through.
        return ctx.propoe(
            ctx.filas(ranks.do(_normaliza_rank(sessao.rank)))
            if ids and ranks.em_python(ids[-1])
            else (ctx.parte(depois), ids), depois)
    fora = {ctx.no_exame()} | ({depois_de.id} if depois_de else set())
    return _escolhe(ctx, sessao, conjunto, fora | ctx.por_avaliar) \
        or _escolhe(ctx, sessao, conjunto, fora)


def _escolhe(ctx, sessao: respostas.Sessao, conjunto: list, fora: set[str]):
    """The modes that answer something else: what to do again, what is weak,
    and any one."""
    if sessao.modo == "revisao":
        limite = time.time() - DIAS_REVISAO * 86400
        candidatos = []
        for lugar, e in enumerate(conjunto):
            quando = ctx.progress.last_pass(e.id)
            if quando is not None and quando < limite and e.id not in fora:
                stats = ctx.progress.stats(e.id)
                candidatos.append((-stats.failures, quando, lugar, e))
        return min(candidatos)[3] if candidatos else None

    if sessao.modo == "fraquezas":
        ids = [e.id for e in conjunto]
        fracos = {s.exercise for s in ctx.progress.weakest(10, ids)}
        conceitos = {c for e in conjunto if e.id in fracos for c in e.teaches}
        candidatos = [e for e in conjunto
                      if set(e.teaches) & conceitos
                      and not _resolvido(ctx, e) and e.id not in fora]
        return candidatos[0] if candidatos else None

    por_fazer = [e for e in conjunto
                 if not _resolvido(ctx, e) and e.id not in fora]
    return random.choice(por_fazer) if por_fazer else None


# ---------------------------------------------------------------------------
#  Grading
# ---------------------------------------------------------------------------


def _le_para_corrigir(ctx, alvo: Path, exercicio) -> correcao.Entrega | None:
    """The answer that is in `alvo`; `None`, and it says why, without one."""
    entrega = correcao.le(exercicio, alvo)
    if entrega.estado is correcao.Estado.PRONTA:
        return entrega
    dito = correcao.frase(entrega, exercicio, alvo, no_ecra=False)
    if entrega.sem_caminho:
        #: Outside the canvas, which would break the path to create.
        print(" " + ctx.palette.amber(dito))
        return None
    canvas = ctx.canvas()
    for linha in filter(None, (dito, correcao.nao_pedidos(entrega.de_fora))):
        canvas.text(ctx.palette.amber(linha))
    canvas.show(clear=False)
    return None


def corrige(ctx, alvo: Path, exercicio, inicio: float,
            ajuda: bool = True) -> bool | None:
    """Grades the answer that is in `alvo`. `None` if there is none to read,
    or if this machine cannot grade it.

    Without `ajuda`, as in an exam, only the verdict: no hint, no explanation,
    and nothing noted down as shown.
    """
    entrega = _le_para_corrigir(ctx, alvo, exercicio)
    if entrega is None:
        return None
    de_fora = correcao.nao_pedidos(entrega.de_fora)
    try:
        visto, gravado, igual = correcao.corrige(
            ctx, exercicio, entrega.resposta, time.monotonic() - inicio,
            no_exame=not ajuda)
    except OSError as erro:
        ctx.canvas().text(ctx.palette.amber(
            correcao.nao_corrigi(erro))).show(clear=False)
        return None
    passou = visto.resolvido
    canvas = ctx.canvas()
    if correcao.por_avaliar(visto):
        relatorio.desenha(ctx, canvas, visto)
        canvas.blank().text(nao_conta(
            f"`{respostas._comando('--next', ctx.pasta)}`" if ajuda else ""),
            indent="  ")
        if de_fora:
            canvas.blank().text(de_fora, indent="  ")
        canvas.blank().show(clear=False)
        return None
    if passou:
        canvas.raw(" " + ctx.palette.green(ctx.palette.bold(L(
            f"✔ Parabéns — {exercicio.title} passou "
            f"{visto.passed_cases}/{visto.total_cases} casos.",
            f"✔ Well done — {exercicio.title} passed "
            f"{visto.passed_cases}/{visto.total_cases} cases.",
            f"✔ Bravo — {exercicio.title} a passé "
            f"{visto.passed_cases}/{visto.total_cases} cas."))))
        #: Not in an exam: there it is only the verdict, and the clock runs.
        for linha in linhas_de_aviso(
                exercicio.title, visto.sorted_findings(), canvas.width):
            canvas.raw(ctx.palette.amber(linha))
        por_ver = linhas_por_verificar(
            visto.sorted_unchecked(), canvas.width) if ajuda else []
        if por_ver:
            canvas.blank()
        for linha in por_ver:
            canvas.raw(ctx.palette.grey(linha))
        primeiro = (exercicio.explanation or "").strip().split("\n\n")[0]
        if primeiro and ajuda:
            canvas.blank().text(" ".join(primeiro.split()), indent="  ")
    else:
        relatorio.desenha(ctx, canvas, visto)
        fechada = ctx.fecha_a_ajuda if ajuda else None
        guia = correcao.orienta(ctx, exercicio) if ajuda and not fechada else None
        if fechada:
            canvas.blank().text(sem_pistas(fechada), indent="  ")
        if guia:
            _ajuda(ctx, canvas, exercicio, guia)
        canvas.blank().text(correcao.nao_mudou(exercicio) if igual else L(
            "Corrige os ficheiros e corrige outra vez.",
            "Fix the files and grade them again.",
            "Corrige les fichiers et corrige encore.")
            if respostas.tem_varios(exercicio) else L(
            f"Corrige `{alvo.name}` e corrige outra vez.",
            f"Fix `{alvo.name}` and grade it again.",
            f"Corrige `{alvo.name}` et corrige encore."), indent="  ")
    if de_fora:
        canvas.blank().text(de_fora, indent="  ")
    if not gravado:
        canvas.blank().text(correcao.nao_gravou(ctx.progress.path), indent="  ")
    canvas.blank()
    canvas.show(clear=False)
    return passou


def _ajuda(ctx, canvas, exercicio, guia: Guidance) -> None:
    """The hint, under what failed; and, once the solution can be seen, where.
    The last hint stays then: `guia` only has the ones not shown yet."""
    if not guia.hint and exercicio.hints:
        guia = replace(guia, hint=exercicio.hints[-1])
    if guia.hint:
        correcao.viu_a_pista(ctx, exercicio, guia)
        canvas.blank().text(L("**pista:** ", "**hint:** ",
                              "**indice :** ") + guia.hint, indent="  ")
    if guia.reveals_solution:
        abre, tecla = f"`ft42 shell {exercicio.id}`", keys.LETRAS[keys.Act.HINT]
        canvas.blank().text(correcao.ja_podes_ver(L(
            f"{abre}, e a tecla **{tecla}**", f"{abre}, and the **{tecla}** key",
            f"{abre}, et la touche **{tecla}**")), indent="  ")


def nao_conta(salta: str) -> str:
    """Under an answer that was not graded. `salta` is what skips it; an exam
    has no such thing."""
    dito = L("Não conta como tentativa.", "It does not count as an attempt.",
             "Cela ne compte pas comme tentative.")
    if not salta:
        return dito
    return dito + L(f" Podes saltar este exercício: {salta}.",
                    f" You can skip this exercise: {salta}.",
                    f" Tu peux passer cet exercice : {salta}.")


def _anuncia(ctx, sessao: respostas.Sessao, exercicio, conjunto: list,
             prova: Prova | None = None) -> None:
    canvas = ctx.canvas()
    da_sessao = prova is not None or exercicio.id == sessao.actual
    if prova is not None:
        restam, onde = int(prova.restam), f"{prova.nivel + 1}/{prova.total}"
        #: The end too: the line stays there, and the time left goes stale.
        cabeca = L(f"nível {onde}", f"level {onde}", f"niveau {onde}") \
            + f"  ·  ⏱ {restam // 60}:{restam % 60:02d}  ·  " \
            + L("acaba às ", "ends at ", "fin à ") + hora(prova.fim)
    elif not da_sessao:
        cabeca = exercicio.id
    else:
        feitos = sum(1 for e in conjunto if _resolvido(ctx, e))
        cabeca = f"{feitos}/{len(conjunto)}"
    canvas.title(f"{exercicio.title}  ·  {cabeca}")
    alvo = respostas.resposta(sessao.pasta, exercicio,
                              prova.respostas if prova else "rendu")
    #: Each path whole, on its own line: `entry` broke them at the hyphen of
    #: `ft42-rendu`, and half a path opens nothing in the other terminal.
    for nome, caminho in (
            (L("enunciado", "subject", "sujet"),
             sessao.pasta / "subject" / "subject.txt"),
            (L("resposta", "answer", "réponse"),
             respostas.onde_escrever(exercicio, alvo))):
        canvas.raw(f"  {ctx.palette.amber(nome)}  {shlex.quote(str(caminho))}")
    for nome, ha in respostas.como_estao(exercicio, alvo) \
            if respostas.tem_varios(exercicio) else ():
        canvas.raw(f"    {nome}  " + ctx.palette.grey(respostas.esta(ha)))
    if not da_sessao and sessao.actual:
        canvas.blank().text(_continua(sessao), indent="  ")
    canvas.blank()
    canvas.show(clear=False)


def _continua(sessao: respostas.Sessao) -> str:
    return L(f"A sessão de `ft42 drill` continua em `{sessao.actual}`.",
             f"The `ft42 drill` session is still at `{sessao.actual}`.",
             f"La session `ft42 drill` en est toujours à `{sessao.actual}`.")


def _do_rank(ctx, pasta: Path, rank: ranks.Rank) -> tuple[list[str], str]:
    """What this rank does not have here, and the command to go instead."""
    linhas = ranks.aviso(rank, ctx.lang).splitlines()
    if rank.lingua == "python":
        return [*linhas, ctx.t("rank.treina_python")], \
            respostas._comando("--track python", pasta)
    if rank.lingua:
        return linhas, respostas._comando(f"--rank {rank.numero}", pasta)
    return [*linhas, ctx.t("rank.so_o_mini_serv")], \
        f"ft42 shell {ranks.MINI_SERV}"


def _avisa_do_rank(ctx, pasta: Path, rank: ranks.Rank) -> None:
    canvas = ctx.canvas()
    canvas.blank()
    linhas, comando = _do_rank(ctx, pasta, rank)
    for linha in linhas:
        canvas.text(linha, indent="  ")
    #: Whole, on its own line: it is to be copied.
    canvas.raw("    " + ctx.palette.amber(comando))
    canvas.blank().show(clear=False)


def resolvidos(feitos: int, total: int) -> str:
    return f"{feitos}/{total} " + L("resolvidos", "solved", "résolus")


def completa() -> str:
    return L("Não há mais exercícios nesta sessão: está completa.",
             "There are no more exercises in this session: it is complete.",
             "Il n'y a plus d'exercices dans cette session : elle est "
             "complète.")


def _acabou(ctx) -> None:
    print(" " + ctx.palette.green(completa()))


# ---------------------------------------------------------------------------
#  The exam's words
# ---------------------------------------------------------------------------


def hora(quando: float) -> str:
    try:
        return time.strftime("%H:%M", time.localtime(quando))
    except (OverflowError, OSError, ValueError):
        return "?"  # `--minutes` with a dozen digits


def tempo(segundos: float) -> str:
    """`2h05`, `40 min`: the same in the three languages. Never zero."""
    minutos = max(1, int(segundos) // 60)
    horas, resto = divmod(minutos, 60)
    return f"{horas}h{resto:02d}" if horas else f"{minutos} min"


def _onde_e_falta(prova: Prova) -> tuple[str, str]:
    return f"{prova.nivel + 1}/{prova.total}", tempo(prova.restam)


def quanto_falta(prova: Prova) -> str:
    onde, falta = _onde_e_falta(prova)
    return L(f"nível {onde} · faltam {falta}", f"level {onde} · {falta} left",
             f"niveau {onde} · reste {falta}")


def estado(prova: Prova, largura: int) -> str:
    """The exam on one line: as much as fits, and always the level, the time
    left and the hour it ends, because the time left on a screen goes stale."""
    onde, falta, meio = *_onde_e_falta(prova), quanto_falta(prova)
    rank = L(f"exame do rank {prova.rank}", f"rank {prova.rank} exam",
             f"examen du rank {prova.rank}")
    fim = L("acaba às ", "ends at ", "fin à ") + hora(prova.fim)
    formas = [f"⏱ {rank} · {meio} · {fim}", f"⏱ {meio} · {fim}",
              f"⏱ {onde} · {falta} · {fim}"]
    return next((f for f in formas if len(f) <= largura), formas[-1])


def _titulo(ctx, eid: str) -> str:
    return ctx.by_id[eid].title if eid in ctx.by_id else eid


def _linhas(ctx, canvas, linhas) -> None:
    """A name and a path or a command, whole: it is to be copied."""
    largura = max(len(nome) for nome, _ in linhas)
    for nome, valor in linhas:
        canvas.raw(f"  {ctx.palette.amber(nome.ljust(largura))}  {valor}")


def escreve_o_resultado(ctx, canvas, prova: Prova) -> None:
    """How the exam went. No mark: nobody outside 42 knows how it is counted."""
    cor, feitos = ctx.palette, f"{prova.nivel}/{prova.total}"
    if prova.retirado:
        n = prova.nivel + 1
        canvas.raw(" " + cor.amber(cor.bold(L(
            "O exame não pode continuar, e a culpa não é tua.",
            "The exam cannot go on, and it is not your fault.",
            "L'examen ne peut pas continuer, et ce n'est pas ta faute."))))
        canvas.text(L(
            f"O ft42 mudou, e já não tem exercícios do nível {n}.",
            f"ft42 changed, and has no level {n} exercises any more.",
            f"ft42 a changé, et n'a plus d'exercices de niveau {n}."),
            indent="  ")
    elif prova.completo:
        canvas.raw(" " + cor.green(cor.bold(L(
            "✔ Exame completo.", "✔ Exam complete.", "✔ Examen terminé."))))
    elif prova.expirou:
        canvas.raw(" " + cor.red(cor.bold(L(
            "⏱ O tempo acabou.", "⏱ Time is up.",
            "⏱ Le temps est écoulé."))))
    else:
        canvas.raw(" " + cor.bold(L(
            "Terminaste o exame.", "You ended the exam.",
            "Tu as mis fin à l'examen.")))
    demorou = tempo((prova.acabou or prova.fim) - prova.inicio)
    canvas.text(L(f"Níveis passados: {feitos}, em {demorou}.",
                  f"Levels passed: {feitos}, in {demorou}.",
                  f"Niveaux réussis : {feitos}, en {demorou}."), indent="  ")
    if not prova.completo and not prova.retirado:
        onde = _titulo(ctx, prova.actual)
        canvas.text(L(f"Ficaste no nível {prova.nivel + 1}, em `{onde}`.",
                      f"You stopped at level {prova.nivel + 1}, at `{onde}`.",
                      f"Arrêt au niveau {prova.nivel + 1}, sur `{onde}`."),
                    indent="  ")


def _resultado(ctx, prova: Prova) -> int:
    """The same on the terminal, with what there is to do now. The exit code."""
    canvas = ctx.canvas()
    escreve_o_resultado(ctx, canvas, prova)
    outro = ((L("outro exame", "another exam", "autre examen"),
              respostas.comando_do_exame(prova.rank, prova.pasta)),) \
        if prova.rank in ctx.com_exame else ()
    _linhas(ctx, canvas, (
        (L("respostas", "answers", "réponses"),
         shlex.quote(str(prova.pasta / prova.respostas))),
        *outro,
        (L("treinar", "practise", "s'entraîner"),
         respostas._comando("", prova.pasta))))
    canvas.blank().show(clear=False)
    return _codigo(prova)


def _codigo(prova: Prova) -> int:
    """The exit code of an exam that is over. 1 is that the person failed."""
    return 0 if prova.completo else 2 if prova.retirado else 1


def para_voltar(pasta: Path) -> str:
    """What brings the person back to where they were, on closing ft42."""
    if pasta == trabalho.usual():
        return L("Para voltares: ft42, e enter.",
                 "To come back: ft42, and enter.",
                 "Pour revenir : ft42, puis entrée.")
    return L("Para voltares:", "To come back:", "Pour revenir :") \
        + "\n  " + respostas._comando("", pasta)


def despede(ctx) -> None:
    """What stays on the terminal after the screens close.

    An exam goes on with ft42 closed: it says how long is left, until when, and
    how to go back to it. If the time ran out and nobody saw it, how it ended.
    """
    prova = em_curso(ctx, ctx.pasta)
    if prova is not None and prova.parou:
        with suppress(OSError):
            prova.esgota()
        _resultado(ctx, prova)
        return
    ditos = [ctx.ao_sair, ctx.volta_com]
    if prova is not None:
        falta, fim = tempo(prova.restam), hora(prova.fim)
        #: Enter goes to the exam, and not to what was being practised.
        ditos[1:] = [
            L(f"O exame continua a contar: faltam {falta}, acaba às {fim}.",
              f"The exam is still running: {falta} left, it ends at {fim}.",
              f"L'examen continue : il reste {falta}, fin à {fim}."),
            L("Para voltares a ele: ft42, e enter.",
              "To go back to it: ft42, and enter.",
              "Pour y revenir : ft42, puis entrée.")
            if prova.pasta == trabalho.usual() else
            L("Para voltares a ele:", "To go back to it:", "Pour y revenir :")
            + "\n  " + respostas.comando_do_exame(prova.rank, prova.pasta)]
    for dito in filter(None, ditos):
        print(dito)


def _exame_continua(prova: Prova) -> str:
    falta, fim = tempo(prova.restam), hora(prova.fim)
    return L(
        f"O exame continua, e acaba às {fim}, daqui a {falta}. Para voltar:",
        f"The exam goes on, and ends at {fim}, {falta} from now. To come back:",
        f"L'examen continue, et finit à {fim}, dans {falta}. Pour y "
        "revenir :")


def _o_exame_continua(ctx, prova: Prova) -> None:
    """For whoever leaves it, or trains in the middle of it."""
    canvas = ctx.canvas()
    canvas.text(_exame_continua(prova), indent="  ")
    canvas.raw("    " + ctx.palette.amber(
        respostas.comando_do_exame(prova.rank, prova.pasta)))
    canvas.blank().show(clear=False)


def nao_se_salta() -> str:
    acaba = keys.LETRAS[keys.Act.FINISH]
    return L(
        "No exame não se salta: só passas ao nível seguinte quando este "
        f"passa. Para o terminar, escreve **{acaba}** no ecrã do exame.",
        "There is no skipping in an exam: you only reach the next level when "
        f"this one passes. To end it, type **{acaba}** on the exam's screen.",
        "On ne saute rien à l'examen : tu n'atteins le niveau suivant que si "
        f"celui-ci passe. Pour le terminer, écris **{acaba}** sur l'écran de "
        "l'examen.")


def sem_pistas(prova: Prova) -> str:
    """Why the training has no hints now, when they come back, and how to get
    to the exam: it may be in the other folder, where no menu here leads."""
    acaba = keys.LETRAS[keys.Act.FINISH]
    vai = respostas.comando_do_exame(prova.rank, prova.pasta)
    return L(
        "Tens um exame a decorrer: até ele acabar não há pistas nem soluções, "
        "nem no treino, para o ensaio valer. Voltam no fim do exame, ou se "
        f"escreveres **{acaba}** no ecrã dele, que `{vai}` abre. Treinar e "
        "corrigir continua a dar.",
        "You have an exam running: until it is over there are no hints or "
        "solutions, not even in practice, so that it is a real rehearsal. They "
        f"come back when the exam ends, or if you type **{acaba}** on its "
        f"screen, which `{vai}` opens. Practising and grading still work.",
        "Tu as un examen en cours : jusqu'à la fin, ni indices ni solutions, "
        "même à l'entraînement, pour que l'essai compte. Ils reviennent à la "
        f"fin de l'examen, ou si tu écris **{acaba}** sur son écran, "
        f"que `{vai}` ouvre. S'entraîner et corriger marche toujours.")


# ---------------------------------------------------------------------------
#  The command
# ---------------------------------------------------------------------------


def _modo_pedido(args) -> str | None:
    if getattr(args, "in_order", False):
        return "ordem"
    if args.exam:
        return "exame"
    if args.review:
        return "revisao"
    if args.weak:
        return "fraquezas"
    if args.random:
        return "aleatorio"
    return None


class _Corrida:
    """The running session: the current exercise and how you move to the next.

    `actual` can be one the session did not choose: `--grade` and `--watch`
    follow what is in `subject/`, which the menu also changes. That one is
    graded like the others, and does not move the session.

    With `prova`, it is the exam's: its folder, its levels, and no help. The
    session of the training is not touched.
    """

    def __init__(self, ctx, sessao: respostas.Sessao, conjunto: list, actual,
                 prova: Prova | None = None) -> None:
        self.ctx = ctx
        self.sessao = sessao
        self.conjunto = conjunto
        self.actual = actual
        self.prova = prova
        self.inicio = time.monotonic()
        self.pasta = getattr(ctx, "pasta", sessao.pasta)
        """ft42's folder when this began: `segue_a_pasta` compares."""
        self.por_gravar = False
        """This one passed in the exam, and only writing it down is missing."""
        self.ditos: list[str] | None = None
        """What there is to say, for a screen to show. Without it, printed."""

    @property
    def da_sessao(self) -> bool:
        return self.prova is None and self.actual.id == self.sessao.actual

    @property
    def alvo(self) -> Path:
        """Where the answer is: where the `subject.txt` in sight says."""
        if self.prova is not None:
            return respostas.resposta(self.sessao.pasta, self.actual,
                                      self.prova.respostas)
        visto = respostas.em_subject(self.sessao.pasta)
        if visto is not None and visto[0] == self.actual.id:
            return visto[1]
        return respostas.resposta(self.sessao.pasta, self.actual)

    def muda_para(self, exercicio) -> None:
        """The session moves to this exercise."""
        alvo = respostas.resposta(self.sessao.pasta, exercicio)
        if self.sessao.modo == "revisao" \
                and not respostas._ja_a_rever(self.ctx, self.sessao, exercicio):
            #: Before noting it down: cut in between, the next time finds no
            #: answer to put aside, instead of one that passes by itself.
            lado = respostas._comeca_do_zero(exercicio, alvo)
            if lado is not None:
                #: At once: what comes next writes, and the disk may be full.
                self._diz_onde_ficou(lado)
            if alvo.parent.is_dir():
                respostas.poe_os_iniciais(exercicio, alvo)
            self.sessao.revista, self.sessao.desde = exercicio.id, time.time()
        self.sessao.actual = exercicio.id
        self.sessao.guarda()
        self.abre(exercicio)

    def diz(self) -> str:
        """What was left to say, once."""
        ditos, self.ditos = self.ditos, []
        return "\n\n".join(ditos or ())

    def _diz_onde_ficou(self, lado: Path) -> None:
        if self.ditos is not None:
            self.ditos.append(L(
                f"Rever é fazer de novo. A tua resposta antiga está em `{lado}`.",
                f"Reviewing is doing it again. Your old answer is in `{lado}`.",
                f"Réviser, c'est refaire. Ton ancienne réponse est dans "
                f"`{lado}`."))
            return
        onde = shlex.quote(str(lado))
        print(" " + self.ctx.palette.amber(L(
            f"Rever é fazer de novo. A tua resposta antiga está em\n   {onde}",
            f"Reviewing is doing it again. Your old answer is in\n   {onde}",
            f"Réviser, c'est refaire. Ton ancienne réponse est dans\n   "
            f"{onde}")))

    def abre(self, exercicio) -> None:
        """Puts the exercise in `subject/`, if it is not there already."""
        if exercicio is not self.actual:
            self.actual = exercicio
            self.inicio = time.monotonic()
        pasta = self.sessao.pasta
        de = self.prova.respostas if self.prova else "rendu"
        if not respostas.preparado(pasta, exercicio,
                         respostas.resposta(pasta, exercicio, de)):
            onde = respostas.prepara(self.ctx, pasta, exercicio, de)
            if onde is not None and self.ditos is not None:
                self.ditos.append(respostas.guardada(onde))
            elif onde is not None:
                print(" " + self.ctx.palette.amber(respostas.guardada(onde)))

    def _muda_de_pasta(self) -> bool:
        """The answers may have changed folder in another terminal, and what
        was written from then on in the old one would not be seen again. Not
        with an exam running: then it does not change."""
        nova = getattr(self.ctx, "pasta", self.pasta)
        if nova == self.pasta:
            return False
        self.pasta = nova
        actual, self.sessao = self.sessao.actual, respostas.Sessao(nova)
        self.sessao.actual = self.sessao.actual or actual
        return True

    def segue_a_pasta(self) -> None:
        if self._muda_de_pasta():
            self.anuncia()

    def _rele(self) -> None:
        """The session may have moved on in another terminal (`--grade` in vim)."""
        disco, minha = respostas.Sessao(self.sessao.pasta), self.sessao
        if (disco.trilho, disco.rank, disco.modo) == (
                minha.trilho, minha.rank, minha.modo) \
                and _e_da_sessao(self.ctx, minha, self.conjunto,
                                 self.ctx.by_id.get(disco.actual)):
            minha.actual = disco.actual

    def segue_a_sessao(self):
        """The exercise the session is at, for a screen that is open on this
        one: `--grade` in vim may have moved it on."""
        self._muda_de_pasta()
        self._rele()
        onde = self.ctx.by_id.get(self.sessao.actual)
        if not _e_da_sessao(self.ctx, self.sessao, self.conjunto, onde):
            #: The session of another folder. This screen's goes on by itself.
            self.sessao.actual = self.actual.id
            return self.actual
        return onde

    def situacao(self) -> str:
        """`status`: how far the session is, on one line."""
        feitos = sum(1 for e in self.conjunto if _resolvido(self.ctx, e))
        rank = f" {self.sessao.rank}" if self.sessao.rank else ""
        modo = {"revisao": " · --review", "fraquezas": " · --weak",
                "aleatorio": " · --random"}.get(self.sessao.modo, "")
        return f"{self.sessao.trilho}{rank} · " \
            + resolvidos(feitos, len(self.conjunto)) + modo

    def anuncia(self) -> None:
        _anuncia(self.ctx, self.sessao, self.actual, self.conjunto, self.prova)

    def segue_o_exame(self, quando: float) -> bool:
        """The same, in the exam, which may also be over: then it says how it
        went, and returns False.

        `quando` is the hour of the gesture. That one counts, and not the hour
        at which ft42 gets to it.
        """
        pasta = self.sessao.pasta
        #: With the file deleted or broken, the exam is the one in memory.
        self.prova = em_curso(self.ctx, pasta) or Prova.le(pasta) or self.prova
        if not self.prova.a_tempo(quando) \
                or self.prova.actual not in self.ctx.by_id:
            #: With no space the result is shown all the same.
            with suppress(OSError):
                self.prova.esgota()
            _resultado(self.ctx, self.prova)
            return False
        antes = self.actual
        self.abre(self.ctx.by_id[self.prova.actual])
        if self.actual is not antes:
            self.anuncia()
        return True

    def segue_o_subject(self) -> bool:
        """Goes to the exercise in `subject/`. Whether it was another one."""
        pasta = self.sessao.pasta
        visto, prova = respostas.em_subject(pasta), Prova.le(pasta)
        if visto is None or visto[0] not in self.ctx.by_id:
            return False
        if prova is not None and not respostas.e_do_exame(pasta, prova):
            prova = None
        #: The same exercise can be open on both sides, with two answers.
        if visto[0] == self.actual.id and (prova and prova.respostas) == (
                self.prova and self.prova.respostas):
            return False
        self.prova = prova
        self._rele()
        self.actual = self.ctx.by_id[visto[0]]
        self.inicio = time.monotonic()
        return True

    def seguinte(self):
        """The one after this. `None` when there are no more."""
        if self.da_sessao:
            return proximo(self.ctx, self.sessao, self.conjunto,
                           depois_de=self.actual)
        return self.ctx.next_after(self.actual, so_em_ficheiro=True)

    def avanca(self, passou: bool) -> bool:
        """After grading: move to the next if it passed. False at the end."""
        if self.prova is not None:
            if passou:
                self.por_gravar = True
                self.prova.passa(self.actual.id)
                self.por_gravar = False
            #: Also when it failed: the time may have run out meanwhile.
            return self.segue_o_exame(time.time())
        if not passou:
            return True
        if not self.da_sessao:
            if self.sessao.actual:
                print(" " + _continua(self.sessao))
            return True
        seguinte = self.seguinte()
        if seguinte is None:
            self.sessao.guarda()
            _acabou(self.ctx)
            return False
        self.muda_para(seguinte)
        self.anuncia()
        return True

    def corrige(self) -> bool | None:
        return corrige(self.ctx, self.alvo, self.actual, self.inicio,
                       ajuda=self.prova is None)

    def queixa(self, erro: OSError) -> None:
        """A full disk, a folder that is not writable: the session stays, and
        the same command works again when there is space."""
        onde, porque = erro.filename, erro.strerror or erro
        self.ctx.canvas().text(self.ctx.palette.amber(L(
            f"Passou, mas não consegui gravar o exame em `{onde}`: {porque}. "
            "Liberta espaço e corrige outra vez.",
            f"It passed, but I could not save the exam in `{onde}`: {porque}. "
            "Free some space and grade it again.",
            f"C'est réussi, mais impossible d'enregistrer l'examen dans "
            f"`{onde}` : {porque}. Libère de la place et corrige encore.")
            if self.por_gravar else L(
            f"Não consegui usar {onde}: {porque}.",
            f"Could not use {onde}: {porque}.",
            f"Impossible d'utiliser {onde} : {porque}."))).show(clear=False)


def corrige_subject(ctx, pasta: Path, sessao: respostas.Sessao,
                    conjunto: list) -> int:
    """`--grade`: grades the exercise that `subject/` shows.

    It is what its `subject.txt` promises, whoever opened it. The session only
    moves on if the exercise is its own.
    """
    visto = respostas.em_subject(pasta)
    actual = ctx.by_id.get(visto[0] if visto else sessao.actual)
    if actual is None:
        print(" " + ctx.palette.amber(L(
            f"Não há nenhum exercício em {pasta / 'subject'}: `ft42 drill` "
            "abre um.",
            f"There is no exercise in {pasta / 'subject'}: `ft42 drill` opens "
            "one.",
            f"Il n'y a pas d'exercice dans {pasta / 'subject'} : `ft42 drill` "
            "en ouvre un.")))
        return 2
    corrida = _Corrida(ctx, sessao, conjunto, actual)
    passou = corrida.corrige()
    if passou:
        corrida.avanca(True)
    return 0 if passou else (2 if passou is None else 1)


def corrige_no_exame(corrida: _Corrida, chegou: float) -> int:
    """`--grade` in the exam. `chegou` is when it was asked."""
    if not corrida.segue_o_exame(chegou):
        return _codigo(corrida.prova)
    passou = corrida.corrige()
    if passou:
        try:
            corrida.avanca(True)
        except OSError as erro:
            corrida.queixa(erro)
            return 2  # it did not fail: it was not noted down
    return 0 if passou else (2 if passou is None else 1)


def _assinatura(exercicio, alvo: Path) -> tuple | None:
    """What changes when the answer is saved: the time of the last file saved,
    first. `None` while one of them is missing."""
    try:
        infos = [(alvo.parent / nome).stat() for nome in pedidos(exercicio)]
    except OSError:
        return None
    return (max(i.st_mtime_ns for i in infos),
            *((i.st_mtime_ns, i.st_size) for i in infos))


def _diz_o_que_falta(corrida: _Corrida, ditos: tuple) -> tuple:
    """With several files, `vigia` waits for all of them: it says which are
    missing, once for each change. Saving the first of three is no attempt."""
    if not respostas.tem_varios(corrida.actual):
        return ()
    faltam = tuple(nome for nome, ha in respostas.como_estao(
        corrida.actual, corrida.alvo) if not ha)
    if faltam and faltam != ditos:
        quais = ", ".join(faltam)
        print("  " + corrida.ctx.palette.grey(L(
            f"falta: {quais}. Corrijo quando houver todos.",
            f"missing: {quais}. I grade when they are all there.",
            f"manque : {quais}. Je corrige quand ils y sont tous.")),
            flush=True)
    return faltam


def vigia(corrida: _Corrida, pausa: float = 1.0,
          voltas: int | None = None) -> int:
    """Grades each time the answer changes. Ctrl-C exits.

    Only the modification time is looked at, with `stat`: no dependencies and no
    system services. It follows `subject/`: with another exercise opened there,
    that one's file is the one to watch.
    """
    ctx = corrida.ctx

    def assinatura():
        return _assinatura(corrida.actual, corrida.alvo)

    print("  " + ctx.palette.grey(L(
        "à espera que graves os ficheiros… (Ctrl-C para sair)",
        "waiting for you to save the files… (Ctrl-C to exit)",
        "en attente de l'enregistrement des fichiers… (Ctrl-C pour quitter)")
        if respostas.tem_varios(corrida.actual) else L(
        "à espera que graves o ficheiro… (Ctrl-C para sair)",
        "waiting for you to save the file… (Ctrl-C to exit)",
        "en attente de l'enregistrement du fichier… (Ctrl-C pour quitter)")))
    vista = assinatura()
    ditos, volta = _diz_o_que_falta(corrida, ()), 0
    try:
        while voltas is None or volta < voltas:
            volta += 1
            time.sleep(pausa)
            if corrida.por_gravar:
                #: Only the exam's file is missing. It was already said.
                with suppress(OSError):
                    if not corrida.avanca(True):
                        return 0
                    vista = assinatura()
                continue
            corrida.segue_a_pasta()
            if corrida.segue_o_subject():
                #: Another exercise is not a save: its file may be from
                #: yesterday. The wait starts again from what is there.
                vista = assinatura()
                corrida.anuncia()
                continue
            ditos = _diz_o_que_falta(corrida, ditos)
            alvo, agora = corrida.alvo, assinatura()
            gravou = agora is not None and agora != vista
            quando = time.time()
            if gravou:
                #: The hour of the save, and not the one at which it is seen;
                #: unless it is still to come, by the clock of a network folder.
                quando = min(quando, agora[0] / 1e9)
                vista = agora
            try:
                if corrida.prova is not None \
                        and not corrida.segue_o_exame(quando):
                    return 0
                if gravou and corrida.alvo == alvo \
                        and not corrida.avanca(bool(corrida.corrige())):
                    return 0
            except OSError as erro:
                corrida.queixa(erro)
            #: Only for another file: what was saved during the grading is
            #: still to be graded.
            if corrida.alvo != alvo:
                vista = assinatura()
    except KeyboardInterrupt:
        print()
        if corrida.prova is not None:
            _o_exame_continua(ctx, corrida.prova)
    return 0


def cmd_rendu(ctx, args) -> int:
    """`ft42 drill`. With `--grade`, 1 is «it failed»: what the system did not
    let ft42 read or write is 2, as when there is nothing to grade."""
    try:
        return _drill(ctx, args)
    except OSError as erro:
        if not args.grade or erro.filename is None:
            raise
        ctx.canvas().text(ctx.palette.amber(correcao.nao_abri(
            erro, Path(os.fsdecode(erro.filename))))).show(clear=False)
        return 2
    finally:
        #: It was for a screen, and none opened.
        if ctx.message:
            ctx.canvas().text(ctx.message, indent="  ").blank().show(
                clear=False)
            ctx.message = ""


def _para_o_ecra(ctx, *ditos: str) -> None:
    """Said under the first screen: printed, that screen would cover it."""
    ctx.message = "\n\n".join(filter(None, (ctx.message, *ditos)))


def _diz_do_rank(ctx, args, sessao: respostas.Sessao, nova: bool, em_c: bool,
                 do_rank: ranks.Rank | None) -> bool:
    """What there is to know of a rank whose exam is not in C. Whether there
    is nothing to practise in it."""
    if do_rank is None or do_rank.lingua == "c":
        return False
    uma_vez = args.grade or args.watch or args.status or args.next
    if do_rank.numero in ctx.com_exame:
        if not em_c or uma_vez and not args.status:
            return False
        rank = do_rank.numero
        dito = L(
            f"Este treino do rank {rank} começou em C, e acaba em C. Hoje o "
            f"exame é em Python: menu, Exames, Rank {rank}.",
            f"This rank {rank} practice began in C, and ends in C. The exam "
            f"is in Python today: menu, Exams, Rank {rank}.",
            f"Cet entraînement du rank {rank} a commencé en C, et finit en C. "
            f"L'examen est en Python aujourd'hui : menu, Examens, Rank {rank}.")
        if uma_vez:
            ctx.canvas().text(dito, indent="  ").blank().show(clear=False)
        else:
            _para_o_ecra(ctx, dito)
        return False
    #: With no language there is nothing to prepare: it does not start one. A
    #: session that already exists goes on.
    parado = nova and not do_rank.lingua
    if parado or args.status:
        _avisa_do_rank(ctx, sessao.pasta, do_rank)
    elif not uma_vez:
        linhas, comando = _do_rank(ctx, sessao.pasta, do_rank)
        _para_o_ecra(ctx, " ".join((*linhas, f"`{comando}`")))
    return parado


def _drill(ctx, args) -> int:
    ctx.dir = args.dir
    pasta = ctx.pasta
    if args.dir is None \
            and not (args.grade or args.watch or args.status or args.next):
        from .ui.definicoes import dois_sitios

        _para_o_ecra(ctx, dois_sitios())
    sessao = respostas.Sessao(pasta)
    escolheu = bool(args.track or args.rank or _modo_pedido(args))
    uma_vez = args.grade or args.watch or args.status or args.next
    prova = Prova.le(pasta)
    no_exame = args.exam or (
        not escolheu and prova is not None
        and respostas.e_do_exame(pasta, prova)
        #: After it is over, plain `ft42 drill` goes back to the training.
        and (prova.a_decorrer or uma_vez))
    #: The exam's own screen says it, and what is printed here goes under it.
    acabou = "" if no_exame and not uma_vez else sessao.deixa_o_exame()
    if acabou and not uma_vez:
        _para_o_ecra(ctx, acabou)
    elif acabou:
        ctx.canvas().text(acabou, indent="  ").blank().show(clear=False)
    if no_exame:
        return _exame(ctx, args, sessao)

    trilho = args.track or sessao.trilho or "exame"
    rank = _normaliza_rank(args.rank or (sessao.rank if trilho == "exame"
                                         else "") or "02")
    if trilho != "exame":
        rank = ""
    em_c = trilho == "exame" and _acaba_em_c(ctx, sessao, rank)
    conjunto = _conjunto(ctx, trilho, rank, sessao.actual if em_c else "")

    visto = respostas.em_subject(pasta)
    if uma_vez and not escolheu \
            and visto is not None and visto[0] in ctx.by_id \
            and visto[0] != sessao.actual:
        #: Nobody asked for a track or a mode, and what is in `subject/` was
        #: opened from the menu: it is what the person has in front of them.
        return _faz(ctx, args, _Corrida(ctx, sessao, conjunto,
                                        ctx.by_id[visto[0]]))
    if not conjunto:
        codigo = _nao_ha(ctx, trilho, rank)
        return 2 if args.grade else codigo

    pedido = _modo_pedido(args)
    nova = (trilho, rank) != (sessao.trilho, sessao.rank) \
        or (pedido is not None and pedido != sessao.modo)
    do_rank = ranks.do(rank)
    if rank in ctx.com_exame and ranks.antigo(sessao.actual) and not em_c:
        nova = True  # the C of this rank is all done: Python, in order
    if _diz_do_rank(ctx, args, sessao, nova, em_c, do_rank):
        return 2 if args.grade else 1
    sessao.trilho, sessao.rank = trilho, rank
    if args.minutes is not None:
        #: Without `--exam` the clock does not exist: ignoring it silently made
        #: one believe they were practising against the clock.
        dito = L(
            "--minutes só conta com --exam; esta sessão não tem relógio.",
            "--minutes only counts with --exam; this session has no clock.",
            "--minutes ne compte qu'avec --exam ; cette session n'a pas de "
            "chrono.")
        if uma_vez:
            print("  " + ctx.palette.amber(dito))
        else:
            _para_o_ecra(ctx, dito)
    if nova:
        sessao.modo = pedido or "ordem"
        sessao.revista, sessao.desde = "", 0

    actual = None if nova else ctx.by_id.get(sessao.actual)
    #: `--grade` alone grades what is there, and opens nothing.
    revendo = sessao.modo == "revisao" and (escolheu or not uma_vez)
    if actual is not None and revendo:
        if not sessao.revista and respostas._mexida(ctx, sessao, actual):
            sessao.revista, sessao.desde = actual.id, time.time()
        #: What passed is not under review: another one, from scratch.
        if not respostas._ja_a_rever(ctx, sessao, actual):
            actual = None
    if not _e_da_sessao(ctx, sessao, conjunto, actual) \
            or not uma_vez and actual.id == ctx.no_exame():
        actual = proximo(ctx, sessao, conjunto)
    elif not uma_vez and not revendo and _resolvido(ctx, actual):
        #: Solved from the menu. With nothing after it, it opens all the same.
        seguinte = proximo(ctx, sessao, conjunto, depois_de=actual)
        if seguinte is None:
            _para_o_ecra(ctx, completa())
        actual = seguinte or actual
    if actual is None:
        if sessao.modo == "revisao":
            print(" " + L(
                f"Nada para rever: volta depois de resolveres exercícios há "
                f"mais de {DIAS_REVISAO} dias.",
                f"Nothing to review: come back once you have exercises "
                f"solved more than {DIAS_REVISAO} days ago.",
                f"Rien à revoir : reviens quand tu auras des exercices "
                f"résolus il y a plus de {DIAS_REVISAO} jours."))
        elif sessao.modo == "fraquezas":
            print(" " + L(
                "Ainda não há falhas suficientes para saber onde custa mais.",
                "There are not enough failures yet to know what is hardest.",
                "Pas encore assez d'échecs pour savoir ce qui coûte le "
                "plus."))
        else:
            _acabou(ctx)
        #: With `--grade`, 0 is «it passed», and nothing was graded.
        return 2 if args.grade else 0

    corrida = _Corrida(ctx, sessao, conjunto, actual)
    if not uma_vez:
        corrida.ditos = []
    if nova or sessao.actual != actual.id \
            or not respostas.preparado(pasta, actual) \
            or revendo and not respostas._ja_a_rever(ctx, sessao, actual):
        corrida.muda_para(actual)
    else:
        sessao.guarda()

    prova = ctx.prova
    a_meio = prova is not None
    if uma_vez:
        if a_meio and args.status:
            _o_exame_continua(ctx, prova)
        return _faz(ctx, args, corrida)
    if a_meio:
        comando = respostas.comando_do_exame(prova.rank, prova.pasta)
        _para_o_ecra(ctx, f"{_exame_continua(prova)} `{comando}`")
    _para_o_ecra(ctx, corrida.diz())
    return _abre_a_sessao(ctx, corrida, not getattr(args, "no_clear", False))


def _abre_a_sessao(ctx, corrida: _Corrida, clear: bool) -> int:
    """The session's exercise, where the menu would open it: going back leads
    to its rank or its track, and to the menu."""
    from . import app
    from .ui import screens
    from .ui.temas import do_trilho

    trilho, rank = corrida.sessao.trilho, corrida.sessao.rank
    titulo = {nome: titulo for nome, titulo, _ in app.TRACK_SPECS}
    return app.run(ctx, screens.Home(), clear, (
        screens.EcraRank(rank) if ranks.do(rank)
        else do_trilho(ctx, trilho, titulo.get(trilho, trilho)),
        screens.ExercicioDaSessao(corrida)))


def da_sessao(ctx, exercicio) -> _Corrida | None:
    """The session, if this is the exercise it is at: carrying on with it is
    carrying on with what `--review` or `--random` asked for."""
    sessao = respostas.Sessao(ctx.pasta)
    if sessao.era_exame or sessao.actual != exercicio.id \
            or exercicio.id == ctx.no_exame():
        return None
    conjunto = _conjunto(ctx, sessao.trilho or "exame",
                         _normaliza_rank(sessao.rank), sessao.actual)
    if not _e_da_sessao(ctx, sessao, conjunto, exercicio):
        return None
    corrida = _Corrida(ctx, sessao, conjunto, exercicio)
    corrida.ditos = []
    return corrida


def _nao_ha(ctx, trilho: str, rank: str) -> int:
    if trilho != "exame":
        ctx.canvas().text(ctx.palette.amber(L(
            f"O trilho {trilho} ainda não tem exercícios que se respondam num "
            f"ficheiro. Os outros fazem-se em `ft42 {trilho}`.",
            f"The {trilho} track has no exercises answered in a file yet. The "
            f"others are in `ft42 {trilho}`.",
            f"La piste {trilho} n'a pas encore d'exercices qui se répondent "
            f"dans un fichier. Les autres sont dans `ft42 {trilho}`."))).show(
            clear=False)
        return 1
    print(" " + ctx.palette.red(L(
        f"não há exercícios do rank {rank}",
        f"there are no rank {rank} exercises",
        f"il n'y a pas d'exercices du rank {rank}")))
    return 1


def _exame(ctx, args, sessao: respostas.Sessao) -> int:
    """`--exam`, and whatever is asked while `subject/` is the exam's."""
    pasta = sessao.pasta
    #: When it was asked: loading ft42 may take longer than what is left.
    chegou = getattr(args, "chegou", None) or time.time()
    if args.exam and args.track not in (None, "exame"):
        quais = ", ".join(sorted(ctx.com_exame))
        print(" " + ctx.palette.red(L(
            f"não há exame de {args.track}: só do rank {quais}",
            f"there is no {args.track} exam: only the rank {quais} one",
            f"il n'y a pas d'examen de {args.track} : seulement celui du "
            f"rank {quais}")))
        return 2 if args.grade else 1
    prova = em_curso(ctx, pasta, chegou if args.grade else None)
    if prova is None and not args.exam:
        return _resultado(ctx, Prova.le(pasta))
    uma_vez = args.grade or args.watch or args.status or args.next
    if prova is not None and prova.retirado and (uma_vez or not args.exam):
        with suppress(OSError):
            prova.esgota()
        return _resultado(ctx, prova)
    rank = _normaliza_rank(args.rank or (prova.rank if prova else None))
    do_rank = ranks.do(rank)
    if prova is None or prova.rank != rank:
        if do_rank is None:
            codigo = _nao_ha(ctx, "exame", rank)
            return 2 if args.grade else codigo
        if rank not in ctx.com_exame:
            _avisa_do_rank(ctx, pasta, do_rank)
            return 2 if args.grade else 1
    if args.next:
        ctx.canvas().text(nao_se_salta(), indent="  ").blank().show(
            clear=False)
        return 1
    if not (args.grade or args.watch or args.status) \
            and (args.exam or not prova.expirou):
        return abre_o_exame(ctx, rank, args.minutes,
                            clear=not getattr(args, "no_clear", False),
                            pergunta=args.exam)
    if prova is None and not args.watch:
        #: Asking how it is going must not start a clock.
        canvas = ctx.canvas().text(L(
            "Não há nenhum exame a decorrer. Para começares um:",
            "There is no exam running. To start one:",
            "Aucun examen en cours. Pour en commencer un :"), indent="  ")
        canvas.raw("    " + ctx.palette.amber(
            respostas.comando_do_exame(rank, pasta)))
        canvas.blank().show(clear=False)
        return 2 if args.grade else 1
    if prova is None:
        prova = Prova.comeca(ctx, pasta, rank,
                             args.minutes or do_rank.minutos)
    elif args.minutes is not None and not prova.expirou:
        #: Resuming keeps the clock, as leaving and coming back must not buy
        #: time. What was wrong was not saying so.
        ctx.canvas().text(ctx.palette.amber(L(
            "Já tens um exame a decorrer: --minutes não muda o tempo dele.",
            "You already have an exam running: --minutes does not change its "
            "time.",
            "Tu as déjà un examen en cours : --minutes ne change pas son "
            "temps.")), indent="  ").blank().show(clear=False)
    corrida = _Corrida(
        ctx, sessao, _conjunto(ctx, sessao.trilho or "exame",
                               _normaliza_rank(sessao.rank), sessao.actual),
        ctx.by_id[prova.actual], prova)
    if args.grade:
        return corrige_no_exame(corrida, chegou)
    if not corrida.segue_o_exame(time.time()):
        return _codigo(corrida.prova)
    corrida.anuncia()
    return vigia(corrida) if args.watch else 0


def abre_o_exame(ctx, rank: str, minutos: int | None, clear: bool,
                 pergunta: bool = True) -> int:
    """Opens the exam's screens, where the menu would: going back and to the
    menu lead somewhere. Without `pergunta`, straight to the exercise it is at."""
    from . import app
    from .ui import screens

    prova = ctx.prova
    return app.run(ctx, screens.Home(), clear, (
        *((screens.EcraRank(rank),) if ranks.do(rank) else ()),
        screens.AntesDoExame(rank, minutos) if pergunta or prova is None
        else screens.abre(ctx, ctx.by_id[prova.actual])))


def _faz(ctx, args, corrida: _Corrida) -> int:
    """What is done once and exits: `--status`, `--next`, `--grade`, `--watch`."""
    sessao, conjunto = corrida.sessao, corrida.conjunto
    if args.next:
        seguinte = corrida.seguinte()
        if seguinte is None:
            print(" " + L("Não há outro por resolver.",
                          "There is no other one left to solve.",
                          "Il n'en reste pas d'autre à résoudre."))
            return 0
        (corrida.muda_para if corrida.da_sessao else corrida.abre)(seguinte)
    if args.grade:
        return corrige_subject(ctx, sessao.pasta, sessao, conjunto)
    corrida.anuncia()
    return vigia(corrida) if args.watch else 0
