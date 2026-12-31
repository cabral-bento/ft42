"""The themes of a track: the page that opens it, and the one of each theme.

They come from `packs/ordem/` (`core/ordem.py`). A list with no themes opens as
it always did, in `screens.Track`: `do_trilho` is who knows which of the two.
"""

from __future__ import annotations

from ..core.a_seguir import Troco
from ..core.idioma import L
from . import keys, nav
from .biblioteca import EcraAssunto, LibraryIndex
from .exercicio import abre
from .keys import Act
from .screen import Canvas, Faixa, display_width, pad
from .screens import Track


def do_trilho(ctx, nome: str, titulo: str) -> nav.Screen:
    """The screen a list opens in, by its name in `Context.track`."""
    return (Temas if ctx.temas(nome) else Track)(nome, titulo)


class Temas(nav.Base):
    """The themes of a track, all in sight, and how much of each is done."""

    def __init__(self, name: str, title: str) -> None:
        self.name = name
        self.crumb = title

    def extra_keys(self):
        return (keys.Key("", Act.DEFAULT, "tecla.continuar"),
                keys.tecla(Act.FILTER, "tecla.lista_completa"))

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
        partes = ctx.t("tema.base"), ctx.t("tema.fundo")
        titulos = max(display_width(t.nome) for t in temas)
        #: Each count under its name; with no room, the names come before.
        colunas = 10 + titulos + sum(map(display_width, partes)) + 2
        em_colunas = colunas <= canvas.width
        cabeca = f" {ctx.t('tema.escolhe').upper()}"
        if em_colunas:
            canvas.raw(ctx.palette.grey(
                pad(cabeca, 10 + titulos) + "  ".join(partes)))
        else:
            canvas.raw(ctx.palette.grey(cabeca))
            canvas.text(" · ".join(partes), indent=" " * 8)
        marcas = ctx.tema
        rows = []
        for n, tema in enumerate(temas, 1):
            contas = [ctx.conta(ids) if ids else "—"
                      for ids in (tema.base, tema.fundo)]
            feitos, _, total = contas[0].partition("/")
            if n == aqui:
                marca = ctx.palette.cyan("→")
            elif feitos == total:
                marca = ctx.palette.green(marcas.marca_feito)
            elif not all(c.startswith(("0/", "—")) for c in contas):
                marca = ctx.palette.amber(marcas.marca_tentado)
            else:
                marca = ctx.palette.grey(marcas.marca_por_fazer)
            detalhe = "  ".join(
                pad(c, display_width(p), "right") for p, c in zip(
                    partes, contas)) if em_colunas else " · ".join(contas)
            rows.append((marca, str(n), tema.nome, detalhe, False))
        canvas.options(rows)
        canvas.segments([
            f"*→ {ctx.t('tema.aqui')}*",
            f"*{marcas.marca_feito} {ctx.t('tema.comeco_feito')}*",
            f"*{marcas.marca_tentado} {ctx.t('tema.a_meio')}*",
            f"*{marcas.marca_por_fazer} "
            + L("por fazer", "to do", "à faire") + "*"])

    def on_key(self, ctx, action):
        if isinstance(action, int):
            temas = ctx.temas(self.name)
            if not 0 < action <= len(temas):
                return nav.stay(ctx.t("lingua.fora"))
            return nav.push(UmTema(self.name, temas[action - 1]))
        if action is Act.DEFAULT:
            seguinte = ctx.para_continuar(self.name)
            if seguinte is None:
                return nav.stay(ctx.t("rank.nada_para_treinar"))
            return nav.push(abre(ctx, seguinte))
        if action is Act.FILTER:
            return nav.push(Track(self.name, "crumb.lista"))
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

    def _itens(self, ctx) -> list:
        self.partes = {
            ids: f"— {ctx.t(nome)} · {ctx.conta(ids)} "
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
