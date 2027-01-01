"""The themes of a track: the page that opens it, and the one of each theme.

They come from `packs/ordem/` (`core/ordem.py`). A list with no themes opens as
it always did, in `screens.Track`: `do_trilho` is who knows which of the two.
"""

from __future__ import annotations

from ..core.a_seguir import Troco
from . import keys, nav
from .biblioteca import EcraAssunto, LibraryIndex
from .exercicio import abre
from .keys import Act
from .screen import Canvas, Faixa, Linha
from .screens import Track


def do_trilho(ctx, nome: str, titulo: str) -> nav.Screen:
    """The screen a list opens in, by its name in `Context.track`."""
    return (Temas if ctx.temas(nome) else Track)(nome, titulo)


class Temas(nav.Base):
    """The themes of a track, all in sight, and how much of each is done."""

    continua = True

    def __init__(self, name: str, title: str) -> None:
        self.name = name
        self.crumb = title

    def extra_keys(self):
        return (keys.Key("", Act.DEFAULT, "tecla.continuar"),)

    def faixa(self, ctx) -> Faixa:
        return self.a_seguir(ctx, ctx.para_continuar(self.name))

    def conta(self, ctx) -> str:
        return (f"{ctx.conta(e.id for e in ctx.track(self.name))} "
                f"{ctx.t('tema.feitos')}")

    def draw(self, ctx, canvas: Canvas) -> None:
        temas = ctx.temas(self.name)
        seguinte = ctx.para_continuar(self.name)
        aqui = next((n for n, t in enumerate(temas, 1)
                     if seguinte and seguinte.id in t.ids), 0)
        linhas = []
        for n, tema in enumerate(temas, 1):
            contas = tuple(ctx.conta(ids) if ids else "—"
                           for ids in (tema.base, tema.fundo))
            feitos, _, total = contas[0].partition("/")
            linhas.append(Linha(
                n, ctx.palette.bold(tema.nome) if n == aqui else tema.nome,
                contas, sinal="seguir" if n == aqui
                else "feito" if feitos == total
                else "tentado" if not all(c.startswith(("0/", "—"))
                                          for c in contas)
                else ""))
        canvas.lista(
            [*linhas, Linha(len(temas) + 1, ctx.t("crumb.lista"))],
            ctx.t("tema.titulo"), (ctx.t("tema.base"), ctx.t("tema.fundo")),
            ate=62, legenda={"feito": ctx.t("tema.comeco_feito"),
                             "tentado": ctx.t("tema.a_meio")})

    def on_key(self, ctx, action):
        if isinstance(action, int):
            temas = ctx.temas(self.name)
            if action == len(temas) + 1:
                return nav.push(Track(self.name, "crumb.lista"))
            if not 0 < action <= len(temas):
                return nav.stay(ctx.t("lingua.fora"))
            return nav.push(UmTema(self.name, temas[action - 1]))
        if action is Act.DEFAULT:
            seguinte = ctx.para_continuar(self.name)
            if seguinte is None:
                return nav.stay(ctx.t("rank.nada_para_treinar"))
            return nav.push(abre(ctx, seguinte))
        return nav.STAY


class UmTema(Track):
    """One theme: the list of a track, with only its exercises, in two parts."""

    def __init__(self, name: str, tema) -> None:
        super().__init__(name, tema.nome)
        self.crumb = tema.nome
        self.tema = tema
        self.partes: dict[tuple[str, ...], str] = {}

    def extra_keys(self):
        return (keys.Key("", Act.DEFAULT, "tecla.continuar"),
                keys.tecla(Act.LIBRARY, "tecla.ler_sobre"))

    def faixa(self, ctx) -> Faixa:
        seguinte = self._seguinte(ctx)
        fora = next((n for n, t in enumerate(ctx.temas(self.name), 1)
                     if seguinte and t != self.tema and seguinte.id in t.ids), 0)
        return self.a_seguir(ctx, seguinte, f"{seguinte.title} "
                             f"({ctx.t('tema.um', n=fora)})" if fora else "")

    def conta(self, ctx) -> str:
        return f"{ctx.conta(self.tema.ids)} {ctx.t('tema.feitos')}"

    def on_key(self, ctx, action):
        if action is Act.LIBRARY:
            assuntos = ctx.library.assuntos[self.tema.grupo - 1:]
            #: With no `biblioteca.toml`, the library says what it has.
            return nav.push(EcraAssunto(assuntos[0]) if assuntos
                            else LibraryIndex())
        return super().on_key(ctx, action)

    def _todos(self, ctx) -> list:
        self.partes = {
            ids: f"{ctx.t(nome)}, {ctx.conta(ids)} "
                 + ctx.t("tema.feitos")
            for nome, ids in (("tema.base", self.tema.base),
                              ("tema.fundo", self.tema.fundo))}
        return [ctx.by_id[i] for i in self.tema.ids if i in ctx.by_id]

    def _grupo(self, e) -> str:
        return self.partes[self.tema.parte_de(e.id)]

    def _seguinte(self, ctx):
        """In the theme while it has something to solve; then in the track."""
        return ctx.para_continuar(self.name, (Troco(self.tema.base), self.tema.ids))

    def _cabeca(self, ctx, canvas: Canvas) -> None:
        #: A theme of one page has nothing to say here.
        if self.page.many:
            canvas.raw(f" {ctx.palette.grey(self.page.caption)}")
