"""Contexto da aplicação e o laço principal.

O contexto é carregado uma vez e passado a todos os ecrãs. O laço é o mesmo para
qualquer ecrã: desenha, lê uma tecla, traduz, aplica o passo. Nenhum ecrã lê do
teclado por sua conta, e é por isso que `v`, `i`, `/`, `?` e `q` funcionam em
todos sem cada ecrã fazer nada.
"""

from __future__ import annotations

import dataclasses

import time
from pathlib import Path

from .core import jail
from .core.content import DEFAULT_PACKS, load_concepts
from .core.cex import CRunner
from .core.cpack import as_items as c_items, load_c_pack
from .core.pyex import PyRunner, as_items as py_items, load_py_pack
from .core.curriculum import Curriculum, Learner
from .core.library import LANGS, Library
from .core.percurso import Caminho, caminho, load_projetos, por_milestone
from .ui.tema import TEMAS, carrega as carrega_tema, guarda_tema
from .core.idioma import L, t as texto, talvez
from .core.makeex import MakeRunner
from .core.makepack import as_items as make_items, load_make_pack
from .core.progress import Progress
from .core.shellex import ShellRunner
from .core.shellpack import as_items as shell_items, load_shell_pack
from .ui import keys, nav, search
from .ui.screen import Canvas, Palette


#: Os trilhos de exercícios. Acrescentar um pack é acrescentar uma linha aqui.
#: O resto — procura, progresso, escada, ecrãs — passa a funcionar sem alteração.
#: Trilho, chave do título, chave do detalhe. As duas últimas são **chaves do
#: catálogo** e não palavras: a escolha da língua vale para o menu também.
TRACK_SPECS = (
    ("shell", "menu.shell", "menu.detalhe.shell"),
    ("make", "menu.make", "menu.detalhe.make"),
    ("exame", "menu.exame", "menu.detalhe.exame"),
    ("python", "menu.python", "menu.detalhe.python"),
)

#: Onde fica a preferência de língua. Fora do repositório, como o progresso.
from .core.progress import PASTA as _PASTA  # noqa: E402

CONFIG = _PASTA / "lang"


#: A língua de quem ainda não escolheu: inglês. É a que mais gente lê, e é a
#: dos subjects da 42.
DEFAULT_LANG = "en"


def saved_lang(default: str = DEFAULT_LANG) -> str:
    """A língua escolhida, ou o inglês. Um ficheiro de uma linha basta."""
    try:
        value = CONFIG.read_text(errors="replace").strip()
    except (OSError, ValueError):
        return default
    return value if value in LANGS else default


def lang_chosen() -> bool:
    """Se alguém já **escolheu** a língua, em vez de ficar com a de omissão.

    O `saved_lang` recua para inglês quando o ficheiro não existe, por isso
    não distingue «escolhi inglês» de «nunca me perguntaram». A primeira
    coisa que a ferramenta mostra a quem chega é essa pergunta, e para isso
    tem de saber a diferença.
    """
    try:
        return CONFIG.read_text(errors="replace").strip() in LANGS
    except (OSError, ValueError):
        return False


def save_lang(lang: str) -> None:
    if lang not in LANGS:
        raise ValueError(lang)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(lang + "\n")


class Context:
    """Tudo o que os ecrãs precisam, carregado uma vez."""

    def __init__(
        self,
        db: Path | None = None,
        palette: Palette | None = None,
        width: int | None = None,
        lang: str | None = None,
    ) -> None:
        #: Os packs como estão escritos, em português. O que se mostra é a
        #: versão na língua escolhida (`_aplica_lingua`), feita a partir daqui.
        self._originais = {
            "shell": load_shell_pack(),
            "make": load_make_pack(),
            "exame": load_c_pack(),
            "python": load_py_pack(),
        }
        self._conceitos = load_concepts(DEFAULT_PACKS / "curriculum.toml")
        self.lang = lang if lang in LANGS else saved_lang()
        self._aplica_lingua()
        self.progress = Progress(db)
        #: O `terminal` vem de graça — abriste um para chegar aqui. O resto vem
        #: do que a pessoa declarou saber, que agora é guardado em disco: sem
        #: isso a escada, que existe para orientar quem começa, era uma jaula
        #: para quem já sabe.
        self.learner = Learner.from_progress(
            self.curriculum,
            self.progress,
            declared={"terminal", *self.progress.declarations()},
        )
        self.library = Library.load()
        #: O mapa do Common Core. Os exercícios organizam-se por trilho porque
        #: é assim que se escrevem; quem aprende entra por onde está, que é um
        #: milestone e um projeto.
        self.projetos = load_projetos()
        self._caminhos: dict[str, object] = {}
        self.index = search.build(
            self.exercises, self.concepts, self.library.for_lang(self.lang)
        )
        self.palette = palette or Palette()
        #: O aspecto, como a língua, é uma escolha que fica. Guardado em
        #: `~/.ft42/tema` e respeitado por todos os ecrãs.
        self.tema = carrega_tema()
        self.width = width
        self.message = ""
        """Uma linha a mostrar no próximo desenho, depois esquecida."""
        self.deadline: float | None = None
        """Quando o tempo acaba, no modo cronometrado. `None` = sem limite."""

    def _aplica_lingua(self) -> None:
        """Exercícios, conceitos e currículo na língua actual.

        O texto vem da tradução, quando há (`core/traducao.py`); o resto vem
        do original. Também acerta a língua das mensagens do código.
        """
        from .core import idioma, traducao

        idioma.define(self.lang)
        loc = [traducao.localiza]
        self.shell = [loc[0](e, self.lang) for e in self._originais["shell"]]
        self.make = [loc[0](e, self.lang) for e in self._originais["make"]]
        self.exame = [loc[0](e, self.lang) for e in self._originais["exame"]]
        self.python = [loc[0](e, self.lang)
                       for e in self._originais["python"]]
        #: Todos os exercícios de todos os packs, por id.
        self.exercises = [*self.shell, *self.make, *self.exame,
                          *self.python]
        self.by_id = {e.id: e for e in self.exercises}

        alvo = traducao.lingua_do_conteudo(self.lang)
        nomes = (traducao.textos(alvo).get("curriculum", {}).get("nomes", {})
                 if alvo else {})
        self.concepts = [
            dataclasses.replace(c, name=nomes[c.id]) if c.id in nomes else c
            for c in self._conceitos
        ]
        self.curriculum = Curriculum.build(
            self.concepts,
            [
                *shell_items(self.shell),
                *make_items(self.make),
                *c_items(self.exame),
                *py_items(self.python),
            ],
        )
        if hasattr(self, "progress"):
            self.reload_learner()

    # -- ciclo de vida -----------------------------------------------------

    def close(self) -> None:
        self.progress.close()

    def __enter__(self) -> "Context":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    # -- consultas usadas por vários ecrãs ---------------------------------

    def t(self, chave: str, **params) -> str:
        """Uma palavra da interface, na língua escolhida.

        Todos os ecrãs passam por aqui. A escolha da língua deixou de valer só
        para a biblioteca: vale para o que se lê em qualquer sítio.
        """
        return texto(chave, self.lang, **params)

    def etiqueta(self, chave: str) -> str:
        """Traduz uma etiqueta de tecla, se ela for uma chave do catálogo."""
        return talvez(chave, self.lang)

    def rotulo_nivel(self, nivel) -> str:
        """O nome de um nível, traduzido."""
        return self.t(f"nivel.{int(nivel)}")

    def canvas(self) -> Canvas:
        return Canvas(self.palette, self.width, tema=self.tema)

    def set_tema(self, nome: str) -> None:
        """Troca o aspecto e guarda a escolha."""
        if nome not in TEMAS:
            return
        self.tema = carrega_tema(nome)
        guarda_tema(nome)

    @property
    def solved(self) -> int:
        return self.progress.summary()["exercises_solved"]

    @property
    def total(self) -> int:
        return len(self.exercises)

    def reload_learner(self) -> None:
        """Reconstrói o aprendiz depois de uma declaração nova.

        O domínio é derivado — dos itens passados e do que está declarado — por
        isso uma declaração feita no meio de uma sessão só se vê depois disto.
        """
        self.learner = Learner.from_progress(
            self.curriculum,
            self.progress,
            declared={"terminal", *self.progress.declarations()},
        )

    def set_lang(self, lang: str) -> None:
        """Troca a língua da biblioteca a meio de uma sessão, e guarda-a.

        O índice de procura é construído para uma língua, por isso trocá-la
        obriga a reconstruí-lo. Era por isso que só se podia escolher a língua
        pela linha de comandos — e quem lê a biblioteca em francês tinha de
        sair da ferramenta para o dizer.
        """
        if lang not in LANGS:
            raise ValueError(lang)
        self.lang = lang
        save_lang(lang)
        self._aplica_lingua()
        self._caminhos = {}
        self.index = search.build(
            self.exercises, self.concepts, self.library.for_lang(lang)
        )

    def status(self) -> str:
        level = self.learner.level
        partes = [
            self.t("estado.nivel", nivel=level.value,
                   rotulo=self.rotulo_nivel(level.value),
                   resolvidos=self.solved, total=self.total),
        ]
        if self.deadline is not None:
            partes.append(self.clock())
        return " · ".join(partes)

    # -- cronómetro --------------------------------------------------------

    def start_clock(self, minutes: int) -> None:
        """Arranca o cronómetro. O exame real é cronometrado."""
        self.deadline = time.monotonic() + minutes * 60

    @property
    def remaining(self) -> float:
        if self.deadline is None:
            return float("inf")
        return max(0.0, self.deadline - time.monotonic())

    @property
    def expired(self) -> bool:
        return self.deadline is not None and self.remaining <= 0

    def clock(self) -> str:
        """O tempo que falta, em mm:ss. Vazio sem cronómetro."""
        if self.deadline is None:
            return ""
        restante = int(self.remaining)
        return f"⏱ {restante // 60:02d}:{restante % 60:02d}"

    def track(self, name: str) -> list:
        """Os exercícios de um trilho, em ordem.

        O nome pode ser um prefixo mais fino que o trilho — `exame/02` dá só os
        do rank 02, que é o que a sessão de exame cronometrada usa.
        """
        if "/" in name:
            return [e for e in self.exercises if e.id.startswith(name)]
        return [e for e in self.exercises if e.id.startswith(name + "/")]

    def page_for(self, concept: str):
        """A página da biblioteca para um conceito, na língua activa."""
        return self.library.get(concept, self.lang)

    def page_concept(self, exercise) -> str | None:
        """O conceito cuja página melhor explica este exercício.

        O primeiro que o exercício ensina e tem página; senão o primeiro que
        exige. É o que a tecla `b` abre, para a pessoa não ter de escolher.
        """
        for cid in (*exercise.teaches, *exercise.requires):
            if self.library.has(cid):
                return cid
        return None

    def runner_for(self, exercise):
        """O avaliador certo para o trilho do exercício.

        É isto que permite a um ecrã de exercício servir shell e Makefile sem
        saber a diferença.
        """
        if exercise.id.startswith("make/"):
            return MakeRunner(exercise)
        if exercise.id.startswith("exame/"):
            return CRunner(exercise)
        if exercise.id.startswith("python/"):
            return PyRunner(exercise)
        return ShellRunner(exercise)

    def resolve(self, token: str, track: str = "shell"):
        """Aceita `22`, `022`, `shell/022`, `make/003` ou parte do título."""
        token = token.strip()
        if not token:
            return None
        if token.isdigit():
            return self.by_id.get(f"{track}/{int(token):03d}")
        if token in self.by_id:
            return self.by_id[token]
        matches = [
            e for e in self.exercises
            if search.fold(token) in search.fold(e.title)
        ]
        return matches[0] if len(matches) == 1 else None

    def pending(self, track: str | None = None) -> list:
        """Exercícios por resolver que já estão destrancados."""
        pool = self.track(track) if track else self.exercises
        return [
            e for e in pool
            if not self.progress.stats(e.id).solved and self.learner.can_do(e.id)
        ]

    def caminho(self, projeto) -> "Caminho":
        """O caminho de um projeto, calculado uma vez por sessão."""
        guardado = self._caminhos.get(projeto.id)
        if guardado is None:
            guardado = caminho(projeto, self.curriculum, self.library.has)
            self._caminhos[projeto.id] = guardado
        return guardado

    def milestones(self) -> dict:
        return por_milestone(self.projetos)

    def onde_estou(self):
        """O primeiro projeto cujo caminho ainda não está todo feito.

        É o equivalente ao «dia» de uma piscine: não tranca nada, mas responde
        à pergunta que toda a gente faz ao abrir a ferramenta.
        """
        for projeto in self.projetos:
            plano = self.caminho(projeto)
            if plano.total_exercicios and plano.proximo(self.progress):
                return projeto
        return self.projetos[0] if self.projetos else None

    def next_exercise(self, track: str | None = None):
        """O que propor a seguir. Uma sugestão, nunca uma condição.

        Prefere o que está ao alcance da escada. Quando não há nada ao alcance
        — um trilho cujo primeiro exercício ainda ensina conceitos que ainda
        não viste, como os exames no nível 0 — devolve o primeiro por resolver
        mesmo assim. Dizer «já fizeste tudo» a quem não fez nada é uma
        mentira, e um menu que oferece um caminho tem de o abrir.
        """
        candidates = self.pending(track)
        if candidates:
            return candidates[0]
        pool = self.track(track) if track else self.exercises
        restantes = [e for e in pool
                     if not self.progress.stats(e.id).solved]
        return restantes[0] if restantes else None

    def next_after(self, exercise):
        """O exercício que vem depois deste, para o avanço automático.

        Fica no **mesmo trilho** — e, nos exames, no mesmo rank — porque é onde
        a pessoa está a trabalhar. Procura para a frente a partir do actual, e
        só depois dá a volta ao início: quem salta o 003 e resolve o 004 não
        deve ser mandado para trás a cada acerto, mas também não deve ficar sem
        o 003 quando o trilho acabar.

        Quando o trilho está todo resolvido, salta para o primeiro por resolver
        de qualquer trilho. Devolve `None` quando não há mais nada.
        """
        trilho, _, numero = exercise.id.partition("/")
        #: Num exame, o rank é o que importa: uma sessão cronometrada do rank
        #: 02 não deve atirar a pessoa para o 05 a meio.
        alvos = [f"exame/{numero[:2]}", trilho] if trilho == "exame" else [trilho]
        for alvo in alvos:
            itens = self.track(alvo)
            try:
                posicao = [e.id for e in itens].index(exercise.id)
            except ValueError:
                posicao = -1
            ordem = itens[posicao + 1:] + itens[:max(posicao, 0)]
            for candidato in ordem:
                if not self.progress.stats(candidato.id).solved:
                    return candidato
        return self.next_exercise()

    def mark(self, exercise) -> str:
        """Marca de estado de um exercício. Símbolo, nunca só cor.

        O cadeado saiu. Nada está trancado — entra-se em qualquer exercício a
        qualquer momento — e um cadeado a dizer o contrário era uma parede
        desenhada onde já não havia parede. A seta para cima diz o que é
        verdade: isto vem **acima** de onde estás, e podes ir lá agora.
        """
        stats = self.progress.stats(exercise.id)
        if stats.solved:
            return self.palette.green(self.tema.marca_feito)
        if stats.attempts:
            return self.palette.amber(self.tema.marca_tentado)
        if not self.learner.can_do(exercise.id):
            return self.palette.grey(self.tema.marca_acima)
        return self.palette.grey(self.tema.marca_por_fazer)


# ---------------------------------------------------------------------------
#  Laço principal
# ---------------------------------------------------------------------------


def _seta(seta, selecao: dict, sid: int, opcoes: list, screen, cortado: bool,
          janela):
    """O que uma seta faz neste ecrã: `(tecla, None)`, `(None, acção)`, ou
    `(None, None)` quando só mexeu o cursor e basta redesenhar.

    ↑/↓ movem o cursor pela lista; nas pontas de uma lista paginada mudam de
    página. → abre o item marcado; ← e Esc voltam atrás. Num ecrã sem lista,
    ↑/↓ rolam o texto que não coube.
    """
    from .ui import terminal

    if seta in (terminal.ESQUERDA, terminal.ESCAPE):
        return None, keys.Act.BACK
    if seta is terminal.PAG_BAIXO:
        return None, keys.Act.NEXT_PAGE
    if seta is terminal.PAG_CIMA:
        return None, keys.Act.PREV_PAGE
    if seta is terminal.DIREITA:
        if sid in selecao and opcoes:
            return opcoes[selecao[sid]][0], None
        return (None, keys.Act.NEXT_PAGE) if screen.paginated() \
            else (None, None)
    desce = seta is terminal.BAIXO
    if not opcoes:
        if cortado:
            (janela.avanca if desce else janela.recua)(sid, 3)
        return None, None
    atual = selecao.get(sid)
    if atual is None:
        selecao[sid] = 0 if desce else len(opcoes) - 1
    elif desce and atual + 1 < len(opcoes):
        selecao[sid] = atual + 1
    elif not desce and atual > 0:
        selecao[sid] = atual - 1
    elif screen.paginated():
        selecao[sid] = 0 if desce else -1
        return None, (keys.Act.NEXT_PAGE if desce else keys.Act.PREV_PAGE)
    else:
        #: Numa lista de uma página só, dá a volta.
        selecao[sid] = 0 if desce else len(opcoes) - 1
    return None, None


def ask(prompt: str, palette: Palette) -> str | None:
    """Lê uma linha. `None` quando a pessoa interrompe.

    Com setas: o `readline` move o cursor e percorre o histórico."""
    from .ui import terminal

    return terminal.le(palette.amber(prompt))


def run(ctx: Context, root: nav.Screen, clear: bool = True) -> int:
    """Desenha, lê, traduz, aplica. Igual para qualquer ecrã.

    Num terminal a sério, corre no ecrã alternativo: abre como uma aplicação e,
    ao sair, o terminal volta como estava.
    """
    from .ui import terminal

    with terminal.Ecra(clear and terminal.interativo()) as ecra:
        try:
            return _run(ctx, root, clear, ecra.ativo)
        except KeyboardInterrupt:
            return 0


def _run(ctx: Context, root: nav.Screen, clear: bool, ecra: bool) -> int:
    from .ui import terminal
    from .ui.screens import Help, Search

    stack = nav.Stack(root)
    janela = terminal.Janela()
    #: Onde está o cursor das setas em cada ecrã da pilha (índice na lista
    #: dele). Sem entrada, não há cursor: o enter faz a acção óbvia do ecrã.
    #: Voltar a um ecrã volta ao item onde se estava.
    selecao: dict[int, int] = {}

    while True:
        screen = stack.current
        extra = screen.extra_keys()
        keys.check(extra)
        vivos = {id(s) for s in stack._stack}
        for sid in [k for k in selecao if k not in vivos]:
            del selecao[sid]
        sid = id(screen)
        setas = ecra and not screen.wants_text() and terminal.ha_setas()

        if ctx.expired:
            canvas = ctx.canvas()
            canvas.blank()
            canvas.raw(" " + ctx.palette.red(ctx.palette.bold(
                L("⏱ O tempo acabou.", "⏱ Time is up.",
                  "⏱ Le temps est écoulé."))))
            canvas.blank()
            canvas.text(
                L("No exame real seria o fim. Aqui, o progresso ficou "
                  "guardado: corre `ft42 progress` para ver o que fizeste.",
                  "In the real exam this would be the end. Here, your "
                  "progress is saved: run `ft42 progress` to see what you "
                  "did."),
                indent="  ",
            )
            canvas.blank()
            canvas.show(clear=clear)
            return 0

        canvas = ctx.canvas()
        canvas.header(ctx.status(),
                      [ctx.etiqueta(c) for c in stack.crumbs])
        canvas.blank()
        topo = len(canvas.lines)
        screen.draw(ctx, canvas)
        fim_do_corpo = len(canvas.lines)
        opcoes = [(k, n) for k, n in canvas.selecionaveis
                  if topo <= n < fim_do_corpo] if setas else []
        if sid in selecao and opcoes:
            #: -1 é «a última»: é onde se chega ao recuar uma página.
            atual = selecao[sid]
            atual = len(opcoes) - 1 if atual < 0 else min(atual,
                                                            len(opcoes) - 1)
            selecao[sid] = atual
            canvas.destaca(canvas.selecionaveis.index(opcoes[atual]))
        else:
            selecao.pop(sid, None)

        def barra_de(paginas: bool) -> list[tuple[str, str]]:
            entradas = keys.bar(extra, paginas, ctx.etiqueta)
            if opcoes:
                entradas.insert(0, ("↑↓", ctx.t("tecla.setas")))
            if sid in selecao:
                #: Com um item marcado, o enter abre-o — a barra não pode
                #: continuar a prometer a acção de omissão do ecrã.
                entradas = [e for e in entradas if e[0] != "enter"]
                entradas.insert(1, ("enter", ctx.t("tecla.abrir")))
            return entradas
        if ctx.message:
            #: O `raw` não dobra, e uma mensagem comprida transbordava num
            #: terminal estreito — o que desalinha tudo o que vem depois. As
            #: mensagens são escritas em markdown leve como o resto, por isso
            #: passam pelo `text`, que reflui e renderiza a ênfase.
            canvas.blank().text(
                ctx.palette.cyan("›") + " " + ctx.message, indent=" ")
            ctx.message = ""
        canvas.blank()
        #  Num ecrã de aplicação, o que não cabe na altura é cortado, e `n`/`a`
        #  mostram o resto. A barra de teclas vem depois do corte, para
        #  poder mostrar essas duas teclas quando são precisas.
        cortado = False
        if ecra:
            corpo = canvas.lines[topo:fim_do_corpo]
            resto = canvas.lines[fim_do_corpo:]
            barra = ctx.canvas()
            barra.keybar(barra_de(True))
            cabem = (terminal.altura() - topo - len(resto)
                     - len(barra.lines) - 1)
            if sid in selecao:
                janela.mostra(sid, opcoes[selecao[sid]][1] - topo, cabem)
            fatia, cortado = janela.corta(
                id(screen), corpo, cabem,
                lambda a, b, n: " " + ctx.palette.grey(
                    ctx.t("janela.indicador", primeira=a, ultima=b,
                          total=n)))
            canvas.lines[topo:fim_do_corpo] = fatia
        canvas.keybar(barra_de(screen.paginated() or cortado))
        canvas.show(clear=clear)

        if setas:
            typed = terminal.le_tecla(ctx.palette.amber("  > "))
        else:
            typed = ask("  > ", ctx.palette)
        if typed is None:
            return 0

        #: As setas viram uma acção, ou a tecla do item marcado.
        forcada = None
        if isinstance(typed, terminal.Seta):
            typed, forcada = _seta(typed, selecao, sid, opcoes, screen,
                                   cortado, janela)
            if typed is None and forcada is None:
                continue
            typed = typed or ""
        elif setas and sid in selecao and not typed.strip():
            #: Enter com um item marcado abre esse item.
            typed = opcoes[selecao[sid]][0]

        # Num ecrã de exercício, o que se escreve **é** a resposta. Só um
        # caractere único que seja tecla conhecida conta como tecla.
        #
        # A primeira versão exigia carregar enter e só depois escrever, o que
        # criava dois modos invisíveis: numa travessia de teste, `ls` — resposta
        # válida ao exercício 002 — foi lido como tecla desconhecida. Nenhum
        # comando de shell tem uma letra só, por isso a regra não é ambígua.
        stripped = typed.strip()
        if screen.wants_text() and len(stripped) > 1:
            step = screen.on_text(ctx, typed)
            if step.message:
                ctx.message = step.message
            if not stack.apply(step):
                return 0
            continue

        #  `/ponteiros` de uma vez é uma procura, como no `less` e no `vim`.
        if stripped.startswith("/") and len(stripped) > 1 \
                and not screen.wants_text():
            stack.push(Search(stripped[1:].strip()))
            continue

        action = forcada or keys.resolve(typed, extra)
        #  Com o ecrã cortado, `n` mostra primeiro o resto do que está cortado
        #  e só depois passa à página seguinte da lista; `a` ao contrário.
        #: As setas já levam a janela até ao item; uma página pedida por elas
        #: é mesmo a página seguinte da lista.
        if cortado and action is keys.Act.NEXT_PAGE and forcada is None \
                and not janela.no_fim(id(screen)):
            janela.avanca(id(screen), max(1, terminal.altura() // 2))
            continue
        if cortado and action is keys.Act.PREV_PAGE and forcada is None \
                and not janela.no_topo(id(screen)):
            janela.recua(id(screen), max(1, terminal.altura() // 2))
            continue
        if action in (keys.Act.NEXT_PAGE, keys.Act.PREV_PAGE):
            janela.inicio.pop(id(screen), None)
            if not screen.paginated():
                continue
        if action is None:
            #  Uma dica curta, que diz o que se pode escrever aqui. Uma palavra
            #  num ecrã que só aceita teclas é o engano mais comum: alguém que
            #  escreve um comando antes de abrir o exercício.
            chave = "erro.texto_aqui" if len(stripped) > 1 else "erro.tecla"
            ctx.message = ctx.t(chave, nome=stripped)
            continue

        # As globais são tratadas aqui, uma vez, para nenhum ecrã as reimplementar.
        if action is keys.Act.QUIT:
            return 0
        if action is keys.Act.BACK:
            if stack.at_root():
                if forcada is not None:
                    #: ← ou Esc no início não fecham a aplicação: é fácil
                    #: carregar sem querer, e sair pede o `q` ou o `v`.
                    continue
                return 0
            stack.pop()
            continue
        if action is keys.Act.HOME:
            stack.home()
            continue
        if action is keys.Act.HELP:
            stack.push(Help(screen))
            continue
        if action is keys.Act.SEARCH:
            typed_query = ask(f"  {ctx.t('tecla.procurar')}: ", ctx.palette)
            if typed_query and typed_query.strip():
                stack.push(Search(typed_query.strip()))
            continue

        step = screen.on_key(ctx, action)
        if step.message:
            ctx.message = step.message
        if not stack.apply(step):
            return 0
