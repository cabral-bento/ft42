"""The path: the Common Core by milestone, one project, and the contracts."""

from __future__ import annotations

from ..core import ranks
from ..core.idioma import L
from . import keys, nav
from .biblioteca import LibraryPage
from .exercicio import abre
from .keys import Act
from .paginate import Page
from .screen import Canvas, Faixa


class Percurso(nav.Base):
    """The Common Core by milestone: the tool's spine.

    The content is organized by track because that is how it is written. The
    learner does not enter by track — they enter by where they are. This screen
    is the answer to the question «what do I do next», and it is what makes this
    a path instead of four lists of exercises.
    """

    crumb = "menu.percurso"

    def __init__(self) -> None:
        self.page: Page | None = None

    def extra_keys(self):
        return (keys.Key("", keys.Act.DEFAULT, "tecla.onde_estas"),)

    def faixa(self, ctx) -> Faixa:
        onde = ctx.onde_estou()
        return Faixa(L("Estás em: ", "You are at: ", "Tu en es à : ")
                     + onde.etiqueta, (self.o_enter(ctx),)) if onde \
            else super().faixa(ctx)

    def _rows(self, ctx) -> list:
        linhas = []
        for milestone, projetos in ctx.milestones().items():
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
                linhas.append((milestone, projeto, projeto.etiqueta,
                               " · ".join(partes)))
        return linhas

    def _refresh(self, ctx) -> None:
        linhas = self._rows(ctx)
        if self.page is None:
            self.page = Page(linhas, altura=lambda linha, acima: 1 + (
                acima is None or acima[0] != linha[0]))
        else:
            self.page.replace(linhas)

    def paginated(self) -> bool:
        return self.page.many if self.page else False

    def draw(self, ctx, canvas: Canvas) -> None:
        self._refresh(ctx)
        canvas.text(ctx.t("percurso.intro", quantos=len(ctx.projetos)),
                    indent="  ")
        canvas.raw("  " + ctx.palette.grey(self.page.caption))
        canvas.blank()
        rows = []
        atual = None
        for numero, (milestone, projeto, titulo, detalhe) in enumerate(
                self.page.visible, 1):
            if milestone != atual:
                atual = milestone
                rows.append(("", "", ctx.palette.grey(
                    f"— {ctx.t('percurso.milestone')} {milestone:02d}")))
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
        linha = self.page.pick(numero)
        return linha[1] if linha else None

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
        self.crumb = projeto.etiqueta
        self.vazio = False

    def entra(self, ctx):
        self.vazio = ctx.caminho(self.projeto).vazio
        return nav.STAY

    def faixa(self, ctx) -> Faixa:
        if self.vazio:
            return Faixa(L("Ainda não há aqui nada para treinar",
                           "There is nothing to practise here yet",
                           "Il n'y a encore rien à travailler ici"),
                         (nav.faz(Act.BACK, ctx.t("tecla.voltar")),))
        return self.a_seguir(ctx, ctx.no_projeto(ctx.caminho(self.projeto)))

    def extra_keys(self):
        teclas = [] if self.vazio else [
            keys.Key("", keys.Act.DEFAULT, "tecla.caminho")]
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
        if plano.etapas:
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
        if plano.vazio:
            canvas.text(ctx.t("percurso.vazio"), indent="  ")
            return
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
            if etapa.exercicios:
                seguinte = ctx.propoe((etapa.exercicios,)) \
                    or ctx.by_id[etapa.exercicios[0]]
                return nav.push(abre(ctx, seguinte, filas=ctx.filas_do(plano)))
            return nav.stay(ctx.t("msg.sem_material", nome=etapa.nome))
        if action is keys.Act.DEFAULT:
            if plano.vazio:
                return nav.stay(ctx.t("percurso.vazio"))
            seguinte = ctx.no_projeto(plano)
            if seguinte is None:
                return nav.stay(ctx.t("msg.tudo_feito"))
            return nav.push(abre(ctx, seguinte, filas=ctx.filas_do(plano)))
        if action is Act.TEST and self.projeto.contrato:
            return nav.push(Projects())
        return nav.STAY


class Projects(nav.Base):
    """The project contracts, and how the evaluation is run.

    The five contracts existed and were **not reachable from the menu** — only
    through the `ft42 project` command. In a tool whose first priority is
    navigation, a part that only exists if you already know it exists does not count.
    """

    crumb = "menu.projetos"

    def faixa(self, ctx) -> Faixa:
        return Faixa(L("Corre «ft42 project» na pasta do teu projeto",
                       "Run «ft42 project» in your project's folder",
                       "Lance «ft42 project» dans le dossier de ton projet"),
                     (nav.faz(Act.BACK, ctx.t("tecla.voltar")),))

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
