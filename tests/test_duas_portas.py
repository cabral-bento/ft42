"""One answer, two doors: enter on the exercise's screen, and `drill --grade`.

Each door reads the file, grades it and says what happened, and each did it
with code of its own. This table is what the student sees and what is recorded,
door by door, with and without an exam running. A phrase here is written by
hand, letter by letter. Where the two doors say different things, both are here
as they are today, so that joining their code does not change either unseen.

What is proved elsewhere, and is not repeated:

- a FIFO, `/dev/zero`, a file of 50 GB, a folder: `test_ler_resposta`;
- a link that leads out of the folder, files nobody asked for: `test_varios_ecra`;
- three enters in a row in a real terminal: `test_cartao`;
- the same file that now passes: `test_opcao_a_opcao`;
- help, clock and full disk in an exam: `test_exame_ecra`, `test_exame_rendu`;
- what is recorded besides the result: `test_migrar` (help, hint, a review),
  `test_exame_rendu` (the time);
- which exercise comes next, for many learners: `test_a_seguir`.
"""

from __future__ import annotations

import contextlib
import copy
import dataclasses
import errno
import itertools
import json
import re
import shutil
import sqlite3
from pathlib import Path

import pytest

from ft42 import app, prova, rendu
from ft42.cli import build_parser
from ft42.core import cpack, idioma, runner
from ft42.core.varios import referencia
from ft42.core.verdict import Fault, Finding, Report, Severity
from ft42.ui import screens
from ft42.ui.screen import Palette
from terminal24 import desenha, ft42

UM, VARIOS = "exame/020-fizzbuzz", "exame/020-first_word"
PORTAS = ("menu", "exame", "grade", "exame-grade")
LINGUAS = ("pt", "en", "fr")
INICIAL = "/* write it here */\n"
PISTA = "Olha para o resto da divisão."
SEM_ESPACO = "/* no space */\n"
SEM_CC = "/* no compiler */\n"
LISTA = next(e for e in cpack.load_exercises(
    Path(__file__).parent / "dados" / "varios_ficheiros.toml")
    if e.id == "prova/lista")
_VISTOS: dict = {}


def depressa(e) -> tuple:
    """A loop without end is given up on in two seconds, and not in ten."""
    return tuple(dataclasses.replace(c, timeout=2.0) for c in e.cases)


def com_iniciais(e):
    if e.id == UM:
        return dataclasses.replace(
            e, starter=INICIAL, hints=(PISTA,), cases=depressa(e))
    if e.id == VARIOS:
        return dataclasses.replace(
            LISTA, id=VARIOS, title=e.title, starter=INICIAL,
            cases=depressa(LISTA), asked=tuple(
                dataclasses.replace(a, starter=INICIAL) for a in LISTA.asked))
    return e


class Corretor:
    """The real grader, asked once for each answer, and in Portuguese: every
    door gets the same verdict, and what is looked at is what it does with it.
    `SEM_CC` stands for a machine without the compiler, and `SEM_ESPACO` for
    one with no room to compile in."""

    def __init__(self, verdadeiro, exercise) -> None:
        self.verdadeiro, self.e = verdadeiro, exercise

    def check(self, answer) -> Report:
        textos = answer if isinstance(answer, dict) else {"": answer}
        if SEM_CC in textos.values():
            return Report(self.e.id, findings=[Finding(
                Severity.FAIL, "falta o cc", fault=Fault.ENVIRONMENT,
                why="Sem ele nada se corrige.", fix="Instala-o.")])
        if SEM_ESPACO in textos.values():
            raise OSError(errno.ENOSPC, "No space left on device", "/x")
        chave = self.e.id, json.dumps(textos)
        if chave not in _VISTOS:
            lang = idioma.L("pt", "en", "fr")
            idioma.define("pt")
            try:
                _VISTOS[chave] = self.verdadeiro.check(answer)
            finally:
                idioma.define(lang)
        return copy.deepcopy(_VISTOS[chave])


@pytest.fixture
def abre_ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    a_serio, aplica = app.Context.runner_for, app.Context._aplica_lingua

    def com_eles(ctx) -> None:
        ctx._originais = {**ctx._originais, "exame": [
            com_iniciais(e) for e in ctx._originais["exame"]]}
        aplica(ctx)
    monkeypatch.setattr(app.Context, "_aplica_lingua", com_eles)
    monkeypatch.setattr(app.Context, "runner_for",
                        lambda ctx, e: Corretor(a_serio(ctx, e), e))
    with contextlib.ExitStack() as pilha:
        def abre(lang="pt"):
            idioma.define(lang)
            return pilha.enter_context(app.Context(
                tmp_path / "p.db", palette=Palette(enabled=False), lang=lang))
        yield abre


# ===========================================================================
#  What the student reads
# ===========================================================================
#
#  On the screen: the card up to the path and, after the `›`, what is said over
#  the keys. On the command: everything it printed. ` … ` stands for what is
#  not in the table; without it, the row is all there is. `DIR` is the folder of
#  the answers, `rendu/` or the exam's.

NOMES = {UM: "fizzbuzz.c", VARIOS: "lista.c"}
#: In the order they happen to one student, and what each leaves recorded.
ESTADOS = {
    "as it came": (2, []), "missing": (2, []), "link in circles": (2, []),
    "a folder": (2, []), "parent is a file": (2, []),
    "no compiler": (2, []), "no room": (2, []),
    "does not compile": (1, [0]), "wrong": (1, [0]), "wrong again": (1, []),
    "deadline": (1, [0]), "right": (0, [1]), "right again": (0, [1])}

ABRE = {
    UM: {"pt": "1. Escreve a resposta: … neste ficheiro:",
         "en": "1. Write your answer: … in this file:",
         "fr": "1. Écris ta réponse : … dans ce fichier :"},
    VARIOS: {"pt": "1. Escreve estes ficheiros. … nesta pasta:",
             "en": "1. Write these files. … in this folder:",
             "fr": "1. Écris ces fichiers. … dans ce dossier :"}}
CORRIGE = {
    UM: {"pt": " … Corrige neste ficheiro (tecla e), grava e carrega enter "
               "outra vez:",
         "en": " … Fix it in this file (e key), save and press enter again:",
         "fr": " … Corrige ici (touche e), enregistre et appuie encore sur "
               "entrée :"},
    VARIOS: {"pt": " … Corrige estes ficheiros (tecla e), grava e carrega "
                   "enter outra vez:",
             "en": " … Fix these files (e key), save and press enter again:",
             "fr": " … Corrige ces fichiers (touche e), enregistre et appuie "
                   "encore sur entrée :"}}
OUTRA_VEZ = {
    UM: {"pt": "Corrige fizzbuzz.c e corrige outra vez.",
         "en": "Fix fizzbuzz.c and grade it again.",
         "fr": "Corrige fizzbuzz.c et corrige encore."},
    VARIOS: {"pt": "Corrige os ficheiros e corrige outra vez.",
             "en": "Fix the files and grade them again.",
             "fr": "Corrige les fichiers et corrige encore."}}
#: The grader's own words, the same at the two doors.
VEREDITO = {
    "does not compile": "✘ O teu código não compila",
    "wrong": "✘ CASO: saída diferente do esperado",
    "deadline": "✘ CASO: o teu programa não terminou"}
VEREDITO["wrong again"] = VEREDITO["wrong"]
CASO = {UM: "caso 1", VARIOS: "the given main"}

#: The same at the two doors, in what comes after the verdict.
A_MESMA = {
    UM: {"pt": "O ficheiro é o mesmo da última correção, por isso não contou "
               "como outra tentativa. Muda-o, grava e corrige.",
         "en": "The file is the same as the last time it was graded, so it did "
               "not count as another attempt. Change it, save and grade it.",
         "fr": "Le fichier est le même qu'à la dernière correction : cela n'a "
               "pas compté comme une autre tentative. Modifie-le, enregistre "
               "et corrige."},
    VARIOS: {"pt": "Os ficheiros são os mesmos da última correção, por isso "
                   "não contou como outra tentativa. Muda-os, grava e corrige.",
             "en": "The files are the same as the last time they were graded, "
                   "so it did not count as another attempt. Change them, save "
                   "and grade.",
             "fr": "Les fichiers sont les mêmes qu'à la dernière correction : "
                   "cela n'a pas compté comme une autre tentative. "
                   "Modifie-les, enregistre et corrige."}}
UMA_PASTA = {
    "pt": "NOME não é um ficheiro normal, por isso não o li nem conta como "
          "tentativa. Muda-lhe o nome, cria um ficheiro novo com o nome de "
          "antes e corrige outra vez.",
    "en": "NOME is not a regular file, so I did not read it and it does not "
          "count as an attempt. Rename it, create a new file with the old name "
          "and grade it again.",
    "fr": "NOME n'est pas un fichier normal : je ne l'ai pas lu et cela ne "
          "compte pas comme tentative. Renomme-le, crée un nouveau fichier "
          "avec l'ancien nom et corrige encore."}
COMO_VIERAM = {
    "pt": "Os ficheiros ainda estão como vieram, por isso não conta como "
          "tentativa. Muda-os, grava e corrige.",
    "en": "The files are still as they came, so it does not count as an "
          "attempt. Change them, save and grade.",
    "fr": "Les fichiers sont encore tels quels : cela ne compte pas comme "
          "tentative. Modifie-les, enregistre et corrige."}
VOLTAS = "Too many levels of symbolic links"
NAO_LI = {
    "pt": "Não consegui ler ONDE: PORQUE. Não conta como tentativa.",
    "en": "Could not read ONDE: PORQUE. It does not count as an attempt.",
    "fr": "Impossible de lire ONDE : PORQUE. Cela ne compte pas comme "
          "tentative."}
SEM_COMPILADOR = {
    "pt": "⚠ falta o cc [ambiente] Sem ele nada se corrige. … Não conta como "
          "tentativa.",
    "en": "⚠ falta o cc [the environment] Sem ele nada se corrige. … It does "
          "not count as an attempt.",
    "fr": "⚠ falta o cc [l'environnement] Sem ele nada se corrige. … Cela ne "
          "compte pas comme tentative."}


def nao_li(lang: str, onde: str, porque: str) -> str:
    return NAO_LI[lang].replace("ONDE", onde).replace("PORQUE", porque)


#: The screen, state by state: what it says under the card.
NO_ECRA = {
    UM: {
        "as it came": {
            "pt": "O ficheiro ainda está como veio, por isso não conta como "
                  "tentativa. Muda-o, grava e carrega enter.",
            "en": "The file is still as it came, so it does not count as an "
                  "attempt. Change it, save and press enter.",
            "fr": "Le fichier est encore tel quel : cela ne compte pas comme "
                  "tentative. Modifie-le, enregistre et appuie sur entrée."},
        "missing": {
            "pt": "Ainda não há resposta: esse ficheiro não existe. Grava-o no "
                  "teu editor e carrega enter outra vez.",
            "en": "There is no answer yet: that file does not exist. Save it "
                  "in your editor and press enter again.",
            "fr": "Pas encore de réponse : ce fichier n'existe pas. "
                  "Enregistre-le dans ton éditeur et appuie encore sur "
                  "entrée."},
        #: With several files, and on the command, it also says that it does
        #: not count as an attempt. Here it does not.
        "link in circles": {
            "pt": f"Não consegui ler esse ficheiro: {VOLTAS}.",
            "en": f"Could not read that file: {VOLTAS}.",
            "fr": f"Impossible de lire ce fichier : {VOLTAS}."},
        #: On the command, this is «there is no answer yet».
        "parent is a file": {
            "pt": "Não consegui ler esse ficheiro: Not a directory.",
            "en": "Could not read that file: Not a directory.",
            "fr": "Impossible de lire ce fichier : Not a directory."}},
    VARIOS: {
        "as it came": COMO_VIERAM,
        "missing": {
            "pt": "Ainda não há resposta: não há nenhum destes ficheiros. "
                  "Grava-os no teu editor e carrega enter outra vez.",
            "en": "There is no answer yet: none of these files is there. Save "
                  "them in your editor and press enter again.",
            "fr": "Pas encore de réponse : aucun de ces fichiers n'est là. "
                  "Enregistre-les dans ton éditeur et appuie encore sur "
                  "entrée."},
        "link in circles": {lang: nao_li(lang, "DIR/first_word/lista.c", VOLTAS)
                            for lang in LINGUAS},
        #: Only on the card, which says the folder cannot be used.
        "parent is a file": dict.fromkeys(LINGUAS, "")}}
SEM_PASTA = {"pt": "⚠ Não consegui usar ~/ft42-rendu: File exists. ",
             "en": "⚠ Could not use ~/ft42-rendu: File exists. ",
             "fr": "⚠ Impossible d'utiliser ~/ft42-rendu : File exists. "}
SEM_LUGAR = {"pt": "Não consegui corrigir: No space left on device.",
             "en": "Could not grade it: No space left on device.",
             "fr": "Impossible de corriger : No space left on device."}
SALTA = {"pt": " Podes saltar este exercício: tecla s.",
         "en": " You can skip this exercise: s key.",
         "fr": " Tu peux passer cet exercice : touche s."}
#: At the third failure. The command says nothing of it, at any.
JA_PODES = {"pt": "Já podes ver a solução: h.",
            "en": "You can see the solution now: h.",
            "fr": "Tu peux maintenant voir la solution : h."}
CERTO = {"pt": "✔ correcto — TITULO resolvido, CASOS casos. A seguir: VEM ",
         "en": "✔ correct — TITULO solved, CASOS cases. Next: VEM ",
         "fr": "✔ correct — TITULO résolu, CASOS cas. Ensuite : VEM "}


def no_ecra(eid: str, estado: str, lang: str, exame: bool) -> str:
    if estado in VEREDITO:
        por_baixo = A_MESMA[eid][lang] if estado == "wrong again" else \
            JA_PODES[lang] if estado == "deadline" and not exame else ""
        cartao = VEREDITO[estado] + CORRIGE[eid][lang]
    elif estado == "no compiler":
        return SEM_COMPILADOR[lang].replace(" … ", " ") \
            + ("" if exame else SALTA[lang])
    elif estado.startswith("right"):
        #: The next one, already open.
        vem = "union" if exame else {UM: "ft_putstr", VARIOS: "fizzbuzz"}[eid]
        return CERTO[lang].replace("VEM", vem) + ABRE[UM][lang]
    else:
        por_baixo = {"a folder": UMA_PASTA, "no room": SEM_LUGAR}.get(
            estado, NO_ECRA[eid].get(estado))[lang]
        cartao = (SEM_PASTA[lang] if estado == "parent is a file" else "") \
            + ABRE[eid][lang]
    return f"{cartao} › {por_baixo}" if por_baixo else cartao


#: The command, state by state.
NO_COMANDO = {
    UM: {
        "as it came": {
            "pt": "fizzbuzz.c ainda está como veio, por isso não conta como "
                  "tentativa. Muda-o, grava e corrige outra vez.",
            "en": "fizzbuzz.c is still as it came, so it does not count as an "
                  "attempt. Change it, save and grade it again.",
            "fr": "fizzbuzz.c est encore tel quel : cela ne compte pas comme "
                  "tentative. Modifie-le, enregistre et corrige encore."},
        "missing": {
            "pt": "Ainda não há resposta: cria DIR/fizzbuzz/fizzbuzz.c",
            "en": "There is no answer yet: create DIR/fizzbuzz/fizzbuzz.c",
            "fr": "Pas encore de réponse : crée DIR/fizzbuzz/fizzbuzz.c"},
        "link in circles": {lang: nao_li(lang, "DIR/fizzbuzz/fizzbuzz.c", VOLTAS)
                            for lang in LINGUAS}},
    VARIOS: {
        "as it came": COMO_VIERAM,
        "missing": {
            "pt": "Ainda não há resposta: cria os ficheiros em DIR/first_word",
            "en": "There is no answer yet: create the files in DIR/first_word",
            "fr": "Pas encore de réponse : crée les fichiers dans "
                  "DIR/first_word"},
        "link in circles": NO_ECRA[VARIOS]["link in circles"]}}
A_PISTA = {"pt": " … pista: ", "en": " … hint: ", "fr": " … indice : "}
SALTA_NO_COMANDO = {
    "pt": " Podes saltar este exercício: ft42 drill --next.",
    "en": " You can skip this exercise: ft42 drill --next.",
    "fr": " Tu peux passer cet exercice : ft42 drill --next."}
PARABENS = {"pt": "✔ Parabéns — TITULO passou CASOS casos.",
            "en": "✔ Well done — TITULO passed CASOS cases.",
            "fr": "✔ Bravo — TITULO a passé CASOS cas."}
A_SEGUIR = {"pt": " union · nível 2/4 · … resposta DIR/union/union.c",
            "en": " union · level 2/4 · … answer DIR/union/union.c",
            "fr": " union · niveau 2/4 · … réponse DIR/union/union.c"}


def no_comando(eid: str, estado: str, lang: str, exame: bool) -> str:
    if estado in VEREDITO:
        #: The hint goes with the first two failures of whoever is training. The
        #: third has none, and only the screen says that the solution can be seen.
        pista = A_PISTA[lang] + PISTA + " " \
            if eid == UM and not exame and estado != "deadline" else " … "
        return VEREDITO[estado] + pista + (
            A_MESMA if estado == "wrong again" else OUTRA_VEZ)[eid][lang]
    if estado == "no compiler":
        return SEM_COMPILADOR[lang] + ("" if exame else SALTA_NO_COMANDO[lang])
    if estado.startswith("right"):
        return PARABENS[lang] + (A_SEGUIR[lang] if exame else "")
    if estado == "no room":
        #: Not the answer, and it was read: the screen says «could not grade».
        return nao_li(lang, "/x", "No space left on device")
    if estado == "parent is a file":
        if exame:
            #: The folder is prepared first here, and that is what fails.
            pasta = {UM: "fizzbuzz", VARIOS: "first_word"}[eid]
            return nao_li(lang, f"DIR/{pasta}", "File exists")
        estado = "missing"
    if estado == "a folder":
        return UMA_PASTA[lang]
    return NO_COMANDO[eid][estado][lang]


def bate(visto: str, escrito: str) -> bool:
    inicio, corte, fim = escrito.partition(" … ")
    if not corte:
        return visto == escrito
    return visto.startswith(inicio) and visto.endswith(fim) \
        and len(visto) >= len(inicio) + len(fim)


# ===========================================================================
#  The student
# ===========================================================================


def respostas(e, como: str) -> dict:
    """The files of an answer: the reference, with the last one spoilt."""
    certos = referencia(e)
    if isinstance(certos, str):
        certos = {e.filename: certos}
    if como.startswith("right"):
        return certos
    antes = "int\tmain(void)" if len(certos) == 1 else \
        '#include "lista.h"\nint\tsoma(t_no *l)'
    corpo = "" if len(certos) == 1 else "\t(void)l;\n"
    mau = {"as it came": INICIAL, "no compiler": SEM_CC, "no room": SEM_ESPACO,
           "does not compile": f"{antes}\n{{\n{corpo}\treturn (0)\n}}\n",
           "wrong": f"{antes}\n{{\n{corpo}\treturn (0);\n}}\n",
           "deadline": f"{antes}\n{{\n{corpo}\tvolatile int i = 0;\n"
                       "\twhile (1)\n\t\ti = !i;\n}\n"}
    mau["wrong again"] = mau["wrong"]
    if como == "as it came":
        return dict.fromkeys(certos, INICIAL)
    return {**certos, list(certos)[-1]: mau[como]}


class Aluno:
    """Somebody at one of the doors, with one exercise open."""

    def __init__(self, ctx, capsys, porta: str, eid: str) -> None:
        self.ctx, self.capsys, self.porta = ctx, capsys, porta
        self.e, self.exame = ctx.by_id[eid], porta.startswith("exame")
        self.dir = ctx.pasta / "rendu"
        if self.exame:
            self.dir = ctx.pasta / poe_o_exame(ctx, eid)
            self.drill("--exam", "--status")
        else:
            self.ecra()
        self.pasta = self.dir / self.e.title

    def drill(self, *args) -> tuple[int, str]:
        self.capsys.readouterr()
        codigo = rendu.cmd_rendu(
            self.ctx, build_parser().parse_args(["drill", *args]))
        return codigo, self.capsys.readouterr().out

    def ecra(self, *teclas) -> list:
        return desenha(self.ctx, screens.abre(self.ctx, self.e), teclas)

    def corrige(self, estado: str) -> tuple[int | None, str]:
        """What it leaves with, on the command, and what is read."""
        def grava():
            self.grava(estado)

        if self.porta.endswith("grade"):
            grava()
            codigo, saiu = self.drill("--grade")
            return codigo, self.limpo(saiu)
        #: Saved with the exercise already open, as one does.
        return None, self.limpo(do_ecra(self.ecra(grava, "")[1]))

    def espera(self, estado: str, lang: str) -> str:
        """What the table says is read here."""
        eid = self.e.id
        dito = (no_comando if self.porta.endswith("grade") else no_ecra)(
            eid, estado, lang, self.exame)
        for nome, valor in (("NOME", NOMES[eid]), ("CASO", CASO[eid]),
                            ("TITULO", self.e.title),
                            ("CASOS", "1/1" if eid == UM else "2/2")):
            dito = re.sub(rf"\b{nome}\b", valor, dito)
        return dito

    def limpo(self, texto: str) -> str:
        """On one line, with the folder of the answers as `DIR`: how long it is
        decides where the lines break, and it is another on each machine."""
        curto = "~" + str(self.dir).removeprefix(str(Path.home()))
        for onde in (str(self.dir), curto):
            texto = re.sub(r"\s*".join(map(re.escape, onde)), "DIR", texto)
        nomes = [f"/{t}{f}" for t in ("fizzbuzz", "first_word")
                 for f in ("/fizzbuzz.c", "/lista.c", "")]
        for nome in nomes:
            texto = re.sub(r"(?<=DIR)" + r"\s*".join(map(re.escape, nome)),
                           nome, texto)
        return " ".join(texto.split())

    def grava(self, estado: str) -> None:
        if self.pasta.is_dir():
            shutil.rmtree(self.pasta)
        else:
            self.pasta.unlink(missing_ok=True)
        if estado == "parent is a file":
            self.pasta.write_text("x")
            return
        self.pasta.mkdir(parents=True)
        for nome in respostas(self.e, "right"):
            if estado == "link in circles":
                (self.pasta / nome).symlink_to(nome)
            elif estado == "a folder":
                (self.pasta / nome).mkdir()
            elif estado != "missing":
                (self.pasta / nome).write_text(respostas(self.e, estado)[nome])


def do_ecra(vt) -> str:
    """The card up to the path and, after `›`, what is said over the keys."""
    linhas = vt.linhas()
    topo = next(n for n, linha in enumerate(linhas) if linha.startswith("══"))
    cartao = list(itertools.takewhile(
        lambda linha: not linha.startswith("   ~"), linhas[topo + 1:]))
    fundo = next(n for n, linha in enumerate(linhas) if linha.startswith("──"))
    dito = [n for n, linha in enumerate(linhas) if linha.startswith(" › ")]
    return "\n".join(cartao + (linhas[dito[0]:fundo] if dito else []))


def solucao(eid: str) -> str:
    return next(e.solution for e in cpack.load_c_pack() if e.id == eid)


def poe_o_exame(ctx, eid: str) -> str:
    """An exam with this exercise first, and the name of its folder."""
    prova.Prova.comeca(ctx, ctx.pasta, "02", 180)
    ficheiro = ctx.pasta / ".exame.json"
    dados = json.loads(ficheiro.read_text())
    dados["exercicios"] = [eid, "exame/021-union", "exame/022-hidenp",
                           "exame/023-rostring"]
    ficheiro.write_text(json.dumps(dados))
    return dados["respostas"]


def tentativas(base: Path) -> list[tuple]:
    """As they are on the disk, for whoever opens ft42 next."""
    with contextlib.closing(sqlite3.connect(base)) as con:
        return con.execute("SELECT exercise, passed, origin FROM attempts "
                           "ORDER BY id").fetchall()


# ===========================================================================
#  The table
# ===========================================================================


@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
@pytest.mark.parametrize("lang", LINGUAS)
@pytest.mark.parametrize("porta", PORTAS)
@pytest.mark.parametrize("eid", [UM, VARIOS], ids=["one", "several"])
def test_a_tabela(abre_ctx, capsys, tmp_path, eid, porta, lang):
    """Every state, one after the other, at one door: the words, the exit code
    and the attempts."""
    aluno, erros = Aluno(abre_ctx(lang), capsys, porta, eid), []
    vai_em = tentativas(tmp_path / "p.db")
    assert vai_em == []
    for estado, (codigo, conta) in ESTADOS.items():
        if estado == "right again" and aluno.exame:
            continue  # the exam is already at the next level
        saiu, visto = aluno.corrige(estado)
        espera = aluno.espera(estado, lang)
        if not bate(visto, espera):
            erros.append(f"{estado}: reads\n  {visto}\nand not\n  {espera}")
        if porta.endswith("grade") and saiu != codigo:
            erros.append(f"{estado}: leaves with {saiu} and not {codigo}")
        ha = tentativas(tmp_path / "p.db")
        novas = [(eid, passou, "exam" if aluno.exame else "training")
                 for passou in conta]
        if ha != vai_em + novas:
            erros.append(f"{estado}: records {ha[len(vai_em):]} and not {novas}")
        vai_em = ha
    assert not erros, "\n".join(erros)


@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
@pytest.mark.parametrize("porta", ["menu", "exame"])
@pytest.mark.parametrize("eid", [UM, VARIOS], ids=["one", "several"])
def test_o_que_falhou_sai_do_ecra(abre_ctx, capsys, eid, porta):
    """The table opens the screen again for each state. Here it stays open: it
    fails, the file changes to one that has no verdict, and enter. What had
    failed is not there any more: the words are those of the table, which
    `bate` holds to from the first one of the card."""
    aluno, erros = Aluno(abre_ctx(), capsys, porta, eid), []
    for estado, (codigo, _) in ESTADOS.items():
        if codigo != 2:
            continue
        falhou, depois = (aluno.limpo(do_ecra(vt)) for vt in aluno.ecra(
            lambda: aluno.grava("wrong"), "",
            lambda como=estado: aluno.grava(como), "")[-2:])
        espera = aluno.espera(estado, "pt")
        if estado == "no room":
            #: As it is today: the only one that leaves the old failure there.
            espera = VEREDITO["wrong"].replace("CASO", CASO[eid]) \
                + CORRIGE[eid]["pt"] + " › " + SEM_LUGAR["pt"]
        if VEREDITO["wrong"].replace("CASO", CASO[eid]) not in falhou:
            erros.append(f"{estado}: before it, no failure:\n  {falhou}")
        if not bate(depois, espera):
            erros.append(f"{estado}: reads\n  {depois}\nand not\n  {espera}")
    assert not erros, "\n".join(erros)


NAO_FICOU = {
    "pt": "Mas o resultado não ficou registado: não consegui escrever em ",
    "en": "But the result was not recorded: I could not write to ",
    "fr": "Mais le résultat n'est pas enregistré : impossible d'écrire dans "}


@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
@pytest.mark.parametrize("lang", LINGUAS)
@pytest.mark.parametrize("porta", PORTAS)
def test_o_que_nao_ficou_gravado(abre_ctx, capsys, tmp_path, porta, lang):
    """The attempt cannot be written: the verdict is worth the same, and the
    student is told that it was not kept."""
    aluno = Aluno(abre_ctx(lang), capsys, porta, UM)
    with contextlib.closing(sqlite3.connect(tmp_path / "p.db")) as con:
        con.execute("CREATE TRIGGER cheio BEFORE INSERT ON attempts BEGIN "
                    "SELECT RAISE(ABORT, 'database or disk is full'); END")
        con.commit()
    codigo, visto = aluno.corrige("wrong")
    assert codigo in (None, 1)
    assert VEREDITO["wrong"].replace("CASO", CASO[UM]) in visto
    assert NAO_FICOU[lang] in visto
    assert tentativas(tmp_path / "p.db") == []


# ===========================================================================
#  What comes next, and coming back
# ===========================================================================

NAO_SE_SALTA = ("No exame não se salta: só passas ao nível seguinte quando este "
                "passa. Para o terminar, escreve finish no ecrã do exame.")


def aberto(texto: str) -> str:
    """The exercise whose answer goes in the last path shown."""
    return re.findall(r"DIR/([^/ ]+)", texto)[-1]


@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
@pytest.mark.parametrize("porta", PORTAS)
def test_acertar_e_saltar(abre_ctx, capsys, tmp_path, porta):
    """The same exercises, in the same order, at the two doors; and skipping
    leaves nothing recorded. In the exam it is refused with the same words."""
    ctx = abre_ctx()
    if porta == "grade":
        #: A session of its own: the exercise opened from the menu is below.
        assert rendu.cmd_rendu(ctx, build_parser().parse_args(
            ["drill", "--status", "--rank", "02"])) == 0
    aluno = Aluno(ctx, capsys, porta, VARIOS)
    aluno.grava("right")
    if porta.endswith("grade"):
        #: `--status` too: what refuses to skip does not say where one is.
        vistos = [aluno.limpo(aluno.drill(o)[1] + aluno.drill("--status")[1])
                  for o in ("--grade", "--next", "--next")]
    else:
        vistos = [aluno.limpo("\n".join(vt.linhas()))
                  for vt in aluno.ecra("", "s", "s")[1:]]
    assert [aberto(v) for v in vistos] == (
        ["union"] * 3 if aluno.exame else ["fizzbuzz", "ft_putstr", "ft_strcpy"])
    assert [NAO_SE_SALTA in v for v in vistos] == [False] + [aluno.exame] * 2
    assert tentativas(tmp_path / "p.db") == [
        (VARIOS, 1, "exam" if aluno.exame else "training")]


@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
def test_aberto_no_menu_e_corrigido_no_comando(abre_ctx, capsys):
    """With no session, passing on the command says only that: the next one
    comes with `--next`, and is the one the screen opens."""
    aluno = Aluno(abre_ctx(), capsys, "grade", VARIOS)
    assert aluno.corrige("right") == (
        0, "✔ Parabéns — first_word passou 2/2 casos.")
    assert aberto(aluno.limpo(aluno.drill("--next")[1])) == "fizzbuzz"


@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
@pytest.mark.parametrize("exame", [False, True], ids=["training", "exam"])
def test_sair_a_meio_e_voltar(tmp_path, monkeypatch, exame):
    """On a real terminal, a process each time: the answer, the attempts and
    the level are the same ones, whichever door the student comes back by."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    base, dir_ = tmp_path / ".ft42" / "progress.db", "rendu"
    base.parent.mkdir()
    if exame:
        with app.Context(base, palette=Palette(enabled=False),
                         lang="pt") as ctx:
            dir_ = poe_o_exame(ctx, UM)
    alvo = tmp_path / "ft42-rendu" / dir_ / "fizzbuzz" / "fizzbuzz.c"
    errada = [(UM, 0, "exam" if exame else "training")]
    certa = [(UM, 1, "exam" if exame else "training")]

    def no_menu(*enters, grava=""):
        """What was seen, opening it, pressing enter and leaving with `q`."""
        abre = ("drill", "--exam") if exame else ("shell", UM)
        with ft42("--lang", "pt", *abre, home=tmp_path) as s:
            s.le()
            if exame:
                s.linha()  # there is one running: go back to it
            vistos = [" ".join(" ".join(s.vt.linhas()).split())]
            if grava:
                alvo.write_text(grava)
            for _ in enters:
                s.linha()
                vistos.append(" ".join(" ".join(s.vt.linhas()).split()))
            s.linha("q", pronto=lambda _: False)
            assert s.fecha() == 0
        return vistos

    def no_comando_a_serio() -> tuple[int, str]:
        with ft42("--lang", "pt", "drill", "--grade", home=tmp_path) as s:
            s.le(pronto=lambda _: False)
            return s.fecha(), " ".join(" ".join(s.vt.linhas()).split())

    mau = "int\tmain(void)\n{\n\treturn (0);\n}\n"
    assert "✘" in no_menu("", grava=mau)[1]
    assert tentativas(base) == errada
    ao_voltar, outra_vez = no_menu("")
    assert "✘" not in ao_voltar and A_MESMA[UM]["pt"] in outra_vez
    codigo, saiu = no_comando_a_serio()
    assert codigo == 1 and A_MESMA[UM]["pt"] in saiu
    assert alvo.read_text() == mau and tentativas(base) == errada

    #: Written, and left without grading.
    certo = solucao(UM)
    no_menu(grava=certo)
    assert alvo.read_text() == certo and tentativas(base) == errada
    codigo, saiu = no_comando_a_serio()
    assert codigo == 0 and "✔ Parabéns — fizzbuzz passou" in saiu
    assert tentativas(base) == errada + certa
    if exame:
        assert "union · nível 2/4" in saiu
        assert "nível 2/4 do exame" in no_menu()[0]
    else:
        assert "2 tentativa(s) · resolvido" in no_menu()[0]
    assert alvo.read_text() == certo and tentativas(base) == errada + certa
