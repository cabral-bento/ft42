"""The themes of a track: the page that opens it, and the one of each theme.

They come from `packs/ordem/` (`core/ordem.py`). A list with no themes opens as
it always did, in `screens.Track`: `do_trilho` is who knows which of the two.
"""

from __future__ import annotations

from . import keys, nav
from .biblioteca import EcraAssunto
from .keys import Act
from .screen import Canvas, display_width, pad, truncate
from .screens import Track, abre


def do_trilho(ctx, nome: str, titulo: str) -> nav.Screen:
    """The screen a list opens in, by its name in `Context.track`."""
    return (Temas if ctx.temas(nome) else Track)(nome, titulo)


def _abre_no_tema(ctx, exercise) -> nav.Step:
    """What is left of its part of the theme comes first, then the track."""
    return nav.push(abre(ctx, exercise, fila=ctx.parte(exercise.id)))


def _continuar(ctx, canvas: Canvas, exercise, onde: str = "") -> None:
    """What enter opens, on one line: at 80 columns twelve themes leave no room
    for two. On a narrow one, where they scroll anyway, the whole title."""
    if exercise is None:
        canvas.text(ctx.t("rank.tudo_feito"), indent="  ")
        return
    antes = f"{ctx.t('tecla.continuar')} — "
    onde = onde and f" ({onde})"
    #: The margin of `entry`, and the four marks it wraps the line with.
    livre = canvas.width - 14 - display_width(antes + onde)
    titulo = exercise.title if livre < 20 else truncate(exercise.title, livre)
    canvas.entry("enter", f"{antes}**{titulo}**{onde}")


class Temas(nav.Base):
    """The themes of a track, all in sight, and how much of each is done."""

    def __init__(self, name: str, title: str) -> None:
        self.name = name
        self.crumb = title.lower()

    def extra_keys(self):
        return (keys.Key("", Act.DEFAULT, "tecla.continuar"),
                keys.tecla(Act.FILTER, "tecla.lista_completa"))

    def draw(self, ctx, canvas: Canvas) -> None:
        temas = ctx.temas(self.name)
        seguinte = ctx.para_continuar(self.name)
        aqui = next((n for n, t in enumerate(temas, 1)
                     if seguinte and seguinte.id in t.ids), 0)
        _continuar(ctx, canvas, seguinte, ctx.t("tema.um", n=aqui)
                   if aqui else "")
        if not ctx.message:
            #: Under a message there is no row for it: the last theme went.
            canvas.blank()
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
        feitos = ctx.progress.tried(solved=True)
        marcas = ctx.tema
        rows = []
        for n, tema in enumerate(temas, 1):
            base, fundo = (
                (sum(i in feitos for i in ids), len(ids))
                for ids in (tema.base, tema.fundo))
            if n == aqui:
                marca = ctx.palette.cyan("→")
            elif base[0] == base[1]:
                marca = ctx.palette.green(marcas.marca_feito)
            elif base[0] or fundo[0]:
                marca = ctx.palette.amber(marcas.marca_tentado)
            else:
                marca = ctx.palette.grey(marcas.marca_por_fazer)
            contas = [f"{a}/{b}" if b else "—" for a, b in (base, fundo)]
            detalhe = "  ".join(
                pad(c, display_width(p), "right") for p, c in zip(
                    partes, contas)) if em_colunas else " · ".join(contas)
            rows.append((marca, str(n), tema.nome, detalhe, False))
        canvas.options(rows)
        canvas.segments([
            f"*→ {ctx.t('tema.aqui')}*",
            f"*{marcas.marca_feito} {ctx.t('tema.comeco_feito')}*",
            f"*{marcas.marca_tentado} {ctx.t('tema.a_meio')}*",
            f"*{ctx.t('tema.livre')}*"])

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
            return _abre_no_tema(ctx, seguinte)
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

    def on_key(self, ctx, action):
        if action is Act.LIBRARY:
            return nav.push(EcraAssunto(
                ctx.library.assuntos[self.tema.grupo - 1]))
        return super().on_key(ctx, action)

    def _itens(self, ctx) -> list:
        feitos = ctx.progress.tried(solved=True)
        self.partes = {
            ids: f"— {ctx.t(nome)} · {sum(i in feitos for i in ids)}/{len(ids)} "
                 + ctx.t("tema.feitos")
            for nome, ids in (("tema.base", self.tema.base),
                              ("tema.fundo", self.tema.fundo))}
        return [ctx.by_id[i] for i in self.tema.ids if i in ctx.by_id]

    def _grupo(self, e) -> str:
        return self.partes[self.tema.parte_de(e.id)]

    def _seguinte(self, ctx):
        """In the theme while it has something to solve; then in the track."""
        return ctx.para_continuar(self.name, self.tema.ids)

    def _cabeca(self, ctx, canvas: Canvas) -> None:
        seguinte = self._seguinte(ctx)
        fora = next((n for n, t in enumerate(ctx.temas(self.name), 1)
                     if seguinte and t != self.tema and seguinte.id in t.ids), 0)
        _continuar(ctx, canvas, seguinte,
                   ctx.t("tema.um", n=fora) if fora else "")
        #: On the blank line: a theme of one page has nothing to say there.
        canvas.raw(f" {ctx.palette.grey(self.page.caption)}"
                   if self.page.many else "")

    def _abre(self, ctx, exercise) -> nav.Step:
        return _abre_no_tema(ctx, exercise)
