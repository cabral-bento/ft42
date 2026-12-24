"""The library: a concept, its page, and the index of all pages.

`screens.py` exports these screens too. What they need from it is imported when
they run, because it imports this file.
"""

from __future__ import annotations

from ..core.idioma import L
from . import keys, nav
from .keys import LETRAS, Act
from .paginate import Page
from .screen import Canvas


def _sem_biblioteca(ctx) -> str:
    """Why the library does not open now; empty when it does."""
    if not ctx.sem_ajuda:
        return ""
    return L("Durante o exame não há biblioteca, como na escola. Abre outra "
             "vez quando ele acabar.",
             "There is no library during an exam, as at school. It opens "
             "again when the exam is over.",
             "Pas de bibliothèque pendant l'examen, comme à l'école. Elle "
             "rouvre quand il est fini.")


def _so_fora_do_exame(ctx) -> nav.Step:
    """For the screens of the library to answer when one opens them.

    Here and not where they are opened from, which are many: the menu, a
    search, an exercise, a project, `ft42 read`.
    """
    porque = _sem_biblioteca(ctx)
    return nav.Step(nav.Outcome.POP, message=porque) if porque else nav.STAY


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
        from .screens import _linhas_do, nivel_rotulo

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
        from .screens import abre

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

    def _pagina(self, ctx) -> Page:
        nivel = {cid: c.level for cid, c in ctx.curriculum.concepts.items()}
        return Page(self._items(ctx), altura=lambda cid, acima: 1 + (
            acima is None or nivel[acima] != nivel[cid]))

    def _items(self, ctx) -> list:
        return [
            cid for cid in ctx.curriculum.concept_order()
            if ctx.library.has(cid)
        ]

    def draw(self, ctx, canvas: Canvas) -> None:
        from .screens import nivel_rotulo

        if self.page is None:
            self.page = self._pagina(ctx)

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
            self.page = self._pagina(ctx)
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
