"""The library: a concept, its page, and the subjects the pages are in.

`screens.py` exports these screens too. What they need from it is imported when
they run, because it imports this file.
"""

from __future__ import annotations

from ..core import ranks
from ..core.idioma import L
from ..core.trilhos import TRILHOS
from . import keys, nav
from .keys import LETRAS, Act
from .screen import Canvas, display_width, pad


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


def _ensinam(ctx, conceito: str) -> list:
    """The exercises that teach it, in the order of study."""
    return [e for e in ctx.exercises if conceito in e.teaches]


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

        exercises = _ensinam(ctx, self.concept_id)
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
    """A library page, and from it to the exercises that teach it."""

    def __init__(self, concept: str, de_exercicio: bool = False) -> None:
        self.concept = concept
        self.crumb = concept
        self.de_exercicio = de_exercicio
        """Opened from an exercise: that one is what there is to go on with."""
        self.treino = ""
        """What enter does, for the bar."""

    def entra(self, ctx) -> nav.Step:
        page = ctx.page_for(self.concept)
        self.crumb = page.title if page else self.concept
        exercicios = _ensinam(ctx, self.concept)
        feitos = ctx.progress.tried(solved=True)
        self.treino = "" if self.de_exercicio or page is None else ctx.t(
            "tecla.treinar_isto" if exercicios else "tecla.sem_treino",
            feitos=sum(e.id in feitos for e in exercicios),
            total=len(exercicios))
        return _so_fora_do_exame(ctx)

    def extra_keys(self):
        return (keys.Key("", Act.DEFAULT, self.treino),) if self.treino else ()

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
        if action is not Act.DEFAULT:
            return nav.STAY
        if self.de_exercicio:
            volta = LETRAS[Act.BACK]
            return nav.stay(L(
                f"Vieste de um exercício: **{volta}** volta a ele.",
                f"You came from an exercise: **{volta}** goes back to it.",
                f"Tu viens d'un exercice : **{volta}** y retourne."))
        exercicios = _ensinam(ctx, self.concept)
        return self._treina(ctx, exercicios) if exercicios \
            else self._abre_o_tema(ctx)

    def _treina(self, ctx, exercicios: list) -> nav.Step:
        from .screens import abre

        feitos = ctx.progress.tried(solved=True)
        por_fazer = [e for e in exercicios if e.id not in feitos]
        if not por_fazer:
            return nav.stay(L(
                "Já resolveste todos os exercícios que ensinam isto.",
                "You have solved every exercise that teaches this.",
                "Tu as résolu tous les exercices qui enseignent ceci."))
        fila = tuple(e.id for e in exercicios)
        #: After the last one it starts again, from the first.
        seguinte = ctx.next_after(exercicios[-1], fila)
        return nav.push(abre(
            ctx, seguinte if seguinte in por_fazer else por_fazer[0],
            fila=fila))

    def _abre_o_tema(self, ctx) -> nav.Step:
        """The first theme of the same subject."""
        from .temas import UmTema

        grupo = next((n for n, a in enumerate(ctx.library.assuntos, 1)
                      if self.concept in a.paginas), 0)
        for nome in (*(t.nome for t in TRILHOS), ranks.lista("01")):
            for tema in ctx.temas(nome):
                if tema.grupo == grupo:
                    return nav.Step(
                        nav.Outcome.PUSH, UmTema(nome, tema), L(
                            "A página não tem exercícios. Este tema é do "
                            "mesmo assunto.",
                            "The page has no exercises. This theme is of the "
                            "same subject.",
                            "La page n'a pas d'exercice. Ce thème est du même "
                            "sujet."))
        return nav.stay(L("Esta página não tem exercícios.",
                          "This page has no exercises.",
                          "Cette page n'a pas d'exercice."))


def _lista(ctx, canvas: Canvas, cabeca: str, coluna: str,
           linhas: list[tuple[bool, str, str]]) -> bool:
    """Numbered names, whether each one is known already, and a count under
    `coluna`. Returns whether the counts are there: they go when they would
    cut a name."""
    nomes = max((display_width(nome) for _, nome, _ in linhas), default=0)
    nomes = max(nomes, display_width(cabeca) - 7)
    margem = 6 + len(str(len(linhas)))
    com_conta = margem + nomes + 2 + display_width(coluna) <= canvas.width
    canvas.raw(ctx.palette.grey(
        pad(f" {cabeca.upper()}", margem + nomes + 2) + coluna
        if com_conta else f" {cabeca.upper()}"))
    canvas.rows([
        (ctx.palette.green(ctx.tema.marca_feito) if sabe
         else ctx.palette.grey(ctx.tema.marca_por_fazer), str(n),
         pad(nome, nomes) + "  " + ctx.palette.grey(
             pad(conta, display_width(coluna), "right"))
         if com_conta else nome)
        for n, (sabe, nome, conta) in enumerate(linhas, 1)])
    return com_conta


class LibraryIndex(nav.Base):
    """The library: its subjects, all in sight."""

    crumb = "crumb.biblioteca"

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

    def draw(self, ctx, canvas: Canvas) -> None:
        from ..core.library import LANG_NAMES
        feitas, total = ctx.library.coverage(ctx.library.concepts)[ctx.lang]
        #: Three segments on a single line overflowed in a narrow terminal.
        #: They join while they fit, and what does not fit drops to the next
        #: line — instead of running off the margin and misaligning the rest.
        canvas.segments([
            L("língua", "language", "langue")
            + f": **{LANG_NAMES.get(ctx.lang, ctx.lang)}**",
            f"{feitas}/{total} " + L("traduzidas", "translated", "traduites"),
        ])
        if not ctx.message:
            canvas.blank()
        _lista(ctx, canvas, L("sobre o que queres ler",
                              "what do you want to read about",
                              "sur quoi veux-tu lire"),
               L("páginas", "pages", "pages"),
               [(ctx.learner.mastered.issuperset(a.paginas), a.nome,
                 str(len(a.paginas))) for a in ctx.library.assuntos])
        procura = f"**{LETRAS[Act.SEARCH]}malloc**"
        canvas.text(L(f"Não sabes em que assunto está? Escreve {procura}.",
                      f"Not sure which subject it is in? Type {procura}.",
                      f"Tu ne sais pas dans quel sujet ? Écris {procura}."))

    def on_key(self, ctx, action):
        if isinstance(action, int):
            if not 0 < action <= len(ctx.library.assuntos):
                return nav.stay(ctx.t("lingua.fora"))
            return nav.push(EcraAssunto(ctx.library.assuntos[action - 1]))
        return nav.STAY


class EcraAssunto(nav.Base):
    """The pages of a subject, and how much of each was practised."""

    def __init__(self, assunto) -> None:
        self.assunto = assunto
        self.crumb = assunto.nome

    def entra(self, ctx) -> nav.Step:
        return _so_fora_do_exame(ctx)

    def outra_tecla(self, ctx, letra: str) -> str:
        return LibraryIndex().outra_tecla(ctx, letra)

    def draw(self, ctx, canvas: Canvas) -> None:
        feitos = ctx.progress.tried(solved=True)
        linhas = []
        for cid in self.assunto.paginas:
            ids = [e.id for e in _ensinam(ctx, cid)]
            linhas.append((
                cid in ctx.learner.mastered, ctx.page_for(cid).title,
                f"{sum(i in feitos for i in ids)}/{len(ids)}" if ids else "—"))
        com_conta = _lista(
            ctx, canvas, L("páginas", "pages", "pages"),
            L("exercícios", "exercises", "exercices"),
            linhas)
        canvas.blank()
        canvas.segments([
            f"*{ctx.tema.marca_feito} "
            + L("já sabes", "you know it", "tu connais") + "*",
            L("*— sem exercícios*", "*— no exercises*", "*— sans exercice*")
            if com_conta else ""])

    def on_key(self, ctx, action):
        if isinstance(action, int):
            if not 0 < action <= len(self.assunto.paginas):
                return nav.stay(ctx.t("lingua.fora"))
            return nav.push(LibraryPage(self.assunto.paginas[action - 1]))
        return nav.STAY
