"""`ft42 rendu`: praticar como no examshell, com os ficheiros numa pasta.

Escrever um programa de C dentro do ecrã do ft42 não é prático: não há editor,
e cada tentativa recomeça do zero. O examshell resolve isto com duas pastas, e
é isso que este modo faz:

    ~/ft42-rendu/
        subject/                 o exercício actual: subject.txt e os ficheiros
                                 que o enunciado dá (main.c, headers)
        rendu/<exercício>/       onde se escreve a resposta — no vim, no VS Code,
                                 no que for
        .sessao.json             onde se vai, para retomar

A pasta é **permanente**: o que se escreve em `rendu/` nunca é apagado. Quem
falha corrige o que falta, em vez de reescrever tudo; quem sai e volta amanhã
continua onde estava.

Corrigir (`grademe`, ou só enter) compila e corre a resposta contra a
referência, como o resto do ft42 — casos, funções permitidas, sanitizer. Passa:
parabéns, a explicação, e o exercício seguinte aparece em `subject/`. Falha: o
que se esperava e o que veio, e o mesmo exercício fica à espera.

`ft42 rendu --grade` corrige uma vez e sai, com o código de saída a dizer se
passou: dá para usar de dentro do editor (`:!ft42 rendu --grade` no vim).
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import time
from pathlib import Path

from .core.idioma import L

#: Onde fica a pasta quando não se diz outra.
PASTA = Path.home() / "ft42-rendu"

#: Os trilhos que se fazem num ficheiro. O shell responde-se com um comando,
#: e para isso o ecrã do exercício já serve.
TRILHOS = ("exame", "make", "python")


def add_parser(subparsers) -> argparse.ArgumentParser:
    p = subparsers.add_parser(
        "rendu",
        help=L("praticar como no examshell: o exercício numa pasta, a "
               "resposta no teu editor",
               "practise like the examshell: the exercise in a folder, the "
               "answer in your editor",
               "s'entraîner comme dans l'examshell : l'exercice dans un "
               "dossier, la réponse dans ton éditeur"),
    )
    p.add_argument("--rank", default=None,
                   help=L("o rank do exame (02 a 06; por omissão 02)",
                          "the exam rank (02 to 06; 02 by default)",
                          "le rank d'examen (02 à 06 ; 02 par défaut)"))
    p.add_argument("--track", choices=TRILHOS, default=None,
                   help=L("o trilho: exame (por omissão), make ou python",
                          "the track: exame (default), make or python",
                          "la piste : exame (par défaut), make ou python"))
    p.add_argument("--dir", type=Path, default=None,
                   help=L(f"a pasta da sessão (por omissão {PASTA})",
                          f"the session folder (default {PASTA})",
                          f"le dossier de la session (par défaut {PASTA})"))
    p.add_argument("--random", action="store_true",
                   help=L("o próximo exercício ao acaso, como no exame real",
                          "pick the next exercise at random, like the real "
                          "exam",
                          "l'exercice suivant au hasard, comme à l'examen"))
    accao = p.add_mutually_exclusive_group()
    accao.add_argument("--grade", action="store_true",
                       help=L("corrige uma vez e sai (0 passou, 1 falhou)",
                              "grade once and exit (0 passed, 1 failed)",
                              "corrige une fois et quitte (0 réussi, 1 "
                              "échoué)"))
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
#  A sessão
# ---------------------------------------------------------------------------


class Sessao:
    """O que está em `.sessao.json`: o trilho, o rank e o exercício actual."""

    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        self.ficheiro = pasta / ".sessao.json"
        dados = {}
        if self.ficheiro.exists():
            try:
                dados = json.loads(self.ficheiro.read_text())
            except (OSError, ValueError):
                dados = {}
        self.trilho: str = dados.get("trilho", "")
        self.rank: str = dados.get("rank", "")
        self.actual: str = dados.get("actual", "")
        self.aleatorio: bool = dados.get("aleatorio", False)

    def guarda(self) -> None:
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.ficheiro.write_text(json.dumps({
            "trilho": self.trilho, "rank": self.rank,
            "actual": self.actual, "aleatorio": self.aleatorio,
        }, indent=1) + "\n")


def _normaliza_rank(rank: str | None) -> str:
    rank = (rank or "02").strip()
    return f"{int(rank):02d}" if rank.isdigit() else rank


def _conjunto(ctx, trilho: str, rank: str) -> list:
    if trilho == "exame":
        return [e for e in ctx.exame if e.id.startswith(f"exame/{rank}")]
    return list(ctx.track(trilho))


def _nome(exercicio) -> str:
    """O nome da pasta em `rendu/`: o do exame, como no examshell."""
    if exercicio.id.startswith("exame/"):
        return exercicio.title
    return exercicio.id.replace("/", "-")


def _escolhe(ctx, conjunto: list, depois_de=None, aleatorio=False):
    """O próximo por resolver: a seguir ao actual, ou ao acaso."""
    por_fazer = [e for e in conjunto if not ctx.progress.stats(e.id).solved
                 and (depois_de is None or e.id != depois_de.id)]
    if not por_fazer:
        return None
    if aleatorio:
        return random.choice(por_fazer)
    if depois_de is not None:
        seguintes = [e for e in por_fazer if e.id > depois_de.id]
        if seguintes:
            return seguintes[0]
    return por_fazer[0]


# ---------------------------------------------------------------------------
#  As pastas
# ---------------------------------------------------------------------------


def resposta(pasta: Path, exercicio) -> Path:
    return pasta / "rendu" / _nome(exercicio) / exercicio.filename


def prepara(ctx, pasta: Path, exercicio) -> Path:
    """Põe o exercício em `subject/` e cria a pasta da resposta.

    `subject/` é refeito a cada exercício; `rendu/` nunca se apaga.
    """
    subject = pasta / "subject"
    shutil.rmtree(subject, ignore_errors=True)
    subject.mkdir(parents=True)
    alvo = resposta(pasta, exercicio)
    rodape = [
        "",
        "-" * 80,
        L(f"Escreve a resposta em: {alvo}",
          f"Write your answer in: {alvo}",
          f"Écris ta réponse dans : {alvo}"),
    ]
    permitidas = getattr(exercicio, "allowed", None)
    if permitidas:
        rodape.append(L("Funções permitidas: ", "Allowed functions: ",
                        "Fonctions autorisées : ") + ", ".join(permitidas))
    rodape.append(L("Para corrigir: `grademe` na sessão, ou `ft42 rendu "
                    "--grade`.",
                    "To grade: `grademe` in the session, or `ft42 rendu "
                    "--grade`.",
                    "Pour corriger : `grademe` dans la session, ou `ft42 "
                    "rendu --grade`."))
    (subject / "subject.txt").write_text(
        f"{exercicio.title}\n\n{exercicio.statement.strip()}\n"
        + "\n".join(rodape) + "\n")
    for nome, conteudo in (getattr(exercicio, "given", None) or {}).items():
        destino = subject / nome
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    return alvo


# ---------------------------------------------------------------------------
#  Corrigir
# ---------------------------------------------------------------------------


def corrige(ctx, pasta: Path, exercicio, inicio: float) -> bool | None:
    """Corrige a resposta que está em `rendu/`. `None` se ainda não existe."""
    from .core.shellex import guidance_for
    from .ui import screens

    alvo = resposta(pasta, exercicio)
    if not alvo.is_file():
        print(" " + ctx.palette.amber(L(
            f"Ainda não há resposta: cria {alvo}",
            f"There is no answer yet: create {alvo}",
            f"Pas encore de réponse : crée {alvo}")))
        return None
    codigo = alvo.read_text(errors="replace")
    relatorio = ctx.runner_for(exercicio).check(codigo)
    passou = relatorio.resolvido
    ctx.progress.record(exercicio.id, passed=passou,
                        seconds=time.monotonic() - inicio)
    canvas = ctx.canvas()
    if passou:
        ctx.learner.record_pass(exercicio.id)
        canvas.raw(" " + ctx.palette.green(ctx.palette.bold(L(
            f"✔ Parabéns — {exercicio.title} passou "
            f"{relatorio.passed_cases}/{relatorio.total_cases} casos.",
            f"✔ Well done — {exercicio.title} passed "
            f"{relatorio.passed_cases}/{relatorio.total_cases} cases.",
            f"✔ Bravo — {exercicio.title} a passé "
            f"{relatorio.passed_cases}/{relatorio.total_cases} cas."))))
        primeiro = (exercicio.explanation or "").strip().split("\n\n")[0]
        if primeiro:
            canvas.blank().text(" ".join(primeiro.split()), indent="  ")
    else:
        screens._draw_report(ctx, canvas, relatorio)
        guia = guidance_for(exercicio, ctx.progress)
        if guia.hint:
            canvas.blank().text(L("**pista:** ", "**hint:** ",
                                  "**indice :** ") + guia.hint, indent="  ")
        canvas.blank().text(L(
            f"Corrige `{alvo.name}` e volta a correr `grademe`.",
            f"Fix `{alvo.name}` and run `grademe` again.",
            f"Corrige `{alvo.name}` et relance `grademe`."), indent="  ")
    canvas.blank()
    canvas.show(clear=False)
    return passou


def _anuncia(ctx, pasta: Path, exercicio, conjunto: list) -> None:
    feitos = sum(1 for e in conjunto if ctx.progress.stats(e.id).solved)
    canvas = ctx.canvas()
    canvas.title(f"{exercicio.title}  ·  {feitos}/{len(conjunto)}")
    canvas.entry(L("enunciado", "subject", "sujet"),
                 str(pasta / "subject" / "subject.txt"))
    canvas.entry(L("resposta", "answer", "réponse"),
                 str(resposta(pasta, exercicio)))
    canvas.blank()
    canvas.show(clear=False)


def _ajuda(ctx) -> None:
    canvas = ctx.canvas()
    canvas.text(ctx.palette.grey(L(
        "grademe (ou enter) corrige · subject mostra o enunciado · next salta "
        "· status · quit sai",
        "grademe (or enter) grades · subject shows the statement · next skips "
        "· status · quit exits",
        "grademe (ou entrée) corrige · subject affiche l'énoncé · next passe "
        "· status · quit quitte")), indent="  ")
    canvas.show(clear=False)


# ---------------------------------------------------------------------------
#  O comando
# ---------------------------------------------------------------------------


def cmd_rendu(ctx, args) -> int:
    pasta = (args.dir or PASTA).expanduser()
    sessao = Sessao(pasta)
    trilho = args.track or sessao.trilho or "exame"
    rank = _normaliza_rank(args.rank or (sessao.rank if trilho == "exame"
                                         else "") or "02")
    if trilho != "exame":
        rank = ""
    conjunto = _conjunto(ctx, trilho, rank)
    if not conjunto:
        print(" " + ctx.palette.red(L(
            f"não há exercícios do rank {rank}",
            f"there are no rank {rank} exercises",
            f"il n'y a pas d'exercices du rank {rank}")))
        return 1

    nova = (trilho, rank) != (sessao.trilho, sessao.rank)
    sessao.trilho, sessao.rank = trilho, rank
    if args.random:
        sessao.aleatorio = True
    actual = None if nova else ctx.by_id.get(sessao.actual)
    if actual is None or actual not in conjunto:
        actual = _escolhe(ctx, conjunto, aleatorio=sessao.aleatorio)
    if actual is None:
        print(" " + ctx.palette.green(L(
            "Resolveste todos os exercícios desta sessão.",
            "You have solved every exercise in this session.",
            "Tu as résolu tous les exercices de cette session.")))
        return 0

    def muda_para(exercicio) -> None:
        sessao.actual = exercicio.id
        sessao.guarda()
        prepara(ctx, pasta, exercicio)

    if nova or sessao.actual != actual.id \
            or not (pasta / "subject" / "subject.txt").exists():
        muda_para(actual)

    if args.status:
        _anuncia(ctx, pasta, actual, conjunto)
        return 0

    if args.next:
        seguinte = _escolhe(ctx, conjunto, depois_de=actual,
                            aleatorio=sessao.aleatorio)
        if seguinte is None:
            print(" " + L("Não há outro por resolver.",
                          "There is no other one left to solve.",
                          "Il n'en reste pas d'autre à résoudre."))
            return 0
        muda_para(seguinte)
        _anuncia(ctx, pasta, seguinte, conjunto)
        return 0

    inicio = time.monotonic()
    if args.grade:
        passou = corrige(ctx, pasta, actual, inicio)
        if passou:
            seguinte = _escolhe(ctx, conjunto, depois_de=actual,
                                aleatorio=sessao.aleatorio)
            if seguinte is not None:
                muda_para(seguinte)
                _anuncia(ctx, pasta, seguinte, conjunto)
        return 0 if passou else (2 if passou is None else 1)

    # A sessão interactiva, como a do examshell.
    _anuncia(ctx, pasta, actual, conjunto)
    _ajuda(ctx)
    while True:
        try:
            linha = input("  rendu> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if linha in ("q", "quit", "exit", "sair"):
            return 0
        if linha in ("", "g", "grademe", "grade"):
            if corrige(ctx, pasta, actual, inicio):
                seguinte = _escolhe(ctx, conjunto, depois_de=actual,
                                    aleatorio=sessao.aleatorio)
                if seguinte is None:
                    print(" " + ctx.palette.green(L(
                        "E era o último: a sessão está completa.",
                        "And that was the last one: the session is complete.",
                        "Et c'était le dernier : la session est complète.")))
                    return 0
                actual = seguinte
                muda_para(actual)
                inicio = time.monotonic()
                _anuncia(ctx, pasta, actual, conjunto)
            continue
        if linha in ("n", "next", "seguinte"):
            seguinte = _escolhe(ctx, conjunto, depois_de=actual,
                                aleatorio=sessao.aleatorio)
            if seguinte is not None:
                actual = seguinte
                muda_para(actual)
                inicio = time.monotonic()
            _anuncia(ctx, pasta, actual, conjunto)
            continue
        if linha in ("s", "subject", "enunciado"):
            print((pasta / "subject" / "subject.txt").read_text())
            continue
        if linha in ("status",):
            _anuncia(ctx, pasta, actual, conjunto)
            continue
        _ajuda(ctx)
