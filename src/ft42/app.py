"""The main loop.

It is the same for any screen: draw, read a key, translate, apply the step. No
screen reads from the keyboard on its own, and that is why the keys of
`keys.GLOBAL` work in all of them without each screen doing anything.
"""

from __future__ import annotations

from . import rendu
from .contexto import Context
from .prova import em_curso
from .ui import keys, nav
from .ui.exercicio import ExercicioDeExame, esgotou
from .ui.screen import Canvas, Palette


def _seta(seta, selecao: dict, sid: int, opcoes: list, screen, cortado: bool,
          janela, vistas=()):
    """What an arrow does on this screen: `(key, None)`, `(None, action)`, or
    `(None, None)` when only the cursor moved and a redraw is enough.

    ↑/↓ move the cursor through the list; at the ends of a paginated list they
    change page. → opens the marked item; ← and Esc go back. On a screen with
    no list, ↑/↓ scroll the text that did not fit. PgDn and PgUp are the two
    page keys.

    `vistas` are the options (by index) in sight: with no cursor yet, it starts
    there, and not on one that scrolled away.
    """
    from .ui import terminal

    if seta in (terminal.ESQUERDA, terminal.ESCAPE):
        return None, keys.Act.BACK
    if seta is terminal.PAG_BAIXO:
        return keys.LETRAS[keys.Act.NEXT_PAGE], None
    if seta is terminal.PAG_CIMA:
        return keys.LETRAS[keys.Act.PREV_PAGE], None
    if seta is terminal.DIREITA:
        if sid in selecao and opcoes:
            return opcoes[selecao[sid]][0], None
        return (keys.LETRAS[keys.Act.NEXT_PAGE] if screen.paginated()
                else None), None
    desce = seta is terminal.BAIXO
    if not opcoes:
        if cortado:
            (janela.avanca if desce else janela.recua)(sid, 3)
        return None, None
    atual = selecao.get(sid)
    if atual is None:
        vistas = vistas or range(len(opcoes))
        selecao[sid] = vistas[0] if desce else vistas[-1]
    elif desce and atual + 1 < len(opcoes):
        selecao[sid] = atual + 1
    elif not desce and atual > 0:
        selecao[sid] = atual - 1
    elif screen.paginated():
        selecao[sid] = 0 if desce else -1
        return None, (keys.Act.NEXT_PAGE if desce else keys.Act.PREV_PAGE)
    else:
        #: In a single-page list, it wraps around.
        selecao[sid] = 0 if desce else len(opcoes) - 1
    return None, None


def _tecla_sem_uso(ctx: Context, screen: nav.Screen, letra: str,
                   barra: list[tuple[str, str]]) -> str:
    """What to say about a letter that did nothing.

    One from before version 2.1 says which one it is now, if that one is on the
    bar: whoever learned it by heart should not have to look for it.
    """
    dito = screen.outra_tecla(ctx, letra)
    if dito:
        return dito
    agora = keys.LETRAS.get(keys.ANTIGAS.get(letra))
    faz = dict(barra).get(agora) if agora else None
    if faz:
        return ctx.t("erro.tecla_antiga", nome=letra, agora=agora, faz=faz)
    return ctx.t("erro.tecla", nome=letra)


def _dobra_o_corpo(canvas: Canvas, topo: int, colunas: int) -> None:
    """One line per terminal row, from `topo` down, so the cut counts right."""
    from .ui import terminal

    corpo, onde = canvas.lines[topo:], {}
    del canvas.lines[topo:]
    for n, linha in enumerate(corpo, topo):
        onde[n] = len(canvas.lines)
        canvas.lines += terminal.dobra(linha, colunas)
    canvas.selecionaveis = [(k, onde.get(n, n))
                            for k, n in canvas.selecionaveis]


def _reparte_a_lista(ctx: Context, canvas: Canvas, topo: int,
                     screen: nav.Screen, extra, setas: bool,
                     raiz: bool) -> bool:
    """Tells a list how many lines its items have on this terminal, so that a
    page is what is seen and `n` always brings the next one. Returns whether
    it has to be drawn again.

    Without the message, which is gone at the next key: with it, the pages
    would be others for one draw.
    """
    from .ui import terminal

    pagina = getattr(screen, "page", None)
    if pagina is None or pagina.altura is None:
        return False
    fixas = len(canvas.lines) - topo - pagina.linhas_a_vista
    barras = []
    for enter in (None, ctx.t(screen.enter)):
        #: With the page keys, also when for now it is a single page; and with
        #: an item marked or not, so that the arrows do not change the pages.
        entradas = keys.bar(extra, True, ctx.etiqueta, (), raiz)
        if setas:
            entradas.insert(0, ("↑↓", ctx.t("tecla.setas")))
        if enter is not None:
            entradas = [e for e in entradas if e[0] != "enter"]
            entradas.insert(1, ("enter", enter))
        barra = ctx.canvas()
        barra.keybar(entradas)
        barras.append(len(barra.lines))
    return pagina.cabe_em(
        terminal.altura() - topo - fixas - max(barras) - 1)


def _ajusta_o_corpo(ctx: Context, canvas: Canvas, topo: int,
                    screen: nav.Screen, extra, setas: bool,
                    raiz: bool) -> None:
    """Makes what was drawn fit this terminal: long lines, and long lists."""
    from .ui import terminal

    _dobra_o_corpo(canvas, topo, terminal.colunas())
    if _reparte_a_lista(ctx, canvas, topo, screen, extra, setas, raiz):
        #: Everything again, with the page that fits.
        del canvas.lines[topo:]
        canvas.selecionaveis.clear()
        screen.draw(ctx, canvas)
        _dobra_o_corpo(canvas, topo, terminal.colunas())


def _escreve_a_mensagem(ctx: Context, canvas: Canvas, ecra: bool) -> None:
    """What there is to say, below the body; it is said once.

    `raw` does not wrap, and a long message overflowed in a narrow terminal —
    which misaligns everything that comes after. The messages are written in
    light markdown like the rest, so they go through `text`, which reflows and
    renders the emphasis.
    """
    from .ui import terminal

    inicio = len(canvas.lines)
    canvas.blank().text(
        ctx.palette.cyan("›") + " " + ctx.message, indent=" ")
    ctx.message = ""
    if ecra:
        #: A command in it does not reflow either.
        _dobra_o_corpo(canvas, inicio, terminal.colunas())


def _teclas_do_resto(itens: list[int], inicio: int, fim: int,
                     total: int) -> list[keys.Key]:
    """The keys that show what is out of sight: each only while it has
    something to show, with the name of what is on its side."""
    rolar = []
    if fim < total:
        rolar.append((keys.PAGING if any(n >= fim for n in itens)
                      else keys.ROLAR)[0])
    if inicio > 0:
        rolar.append((keys.PAGING if any(n < inicio for n in itens)
                      else keys.ROLAR)[1])
    return rolar


def _ha_itens_por_ver(itens: list[int], vista: tuple[int, int, int],
                      desce: bool) -> bool:
    """One press, one page: only an item still out of sight, on a terminal too
    low for the page, is worth another press on the same one."""
    inicio, fim, _ = vista
    return any(n >= fim if desce else n < inicio for n in itens)


def ask(prompt: str, palette: Palette) -> str | None:
    """Reads a line. `None` when the person interrupts.

    With arrows: `readline` moves the cursor and walks the history."""
    from .ui import terminal

    return terminal.le(palette.amber(prompt))


def run(ctx: Context, root: nav.Screen, clear: bool = True,
        abertos: tuple[nav.Screen, ...] = ()) -> int:
    """Draw, read, translate, apply. The same for any screen.

    On a real terminal, it runs on the alternate screen: it opens like an
    application and, on exit, the terminal comes back as it was.

    `abertos` are the screens already open on top of `root`: a command opens
    where the menu would, with a way back.
    """
    from .ui import terminal

    with terminal.Ecra(clear and terminal.interativo()) as ecra:
        ativo = ecra.ativo
        try:
            codigo = _run(ctx, root, clear, ativo, abertos)
        except KeyboardInterrupt:
            codigo = 0
        finally:
            ctx.pinta = False
            ctx.veste()
    if ativo:
        #: The alternate screen takes everything away with it: the path, and
        #: whoever has a single terminal leaves precisely to go and write
        #: there; and the clock of the exam, that goes on.
        rendu.despede(ctx)
    return codigo


def _run(ctx: Context, root: nav.Screen, clear: bool, ecra: bool,
         abertos: tuple[nav.Screen, ...] = ()) -> int:
    from .ui import terminal
    from .ui.screens import Help, Search

    ctx.pinta = ecra
    stack = nav.Stack(root)
    for aberto in abertos:
        stack.push(aberto)
    janela = terminal.Janela()
    #: Where the arrow cursor is on each screen of the stack (index in its
    #: list). With no entry, there is no cursor: enter does the screen's obvious
    #: action. Returning to a screen returns to the item you were on.
    selecao: dict[int, int] = {}
    #: The last screen that came to the top, to call `entra` once per arrival.
    chegou: nav.Screen | None = None
    #: The end of the exam whose result was already shown. On a full disk it
    #: cannot be noted down, and it would come up again at every key.
    visto = 0.0
    #: What was said to the screen that a result then covered. It is not about
    #: the exam: it waits for the person to be back there.
    por_dizer: dict[int, str] = {}
    #: What was asked by the last key. Only the next one can say yes to it.
    pergunta: nav.Pergunta | None = None
    #: A key typed inside an answer, with what there was to say about it.
    tecla = dito = ""

    def segue(step: nav.Step) -> bool:
        """Applies what a screen answered. `False` when it is time to quit."""
        nonlocal pergunta, tecla
        pergunta, tecla = step.pergunta, step.tecla
        if step.message and step.message not in ctx.message:
            #: Joined: what `entra` says does not erase what the key said.
            ctx.message = "\n\n".join(filter(None, (ctx.message,
                                                    step.message)))
        fica = stack.apply(step)
        if step.topo:
            janela.ao_topo(id(stack.current))
            selecao.pop(id(stack.current), None)
        return fica

    def acabou_o_tempo() -> bool:
        """Opens the exam's result, the moment its time is over."""
        nonlocal visto
        prova = em_curso(ctx, ctx.pasta)
        if prova is None or not prova.parou or prova.fim == visto:
            return False
        tapado = id(stack.current)
        passo = esgotou(ctx, stack.current, prova)
        if passo is None:
            return False
        visto = prova.fim
        if passo.outcome is nav.Outcome.PUSH:
            por_dizer[tapado], ctx.message = ctx.message, ""
        return segue(passo) and passo.outcome is not nav.Outcome.STAY

    while True:
        #: Before drawing: the time may have run out with the editor open.
        if acabou_o_tempo():
            continue
        screen = stack.current
        vivos = {id(s) for s in stack._stack}
        for antigo in (selecao, por_dizer):
            for sid in [k for k in antigo if k not in vivos]:
                del antigo[sid]
        janela.esquece(vivos)
        if screen is not chegou:
            chegou = screen
            ctx.message = ctx.message or por_dizer.pop(id(screen), "")
            if not segue(screen.entra(ctx)):
                return 0
            if stack.current is not screen:
                continue
        extra = screen.extra_keys()
        if pergunta is not None:
            extra = (keys.tecla(keys.Act.CONFIRM, pergunta.rotulo), *extra)
        keys.check(extra)
        sid, raiz = id(screen), stack.at_root()
        setas = ecra and not screen.wants_text() and terminal.ha_setas()

        #: What was only being looked at does not outlive its screen.
        ctx.veste()
        screen.marcado(ctx, selecao.get(sid))
        canvas = ctx.canvas()
        canvas.header(ctx.status(),
                      [ctx.etiqueta(c) for c in stack.crumbs])
        canvas.blank()
        topo = len(canvas.lines)
        screen.draw(ctx, canvas)
        if ecra:
            _ajusta_o_corpo(ctx, canvas, topo, screen, extra, setas, raiz)
        fim_do_corpo = len(canvas.lines)
        opcoes = [(k, n) for k, n in canvas.selecionaveis
                  if topo <= n < fim_do_corpo] if setas else []
        if sid in selecao and opcoes:
            #: -1 is «the last one»: it is where you land when going back a page.
            ultimo = len(opcoes) - 1
            atual = ultimo if selecao[sid] < 0 else min(selecao[sid], ultimo)
            selecao[sid] = atual
            canvas.destaca(canvas.selecionaveis.index(opcoes[atual]))
        else:
            selecao.pop(sid, None)

        def barra_de(rolar: tuple[keys.Key, ...]) -> list[tuple[str, str]]:
            entradas = keys.bar(extra, screen.paginated(), ctx.etiqueta, rolar,
                                raiz)
            if opcoes:
                entradas.insert(0, ("↑↓", ctx.t("tecla.setas")))
            if sid in selecao:
                #: With an item marked, enter opens it — the bar cannot keep
                #: promising the screen's default action.
                entradas = [e for e in entradas if e[0] != "enter"]
                entradas.insert(1, ("enter", ctx.t(screen.enter)))
            return entradas
        if tecla:
            #: Said on the screen the key leads to: this one is not shown.
            dito, ctx.message = ctx.message, ""
        if ctx.message:
            _escreve_a_mensagem(ctx, canvas, ecra)
        canvas.blank()
        #  On an application screen, what does not fit in the height is cut, and
        #  the two page keys show the rest. The key bar comes after the cut, so
        #  it can show them when they are needed.
        cortado, nota = False, ""
        rolar: list[keys.Key] = []
        vistas: list[int] = []
        if ecra:
            corpo = canvas.lines[topo:fim_do_corpo]
            resto = canvas.lines[fim_do_corpo:]
            barra = ctx.canvas()
            #: Both keys, with the longest labels: the real bar can only be
            #: shorter, and the height does not change while scrolling.
            barra.keybar(barra_de(keys.ROLAR))
            cabem = (terminal.altura() - topo - len(resto)
                     - len(barra.lines) - 1)
            if len(corpo) > cabem:
                #: Short of rows, the blank one before the bar goes first.
                canvas.lines.pop()
                cabem += 1
            if sid in selecao:
                janela.mostra(sid, opcoes[selecao[sid]][1] - topo, cabem)
            fatia, cortado = janela.corta(sid, corpo, cabem)
            canvas.lines[topo:fim_do_corpo] = fatia
            inicio, fim, total = janela.vista[sid]
            #: A list says which of its items are in sight; the lines of the
            #: screen beside that («1–16 of 17») read as if they were them.
            if cortado and not screen.paginated():
                nota = ctx.t("janela.indicador", primeira=inicio + 1,
                             ultima=fim, total=total)
            itens = [n - topo for _, n in opcoes]
            vistas = [i for i, n in enumerate(itens) if inicio <= n < fim]
            rolar = _teclas_do_resto(itens, inicio, fim, total)
        barra_final = barra_de(tuple(rolar))
        canvas.keybar(barra_final, nota)
        if tecla:
            typed, tecla, ctx.message = tecla, "", dito
        else:
            canvas.show(clear=clear)
            typed = None

        if typed is not None:
            pass
        elif setas:
            typed = terminal.le_tecla(ctx.palette.amber("  > "))
        else:
            typed = ask("  > ", ctx.palette)
        respondida, pergunta = pergunta, None
        if typed is None:
            return 0
        #: And after reading: a key that comes after the time is not the
        #: exam's. On another screen it counts, and the result comes next.
        if isinstance(screen, ExercicioDeExame) and acabou_o_tempo():
            continue

        #: Any other key leaves things as they are, and enter alone is the one
        #: pressed without thinking: it does not grade an answer on the way.
        if respondida is not None and typed == "":
            continue

        #: The arrows turn into an action, or the marked item's key.
        forcada = None
        if isinstance(typed, terminal.Seta):
            typed, forcada = _seta(typed, selecao, sid, opcoes, screen,
                                   cortado, janela, vistas)
            if typed is None and forcada is None:
                continue
            typed = typed or ""
        elif setas and sid in selecao and not typed.strip():
            #: Enter with an item marked opens that item.
            typed = opcoes[selecao[sid]][0]

        # On an exercise screen, what is typed **is** the answer. Only a single
        # character that is a known key counts as a key.
        #
        # The first version required pressing enter and only then typing, which
        # created two invisible modes: in a test traversal, `ls` — a valid
        # answer to exercise 002 — was read as an unknown key. No shell command
        # has a single letter, so the rule is not ambiguous.
        stripped = typed.strip()
        if screen.wants_text() and len(stripped) > 1:
            if not segue(screen.on_text(ctx, typed)):
                return 0
            continue

        #  `/ponteiros` in one go is a search, like in `less` and `vim`.
        if stripped.startswith(keys.LETRAS[keys.Act.SEARCH]) \
                and len(stripped) > 1 \
                and not screen.wants_text():
            stack.push(Search(stripped[1:].strip()))
            continue

        action = forcada or keys.resolve(typed, extra)
        #  With the screen cut, the next page key first shows the rest of what
        #  is cut and only then moves to the next page of the list; the previous
        #  page key the other way around.
        if action in (keys.Act.NEXT_PAGE, keys.Act.PREV_PAGE):
            desce = action is keys.Act.NEXT_PAGE
            ha_mais = cortado and not (janela.no_fim(sid) if desce
                                       else janela.no_topo(sid))
            if ha_mais and screen.paginated() and canvas.selecionaveis:
                ha_mais = _ha_itens_por_ver(
                    [n - topo for _, n in canvas.selecionaveis
                     if topo <= n < fim_do_corpo], janela.vista[sid], desce)
            if not (ha_mais or screen.paginated()):
                if forcada is None and not desce:
                    #: The hint had this letter until version 2.0.0. At the
                    #: other end nothing is said: the line would push out of
                    #: sight the end of the text the person is reading.
                    pista = keys.LETRAS[keys.Act.HINT]
                    ctx.message = ctx.t("erro.pista_agora") \
                        if pista in dict(barra_final) \
                        else screen.outra_tecla(ctx, pista)
                continue
            #: The arrows already carry the window to the item; a page asked by
            #: them is really the next page of the list, with its cursor. The
            #: keys leave the cursor behind, or it would pull the window back.
            if forcada is None:
                selecao.pop(sid, None)
                if ha_mais:
                    (janela.pagina_abaixo if desce
                     else janela.pagina_acima)(sid)
                    continue
            janela.ao_topo(sid)
            if forcada is None and not desce:
                janela.ao_fim(sid)
        if action is None:
            #  A short hint, saying what can be typed here. A word on a screen
            #  that only accepts keys is the most common mistake: someone typing
            #  a command before opening the exercise.
            if len(stripped) > 1:
                if not segue(screen.on_text(ctx, typed)):
                    return 0
            elif raiz and keys.ANTIGAS.get(stripped.lower()) \
                    in keys.SO_ACIMA_DO_PRIMEIRO:
                ctx.message = ctx.t("erro.primeiro_ecra")
            else:
                ctx.message = _tecla_sem_uso(ctx, screen, stripped.lower(),
                                             barra_final)
            continue

        if action is keys.Act.CONFIRM:
            if respondida is not None and not segue(respondida.sim(ctx)):
                return 0
            continue

        # The globals are handled here, once, so no screen reimplements them.
        if action is keys.Act.QUIT:
            return 0
        if raiz and action in keys.SO_ACIMA_DO_PRIMEIRO:
            #: Going back never closes the application: it is easy to press by
            #: accident. ← and Esc, which are easier, do not even say so.
            if forcada is None:
                ctx.message = ctx.t("erro.primeiro_ecra")
            continue
        if action is keys.Act.BACK:
            stack.pop()
            continue
        if action is keys.Act.HOME:
            stack.home()
            continue
        if action is keys.Act.HELP:
            stack.push(Help(screen, tuple(rolar), raiz,
                            bool(canvas.selecionaveis)))
            continue
        if action is keys.Act.SEARCH:
            typed_query = ask(f"  {ctx.t('tecla.procurar')}: ", ctx.palette)
            if typed_query and typed_query.strip():
                stack.push(Search(typed_query.strip()))
            continue

        if not segue(screen.on_key(ctx, action)):
            return 0
