"""The screens.

They all inherit from `nav.Base` and implement the same signature: which keys
they add, what they draw, and what they do with a key. None reads from the
keyboard nor handles the keys of `keys.GLOBAL` — that is the loop's, once only.

No letter is written here: a sentence that names a key asks `keys.LETRAS`.
"""

from __future__ import annotations

import dataclasses
import itertools
import os
import re
import shlex
import textwrap
import time
from contextlib import suppress
from pathlib import Path

from .. import rendu, trabalho
from ..core import jail, ranks
from ..core.gravar import NaoSeLe, le, le_texto
from ..core.idioma import L
from ..core.curriculum import Level
from ..core.verdict import Report
from ..prova import Prova, em_curso
from . import keys, nav, terminal
from .keys import LETRAS, Act
from .paginate import Page
from .screen import (
    Canvas, display_width, inline, linhas_por_verificar, reflow,
    torna_visivel, truncate)


# ===========================================================================
#  The first question: the language
# ===========================================================================


class Language(nav.Base):
    """The first thing the tool asks a newcomer.

    The library exists in three languages and the choice was hidden in two
    places: a command (`ft42 language fr`) and, later, a key inside the library.
    Whoever opens the tool for the first time knows neither of the two, and
    reads everything in the language someone decided for them.

    So this screen is the first, once only: after choosing, it is swapped for
    the menu (`nav.replace`) so as not to stay under it — otherwise going to
    the menu came back here forever. It is changed again in Settings.

    The label is in the three languages on purpose: whoever needs this screen is
    precisely whoever may not read the first one.
    """

    crumb = "crumb.lingua"

    def __init__(self, primeira: bool = False) -> None:
        self.primeira = primeira

    def draw(self, ctx, canvas: Canvas) -> None:
        from ..core.library import LANG_NAMES, LANGS

        canvas.label("escolhe a língua · choose your language · choisis ta langue")
        paginas = [c for c in ctx.curriculum.concepts if ctx.library.has(c)]
        cobertura = ctx.library.coverage(paginas)
        rows = []
        for number, code in enumerate(LANGS, 1):
            feitas, total = cobertura[code]
            activa = code == ctx.lang
            rows.append((
                ctx.palette.green("•") if activa else ctx.palette.grey("·"),
                str(number), LANG_NAMES.get(code, code),
                ctx.t("lingua.paginas", feitas=feitas, total=total)
                + (" · " + ctx.t("lingua.activa") if activa else ""),
                not activa,
            ))
        canvas.options(rows)
        canvas.blank()
        canvas.text(
            "Escreve o número · type the number · écris le numéro",
            indent="  ",
        )
        canvas.blank()
        #: Honesty: the statements are in Portuguese. Promising three languages
        #: for everything and delivering one is worse than saying what there is.
        #: It comes in the active language — the first time, the default, English.
        canvas.text(ctx.t("lingua.nota"), indent="  ")

    def on_key(self, ctx, action):
        from ..core.library import LANG_NAMES, LANGS

        if isinstance(action, int):
            if not 1 <= action <= len(LANGS):
                return nav.stay(ctx.t("lingua.fora"))
            code = LANGS[action - 1]
            ctx.set_lang(code)
            nome = LANG_NAMES.get(code, code)
            aviso = ctx.t("lingua.escolhida", nome=nome)
            if self.primeira:
                return nav.replace(Home(), aviso)
            return nav.Step(nav.Outcome.POP, None, aviso)
        if action is keys.Act.DEFAULT:
            #: Enter without choosing: keeps the one already set — the first
            #: time, English. Whoever just wants to start should not have to decide this.
            if self.primeira:
                return nav.replace(Home())
            return nav.POP
        return nav.STAY


class Aspecto(nav.Base):
    """Choose the look. Two of them, and the difference shows on the screen itself.

    The terminal's font is not ours — the emulator chooses it. What this tool
    chooses is what it draws with it: the rules, the arrows, the status marks
    and the logo.
    """

    crumb = "crumb.aspecto"

    def draw(self, ctx, canvas: Canvas) -> None:
        from .tema import NOMES, rotulo

        canvas.logo()
        canvas.label(ctx.t("aspecto.titulo"))
        rows = []
        for numero, nome in enumerate(NOMES, 1):
            detalhe = ctx.t(f"aspecto.{nome}")
            marca = (ctx.palette.green("•") if nome == ctx.tema.nome
                     else ctx.palette.grey("·"))
            rows.append((marca, str(numero), rotulo(nome), detalhe, False))
        canvas.options(rows)
        canvas.blank()
        canvas.text(ctx.t("aspecto.nota"), indent="  ")

    def on_key(self, ctx, action):
        from .tema import NOMES, rotulo

        if isinstance(action, int):
            if not 1 <= action <= len(NOMES):
                return nav.stay(L("Esse número não está na lista.", "That number is not on the list.", "Ce numéro n'est pas dans la liste."))
            nome = NOMES[action - 1]
            ctx.set_tema(nome)
            nome = rotulo(nome)
            return nav.Step(nav.Outcome.POP, None, L(f"Aspecto: {nome}.", f"Look: {nome}.", f"Apparence : {nome}."))
        if action is keys.Act.DEFAULT:
            return nav.POP
        return nav.STAY


# ===========================================================================
#  Home
# ===========================================================================


#: Tracks still to be built. They appear in the menu on purpose: hiding what is
#: missing makes the tool look smaller than it is and leaves the person not
#: knowing what is coming.
#:
#: It is empty: the projects stopped being to-be-built when the five contracts
#: were ready, and the menu kept saying they were missing. The list stays here
#: because the next thing to announce enters it again.
PLANNED: list[tuple[str, str, str]] = []


class Home(nav.Base):
    """The home screen is a menu of choices, not the next exercise.

    The first version opened with «next» and **one** exercise. That exercise is
    always the first unlocked one of the lowest level — shell — and so whoever
    opened the tool saw shell and nothing else. The question was exactly that:
    «why does it only show me shell?». The honest answer was: because the home
    screen decided for you and hid the other six paths behind a key you could
    not see.

    Now the home screen is the list of what there is to do — the tracks, the
    library, the projects, progress — and the next exercise is **one** of the
    options, on enter, for whoever wants to carry on without thinking. Choosing
    is not an extra; it is the first thing the tool should ask.
    """

    crumb = "crumb.inicio"

    def __init__(self) -> None:
        self.page: Page | None = None
        self.perguntou = False

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.continuar_onde"),)

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def entra(self, ctx) -> nav.Step:
        """Asks what there is to ask about the folder: once each time ft42 is
        opened, and not on every return to the menu."""
        from .definicoes import ao_abrir

        if self.perguntou:
            return nav.STAY
        self.perguntou = True
        return ao_abrir(ctx)

    def _rows(self, ctx) -> list:
        """The options: key, title, detail, ready.

        Derived from `TRACK_SPECS` and the installed content. A new track enters
        the menu by adding a line there, not by touching here.
        """
        from ..app import TRACK_SPECS
        from ..core.project import load_subjects

        rows = []
        #: The path comes first because it is the question asked on opening:
        #: «where am I and what do I do now». The tracks are its raw material.
        onde = ctx.onde_estou()
        if onde is not None:
            plano = ctx.caminho(onde)
            detalhe = (f"{ctx.t('percurso.milestone')} "
                       f"{onde.milestone:02d} · {onde.etiqueta} · "
                       f"{plano.resolvidos(ctx.progress)}/"
                       f"{plano.total_exercicios}")
            rows.append(("path", ctx.t("menu.percurso"), detalhe, True))
        for name, title, detail in TRACK_SPECS:
            items = ctx.track(name)
            solved = sum(1 for e in items if ctx.progress.stats(e.id).solved)
            rows.append((name, ctx.t(title),
                         f"{solved}/{len(items)} · {ctx.t(detail)}", True))

        paginas = [c for c in ctx.curriculum.concepts if ctx.library.has(c)]
        feitas, total = ctx.library.coverage(paginas)[ctx.lang]
        rows.append((
            "biblioteca", ctx.t("menu.biblioteca"),
            ctx.t("menu.detalhe.biblioteca", feitas=feitas, total=total), True,
        ))
        rows.append((
            "projetos", ctx.t("menu.projetos"),
            ctx.t("menu.detalhe.projetos", quantos=len(load_subjects())), True,
        ))
        rows.append((
            "progresso", ctx.t("menu.progresso"),
            ctx.t("menu.detalhe.progresso"), True,
        ))
        rows.append((
            "definicoes", ctx.t("menu.definicoes"),
            ctx.t("menu.detalhe.definicoes"), True,
        ))
        rows += [(k, t, d, False) for k, t, d in PLANNED]
        return rows

    def draw(self, ctx, canvas: Canvas) -> None:
        if self.page is None:
            self.page = Page(self._rows(ctx))
        else:
            self.page.replace(self._rows(ctx))

        canvas.logo()
        #: The guided path, for whoever does not want to choose: enter carries
        #: on from where it left off. On top, because at the bottom a terminal
        #: of 24 lines cut it, and enter did not say what it opened.
        nxt, prova = ctx.para_continuar(), ctx.prova
        if prova is not None:
            #: Its clock goes on: before anything else there is to do here.
            canvas.entry("enter", f"{ctx.t('tecla.voltar_ao_exame')} — "
                                  f"**{nxt.title}** · "
                                  f"{rendu.quanto_falta(prova)}")
            canvas.blank()
        elif nxt is not None:
            canvas.entry("enter", f"{ctx.t('tecla.continuar_onde')} — "
                                  f"**{nxt.title}** `{nxt.id}`")
            marca = ranks.marca(nxt.id, ctx.lang)
            if marca:
                #: On its own line: at 80 columns the wrap split it in two.
                canvas.entry(" " * len("enter"), marca)
            canvas.blank()
        canvas.label(ctx.t("menu.titulo"))
        rows = []
        for number, (chave, title, detail, ready) in enumerate(
            self.page.visible, 1
        ):
            #: In the `nerd` theme the mark is the track's icon; in the plain
            #: one it is a dot. The icon says what the line is before the title is read.
            icone = ctx.tema.icones.get(chave, "")
            if icone:
                mark = (ctx.palette.amber(icone) if ready
                        else ctx.palette.grey(icone))
            else:
                mark = (ctx.palette.green("•") if ready
                        else ctx.palette.grey("·"))
            rows.append((mark, str(number), title,
                         detail if ready
                         else f"{detail} · {ctx.t('menu.por_construir')}",
                         not ready))
        canvas.options(rows)

        canvas.blank()
        canvas.text(ctx.t("menu.ajuda"), indent="  ")

        done = total_conceitos = 0
        for _, (d, t) in ctx.curriculum.progress_by_level(
            ctx.learner.mastered
        ).items():
            done += d
            total_conceitos += t
        resolvidos = ctx.progress.summary()["exercises_solved"]
        canvas.blank()
        canvas.segments([
            f"{ctx.t('menu.conceitos')}: **{done}/{total_conceitos}**",
            f"{ctx.t('menu.resolvidos')}: **{resolvidos}/{ctx.total}**",
        ])

    def on_key(self, ctx, action):
        from .definicoes import Definicoes

        if self.page is None:
            self.page = Page(self._rows(ctx))
        if isinstance(action, int):
            chosen = self.page.pick(action)
            if chosen is None:
                return nav.stay(L("Esse número não está na lista.", "That number is not on the list.", "Ce numéro n'est pas dans la liste."))
            name, title, _, ready = chosen
            if not ready:
                return nav.stay(L(f"O trilho {title} ainda não existe.", f"The {title} track does not exist yet."))
            if name == "path":
                return nav.push(Percurso())
            if name == "exame":
                return nav.push(Exames())
            if name == "biblioteca":
                return nav.push(LibraryIndex())
            if name == "projetos":
                return nav.push(Projects())
            if name == "progresso":
                return nav.push(ProgressScreen())
            if name == "definicoes":
                return nav.push(Definicoes())
            return nav.push(Track(name, title))
        if action is keys.Act.DEFAULT:
            nxt = ctx.para_continuar()
            if nxt is None:
                return nav.stay(L(
                    "Resolveste tudo o que está destrancado. Escolhe um número "
                    "para ires a outro trilho, ou à biblioteca.",
                    "You have solved everything that is open. Pick a number "
                    "to go to another track, or to the library.",
                    "Tu as résolu tout ce qui est ouvert. Choisis un numéro "
                    "pour aller à une autre piste, ou à la bibliothèque."))
            corrida = rendu.da_sessao(ctx, nxt)
            return nav.push(abre(ctx, nxt) if corrida is None
                            else ExercicioDaSessao(corrida))
        if action is keys.Act.NEXT_PAGE:
            self.page.next()
            return nav.STAY
        if action is keys.Act.PREV_PAGE:
            self.page.prev()
            return nav.STAY
        return nav.STAY


# ===========================================================================
#  Shell track
# ===========================================================================

FILTERS = [
    (("todos", "all", "tous"), lambda ctx, e: True),
    (("por fazer", "to do", "à faire"), lambda ctx, e: not ctx.progress.stats(e.id).solved),
    (("falhados", "failed", "ratés"),
     lambda ctx, e: ctx.progress.stats(e.id).failures > 0),
    (("feitos", "done", "faits"), lambda ctx, e: ctx.progress.stats(e.id).solved),
]


class Track(nav.Base):
    """A track's list. It serves any pack without knowing which it is."""

    def __init__(self, name: str = "shell", title: str = "shell") -> None:
        self.name = name
        self.crumb = title.lower()
        self.filter = 0
        self.page: Page | None = None

    def extra_keys(self):
        return (
            keys.Key("", keys.Act.DEFAULT, "tecla.continuar"),
            keys.tecla(Act.FILTER, "tecla.filtro"),
        )

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def _refresh(self, ctx) -> None:
        name, keep = FILTERS[self.filter]
        items = [e for e in ctx.track(self.name) if keep(ctx, e)]
        if self.page is None:
            self.page = Page(items)
        else:
            self.page.replace(items)

    def draw(self, ctx, canvas: Canvas) -> None:
        self._refresh(ctx)
        name = L(*FILTERS[self.filter][0])
        canvas.raw(f" {ctx.palette.grey(L('filtro:', 'filter:', 'filtre :'))} "
                   f"{ctx.palette.bold(name)}"
                   f"   {ctx.palette.grey(self.page.caption)}")
        canvas.blank()

        rows = []
        level = None
        for number, exercise in enumerate(self.page.visible, 1):
            if exercise.level != level:
                level = exercise.level
                rows.append(("", "", ctx.palette.grey(
                    L("— nível", "— level", "— niveau")
                    + f" {level.value}, {nivel_rotulo(level)}")))
            locked = not ctx.learner.can_do(exercise.id)
            title = (ctx.palette.grey(exercise.title) if locked
                     else exercise.title)
            rows += _linhas_do(ctx, exercise, str(number), title)
        canvas.rows(rows)

        if not self.page.visible:
            canvas.blank().text(L(
                f"Nada com este filtro. **{LETRAS[Act.FILTER]}** muda-o.",
                f"Nothing with this filter. **{LETRAS[Act.FILTER]}** changes "
                "it.",
                f"Rien avec ce filtre. **{LETRAS[Act.FILTER]}** le change."),
                indent="  ")

        #: The legend of the marks. The `↑` replaced the padlock: nothing is
        #: locked, and a padlock said otherwise.
        canvas.blank()
        canvas.segments([
            L("*✔ feito*", "*✔ done*", "*✔ fait*"),
            L("*… tentado*", "*… tried*", "*… essayé*"),
            L("*↑ acima de onde estás*", "*↑ above where you are*",
              "*↑ au-dessus de ton niveau*"),
            L("*nada está trancado*", "*nothing is locked*",
              "*rien n'est verrouillé*"),
        ])

    def on_key(self, ctx, action):
        self._refresh(ctx)
        if isinstance(action, int):
            exercise = self.page.pick(action)
            if exercise is None:
                return nav.stay(L("Esse número não está nesta página.", "That number is not on this page.", "Ce numéro n'est pas sur cette page."))
            #: Nothing is locked. Entering an exercise above the level is a
            #: legitimate choice; the warning goes inside it.
            return nav.push(abre(ctx, exercise))
        if action is keys.Act.DEFAULT:
            nxt = ctx.para_continuar(self.name)
            if nxt is None:
                return nav.stay(L(
                    "Já resolveste tudo o que está destrancado aqui.",
                    "You have already solved everything open here.",
                    "Tu as déjà résolu tout ce qui est ouvert ici."))
            self.page.focus(nxt)
            return nav.push(abre(ctx, nxt))
        if action is Act.FILTER:
            self.filter = (self.filter + 1) % len(FILTERS)
            self.page.index = 0
            return nav.STAY
        if action is keys.Act.NEXT_PAGE:
            self.page.next()
            return nav.STAY
        if action is keys.Act.PREV_PAGE:
            self.page.prev()
            return nav.STAY
        return nav.STAY


# ===========================================================================
#  Exams
# ===========================================================================


class Exames(nav.Base):
    """The ranks: the person comes for one, and not for a list of all."""

    crumb = "crumb.exames"

    def draw(self, ctx, canvas: Canvas) -> None:
        canvas.label(ctx.t("rank.qual"))
        rows = []
        for n, rank in enumerate(ranks.RANKS, 1):
            ids = rank.fila or [e.id for e in
                                ctx.track(f"exame/{rank.numero}")]
            detalhe = ctx.t(
                "rank.detalhe." + ("exame" if rank.exame
                                   else rank.lingua or "nenhuma"),
                feitos=sum(ctx.progress.stats(i).solved for i in ids),
                total=len(ids))
            rows.append((ctx.palette.green("•"), str(n),
                         f"Rank {rank.numero}", detalhe, False))
        canvas.options(rows)

    def on_key(self, ctx, action):
        if not isinstance(action, int):
            return nav.STAY
        if not 0 < action <= len(ranks.RANKS):
            return nav.stay(ctx.t("lingua.fora"))
        return nav.push(EcraRank(ranks.RANKS[action - 1].numero))


class EcraRank(nav.Base):
    """What ft42 has for one rank. Practising is first, and is what enter does.

    Rank 06 offers nothing: whoever trained there would believe it is an exam
    they are getting ready for.
    """

    def __init__(self, numero: str) -> None:
        self.rank = ranks.do(numero)
        self.crumb = f"rank {numero}"

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.treinar"),) \
            if self.rank.lingua else ()

    def _seguinte(self, ctx):
        """What «Practise» opens."""
        if self.rank.fila:
            return ctx.para_continuar("python", self.rank.fila)
        return ctx.para_continuar(f"exame/{self.rank.numero}")

    def _opcoes(self, ctx) -> list:
        """Title, detail and what each one does, in the order they show."""
        rank = self.rank
        if not rank.lingua:
            return []
        seguinte = self._seguinte(ctx)
        treino = (ctx.t("rank.a_seguir", titulo=seguinte.title) if seguinte
                  else ctx.t("rank.tudo_feito"))
        total = len(ctx.track(f"exame/{rank.numero}"))
        if rank.fila:
            return [
                (ctx.t("rank.treinar_python"), treino, self._treina),
                (ctx.t("rank.lista_antiga"),
                 ctx.t("rank.da_lista_antiga", total=total), self._lista),
            ]
        prova = ctx.prova
        exame = [(ctx.t("rank.exame"),
                  ctx.t("rank.do_exame", minutos=rank.minutos)
                  if prova is None else
                  ctx.t("rank.a_decorrer", falta=rendu.tempo(prova.restam)),
                  self._exame)] if rank.exame else []
        return [
            (ctx.t("rank.treinar"),
             f"{ctx.t('rank.sem_relogio')} · {treino}", self._treina),
            *exame,
            (ctx.t("rank.lista"), ctx.t("rank.da_lista", total=total),
             self._lista),
        ]

    def draw(self, ctx, canvas: Canvas) -> None:
        canvas.label(f"rank {self.rank.numero}")
        aviso = ranks.aviso(self.rank, ctx.lang).splitlines()
        for linha in aviso:
            canvas.text(linha, indent="  ")
        if aviso:
            canvas.blank()
        canvas.options([
            (ctx.palette.green("•"), str(n), titulo, detalhe, False)
            for n, (titulo, detalhe, _) in enumerate(self._opcoes(ctx), 1)])
        if not self.rank.lingua:
            canvas.text(ctx.t("rank.sem_treino"), indent="  ")

    def on_key(self, ctx, action):
        opcoes = self._opcoes(ctx)
        if action is keys.Act.DEFAULT and opcoes:
            return self._treina(ctx)
        if not isinstance(action, int):
            return nav.STAY
        if not 0 < action <= len(opcoes):
            return nav.stay(ctx.t("lingua.fora"))
        return opcoes[action - 1][2](ctx)

    def _treina(self, ctx) -> nav.Step:
        seguinte = self._seguinte(ctx)
        if seguinte is None:
            return nav.stay(ctx.t("rank.nada_para_treinar"))
        return nav.push(abre(ctx, seguinte, fila=self.rank.fila))

    def _exame(self, ctx) -> nav.Step:
        return nav.push(AntesDoExame(self.rank.numero))

    def _lista(self, ctx) -> nav.Step:
        return nav.push(Track(f"exame/{self.rank.numero}", "crumb.lista"))


def _pergunta_se_termina(ecra, prova: Prova, depois) -> nav.Step:
    """Asks before ending an exam. `depois(ctx, prova)` is what comes next.

    The same question on every screen that can end one.
    """
    feitos = f"{prova.nivel}/{prova.total}"
    falta, sim = rendu.tempo(prova.restam), LETRAS[Act.CONFIRM]

    def termina(ctx) -> nav.Step:
        agora = ctx.prova
        if agora is None or agora.respostas != prova.respostas:
            #: Another terminal ended it, or started one: the yes was not
            #: about that one, and the screen goes to where things are.
            return ecra.on_key(ctx, Act.CONFIRM)
        try:
            agora.termina()
        except OSError as erro:
            #: Still asked, or a full disk would undo the confirmation.
            return nav.pergunta(_nao_usei(erro) + " " + L(
                f"**{sim}** tenta outra vez.", f"**{sim}** tries again.",
                f"**{sim}** réessaie."), "tecla.terminar", termina)
        return depois(ctx, agora)

    return nav.pergunta(L(
        f"Terminar o exame? Passaste {feitos} e ainda tens {falta}. "
        f"Depois já não dá para voltar a ele. **{sim}** termina; "
        "qualquer outra tecla continua.",
        f"End the exam? You passed {feitos} and still have {falta}. "
        f"You cannot go back to it afterwards. **{sim}** ends it; any "
        "other key goes on.",
        f"Terminer l'examen ? Tu as réussi {feitos} et il te reste "
        f"{falta}. Tu ne pourras plus y revenir. **{sim}** le termine ; "
        "toute autre touche continue."), "tecla.terminar", termina)


def _para_corrigir() -> str:
    """For whoever has the old one-letter key by heart."""
    return L("Para corrigir: **enter**, ou `grademe` por extenso.",
             "To grade: **enter**, or the whole word `grademe`.",
             "Pour corriger : **entrée**, ou `grademe` en entier.")


def _a_seguir(feito: str, seguinte) -> str:
    """The ✔ line, with the name of what comes next. Nothing to say, nothing."""
    return feito and feito + L(" A seguir: ", " Next: ",
                               " Ensuite : ") + seguinte.title


def _sem_solucao() -> str:
    return L("Durante um exame não se mostram soluções, nem no treino.",
             "No solutions are shown during an exam, not even in practice.",
             "Pendant un examen, aucune solution n'est montrée, même à "
             "l'entraînement.")


def _sem_biblioteca(ctx) -> str:
    """Why the library does not open now; empty when it does."""
    if ctx.prova is None:
        return ""
    return L("Durante o exame não há biblioteca, como na escola. Abre outra "
             "vez quando ele acabar.",
             "There is no library during an exam, as at school. It opens "
             "again when the exam is over.",
             "Pas de bibliothèque pendant l'examen, comme à l'école. Elle "
             "rouvre quand il est fini.")


class AntesDoExame(nav.Base):
    """What an exam is, before its clock starts; or, with one running, what to
    do with it. Enter never throws anything away: only the whole word ends an
    exam, and it asks first."""

    crumb = "crumb.exame"

    def __init__(self, rank: str, minutos: int | None = None) -> None:
        self.rank = rank
        self.minutos = minutos or getattr(ranks.do(rank), "minutos",
                                          rendu.MINUTOS_EXAME)
        self.prova: Prova | None = None
        """The one that was running, when this was last looked at."""

    def entra(self, ctx) -> nav.Step:
        self.prova = ctx.prova
        if self.prova is None and not getattr(ranks.do(self.rank), "exame",
                                              False):
            #: The one that was running came from a version that had it.
            return nav.POP
        return nav.stay(rendu.Sessao(ctx.pasta).deixa_o_exame())

    def extra_keys(self):
        if self.prova is None:
            return (keys.Key("", keys.Act.DEFAULT, "tecla.comecar"),)
        return (keys.Key("", keys.Act.DEFAULT, "tecla.voltar_ao_exame"),
                keys.tecla(Act.FINISH, "tecla.terminar"))

    def draw(self, ctx, canvas: Canvas) -> None:
        if self.prova is not None:
            self._ha_um(ctx, canvas)
            return
        canvas.label(L(f"exame do rank {self.rank}", f"rank {self.rank} exam",
                       f"examen du rank {self.rank}"))
        niveis = len({e.id.partition("/")[2][:3]
                      for e in ctx.track(f"exame/{self.rank}")})
        for linhas in (
            L(f"Tens **{self.minutos} minutos**. O relógio começa quando "
              "carregares **enter** e não para, mesmo que saias.",
              f"You have **{self.minutos} minutes**. The clock starts when you "
              "press **enter** and does not stop, even if you leave.",
              f"Tu as **{self.minutos} minutes**. Le chrono part quand tu "
              "appuies sur **entrée** et ne s'arrête pas, même si tu quittes."),
            L(f"São {niveis} níveis, com um exercício sorteado em cada. Só "
              "avanças quando passas, e não há pistas nem soluções.",
              f"There are {niveis} levels, with one exercise drawn at random "
              "in each. You only move on when you pass, and there are no hints "
              "or solutions.",
              f"Il y a {niveis} niveaux, avec un exercice tiré au sort dans "
              "chacun. Tu n'avances que si tu réussis, sans indices ni "
              "solutions."),
            L("Escreves no teu editor, no ficheiro que o ecrã diz, e **enter** "
              "corrige. Na escola, entrega-se com git.",
              "You write in your editor, in the file the screen names, and "
              "**enter** grades it. At school, you hand in with git.",
              "Tu écris dans ton éditeur, dans le fichier indiqué à l'écran, "
              "et **entrée** corrige. À l'école, on rend avec git."),
            #: «May»: only one account of the real exam says so.
            L("Formato aproximado: a 42 não publica o oficial. No exame "
              "verdadeiro pode haver uma espera entre correções, que o ft42 "
              "não imita.",
              "Approximate format: 42 does not publish the official one. In "
              "the real exam there may be a wait between gradings, which ft42 "
              "does not imitate.",
              "Format approximatif : 42 ne publie pas l'officiel. Au vrai "
              "examen, il peut y avoir une attente entre deux corrections, que "
              "ft42 n'imite pas."),
        ):
            canvas.blank().text(linhas, indent="  ")

    def _ha_um(self, ctx, canvas: Canvas) -> None:
        prova = self.prova
        canvas.label(L("já tens um exame a decorrer",
                       "you already have an exam running",
                       "tu as déjà un examen en cours"))
        onde = f"{prova.nivel + 1}/{prova.total}"
        falta, fim = rendu.tempo(prova.restam), rendu.hora(prova.fim)
        respostas = _curto(ctx.pasta / prova.respostas)
        acaba = LETRAS[Act.FINISH]
        for linhas in (
            L(f"Rank {prova.rank}, nível {onde}. Faltam {falta}: acaba às "
              f"{fim}.",
              f"Rank {prova.rank}, level {onde}. {falta} left: it ends at "
              f"{fim}.",
              f"Rank {prova.rank}, niveau {onde}. Il reste {falta} : fin à "
              f"{fim}."),
            L("**enter** volta a ele, onde ficou.",
              "**enter** goes back to it, where it was.",
              "**entrée** y revient, là où il en était."),
            L(f"**{acaba}** termina-o, e já não dá para voltar a ele. Podes "
              f"então começar outro, de {self.minutos} minutos. As respostas "
              f"deste ficam em `{respostas}`.",
              f"**{acaba}** ends it, and you cannot go back to it afterwards. "
              f"Then you can start another one, of {self.minutos} minutes. The "
              f"answers of this one stay in `{respostas}`.",
              f"**{acaba}** le termine, et tu ne pourras plus y revenir. Tu "
              f"pourras alors en commencer un autre, de {self.minutos} minutes. Les "
              f"réponses de celui-ci restent dans `{respostas}`."),
        ):
            canvas.blank().text(linhas, indent="  ")

    def on_key(self, ctx, action):
        prova = ctx.prova
        if (prova and prova.respostas) != (
                self.prova and self.prova.respostas):
            #: Another terminal ended it, or started one: that was not what
            #: the person was answering.
            return self.entra(ctx)
        if action is Act.FINISH and prova is not None:
            return _pergunta_se_termina(self, prova, self._terminou)
        if action is not keys.Act.DEFAULT:
            return nav.STAY
        if prova is None:
            try:
                prova = Prova.comeca(ctx, ctx.pasta, self.rank, self.minutos)
            except OSError as erro:
                return nav.stay(_nao_usei(erro))
        return nav.replace(abre(ctx, ctx.by_id[prova.actual]))

    def _terminou(self, ctx, prova: Prova) -> nav.Step:
        return _junta(self.entra(ctx), L(
            f"Terminaste o exame anterior: níveis passados, "
            f"{prova.nivel}/{prova.total}.",
            f"You ended the previous exam: levels passed, "
            f"{prova.nivel}/{prova.total}.",
            f"Tu as mis fin à l'examen précédent : niveaux réussis, "
            f"{prova.nivel}/{prova.total}."))


class ResultadoExame(nav.Base):
    """How the exam went. The application stays open, with a way back.

    Enter goes on with the exercise it stopped at, now with help and no clock.
    With all of them passed it goes to the start: one enter too many never
    starts another clock.
    """

    crumb = "crumb.resultado"

    def __init__(self, prova: Prova, feito: str = "") -> None:
        self.prova = prova
        self.feito = feito
        """The line about the exercise that passed last, if it just did."""

    def entra(self, ctx) -> nav.Step:
        respostas = _curto(ctx.pasta / self.prova.respostas)
        ctx.ao_sair = L(f"As respostas do exame estão em:\n  {respostas}",
                        f"The exam's answers are in:\n  {respostas}",
                        f"Les réponses de l'examen sont dans :\n  {respostas}")
        ctx.volta_com = ""
        return nav.STAY

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.menu"
                         if self.prova.completo else "tecla.treinar"),)

    def _opcoes(self, ctx) -> list:
        """Title, detail and what each one does, in the order they show."""
        opcoes, rank = [], ranks.do(self.prova.rank)
        parou = None if self.prova.completo \
            else ctx.by_id.get(self.prova.actual)
        if parou is not None:
            opcoes.append((ctx.t("rank.treinar_este"), parou.title,
                           self._treina))
        if rank and rank.exame:
            #: Only the time: the rule is known by now, and it did not fit.
            opcoes.append((ctx.t("rank.outro_exame"),
                           f"{rank.minutos} " + L("minutos", "minutes",
                                                  "minutes"), self._outro))
        return opcoes

    def draw(self, ctx, canvas: Canvas) -> None:
        if self.feito:
            canvas.raw(" " + ctx.palette.green(ctx.palette.bold(
                truncate(self.feito, canvas.width - 1))))
        rendu.escreve_o_resultado(ctx, canvas, self.prova)
        canvas.text(L("As respostas estão em:", "The answers are in:",
                      "Les réponses sont dans :"), indent="  ")
        _escreve_o_caminho(ctx, canvas, ctx.pasta / self.prova.respostas)
        canvas.blank()
        canvas.options([
            (ctx.palette.green("•"), str(n), titulo, detalhe, False)
            for n, (titulo, detalhe, _) in enumerate(self._opcoes(ctx), 1)])

    def on_key(self, ctx, action):
        opcoes = self._opcoes(ctx)
        if action is keys.Act.DEFAULT:
            if self.prova.completo or self.prova.actual not in ctx.by_id:
                return nav.HOME
            return self._treina(ctx)
        if not isinstance(action, int):
            return nav.STAY
        if not 0 < action <= len(opcoes):
            return nav.stay(ctx.t("lingua.fora"))
        return opcoes[action - 1][2](ctx)

    def _outro(self, ctx) -> nav.Step:
        return nav.replace(AntesDoExame(self.prova.rank))

    def _treina(self, ctx) -> nav.Step:
        """The same exercise, with the answer of the exam: whoever ran out of
        time finds out right away whether it was good."""
        prova, exercicio = self.prova, ctx.by_id[self.prova.actual]
        do_exame = rendu.resposta(ctx.pasta, exercicio, prova.respostas)
        dito = ""
        try:
            rendu.leva_para_treino(ctx, prova, exercicio.id)
            escrita = _conteudo(do_exame)
            if escrita is None or rendu.intacto(exercicio, do_exame):
                pass  # nothing was written in the exam: nothing to say
            elif escrita == _conteudo(rendu.resposta(ctx.pasta, exercicio)):
                #: Taken here now, or the last time the person came this way.
                dito = L("A tua resposta do exame está neste ficheiro: "
                         "**enter** corrige-a.",
                         "Your answer from the exam is in this file: **enter** "
                         "grades it.",
                         "Ta réponse de l'examen est dans ce fichier : "
                         "**entrée** la corrige.")
            else:
                onde = _curto(do_exame)
                dito = L("Já tinhas aqui uma resposta tua, e não lhe mexi. A do "
                         f"exame está em `{onde}`.",
                         "You already had an answer of yours here, and I left "
                         f"it alone. The one from the exam is in `{onde}`.",
                         "Tu avais déjà une réponse ici, et je n'y ai pas "
                         f"touché. Celle de l'examen est dans `{onde}`.")
        except OSError as erro:
            dito = _nao_usei(erro)
        return _junta(nav.push(abre(ctx, exercicio)), dito)


# ===========================================================================
#  Exercise
# ===========================================================================


def abre(ctx, exercise, feito: str = "", explicacao: str = "",
         fila: tuple[str, ...] = (), por_ver: tuple = ()) -> "Exercise":
    """The only way to an exercise, whatever the screen it is opened from.

    `feito` is the line about the exercise that has just passed, and
    `explicacao` what there was to learn from it: the next screen shows both.
    `por_ver` is what the grader did not check in it. `fila` is what to solve
    first, before the rest of the track.

    The one the exam is at always opens in the exam: two screens and two
    folders for the same exercise would be a maze.
    """
    prova = ctx.prova
    if prova is not None and prova.actual == exercise.id:
        return ExercicioDeExame(exercise, prova, feito)
    return Exercise(exercise, feito, explicacao, fila, por_ver)


class Exercise(nav.Base):
    """An exercise: what to do now on top, and the statement below it.

    The top is a card of seven lines at most: where to write and how to have it
    graded; after a failure, the first error. It has to be in sight on a
    terminal of 24 lines without scrolling, so what can be long goes under it.
    """

    def __init__(self, exercise, feito: str = "", explicacao: str = "",
                 fila: tuple[str, ...] = (), por_ver: tuple = ()) -> None:
        self.exercise = exercise
        self.fila = fila
        self.crumb = f"{exercise.id.split('/')[1]} {exercise.title}"
        self.feito = feito
        self.explicacao = explicacao
        self.por_ver = por_ver
        self.report: Report | None = None
        self.revealed = False
        self.pedida = False
        """The solution was asked for: it goes right under the card."""
        self.falta: list = []
        """What the ladder has before this one, when it was last looked at."""
        self.guardada = ""
        """The line that says where the previous `subject/` was kept."""
        self.sem_pasta = ""
        """Why the folder could not be used; empty when it was."""
        self.started = time.monotonic()

    #: The folder of the answers, inside the practice one.
    respostas = "rendu"

    def _alvo(self, ctx) -> Path:
        return rendu.resposta(ctx.pasta, self.exercise, self.respostas)

    def entra(self, ctx) -> nav.Step:
        ctx.ao_sair = ctx.volta_com = ""
        if self.whole_file:
            self._prepara(ctx)
            alvo = _curto(self._alvo(ctx))
            ctx.ao_sair = L(
                f"Ficaste em {self.exercise.title}. A resposta escreve-se "
                f"em:\n  {alvo}",
                f"You are at {self.exercise.title}. The answer goes in:\n"
                f"  {alvo}",
                f"Tu en es à {self.exercise.title}. La réponse s'écrit dans :"
                f"\n  {alvo}")
            ctx.volta_com = rendu.para_voltar(ctx.pasta)
        self.falta = self._falta(ctx)
        return nav.STAY

    def _falta(self, ctx) -> list:
        """The concepts that usually come before and are not known yet."""
        return [] if ctx.progress.stats(self.exercise.id).solved \
            else ctx.learner.study_path(self.exercise.id)

    def extra_keys(self):
        return (
            keys.Key("", keys.Act.DEFAULT,
                     "tecla.corrigir" if self.whole_file else "tecla.escrever"),
            *self._tecla_do_editor(),
            keys.tecla(Act.HINT, "tecla.fechar_solucao" if self.pedida
                       else "tecla.pista"),
            keys.tecla(Act.SKIP, "tecla.saltar"),
            keys.tecla(Act.LIBRARY, "tecla.biblioteca"),
            #: Only with something to mark: the note under the statement says
            #: what it is.
            *((keys.tecla(Act.DECLARE, "tecla.declarar"),)
              if self.falta else ()),
        )

    def outra_tecla(self, ctx, letra: str) -> str:
        if letra == rendu.CORRIGIA and self.whole_file:
            return _para_corrigir()
        if letra != LETRAS[Act.DECLARE]:
            return ""
        return L("Já não falta nada para este exercício.",
                 "Nothing is missing for this exercise any more.",
                 "Il ne manque plus rien pour cet exercice.")

    def _tecla_do_editor(self) -> tuple[keys.Key, ...]:
        """The key, with the editor's name on it: nobody should enter `vim`
        unawares.

        With no editor it stays, and says what to install.
        """
        nome = _nome_do_editor() if self.whole_file else None
        if nome is None:
            return ()
        return (keys.tecla(Act.EDIT, L(
            f"abrir no {nome or 'editor'}", f"open in {nome or 'an editor'}",
            f"ouvrir dans {nome or 'un éditeur'}")),)

    def wants_text(self) -> bool:
        """A command is typed here; a file is written in the editor."""
        return not self.whole_file

    @property
    def whole_file(self) -> bool:
        """Whether the answer is a whole file, rather than a command.

        It is decided by **having a `filename`**, and not by a list of track
        prefixes: an exercise that asks for a file says what it is called, and
        one that asks for a command does not. The first version had the list,
        the Python track did not make it in, and each line of the answer was
        submitted as if it were a whole program.
        """
        return bool(getattr(self.exercise, "filename", ""))

    # -- what is drawn ------------------------------------------------------

    def draw(self, ctx, canvas: Canvas) -> None:
        falhou = self.report is not None and not self.report.resolvido
        self._cartao(ctx, canvas)
        if self.pedida and ctx.prova is None:
            self._solucao(ctx, canvas)
        if falhou:
            canvas.blank()
            _draw_report(ctx, canvas, self.report, titulo=False)
        por_ver = linhas_por_verificar(self.por_ver, canvas.width)
        if self.explicacao or por_ver:
            canvas.blank().label(L(
                "do que acabaste de passar · o enunciado novo vem a seguir",
                "about the one you passed · the new statement comes next",
                "sur celui que tu as réussi · le nouvel énoncé vient ensuite"))
            #: Before the explanation, which is long and would push it out of
            #: sight; and in grey, because nothing here failed.
            for linha in por_ver:
                canvas.raw(ctx.palette.grey(linha))
            if por_ver and self.explicacao:
                canvas.blank()
            if self.explicacao:
                canvas.text(self.explicacao, indent="  ")
        self._enunciado(ctx, canvas)

    def _cartao(self, ctx, canvas: Canvas) -> None:
        """What to do now: seven lines at most, each with its own limit."""
        cabe = canvas.width - 1
        verde = ctx.palette.green
        if self.feito:
            canvas.raw(" " + verde(ctx.palette.bold(
                truncate(self.feito, cabe))))
        if self.report is None:
            self._como_responder(ctx, canvas)
        elif self.report.resolvido:
            canvas.text(self._fim())
        else:
            self._o_que_falhou(ctx, canvas)

    def _fim(self) -> str:
        """Under the ✔ of the last one."""
        volta = LETRAS[Act.BACK]
        return L(f"E acabaste tudo o que havia. **{volta}** volta atrás.",
                 f"And you finished everything there was. **{volta}** goes "
                 "back.",
                 f"Et tu as fini tout ce qu'il y avait. **{volta}** revient en "
                 "arrière.")

    def _como_responder(self, ctx, canvas: Canvas) -> None:
        if not self.whole_file:
            canvas.text(L(
                "Escreve a resposta aqui em baixo e carrega **enter**.",
                "Type your answer below and press **enter**.",
                "Écris ta réponse ci-dessous et appuie sur **entrée**."))
            return
        if self.guardada:
            canvas.raw(" " + ctx.palette.amber(
                truncate(self.guardada, canvas.width - 1)))
        if self.sem_pasta:
            canvas.raw(" " + ctx.palette.red(
                truncate("⚠ " + self.sem_pasta, canvas.width - 1)))
        nome, abre_o = _nome_do_editor(), LETRAS[Act.EDIT]
        canvas.text(L(
            f"**1.** Escreve a resposta: a tecla **{abre_o}** abre o {nome}. "
            "Ou, noutro terminal, com o teu editor, neste ficheiro:",
            f"**1.** Write your answer: the **{abre_o}** key opens {nome}. "
            "Or, in another terminal, with your editor, in this file:",
            f"**1.** Écris ta réponse : la touche **{abre_o}** ouvre {nome}. "
            "Ou, dans un autre terminal, avec ton éditeur, dans ce fichier :")
            if nome else L(
            "**1.** Noutro terminal, escreve a resposta neste ficheiro, com o "
            "teu editor:",
            "**1.** In another terminal, write your answer in this file, with "
            "your editor:",
            "**1.** Dans un autre terminal, avec ton éditeur, écris ta réponse "
            "dans :"))
        self._caminho(ctx, canvas)
        canvas.text(L(
            "**2.** Grava, volta aqui e carrega **enter** para corrigir.",
            "**2.** Save it, come back here and press **enter** to grade it.",
            "**2.** Enregistre, reviens ici et appuie sur **entrée** pour "
            "corriger."))

    def _o_que_falhou(self, ctx, canvas: Canvas) -> None:
        finding = next(iter(self.report.sorted_findings()), None)
        minha = finding is None or finding.fault.blames_student
        cor = ctx.palette.red if minha else ctx.palette.amber
        titulo = torna_visivel(finding.title) if finding else (
            f"{self.report.passed_cases}/{self.report.total_cases} "
            + L("casos", "cases", "cas"))
        if not minha:
            titulo += f" [{culpa(finding.fault)}]"
        for n, linha in enumerate(_em_linhas(titulo, canvas.width - 3)):
            marca = "   " if n else " ✘ " if minha else " ⚠ "
            canvas.raw(cor(ctx.palette.bold(marca + linha)))
        for linha in _primeiro_erro(finding, canvas.width - 3) \
                if finding else ():
            canvas.raw("   " + linha)
        if not self.whole_file:
            canvas.text(L(
                "Escreve outra resposta aqui em baixo e carrega **enter**.",
                "Type another answer below and press **enter**.",
                "Écris une autre réponse ci-dessous et appuie sur "
                "**entrée**."))
            return
        #: Short, to stay on the same line.
        letra = LETRAS[Act.EDIT]
        tecla = L(f" (tecla **{letra}**)", f" (**{letra}** key)",
                  f" (touche **{letra}**)") \
            if _nome_do_editor() else ""
        canvas.text(L(
            f"Corrige neste ficheiro{tecla}, grava e carrega **enter** outra "
            "vez:",
            f"Fix it in this file{tecla}, save and press **enter** again:",
            f"Corrige ici{tecla}, enregistre et appuie encore sur "
            "**entrée** :") if minha else L(
            "A culpa não é da tua resposta. **enter** tenta outra vez:",
            "It is not your answer's fault. **enter** tries again:",
            "Ce n'est pas la faute de ta réponse. **entrée** réessaie :"))
        self._caminho(ctx, canvas)

    def _caminho(self, ctx, canvas: Canvas) -> None:
        """The answer's path, alone on its line, to copy to another terminal."""
        _escreve_o_caminho(ctx, canvas, self._alvo(ctx))

    def _solucao(self, ctx, canvas: Canvas) -> None:
        canvas.blank().label(L("solução", "solution", "solution"))
        for line in self.exercise.solution.splitlines():
            canvas.raw("    " + ctx.palette.amber(line))
        canvas.blank()
        canvas.text(self.exercise.explanation, indent="  ")

    def _sobre(self, ctx) -> str:
        """The line over the statement."""
        stats = ctx.progress.stats(self.exercise.id)
        nivel, vezes = self.exercise.level.value, stats.attempts
        meta = L(f"ENUNCIADO · nível {nivel} · {vezes} tentativa(s)",
                 f"STATEMENT · level {nivel} · {vezes} attempt(s)",
                 f"ÉNONCÉ · niveau {nivel} · {vezes} tentative(s)")
        if ranks.antigo(self.exercise.id):
            meta += " · " + ranks.marca(self.exercise.id, ctx.lang)
        if stats.solved:
            meta += " · " + ctx.palette.green(L("resolvido", "solved", "résolu"))
        return meta

    def _enunciado(self, ctx, canvas: Canvas) -> None:
        canvas.blank()
        #: It wraps like the rest: in a narrow terminal it ran off the margin.
        for linha in reflow(self._sobre(ctx), canvas.width, " "):
            canvas.raw(ctx.palette.grey(linha))
        for linha in reflow(ranks.ressalva(self.exercise.id, ctx.lang),
                            canvas.width, " "):
            canvas.raw(ctx.palette.amber(linha))
        if self.exercise.id.startswith("exame/"):
            _draw_enunciado(canvas, self.exercise.statement)
        else:
            canvas.text(self.exercise.statement, indent=" ")
        if self.whole_file and not self.sem_pasta:
            canvas.blank().text(L(
                "O enunciado e os ficheiros dados também estão em",
                "The statement and the given files are also in",
                "L'énoncé et les fichiers fournis sont aussi dans")
                + f" `{_curto(ctx.pasta / 'subject')}`.")
        self._aviso(ctx, canvas)

    def _aviso(self, ctx, canvas: Canvas) -> None:
        """The warning, when this comes above where the person is.

        It used to be a **screen** in front of the exercise, and a screen in
        front is a door: whoever came in to do something else could not. The
        information is useful — this needs things you have not seen yet, and
        knowing that before hitting your head saves time — but it is a
        warning, and a warning is read beside the work, not instead of it.
        """
        falta = self._falta(ctx)
        if falta:
            pagina, sei = LETRAS[Act.LIBRARY], LETRAS[Act.DECLARE]
            nomes = ", ".join(c.name for c in falta[:3])
            if len(falta) > 3:
                nomes += L(f", e mais {len(falta) - 3}",
                           f", and {len(falta) - 3} more",
                           f", et {len(falta) - 3} de plus")
            canvas.blank()
            canvas.entry(
                L("↑ aviso", "↑ note", "↑ note"),
                L(f"isto costuma vir depois de: {nomes}. **{pagina}** abre a "
                  f"página do conceito, **{sei}** diz que já sabes — e ninguém "
                  "te impede "
                  "de o fazer agora.",
                  f"this usually comes after: {nomes}. **{pagina}** opens the "
                  f"concept's page, **{sei}** says you already know it — and "
                  "nothing stops you from doing it now.",
                  f"ceci vient d'habitude après : {nomes}. **{pagina}** ouvre "
                  f"la page du concept, **{sei}** dit que tu le sais déjà — et "
                  "rien ne "
                  "t'empêche de le faire maintenant."),
            )

    # -- what is typed ------------------------------------------------------

    def on_key(self, ctx, action):
        if action is keys.Act.SKIP:
            passo = self._ao_seguinte(ctx)
            if passo is None:
                return dataclasses.replace(nav.POP, message=L(
                    "Não há outro exercício por resolver.",
                    "There is no other exercise left to solve.",
                    "Il n'y a pas d'autre exercice à résoudre."))
            if passo.outcome is not nav.Outcome.REPLACE:
                return passo
            ctx.saltou = time.time(), passo.screen.exercise.id
            return dataclasses.replace(passo, message="\n\n".join(
                filter(None, (self._saltou(ctx), passo.message))))

        if action is keys.Act.EDIT:
            return self._abre_no_editor(ctx)

        if action is Act.DECLARE:
            return self._pergunta_se_sabe(ctx)

        if action is keys.Act.LIBRARY:
            cid = ctx.page_concept(self.exercise)
            if cid is None:
                return nav.stay(L(
                    "Este exercício ainda não tem página associada.",
                    "This exercise has no library page yet.",
                    "Cet exercice n'a pas encore de page associée."))
            return nav.push(LibraryPage(cid))

        if action is keys.Act.HINT:
            return self._pista(ctx)

        if action is keys.Act.DEFAULT and self.whole_file:
            return self._corrige_o_ficheiro(ctx)

        if action is keys.Act.DEFAULT:
            # Enter on its own: for whoever wants to write a multi-line answer
            # without the first line already counting.
            extra = _read_lines(ctx)
            if extra is None or not extra.strip():
                return nav.stay(L("Não escreveste nada.",
                                  "You did not write anything.",
                                  "Tu n'as rien écrit."))
            return self._submit(ctx, extra)

        #: A number, on a screen with no list.
        return self._nao_e_aqui() if self.whole_file else nav.STAY

    def _ao_seguinte(self, ctx, feito: str = "", explicacao: str = "",
                     por_ver: tuple = ()) -> nav.Step | None:
        """The one that comes after this, in its place; `None` if none does.

        `feito` is about this one, when it has just passed.
        """
        seguinte = ctx.next_after(self.exercise, self.fila)
        if seguinte is None:
            return None
        return nav.replace(abre(ctx, seguinte, _a_seguir(feito, seguinte),
                                explicacao, self.fila, por_ver))

    def _pista(self, ctx) -> nav.Step:
        """The hint; and the solution, when it is time, only if asked for.
        With it open, the same key closes it."""
        if self.pedida:
            self.pedida = False
            return _ao_topo()
        guia = rendu.orienta(ctx, self.exercise)
        dita = L("pista: ", "hint: ", "indice : ") + guia.hint \
            if guia.hint else ""
        if guia.reveals_solution and ctx.prova is not None:
            #: Even of another exercise: the exam may still draw it.
            return nav.stay("\n\n".join(filter(None, (dita, _sem_solucao()))))
        if guia.reveals_solution:
            sim = LETRAS[Act.CONFIRM]
            return nav.pergunta("\n\n".join(filter(None, (dita, L(
                f"Queres ver a solução? **{sim}** mostra-a.",
                f"Do you want to see the solution? **{sim}** shows it.",
                f"Tu veux voir la solution ? **{sim}** la montre.")))),
                "tecla.ver_solucao", self._mostra_a_solucao)
        falta = guia.attempts_left
        quando = L(f"A solução fica disponível depois de mais {falta} "
                   "tentativa(s) falhada(s).",
                   f"The solution becomes available after {falta} more failed "
                   "attempt(s).",
                   f"La solution sera disponible après encore {falta} "
                   "tentative(s) ratée(s).")
        return nav.stay("\n\n".join((dita or L(
            "Sem mais pistas. Experimenta uma resposta.",
            "No more hints. Try an answer.",
            "Plus d'indices. Essaie une réponse."), quando)))

    def _mostra_a_solucao(self, ctx) -> nav.Step:
        if ctx.prova is not None:
            return nav.stay(_sem_solucao())  # it began in another terminal
        rendu.viu_a_solucao(ctx, self.exercise)
        self.revealed = self.pedida = True
        return _ao_topo()

    def _saltou(self, ctx) -> str:
        """Skipping throws nothing away: it says so, and how to come back.

        With an enter in between: where the answer is typed, `/name` is one.
        """
        titulo, procura = self.exercise.title, LETRAS[Act.SEARCH]
        ha = self.whole_file and self._alvo(ctx).is_file() \
            and not rendu.intacto(self.exercise, self._alvo(ctx))
        guardada = L(" A tua resposta fica guardada.", " Your answer is kept.",
                     " Ta réponse est gardée.") if ha else ""
        return L(f"Saltaste {titulo}.{guardada} Para voltares a ele: "
                 f"**{procura}**, enter, e o nome.",
                 f"You skipped {titulo}.{guardada} To come back to it: "
                 f"**{procura}**, enter, and its name.",
                 f"Tu as passé {titulo}.{guardada} Pour y revenir : "
                 f"**{procura}**, entrée, et son nom.")

    def _pergunta_se_sabe(self, ctx) -> nav.Step:
        """Says what it is about to mark, and marks it only with a yes.

        It unlocks nothing — nothing is locked. It removes the warning, adjusts
        the ladder and changes what `enter` proposes next.
        """
        falta = self._falta(ctx)
        if not falta:
            return nav.stay(self.outra_tecla(ctx, LETRAS[Act.DECLARE]))
        nomes, mais = ", ".join(c.name for c in falta[:8]), len(falta) - 8
        if mais > 0:
            nomes += L(f" e mais {mais}", f" and {mais} more",
                       f" et {mais} de plus")
        sim = LETRAS[Act.CONFIRM]

        def marca(ctx) -> nav.Step:
            ctx.progress.declare(*[c.id for c in falta])
            ctx.reload_learner()
            self.falta = self._falta(ctx)
            #: The question named them; here they are what the command needs.
            desfaz = "`ft42 declare --forget " \
                + " ".join(c.id for c in falta) + "`"
            return nav.stay(L(
                "Marcado como sabido. Não conta como conquistado. "
                f"Para desfazer: {desfaz}",
                "Marked as known. It does not count as earned. "
                f"To undo it: {desfaz}",
                "Marqué comme connu. Cela ne compte pas comme acquis. "
                f"Pour l'annuler : {desfaz}"))

        return nav.pergunta(L(
            f"Marcar como já sabido: {nomes}? **{sim}** marca; qualquer outra "
            "tecla deixa como está.",
            f"Mark as already known: {nomes}? **{sim}** marks it; any other "
            "key leaves it as it is.",
            f"Marquer comme déjà connu : {nomes} ? **{sim}** le marque ; toute "
            "autre touche laisse tel quel."), "tecla.marcar", marca)

    def on_text(self, ctx, text: str) -> nav.Step:
        """The first line already written; keeps reading until an empty line."""
        if self.whole_file:
            return self._verbo(ctx, text.strip().lower())
        rest = _read_lines(ctx, first=text)
        if rest is None:
            return nav.stay(L("Resposta cancelada.", "Answer cancelled.",
                              "Réponse annulée."))
        return self._submit(ctx, rest)

    def _verbo(self, ctx, palavra: str) -> nav.Step:
        """The examshell's words. What a key does goes through `on_key`, and
        so the exam decides there what it does with it."""
        if palavra in rendu.CORRIGE:
            return self.on_key(ctx, keys.Act.DEFAULT)
        if palavra in rendu.SALTA:
            return self.on_key(ctx, keys.Act.SKIP)
        if palavra in rendu.SAI:
            return nav.QUIT
        if palavra in rendu.ENUNCIADO:
            #: Another ft42 may have put another exercise's in there.
            self._prepara(ctx)
            onde = _curto(ctx.pasta / "subject" / "subject.txt")
            return _ao_topo(L(
                f"O enunciado está neste ecrã, e em `{onde}`.",
                f"The statement is on this screen, and in `{onde}`.",
                f"L'énoncé est sur cet écran, et dans `{onde}`."))
        if palavra in rendu.ESTADO:
            return nav.stay(self._estado(ctx))
        if palavra == LETRAS[Act.FINISH]:
            return nav.stay(L(
                f"**{palavra}** termina um exame, no ecrã do exame. Isto é "
                "treino: não tem relógio.",
                f"**{palavra}** ends an exam, on the exam's screen. This is "
                "practice: it has no clock.",
                f"**{palavra}** termine un examen, sur son écran. Ici, c'est "
                "l'entraînement : pas de chrono."))
        return self._nao_e_aqui()

    def _estado(self, ctx) -> str:
        """What `status` says: how far this list goes."""
        trilho, _, resto = self.exercise.id.partition("/")
        if trilho == "exame":
            trilho += "/" + resto[:2]
        lista = ctx.track(trilho)
        feitos = sum(1 for e in lista if ctx.progress.stats(e.id).solved)
        return f"{self.exercise.title} · {trilho} · " \
            + rendu.resolvidos(feitos, len(lista))

    def _nao_e_aqui(self) -> nav.Step:
        return _ao_topo(L(
            "A resposta não se escreve aqui: escreve-a no ficheiro lá de cima, "
            "no teu editor, e carrega enter para corrigir.",
            "The answer is not typed here: write it in the file above, in your "
            "editor, and press enter to grade it.",
            "La réponse ne s'écrit pas ici : écris-la dans le fichier "
            "ci-dessus, dans ton éditeur, et appuie sur entrée pour corriger."))

    # -- grading ------------------------------------------------------------

    def _prepara(self, ctx) -> None:
        """Puts the exercise in `subject/` and creates the answer's folder.

        On opening and not on the first enter: `vim`, without the folder, only
        says it cannot write when the whole answer is already typed.
        """
        pasta = ctx.pasta
        self.sem_pasta = ""
        try:
            if not rendu.preparado(pasta, self.exercise, self._alvo(ctx)):
                onde = rendu.prepara(ctx, pasta, self.exercise, self.respostas)
                if onde is not None:
                    self.guardada = rendu.guardada(_curto(onde))
            rendu.abriu_agora(pasta)
        except OSError as erro:
            #: One line, cut at the width: the way out has to fit in it.
            self.sem_pasta = L(
                "A tua pasta de respostas não está lá. Menu, Definições, "
                "Pasta.",
                "Your answers' folder is not there. Menu, Settings, Folder.",
                "Ton dossier de réponses n'est pas là. Menu, Réglages, "
                "Dossier.") if trabalho.onde(ctx.dir).falta \
                else _nao_usei(erro, pasta)

    def _abre_no_editor(self, ctx) -> nav.Step:
        """Lends the terminal to the person's editor, and comes back here.

        It never grades: that is what enter is for.
        """
        antes = self.guardada
        self._prepara(ctx)
        onde = self.guardada if self.guardada != antes else ""
        if self.sem_pasta:
            return _ao_topo(onde)  # the card already says what is wrong
        comando, nome = terminal.editor(), _nome_do_editor()
        if comando is None:
            return _ao_topo(L(
                "Não encontrei nenhum editor. Instala o **vim** ou o **nano**, "
                "ou põe o teu em `$EDITOR`.",
                "No editor found. Install **vim** or **nano**, or put yours in "
                "`$EDITOR`.",
                "Aucun éditeur trouvé. Installe **vim** ou **nano**, ou mets "
                "le tien dans `$EDITOR`."), onde)
        alvo = self._alvo(ctx)
        espera = ctx.canvas()
        espera.blank().text(L(
            f"A resposta está aberta no {nome}. O ft42 espera que o feches.",
            f"Your answer is open in {nome}. ft42 waits until you close it.",
            f"Ta réponse est ouverte dans {nome}. ft42 attend que tu le "
            "fermes."))
        espera.text(L("**Ctrl-C** volta já.", "**Ctrl-C** comes back now.",
                      "**Ctrl-C** revient tout de suite."))
        era, inicio = _conteudo(alvo), time.monotonic()
        try:
            codigo = terminal.edita(comando, alvo, espera.render())
        except OSError as erro:
            motivo = erro.strerror or erro
            return _ao_topo(L(f"Não consegui abrir o {nome}: {motivo}.",
                              f"Could not open {nome}: {motivo}.",
                              f"Impossible d'ouvrir {nome} : {motivo}."), onde)
        mudou = _conteudo(alvo) != era
        if mudou:
            #: The error on the card is not this file's any more.
            self.report = None
        if codigo:
            como = (L(f"foi morto pelo sinal {-codigo}",
                      f"was killed by signal {-codigo}",
                      f"a été tué par le signal {-codigo}") if codigo < 0
                    else L(f"saiu com o código {codigo}",
                           f"exited with code {codigo}",
                           f"s'est terminé avec le code {codigo}"))
            return _ao_topo(L(
                f"O {nome} {como}. O ficheiro está como ficou gravado.",
                f"{nome} {como}. The file is as it was last saved.",
                f"{nome} {como}. Le fichier est tel qu'enregistré."), onde)
        if not mudou and time.monotonic() - inicio < 1:
            return _ao_topo(L(
                f"O {nome} voltou logo. Abriu noutra janela? Grava lá e "
                "carrega **enter** aqui.",
                f"{nome} came back at once. Did it open another window? Save "
                "there and press **enter** here.",
                f"{nome} est revenu tout de suite. Il a ouvert une autre "
                "fenêtre ? Enregistre là-bas et appuie sur **entrée** ici."),
                onde)
        return _ao_topo(onde)

    def _corrige_o_ficheiro(self, ctx) -> nav.Step:
        """Grades the file, if there is an answer in it."""
        antes = self.guardada
        self._prepara(ctx)
        #: Another ft42 had changed `subject/`: said here, as the card may
        #: already be about the error.
        onde = self.guardada if self.guardada != antes else ""
        alvo = self._alvo(ctx)
        if rendu.intacto(self.exercise, alvo):
            return _ao_topo(L(
                "O ficheiro ainda está como veio, por isso não conta como "
                "tentativa. Muda-o, grava e carrega enter.",
                "The file is still as it came, so it does not count as an "
                "attempt. Change it, save and press enter.",
                "Le fichier est encore tel quel : cela ne compte pas comme "
                "tentative. Modifie-le, enregistre et appuie sur entrée."),
                onde)
        try:
            resposta = le_texto(alvo)
        except FileNotFoundError:
            #: With no folder, the card already says what is wrong.
            return _ao_topo("" if self.sem_pasta else L(
                "Ainda não há resposta: esse ficheiro não existe. Grava-o no "
                "teu editor e carrega enter outra vez.",
                "There is no answer yet: that file does not exist. Save it in "
                "your editor and press enter again.",
                "Pas encore de réponse : ce fichier n'existe pas. "
                "Enregistre-le dans ton éditeur et appuie encore sur entrée."),
                onde)
        except NaoSeLe as erro:
            return _ao_topo(rendu.nao_li(erro), onde)
        except OSError as erro:
            motivo = erro.strerror or erro
            return _ao_topo(L(f"Não consegui ler esse ficheiro: {motivo}.",
                              f"Could not read that file: {motivo}.",
                              f"Impossible de lire ce fichier : {motivo}."),
                            onde)
        passo = self._submit(ctx, resposta)
        #: Only here: in the shell, what is typed ahead is the answer.
        terminal.descarta_teclas()
        return _junta(passo, onde)

    def _submit(self, ctx, answer: str) -> nav.Step:
        elapsed = time.monotonic() - self.started
        print("  " + ctx.palette.grey(L("a corrigir…", "grading…",
                                        "correction en cours…")), flush=True)
        try:
            self.report, gravado = rendu.avalia(ctx, self.exercise, answer,
                                                elapsed)
        except OSError as erro:
            motivo = erro.strerror or erro
            return _ao_topo(L(f"Não consegui corrigir: {motivo}.",
                              f"Could not grade it: {motivo}.",
                              f"Impossible de corriger : {motivo}."))
        self.started = time.monotonic()
        aviso = ("" if gravado
                 else rendu.nao_gravou(_curto(ctx.progress.path)))

        if self.report.resolvido:
            return _junta(self._avanca(ctx, elapsed), aviso)

        #: The solution too: after an answer it is asked for again.
        self.pedida = False
        self.feito = self.explicacao = ""
        self.por_ver = ()
        return _ao_topo(aviso, self._falhou(ctx))

    def _falhou(self, ctx) -> str:
        """After an answer that did not pass: what there is to say about it."""
        if self.revealed or ctx.prova is not None \
                or not rendu.orienta(ctx, self.exercise).reveals_solution:
            return ""
        self.revealed = True
        pista = LETRAS[Act.HINT]
        return L(f"Já podes ver a solução: **{pista}**.",
                 f"You can see the solution now: **{pista}**.",
                 f"Tu peux maintenant voir la solution : **{pista}**.")

    def _avanca(self, ctx, elapsed: float) -> nav.Step:
        """Got it right: moves to the next one, which says so on top.

        Before, a correct answer showed «✔ correct» and stayed there: to carry
        on, you had to go back to the list and choose the next one. Whoever is
        doing twenty exercises in a row made that detour twenty times.

        **The explanation goes along**, and it is not an extra: the text that
        teaches the concept only appeared to whoever failed three times. It
        goes in the body and not in the message, where it took the space of the
        path to the next file.

        It is a `replace` and not a `push`: solving thirty exercises in a row
        must not leave a stack of thirty screens behind.
        """
        #: The time only appears when it says something: «solved in 0s» is
        #: noise, and whoever takes three minutes on an exercise wants to know.
        feito = self._passou(L(f" em {elapsed:.0f}s", f" in {elapsed:.0f}s",
                               f" en {elapsed:.0f}s") if elapsed >= 5 else "")
        explicacao = (self.exercise.explanation or "").strip()
        por_ver = tuple(self.report.sorted_unchecked())
        passo = self._ao_seguinte(ctx, feito, explicacao, por_ver)
        if passo is None or passo.outcome is not nav.Outcome.REPLACE:
            self.feito, self.explicacao = feito, explicacao
            self.por_ver = por_ver
            return passo or _ao_topo()
        return passo

    def _passou(self, quanto: str = "") -> str:
        """The ✔ line about this one, for the next screen."""
        casos = ""
        if self.report.total_cases:
            casos = (f", {self.report.passed_cases}/"
                     f"{self.report.total_cases} " + L("casos", "cases", "cas"))
        titulo = self.exercise.title
        return L(f"✔ correcto — {titulo} resolvido{quanto}{casos}.",
                 f"✔ correct — {titulo} solved{quanto}{casos}.",
                 f"✔ correct — {titulo} résolu{quanto}{casos}.")


class ExercicioDaSessao(Exercise):
    """The exercise the session of `ft42 drill` is at: the same screen, and
    after it comes the one the session's mode chooses.

    `--grade` in vim moves the session on too. So does this screen, at the next
    key: grading again what has already passed there would count twice.
    """

    def __init__(self, corrida, feito: str = "", explicacao: str = "",
                 por_ver: tuple = ()) -> None:
        super().__init__(corrida.actual, feito, explicacao, por_ver=por_ver)
        self.corrida = corrida

    def _segue(self, ctx) -> nav.Step | None:
        """Goes where the session is, if it is not here any more."""
        if self.exercise.id == ctx.no_exame():
            return nav.replace(abre(ctx, self.exercise))
        agora = self.corrida.segue_a_sessao()
        if agora is self.exercise:
            return None
        self.corrida.actual = agora
        return nav.replace(ExercicioDaSessao(self.corrida), L(
            f"A sessão já vai em {agora.title}.",
            f"The session is already at {agora.title}.",
            f"La session en est déjà à {agora.title}."))

    def entra(self, ctx) -> nav.Step:
        return self._segue(ctx) or super().entra(ctx)

    def on_key(self, ctx, action):
        return self._segue(ctx) or super().on_key(ctx, action)

    def _verbo(self, ctx, palavra: str) -> nav.Step:
        if palavra in rendu.SAI:
            return nav.QUIT
        return self._segue(ctx) or super()._verbo(ctx, palavra)

    def _ao_seguinte(self, ctx, feito: str = "", explicacao: str = "",
                     por_ver: tuple = ()) -> nav.Step | None:
        corrida = self.corrida
        seguinte = corrida.seguinte()
        if seguinte is None:
            #: In order, the menu knows what comes after the whole rank.
            return None if self._tem_fim() else super()._ao_seguinte(
                ctx, feito, explicacao, por_ver)
        try:
            corrida.muda_para(seguinte)
        except OSError as erro:
            #: The session on the disk is still at this one.
            corrida.actual = self.exercise
            corrida.sessao.actual = self.exercise.id
            return nav.stay("\n\n".join(filter(None, (
                corrida.diz(), _nao_usei(erro, ctx.pasta)))))
        return nav.replace(ExercicioDaSessao(
            corrida, _a_seguir(feito, seguinte), explicacao, por_ver),
            corrida.diz())

    def _tem_fim(self) -> bool:
        return self.corrida.sessao.modo in ("revisao", "fraquezas")

    def _fim(self) -> str:
        if not self._tem_fim():
            return super()._fim()
        volta = LETRAS[Act.BACK]
        return rendu.completa() + L(f" **{volta}** volta atrás.",
                                    f" **{volta}** goes back.",
                                    f" **{volta}** revient en arrière.")

    def _estado(self, ctx) -> str:
        return f"{self.exercise.title} · {self.corrida.situacao()}"


class ExercicioDeExame(Exercise):
    """The exercise the exam is at: the same screen, without help, and with
    the answers of this exam in a folder of their own.

    `on_key` is the list of what there is, and never falls back on the one of
    `Exercise`: a help key added there one day cannot show up here because
    somebody forgot. What shows help does not get called either: not by
    passing, not by failing, and nothing is noted down as shown.
    """

    def __init__(self, exercise, prova: Prova, feito: str = "") -> None:
        super().__init__(exercise, feito)
        #: Without the number, which already has the name in it.
        self.crumb = exercise.title
        self.prova = prova
        self.respostas = prova.respostas
        self.por_gravar = ""
        """Why the pass could not be written down; empty when it was."""

    def _segue(self, ctx, feito: str = "") -> nav.Step | None:
        """Goes where the exam is, if it is not here any more: this one has
        just passed (`feito`), or another terminal moved it on or ended it."""
        #: With the file deleted or broken, the exam is the one in memory.
        self.prova = em_curso(ctx, ctx.pasta) or Prova.le(ctx.pasta) \
            or self.prova
        prova, exercicio = self.prova, ctx.by_id.get(self.prova.actual)
        if not prova.a_decorrer or prova.expirou or exercicio is None:
            if prova.expirou:
                #: With no space, the result is shown all the same.
                with suppress(OSError):
                    prova.esgota()
            return nav.replace(ResultadoExame(prova, feito))
        if (exercicio.id, prova.respostas) == (self.exercise.id,
                                               self.respostas):
            return None
        titulo = exercicio.title
        if feito:
            feito += L(" A seguir: ", " Next: ", " Ensuite : ") + titulo
        return nav.replace(
            ExercicioDeExame(exercicio, prova, feito), "" if feito else L(
                f"O exame está agora no nível {prova.nivel + 1}, {titulo}.",
                f"The exam is now at level {prova.nivel + 1}, {titulo}.",
                f"L'examen en est maintenant au niveau {prova.nivel + 1}, "
                f"{titulo}."))

    def entra(self, ctx) -> nav.Step:
        return self._segue(ctx) or super().entra(ctx)

    def esgotou(self, ctx) -> nav.Step | None:
        """The time ran out here. What had already passed still counts, and
        `None` is that there is still no space to write it down."""
        passo = self._regista(ctx) if self.por_gravar else self._segue(ctx)
        return None if self.por_gravar else passo

    # -- what is drawn -------------------------------------------------------

    def _cartao(self, ctx, canvas: Canvas) -> None:
        if not self.por_gravar:
            super()._cartao(ctx, canvas)
            return
        canvas.raw(" " + ctx.palette.green(ctx.palette.bold(
            truncate(self._passou(), canvas.width - 1))))
        for linha in _em_linhas(L(
                "Mas não consegui gravar o exame: liberta espaço e carrega "
                f"enter. {self.por_gravar}",
                "But I could not save the exam: free some space and press "
                f"enter. {self.por_gravar}",
                "Mais impossible d'enregistrer l'examen : libère de la place "
                f"et appuie sur entrée. {self.por_gravar}"),
                canvas.width - 1, 4):
            canvas.raw(" " + ctx.palette.amber(linha))

    def _sobre(self, ctx) -> str:
        #: The level of the exam, and not the one on the ladder of concepts.
        onde = f"{self.prova.nivel + 1}/{self.prova.total}"
        return L(f"ENUNCIADO · nível {onde} do exame",
                 f"STATEMENT · level {onde} of the exam",
                 f"ÉNONCÉ · niveau {onde} de l'examen")

    def _aviso(self, ctx, canvas: Canvas) -> None:
        """None: it sends to keys that are not here."""

    # -- what is typed -------------------------------------------------------

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.corrigir"),
                *self._tecla_do_editor(),
                keys.tecla(Act.FINISH, "tecla.terminar"))

    def outra_tecla(self, ctx, letra: str) -> str:
        """The help there is in the training, and why it is not here."""
        if letra == rendu.CORRIGIA:
            return _para_corrigir()
        if letra == LETRAS[Act.LIBRARY]:
            return _sem_biblioteca(ctx)
        if letra == LETRAS[Act.SKIP]:
            return rendu.nao_se_salta()
        if letra == LETRAS[Act.HINT]:
            return L("No exame não há pistas nem soluções.",
                     "There are no hints or solutions in an exam.",
                     "À l'examen, il n'y a ni indices ni solutions.")
        return ""

    def on_key(self, ctx, action):
        if self.por_gravar:
            return self._regista(ctx)
        passo = self._segue(ctx)
        if passo is not None:
            return passo
        if action is keys.Act.DEFAULT:
            return self._corrige_o_ficheiro(ctx)
        if action is keys.Act.EDIT:
            return self._abre_no_editor(ctx)
        if action is Act.FINISH:
            return _pergunta_se_termina(
                self, self.prova,
                lambda ctx, prova: nav.replace(ResultadoExame(prova)))
        return self._nao_e_aqui()

    def _verbo(self, ctx, palavra: str) -> nav.Step:
        if palavra in rendu.SAI:
            return nav.QUIT
        passo = None if self.por_gravar else self._segue(ctx)
        if passo is None and palavra in rendu.SALTA:
            return nav.stay(rendu.nao_se_salta())
        return passo or super()._verbo(ctx, palavra)

    def _estado(self, ctx) -> str:
        return rendu.estado(self.prova, ctx.canvas().width - 6)

    # -- grading -------------------------------------------------------------

    def _falhou(self, ctx) -> str:
        """Only the verdict. If the time ran out meanwhile, the result comes
        up in the place of the card, and it is said there."""
        if not self.prova.expirou:
            return ""
        achado = next(iter(self.report.sorted_findings()), None)
        titulo = torna_visivel(achado.title) if achado else ""
        return L("A última resposta, entregue a tempo, não passou. ",
                 "The last answer, handed in on time, did not pass. ",
                 "La dernière réponse, rendue à temps, n'a pas réussi. ") \
            + truncate(titulo, 200)

    def _avanca(self, ctx, elapsed: float) -> nav.Step:
        return self._regista(ctx)

    def _regista(self, ctx) -> nav.Step:
        """Writes down that this one passed, and goes to the next level."""
        try:
            self.prova.passa(self.exercise.id)
        except OSError as erro:
            self.por_gravar = _nao_usei(erro)
            return _ao_topo()
        self.por_gravar = ""
        return self._segue(ctx, self._passou()) or _ao_topo()


def esgotou(ctx, ecra: nav.Screen, prova: Prova) -> nav.Step | None:
    """The time of the exam ran out with this screen open.

    The result takes the place of the exam. Over any other screen it goes on
    top, and going back returns to it. `None`: not yet, there is a level that
    passed and is still to be written down.
    """
    #: Pressed before seeing it: it is not an answer to the result.
    terminal.descarta_teclas()
    if isinstance(ecra, ExercicioDeExame):
        return ecra.esgotou(ctx)
    with suppress(OSError):
        prova.esgota()
    return nav.STAY if isinstance(ecra, ResultadoExame) \
        else nav.push(ResultadoExame(prova))


def _linhas_do(ctx, exercise, numero: str, rotulo: str) -> list:
    """An exercise's line in a list, with what there is to say about it."""
    marca = ranks.marca(exercise.id, ctx.lang)
    if marca:
        rotulo += "  " + ctx.palette.grey(marca)
    linhas = [(ctx.mark(exercise), numero, rotulo)]
    ressalva = ranks.ressalva(exercise.id, ctx.lang)
    if ressalva:
        #: On its own line: next to the name, 80 columns cut it.
        linhas.append((" ", "", ctx.palette.amber(ressalva)))
    return linhas


def nivel_rotulo(level) -> str:
    return level.label


def culpa(fault) -> str:
    return fault.rotulo


def _junta(step: nav.Step, linha: str) -> nav.Step:
    """The same step, with one more line to say."""
    return dataclasses.replace(
        step, message="\n\n".join(filter(None, (step.message, linha))))


def _ao_topo(*linhas: str) -> nav.Step:
    """Stays on the screen, with the window back on the card."""
    return nav.Step(nav.Outcome.STAY, topo=True,
                    message="\n\n".join(filter(None, linhas)))


def _nome_do_editor() -> str | None:
    """What the editor of the edit key is called; empty when there is none.

    `None` where the key does not exist: with no terminal to lend.
    """
    if not terminal.ha_setas():
        return None
    comando = terminal.editor()
    return truncate(torna_visivel(Path(comando[0]).name), 16) if comando else ""


def _conteudo(alvo: Path) -> bytes | tuple | None:
    """What is in the file, to see whether it changed. Of one too big to read,
    the size and the time it was saved."""
    try:
        return le(alvo) if alvo.is_file() else None
    except NaoSeLe:
        with suppress(OSError):
            info = alvo.stat()
            return info.st_size, info.st_mtime_ns
        return None
    except OSError:
        return None


def _curto(caminho) -> str:
    """A path as it is typed in a shell: the home as `~`, which makes it fit on
    a line, and quotes when it has spaces."""
    texto, casa = str(caminho), str(Path.home())
    if texto.startswith(casa + "/"):
        return "~/" + shlex.quote(texto[len(casa) + 1:])
    return shlex.quote(texto)


def _escreve_o_caminho(ctx, canvas: Canvas, caminho: Path) -> None:
    """A path alone on its line, to copy to another terminal."""
    #: The text stops at 80 columns; the path can use the whole terminal.
    largura = terminal.colunas() if terminal.interativo() else canvas.width
    for parte in _dobra_o_caminho(_curto(caminho), largura - 3):
        canvas.raw("   " + ctx.palette.amber(parte))


def _nao_usei(erro: OSError, onde: Path | str = "") -> str:
    """A full disk, or a folder that is not the person's to write in."""
    onde, motivo = _curto(onde or erro.filename), erro.strerror or erro
    return L(f"Não consegui usar {onde}: {motivo}.",
             f"Could not use {onde}: {motivo}.",
             f"Impossible d'utiliser {onde} : {motivo}.")


def _dobra_o_caminho(caminho: str, largura: int) -> list[str]:
    """The path whole, or folded after a `/` where it does not fit."""
    linhas = [""]
    for parte in re.split(r"(?<=/)", caminho):
        if linhas[-1] and display_width(linhas[-1] + parte) > largura:
            linhas.append("")
        linhas[-1] += parte
    return linhas


def _em_linhas(texto: str, largura: int, limite: int = 2) -> list[str]:
    """The text wrapped to `limite` lines; what is left over is cut."""
    linhas = textwrap.wrap(texto, largura) or [""]
    if len(linhas) > limite:
        linhas[limite - 1:] = [" ".join(linhas[limite - 1:])]
    return [truncate(linha, largura) for linha in linhas]


def _draw_enunciado(canvas: Canvas, enunciado: str) -> None:
    """An exam's statement, with its lines where `subject.txt` has them.

    `canvas.text` joins the lines of each paragraph, which is right for prose
    and ruined the rest: the header and the examples (`$> ./prog | cat -e` and
    the output below) came out glued together on the same line.
    """
    for bloco in re.split(r"\n[ \t]*\n", enunciado.expandtabs(4).strip("\n")):
        linhas = [linha.rstrip() for linha in bloco.splitlines()]
        #: Prose cut by hand at 80 columns has every line full except the last.
        prosa = all(len(linha) >= 55 for linha in linhas[:-1]) and not any(
            linha.startswith(("$", " ", "|", "#")) for linha in linhas)
        if prosa:
            canvas.text(bloco, indent=" ")
        else:
            for linha in linhas:
                if linha and not linha.strip("-"):
                    linha = "-" * min(len(linha), canvas.width - 2)
                recuo = " " * (1 + len(linha) - len(linha.lstrip()))
                for parte in textwrap.wrap(
                        linha, canvas.width - 1, initial_indent=" ",
                        subsequent_indent=recuo) or [""]:
                    canvas.raw(inline(parte, canvas.palette))
        canvas.blank()
    canvas.lines.pop()


def _read_lines(ctx, first: str = "") -> str | None:
    """Keeps reading lines until an empty one. `None` if the person cancels.

    A one-line answer — the normal case in the shell — is submitted at once,
    without requiring the empty line: whoever types `pwd` and presses enter
    expects something to happen. Only if the line ends in `\\` or opens a
    here-document is reading continued.
    """
    lines = [first] if first else []
    if lines and not _wants_more(lines[-1]):
        return lines[0]

    while True:
        try:
            line = _le_linha(ctx.palette.amber("  . " if lines else "  $ "))
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if not line.strip():
            return "\n".join(lines)
        lines.append(line)
        if not _wants_more(line) and len(lines) == 1:
            return lines[0]


def _le_linha(prompt: str) -> str:
    """One line of a multi-line answer, with `readline`'s arrows.

    It lets `EOFError` and `KeyboardInterrupt` out: the caller decides."""
    from .terminal import interativo, prompt_para_readline

    return input(prompt_para_readline(prompt) if interativo() else prompt)


def _wants_more(line: str) -> bool:
    """Whether the line makes it clear the answer continues.

    Avoids asking an empty line of whoever answered `pwd`, but still accepts
    multi-line scripts, which exercises 043 onward require.
    """
    stripped = line.rstrip()
    return (
        stripped.endswith("\\")
        #: `<<<` takes its text on the same line.
        or re.search(r"(?<!<)<<(?!<)", stripped) is not None
        or stripped.endswith(("|", "&&", "||", "{"))
        #: As words: `echo mundo` ends in «do» and asked for another line.
        or re.search(r"(?:^|[\s;])(?:then|do)$", stripped) is not None
    )


#: The folder where the answer ran, in the compiler's errors and tracebacks.
#: The student has a file with a name; the temporary path is only noise.
_PASTA_DE_CORRER = re.compile(
    r"[^\s\"'(:]*/ft42-[a-z]+-[^/\s]+/(?:(?:usr|trabalho)/)?")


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
    texto = _PASTA_DE_CORRER.sub("", torna_visivel(finding.evidence))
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


def _primeiro_erro(finding, largura: int) -> list[str]:
    """Where it went wrong, in two lines at most, for the top of the screen.

    The whole evidence is drawn below. Here goes the line that differs, the
    compiler's error or the reason, whichever this finding has.
    """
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
    linhas = [linha.strip() for linha in _PASTA_DE_CORRER.sub(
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


def _draw_report(ctx, canvas: Canvas, report: Report,
                 titulo: bool = True) -> None:
    """The first finding, whole. Without `titulo`, the card has it already."""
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

    for finding in report.sorted_findings():
        nome = torna_visivel(finding.title)
        if not titulo:
            pass
        elif finding.fault.blames_student:
            canvas.raw("  " + ctx.palette.red(ctx.palette.bold("✘ " + nome)))
        else:
            canvas.raw("  " + ctx.palette.amber(
                ctx.palette.bold("⚠ " + nome))
                + ctx.palette.grey(f"  [{culpa(finding.fault)}]"))
        #: Neutralized too: the shell's quote what the command wrote.
        if finding.why:
            canvas.text(torna_visivel(finding.why), indent="    ")
        if finding.fix:
            for line in reflow(torna_visivel(finding.fix), canvas.width,
                               "    "):
                canvas.raw(ctx.palette.grey(line))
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
                for line in reflow(contexto.strip(), canvas.width, "    "):
                    canvas.raw(ctx.palette.grey(line))
            canvas.raw("    " + ctx.palette.grey(L("esperado:", "expected:",
                                                   "attendu :")))
            for line in expected.replace("esperado:", "").strip().splitlines()[:5]:
                canvas.raw("      " + ctx.palette.green(line))
            canvas.raw("    " + ctx.palette.grey(L("obtido:", "got:",
                                                   "obtenu :")))
            shown = got.strip().splitlines()[:5] or [L("(nada)", "(nothing)",
                                                       "(rien)")]
            for line in shown:
                canvas.raw("      " + ctx.palette.red(line))
        elif finding.fault.blames_student:
            for line in _linhas_da_prova(finding, canvas.width - 6):
                canvas.raw("      " + ctx.palette.red(line))
        break  # one error at a time; more does not help learning


# ===========================================================================
#  Progress
# ===========================================================================


class ProgressScreen(nav.Base):
    crumb = "crumb.progresso"

    def draw(self, ctx, canvas: Canvas) -> None:
        summary = ctx.progress.summary()
        canvas.label(L("exercícios", "exercises", "exercices"))
        canvas.raw("  " + L("resolvidos ", "solved     ", "résolus    ")
                   + f" {ctx.palette.green(str(summary['exercises_solved']))}"
                   + L(" de ", " of ", " sur ") + f"{ctx.total}")
        canvas.raw("  " + L("tentados   ", "tried      ", "essayés    ")
                   + f" {summary['exercises_tried']}")
        canvas.raw("  " + L("tentativas ", "attempts   ", "tentatives ")
                   + f" {summary['total_attempts']}")

        canvas.blank().label(L("escada de conceitos", "concept ladder",
                               "échelle des concepts"))
        for level, (done, total) in ctx.curriculum.progress_by_level(
            ctx.learner.mastered
        ).items():
            canvas.meter(str(level.value), nivel_rotulo(level), done, total)

        gaps = ctx.learner.gaps()
        if gaps:
            canvas.blank().label(L("lacunas que deixaste atrás",
                                   "gaps you left behind",
                                   "lacunes laissées derrière toi"))
            for concept in gaps[:5]:
                canvas.raw(f"  {ctx.palette.grey('·')} {concept.name}")

        weakest = ctx.progress.weakest(limit=5)
        if weakest:
            canvas.blank().label(L("onde tropeças mais",
                                   "where you trip the most",
                                   "là où tu trébuches le plus"))
            for stats in weakest:
                exercise = ctx.by_id.get(stats.exercise)
                title = exercise.title if exercise else stats.exercise
                canvas.raw(f"  {stats.exercise.split('/')[-1]}  {title}"
                           "  " + ctx.palette.grey(
                               f"{stats.failures} "
                               + L("falha(s)", "failure(s)", "échec(s)")))


# ===========================================================================
#  Search
# ===========================================================================


class Search(nav.Base):
    def __init__(self, query: str) -> None:
        self.query = query
        self.crumb = L("procura: ", "search: ", "recherche : ") + query
        self.page: Page | None = None

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def draw(self, ctx, canvas: Canvas) -> None:
        if self.page is None:
            self.page = Page(ctx.index.query(self.query, limit=60))

        if not self.page.items:
            canvas.text(L(
                f"Nada encontrado para **{self.query}**. A procura ignora "
                "acentos e maiúsculas, por isso tenta outra palavra.",
                f"Nothing found for **{self.query}**. The search ignores "
                "accents and case, so try another word.",
                f"Rien trouvé pour **{self.query}**. La recherche ignore les "
                "accents et la casse : essaie un autre mot."),
                indent="  ",
            )
            return

        canvas.raw(" " + ctx.palette.grey(self.page.caption))
        canvas.blank()
        rows = []
        for number, hit in enumerate(self.page.visible, 1):
            badge = ctx.palette.grey(hit.badge.ljust(9))
            label = f"{badge} {hit.title}"
            if hit.detail:
                label += "  " + ctx.palette.grey(hit.detail)
            if hit.kind == "exercise" and hit.id in ctx.by_id:
                rows += _linhas_do(ctx, ctx.by_id[hit.id], str(number), label)
            else:
                rows.append((ctx.palette.grey(" "), str(number), label))
        canvas.rows(rows)

    def on_key(self, ctx, action):
        if self.page is None:
            return nav.STAY
        if isinstance(action, int):
            hit = self.page.pick(action)
            if hit is None:
                return nav.stay(L("Esse número não está nesta página.", "That number is not on this page.", "Ce numéro n'est pas sur cette page."))
            if hit.kind == "exercise" and hit.id in ctx.by_id:
                return nav.push(abre(ctx, ctx.by_id[hit.id]))
            if hit.kind == "page":
                #: The id of a page has its language in it; the detail is the
                #: concept it is about.
                return nav.push(LibraryPage(hit.detail))
            return nav.push(ConceptScreen(hit.id))
        if action is keys.Act.NEXT_PAGE:
            self.page.next()
            return nav.STAY
        if action is keys.Act.PREV_PAGE:
            self.page.prev()
            return nav.STAY
        return nav.STAY


# ===========================================================================
#  Concept
# ===========================================================================


class ConceptScreen(nav.Base):
    """A concept: what it is, what it needs, and the path to it.

    It stands in for the library until phase 3 exists, and already answers the
    question "how do I get to this?".
    """

    def __init__(self, concept_id: str) -> None:
        self.concept_id = concept_id
        self.crumb = concept_id
        self.tem_pagina = False

    def entra(self, ctx) -> nav.Step:
        self.tem_pagina = ctx.library.has(self.concept_id)
        concept = ctx.curriculum.concepts.get(self.concept_id)
        if concept is not None:
            self.crumb = concept.name
        return nav.STAY

    def extra_keys(self):
        return (keys.tecla(Act.LIBRARY, "tecla.ler_pagina"),) \
            if self.tem_pagina else ()

    def draw(self, ctx, canvas: Canvas) -> None:
        concept = ctx.curriculum.concepts.get(self.concept_id)
        if concept is None:
            canvas.text(L("Esse conceito não existe.",
                          "That concept does not exist.",
                          "Ce concept n'existe pas."), indent="  ")
            return

        canvas.title(concept.name)
        canvas.raw(" " + ctx.palette.grey(
            L("nível", "level", "niveau")
            + f" {concept.level.value}, {nivel_rotulo(concept.level)}"
            + ("  ·  " + L("dominado", "mastered", "maîtrisé")
               if self.concept_id in ctx.learner.mastered else "")
        ))

        if concept.requires:
            canvas.blank().label(L("precisa de", "needs", "a besoin de"))
            for required in concept.requires:
                other = ctx.curriculum.concepts[required]
                got = "✔" if required in ctx.learner.mastered else "·"
                canvas.raw(f"  {ctx.palette.grey(got)} {other.name}")

        if self.concept_id not in ctx.learner.mastered:
            path = ctx.curriculum.prerequisite_path_for_concept(
                self.concept_id, ctx.learner.mastered
            )
            if len(path) > 1:
                canvas.blank().label(L("caminho de estudo", "study path",
                                       "chemin d'étude"))
                for step in path:
                    canvas.raw(f"  {ctx.palette.grey('→')} "
                               f"{ctx.curriculum.concepts[step].name}")

        exercises = [e for e in ctx.exercises if self.concept_id in e.teaches]
        if exercises:
            canvas.blank().label(L("exercícios que o ensinam",
                                   "exercises that teach it",
                                   "exercices qui l'enseignent"))
            canvas.rows([
                linha for n, e in enumerate(exercises, 1)
                for linha in _linhas_do(ctx, e, str(n), e.title)
            ])
            self._exercises = exercises
        else:
            self._exercises = []
            canvas.blank()
            canvas.text(L(
                "Ainda não há exercícios para este conceito. Vão aparecer com "
                "os trilhos de Makefile e de projetos.",
                "There are no exercises for this concept yet. They will come "
                "with the Makefile and project tracks."),
                indent="  ",
            )

    def on_key(self, ctx, action):
        if action is keys.Act.LIBRARY:
            if not ctx.library.has(self.concept_id):
                return nav.stay(L("Ainda não há página para este conceito.",
                                  "There is no page for this concept yet.",
                                  "Pas encore de page pour ce concept."))
            return nav.push(LibraryPage(self.concept_id))
        if isinstance(action, int) and getattr(self, "_exercises", None):
            if 1 <= action <= len(self._exercises):
                return nav.push(abre(ctx, self._exercises[action - 1]))
            return nav.stay(L("Esse número não está na lista.", "That number is not on the list.", "Ce numéro n'est pas dans la liste."))
        return nav.STAY


# ===========================================================================
#  Library
# ===========================================================================


def _so_fora_do_exame(ctx) -> nav.Step:
    """For the screens of the library to answer when one opens them.

    Here and not where they are opened from, which are many: the menu, a
    search, an exercise, a project, `ft42 read`.
    """
    porque = _sem_biblioteca(ctx)
    return nav.Step(nav.Outcome.POP, message=porque) if porque else nav.STAY


class LibraryPage(nav.Base):
    """A library page."""

    def __init__(self, concept: str) -> None:
        self.concept = concept
        self.crumb = concept

    def entra(self, ctx) -> nav.Step:
        page = ctx.page_for(self.concept)
        self.crumb = page.title if page else self.concept
        return _so_fora_do_exame(ctx)

    def draw(self, ctx, canvas: Canvas) -> None:
        page = ctx.page_for(self.concept)
        if page is None:
            canvas.text(L(
                "Ainda não há página para este conceito. As páginas nascem "
                "puxadas pelos exercícios, por isso aparecem com os trilhos "
                "novos.",
                "There is no page for this concept yet. Pages are written "
                "when exercises need them, so they come with new tracks."),
                indent="  ",
            )
            return

        canvas.title(page.title)
        meta = L("conceito: ", "concept: ", "concept : ") + self.concept
        if not ctx.library.is_translated(self.concept, ctx.lang):
            from ..core.library import LANG_NAMES
            nome = LANG_NAMES.get(ctx.lang, ctx.lang)
            meta += L(f"  ·  sem tradução em {nome}, a mostrar em português",
                      f"  ·  no {nome} translation, showing Portuguese",
                      f"  ·  pas de traduction en {nome}, affiché en "
                      "portugais")
        canvas.raw(" " + ctx.palette.grey(meta))
        canvas.blank()
        canvas.text(page.body, indent=" ")

    def on_key(self, ctx, action):
        return nav.STAY


class Percurso(nav.Base):
    """The Common Core by milestone: the tool's spine.

    The content is organized by track because that is how it is written. The
    learner does not enter by track — they enter by where they are. This screen
    is the answer to the question «what do I do next», and it is what makes this
    a path instead of four lists of exercises.
    """

    crumb = "crumb.percurso"

    def __init__(self) -> None:
        self.page: Page | None = None

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.onde_estas"),)

    def _rows(self, ctx) -> list:
        linhas = []
        for milestone, projetos in ctx.milestones().items():
            linhas.append((None, f"— {ctx.t('percurso.milestone')} "
                           f"{milestone:02d}", ""))
            for projeto in projetos:
                plano = ctx.caminho(projeto)
                feitos = plano.resolvidos(ctx.progress)
                total = plano.total_exercicios
                partes = [projeto.lingua or "—", f"v{projeto.versao}"]
                if total:
                    partes.append(f"{feitos}/{total} "
                                  f"{ctx.t('percurso.exercicios')}")
                if projeto.contrato:
                    partes.append(ctx.t("percurso.avaliavel"))
                linhas.append((projeto, projeto.etiqueta, " · ".join(partes)))
        return linhas

    def _refresh(self, ctx) -> None:
        linhas = self._rows(ctx)
        if self.page is None:
            self.page = Page(linhas)
        else:
            self.page.replace(linhas)

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def draw(self, ctx, canvas: Canvas) -> None:
        self._refresh(ctx)
        canvas.text(ctx.t("percurso.intro", quantos=len(ctx.projetos)),
                    indent="  ")
        canvas.blank()
        numero = 0
        rows = []
        for projeto, titulo, detalhe in self.page.visible:
            if projeto is None:
                rows.append(("", "", ctx.palette.grey(titulo)))
                continue
            numero += 1
            plano = ctx.caminho(projeto)
            total = plano.total_exercicios
            feitos = plano.resolvidos(ctx.progress)
            if total and feitos >= total:
                marca = ctx.palette.green(ctx.tema.marca_feito)
            elif feitos:
                marca = ctx.palette.amber(ctx.tema.marca_tentado)
            else:
                marca = ctx.palette.grey(ctx.tema.marca_por_fazer)
            rows.append((marca, str(numero), f"{titulo}  "
                         + ctx.palette.grey(detalhe)))
        canvas.rows(rows)
        canvas.blank()
        canvas.segments([ctx.t("percurso.legenda.feito"),
                         ctx.t("percurso.legenda.comecado"),
                         ctx.t("percurso.legenda.avaliavel")])

    def _escolhido(self, numero: int):
        visto = 0
        for projeto, _, _ in self.page.visible:
            if projeto is None:
                continue
            visto += 1
            if visto == numero:
                return projeto
        return None

    def on_key(self, ctx, action):
        self._refresh(ctx)
        if isinstance(action, int):
            projeto = self._escolhido(action)
            if projeto is None:
                return nav.stay(ctx.t("msg.numero_pagina"))
            return nav.push(ProjetoCaminho(projeto))
        if action is keys.Act.DEFAULT:
            onde = ctx.onde_estou()
            if onde is None:
                return nav.stay(ctx.t("msg.indice_vazio"))
            return nav.push(ProjetoCaminho(onde))
        if action is keys.Act.NEXT_PAGE:
            self.page.next()
            return nav.STAY
        if action is keys.Act.PREV_PAGE:
            self.page.prev()
            return nav.STAY
        return nav.STAY


class ProjetoCaminho(nav.Base):
    """A project's path: the manual, the exercises, and the test.

    The steps are not written by hand: they come from the concepts the subject
    assumes, ordered by the ladder, with the exercises that train them. So they
    improve when the content grows.
    """

    def __init__(self, projeto) -> None:
        self.projeto = projeto
        self.crumb = projeto.nome.lower()

    def extra_keys(self):
        teclas = [keys.Key("", keys.Act.DEFAULT, "tecla.caminho")]
        if self.projeto.contrato:
            teclas.append(keys.tecla(Act.TEST, "tecla.como_testar"))
        return tuple(teclas)

    def draw(self, ctx, canvas: Canvas) -> None:
        plano = ctx.caminho(self.projeto)
        projeto = self.projeto
        cabeca = [f"{ctx.t('percurso.milestone')} {projeto.milestone:02d}",
                  f"{ctx.t('percurso.versao')} {projeto.versao}"]
        if projeto.lingua:
            cabeca.append(projeto.lingua)
        if projeto.produz:
            cabeca.append(f"{ctx.t('percurso.produz')} `{projeto.produz}`")
        canvas.segments([f"*{parte}*" for parte in cabeca])
        if projeto.nota:
            canvas.blank()
            canvas.text(projeto.nota_lida, indent="  ")
        if projeto.exercicios:
            canvas.blank()
            canvas.text(ctx.t("percurso.subject_exercicios",
                              quantos=projeto.exercicios), indent="  ")
        canvas.blank()
        canvas.label(ctx.t("percurso.pressupoe"))
        rows = []
        for numero, etapa in enumerate(plano.etapas, 1):
            feitos = sum(1 for i in etapa.exercicios
                         if ctx.progress.stats(i).solved)
            total = len(etapa.exercicios)
            if total and feitos >= total:
                marca = ctx.palette.green(ctx.tema.marca_feito)
            elif feitos:
                marca = ctx.palette.amber(ctx.tema.marca_tentado)
            else:
                marca = ctx.palette.grey(ctx.tema.marca_por_fazer)
            detalhe = []
            if etapa.pagina:
                detalhe.append(ctx.t("percurso.pagina"))
            if total:
                detalhe.append(f"{feitos}/{total}")
            if not detalhe:
                detalhe.append(ctx.t("percurso.sem_material"))
            rows.append((marca, str(numero), f"{etapa.nome}  "
                         + ctx.palette.grey(" · ".join(detalhe))))
            antigos = sum(map(ranks.antigo, etapa.exercicios))
            if antigos:
                rows.append((" ", "", ctx.palette.grey(
                    ctx.t("rank.antigos", quantos=antigos))))
        canvas.rows(rows)
        if plano.desconhecidos:
            canvas.blank()
            canvas.text(L("Conceitos citados que a escada não conhece: ",
                          "Concepts cited that the ladder does not know: ")
                        + ", ".join(f"`{c}`" for c in plano.desconhecidos),
                        indent="  ")
        canvas.blank()
        feitos = plano.resolvidos(ctx.progress)
        canvas.segments([
            f"{ctx.t('percurso.caminho')}: "
            f"**{feitos}/{plano.total_exercicios}** "
            f"{ctx.t('percurso.exercicios')}",
            ctx.t("percurso.manual", quantas=plano.total_paginas),
        ])
        canvas.blank()
        canvas.text(ctx.t("percurso.ajuda"), indent="  ")

    def on_key(self, ctx, action):
        plano = ctx.caminho(self.projeto)
        if isinstance(action, int):
            if not 1 <= action <= len(plano.etapas):
                return nav.stay(ctx.t("msg.numero_pagina"))
            etapa = plano.etapas[action - 1]
            if etapa.pagina:
                return nav.push(LibraryPage(etapa.conceito))
            for ident in etapa.exercicios:
                if not ctx.progress.stats(ident).solved:
                    return nav.push(abre(ctx, ctx.by_id[ident]))
            if etapa.exercicios:
                return nav.push(
                    abre(ctx, ctx.by_id[etapa.exercicios[0]]))
            return nav.stay(ctx.t("msg.sem_material", nome=etapa.nome))
        if action is keys.Act.DEFAULT:
            seguinte = plano.proximo(ctx.progress)
            if seguinte is None:
                return nav.stay(ctx.t("msg.tudo_feito"))
            return nav.push(abre(ctx, ctx.by_id[seguinte]))
        if action is Act.TEST and self.projeto.contrato:
            return nav.push(Projects())
        return nav.STAY


class Projects(nav.Base):
    """The project contracts, and how the evaluation is run.

    The five contracts existed and were **not reachable from the menu** — only
    through the `ft42 project` command. In a tool whose first priority is
    navigation, a part that only exists if you already know it exists does not count.
    """

    crumb = "crumb.projetos"

    def draw(self, ctx, canvas: Canvas) -> None:
        from ..core.project import audit_script, load_subjects

        contratos = load_subjects()
        canvas.text(L(
            "Avalia um projeto numa **cópia isolada**: nunca escreve no teu. "
            "Corre na pasta do projeto, ou dá-lhe o caminho.",
            "Evaluates a project on an **isolated copy**: it never writes to "
            "yours. Run it in the project folder, or give it the path.",
            "Évalue un projet sur une **copie isolée** : il n'écrit jamais "
            "dans le tien. Lance-le dans le dossier du projet, ou donne le "
            "chemin."),
            indent="  ",
        )
        canvas.blank()
        canvas.raw("  " + ctx.palette.bold("ft42 project"))
        canvas.raw("  " + ctx.palette.grey(L(
            "ft42 project ~/caminho/para/o/libft",
            "ft42 project ~/path/to/libft", "ft42 project ~/chemin/vers/libft")))
        canvas.blank()
        canvas.entry("project -v", L("cada teste à medida que corre",
                                     "every test as it runs",
                                     "chaque test pendant qu'il tourne"))
        canvas.blank()
        canvas.label(L("contratos", "contracts", "contrats"))
        for subject in sorted(contratos.values(), key=lambda s: s.name.lower()):
            if subject.linguagem == "python":
                n = len(subject.python.exercicios)
                forma = "Python · " + (
                    L(f"{n} exercícios", f"{n} exercises", f"{n} exercices")
                    if n else L("projeto com Makefile", "project with a "
                                "Makefile", "projet avec Makefile")
                    if subject.python.makefile else L("módulos", "modules",
                                                      "modules"))
            elif subject.linguagem == "docker":
                forma = L("Docker · lido de fora, auditado na VM",
                          "Docker · read from outside, audited in the VM",
                          "Docker · lu de l'extérieur, audité dans la VM")
            elif subject.audit_only:
                forma = L("auditoria dentro de uma VM", "audit inside a VM",
                          "audit dans une VM")
            elif not subject.produces:
                forma = L("sem Makefile, compilado com -D",
                          "no Makefile, compiled with -D",
                          "sans Makefile, compilé avec -D")
            elif subject.produces.endswith(".a"):
                forma = L("biblioteca", "library", "bibliothèque") \
                    + f" · {subject.produces}"
            else:
                forma = L("programa", "program", "programme") \
                    + f" · {subject.produces}"
            canvas.entry(subject.name, f"{forma} · "
                         + L("contrato", "contract", "contrat")
                         + f" {subject.version}")
        canvas.blank()

        auditorias = [s for s in contratos.values() if audit_script(s)]
        if auditorias:
            canvas.text(L(
                "Um projeto que se avalia **dentro** de uma máquina tem um "
                "script de auditoria: `ft42 project --audit` diz onde está.",
                "A project evaluated **inside** a machine has an audit "
                "script: `ft42 project --audit` tells you where it is.",
                "Un projet évalué **dans** une machine a un script d'audit : "
                "`ft42 project --audit` te dit où il est."),
                indent="  ",
            )
            canvas.blank()
        canvas.text(L(
            "O relatório diz o que falta, porque falta, e **de quem é a "
            "culpa** — uma falha do harness não conta contra ti.",
            "The report says what is missing, why, and **whose fault it "
            "is** — a failure of the harness does not count against you.",
            "Le rapport dit ce qui manque, pourquoi, et **à qui la faute** — "
            "un échec du harness ne compte pas contre toi."),
            indent="  ",
        )

    def on_key(self, ctx, action):
        #: It used to return `None`, and the loop does `step.message` next:
        #: typing a number on this screen crashed the tool with an
        #: AttributeError. A screen must always return a step, even when it does nothing.
        return nav.STAY


class LibraryIndex(nav.Base):
    """The library, navigable by the concept ladder."""

    crumb = "crumb.biblioteca"

    def __init__(self) -> None:
        self.page: Page | None = None

    def entra(self, ctx) -> nav.Step:
        return _so_fora_do_exame(ctx)

    def outra_tecla(self, ctx, letra: str) -> str:
        """The library's key, already in it. It used to change the language."""
        if letra != LETRAS[Act.LIBRARY]:
            return ""
        menu, lingua = LETRAS[Act.HOME], ctx.t("menu.definicoes")
        return L(f"Já estás na biblioteca. A língua muda-se no menu "
                 f"(**{menu}**), em *{lingua}*.",
                 f"You are in the library already. The language is changed in "
                 f"the menu (**{menu}**), under *{lingua}*.",
                 f"Tu es déjà dans la bibliothèque. La langue se change dans "
                 f"le menu (**{menu}**), dans *{lingua}*.")

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def _items(self, ctx) -> list:
        return [
            cid for cid in ctx.curriculum.concept_order()
            if ctx.library.has(cid)
        ]

    def draw(self, ctx, canvas: Canvas) -> None:
        if self.page is None:
            self.page = Page(self._items(ctx))

        from ..core.library import LANG_NAMES
        feitas, total = ctx.library.coverage(self._items(ctx))[ctx.lang]
        #: Three segments on a single line overflowed in a narrow terminal.
        #: They join while they fit, and what does not fit drops to the next
        #: line — instead of running off the margin and misaligning the rest.
        canvas.segments([
            L("língua", "language", "langue")
            + f": **{LANG_NAMES.get(ctx.lang, ctx.lang)}**",
            f"{feitas}/{total} " + L("traduzidas", "translated", "traduites"),
            self.page.caption,
        ])
        canvas.blank()

        rows = []
        level = None
        for number, cid in enumerate(self.page.visible, 1):
            concept = ctx.curriculum.concepts[cid]
            if concept.level != level:
                level = concept.level
                rows.append(("", "", ctx.palette.grey(
                    L("— nível", "— level", "— niveau")
                    + f" {level.value}, {nivel_rotulo(level)}")))
            mark = (ctx.palette.green("✔") if cid in ctx.learner.mastered
                    else ctx.palette.grey("·"))
            rows.append((mark, str(number), concept.name))
        canvas.rows(rows)

    def on_key(self, ctx, action):
        if self.page is None:
            self.page = Page(self._items(ctx))
        if isinstance(action, int):
            cid = self.page.pick(action)
            if cid is None:
                return nav.stay(L("Esse número não está nesta página.", "That number is not on this page.", "Ce numéro n'est pas sur cette page."))
            return nav.push(LibraryPage(cid))
        if action is keys.Act.NEXT_PAGE:
            self.page.next()
            return nav.STAY
        if action is keys.Act.PREV_PAGE:
            self.page.prev()
            return nav.STAY
        return nav.STAY


# ===========================================================================
#  Help
# ===========================================================================


class Help(nav.Base):
    crumb = "crumb.ajuda"

    def __init__(self, about: nav.Screen, rolar: tuple = (),
                 raiz: bool = False, lista: bool = True) -> None:
        self.about = about
        #: As they were on the bar of that screen: `keys.describe`.
        self.rolar, self.raiz, self.lista = rolar, raiz, lista

    def draw(self, ctx, canvas: Canvas) -> None:
        rows = keys.describe(self.about.extra_keys(), self.about.paginated(),
                             self.rolar, self.raiz, self.lista)
        #: How many are global, derived from the table. It was "the last six"
        #: written by hand, and a change in the table made the sentence false
        #: with nothing failing.
        onde, quantas = ctx.etiqueta(self.about.crumb), len(
            keys.globais(self.raiz))
        canvas.text(L(
            f"Teclas válidas em **{onde}**. "
            f"As últimas {quantas} funcionam em qualquer ecrã.",
            f"Keys that work in **{onde}**. "
            f"The last {quantas} work on every screen.",
            f"Touches valables dans **{onde}**. "
            f"Les {quantas} dernières marchent sur tous les écrans."),
            indent="  ",
        )
        canvas.blank()
        canvas.rows([(ctx.palette.amber(k), "", ctx.etiqueta(label))
                     for k, label in rows])
        canvas.blank()
        canvas.text(L(
            "**Setas:** ↑ e ↓ escolhem na lista e enter (ou →) abre; ← (ou "
            "Esc) volta atrás; PgUp e PgDn mudam de página. Escrever o número "
            "continua a funcionar.",
            "**Arrows:** ↑ and ↓ choose in the list and enter (or →) opens; ← "
            "(or Esc) goes back; PgUp and PgDn change page. Typing the number "
            "still works.",
            "**Flèches :** ↑ et ↓ choisissent dans la liste et entrée (ou →) "
            "ouvre ; ← (ou Échap) revient ; PgUp et PgDn changent de page. "
            "Taper le numéro marche toujours."),
            indent="  ",
        )
        canvas.blank()
        canvas.text(L(
            "Num exercício que pede um **ficheiro** (exames, Makefile e "
            "Python), respondes no teu editor: o ecrã diz em que ficheiro, e "
            "enter corrige. Num que pede um **comando**, escreve-o aqui e "
            "carrega enter.",
            "In an exercise that asks for a **file** (exams, Makefile and "
            "Python), you answer in your editor: the screen says in which "
            "file, and enter grades it. In one that asks for a **command**, "
            "type it here and press enter.",
            "Dans un exercice qui demande un **fichier** (examens, Makefile et "
            "Python), tu réponds dans ton éditeur : l'écran dit dans quel "
            "fichier, et entrée corrige. Dans un qui demande une "
            "**commande**, écris-la ici et appuie sur entrée."),
            indent="  ",
        )
        canvas.blank().label(L("segurança", "safety", "sécurité"))
        canvas.text(jail.describe(), indent="  ")
