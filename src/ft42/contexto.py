"""The student: language, progress, lists, what comes next.

Loaded once and passed to every screen. It knows no screen and no command.
"""

from __future__ import annotations

import dataclasses
import json
import time
from contextlib import suppress
from pathlib import Path

from . import respostas, trabalho
from .core import ranks
from .core.a_seguir import Troco, a_seguir, por_ordem
from .core.content import DEFAULT_PACKS, load_concepts
from .core.curriculum import Curriculum, Learner
from .core.library import LANGS, Library
from .core.percurso import Caminho, caminho, load_projetos, por_milestone
from .ui import tema as aspeto
from .core.gravar import grava, le
from .core.idioma import L, t as texto, talvez
from .core.progress import PASTA, Progress
from .core.trilhos import TRILHOS, do_id, do_nome, em_ficheiro
from .prova import Prova, em_curso
from .ui import keys, search
from .ui.screen import Canvas, Palette, marca

#: Track, title key, detail key, from the table in `core/trilhos.py`. The last
#: two are **catalogue keys** and not words: the language choice applies to the
#: menu too.
TRACK_SPECS = tuple((t.nome, t.titulo, t.detalhe) for t in TRILHOS)

#: The lines of the menu that open a list, by the name `Context.track` takes.
#: Rank 01 is where C is taught: it has a line of its own, and the exams, with
#: what is left of theirs, come after the tracks.
_EXAME = next(t for t in TRACK_SPECS if t[0] == "exame")
MENU = (*(("exame/01", "menu.c", "menu.detalhe.c") if t is _EXAME else t
          for t in TRACK_SPECS), _EXAME)

#: Where the language preference lives. Outside the repository, like progress.
CONFIG = PASTA / "lang"


#: The language of whoever has not chosen yet: English. It is the one most
#: people read, and it is the one of the 42 subjects.
DEFAULT_LANG = "en"


def saved_lang(default: str = DEFAULT_LANG) -> str:
    """The chosen language, or English. A one-line file is enough."""
    try:
        value = CONFIG.read_text(errors="replace").strip()
    except (OSError, ValueError):
        return default
    return value if value in LANGS else default


def lang_chosen() -> bool:
    """Whether someone has already **chosen** the language, instead of keeping the default.

    `saved_lang` falls back to English when the file does not exist, so it does
    not tell «I chose English» from «they never asked me». The first thing the
    tool shows a newcomer is that question, and for that it has to know the
    difference.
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
    """Everything the screens need, loaded once."""

    def __init__(
        self,
        db: Path | None = None,
        palette: Palette | None = None,
        width: int | None = None,
        lang: str | None = None,
    ) -> None:
        #: The packs as they are written, in Portuguese. What is shown is the
        #: version in the chosen language (`_aplica_lingua`), built from here.
        self._originais = {t.nome: t.carrega() for t in TRILHOS}
        self._temas = {t.nome: t.temas() for t in TRILHOS}
        self._repete = {a: b for t in TRILHOS for a, b in t.repete().items()}
        #: Loaded, and in no list or total: `track` and `exercises` do not have
        #: them, `by_id` does.
        arquivados = frozenset().union(*(t.arquivados() for t in TRILHOS))
        ids = {e.id for deste in self._originais.values() for e in deste}
        self.com_exame = ranks.com_exame(ids - arquivados)
        """The numbers of the ranks whose exam can be taken."""
        #: The ones of a Python exam still short of exercises go the same way.
        self.fechados = {
            eid for eid in ids - arquivados if ranks.em_python(eid)
            and eid.partition("/")[2][:2] not in self.com_exame}
        self.arquivados = arquivados | self.fechados
        self._conceitos = load_concepts(DEFAULT_PACKS / "curriculum.toml")
        self.lang = lang if lang in LANGS else saved_lang()
        self._aplica_lingua()
        self.progress = Progress(db)
        #: `terminal` comes for free — you opened one to get here. The rest comes
        #: from what the person declared they know, which is now saved to disk:
        #: without that the ladder, which exists to guide beginners, was a cage
        #: for whoever already knows.
        self.learner = Learner.from_progress(
            self.curriculum,
            self.progress,
            declared={"terminal", *self.progress.declarations()},
        )
        self.library = Library.load()
        #: The map of the Common Core. The exercises are organized by track
        #: because that is how they are written; the learner enters where they
        #: are, which is a milestone and a project.
        self.projetos = load_projetos()
        self._caminhos: dict[str, object] = {}
        self._index: search.Index | None = None
        self.palette = palette or Palette()
        #: The look, like the language, is a choice that stays. Saved in
        #: `~/.ft42/` and respected by every screen.
        self.aspeto = {"tema": aspeto.tema_guardado(),
                       "cores": aspeto.guardado("cores", "terminal"),
                       "logo": aspeto.guardado("logo")}
        self.pinta = False
        """Whether this is the application screen, where colours are put on."""
        self.veste()
        self.width = width
        self.message = self.progress.aviso
        """A line to show on the next draw, then forgotten."""
        self.dir: Path | None = None
        """The practice folder of `--dir`, when there is one."""
        self.ao_sair = ""
        """What stays on the terminal after closing: where the answer goes."""
        self.volta_com = ""
        """And what brings the person back to it."""
        self._saltou = self._le_o_salto()
        self.por_avaliar: set[str] = set()
        """What could not be graded here, until ft42 closes: nothing proposes
        it again while there is something else to do."""

    @property
    def saltou(self) -> tuple[float, str] | None:
        """When a skip was asked for, and the exercise it opened. It outlives
        ft42: closed and opened again, the menu went back to the skipped one."""
        return self._saltou

    @saltou.setter
    def saltou(self, valor: tuple[float, str] | None) -> None:
        self._saltou = valor
        #: It is only a proposal: not being able to keep it stops nothing.
        with suppress(OSError):
            if valor is None:
                self._do_salto.unlink(missing_ok=True)
            else:
                grava(self._do_salto, json.dumps(
                    {"em": valor[0], "exercicio": valor[1]}) + "\n")

    @property
    def _do_salto(self) -> Path:
        """Beside the progress, which is what it is read together with."""
        return self.progress.path.with_name("salto.json")

    def _le_o_salto(self) -> tuple[float, str] | None:
        try:
            dados = json.loads(le(self._do_salto))
            em, eid = dados["em"], dados["exercicio"]
            float(em)
        except (OSError, ValueError, KeyError, TypeError, OverflowError,
                RecursionError):
            return None
        #: In the future, by a clock that was wrong, it would win forever.
        if type(em) not in (int, float) or not em <= time.time() \
                or not isinstance(eid, str):
            return None
        return float(em), eid

    def _aplica_lingua(self) -> None:
        """Exercises, concepts and curriculum in the current language.

        The text comes from the translation, when there is one
        (`core/traducao.py`); the rest comes from the original. It also sets the
        language of the code's messages.
        """
        from .core import idioma, traducao

        idioma.define(self.lang)
        self._trilhos = {
            nome: [traducao.localiza(e, self.lang) for e in exercicios]
            for nome, exercicios in self._originais.items()}
        #: Every exercise there is to do, track by track.
        #: Last, the ones of the Python exams: the Python track comes first.
        self.exercises = sorted(
            (e for t in TRILHOS for e in self.track(t.nome)),
            key=lambda e: ranks.em_python(e.id))
        #: And every one there is.
        self.by_id = {e.id: e for deste in self._trilhos.values()
                      for e in deste}

        alvo = traducao.lingua_do_conteudo(self.lang)
        nomes = (traducao.textos(alvo).get("curriculum", {}).get("nomes", {})
                 if alvo else {})
        self.concepts = [
            dataclasses.replace(c, name=nomes[c.id]) if c.id in nomes else c
            for c in self._conceitos
        ]
        self.curriculum = Curriculum.build(
            self.concepts,
            [dataclasses.replace(item, archived=item.id in self.arquivados)
             for t in TRILHOS for item in t.itens(self._trilhos[t.nome])],
        )
        if hasattr(self, "progress"):
            self.reload_learner()

    # -- lifecycle ---------------------------------------------------------

    @property
    def pasta(self) -> Path:
        """The practice folder. Asked each time, because another ft42 may have
        changed it, or been the first to choose it, with this one open."""
        return trabalho.onde(self.dir).pasta

    @pasta.setter
    def pasta(self, dada: Path) -> None:
        self.dir = dada

    def close(self) -> None:
        self.progress.close()

    def __enter__(self) -> "Context":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    # -- queries used by several screens -----------------------------------

    def t(self, chave: str, **params) -> str:
        """A word of the interface, in the chosen language.

        Every screen goes through here. The language choice stopped counting
        only for the library: it counts for what is read anywhere.
        """
        return texto(chave, self.lang, **{**keys.NAS_FRASES, **params})

    def etiqueta(self, chave: str) -> str:
        """Translates a key label, if it is a catalogue key."""
        return talvez(chave, self.lang)

    def rotulo_nivel(self, nivel) -> str:
        """A level's name, translated."""
        return self.t(f"nivel.{int(nivel)}")

    def canvas(self) -> Canvas:
        return Canvas(self.palette, self.width, tema=self.tema)

    def set_tema(self, nome: str) -> None:
        self.escolhe("tema", nome)

    def escolhe(self, campo: str, nome: str) -> None:
        """Swaps the drawing, the colours or the logo, and saves the choice."""
        if nome not in aspeto.ESCOLHAS[campo]:
            return
        self.aspeto[campo] = nome
        aspeto.guarda(campo, nome)
        self.veste()

    def veste(self, **a_ver: str) -> None:
        """Puts on what was chosen, or what is only being looked at."""
        usa = self.aspeto | a_ver
        self.tema = aspeto.carrega(usa["tema"], usa["logo"])
        self.palette.veste(usa["cores"] if self.pinta else "terminal")

    @property
    def solved(self) -> int:
        feitos = self.progress.tried(solved=True)
        return sum(e.id in feitos for e in self.exercises)

    @property
    def nota_dos_arquivados(self) -> str:
        """The archived ones the learner solved: they are not in the total, and
        a count that went down with no reason given would look like a loss."""
        n = len(self.progress.tried(solved=True) & self.arquivados)
        return "" if not n else L(
            f"mais {n} arquivado" + "s" * (n > 1),
            f"plus {n} archived",
            f"plus {n} archivé" + "s" * (n > 1))

    @property
    def total(self) -> int:
        return len(self.exercises)

    def reload_learner(self) -> None:
        """Rebuilds the learner after a new declaration.

        The domain is derived — from the items passed and from what is declared —
        so a declaration made in the middle of a session is only seen after this.
        """
        self.learner = Learner.from_progress(
            self.curriculum,
            self.progress,
            declared={"terminal", *self.progress.declarations()},
        )

    def set_lang(self, lang: str) -> None:
        """Swaps the library's language mid-session, and saves it.

        The search index is built for one language, so swapping it drops the
        one there was. That is why the language could only be chosen on the command
        line — and whoever reads the library in French had to leave the tool to
        say so.
        """
        if lang not in LANGS:
            raise ValueError(lang)
        self.lang = lang
        save_lang(lang)
        self._aplica_lingua()
        self._caminhos = {}
        self._index = None

    @property
    def index(self) -> search.Index:
        """The search index, built when somebody searches: most of the time
        nobody does, and it was a third of what opening ft42 took."""
        if self._index is None:
            self._index = search.build(
                self.exercises, self.concepts, self.library.for_lang(self.lang))
        return self._index

    @property
    def prova(self) -> Prova | None:
        """The exam that is running, read from its file each time.

        There is no copy in memory: `--grade` in another terminal moves it on.
        One whose time is over is not running, even if nobody noted it down.
        """
        prova = em_curso(self, self.pasta)
        return None if prova is None or prova.parou else prova

    @property
    def fecha_a_ajuda(self) -> Prova | None:
        """The exam running here or in the usual folder.

        Known limit: one opened with `--dir` in another folder is not seen from
        here. ft42 keeps no list of the folders it was used in.
        """
        prova = self.prova or em_curso(self, trabalho.usual())
        return None if prova is None or prova.parou else prova

    @property
    def sem_ajuda(self) -> bool:
        """While an exam runs: no hints, no solutions and no library. With
        `--dir`, the one in the usual folder went unnoticed."""
        return self.fecha_a_ajuda is not None

    def conta(self, ids) -> str:
        """How many of these are done: `3/19`. The only count of exercises, for
        the top of a screen and for a line of a list."""
        ids = [i for i in ids if i in self.by_id]
        feitos = self.progress.tried(solved=True)
        return f"{sum(i in feitos for i in ids)}/{len(ids)}"

    def nome_do_trilho(self, eid: str) -> str:
        """What the menu calls the list this exercise is in."""
        lista = ranks.lista_de(eid)
        return self.t(next((titulo for nome, titulo, _ in MENU
                            if nome == lista), do_id(eid).titulo))

    def tema_de(self, eid: str):
        """`(number, theme)`; `None` for one that has no theme."""
        return next(((n, tema) for temas in self._temas.values()
                     for n, tema in enumerate(temas, 1) if eid in tema.ids),
                    None)

    def lugar(self, eid: str) -> list[str]:
        """Where an exercise is, by name: its track, and its theme or rank."""
        rank, tema = ranks.lista_de(eid)[-2:], self.tema_de(eid)
        return [self.nome_do_trilho(eid), *(
            [tema[1].nome] if tema else [f"Rank {rank}"] if rank else [])]

    def a_volta_de(self, eid: str) -> list[str]:
        """The ids of that place: what the count on its screen is about."""
        tema = self.tema_de(eid)
        if tema:
            return [i for i in tema[1].ids if i in self.by_id]
        return self._ids(ranks.lista_de(eid) or do_id(eid).nome)

    def track(self, name: str) -> list:
        """A track's exercises, in order.

        The name can be a prefix of the ids — `exame/02` gives only the rank 02
        ones, which is what the timed exam session uses.
        """
        return [e for e in self._do_trilho(name)
                if e.id not in self.arquivados]

    def temas(self, name: str) -> tuple:
        """The themes of a list, when they hold all of it. `exame/01` has them,
        and all the exams together do not."""
        temas = self._temas[(do_id if "/" in name else do_nome)(name).nome]
        dos_temas = {i for t in temas for i in t.ids}
        lista = self.track(name)
        return temas if lista and dos_temas.issuperset(
            e.id for e in lista) else ()

    def parte(self, eid: str) -> Troco:
        """The exercises of the same part of the same theme, in order. Empty
        for one that has no theme. As in the order, an id that is not loaded
        is passed over."""
        return next((Troco(i for i in parte if i in self.by_id)
                     for temas in self._temas.values() for t in temas
                     if (parte := t.parte_de(eid))), Troco())

    def titulo_na_lista(self, exercise) -> str:
        """The heading it goes under in a whole list: its theme and which part
        of it, or its level when it has no theme. The part comes first: at 40
        columns the end is cut, and each theme is there twice."""
        achado = self.tema_de(exercise.id)
        if achado:
            n, tema = achado
            parte = "base" if exercise.id in tema.base else "fundo"
            return f"{self.t(f'tema.{parte}')} · {n}. {tema.nome}"
        return (L("nível", "level", "niveau") + f" {exercise.level.value}, "
                + self.rotulo_nivel(exercise.level.value))

    def filas(self, rank: ranks.Rank) -> tuple[tuple[str, ...], ...]:
        """What to train for a rank, in order: what prepares for it, and then
        its own, if its exam is open. Empty: just its list."""
        if not rank.fila:
            return ()
        return (Troco(rank.fila), (*rank.fila, *(
            e.id for e in self.track(ranks.lista(rank.numero)))))

    def filas_do(self, plano) -> tuple[tuple[str, ...], ...]:
        """A project's path: what its themes start with, and then all of it."""
        base = {i for temas in self._temas.values() for t in temas
                for i in t.base}
        comeco = Troco(i for i in plano.ids if i in base)
        return comeco, (*comeco, *(i for i in plano.ids if i not in base))

    def _do_trilho(self, name: str) -> list:
        """`track`, with the archived ones too."""
        prefixo = name if "/" in name else ""
        trilho = do_id(name) if prefixo else do_nome(name)
        return [e for e in self._trilhos[trilho.nome]
                if e.id.startswith(prefixo)]

    def arquivado_de(self, name: str, exercise) -> bool:
        """Whether this one was in that track's list, and left it. Whoever had
        it open goes on with it."""
        return exercise.id in self.arquivados \
            and exercise in self._do_trilho(name)

    def page_for(self, concept: str):
        """The library page for a concept, in the active language."""
        return self.library.get(concept, self.lang)

    def page_concept(self, exercise) -> str | None:
        """The concept whose page best explains this exercise.

        The first one the exercise teaches and has a page; otherwise the first
        it requires. It is what the library key opens, so the person does not
        have to choose.
        """
        for cid in (*exercise.teaches, *exercise.requires):
            if self.library.has(cid):
                return cid
        return None

    def runner_for(self, exercise):
        """The right evaluator for the exercise's track.

        It is this that lets an exercise screen serve shell and Makefile without
        knowing the difference.
        """
        return do_id(exercise.id).corrige(exercise)

    def resolve(self, token: str, track: str = "shell"):
        """Accepts `22`, `022`, `shell/022`, `make/003` or part of the title."""
        token = token.strip()
        if not token:
            return None
        if token.isdecimal():
            return self.by_id.get(f"{track}/{int(token):03d}")
        if token in self.by_id:
            return self.by_id[token]
        matches = [
            e for e in self.exercises
            if search.fold(token) in search.fold(e.title)
        ] or [e for e in self.exercises
              if search.na_escrita_de_hoje(token, search.fold(e.title))]
        return matches[0] if len(matches) == 1 else None

    def caminho(self, projeto) -> "Caminho":
        """A project's path, computed once per session."""
        guardado = self._caminhos.get(projeto.id)
        if guardado is None:
            guardado = caminho(projeto, self.curriculum, self.library.has)
            self._caminhos[projeto.id] = guardado
        return guardado

    def milestones(self) -> dict:
        return por_milestone(self.projetos)

    def onde_estou(self):
        """The first project whose path is not yet all done.

        It is the equivalent of a piscine's «day»: it locks nothing, but answers
        the question everyone asks on opening the tool.
        """
        for projeto in self.projetos:
            plano = self.caminho(projeto)
            if self.propoe((plano.ids,)):
                return projeto
        return self.projetos[0] if self.projetos else None

    def no_exame(self) -> str:
        """The id the exam is at. Training does not propose it: it only opens
        in the exam, and going from one to the other has to be asked for."""
        prova = self.prova
        return prova.actual if prova is not None else ""

    def _regras(self) -> dict:
        """What `core/a_seguir.py` has to know, besides the lists."""
        return {"feito": self.progress.tried(solved=True),
                "nunca": {self.no_exame()}, "evita": self.por_avaliar,
                "repete": self._repete}

    def propoe(self, listas, depois_de: str = ""):
        """The next exercise of these lists of ids, from the narrowest to the
        widest. A suggestion, never a condition: any other can be opened."""
        eid = a_seguir([type(lista)(i for i in lista if i in self.by_id)
                        for lista in listas], depois_de, **self._regras())
        return self.by_id.get(eid)

    def no_projeto(self, plano):
        """Where enter goes on, in a project's path: as at the start, without
        leaving it. `None` when it is all solved."""
        filas = self.filas_do(plano)
        ultimo = self._aberto_por_ultimo(set(plano.ids))
        return self._continua(ultimo) or self._depois(filas, ultimo)

    def _aberto_por_ultimo(self, daqui: set[str], arquivado=None) -> str:
        """The last one worked on, of these ones. Empty for none.

        One with a file counts from when it was opened, by the marker in
        `subject/`: whoever left to write the answer comes back to it. A shell
        one leaves nothing there, and counts from its last attempt. A skip
        counts too: what was skipped is not proposed again right away.

        An archived one is in no list, and whoever was in the middle of it comes
        back to it all the same, when `arquivado` says it was in this one."""
        visto = respostas.em_subject(self.pasta)
        eid, quando = self.progress.last_attempt() or ("", 0.0)
        abertos = [(respostas.aberto_em(self.pasta), visto[0])] \
            if visto else []
        if eid in self.by_id and not em_ficheiro(self.by_id[eid]):
            abertos.append((quando, eid))
        if self.saltou:
            abertos.append(self.saltou)
        no_exame = self.no_exame()
        abertos = [(em, eid) for em, eid in abertos
                   if eid != no_exame and eid in self.by_id and (
                       eid in daqui or arquivado and eid in self.arquivados
                       and arquivado(self.by_id[eid]))]
        return max(abertos, key=lambda a: a[0])[1] if abertos else ""

    def _continua(self, ultimo: str, a_rever: bool = False):
        """This one, if there is still something to do in it."""
        if not ultimo or ultimo in self.por_avaliar:
            return None
        e = self.by_id[ultimo]
        return e if not self.progress.stats(ultimo).solved \
            or a_rever and respostas.a_rever(self, e) else None

    def _depois(self, listas, ultimo: str):
        """The one after it; or itself, when it could not be graded and is all
        there is."""
        return self.propoe(listas, ultimo) or self.propoe(listas)

    def next_exercise(self, track: str | None = None):
        """The first one to solve in a list, or of all, from its start."""
        return self.propoe((self._ids(track),))

    def _ids(self, track: str | None = None) -> list[str]:
        return [e.id for e in (self.track(track) if track
                               else self.exercises)]

    def _listas_de(self, eid: str) -> list:
        """The lists an exercise is in, whatever the door it was opened from:
        its part of its theme, and its track.

        In the exams, the rank is what matters: whoever trains rank 02 must not
        be thrown to 05 midway. Nor from Python to C; and from C to the track
        that teaches Python, before the exams in it."""
        listas = [self.parte(eid)]
        if do_rank := ranks.lista_de(eid):
            listas.append(self._ids(do_rank))
        python = self._ids("python")
        if ranks.em_python(eid):
            return [*listas, python]
        trilho = do_id(eid).nome
        listas.append([i for i in self._ids(trilho) if not ranks.em_python(i)])
        return [*listas, python] if trilho == "exame" else listas

    def proximos(self, quantos: int = 5) -> list:
        """What enter opens at the start, and what comes after it in the same
        track. With an exam running, only the one it is at."""
        primeiro = self.para_continuar()
        if primeiro is None or primeiro.id == self.no_exame():
            return [primeiro] if primeiro else []
        regras = self._regras()
        #: As it will be once the first one is solved.
        regras["feito"] = {*regras["feito"], primeiro.id}
        depois = por_ordem(self._listas_de(primeiro.id), primeiro.id, **regras)
        return [primeiro, *(self.by_id[i] for i in depois[:quantos - 1])]

    def para_continuar(self, track: str | None = None, filas=()):
        """What enter opens at the start: the last exercise worked on.

        With an exam running, the one it is at.

        In a list, `track` is the list's: the same answer, without leaving it.
        While `filas` have something to solve, the list is `filas`.

        If the last one is solved, the one after it, unless `--review` opened it
        to be done again.
        """
        no_exame = self.no_exame()
        if no_exame and track is None:
            return self.by_id[no_exame]
        if self.propoe(filas):
            ultimo = self._aberto_por_ultimo({i for f in filas for i in f})
        else:
            ultimo = self._aberto_por_ultimo(
                set(self._ids(track)), lambda e: track is None
                or self.arquivado_de(track, e))
        if aberto := self._continua(ultimo, a_rever=track is None):
            return aberto
        if track is None:
            seguinte = ultimo and self.next_after(self.by_id[ultimo])
            return seguinte or self.next_exercise()
        #: Without leaving this list: `exame/01` has the same themes as C.
        dela = self._ids(track)
        return self._depois((*filas, self.parte(ultimo), dela), ultimo)

    def next_after(self, exercise, filas=(), so_em_ficheiro: bool = False):
        """The exercise that comes after this one, for automatic advance.

        In `filas` first, for whoever is in a project or a rank. Then what the
        menu would say, whatever the door: its part of its theme, its track, and
        at last any. `None` when there is nothing left. The order inside them is
        `core/a_seguir.py`'s.
        """
        listas = [*filas, *self._listas_de(exercise.id), self._ids()]
        if so_em_ficheiro:
            listas = [type(lista)(
                i for i in lista if i in self.by_id
                and em_ficheiro(self.by_id[i])) for lista in listas]
        return self.propoe(listas, exercise.id)

    def estado(self, exercise) -> str:
        """Done, tried, or still to do: the sign of its line in a list. Nothing
        is locked, and no sign says that one is above anybody."""
        stats = self.progress.stats(exercise.id)
        return ("feito" if stats.solved else
                "tentado" if stats.attempts else "por_fazer")

    def mark(self, exercise) -> str:
        """That sign, drawn. A symbol, never just colour."""
        return marca(self.palette, self.tema, self.estado(exercise))
