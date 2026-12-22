"""The screens.

They all inherit from `nav.Base` and implement the same signature: which keys
they add, what they draw, and what they do with a key. None reads from the
keyboard nor handles `v`, `i`, `/`, `?` or `q` — that is the loop's, once only.
"""

from __future__ import annotations

import dataclasses
import re
import textwrap
import time
from pathlib import Path

from .. import rendu
from ..core import jail
from ..core.idioma import L
from ..core.curriculum import Level
from ..core.verdict import Report
from . import keys, nav
from .paginate import Page
from .screen import (
    Canvas, display_width, inline, reflow, torna_visivel, truncate)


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
    the menu (`nav.replace`) so as not to stay under it — otherwise `i` came
    back here forever. It is changed again through the menu's **Language**
    option or the library's `l`.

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

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.continuar_onde"),)

    def paginated(self) -> bool:
        return self.page.many if self.page else False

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
            "cronometro", ctx.t("menu.cronometro"),
            ctx.t("menu.detalhe.cronometro", minutos=DURACAO_EXAME), True,
        ))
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
        from ..core.library import LANG_NAMES
        from .tema import rotulo

        rows.append((
            "aspecto", ctx.t("menu.aspecto"),
            ctx.t("menu.detalhe.aspecto", tema=rotulo(ctx.tema.nome)), True,
        ))
        rows.append((
            "language", ctx.t("menu.lingua"),
            ctx.t("menu.detalhe.lingua",
                  nome=LANG_NAMES.get(ctx.lang, ctx.lang)), True,
        ))
        rows += [(k, t, d, False) for k, t, d in PLANNED]
        return rows

    def draw(self, ctx, canvas: Canvas) -> None:
        if self.page is None:
            self.page = Page(self._rows(ctx))
        else:
            self.page.replace(self._rows(ctx))

        canvas.logo()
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

        #: And the guided path, for whoever does not want to choose anything:
        #: it carries on from where it left off. It stopped being the whole
        #: screen and became a single line.
        nxt = ctx.next_exercise()
        if nxt is not None:
            canvas.blank()
            canvas.entry("enter", f"{ctx.t('tecla.continuar_onde')} — "
                                  f"**{nxt.title}** `{nxt.id}`")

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
            if name == "cronometro":
                return nav.push(ExamSetup())
            if name == "biblioteca":
                return nav.push(LibraryIndex())
            if name == "projetos":
                return nav.push(Projects())
            if name == "progresso":
                return nav.push(ProgressScreen())
            if name == "aspecto":
                return nav.push(Aspecto())
            if name == "language":
                return nav.push(Language())
            return nav.push(Track(name, title))
        if action is keys.Act.DEFAULT:
            nxt = ctx.next_exercise()
            if nxt is None:
                return nav.stay(L(
                    "Resolveste tudo o que está destrancado. Escolhe um número "
                    "para ires a outro trilho, ou à biblioteca.",
                    "You have solved everything that is open. Pick a number "
                    "to go to another track, or to the library."))
            return nav.push(Exercise(nxt))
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
    (("todos", "all"), lambda ctx, e: True),
    (("por fazer", "to do"), lambda ctx, e: not ctx.progress.stats(e.id).solved),
    (("falhados", "failed"),
     lambda ctx, e: ctx.progress.stats(e.id).failures > 0),
    (("feitos", "done"), lambda ctx, e: ctx.progress.stats(e.id).solved),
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
            keys.Key("f", keys.Act.SETTINGS, "tecla.filtro"),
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
            rows.append((ctx.mark(exercise), str(number), title))
        canvas.rows(rows)

        if not self.page.visible:
            canvas.blank().text(L(
                "Nada com este filtro. Carrega **f** para mudar.",
                "Nothing with this filter. Press **f** to change it.",
                "Rien avec ce filtre. Appuie sur **f** pour le changer."),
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
            return nav.push(Exercise(exercise))
        if action is keys.Act.DEFAULT:
            nxt = ctx.next_exercise(self.name)
            if nxt is None:
                return nav.stay(L(
                    "Já resolveste tudo o que está destrancado aqui.",
                    "You have already solved everything open here."))
            self.page.focus(nxt)
            return nav.push(Exercise(nxt))
        if action is keys.Act.SETTINGS:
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
#  Timed exam
# ===========================================================================

#: How long an exam session lasts. The real rank 02 exam gives three hours.
DURACAO_EXAME = 180


class ExamSetup(nav.Base):
    """The exam entry in the menu — now a signpost, not the session itself.

    Exams used to be typed inside the app, but writing a whole C file at a
    prompt was a maze. They now run through `drill`'s folder + editor flow,
    which does not live inside the TUI — so this screen explains the exam and
    hands over the command (`ft42 exam`) instead of hosting the session.
    """

    crumb = "crumb.cronometro"

    def __init__(self, minutos: int = DURACAO_EXAME) -> None:
        self.minutos = minutos
        self.page: Page | None = None

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def _rows(self, ctx) -> list:
        ranks = sorted({e.id.split("/")[1][:2] for e in ctx.exame})
        rows = []
        for rank in ranks:
            pool = ctx.track(f"exame/{rank}")
            livres = sum(1 for e in pool if ctx.learner.can_do(e.id))
            rows.append((rank, len(pool), livres))
        return rows

    def draw(self, ctx, canvas: Canvas) -> None:
        if self.page is None:
            self.page = Page(self._rows(ctx))
        else:
            self.page.replace(self._rows(ctx))

        canvas.text(L(
            "O exame corre numa **pasta com o teu editor**, como o exame real: "
            "o enunciado fica num ficheiro, respondes no teu editor e `grademe` "
            "compila e corre os testes — um por nível, contra o relógio.",
            "The exam runs in a **folder with your editor**, like the real one: "
            "the subject goes to a file, you answer in your editor and `grademe` "
            "compiles and runs the tests — one per level, against the clock.",
            "L'examen se déroule dans un **dossier avec ton éditeur**, comme le "
            "vrai : l'énoncé va dans un fichier, tu réponds dans ton éditeur et "
            "`grademe` compile et lance les tests — un par niveau, contre la "
            "montre."),
            indent="  ",
        )
        canvas.blank().label(L("de que rank", "which rank", "quel rang"))
        rows = []
        for number, (rank, total, livres) in enumerate(self.page.visible, 1):
            plural = (L("exercício", "exercise") if total == 1
                      else L("exercícios", "exercises"))
            rows.append((
                ctx.palette.grey("·"), str(number), f"rank {rank}",
                f"{total} {plural} · {livres} "
                + L("ao teu alcance", "within your reach"), False,
            ))
        canvas.options(rows)
        canvas.blank()
        canvas.text(L(
            "Sai (q) e corre na linha de comandos, por exemplo "
            "`ft42 exam --rank 03 --minutes 120`.",
            "Quit (q) and run it on the command line, e.g. "
            "`ft42 exam --rank 03 --minutes 120`.",
            "Quitte (q) et lance-le en ligne de commande, p. ex. "
            "`ft42 exam --rank 03 --minutes 120`."),
            indent="  ",
        )

    def on_key(self, ctx, action):
        if self.page is None:
            self.page = Page(self._rows(ctx))
        if isinstance(action, int):
            escolhido = self.page.pick(action)
            if escolhido is None:
                return nav.stay(L("Esse número não está na lista.", "That number is not on the list.", "Ce numéro n'est pas dans la liste."))
            rank, _, _ = escolhido
            #: The exam is a folder+editor flow now, which does not live inside
            #: the TUI; the screen hands over the exact command instead.
            return nav.stay(L(
                f"Para esse: sai (q) e corre `ft42 exam --rank {rank}`.",
                f"For that one: quit (q) and run `ft42 exam --rank {rank}`.",
                f"Pour celui-ci : quitte (q) et lance `ft42 exam --rank {rank}`."))
        if action is keys.Act.NEXT_PAGE:
            self.page.next()
            return nav.STAY
        if action is keys.Act.PREV_PAGE:
            self.page.prev()
            return nav.STAY
        return nav.STAY


# ===========================================================================
#  Exercise
# ===========================================================================


class Exercise(nav.Base):
    def __init__(self, exercise) -> None:
        self.exercise = exercise
        self.crumb = f"{exercise.id.split('/')[1]} {exercise.title}"
        self.report: Report | None = None
        self.revealed = False
        self.started = time.monotonic()

    def extra_keys(self):
        return (
            keys.Key("", keys.Act.DEFAULT,
                     "tecla.corrigir" if self.no_editor else "tecla.escrever"),
            keys.Key("p", keys.Act.HINT, "tecla.pista"),
            keys.Key("s", keys.Act.SOLUTION, "tecla.solucao"),
            keys.Key("b", keys.Act.LIBRARY, "tecla.biblioteca"),
            keys.Key("j", keys.Act.DECLARE, "tecla.declarar"),
            keys.Key("l", keys.Act.SKIP, "tecla.saltar"),
        )

    def wants_text(self) -> bool:
        """Here what is typed is the answer, not a key."""
        return True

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

    @property
    def no_editor(self) -> bool:
        """Whether the answer is written in the person's editor, not here.

        It is the exams: nobody writes a C program line by line at a prompt.
        Whoever opened one from the menu looked for where to hand in the file
        and found a screen asking for lines and a lone `.`. It is the same
        folder as `ft42 drill`, so what is written in one is graded by the other.
        """
        return _is_c_exercise(self.exercise)

    def draw(self, ctx, canvas: Canvas) -> None:
        stats = ctx.progress.stats(self.exercise.id)
        meta = L(f"nível {self.exercise.level.value} · {stats.attempts} "
                 "tentativa(s)",
                 f"level {self.exercise.level.value} · {stats.attempts} "
                 "attempt(s)")
        if stats.solved:
            meta += " · " + ctx.palette.green(L("resolvido", "solved", "résolu"))
        #: They wrap like the rest: in a narrow terminal, `write the file
        #: palindromo_recursivo.c` ran off the margin.
        for linha in reflow(meta, canvas.width, " "):
            canvas.raw(ctx.palette.grey(linha))
        if getattr(self.exercise, "filename", None):
            for linha in reflow(
                    L("escreve o ficheiro", "write the file", "écris le fichier")
                    + f" {self.exercise.filename}", canvas.width, " "):
                canvas.raw(ctx.palette.grey(linha))
        #: The warning, when this comes above where the person is.
        #:
        #: It used to be a **screen** in front of the exercise, and a screen in
        #: front is a door: whoever came in to do something else could not. The
        #: information is useful — this needs things you have not seen yet, and
        #: knowing that before hitting your head saves time — but it is a
        #: warning, and a warning is read beside the work, not instead of it.
        falta = ctx.learner.study_path(self.exercise.id)
        if falta and not ctx.progress.stats(self.exercise.id).solved:
            nomes = ", ".join(c.name for c in falta[:3])
            if len(falta) > 3:
                nomes += L(f", e mais {len(falta) - 3}",
                           f", and {len(falta) - 3} more")
            canvas.blank()
            canvas.entry(
                L("↑ aviso", "↑ note", "↑ note"),
                L(f"isto costuma vir depois de: {nomes}. **b** abre a página "
                  "do conceito, **j** diz que já sabes — e ninguém te impede "
                  "de o fazer agora.",
                  f"this usually comes after: {nomes}. **b** opens the "
                  "concept's page, **j** says you already know it — and "
                  "nothing stops you from doing it now."),
            )

        canvas.blank()
        if self.no_editor:
            _draw_enunciado(canvas, self.exercise.statement)
        else:
            canvas.text(self.exercise.statement, indent=" ")

        if self.report is not None:
            canvas.blank()
            _draw_report(ctx, canvas, self.report)

        if self.revealed:
            guia = rendu.orienta(ctx, self.exercise)
            if guia.reveals_solution:
                canvas.blank().label(L("solução", "solution", "solution"))
                for line in guia.solution.splitlines():
                    canvas.raw("    " + ctx.palette.amber(line))
                canvas.blank()
                canvas.text(guia.explanation, indent="  ")

        canvas.blank()
        if self.no_editor:
            canvas.entry(L("resposta", "answer", "réponse"),
                         f"`{_curto(rendu.resposta(ctx.pasta, self.exercise))}`")
            canvas.text(L(
                "Escreve a resposta nesse ficheiro, no teu editor, e grava. "
                "Aqui, **enter** corrige.",
                "Write your answer in that file, in your editor, and save it. "
                "Here, **enter** grades it.",
                "Écris ta réponse dans ce fichier, dans ton éditeur, et "
                "enregistre. Ici, **entrée** corrige."),
                indent="  ",
            )
        elif self.whole_file:
            canvas.text(L(
                f"Escreve o ficheiro. Uma linha com só **{END}** submete.",
                f"Write the file. A line with only **{END}** submits it.",
                f"Écris le fichier. Une ligne avec seulement **{END}** le "
                "soumet."),
                indent="  ",
            )
        else:
            canvas.text(L("Escreve a resposta e carrega enter.",
                          "Type your answer and press enter.",
                          "Écris ta réponse et appuie sur entrée."),
                        indent="  ")

    def on_key(self, ctx, action):
        if action is keys.Act.SKIP:
            return nav.POP

        if action is keys.Act.DECLARE:
            #: It unlocks nothing — nothing is locked. It removes the warning,
            #: adjusts the ladder and changes what `enter` proposes next.
            falta = ctx.learner.study_path(self.exercise.id)
            if not falta:
                return nav.stay(L("Já não falta nada para este exercício.",
                                  "Nothing is missing for this exercise any "
                                  "more."))
            ctx.progress.declare(*[c.id for c in falta])
            ctx.reload_learner()
            nomes = ", ".join(c.name for c in falta[:3])
            mais = len(falta) - 3
            return nav.stay(L(
                f"Declarado: {nomes}"
                f"{' e mais ' + str(mais) if mais > 0 else ''}."
                " Não conta como conquistado.",
                f"Declared: {nomes}"
                f"{' and ' + str(mais) + ' more' if mais > 0 else ''}."
                " It does not count as earned."))

        if action is keys.Act.LIBRARY:
            cid = ctx.page_concept(self.exercise)
            if cid is None:
                return nav.stay(L(
                    "Este exercício ainda não tem página associada.",
                    "This exercise has no library page yet."))
            return nav.push(LibraryPage(cid))

        if action is keys.Act.HINT:
            guia = rendu.orienta(ctx, self.exercise)
            if guia.hint:
                return nav.stay(L("pista: ", "hint: ", "indice : ")
                                + guia.hint)
            if guia.reveals_solution:
                self.revealed = True
                return nav.STAY
            return nav.stay(L("Sem mais pistas. Experimenta uma resposta.",
                              "No more hints. Try an answer.",
                              "Plus d'indices. Essaie une réponse."))

        if action is keys.Act.SOLUTION:
            guia = rendu.orienta(ctx, self.exercise)
            if guia.reveals_solution:
                self.revealed = True
                return nav.STAY
            return nav.stay(L(
                f"A solução aparece depois de {guia.attempts_left} "
                "tentativa(s) falhada(s).",
                f"The solution shows after {guia.attempts_left} more failed "
                "attempt(s)."))

        if action is keys.Act.DEFAULT and self.no_editor:
            return self._corrige_o_ficheiro(ctx)

        if action is keys.Act.DEFAULT:
            # Enter on its own: for whoever wants to write a multi-line answer
            # without the first line already counting.
            extra = _read_lines(ctx, always=self.whole_file)
            if extra is None or not extra.strip():
                return nav.stay(L("Não escreveste nada.",
                                  "You did not write anything.",
                                  "Tu n'as rien écrit."))
            return self._submit(ctx, extra)

        return nav.STAY

    def on_text(self, ctx, text: str) -> nav.Step:
        """The first line already written; keeps reading until an empty line."""
        if self.no_editor:
            if text.strip().lower() in ("g", "grademe", "grade"):
                return self._corrige_o_ficheiro(ctx)
            alvo = _curto(rendu.resposta(ctx.pasta, self.exercise))
            return nav.stay(L(
                f"A resposta não se escreve aqui: escreve-a em `{alvo}`, no "
                "teu editor, e carrega enter para corrigir.",
                f"The answer is not typed here: write it in `{alvo}`, in your "
                "editor, and press enter to grade it.",
                f"La réponse ne s'écrit pas ici : écris-la dans `{alvo}`, "
                "dans ton éditeur, et appuie sur entrée pour corriger."))
        rest = _read_lines(ctx, first=text, always=self.whole_file)
        if rest is None:
            return nav.stay(L("Resposta cancelada.", "Answer cancelled.",
                              "Réponse annulée."))
        return self._submit(ctx, rest)

    def _corrige_o_ficheiro(self, ctx) -> nav.Step:
        """Grades the file in `rendu/`; the first time, it prepares the folder.

        The folder only appears on enter and not on opening the screen: whoever
        is just reading statements does not get a folder in their home.
        """
        pasta = ctx.pasta
        alvo = rendu.resposta(pasta, self.exercise)
        onde = ""
        try:
            #: Before preparing: an exercise with a starter file creates the
            #: answer, and grading it at once would be a failure nobody wrote.
            havia = alvo.is_file()
            if not rendu.preparado(pasta, self.exercise):
                guardada = rendu.prepara(ctx, pasta, self.exercise)
                if guardada is not None:
                    onde = rendu.guardada(_curto(guardada))
            if havia:
                return _junta(
                    self._submit(ctx, alvo.read_text(errors="replace")), onde)
        except OSError as erro:
            return nav.stay(L(
                f"Não consegui usar `{_curto(pasta)}`: {erro.strerror}.",
                f"Could not use `{_curto(pasta)}`: {erro.strerror}.",
                f"Impossible d'utiliser `{_curto(pasta)}` : "
                f"{erro.strerror}."))
        enunciado = _curto(pasta / "subject")
        return _junta(nav.stay(L(
            f"Ainda não há resposta. Cria `{_curto(alvo)}` no teu editor e "
            f"carrega enter outra vez. O enunciado está em `{enunciado}`.",
            f"There is no answer yet. Create `{_curto(alvo)}` in your editor "
            f"and press enter again. The statement is in `{enunciado}`.",
            f"Pas encore de réponse. Crée `{_curto(alvo)}` dans ton éditeur et "
            f"appuie encore sur entrée. L'énoncé est dans `{enunciado}`.")),
            onde)

    def _submit(self, ctx, answer: str) -> nav.Step:
        elapsed = time.monotonic() - self.started
        self.report, gravado = rendu.avalia(ctx, self.exercise, answer, elapsed)
        self.started = time.monotonic()
        aviso = ("" if gravado
                 else rendu.nao_gravou(_curto(ctx.progress.path)))

        if self.report.resolvido:
            return _junta(self._avanca(ctx, elapsed), aviso)

        if rendu.orienta(ctx, self.exercise).reveals_solution:
            self.revealed = True
        return nav.stay(aviso)

    def _avanca(self, ctx, elapsed: float) -> nav.Step:
        """Got it right: moves to the next one, with the explanation on top.

        Before, a correct answer showed «✔ correct» and stayed there: to carry
        on, you had to go back to the list and choose the next one. Whoever is
        doing twenty exercises in a row made that detour twenty times.

        **The explanation comes in the message**, and it is not an extra: until
        now, the text that teaches the concept only appeared to whoever failed
        three times. Whoever got it right the first time never read it.

        It is a `replace` and not a `push`: solving thirty exercises in a row
        must not leave a stack of thirty screens behind.
        """
        primeiro = (self.exercise.explanation or "").strip().split("\n\n")[0]
        primeiro = " ".join(primeiro.split())
        #: The time only appears when it says something: «solved in 0s» is
        #: noise, and whoever takes three minutes on an exercise wants to know.
        quanto = L(f" em {elapsed:.0f}s", f" in {elapsed:.0f}s") \
            if elapsed >= 5 else ""
        casos = ""
        if self.report is not None and self.report.total_cases:
            casos = (f", {self.report.passed_cases}/"
                     f"{self.report.total_cases} " + L("casos", "cases"))
        feito = L(f"✔ correcto — **{self.exercise.title}** "
                  f"resolvido{quanto}{casos}.",
                  f"✔ correct — **{self.exercise.title}** "
                  f"solved{quanto}{casos}.")
        seguinte = ctx.next_after(self.exercise)
        if seguinte is None:
            return nav.stay(
                f"{feito} " + L("E acabaste tudo o que havia.",
                                "And you finished everything there was.")
                + f" {primeiro}"
            )
        numero = seguinte.id.split("/")[1]
        return nav.replace(
            Exercise(seguinte),
            f"{feito} {primeiro}\n\n" + L("A seguir:", "Next:", "Ensuite :")
            + f" `{numero}` {seguinte.title}.",
        )


def nivel_rotulo(level) -> str:
    return level.label


def culpa(fault) -> str:
    return fault.rotulo


def _junta(step: nav.Step, linha: str) -> nav.Step:
    """The same step, with one more line to say."""
    return dataclasses.replace(
        step, message="\n\n".join(filter(None, (step.message, linha))))


def _is_c_exercise(exercise) -> bool:
    return exercise.id.startswith("exame/")


def _curto(caminho) -> str:
    """A path with the home as `~`: it fits on a line, and the shell takes it."""
    texto, casa = str(caminho), str(Path.home())
    return "~" + texto[len(casa):] if texto.startswith(casa + "/") else texto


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


#: Ends a hand-written file. A dot on its own is never a line of C or of
#: Makefile, and the empty line does not work: code has them by convention —
#: 42's Norm even requires one after the declarations. The first version used
#: the empty line and submitted three lines of an eight-line function.
END = "."


def _read_lines(ctx, first: str = "", always: bool = False) -> str | None:
    """Keeps reading lines until an empty one. `None` if the person cancels.

    A one-line answer — the normal case in the shell — is submitted at once,
    without requiring the empty line: whoever types `pwd` and presses enter
    expects something to happen. Only if the line ends in `\\` or opens a
    here-document is reading continued.

    With `always`, it always reads until an empty line. It is what the C and
    Makefile exercises need: there a whole file is written, and a single line is
    never a complete answer.
    """
    lines = [first] if first else []
    if lines and not always and not _wants_more(lines[-1]):
        return lines[0]
    if always:
        print(ctx.palette.grey(L(
            f"  (escreve o ficheiro; uma linha com só «{END}» submete)",
            f"  (write the file; a line with only «{END}» submits it)")))

    while True:
        try:
            line = _le_linha(ctx.palette.amber("  . " if lines else "  $ "))
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if always:
            # Here the empty line is part of the file.
            if line.strip() == END:
                return "\n".join(lines)
            lines.append(line)
            continue
        if not line.strip():
            return "\n".join(lines)
        lines.append(line)
        if not _wants_more(line) and len(lines) == 1:
            return lines[0]


_HEREDOC = ("<<", "<<-")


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
        or any(marker in stripped for marker in _HEREDOC)
        or stripped.endswith(("|", "&&", "||", "{", "then", "do"))
    )


#: The folder where the answer ran, in the compiler's errors and tracebacks.
#: The student has a file with a name; the temporary path is only noise.
_PASTA_DE_CORRER = re.compile(
    r"[^\s\"'(:]*/ft42-[a-z]+-[^/\s]+/(?:(?:usr|trabalho)/)?")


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


def _draw_report(ctx, canvas: Canvas, report: Report) -> None:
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
        titulo = torna_visivel(finding.title)
        if finding.fault.blames_student:
            canvas.raw("  " + ctx.palette.red(ctx.palette.bold("✘ " + titulo)))
        else:
            canvas.raw("  " + ctx.palette.amber(
                ctx.palette.bold("⚠ " + titulo))
                + ctx.palette.grey(f"  [{culpa(finding.fault)}]"))
        if finding.why:
            canvas.text(finding.why, indent="    ")
        if finding.fix:
            for line in reflow(finding.fix, canvas.width, "    "):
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
            mark = (ctx.mark(ctx.by_id[hit.id])
                    if hit.kind == "exercise" and hit.id in ctx.by_id
                    else ctx.palette.grey(" "))
            rows.append((mark, str(number), label))
        canvas.rows(rows)

    def on_key(self, ctx, action):
        if self.page is None:
            return nav.STAY
        if isinstance(action, int):
            hit = self.page.pick(action)
            if hit is None:
                return nav.stay(L("Esse número não está nesta página.", "That number is not on this page.", "Ce numéro n'est pas sur cette page."))
            if hit.kind == "exercise" and hit.id in ctx.by_id:
                return nav.push(Exercise(ctx.by_id[hit.id]))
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

    def extra_keys(self):
        return (keys.Key("b", keys.Act.LIBRARY, "tecla.ler_pagina"),)

    def draw(self, ctx, canvas: Canvas) -> None:
        concept = ctx.curriculum.concepts.get(self.concept_id)
        if concept is None:
            canvas.text(L("Esse conceito não existe.",
                          "That concept does not exist.",
                          "Ce concept n'existe pas."), indent="  ")
            return

        self.crumb = concept.name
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
                (ctx.mark(e), str(n), e.title)
                for n, e in enumerate(exercises, 1)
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
                                  "There is no page for this concept yet."))
            return nav.push(LibraryPage(self.concept_id))
        if isinstance(action, int) and getattr(self, "_exercises", None):
            if 1 <= action <= len(self._exercises):
                return nav.push(Exercise(self._exercises[action - 1]))
            return nav.stay(L("Esse número não está na lista.", "That number is not on the list.", "Ce numéro n'est pas dans la liste."))
        return nav.STAY


# ===========================================================================
#  Library
# ===========================================================================


class LibraryPage(nav.Base):
    """A library page."""

    def __init__(self, concept: str) -> None:
        self.concept = concept
        self.crumb = concept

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

        self.crumb = page.title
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
            teclas.append(keys.Key("t", keys.Act.SETTINGS, "tecla.como_testar"))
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
                    return nav.push(Exercise(ctx.by_id[ident]))
            if etapa.exercicios:
                return nav.push(Exercise(ctx.by_id[etapa.exercicios[0]]))
            return nav.stay(ctx.t("msg.sem_material", nome=etapa.nome))
        if action is keys.Act.DEFAULT:
            seguinte = plano.proximo(ctx.progress)
            if seguinte is None:
                return nav.stay(ctx.t("msg.tudo_feito"))
            return nav.push(Exercise(ctx.by_id[seguinte]))
        if action is keys.Act.SETTINGS and self.projeto.contrato:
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

    def extra_keys(self):
        #: The language was **written** at the top of this screen and could
        #: only be changed from the command line: whoever reads in French had to
        #: leave the tool to say so.
        return (keys.Key("l", keys.Act.SETTINGS, "tecla.lingua"),)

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
        if action is keys.Act.SETTINGS:
            from ..core.library import LANG_NAMES, LANGS

            seguinte = LANGS[(LANGS.index(ctx.lang) + 1) % len(LANGS)]
            ctx.set_lang(seguinte)
            return nav.stay(ctx.t("lingua.escolhida",
                              nome=LANG_NAMES.get(seguinte, seguinte)))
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

    def __init__(self, about: nav.Screen) -> None:
        self.about = about

    def draw(self, ctx, canvas: Canvas) -> None:
        rows = keys.describe(self.about.extra_keys(), self.about.paginated())
        #: How many are global, derived from the table. It was "the last six"
        #: written by hand, and a change in the table made the sentence false
        #: with nothing failing.
        onde = ctx.etiqueta(self.about.crumb)
        canvas.text(L(
            f"Teclas válidas em **{onde}**. "
            f"As últimas {keys.GLOBAL_ROWS} funcionam em qualquer ecrã.",
            f"Keys that work in **{onde}**. "
            f"The last {keys.GLOBAL_ROWS} work on every screen.",
            f"Touches valables dans **{onde}**. "
            f"Les {keys.GLOBAL_ROWS} dernières marchent sur tous les écrans."),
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
        #: The terminator is a `.` on its own and not an empty line, because
        #: 42's Norm requires an empty line after the declarations — with the
        #: empty line submitting, three lines of an eight-line function went on
        #: their own. The help kept saying "empty line" all that time, and a
        #: help that gives the wrong key is worse than none.
        canvas.text(L(
            f"Num **exame**, respondes no teu editor: o ecrã diz em que "
            f"ficheiro, e enter corrige. Num exercício de **Makefile** ou "
            f"**Python**, a resposta tem várias linhas: escreve `{END}` "
            f"sozinho numa linha para submeter. Num que pede um **comando**, "
            f"basta o enter.",
            f"In an **exam**, you answer in your editor: the screen says in "
            f"which file, and enter grades it. In a **Makefile** or "
            f"**Python** exercise, the answer has several lines: type `{END}` "
            f"alone on a line to submit. In one that asks for a **command**, "
            f"enter is enough.",
            f"Dans un **examen**, tu réponds dans ton éditeur : l'écran dit "
            f"dans quel fichier, et entrée corrige. Dans un exercice de "
            f"**Makefile** ou de **Python**, la réponse a plusieurs lignes : "
            f"écris `{END}` seul sur une ligne pour soumettre. Dans un qui "
            f"demande une **commande**, entrée suffit."),
            indent="  ",
        )
        canvas.blank().label(L("segurança", "safety", "sécurité"))
        canvas.text(jail.describe(), indent="  ")
