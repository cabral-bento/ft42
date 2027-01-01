"""The screens.

They all inherit from `nav.Base` and implement the same signature: which keys
they add, what they draw, and what they do with a key. None reads from the
keyboard nor handles the keys of `keys.GLOBAL` — that is the loop's, once only.

No letter is written here: a sentence that names a key asks `keys.LETRAS`.
"""

from __future__ import annotations

from functools import partial

from ..core import jail, ranks
from ..core.idioma import L
from ..contexto import MENU
from ..prova import tempo
from ..sessao import da_sessao
from . import keys, nav, terminal
from .biblioteca import ConceptScreen, LibraryIndex, LibraryPage
from .caminho import Percurso, Projects
from .exercicio import (
    AntesDoExame, ExercicioDaSessao, _linha_do, abre)
from .keys import LETRAS, Act
from .paginate import Page
from .screen import Canvas, Faixa, Linha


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

    crumb = "menu.lingua"

    def __init__(self, primeira: bool = False) -> None:
        self.primeira = primeira

    def faixa(self, ctx) -> Faixa:
        return Faixa("Escolhe a língua, choose your language, choisis ta "
                     "langue", (nav.escolhe_o_numero(),))

    def draw(self, ctx, canvas: Canvas) -> None:
        from ..core.library import LANG_NAMES, LANGS

        paginas = [c for c in ctx.curriculum.concepts if ctx.library.has(c)]
        cobertura = ctx.library.coverage(paginas)
        rows = []
        for number, code in enumerate(LANGS, 1):
            feitas, total = cobertura[code]
            rows.append(Linha(
                number, LANG_NAMES.get(code, code), detalhe=ctx.t(
                    "lingua.paginas", feitas=feitas, total=total),
                sinal="feito" if code == ctx.lang else ""))
        canvas.lista(rows, legenda={"feito": ctx.t("lista.em_uso")})
        canvas.blank()
        canvas.text(
            "Escreve o número, type the number, écris le numéro",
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

#: The options of the menu that an empty line comes before, when it fits.
GRUPOS = (MENU[0][0], "exame", "biblioteca")


def _com_o_trilho(ctx, exercise) -> str:
    """Its name on a screen of no track, which has to say which it is of."""
    #: The old ones in C are of a rank whose exam is in Python today.
    trilho = ranks.marca(exercise.id, ctx.lang) \
        or ctx.nome_do_trilho(exercise.id)
    return f"{exercise.title} ({trilho})"


def _continua(ctx) -> nav.Step:
    """Enter, on the screens that go on from where the person was."""
    seguinte = ctx.para_continuar()
    if seguinte is None:
        return nav.stay(L(
            "Já fizeste tudo. Escolhe um número para repetires um trilho.",
            "You have done everything. Pick a number to repeat a track.",
            "Tu as tout fait. Choisis un numéro pour refaire une piste."))
    corrida = da_sessao(ctx, seguinte)
    return nav.push(abre(ctx, seguinte) if corrida is None
                    else ExercicioDaSessao(corrida))


def _conta_do_menu(ctx, name: str) -> str:
    """How many are done in a line of `MENU`: rank 01 is not in two of them."""
    return ctx.conta(e.id for e in ctx.track(name) if name != "exame"
                     or ranks.lista_de(e.id) != "exame/01")


def _do_menu(ctx, name: str, title: str) -> nav.Screen:
    """What a line of `MENU` opens."""
    from .temas import do_trilho

    return Exames() if name == "exame" else do_trilho(ctx, name, title)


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

    crumb = "tecla.menu"
    logo = continua = True

    def __init__(self) -> None:
        self.page: Page | None = None
        self.perguntou = False

    def caminho(self, ctx, antes: list) -> list[str]:
        return []  # it is where every path starts

    def faixa(self, ctx) -> Faixa:
        seguinte = ctx.para_continuar()
        return self.a_seguir(ctx, seguinte,
                             seguinte and _com_o_trilho(ctx, seguinte))

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.continuar"),)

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
        """The options: key, title, detail, ready, and the count if it has one.

        Derived from `contexto.MENU` and the installed content. A new track
        enters the menu by adding a line there, not by touching here.
        """
        from ..core.project import load_subjects

        rows = []
        #: The path comes first because it is the question asked on opening:
        #: «where am I and what do I do now». The tracks are its raw material.
        onde = ctx.onde_estou()
        if onde is not None:
            plano = ctx.caminho(onde)
            rows.append(("path", ctx.t("menu.percurso"),
                         f"{ctx.t('percurso.milestone')} "
                         f"{onde.milestone:02d}, {onde.etiqueta}", True,
                         f"{plano.resolvidos(ctx.progress)}/"
                         f"{plano.total_exercicios}"))
        preparados = [r.numero for r in ranks.RANKS if r.lingua]
        rows += [(name, ctx.t(title), ctx.t(
            detail, de=preparados[1], ate=preparados[-1]), True,
                  _conta_do_menu(ctx, name)) for name, title, detail in MENU]
        rows.append((
            "biblioteca", ctx.t("menu.biblioteca"),
            ctx.t("menu.fechada" if ctx.sem_ajuda
                  else "menu.detalhe.biblioteca",
                  total=len(ctx.library.concepts)), True,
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
        #: Under a question about the folder, which takes three lines, there is
        #: no room for the title, and the last options would be out of sight.
        titulo = not ctx.pinta or len(canvas.lines) + len(
            self.page.visible) <= terminal.altura() - 6
        rows = []
        folga = not ctx.pinta or canvas.width >= 60 and len(
            canvas.lines) + len(self.page.visible) + 1 + len(GRUPOS) \
            + 2 * bool(ctx.nota_dos_arquivados) <= terminal.altura() - 5
        for number, (chave, title, detail, ready, *conta) in enumerate(
                self.page.visible, 1):
            if folga and rows and chave in GRUPOS:
                rows.append("")
            #: Only the `nerd` theme has icons: what the line is, before the
            #: title is read.
            icone = ctx.tema.icones.get(chave, "")
            rows.append(Linha(
                number, title if ready else ctx.palette.grey(title),
                tuple(conta),
                detail if ready else f"{detail}, {ctx.t('menu.por_construir')}",
                ctx.palette.amber(icone) if icone else ""))
        canvas.lista(rows, *((ctx.t("menu.titulo"), (
            ctx.t("tema.feitos").capitalize(),)) if titulo else ()))

        if ctx.nota_dos_arquivados:
            canvas.blank().raw(" " + ctx.palette.grey(ctx.nota_dos_arquivados))

    def on_key(self, ctx, action):
        from .definicoes import Definicoes

        if self.page is None:
            self.page = Page(self._rows(ctx))
        if isinstance(action, int):
            chosen = self.page.pick(action)
            if chosen is None:
                return nav.stay(L("Esse número não está na lista.", "That number is not on the list.", "Ce numéro n'est pas dans la liste."))
            name, title, _, ready, *_ = chosen
            if not ready:
                return nav.stay(L(f"O trilho {title} ainda não existe.", f"The {title} track does not exist yet."))
            if name == "path":
                return nav.push(Percurso())
            if name == "biblioteca":
                return nav.push(LibraryIndex())
            if name == "projetos":
                return nav.push(Projects())
            if name == "progresso":
                return nav.push(ProgressScreen())
            if name == "definicoes":
                return nav.push(Definicoes())
            return nav.push(_do_menu(ctx, name, title))
        if action is keys.Act.DEFAULT:
            return _continua(ctx)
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

    continua = True

    def __init__(self, name: str = "shell", title: str = "shell") -> None:
        self.name = name
        self.crumb = title
        self.filter = 0
        self.page: Page | None = None
        self.titulos: dict[str, str] = {}
        self.numeros: dict[str, int] = {}

    def extra_keys(self):
        return (
            keys.Key("", keys.Act.DEFAULT, "tecla.continuar"),
            keys.tecla(Act.FILTER, "tecla.filtro"),
        )

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def faixa(self, ctx) -> Faixa:
        return self.a_seguir(ctx, self._seguinte(ctx))

    def conta(self, ctx) -> str:
        return (f"{ctx.conta(e.id for e in ctx.track(self.name))} "
                f"{ctx.t('tema.feitos')}")

    def _todos(self, ctx) -> list:
        """The whole list: a number is a place in it, with any filter."""
        itens = ctx.track(self.name)
        self.titulos = {e.id: ctx.titulo_na_lista(e) for e in itens}
        return itens

    def numerados(self, ctx) -> list[str]:
        return [e.id for e in self._todos(ctx)]

    def _grupo(self, e) -> str:
        """The heading an exercise is under."""
        return self.titulos[e.id]

    def _seguinte(self, ctx):
        """What enter opens."""
        return ctx.para_continuar(self.name)

    def _abre(self, ctx, exercise) -> nav.Step:
        return nav.push(abre(ctx, exercise))

    def _refresh(self, ctx) -> None:
        _, keep = FILTERS[self.filter]
        todos = self._todos(ctx)
        self.numeros = {e.id: n for n, e in enumerate(todos, 1)}
        items = [e for e in todos if keep(ctx, e)]
        if self.page is None:
            self.page = Page(items, altura=lambda e, acima: 1
                             + (acima is None
                                or self._grupo(acima) != self._grupo(e))
                             + bool(ranks.ressalva(e.id, ctx.lang)))
        else:
            self.page.replace(items)

    def _cabeca(self, ctx, canvas: Canvas) -> None:
        name = L(*FILTERS[self.filter][0])
        canvas.segments([
            f"*{L('filtro:', 'filter:', 'filtre :')}* **{name}**",
            f"*{self.page.caption}*"])
        canvas.blank()

    def draw(self, ctx, canvas: Canvas) -> None:
        self._refresh(ctx)
        self._cabeca(ctx, canvas)

        rows = []
        grupo = None
        for exercise in self.page.visible:
            if self._grupo(exercise) != grupo:
                grupo = self._grupo(exercise)
                rows.append(grupo)
            rows.append(_linha_do(ctx, exercise, self.numeros[exercise.id]))
        canvas.lista(rows)

        if not self.page.visible:
            canvas.blank().text(L(
                f"Nada com este filtro. **{LETRAS[Act.FILTER]}** muda-o.",
                f"Nothing with this filter. **{LETRAS[Act.FILTER]}** changes "
                "it.",
                f"Rien avec ce filtre. **{LETRAS[Act.FILTER]}** le change."),
                indent="  ")

    def on_key(self, ctx, action):
        self._refresh(ctx)
        if isinstance(action, int):
            if not 0 < action <= len(self.numeros):
                return nav.stay(ctx.t("lingua.fora"))
            exercise = ctx.by_id[list(self.numeros)[action - 1]]
            self.page.focus(exercise)
            return self._abre(ctx, exercise)
        if action is keys.Act.DEFAULT:
            nxt = self._seguinte(ctx)
            if nxt is None:
                return nav.stay(ctx.t("rank.nada_para_treinar"))
            self.page.focus(nxt)
            return self._abre(ctx, nxt)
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

    crumb = "menu.exame"
    continua = True

    def faixa(self, ctx) -> Faixa:
        return Faixa(L("Escolhe o rank do exame que vais fazer",
                       "Choose the rank of the exam you are taking",
                       "Choisis le rank de l'examen que tu vas passer"),
                     (nav.escolhe_o_numero(),))

    def draw(self, ctx, canvas: Canvas) -> None:
        rows = []
        for n, rank in enumerate(ranks.RANKS, 1):
            aberto = rank.numero in ctx.com_exame
            ids = (() if aberto else rank.fila) or [
                e.id for e in ctx.track(ranks.lista(rank.numero))]
            detalhe = ctx.t(
                "rank.detalhe." + ("exame" if rank.exame
                                   else "exame_python" if aberto
                                   else rank.lingua or "nenhuma"))
            rows.append(Linha(
                n, f"Rank {rank.numero}", (ctx.conta(ids),)
                if rank.exame or aberto or rank.lingua == "c" else (),
                detalhe))
        canvas.lista(rows, "Rank", (ctx.t("tema.feitos").capitalize(),))

    def on_key(self, ctx, action):
        if not isinstance(action, int):
            return nav.STAY
        if not 0 < action <= len(ranks.RANKS):
            return nav.stay(ctx.t("lingua.fora"))
        numero = ranks.RANKS[action - 1].numero
        if numero == "01":
            from .temas import do_trilho

            return nav.push(do_trilho(ctx, ranks.lista(numero),
                                      f"Rank {numero}"))
        return nav.push(EcraRank(numero))


class EcraRank(nav.Base):
    """What ft42 has for one rank. Practising is first, and is what enter does.

    Rank 06 offers nothing: whoever trained there would believe it is an exam
    they are getting ready for.
    """

    continua = True

    def __init__(self, numero: str) -> None:
        self.rank = ranks.do(numero)
        self.crumb = f"Rank {numero}"

    def faixa(self, ctx) -> Faixa:
        if not self.rank.lingua:
            return Faixa(L("O ft42 ainda não prepara este exame",
                           "ft42 does not prepare you for this exam yet",
                           "ft42 ne prépare pas encore cet examen"),
                         (nav.faz(Act.BACK, ctx.t("tecla.voltar")),))
        return self.a_seguir(ctx, self._seguinte(ctx))

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.treinar"),) \
            if self.rank.lingua else ()

    def _seguinte(self, ctx):
        """What «Practise» opens."""
        if self.rank.fila:
            return ctx.para_continuar("python", ctx.filas(self.rank))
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
        aberto = rank.numero in ctx.com_exame
        #: The C ones of a Python rank: last, and never in its exam.
        antiga = [(ctx.t("rank.lista_antiga"),
                   ctx.t("rank.da_lista_antiga", total=total),
                   self._lista_antiga)] if rank.fila else []
        if rank.fila and not aberto:
            return [(ctx.t("rank.treinar_python"), treino, self._treina),
                    *antiga]
        if rank.fila:
            total = len(ctx.track(ranks.lista(rank.numero)))
        prova = ctx.prova
        exame = [(ctx.t("rank.exame"),
                  ctx.t("rank.do_exame", minutos=rank.minutos)
                  if prova is None else
                  ctx.t("rank.a_decorrer", falta=tempo(prova.restam)),
                  self._exame)] if aberto else []
        return [
            (ctx.t("rank.treinar_python" if rank.fila else "rank.treinar"),
             f"{ctx.t('rank.sem_relogio')}, {treino}", self._treina),
            *exame,
            (ctx.t("rank.lista"), ctx.t("rank.da_lista", total=total),
             self._lista),
            *antiga,
        ]

    def draw(self, ctx, canvas: Canvas) -> None:
        aviso = ranks.aviso(self.rank, ctx.lang, self.rank.numero
                            in ctx.com_exame).splitlines()
        for linha in aviso:
            canvas.text(linha, indent="  ")
        if aviso:
            canvas.blank()
        canvas.lista([
            Linha(n, titulo, detalhe=detalhe)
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
        return nav.push(abre(ctx, seguinte, filas=ctx.filas(self.rank)))

    def _exame(self, ctx) -> nav.Step:
        return nav.push(AntesDoExame(self.rank.numero))

    def _lista(self, ctx) -> nav.Step:
        from .temas import do_trilho

        return nav.push(do_trilho(ctx, ranks.lista(self.rank.numero),
                                  "crumb.lista"))

    def _lista_antiga(self, ctx) -> nav.Step:
        return nav.push(Track(f"exame/{self.rank.numero}", "crumb.lista"))


# ===========================================================================
#  Progress
# ===========================================================================


class ProgressScreen(nav.Base):
    crumb = "menu.progresso"
    continua = True

    def _tentados(self, ctx) -> set[str]:
        """Of the ones in the total: an id that ft42 no longer has, or does not
        have yet, made more tried than there are."""
        return ctx.progress.tried() & {e.id for e in ctx.exercises}

    def faixa(self, ctx) -> Faixa:
        vezes = sum(ctx.progress.stats(eid).attempts
                    for eid in self._tentados(ctx))
        s, seguinte = "s" * (vezes != 1), ctx.para_continuar()
        enter = self.o_enter(ctx) + (
            f": {_com_o_trilho(ctx, seguinte)}" if seguinte else "")
        return Faixa(L(
            f"Fizeste {ctx.solved} dos {ctx.total} exercícios, em {vezes} "
            f"tentativa{s}",
            f"You did {ctx.solved} of the {ctx.total} exercises, in {vezes} "
            f"attempt{s}",
            f"Tu as fait {ctx.solved} des {ctx.total} exercices, en {vezes} "
            f"tentative{s}"), (enter,), "informa")

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.continuar"),)

    def on_key(self, ctx, action):
        if action is keys.Act.DEFAULT:
            return _continua(ctx)
        if not isinstance(action, int):
            return nav.STAY
        linhas = [linha for _, _, linhas in self._listas(ctx)
                  for linha in linhas]
        if not 0 < action <= len(linhas):
            return nav.stay(ctx.t("lingua.fora"))
        return nav.push(linhas[action - 1][2]())

    def _listas(self, ctx) -> list:
        """Each list with its title, the name of its count, and its lines:
        name, count, and what opens. The numbers go on from one to the next."""
        trilhos = [(ctx.t(titulo), _conta_do_menu(ctx, nome),
                    partial(_do_menu, ctx, nome, ctx.t(titulo)))
                   for nome, titulo, _ in MENU]
        lacunas = [(c.name[:1].upper() + c.name[1:], "", partial(
            LibraryPage if ctx.library.has(c.id) else ConceptScreen, c.id))
            for c in ctx.learner.gaps()[:5]]
        falhados = [(_com_o_trilho(ctx, e), str(s.failures),
                     partial(abre, ctx, e))
                    for s in ctx.progress.weakest(
                        limit=5, candidates=self._tentados(ctx))
                    for e in (ctx.by_id[s.exercise],)]
        return [lista for lista in (
            (L("trilho", "track", "piste"), ctx.t("tema.feitos"), trilhos),
            (L("deixaste para trás: lê a página",
               "you left this behind: read the page",
               "laissé derrière toi : lis la page"), "", lacunas),
            (L("onde tropeças mais", "where you trip the most",
               "là où tu trébuches le plus"),
             L("falhas", "failures", "échecs"), falhados)) if lista[2]]

    def draw(self, ctx, canvas: Canvas) -> None:
        if ctx.nota_dos_arquivados:
            canvas.raw("  " + ctx.palette.grey(ctx.nota_dos_arquivados))
            canvas.blank()
        n = 1
        for titulo, coluna, linhas in self._listas(ctx):
            if n > 1:
                canvas.blank()
            canvas.lista(
                [Linha(m, nome, (conta,) if conta else ())
                 for m, (nome, conta, _) in enumerate(linhas, n)],
                titulo, (coluna.capitalize(),) if coluna else (), ate=43)
            n += len(linhas)


# ===========================================================================
#  Search
# ===========================================================================


class Search(nav.Base):
    def __init__(self, query: str) -> None:
        self.query = query
        self.crumb = L("Procura: ", "Search: ", "Recherche : ") + query
        self.page: Page | None = None

    def faixa(self, ctx) -> Faixa:
        self._procura(ctx)
        n = len(self.page.items)
        if not n:
            return Faixa(L("Nada encontrado", "Nothing found",
                           "Rien trouvé"), (nav.faz(Act.SEARCH, L(
                               "procurar outra palavra",
                               "search for another word",
                               "chercher un autre mot")),), "informa")
        s = "s" * (n > 1)
        return Faixa(L(f"Encontrei {n} resultado{s}", f"Found {n} result{s}",
                       f"{n} résultat{s}"), (nav.escolhe_o_numero(),),
                     "informa")

    def numerados(self, ctx) -> list[str]:
        self._procura(ctx)
        return [hit.id if hit.kind == "exercise" else ""
                for hit in self.page.items]

    def _procura(self, ctx) -> None:
        if self.page is None:
            self.page = Page(
                ctx.index.query(self.query, limit=60),
                altura=lambda hit, _: 1 + bool(
                    hit.kind == "exercise" and hit.id in ctx.by_id
                    and ranks.ressalva(hit.id, ctx.lang)))

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def draw(self, ctx, canvas: Canvas) -> None:
        self._procura(ctx)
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
        for number, hit in enumerate(self.page.visible, self.page.start + 1):
            rows.append(
                _linha_do(ctx, ctx.by_id[hit.id], number, (hit.badge,),
                          hit.detail)
                if hit.kind == "exercise" and hit.id in ctx.by_id
                else Linha(number, hit.title, (hit.badge,), hit.detail))
        canvas.lista(rows)

    def on_key(self, ctx, action):
        if self.page is None:
            return nav.STAY
        if isinstance(action, int):
            hit = self.page.pick(action)
            if hit is None:
                return nav.stay(ctx.t("lingua.fora"))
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
#  Help
# ===========================================================================


class Help(nav.Base):
    crumb = "crumb.ajuda"

    def __init__(self, about: nav.Screen, rolar: tuple = (),
                 raiz: bool = False, lista: bool = True) -> None:
        self.about = about
        #: As they were on the bar of that screen: `keys.describe`.
        self.rolar, self.raiz, self.lista = rolar, raiz, lista
        #: Over the exam, the clock on top is the one it has there.
        self.no_exame = about.no_exame

    def faixa(self, ctx) -> Faixa:
        onde = ctx.etiqueta(self.about.crumb)
        return Faixa(L(f"As teclas de: {onde}", f"The keys of: {onde}",
                       f"Les touches de : {onde}"),
                     (nav.faz(Act.BACK, ctx.t("tecla.voltar")),), "informa")

    def draw(self, ctx, canvas: Canvas) -> None:
        rows = keys.describe(nav.teclas(ctx, self.about), self.about.paginated(),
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
        if comando := self.about.comando(ctx):
            canvas.text(L("Para abrir isto fora do ft42:",
                          "To open this from outside ft42:",
                          "Pour ouvrir ceci hors de ft42 :")
                        + f" `{comando}`", indent="  ").blank()
        largura = max(len(k) for k, _ in rows)
        for k, label in rows:
            canvas.entry(k.ljust(largura), ctx.etiqueta(label))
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
