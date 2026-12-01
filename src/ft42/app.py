"""Contexto da aplicação e o laço principal.

O contexto é carregado uma vez e passado a todos os ecrãs. O laço é o mesmo para
qualquer ecrã: desenha, lê uma tecla, traduz, aplica o passo. Nenhum ecrã lê do
teclado por sua conta, e é por isso que `v`, `i`, `/`, `?` e `q` funcionam em
todos sem cada ecrã fazer nada.
"""

from __future__ import annotations

import time
from pathlib import Path

from .core import jail
from .core.content import DEFAULT_PACKS, load_concepts
from .core.cex import CRunner
from .core.cpack import as_items as c_items, load_c_pack
from .core.pyex import PyRunner, as_items as py_items, load_py_pack
from .core.curriculum import Curriculum, Learner
from .core.library import LANGS, Library
from .core.makeex import MakeRunner
from .core.makepack import as_items as make_items, load_make_pack
from .core.progress import Progress
from .core.shellex import ShellRunner
from .core.shellpack import as_items as shell_items, load_shell_pack
from .ui import keys, nav, search
from .ui.screen import Canvas, Palette


#: Os trilhos de exercícios. Acrescentar um pack é acrescentar uma linha aqui.
#: O resto — procura, progresso, escada, ecrãs — passa a funcionar sem alteração.
TRACK_SPECS = (
    ("shell", "Shell", "o terminal, de pwd a scripts"),
    ("make", "Makefile", "de um alvo ao Makefile do libft"),
    ("exame", "Exames", "rank 02 a 06, importados e corrigidos"),
    ("python", "Python", "a linguagem e a disciplina de testes"),
)

#: Onde fica a preferência de língua. Fora do repositório, como o progresso.
CONFIG = Path.home() / ".ft42" / "lang"


def saved_lang(default: str = "pt") -> str:
    """A língua escolhida, ou o português. Um ficheiro de uma linha basta."""
    try:
        value = CONFIG.read_text().strip()
    except OSError:
        return default
    return value if value in LANGS else default


def lang_chosen() -> bool:
    """Se alguém já **escolheu** a língua, em vez de ficar com a de omissão.

    O `saved_lang` recua para português quando o ficheiro não existe, por isso
    não distingue «escolhi português» de «nunca me perguntaram». A primeira
    coisa que a ferramenta mostra a quem chega é essa pergunta, e para isso
    tem de saber a diferença.
    """
    try:
        return CONFIG.read_text().strip() in LANGS
    except OSError:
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
        self.shell = load_shell_pack()
        self.make = load_make_pack()
        self.exame = load_c_pack()
        self.python = load_py_pack()
        #: Todos os exercícios de todos os packs, por id.
        self.exercises = [*self.shell, *self.make, *self.exame,
                          *self.python]
        self.by_id = {e.id: e for e in self.exercises}

        self.concepts = load_concepts(DEFAULT_PACKS / "curriculum.toml")
        self.curriculum = Curriculum.build(
            self.concepts,
            [
                *shell_items(self.shell),
                *make_items(self.make),
                *c_items(self.exame),
                *py_items(self.python),
            ],
        )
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
        self.lang = lang if lang in LANGS else saved_lang()
        self.index = search.build(
            self.exercises, self.concepts, self.library.for_lang(self.lang)
        )
        self.palette = palette or Palette()
        self.width = width
        self.message = ""
        """Uma linha a mostrar no próximo desenho, depois esquecida."""
        self.deadline: float | None = None
        """Quando o tempo acaba, no modo cronometrado. `None` = sem limite."""

    # -- ciclo de vida -----------------------------------------------------

    def close(self) -> None:
        self.progress.close()

    def __enter__(self) -> "Context":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    # -- consultas usadas por vários ecrãs ---------------------------------

    def canvas(self) -> Canvas:
        return Canvas(self.palette, self.width)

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
        self.index = search.build(
            self.exercises, self.concepts, self.library.for_lang(lang)
        )

    def status(self) -> str:
        level = self.learner.level
        partes = [
            f"nível {level.value} {level.label}",
            f"{self.solved}/{self.total} exercícios",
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
            return self.palette.green("✔")
        if stats.attempts:
            return self.palette.amber("…")
        if not self.learner.can_do(exercise.id):
            return self.palette.grey("↑")
        return self.palette.grey("·")


# ---------------------------------------------------------------------------
#  Laço principal
# ---------------------------------------------------------------------------


def ask(prompt: str, palette: Palette) -> str | None:
    """Lê uma linha. `None` quando a pessoa interrompe."""
    try:
        return input(palette.amber(prompt))
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def run(ctx: Context, root: nav.Screen, clear: bool = True) -> int:
    """Desenha, lê, traduz, aplica. Igual para qualquer ecrã."""
    from .ui.screens import Help, Search

    stack = nav.Stack(root)

    while True:
        screen = stack.current
        extra = screen.extra_keys()
        keys.check(extra)

        if ctx.expired:
            canvas = ctx.canvas()
            canvas.blank()
            canvas.raw(" " + ctx.palette.red(ctx.palette.bold(
                "⏱ O tempo acabou.")))
            canvas.blank()
            canvas.text(
                "No exame real seria o fim. Aqui, o progresso ficou guardado: "
                "corre `ft42 progress` para ver o que fizeste.",
                indent="  ",
            )
            canvas.blank()
            canvas.show(clear=clear)
            return 0

        canvas = ctx.canvas()
        canvas.header(ctx.status(), stack.crumbs)
        canvas.blank()
        screen.draw(ctx, canvas)
        if ctx.message:
            #: O `raw` não dobra, e uma mensagem comprida transbordava num
            #: terminal estreito — o que desalinha tudo o que vem depois. As
            #: mensagens são escritas em markdown leve como o resto, por isso
            #: passam pelo `text`, que reflui e renderiza a ênfase.
            canvas.blank().text(
                ctx.palette.cyan("›") + " " + ctx.message, indent=" ")
            ctx.message = ""
        canvas.blank()
        canvas.keybar(keys.bar(extra, screen.paginated()))
        canvas.show(clear=clear)

        typed = ask("  > ", ctx.palette)
        if typed is None:
            return 0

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

        action = keys.resolve(typed, extra)
        if action is None:
            ctx.message = (
                f"Não conheço {stripped!r}. Carrega ? para a ajuda."
            )
            continue

        # As globais são tratadas aqui, uma vez, para nenhum ecrã as reimplementar.
        if action is keys.Act.QUIT:
            return 0
        if action is keys.Act.BACK:
            if stack.at_root():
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
            typed_query = ask("  procurar: ", ctx.palette)
            if typed_query and typed_query.strip():
                stack.push(Search(typed_query.strip()))
            continue

        step = screen.on_key(ctx, action)
        if step.message:
            ctx.message = step.message
        if not stack.apply(step):
            return 0
