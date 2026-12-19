"""Os ecrãs.

Todos herdam de `nav.Base` e implementam a mesma assinatura: que teclas
acrescentam, o que desenham, e o que fazem com uma tecla. Nenhum lê do teclado
nem trata de `v`, `i`, `/`, `?` ou `q` — isso é do laço, uma vez só.
"""

from __future__ import annotations

import time

from ..core import jail
from ..core.idioma import L
from ..core.curriculum import Level
from ..core.shellex import guidance_for
from ..core.verdict import Report
from . import keys, nav
from .paginate import Page
from .screen import Canvas, reflow, torna_visivel


# ===========================================================================
#  A primeira pergunta: a língua
# ===========================================================================


class Language(nav.Base):
    """A primeira coisa que a ferramenta pergunta a quem chega.

    A biblioteca existe em três línguas e a escolha estava escondida em dois
    sítios: um comando (`ft42 lingua fr`) e, mais tarde, uma tecla dentro da
    biblioteca. Quem abre a ferramenta pela primeira vez não conhece nenhum dos
    dois, e lê tudo na língua que alguém decidiu por ele.

    Por isso este ecrã é o primeiro, uma vez só: depois de escolher, troca-se
    pelo menu (`nav.replace`) para não ficar debaixo dele — senão o `i` voltava
    aqui para sempre. Muda-se outra vez pela opção **Língua** do menu ou pelo
    `l` da biblioteca.

    O rótulo está nas três línguas de propósito: quem precisa deste ecrã é
    precisamente quem pode não ler a primeira.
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
        #: Honestidade: os enunciados são em português. Prometer três línguas
        #: para tudo e entregar uma é pior do que dizer o que há. Vem na
        #: língua activa — na primeira vez, a de omissão, inglês.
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
            #: Enter sem escolher: fica com a que já está — na primeira vez, o
            #: inglês. Quem só quer começar não deve ter de decidir isto.
            if self.primeira:
                return nav.replace(Home())
            return nav.POP
        return nav.STAY


class Aspecto(nav.Base):
    """Escolher o aspecto. Dois, e vê-se a diferença no próprio ecrã.

    A fonte do terminal não é nossa — quem a escolhe é o emulador. O que esta
    ferramenta escolhe é o que desenha com ela: as réguas, as setas, as marcas
    de estado e o logótipo.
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
#  Início
# ===========================================================================


#: Trilhos por construir. Aparecem no menu de propósito: esconder o que falta
#: faz a ferramenta parecer menor do que é e deixa a pessoa sem saber o que vem.
#:
#: Está vazia: os projetos deixaram de estar por construir quando os cinco
#: contratos ficaram prontos, e o menu continuou a dizer que faltavam. A lista
#: fica aqui porque a próxima coisa a anunciar volta a entrar nela.
PLANNED: list[tuple[str, str, str]] = []


class Home(nav.Base):
    """O início é um menu de escolhas, não o exercício seguinte.

    A primeira versão abria com «a seguir» e **um** exercício. Esse exercício é
    sempre o primeiro destrancado do nível mais baixo — shell — e por isso quem
    abria a ferramenta via shell e mais nada. A pergunta foi exactamente essa:
    «porque é que aquilo só me aparece shell?». A resposta honesta era: porque o
    início decidia por ti e escondia os outros seis caminhos atrás de uma tecla
    que não se via.

    Agora o início é a lista do que há para fazer — os trilhos, a biblioteca, os
    projetos, o progresso — e o exercício seguinte é **uma** das opções, no
    enter, para quem quer continuar sem pensar. Escolher não é um extra; é a
    primeira coisa que a ferramenta devia perguntar.
    """

    crumb = "crumb.inicio"

    def __init__(self) -> None:
        self.page: Page | None = None

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.continuar_onde"),)

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def _rows(self, ctx) -> list:
        """As opções: chave, título, detalhe, pronta.

        Deriva de `TRACK_SPECS` e do conteúdo instalado. Um trilho novo entra no
        menu por acrescentar uma linha lá, não por se mexer aqui.
        """
        from ..app import TRACK_SPECS
        from ..core.project import load_subjects

        rows = []
        #: O percurso vem primeiro porque é a pergunta que se faz ao abrir:
        #: «onde estou e o que faço agora». Os trilhos são a matéria-prima
        #: dele.
        onde = ctx.onde_estou()
        if onde is not None:
            plano = ctx.caminho(onde)
            detalhe = (f"{ctx.t('percurso.milestone')} "
                       f"{onde.milestone:02d} · {onde.etiqueta} · "
                       f"{plano.resolvidos(ctx.progress)}/"
                       f"{plano.total_exercicios}")
            rows.append(("percurso", ctx.t("menu.percurso"), detalhe, True))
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
            "lingua", ctx.t("menu.lingua"),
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
            #: No tema `nerd` a marca é o ícone do trilho; no sóbrio é um
            #: ponto. O ícone diz o que a linha é antes de se ler o título.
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

        #: E o caminho guiado, para quem não quer escolher nada: continua de
        #: onde ficou. Deixou de ser o ecrã inteiro e passou a ser uma linha.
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
            if name == "percurso":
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
            if name == "lingua":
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
#  Trilho de shell
# ===========================================================================

FILTERS = [
    (("todos", "all"), lambda ctx, e: True),
    (("por fazer", "to do"), lambda ctx, e: not ctx.progress.stats(e.id).solved),
    (("falhados", "failed"),
     lambda ctx, e: ctx.progress.stats(e.id).failures > 0),
    (("feitos", "done"), lambda ctx, e: ctx.progress.stats(e.id).solved),
]


class Track(nav.Base):
    """Lista de um trilho. Serve qualquer pack sem saber qual é."""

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

        #: A legenda das marcas. O `↑` substituiu o cadeado: nada está
        #: trancado, e um cadeado dizia o contrário.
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
            #: Nada está trancado. Entrar num exercício acima do nível é
            #: uma escolha legítima; o aviso vai dentro dele.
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
#  Exame cronometrado
# ===========================================================================

#: Quanto dura uma sessão de exame. O exame real do rank 02 dá três horas.
DURACAO_EXAME = 180


class ExamSetup(nav.Base):
    """Arrancar uma sessão cronometrada a partir do menu.

    O modo de exame existe desde a 0.6.0 e só se chegava lá pelo comando
    `ft42 exame`: quem nunca lesse o README não sabia que a ferramenta o tinha.
    Numa ferramenta cuja primeira prioridade é a navegação, uma parte que só
    existe para quem já sabe que existe não conta.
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
            f"Uma sessão de **{self.minutos} minutos**. O cronómetro aparece no "
            "cabeçalho e, quando o tempo acabar, a sessão termina — como no "
            "exame real. O progresso fica guardado de qualquer forma.",
            f"A **{self.minutos}-minute** session. The clock shows in the header "
            "and, when time runs out, the session ends — like the real exam. "
            "Your progress is saved either way."),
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
            "Escreve o número do rank. Na linha de comandos é "
            "`ft42 exame --rank 03 --minutos 120`.",
            "Type the number of the rank. On the command line it is "
            "`ft42 exam --rank 03 --minutes 120`.",
            "Tape le numéro du rank. En ligne de commande : "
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
            rank, _, livres = escolhido
            ctx.start_clock(self.minutos)
            #: Um rank inteiro acima do nível não é motivo para recusar — e
            #: já não é motivo para nada: nada está trancado. Diz-se o que é,
            #: e entra-se.
            aviso = ("" if livres else L(
                     "Estes exercícios vêm acima de onde estás. Entra "
                     "mesmo assim: cada um avisa do que exige.",
                     "These exercises come above where you are. Go in "
                     "anyway: each one tells you what it needs."))
            return nav.Step(nav.Outcome.PUSH,
                            Track(f"exame/{rank}", L("exame", "exam", "examen") + f" {rank}"), aviso)
        if action is keys.Act.NEXT_PAGE:
            self.page.next()
            return nav.STAY
        if action is keys.Act.PREV_PAGE:
            self.page.prev()
            return nav.STAY
        return nav.STAY


# ===========================================================================
#  Exercício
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
            keys.Key("", keys.Act.DEFAULT, "tecla.escrever"),
            keys.Key("p", keys.Act.HINT, "tecla.pista"),
            keys.Key("s", keys.Act.SOLUTION, "tecla.solucao"),
            keys.Key("b", keys.Act.LIBRARY, "tecla.biblioteca"),
            keys.Key("j", keys.Act.DECLARE, "tecla.declarar"),
            keys.Key("l", keys.Act.SKIP, "tecla.saltar"),
        )

    def wants_text(self) -> bool:
        """Aqui o que se escreve é a resposta, não uma tecla."""
        return True

    @property
    def whole_file(self) -> bool:
        """Se a resposta é um ficheiro inteiro, em vez de um comando.

        Decide-se por **ter um `filename`**, e não por uma lista de prefixos de
        trilho: um exercício que pede um ficheiro diz como ele se chama, e um
        que pede um comando não. A primeira versão tinha a lista, o trilho de
        Python não entrou nela, e cada linha da resposta era submetida como se
        fosse um programa completo.
        """
        return bool(getattr(self.exercise, "filename", ""))

    def draw(self, ctx, canvas: Canvas) -> None:
        stats = ctx.progress.stats(self.exercise.id)
        meta = L(f"nível {self.exercise.level.value} · {stats.attempts} "
                 "tentativa(s)",
                 f"level {self.exercise.level.value} · {stats.attempts} "
                 "attempt(s)")
        if stats.solved:
            meta += " · " + ctx.palette.green(L("resolvido", "solved", "résolu"))
        #: Dobram como o resto: num terminal estreito, `escreve o ficheiro
        #: palindromo_recursivo.c` passava da margem.
        for linha in reflow(meta, canvas.width, " "):
            canvas.raw(ctx.palette.grey(linha))
        if getattr(self.exercise, "filename", None):
            for linha in reflow(
                    L("escreve o ficheiro", "write the file", "écris le fichier")
                    + f" {self.exercise.filename}", canvas.width, " "):
                canvas.raw(ctx.palette.grey(linha))
        #: O aviso, quando isto vem acima de onde a pessoa está.
        #:
        #: Era um **ecrã** à frente do exercício, e um ecrã à frente é uma
        #: porta: quem entrava para fazer outra coisa não conseguia. A
        #: informação é útil — isto exige coisas que ainda não viste, e saber
        #: isso antes de bater com a cabeça poupa tempo — mas é um aviso, e um
        #: aviso lê-se ao lado do trabalho, não em vez dele.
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
        canvas.text(self.exercise.statement, indent=" ")

        if self.report is not None:
            canvas.blank()
            _draw_report(ctx, canvas, self.report)

        if self.revealed:
            guia = guidance_for(self.exercise, ctx.progress)
            if guia.reveals_solution:
                canvas.blank().label(L("solução", "solution", "solution"))
                for line in guia.solution.splitlines():
                    canvas.raw("    " + ctx.palette.amber(line))
                canvas.blank()
                canvas.text(guia.explanation, indent="  ")

        canvas.blank()
        if self.whole_file:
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
            #: Não destranca nada — nada está trancado. Tira o aviso, acerta a
            #: escada e muda o que o `enter` propõe a seguir.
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
            guia = guidance_for(self.exercise, ctx.progress)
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
            guia = guidance_for(self.exercise, ctx.progress)
            if guia.reveals_solution:
                self.revealed = True
                return nav.STAY
            return nav.stay(L(
                f"A solução aparece depois de {guia.attempts_left} "
                "tentativa(s) falhada(s).",
                f"The solution shows after {guia.attempts_left} more failed "
                "attempt(s)."))

        if action is keys.Act.DEFAULT:
            # Enter sozinho: para quem quer escrever uma resposta de várias
            # linhas sem a primeira já contar.
            extra = _read_lines(ctx, always=self.whole_file)
            if extra is None or not extra.strip():
                return nav.stay(L("Não escreveste nada.",
                                  "You did not write anything.",
                                  "Tu n'as rien écrit."))
            return self._submit(ctx, extra)

        return nav.STAY

    def on_text(self, ctx, text: str) -> nav.Step:
        """A primeira linha já escrita; continua a ler até uma linha vazia."""
        rest = _read_lines(ctx, first=text, always=self.whole_file)
        if rest is None:
            return nav.stay(L("Resposta cancelada.", "Answer cancelled.",
                              "Réponse annulée."))
        return self._submit(ctx, rest)

    def _submit(self, ctx, answer: str) -> nav.Step:
        elapsed = time.monotonic() - self.started
        self.report = ctx.runner_for(self.exercise).check(answer)
        #: `resolvido` e nao `ok`: o `ok` diz «nada te culpa», e um exercicio
        #: mal configurado tambem nao culpa ninguem. Resolver e passar todos
        #: os casos -- senao, um exercicio estragado contava como feito e o
        #: avanco automatico levava a pessoa para o seguinte.
        passou = self.report.resolvido
        ctx.progress.record(
            self.exercise.id, passed=passou, seconds=elapsed
        )
        self.started = time.monotonic()

        if passou:
            ctx.learner.record_pass(self.exercise.id)
            return self._avanca(ctx, elapsed)

        if guidance_for(self.exercise, ctx.progress).reveals_solution:
            self.revealed = True
        return nav.STAY

    def _avanca(self, ctx, elapsed: float) -> nav.Step:
        """Acertou: segue para o seguinte, com a explicação por cima.

        Antes, uma resposta certa mostrava «✔ correcto» e ficava ali: para
        continuar, era preciso voltar à lista e escolher o próximo. Quem está a
        fazer vinte exercícios de seguida fazia vinte vezes esse desvio.

        **A explicação vem na mensagem**, e não é um extra: até aqui, o texto
        que ensina o conceito só aparecia a quem falhasse três vezes. Quem
        acertava à primeira nunca o lia.

        É um `replace` e não um `push`: resolver trinta exercícios de seguida
        não deve deixar uma pilha de trinta ecrãs atrás.
        """
        primeiro = (self.exercise.explanation or "").strip().split("\n\n")[0]
        primeiro = " ".join(primeiro.split())
        #: O tempo só aparece quando diz alguma coisa: «resolvido em 0s» é
        #: ruído, e quem leva três minutos num exercício quer saber.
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


def _is_c_exercise(exercise) -> bool:
    return exercise.id.startswith("exame/")


#: Termina um ficheiro escrito à mão. Um ponto sozinho nunca é uma linha de C
#: nem de Makefile, e a linha vazia não serve: o código tem-nas por convenção —
#: a Norma da 42 até exige uma depois das declarações. A primeira versão usava a
#: linha vazia e submetia três linhas de uma função de oito.
END = "."


def _read_lines(ctx, first: str = "", always: bool = False) -> str | None:
    """Continua a ler linhas até uma vazia. `None` se a pessoa cancelar.

    Uma resposta de uma linha — o caso normal na shell — submete-se logo, sem
    exigir a linha vazia: quem escreve `pwd` e carrega enter espera que aconteça
    algo. Só se a linha terminar em `\\` ou abrir um here-document é que se
    continua a ler.

    Com `always`, lê sempre até uma linha vazia. É o que os exercícios de C e de
    Makefile precisam: ali escreve-se um ficheiro inteiro, e uma linha só nunca
    é uma resposta completa.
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
            # Aqui a linha vazia faz parte do ficheiro.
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
    """Uma linha de uma resposta com várias, com as setas do `readline`.

    Deixa sair o `EOFError` e o `KeyboardInterrupt`: quem chama decide."""
    from .terminal import interativo, prompt_para_readline

    return input(prompt_para_readline(prompt) if interativo() else prompt)


def _wants_more(line: str) -> bool:
    """Se a linha deixa claro que a resposta continua.

    Evita pedir uma linha vazia a quem respondeu `pwd`, mas continua a aceitar
    scripts de várias linhas, que os exercícios 043 em diante exigem.
    """
    stripped = line.rstrip()
    return (
        stripped.endswith("\\")
        or any(marker in stripped for marker in _HEREDOC)
        or stripped.endswith(("|", "&&", "||", "{", "then", "do"))
    )


def _draw_report(ctx, canvas: Canvas, report: Report) -> None:
    #: `resolvido` e não `ok`: com a referência a não compilar, o `ok` é
    #: verdadeiro (nada culpa o aluno) e o ecrã dizia «✔ correcto 0/0 casos»
    #: a quem nem tinha sido avaliado. O achado do exercício é que tem de
    #: aparecer — e aparece, no ciclo de baixo, com a culpa entre parênteses.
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
            #: A evidência traz output de um programa: neutralizam-se as
            #: sequências de escape antes de ir para o terminal (ver V3).
            expected, _, got = torna_visivel(
                finding.evidence).partition("--- obtido:")
            #: O que vem antes de `esperado:` é como se correu o caso
            #: (argumentos, entrada). Aparecia dentro do bloco do esperado,
            #: como se fosse saída do programa.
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
        break  # um erro de cada vez; mais não ajuda a aprender


# ===========================================================================
#  Progresso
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
#  Procura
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
#  Conceito
# ===========================================================================


class ConceptScreen(nav.Base):
    """Um conceito: o que é, o que exige, e o caminho até lá.

    Faz o lugar da biblioteca até a fase 3 existir, e já responde à pergunta
    "como chego a isto?".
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
#  Biblioteca
# ===========================================================================


class LibraryPage(nav.Base):
    """Uma página da biblioteca."""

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
    """O Common Core por milestone: a espinha da ferramenta.

    O conteúdo está organizado por trilho porque é assim que se escreve. Quem
    aprende não entra por trilho — entra por onde está. Este ecrã é a resposta
    à pergunta «o que faço a seguir», e é o que torna isto um percurso em vez
    de quatro listas de exercícios.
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
    """O caminho de um projeto: o manual, os exercícios, e o teste.

    As etapas não são escritas à mão: saem dos conceitos que o subject
    pressupõe, ordenados pela escada, com os exercícios que os treinam. Por
    isso melhoram quando o conteúdo cresce.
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
    """Os contratos de projeto, e como se corre a avaliação.

    Os cinco contratos existiam e **não eram alcançáveis pelo menu** — só pelo
    comando `ft42 project`. Numa ferramenta cuja primeira prioridade é a
    navegação, uma parte que só existe se já souberes que existe não conta.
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
        #: Devolvia `None`, e o laço faz `step.message` a seguir: escrever um
        #: número neste ecrã rebentava a ferramenta com um AttributeError. Um
        #: ecrã tem de devolver sempre um passo, mesmo quando não faz nada.
        return nav.STAY


class LibraryIndex(nav.Base):
    """A biblioteca, navegável pela escada de conceitos."""

    crumb = "crumb.biblioteca"

    def __init__(self) -> None:
        self.page: Page | None = None

    def extra_keys(self):
        #: A língua estava **escrita** no topo deste ecrã e só se mudava pela
        #: linha de comandos: quem lê em francês tinha de sair da ferramenta
        #: para o dizer.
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
        #: Três segmentos numa linha só transbordavam num terminal estreito.
        #: Juntam-se enquanto couberem, e o que não couber desce para a linha
        #: seguinte — em vez de passar da margem e desalinhar o resto.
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
#  Ajuda
# ===========================================================================


class Help(nav.Base):
    crumb = "crumb.ajuda"

    def __init__(self, about: nav.Screen) -> None:
        self.about = about

    def draw(self, ctx, canvas: Canvas) -> None:
        rows = keys.describe(self.about.extra_keys(), self.about.paginated())
        #: Quantas são globais, derivado da tabela. Era "as seis últimas"
        #: escrito à mão, e uma mudança na tabela tornava a frase falsa sem
        #: nada falhar.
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
        #: O terminador é um `.` sozinho e não uma linha vazia, porque a Norma
        #: da 42 exige uma linha vazia depois das declarações — com a linha
        #: vazia a submeter, três linhas de uma função de oito iam sozinhas.
        #: A ajuda continuou a dizer "linha vazia" durante todo esse tempo, e
        #: uma ajuda que diz a tecla errada é pior que nenhuma.
        canvas.text(L(
            f"Num exercício que pede um **ficheiro**, a resposta tem várias "
            f"linhas: escreve `{END}` sozinho numa linha para submeter. "
            f"Num que pede um **comando**, basta o enter.",
            f"In an exercise that asks for a **file**, the answer has several "
            f"lines: type `{END}` alone on a line to submit. "
            f"In one that asks for a **command**, enter is enough.",
            f"Dans un exercice qui demande un **fichier**, la réponse a "
            f"plusieurs lignes : écris `{END}` seul sur une ligne pour "
            f"soumettre. Dans un qui demande une **commande**, entrée suffit."),
            indent="  ",
        )
        canvas.blank().label(L("segurança", "safety", "sécurité"))
        canvas.text(jail.describe(), indent="  ")
