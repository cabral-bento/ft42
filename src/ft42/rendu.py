"""`ft42 drill`: practise like the examshell, with the files in a folder.

Writing a C program inside ft42's screen is not practical: there is no editor,
and each attempt starts over from scratch. The examshell solves this with two
folders, and that is what this mode does:

    ~/ft42-rendu/
        subject/                 the current exercise: subject.txt and the files
                                 the statement gives (main.c, headers)
        rendu/<exercício>/       where the answer is written — in vim, in VS Code,
                                 whatever
        .sessao.json             where you are, to resume

The folder is **permanent**: what is written in `rendu/` is never deleted.
Whoever fails fixes what is missing, instead of rewriting everything; whoever
leaves and comes back tomorrow carries on where they were.

Grading (`grademe`, or just enter) compiles and runs the answer against the
reference, like the rest of ft42 — cases, allowed functions, sanitizer. Pass:
congratulations, the explanation, and the next exercise appears in `subject/`.
Fail: what was expected and what came, and the same exercise stays waiting.

The modes say **which** exercise comes next:

- in order (default), or at random with `--random`;
- `--exam`: like the real exam — one exercise drawn per level, you only go up
  when you pass, and with a clock (`--minutes`, 180 by default);
- `--review`: the ones already solved some days ago, starting with the ones
  that cost most — it is what fixes what was learned;
- `--weak`: undone exercises from the concepts you fail most.

`--watch` grades by itself every time the file is saved in the editor, and
`--grade` grades once and exits (`:!ft42 drill --grade` in vim).
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import time
from pathlib import Path

from .core.idioma import L

#: Where the folder lives when no other is given.
PASTA = Path.home() / "ft42-rendu"

#: The tracks done in a file. Shell is answered with a command, and for that
#: the exercise's screen already serves.
TRILHOS = ("exame", "make", "python")

#: After how many days a solved exercise comes back in review.
DIAS_REVISAO = 3

#: The length of exam mode, like that of the real exam.
MINUTOS_EXAME = 180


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
    p.add_argument("--track", choices=TRILHOS, default=None,
                   help=L("o trilho: exame (por omissão), make ou python",
                          "the track: exame (default), make or python",
                          "la piste : exame (par défaut), make ou python"))
    p.add_argument("--dir", type=Path, default=None,
                   help=L(f"a pasta da sessão (por omissão {PASTA})",
                          f"the session folder (default {PASTA})",
                          f"le dossier de la session (par défaut {PASTA})"))
    modo = p.add_mutually_exclusive_group()
    modo.add_argument("--in-order", action="store_true",
                      help=L("volta à ordem normal, depois de --random, "
                             "--exam, --review ou --weak",
                             "back to the normal order, after --random, "
                             "--exam, --review or --weak",
                             "revient à l'ordre normal, après --random, "
                             "--exam, --review ou --weak"))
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


class Sessao:
    """What is in `.sessao.json`: the track, the mode and where you are."""

    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        self.ficheiro = pasta / ".sessao.json"
        dados = {}
        if self.ficheiro.exists():
            try:
                dados = json.loads(self.ficheiro.read_text())
            except (OSError, ValueError):
                dados = {}
        #: A hand-edited file (or one from another version) can be valid JSON
        #: with the wrong shape: what is not understood goes back to the start.
        if not isinstance(dados, dict):
            dados = {}

        def texto(chave: str, omissao: str = "") -> str:
            valor = dados.get(chave, omissao)
            return valor if isinstance(valor, str) else omissao

        def numero(chave: str, tipo):
            try:
                return tipo(dados.get(chave, 0))
            except (TypeError, ValueError):
                return tipo(0)

        self.trilho: str = texto("trilho")
        self.rank: str = texto("rank")
        self.actual: str = texto("actual")
        self.modo: str = texto("modo", "ordem")
        self.nivel: int = max(0, numero("nivel", int))
        """In exam mode, which level you are on (index)."""
        self.fim: float = numero("fim", float)
        """In exam mode, when the time runs out (epoch). 0 = no clock."""

    def guarda(self) -> None:
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.ficheiro.write_text(json.dumps({
            "trilho": self.trilho, "rank": self.rank, "actual": self.actual,
            "modo": self.modo, "nivel": self.nivel, "fim": self.fim,
        }, indent=1) + "\n")

    @property
    def restam(self) -> float | None:
        """Seconds until the time runs out, or `None` with no clock."""
        return self.fim - time.time() if self.fim else None


def _normaliza_rank(rank: str | None) -> str:
    rank = (rank or "02").strip()
    return f"{int(rank):02d}" if rank.isdecimal() else rank


def _conjunto(ctx, trilho: str, rank: str) -> list:
    if trilho == "exame":
        return [e for e in ctx.exame if e.id.startswith(f"exame/{rank}")]
    return list(ctx.track(trilho))


def _nome(exercicio) -> str:
    """The folder's name in `rendu/`: the exam's, as in the examshell."""
    if exercicio.id.startswith("exame/"):
        return exercicio.title
    return exercicio.id.replace("/", "-")


def _nivel(exercicio) -> int:
    nivel = exercicio.level
    return int(getattr(nivel, "value", nivel))


def _niveis(conjunto: list) -> list[int]:
    return sorted({_nivel(e) for e in conjunto})


def _resolvido(ctx, exercicio) -> bool:
    return ctx.progress.stats(exercicio.id).solved


def proximo(ctx, sessao: Sessao, conjunto: list, depois_de=None):
    """The next exercise, according to the mode. `None` when there are no more."""
    fora = {depois_de.id} if depois_de is not None else set()

    if sessao.modo == "exame":
        niveis = _niveis(conjunto)
        if sessao.nivel >= len(niveis):
            return None
        deste = [e for e in conjunto if _nivel(e) == niveis[sessao.nivel]
                 and e.id not in fora]
        por_fazer = [e for e in deste if not _resolvido(ctx, e)]
        escolha = por_fazer or deste
        return random.choice(escolha) if escolha else None

    if sessao.modo == "revisao":
        limite = time.time() - DIAS_REVISAO * 86400
        candidatos = []
        for e in conjunto:
            quando = ctx.progress.last_pass(e.id)
            if quando is not None and quando < limite and e.id not in fora:
                stats = ctx.progress.stats(e.id)
                candidatos.append((-stats.failures, quando, e.id, e))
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
    if not por_fazer:
        return None
    if sessao.modo == "aleatorio":
        return random.choice(por_fazer)
    if depois_de is not None:
        seguintes = [e for e in por_fazer if e.id > depois_de.id]
        if seguintes:
            return seguintes[0]
    return por_fazer[0]


# ---------------------------------------------------------------------------
#  The folders
# ---------------------------------------------------------------------------


def resposta(pasta: Path, exercicio) -> Path:
    return pasta / "rendu" / _nome(exercicio) / exercicio.filename


def preparado(pasta: Path, exercicio) -> bool:
    """Whether `subject/` is this exercise's.

    The menu and `ft42 drill` share the folder: opening an exam from the menu in
    the middle of a session changes `subject/`, and resuming has to notice.
    """
    try:
        texto = (pasta / "subject" / "subject.txt").read_text(errors="replace")
    except OSError:
        return False
    return f"/{_nome(exercicio)}/{exercicio.filename}\n" in texto


def prepara(ctx, pasta: Path, exercicio) -> Path:
    """Puts the exercise in `subject/` and creates the answer folder.

    `subject/` is remade for each exercise; `rendu/` is never deleted. When the
    exercise carries a starter file (the broken code of `broken_gnl`), it goes
    into the answer — only if there is nothing there yet.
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
    rodape.append(L("Para corrigir: `grademe` na sessão, ou `ft42 drill "
                    "--grade`.",
                    "To grade: `grademe` in the session, or `ft42 drill "
                    "--grade`.",
                    "Pour corriger : `grademe` dans la session, ou `ft42 "
                    "drill --grade`."))
    (subject / "subject.txt").write_text(
        f"{exercicio.title}\n\n{exercicio.statement.strip()}\n"
        + "\n".join(rodape) + "\n")
    for nome, conteudo in (getattr(exercicio, "given", None) or {}).items():
        destino = subject / nome
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    partida = getattr(exercicio, "starter", "")
    if partida and not alvo.exists():
        alvo.write_text(partida if partida.endswith("\n") else partida + "\n")
    return alvo


# ---------------------------------------------------------------------------
#  Grading
# ---------------------------------------------------------------------------


def _tempo_acabou(ctx, sessao: Sessao) -> bool:
    restam = sessao.restam
    if restam is None or restam > 0:
        return False
    print(" " + ctx.palette.red(ctx.palette.bold(L(
        "⏱ O tempo acabou. No exame real seria o fim; aqui, o que fizeste "
        "ficou guardado.",
        "⏱ Time is up. In the real exam this would be the end; here, what "
        "you did is saved.",
        "⏱ Le temps est écoulé. À l'examen ce serait la fin ; ici, ce que tu "
        "as fait est enregistré."))))
    return True


def corrige(ctx, pasta: Path, exercicio, inicio: float) -> bool | None:
    """Grades the answer that is in `rendu/`. `None` if it does not exist yet."""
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


def _anuncia(ctx, sessao: Sessao, exercicio, conjunto: list) -> None:
    canvas = ctx.canvas()
    if sessao.modo == "exame":
        niveis = _niveis(conjunto)
        cabeca = L(f"nível {sessao.nivel + 1}/{len(niveis)}",
                   f"level {sessao.nivel + 1}/{len(niveis)}",
                   f"niveau {sessao.nivel + 1}/{len(niveis)}")
    else:
        feitos = sum(1 for e in conjunto if _resolvido(ctx, e))
        cabeca = f"{feitos}/{len(conjunto)}"
    restam = sessao.restam
    if restam is not None:
        cabeca += f"  ·  ⏱ {max(0, int(restam)) // 60}:" \
                  f"{max(0, int(restam)) % 60:02d}"
    canvas.title(f"{exercicio.title}  ·  {cabeca}")
    canvas.entry(L("enunciado", "subject", "sujet"),
                 str(sessao.pasta / "subject" / "subject.txt"))
    canvas.entry(L("resposta", "answer", "réponse"),
                 str(resposta(sessao.pasta, exercicio)))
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


def _acabou(ctx) -> None:
    print(" " + ctx.palette.green(L(
        "Não há mais exercícios nesta sessão: está completa.",
        "There are no more exercises in this session: it is complete.",
        "Il n'y a plus d'exercices dans cette session : elle est "
        "complète.")))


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
    """The running session: the current exercise and how you move to the next."""

    def __init__(self, ctx, sessao: Sessao, conjunto: list, actual) -> None:
        self.ctx = ctx
        self.sessao = sessao
        self.conjunto = conjunto
        self.actual = actual
        self.inicio = time.monotonic()
        self.expirou = False
        """The exam time ran out (and the warning was already given)."""

    def muda_para(self, exercicio) -> None:
        self.actual = exercicio
        self.sessao.actual = exercicio.id
        self.sessao.guarda()
        prepara(self.ctx, self.sessao.pasta, exercicio)
        self.inicio = time.monotonic()

    def avanca(self, passou: bool) -> bool:
        """After grading: move to the next if it passed. False at the end."""
        if not passou:
            return True
        if self.sessao.modo == "exame":
            self.sessao.nivel += 1
        seguinte = proximo(self.ctx, self.sessao, self.conjunto,
                           depois_de=self.actual)
        if seguinte is None:
            self.sessao.guarda()
            _acabou(self.ctx)
            return False
        self.muda_para(seguinte)
        _anuncia(self.ctx, self.sessao, self.actual, self.conjunto)
        return True

    def corrige(self) -> bool | None:
        if _tempo_acabou(self.ctx, self.sessao):
            self.expirou = True
            return False
        return corrige(self.ctx, self.sessao.pasta, self.actual, self.inicio)


def vigia(corrida: _Corrida, pausa: float = 1.0,
          voltas: int | None = None) -> int:
    """Grades each time the answer file changes. Ctrl-C exits.

    Only the modification time is looked at, with `stat`: no dependencies and no
    system services.
    """
    ctx = corrida.ctx

    def assinatura():
        alvo = resposta(corrida.sessao.pasta, corrida.actual)
        try:
            info = alvo.stat()
        except OSError:
            return None
        return (info.st_mtime_ns, info.st_size)

    print("  " + ctx.palette.grey(L(
        "à espera que graves o ficheiro… (Ctrl-C para sair)",
        "waiting for you to save the file… (Ctrl-C to exit)",
        "en attente de l'enregistrement du fichier… (Ctrl-C pour quitter)")))
    vista = assinatura()
    volta = 0
    try:
        while voltas is None or volta < voltas:
            volta += 1
            time.sleep(pausa)
            agora = assinatura()
            if agora is None or agora == vista:
                continue
            vista = agora
            passou = corrida.corrige()
            if corrida.expirou or not corrida.avanca(bool(passou)):
                return 0
            vista = assinatura()
    except KeyboardInterrupt:
        print()
    return 0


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

    pedido = _modo_pedido(args)
    nova = (trilho, rank) != (sessao.trilho, sessao.rank) \
        or (pedido is not None and pedido != sessao.modo)
    acabado = sessao.modo == "exame" and (
        (sessao.restam is not None and sessao.restam <= 0)
        or sessao.nivel >= len(_niveis(conjunto)))
    if pedido == "exame" and acabado:
        #: Asking `--exam` with the previous one finished (on time or on
        #: levels) starts another; without this, the clock stayed at zero forever.
        nova = True
    elif acabado and not nova and (
            not args.status or sessao.nivel >= len(_niveis(conjunto))):
        #: With every level passed there is no exercise to show: `--status`
        #: said «level 3/2».
        if sessao.nivel >= len(_niveis(conjunto)):
            _acabou(ctx)
        else:
            _tempo_acabou(ctx, sessao)
        print("  " + ctx.palette.grey(L(
            "`ft42 drill --exam` começa outro exame; `--in-order` volta ao "
            "treino normal.",
            "`ft42 drill --exam` starts another exam; `--in-order` goes back "
            "to normal practice.",
            "`ft42 drill --exam` lance un autre examen ; `--in-order` revient "
            "à l'entraînement normal.")))
        return 0 if sessao.nivel >= len(_niveis(conjunto)) else 1
    sessao.trilho, sessao.rank = trilho, rank
    if args.minutes is not None and pedido != "exame":
        #: Without `--exam` the clock does not exist: ignoring it silently made
        #: one believe they were practising against the clock.
        print("  " + ctx.palette.amber(L(
            "--minutes só conta com --exam; esta sessão não tem relógio.",
            "--minutes only counts with --exam; this session has no clock.",
            "--minutes ne compte qu'avec --exam ; cette session n'a pas de "
            "chrono.")))
    elif args.minutes is not None and not nova:
        #: Resuming keeps the clock, as leaving and coming back must not buy
        #: time. What was wrong was not saying so.
        print("  " + ctx.palette.amber(L(
            "Já tens um exame a decorrer: --minutes não muda o tempo dele. "
            "Para começar outro, corre `ft42 drill --in-order --status` e "
            "volta a `ft42 exam`.",
            "You already have an exam running: --minutes does not change its "
            "time. To start another, run `ft42 drill --in-order --status` and "
            "come back to `ft42 exam`.",
            "Tu as déjà un examen en cours : --minutes ne change pas son "
            "temps. Pour en commencer un autre, lance `ft42 drill --in-order "
            "--status` puis reviens à `ft42 exam`.")))
    if nova:
        sessao.modo = pedido or "ordem"
        sessao.nivel = 0
        sessao.fim = 0
        if sessao.modo == "exame":
            minutos = args.minutes or MINUTOS_EXAME
            sessao.fim = time.time() + minutos * 60

    actual = None if nova else ctx.by_id.get(sessao.actual)
    if actual is None or actual not in conjunto:
        actual = proximo(ctx, sessao, conjunto)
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
        return 0

    corrida = _Corrida(ctx, sessao, conjunto, actual)
    if nova or sessao.actual != actual.id \
            or not preparado(pasta, actual):
        corrida.muda_para(actual)
    else:
        sessao.guarda()

    if args.status:
        _anuncia(ctx, sessao, actual, conjunto)
        return 0

    if args.next:
        seguinte = proximo(ctx, sessao, conjunto, depois_de=actual)
        if seguinte is None:
            print(" " + L("Não há outro por resolver.",
                          "There is no other one left to solve.",
                          "Il n'en reste pas d'autre à résoudre."))
            return 0
        corrida.muda_para(seguinte)
        _anuncia(ctx, sessao, seguinte, conjunto)
        return 0

    if args.grade:
        passou = corrida.corrige()
        if passou:
            corrida.avanca(True)
        return 0 if passou else (2 if passou is None else 1)

    _anuncia(ctx, sessao, actual, conjunto)
    if args.watch:
        return vigia(corrida)

    # The interactive session, like the examshell's.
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
            passou = corrida.corrige()
            if corrida.expirou or not corrida.avanca(bool(passou)):
                return 0
            continue
        if linha in ("n", "next", "seguinte"):
            seguinte = proximo(ctx, sessao, conjunto,
                               depois_de=corrida.actual)
            if seguinte is not None:
                corrida.muda_para(seguinte)
            _anuncia(ctx, sessao, corrida.actual, conjunto)
            continue
        if linha in ("s", "subject", "enunciado"):
            print((pasta / "subject" / "subject.txt").read_text())
            continue
        if linha == "status":
            _anuncia(ctx, sessao, corrida.actual, conjunto)
            continue
        _ajuda(ctx)
