"""The verifier of get_next_line: the function runs, with several `BUFFER_SIZE`.

The delivery is compiled with a `main` of ours (`harness/main.c`) and compared
with a reference (`referencia/`) in the same box. The comparison, the box, the
sanitizer and the leaks are those of the C exercises (`core/cex.py`): here are
the cases, and what each difference means in this project.

What the repository does not know for sure only warns: a delivery that does not
compile without `-D BUFFER_SIZE`, one that misbehaves with `BUFFER_SIZE=0`, one
that needs a file besides those of the contract, a global variable, memory kept
after the `NULL`, a call that reads with a line still to return, and a `read`
that never asks for BUFFER_SIZE bytes.

The verdict is that of the mandatory part. An error in the bonus only warns.
"""

from __future__ import annotations

import ctypes
import re
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path

from ft42.core import (cex, gravar, jail, project, runner,
                       varios, verifica)
from ft42.core.idioma import L
from ft42.core.verdict import Finding, Report, Severity

AQUI = Path(__file__).resolve().parent
MAIN = AQUI / "harness" / "main.c"
REFERENCIA = AQUI / "referencia" / "get_next_line.c"

#: Compiled with the sanitizer too: one byte at a time, and several lines in
#: one reading. The other sizes are only compared.
COM_MEMORIA = (1, 42)

#: It may not even start: a `static char rest[1024][BUFFER_SIZE + 1]` is right,
#: and with this one takes a gigabyte. It goes last, and by itself.
ENORME = 100_000

PRAZO = 20.0
PRAZO_DO_ZERO = 5.0

#: The bytes of an accented letter are negative in a `char`.
COM_ACENTOS = "olá mundo\nação\nfim\n"

#: Most files of the root that are looked at for a function that is missing.
MAX_A_MAIS = 30

#: What gcc calls by itself, for a `char buffer[43] = {0}`.
DO_COMPILADOR = frozenset({"memcpy", "memset", "memmove"})

_NOME = re.compile(r"[A-Za-z0-9_][\w.+-]*\.[ch]", re.ASCII)
_SEM_CODIGO = re.compile(
    r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)
_CHAMADA = re.compile(r"(?P<de>.+?) (?P<n>\d+): (?P<valor>.*)", re.S)


def _com_tamanho(nome: str, tamanho: int) -> str:
    return f"{nome}, " + (
        f"BUFFER_SIZE={tamanho}" if tamanho else
        L("sem -D BUFFER_SIZE", "no -D BUFFER_SIZE", "sans -D BUFFER_SIZE"))


# ---------------------------------------------------------------------------
#  The cases
# ---------------------------------------------------------------------------


def _casos(tamanhos: tuple[int, ...], descritores: bool) -> list[cex.CCase]:
    """The cases of the mandatory part, each one with every size.

    `descritores` adds those that do not depend on the size.
    """
    feitos = []

    def junta(nome: str, *args: str, so: tuple[int, ...] = tamanhos,
              **ficheiros: str) -> None:
        for n in so:
            feitos.append(cex.CCase(
                name=_com_tamanho(nome, n), args=args, buffer_size=n,
                files={f"{f}.txt": texto for f, texto in ficheiros.items()},
                timeout=PRAZO))

    junta(L("três linhas", "three lines", "trois lignes"),
          "each", "3", "a.txt", a="uma\nduas\ntrinta e duas\n")
    junta(L("última linha sem `\\n`", "last line without `\\n`",
            "dernière ligne sans `\\n`"),
          "each", "3", "a.txt", a="uma\nduas\nfim")
    junta(L("ficheiro vazio", "empty file", "fichier vide"),
          "each", "1", "a.txt", a="")
    junta(L("só linhas vazias", "only empty lines", "que des lignes vides"),
          "each", "3", "a.txt", a="\n\n\n")
    junta(L("letras com acento", "letters with accents",
            "lettres accentuées"),
          "each", "3", "a.txt", a=COM_ACENTOS)
    for n in tamanhos:
        #: Joining what each reading gives costs the square of the line, and it
        #: is right. The default size is not known: it can be one.
        letras = 5_000 if n < 42 else 20_000 if n < 5_000 else 100_000
        junta(L("linha muito comprida", "very long line", "ligne très longue"),
              "each", "2", "a.txt", so=(n,), a="x" * letras + "\nfim\n")
        if n:
            junta(L("linhas à volta do tamanho", "lines around the size",
                    "lignes autour de la taille"),
                  "each", "3", "a.txt", so=(n,),
                  a="".join("x" * m + "\n" for m in (n - 1, n, n + 1)))
    junta(L("chamadas depois do fim", "calls after the end",
            "appels après la fin"),
          "each", "5", "a.txt", "b.txt", a="uma\nfim", b="outra\n")
    if descritores:
        junta(L("descritor inválido", "invalid descriptor",
                "descripteur invalide"), "bad", "a.txt", a="uma\n")
        junta(L("`read` que falha", "`read` that fails", "`read` qui échoue"),
              "folder")
        #: Before the next one: whoever reads too much loses a line there
        #: as well, and here is where it is told why.
        junta(L("tubo aberto", "open pipe", "tube ouvert"),
              "pipe", "1", "uma linha\n")
        junta(L("`read` que falha a meio da linha",
                "`read` that fails in the middle of the line",
                "`read` qui échoue au milieu de la ligne"), "broken")
    return feitos


def _casos_do_bonus(tamanhos: tuple[int, ...]) -> list[cex.CCase]:
    dois = L("bónus: dois ficheiros à vez", "bonus: two files in turns",
             "bonus : deux fichiers en alternance")
    oito = L("bónus: oito ficheiros à vez", "bonus: eight files in turns",
             "bonus : huit fichiers en alternance")
    casos = (
        (dois, "4", {"a.txt": "a1\na2\na3\n",
                     "b.txt": "primeira de b\nb2\nfim de b"}),
        #: The descriptors go up to 10: a `static` with five places is short.
        (oito, "3", {f"{c}.txt": f"{c}1\n{c}2\n" for c in "abcdefgh"}))
    return [cex.CCase(name=_com_tamanho(nome, n), buffer_size=n, timeout=PRAZO,
                      args=("turn", vezes, *ficheiros), files=ficheiros)
            for nome, vezes, ficheiros in casos for n in tamanhos]


# ---------------------------------------------------------------------------
#  The files of the delivery
# ---------------------------------------------------------------------------


@dataclass
class Entrega:
    """What is compiled of a delivery: by name, as an exercise's answer."""

    ficheiros: dict[str, str]
    a_mais: list[str] = field(default_factory=list)
    """The `.c` it needs and the contract does not ask for."""
    proibidas: list[str] = field(default_factory=list)
    globais: dict[str, str] = field(default_factory=dict)
    """The global variables, and the file each one is in."""


def _da_raiz(pasta: Path, sufixo: str) -> dict[str, str]:
    """The files of the root that can be read. Without the one called as ours."""
    textos = {}
    for caminho in sorted(pasta.glob(f"*{sufixo}")):
        if _NOME.fullmatch(caminho.name) and caminho.name != MAIN.name:
            try:
                textos[caminho.name] = gravar.le_texto(caminho)
            except OSError:
                continue
    return textos


def _do_sistema(nome: str) -> bool:
    """Whether the C library has it. What it has not is a function of the
    student's that is missing, and not a forbidden one."""
    return hasattr(ctypes.CDLL(None), nome)


def _onde(nome: str, ficheiros: dict[str, str]) -> tuple[str, int] | None:
    """The first call to `nome`, outside comments and strings."""
    for ficheiro, texto in ficheiros.items():
        limpo = _SEM_CODIGO.sub(
            lambda m: re.sub(r"[^\n]", " ", m[0]), texto)
        if m := re.search(rf"\b{re.escape(nome)}\s*\(", limpo):
            return ficheiro, limpo.count("\n", 0, m.start()) + 1
    return None


def _le_entrega(pasta: Path, nomes: list[str],
                permitidas: tuple[str, ...]) -> Entrega | None:
    """The files of `nomes` and those they need, or `None` if they cannot be
    put together with what is at the root."""
    fontes = _da_raiz(pasta, ".c")
    cabecalhos = _da_raiz(pasta, ".h")
    if any(nome not in fontes for nome in nomes):
        return None
    with tempfile.TemporaryDirectory(prefix="ft42-gnl-") as tmp:
        raiz = Path(tmp)
        for nome, texto in {**fontes, **cabecalhos}.items():
            (raiz / nome).write_text(texto)

        globais: dict[str, str] = {}

        def simbolos(nome: str) -> tuple[set[str], set[str]] | None:
            #: With `-fno-builtin` each call keeps the name it was written with,
            #: and with `-fno-pic` a table of constants is not a variable.
            feito = runner.compile_c(
                [raiz / nome], raiz / f"{nome}.o", cwd=raiz, jaula=raiz,
                include_dirs=[raiz],
                extra_flags=["-c", "-fno-builtin", "-fno-pic", "-fno-pie",
                             "-DBUFFER_SIZE=42"])
            if not feito.ok:
                return None
            globais.update(dict.fromkeys(
                cex.defined_symbols(feito.binary, "DBC"), nome))
            return (set(cex.defined_symbols(feito.binary)),
                    set(cex.external_symbols(feito.binary)))

        tem: set[str] = set()
        usa: set[str] = set()
        for nome in nomes:
            if (visto := simbolos(nome)) is None:
                return None
            tem |= visto[0]
            usa |= visto[1]

        def faltam() -> set[str]:
            return {s for s in usa - tem - set(permitidas) - DO_COMPILADOR
                    if not s.startswith(("__", "_GLOBAL"))}

        a_mais: list[str] = []
        outros = [n for n in fontes if n not in nomes][:MAX_A_MAIS]
        while outros and faltam():
            nome = outros.pop(0)
            visto = simbolos(nome)
            if visto and visto[0] & faltam() and not visto[0] & tem:
                a_mais.append(nome)
                tem |= visto[0]
                usa |= visto[1]
                #: One left behind may define what this one needs.
                outros = [n for n in fontes
                          if n not in nomes and n not in a_mais][:MAX_A_MAIS] \
                    if faltam() else []
        if not all(map(_do_sistema, faltam())) and any(pasta.glob("*/**/*.c")):
            return None
    ficheiros = {n: fontes[n] for n in (*nomes, *a_mais)} | cabecalhos
    proibidas = sorted(
        s for s in usa - tem - set(permitidas)
        if not s.startswith(("__", "_GLOBAL")) and _do_sistema(s)
        and (s not in DO_COMPILADOR or _onde(s, ficheiros)))
    return Entrega(ficheiros, a_mais, proibidas,
                   {v: f for v, f in globais.items() if f in ficheiros})


# ---------------------------------------------------------------------------
#  Running, and what each difference means
# ---------------------------------------------------------------------------


def _curto(valor: str) -> str:
    """What a call gave, in few letters."""
    return valor if len(valor) <= 44 else f"{valor[:20]}…{valor[-20:]}"


def _letras(valor: str) -> int:
    """How many characters a line has: the quotes are not, `\\n` is one."""
    return len(re.sub(r"\\(?:n|x..)", "x", valor)) - 2


def _sem_voltar(veio: str | None) -> tuple[str, str] | None:
    """The same as `_explica`, for a call that never came back by itself."""
    if veio is None:
        return (L("O programa acabou a meio desta chamada.",
                  "The program ended in the middle of this call.",
                  "Le programme s'est terminé pendant cet appel."),
                L("A função devolve sempre a quem a chamou: não pode chamar "
                  "`exit`.",
                  "The function always returns to its caller: it cannot call "
                  "`exit`.",
                  "La fonction rend toujours la main : elle ne peut pas "
                  "appeler `exit`."))
    if veio == "WAITED":
        return (L("A linha já tinha chegado inteira, e a tua função voltou a "
                  "chamar o `read`: ficou à espera de texto que não vem. Num "
                  "terminal, o programa parecia preso.",
                  "The whole line had already arrived, and your function "
                  "called `read` again: it waited for text that does not come. "
                  "In a terminal, the program would look stuck.",
                  "La ligne était déjà arrivée entière, et ta fonction a "
                  "rappelé `read` : elle attend un texte qui ne vient pas. "
                  "Dans un terminal, le programme semblerait bloqué."),
                L("Depois de cada `read`, procura o `\\n` no que já tens. Se "
                  "lá está, devolve a linha sem voltar a ler.",
                  "After each `read`, look for the `\\n` in what you have. If "
                  "it is there, return the line without reading again.",
                  "Après chaque `read`, cherche le `\\n` dans ce que tu as. "
                  "S'il y est, renvoie la ligne sans relire."))
    if veio.startswith("LOOPS "):
        n = veio.removeprefix("LOOPS ")
        return (L("Numa só chamada, o `read` correu mil vezes seguidas e deu "
                  f"sempre {n}: o teu ciclo não acaba.",
                  "In a single call, `read` ran a thousand times in a row and "
                  f"always gave {n}: your loop never ends.",
                  "En un seul appel, `read` a tourné mille fois de suite et a "
                  f"toujours donné {n} : ta boucle ne finit pas."),
                L("O ciclo tem de parar quando o `read` devolve 0 (fim do "
                  "ficheiro) ou -1 (erro).",
                  "The loop has to stop when `read` returns 0 (end of the "
                  "file) or -1 (an error).",
                  "La boucle doit s'arrêter quand `read` renvoie 0 (fin du "
                  "fichier) ou -1 (erreur)."))
    return None


def _explica(quis: str, veio: str | None,
             a_meio: bool = False) -> tuple[str, str]:
    """Why and what to do, from what one call should give and gave. `a_meio`:
    `read` failed with part of a line already read."""
    if (dito := _sem_voltar(veio)) is not None:
        return dito
    porque = L(f"Esperava {_curto(quis)}, veio {_curto(veio)}.",
               f"Expected {_curto(quis)}, got {_curto(veio)}.",
               f"{_curto(quis)} attendu, {_curto(veio)} obtenu.")
    if quis == "NULL" and a_meio:
        return (L("O `read` deu metade de uma linha e a seguir -1. "
                  f"Esperava NULL, veio {_curto(veio)}.",
                  "`read` gave half a line and then -1. "
                  f"Expected NULL, got {_curto(veio)}.",
                  "`read` a donné la moitié d'une ligne, puis -1. "
                  f"NULL attendu, {_curto(veio)} obtenu."),
                _do_erro())
    if quis == "NULL":
        return porque, (
            L("Quando não há nada para devolver, devolve `NULL`, e não uma "
              "string vazia.",
              "When there is nothing to return, return `NULL`, not an empty "
              "string.",
              "Quand il n'y a rien à renvoyer, renvoie `NULL`, pas une chaîne "
              "vide.") if veio == '""' else
            L("Já não havia nada para ler. Depois da última linha, liberta o "
              "que a `static` guarda e põe-na a `NULL`; e vê se o `read` "
              "devolveu 0 ou -1 antes de usares o que ele leu.",
              "There was nothing left to read. After the last line, free what "
              "the `static` keeps and set it to `NULL`; and check whether "
              "`read` returned 0 or -1 before using what it read.",
              "Il n'y avait plus rien à lire. Après la dernière ligne, libère "
              "ce que garde la `static` et mets-la à `NULL` ; et vérifie si "
              "`read` a renvoyé 0 ou -1 avant d'utiliser ce qu'il a lu."))
    if veio == "NULL":
        return porque, L(
            "Ainda havia texto por devolver. `NULL` é só para o fim do "
            "ficheiro e para os erros; a última linha pode não ter `\\n`.",
            "There was still text to return. `NULL` is only for the end of the "
            "file and for errors; the last line may have no `\\n`.",
            "Il restait du texte à renvoyer. `NULL` ne sert que pour la fin du "
            "fichier et les erreurs ; la dernière ligne peut ne pas avoir de "
            "`\\n`.")
    if veio == quis[:-3] + '"' and quis.endswith('\\n"'):
        return porque, L(
            "Falta o `\\n`: faz parte da linha que devolves.",
            "The `\\n` is missing: it is part of the line you return.",
            "Il manque le `\\n` : il fait partie de la ligne renvoyée.")
    if veio == quis[:-1] + '\\n"':
        return porque, L(
            "Esta linha não tem `\\n` no ficheiro: não lho juntes.",
            "This line has no `\\n` in the file: do not add one.",
            "Cette ligne n'a pas de `\\n` dans le fichier : n'en ajoute pas.")
    if veio.find("\\n") not in (-1, len(veio) - 3):
        return porque, L(
            "Vieram letras depois do `\\n`. Devolve só até ele, e guarda o "
            "resto na `static` para a chamada seguinte.",
            "There are letters after the `\\n`. Return only up to it, and keep "
            "the rest in the `static` for the next call.",
            "Il y a des lettres après le `\\n`. Renvoie seulement jusqu'à lui, "
            "et garde le reste dans la `static` pour l'appel suivant.")
    if _letras(quis) != _letras(veio):
        #: A letter with an accent is two of them.
        unidade = "bytes" if "\\x" in quis else L(
            "caracteres", "characters", "caractères")
        porque += " " + L(
            f"São {_letras(quis)} {unidade}, e devolveste {_letras(veio)}.",
            f"It has {_letras(quis)} {unidade}, and you returned "
            f"{_letras(veio)}.",
            f"Elle a {_letras(quis)} {unidade}, et tu en as renvoyé "
            f"{_letras(veio)}.")
    return porque, L(
        "Segue à mão o que fica na `static` entre esta chamada e a anterior: "
        "nada se perde, nada se repete, e não há tamanho máximo de linha.",
        "Follow by hand what stays in the `static` between this call and the "
        "one before: nothing is lost, nothing is repeated, and a line has no "
        "maximum size.",
        "Suis à la main ce qui reste dans la `static` entre cet appel et le "
        "précédent : rien ne se perd, rien ne se répète, et une ligne n'a pas "
        "de taille maximale.")


def _do_erro() -> str:
    """What to do when `read` fails with part of a line already read."""
    return L("Um erro não é o fim do ficheiro. Quando o `read` devolve -1, "
             "liberta o que já tinhas, põe a `static` a `NULL` e devolve "
             "`NULL`.",
             "An error is not the end of the file. When `read` returns -1, "
             "free what you had, set the `static` to `NULL` and return "
             "`NULL`.",
             "Une erreur n'est pas la fin du fichier. Quand `read` renvoie "
             "-1, libère ce que tu avais, mets la `static` à `NULL` et "
             "renvoie `NULL`.")


def _dos_acentos() -> str:
    """What to do when only the letters with accents go wrong."""
    return L("Sem acentos correu bem. Uma letra com acento são dois bytes, e "
             "num `char` são negativos: a string acaba em `s[i] == '\\0'`, e "
             "não quando `s[i] > 0` deixa de ser verdade.",
             "Without accents it went well. An accented letter is two bytes, "
             "and in a `char` they are negative: the string ends at "
             "`s[i] == '\\0'`, and not when `s[i] > 0` stops being true.",
             "Sans accents, tout va bien. Une lettre accentuée fait deux "
             "octets, négatifs dans un `char` : la chaîne finit à "
             "`s[i] == '\\0'`, et non quand `s[i] > 0` devient faux.")


def _do_bonus(quantos: int) -> str:
    """What to do when files read in turns get mixed up."""
    if quantos == 2:
        return L(
            "Cada ficheiro aberto precisa do seu resto: a `static` guarda "
            "um por descritor, e não um só para todos.",
            "Each open file needs its own rest: the `static` keeps one "
            "for each descriptor, and not a single one for all.",
            "Chaque fichier ouvert a besoin de son reste : la `static` en "
            "garde un par descripteur, et pas un seul pour tous.")
    return L(
        "Com dois ficheiros correu bem. Vê quantos descritores cabem na tua "
        "`static`: o número de um `fd` pode ir até 1023.",
        "With two files it went well. See how many descriptors fit in your "
        "`static`: the number of an `fd` can go up to 1023.",
        "Avec deux fichiers, tout va bien. Regarde combien de descripteurs "
        "tiennent dans ta `static` : un `fd` peut aller jusqu'à 1023.")


def _nao_cabe() -> str:
    """Why a program that is right with the other sizes did not even start."""
    return L("o programa não chegou a arrancar com 1 GB de memória: a tua "
             "`static` deve reservar BUFFER_SIZE bytes por cada descritor",
             "the program did not start with 1 GB of memory: your `static` "
             "probably takes BUFFER_SIZE bytes for each descriptor",
             "le programme n'a pas démarré avec 1 Go de mémoire : ta `static` "
             "prend sans doute BUFFER_SIZE octets par descripteur")


def _linha(chamada: str, varios_ficheiros: bool) -> str:
    """Which line a call was about, or which descriptor, for a title."""
    m = _CHAMADA.match(chamada)
    if m is None:
        return L("linha 1", "line 1", "ligne 1")
    sem_linhas = {
        "fd -1": "fd -1",
        "closed fd": L("fd fechado", "closed fd", "fd fermé"),
        "folder fd": L("fd de uma pasta", "fd of a folder",
                       "fd d'un dossier")}
    if m["de"] in sem_linhas:
        return sem_linhas[m["de"]]
    linha = L(f"linha {m['n']}", f"line {m['n']}", f"ligne {m['n']}")
    return f"{m['de']}, {linha}" if varios_ficheiros else linha


class _Corredor(cex.CRunner):
    """The tester of the C exercises, that says what a call should have given."""

    def __init__(self, exercise: cex.CExercise, memoria: bool) -> None:
        super().__init__(exercise)
        self.memoria = memoria
        self.viu_memoria = False
        self.rebentou = False
        self.a_correr: tuple[Path, Path] | None = None
        """The answer's program of the case being run, and where cases run."""
        self.por_ver: list[tuple[str, str, str]] = []
        """Cases that say nothing of the answer: what, why, and what to do."""

    def _check_memory(self, files, folders, report) -> None:
        if not self.memoria:
            return
        super()._check_memory(files, folders, report)
        self.viu_memoria = cex.leaks_work()
        if report.ok and self.exercise.cases[0].args[0] != "turn":
            #: Each program is still where it was compiled.
            self._le_a_mais(folders, report)
            self._ignora_o_tamanho(folders, report)
            if self.viu_memoria and runner.sanitizer_works():
                self._fica_com_memoria(files, folders, report)

    def _le_a_mais(self, folders, report: Report) -> None:
        """Two lines that arrive together: whether the second call returns the
        one it has, or reads first and waits. Only a warning."""
        caso = cex.CCase(args=("pipe", "2", "a\nb\n"), buffer_size=42,
                         timeout=PRAZO_DO_ZERO)
        r = self._execute(folders("usr", 42) / cex.PROGRAM, caso)
        if not r.stdout.endswith("pipe 2: WAITED\n"):
            return
        porque, corrige = _sem_voltar("WAITED")
        report.add(Finding(
            severity=Severity.WARN,
            title=L("Lê outra vez com uma linha já guardada",
                    "It reads again with a line already kept",
                    "Relit alors qu'une ligne est déjà gardée"),
            why=L("Chegaram duas linhas juntas, e a primeira chamada foi bem. "
                  "Na segunda: ",
                  "Two lines arrived together, and the first call went well. "
                  "In the second: ",
                  "Deux lignes sont arrivées ensemble, et le premier appel "
                  "s'est bien passé. Au deuxième : ") + porque,
            fix=L("Antes do primeiro `read` de cada chamada, procura o `\\n` "
                  "no que a `static` guarda.",
                  "Before the first `read` of each call, look for the `\\n` "
                  "in what the `static` keeps.",
                  "Avant le premier `read` de chaque appel, cherche le `\\n` "
                  "dans ce que garde la `static`.")))

    def _ignora_o_tamanho(self, folders, report: Report) -> None:
        """Whether the size of each `read` is the one whoever compiles chooses.
        The lines come out right all the same, so it only warns."""
        def ignora(tamanho: int) -> bool:
            caso = cex.CCase(args=("size", "a.txt"), buffer_size=tamanho,
                             files={"a.txt": "uma\n"}, timeout=PRAZO)
            programa = folders("usr", tamanho) / cex.PROGRAM
            r = self._execute(self._place(programa, caso, folders.case), caso)
            return r.stdout.endswith("\nNOT ASKED\n")

        #: Two sizes: a number written by hand may be one of them.
        if not any(map(ignora, COM_MEMORIA)):
            return
        report.add(Finding(
            severity=Severity.WARN,
            title=L("Nenhum `read` pede BUFFER_SIZE bytes",
                    "No `read` asks for BUFFER_SIZE bytes",
                    "Aucun `read` ne demande BUFFER_SIZE octets"),
            why=L("As linhas saem certas, mas o tamanho de cada leitura é "
                  "escolhido por quem compila, com `-D BUFFER_SIZE=n`.",
                  "The lines come out right, but the size of each read is "
                  "chosen by whoever compiles, with `-D BUFFER_SIZE=n`.",
                  "Les lignes sont justes, mais la taille de chaque lecture "
                  "est choisie à la compilation, avec `-D BUFFER_SIZE=n`."),
            fix=L("Chama `read(fd, buffer, BUFFER_SIZE)`, com um buffer que "
                  "tenha esse espaço.",
                  "Call `read(fd, buffer, BUFFER_SIZE)`, with a buffer that "
                  "has that room.",
                  "Appelle `read(fd, buffer, BUFFER_SIZE)`, avec un buffer "
                  "qui a cette place.")))

    def _fica_com_memoria(self, files, folders, report: Report) -> None:
        """What a `static` still holds after the `NULL`. It is not lost, so it
        only warns: the search is told not to look at the global variables."""
        caso = cex.CCase(args=("each", "3", "a.txt"), buffer_size=42,
                         files={"a.txt": "uma\nduas\n"}, timeout=PRAZO)
        binario = folders("asan-usr", 42) / cex.PROGRAM
        if not binario.exists():
            return
        r = self._sanitized(self._place(binario, caso, folders.case), caso, 1,
                            ":use_globals=0")
        #: The libraries keep memory of their own: only a block with a line of
        #: the answer counts.
        dele = next((b for b in r.stderr.split("\n\n") if " leak of " in b
                     and any(f"/{nome}:" in b for nome in files)), None)
        if dele is None:
            return
        report.add(Finding(
            severity=Severity.WARN,
            title=L("Fica memória guardada depois do `NULL`",
                    "Memory is still kept after the `NULL`",
                    "De la mémoire reste gardée après le `NULL`"),
            why=L("O ficheiro acabou, e uma variável tua ainda aponta para "
                  "memória do `malloc`. O valgrind chama-lhe «still "
                  "reachable».",
                  "The file ended, and a variable of yours still points to "
                  "memory from `malloc`. Valgrind calls it «still "
                  "reachable».",
                  "Le fichier est fini, et une de tes variables pointe encore "
                  "vers de la mémoire de `malloc`. Valgrind l'appelle « still "
                  "reachable »."),
            fix=L("Antes de devolver `NULL`, liberta o que a `static` guarda, "
                  "mesmo que seja uma string vazia, e põe-na a `NULL`.",
                  "Before returning `NULL`, free what the `static` keeps, even "
                  "an empty string, and set it to `NULL`.",
                  "Avant de renvoyer `NULL`, libère ce que garde la `static`, "
                  "même une chaîne vide, et mets-la à `NULL`."),
            evidence=dele[:1200]))

    def _check_case(self, case, label, ref, usr, folders,
                    report) -> Finding | None:
        self.a_correr = usr, folders.case
        return super()._check_case(case, label, ref, usr, folders, report)

    def _e_lento(self, case: cex.CCase) -> bool:
        """Whether the same case ends with a line four times shorter: then the
        loop moves on, and what it does with each letter costs too much."""
        texto = case.files.get("a.txt", "")
        letras = texto.find("\n")
        if letras < 1_000 or self.a_correr is None:
            return False
        curto = replace(case, timeout=PRAZO / 2,
                        files={"a.txt": texto[letras - letras // 4:]})
        usr, pasta = self.a_correr
        return self._execute(self._place(usr, curto, pasta), curto).ok

    @staticmethod
    def _args(case: cex.CCase) -> str:
        #: The arguments are those of our `main`, and say nothing to anybody.
        return cex.CRunner._args(case).partition("; ")[2]

    def _nao_arrancou(self, label: str) -> Finding:
        self.por_ver.append((label, _nao_cabe(), ""))
        return Finding(Severity.HINT, label)

    def _stopped(self, case, label, expected, got) -> Finding | None:
        achado = super()._stopped(case, label, expected, got)
        if achado is None:
            return None
        if not got.stdout and not got.timed_out:
            return self._nao_arrancou(label)
        ultima = (got.stdout.splitlines() or [""])[-1]
        onde = _linha(ultima, len(case.files) > 1)
        if got.timed_out:
            lento = self._e_lento(case)
            self.por_ver.append((
                f"{label}, {onde}",
                L(f"não terminou em {PRAZO:.0f} s, e não vi como acabava",
                  f"it did not finish in {PRAZO:.0f} s, and I did not see how "
                  "it ended",
                  f"pas terminé en {PRAZO:.0f} s, et je n'ai pas vu la fin"),
                L("com uma linha quatro vezes mais curta acabou: o teu ciclo "
                  "avança, mas é lento. Juntar letra a letra copia a linha "
                  "toda por cada letra; junta de uma vez o que cada `read` "
                  "deu",
                  "with a line four times shorter it ended: your loop moves "
                  "on, but it is slow. Joining letter by letter copies the "
                  "whole line for each letter; join at once what each `read` "
                  "gave",
                  "avec une ligne quatre fois plus courte, il a fini : ta "
                  "boucle avance, mais lentement. Joindre lettre par lettre "
                  "recopie toute la ligne à chaque lettre ; joins d'un coup "
                  "ce que chaque `read` a donné") if lento else
                L("corre outra vez; se se repetir, vê o que faz o teu ciclo "
                  "quando o `read` devolve 0 ou -1",
                  "run it again; if it repeats, see what your loop does when "
                  "`read` returns 0 or -1",
                  "relance ; si cela se répète, regarde ce que fait ta boucle "
                  "quand `read` renvoie 0 ou -1")))
            return replace(achado, severity=Severity.HINT)
        self.rebentou = True
        if case.files.get("a.txt") == COM_ACENTOS:
            return replace(achado, title=f"{achado.title}, {onde}",
                           fix=_dos_acentos())
        if case.args[0] == "broken" and not ultima.startswith("broken 1:"):
            return replace(achado, title=f"{achado.title}, {onde}",
                           fix=_do_erro())
        if got.stdout.endswith("\n"):
            #: The call came back: what stopped it was our `free`.
            return replace(
                achado, title=f"{achado.title}, {onde}",
                why=L("Rebentou no `free` da linha que devolveste. ",
                      "It crashed in the `free` of the line you returned. ",
                      "Il a planté au `free` de la ligne renvoyée. ")
                + achado.why,
                fix=L("Quem chama liberta a linha: cada uma tem de vir do seu "
                      "`malloc`, e o ponteiro devolvido é o início dele. Se é "
                      "assim, escreveste fora de um bloco: conta o `+ 1` do "
                      "`\\0`.",
                      "The caller frees the line: each one has to come from "
                      "its own `malloc`, and the pointer you return is its "
                      "start. If so, you wrote outside a block: count the "
                      "`+ 1` of the `\\0`.",
                      "L'appelant libère la ligne : chacune vient de son "
                      "propre `malloc`, et le pointeur renvoyé en est le "
                      "début. Si c'est le cas, tu as écrit hors d'un bloc : "
                      "compte le `+ 1` du `\\0`."))
        return replace(achado, title=f"{achado.title}, {onde}")

    def _compare(self, case, label, expected, got) -> Finding | None:
        achado = super()._compare(case, label, expected, got)
        if achado is None:
            return None
        queria, deu = (r.stdout.split("\n") for r in (expected, got))
        i = next((i for i, (a, b) in enumerate(zip(queria, deu)) if a != b),
                 None)
        if i is None:
            return achado
        quis, veio = _CHAMADA.match(queria[i]), _CHAMADA.match(deu[i])
        if quis is None:
            return achado
        porque, corrige = _explica(
            quis["valor"], veio["valor"] if veio and veio["valor"] else None,
            a_meio=case.args[0] == "broken")
        onde = _linha(queria[i], len(case.files) > 1)
        if case.args[0] == "turn":
            corrige = _do_bonus(len(case.files))
        elif "\\x" in quis["valor"]:
            corrige = _dos_acentos()
        return replace(achado, why=porque, fix=corrige,
                       title=f"{label}: {onde}")


@dataclass
class _Verificador:
    pasta: Path
    report: Report
    contrato: project.Subject
    ditos: set[str] = field(default_factory=set)
    ligou: bool = False
    """Whether some program of this delivery got to run."""

    def _ve(self, entrega: Entrega, casos: list[cex.CCase],
            memoria: bool) -> tuple[_Corredor, Report]:
        """Runs one group of cases. Those that pass and those that say nothing
        go into the report; what failed is for whoever asked."""
        primeiro, *outros = entrega.ficheiros
        exercicio = cex.CExercise(
            id=self.contrato.id, title=self.contrato.name, level=0,
            statement="", solution=REFERENCIA.read_text(), filename=primeiro,
            asked=tuple(cex.CAsked(nome, "") for nome in outros),
            given={MAIN.name: MAIN.read_text()}, cases=tuple(casos),
            leaks_fail=True)
        corredor = _Corredor(exercicio, memoria)
        visto = corredor.check(varios.limpa(entrega.ficheiros))
        for caso in casos[:visto.passed_cases]:
            self.report.case(caso.name, True)
        if visto.student_failures and not visto.total_cases \
                and self.ligou:
            #: The same files compiled and ran with other sizes: with over 2 GB
            #: of `static` it is the linker that refuses.
            corredor.por_ver.append((
                _com_tamanho(self.contrato.name, casos[0].buffer_size),
                _nao_cabe(), ""))
        self.ligou = self.ligou or bool(visto.total_cases)
        for o_que, porque, corrige in corredor.por_ver:
            self.report.leave_out("program", o_que, porque, corrige)
        return corredor, visto

    def corre(self, entrega: Entrega, casos: list[cex.CCase],
              memoria: bool = False) -> bool | None:
        """One group of cases: whether it is right, `None` if it was not seen."""
        corredor, visto = self._ve(entrega, casos, memoria)
        if corredor.por_ver:
            return None
        if visto.total_cases > visto.passed_cases and visto.findings:
            falhou = visto.findings[-1]
            self.report.case(casos[visto.passed_cases].name, False,
                             falhou.title, falhou)
        for achado in visto.findings:
            if achado.title not in self.ditos:
                self.ditos.add(achado.title)
                self.report.add(self._com_a_linha(achado, entrega))
        if corredor.viu_memoria:
            self.report.saw("memory")
        if visto.student_failures:
            return False
        return None if visto.not_student_fault else True

    def bonus(self, entrega: Entrega) -> None:
        """The bonus part. What goes wrong here only warns: whoever has the
        mandatory part right does not lose it."""
        self.ligou = False
        self.proibidas(entrega, bonus=True)
        casos = _casos_do_bonus(COM_MEMORIA)
        corredor, visto = self._ve(entrega, casos, memoria=True)
        if corredor.por_ver:
            return
        for achado in visto.findings:
            if not achado.severity.is_failure:
                self.report.add(achado)
            elif achado.fault.blames_student:
                #: With every case right, what is left is a memory error.
                self._avisa_do_bonus(
                    self._com_a_linha(achado, entrega),
                    grave=corredor.rebentou
                    or visto.passed_cases == len(casos))
            else:
                self.report.leave_out(
                    "program", L("o bónus", "the bonus", "le bonus"),
                    achado.title, achado.fix)
        if visto.student_failures:
            self.report.leave_out("program", L(
                "o resto do bónus", "the rest of the bonus",
                "le reste du bonus"), L(
                "parei no primeiro erro", "I stopped at the first error",
                "je me suis arrêté à la première erreur"))

    def _avisa_do_bonus(self, falha: Finding, grave: bool) -> None:
        """A failure of the bonus, as a warning. `grave`: what an evaluation
        may punish in the whole project."""
        titulo = L("O bónus pode custar o projeto todo: ",
                   "The bonus may cost the whole project: ",
                   "Le bonus peut coûter tout le projet : ") if grave else L(
                   "O bónus não contaria: ", "The bonus would not count: ",
                   "Le bonus ne compterait pas : ")
        porque = L("Uma função proibida, um programa que rebenta ou uma fuga "
                   "podem custar o projeto todo, e não só o bónus. ",
                   "A forbidden function, a crash or a leak may cost the whole "
                   "project, and not only the bonus. ",
                   "Une fonction interdite, un plantage ou une fuite peuvent "
                   "coûter tout le projet, et pas seulement le bonus. "
                   ) if grave else ""
        self.report.add(replace(
            falha, severity=Severity.WARN, why=porque + falha.why,
            title=titulo + falha.title.removeprefix(
                L("bónus: ", "bonus: ", "bonus : "))))

    @staticmethod
    def _com_a_linha(achado: Finding, entrega: Entrega) -> Finding:
        """A memory error with the line of the student's code, if it has one."""
        for m in re.finditer(r"([\w.+-]+\.[ch]):(\d+)", achado.evidence):
            if m[1] in entrega.ficheiros:
                return replace(achado, file=m[1], line=int(m[2]))
        return achado

    def proibidas(self, entrega: Entrega, bonus: bool = False) -> None:
        """The forbidden functions, the files nobody asks for and the global
        variables."""
        self.report.saw("forbidden")
        if entrega.proibidas:
            onde = _onde(entrega.proibidas[0], entrega.ficheiros)
            ficheiro, linha = onde or (None, None)
            achado = replace(
                project.funcoes_a_mais(self.contrato, entrega.proibidas,
                                       set(self.contrato.allowed or ()),
                                       "*.o"),
                file=ficheiro, line=linha)
            if bonus:
                self._avisa_do_bonus(achado, grave=True)
            else:
                self.report.add(achado)
        if entrega.globais:
            nomes = ", ".join(sorted(entrega.globais))
            self.report.add(Finding(
                severity=Severity.WARN,
                title=L(f"Variável global: {nomes}",
                        f"Global variable: {nomes}",
                        f"Variable globale : {nomes}"),
                why=L("Qualquer ficheiro do programa lhe pode mexer. Confirma "
                      "no teu subject se aceita variáveis globais.",
                      "Any file of the program can change it. Check in your "
                      "subject whether global variables are accepted.",
                      "N'importe quel fichier du programme peut la modifier. "
                      "Vérifie dans ton sujet si les variables globales sont "
                      "acceptées."),
                fix=L("Declara-a `static` dentro da função que a usa.",
                      "Declare it `static` inside the function that uses it.",
                      "Déclare-la `static` dans la fonction qui l'utilise."),
                file=entrega.globais[min(entrega.globais)]))
        if entrega.a_mais:
            nomes = ", ".join(entrega.a_mais)
            self.report.add(Finding(
                severity=Severity.WARN,
                title=L(f"Precisas de um ficheiro que ninguém pede: {nomes}",
                        f"You need a file nobody asks for: {nomes}",
                        f"Il te faut un fichier non demandé : {nomes}"),
                why=L("Juntei-o para correr os casos. Quem compila só os "
                      "ficheiros do subject não o tem, e a ligação falha.",
                      "I added it to run the cases. Whoever compiles only the "
                      "subject's files does not have it, and linking fails.",
                      "Je l'ai ajouté pour lancer les cas. Qui ne compile que "
                      "les fichiers du sujet ne l'a pas, et l'édition de liens "
                      "échoue."),
                fix=L("Passa essas funções para um dos ficheiros pedidos.",
                      "Move those functions to one of the files asked for.",
                      "Mets ces fonctions dans un des fichiers demandés."),
                subject_ref=self.contrato.version))

    def _programa(self, entrega: Entrega, raiz: Path,
                  *flags: str) -> runner.Compilation:
        raiz.mkdir()
        for nome, texto in {**entrega.ficheiros,
                            MAIN.name: MAIN.read_text()}.items():
            (raiz / nome).write_text(texto)
        feito = runner.compile_c(
            [raiz / n for n in (*entrega.ficheiros, MAIN.name)
             if n.endswith(".c")],
            raiz / "prog", cwd=raiz, include_dirs=[raiz], jaula=raiz,
            extra_flags=list(flags))
        return replace(feito, log=feito.log.replace(f"{raiz}/", ""))

    def compila_sem_tamanho(self, entrega: Entrega) -> bool:
        with tempfile.TemporaryDirectory(prefix="ft42-gnl-") as tmp:
            feito = self._programa(entrega, Path(tmp) / "x")
        if feito.ok or not feito.log:
            return feito.ok
        self.report.add(Finding(
            severity=Severity.WARN,
            title=L("Não compila sem `-D BUFFER_SIZE`",
                    "It does not compile without `-D BUFFER_SIZE`",
                    "Ne compile pas sans `-D BUFFER_SIZE`"),
            why=L("Com `-D BUFFER_SIZE=42` compila. Confirma no teu subject se "
                  "tem de compilar das duas formas.",
                  "With `-D BUFFER_SIZE=42` it compiles. Check in your subject "
                  "whether both ways have to compile.",
                  "Avec `-D BUFFER_SIZE=42`, il compile. Vérifie dans ton "
                  "sujet s'il doit compiler des deux façons."),
            fix=L("Dá um valor por omissão no `.h`, entre `#ifndef "
                  "BUFFER_SIZE` e `#endif`.",
                  "Give it a default value in the `.h`, between `#ifndef "
                  "BUFFER_SIZE` and `#endif`.",
                  "Donne une valeur par défaut dans le `.h`, entre `#ifndef "
                  "BUFFER_SIZE` et `#endif`."),
            evidence=feito.log[:600]))
        return False

    def tamanho_zero(self, entrega: Entrega) -> None:
        """`BUFFER_SIZE=0` reads nothing: `NULL` is expected. Only a warning."""
        with tempfile.TemporaryDirectory(prefix="ft42-gnl-") as tmp:
            raiz = Path(tmp) / "x"
            feito = self._programa(entrega, raiz, "-DBUFFER_SIZE=0")
            if feito.ok:
                (raiz / "a.txt").write_text("uma\n")
                r = runner.run([feito.binary, "each", "1", "a.txt"], cwd=raiz,
                               jaula=raiz, timeout=PRAZO_DO_ZERO)
                m = _CHAMADA.match(r.stdout.rstrip("\n"))
                if r.ok and m and m["valor"] == "NULL":
                    return
                porque = r.diagnosis or _explica(
                    "NULL", m["valor"] if m else None)[0]
            elif not feito.log:
                return
            else:
                porque = L("Não compila com esse valor.",
                           "It does not compile with that value.",
                           "Il ne compile pas avec cette valeur.")
        self.report.add(Finding(
            severity=Severity.WARN,
            title=L("Não corre bem com `BUFFER_SIZE=0`",
                    "It does not go well with `BUFFER_SIZE=0`",
                    "Cela se passe mal avec `BUFFER_SIZE=0`"),
            why=L("É só um aviso, não conta como falha. ",
                  "Only a warning, it does not count as a failure. ",
                  "Un simple avertissement, pas un échec. ") + porque,
            fix=L("Começa por `if (fd < 0 || BUFFER_SIZE <= 0)` e devolve "
                  "`NULL`.",
                  "Start with `if (fd < 0 || BUFFER_SIZE <= 0)` and return "
                  "`NULL`.",
                  "Commence par `if (fd < 0 || BUFFER_SIZE <= 0)` et renvoie "
                  "`NULL`."),
            evidence=feito.log[:600]))

    def obrigatoria(self, entrega: Entrega) -> bool | None:
        tamanhos = [int(d.partition("=")[2]) for d in self.contrato.defines]
        certo = self.corre(entrega, _casos(COM_MEMORIA, True), memoria=True)
        if certo:
            self.tamanho_zero(entrega)
            resto = [n for n in tamanhos
                     if n not in COM_MEMORIA and n < ENORME]
            if self.compila_sem_tamanho(entrega):
                resto.insert(0, 0)
            certo = self.corre(entrega, _casos(tuple(resto), False))
        if certo:
            #: One that does not even start with the biggest was seen in all
            #: the others.
            enormes = tuple(n for n in tamanhos if n >= ENORME)
            certo = self.corre(entrega, _casos(enormes, False)) is not False
        return certo


def verificar(pasta: Path, report: Report) -> bool | None:
    """Runs the delivery in `pasta`. `None`: what matters was not seen."""
    contrato = project.load_subject(AQUI / "subject.toml")
    falta = verifica.falta(("cc", "nm"),
                           com_cena=not jail.available().is_real)
    if falta is not None:
        report.leave_out("program", project.phase_help("program"),
                         falta.title, falta.fix)
        return None

    fontes = list(contrato.sources)
    entrega = _le_entrega(pasta, fontes, contrato.allowed or ())
    if entrega is None:
        report.leave_out("program", project.phase_help("program"), L(
            "não consigo juntar os teus ficheiros: só leio os que estão na "
            "raiz, com menos de 1 MB",
            "I cannot put your files together: I only read those at the root, "
            "under 1 MB",
            "je ne peux pas réunir tes fichiers : je ne lis que ceux de la "
            "racine, de moins de 1 Mo"))
        return None
    verificador = _Verificador(pasta, report, contrato)
    verificador.proibidas(entrega)
    certo = verificador.obrigatoria(entrega)
    if certo is False:
        report.leave_out("program", L(
            "os casos a seguir a este, e os outros BUFFER_SIZE",
            "the cases after this one, and the other BUFFER_SIZE",
            "les cas suivants, et les autres BUFFER_SIZE"), L(
            "parei no primeiro erro", "I stopped at the first error",
            "je me suis arrêté à la première erreur"))
    else:
        report.leave_out("program", L(
            "o que acontece quando o `malloc` falha",
            "what happens when `malloc` fails",
            "ce qui arrive quand `malloc` échoue"), L(
            "não o provoco", "I do not make it fail",
            "je ne le provoque pas"))

    bonus = [f for f in contrato.bonus_sources if (pasta / f).is_file()]
    if contrato.bonus_sources[0] not in bonus:
        return certo
    do_bonus = _le_entrega(pasta, bonus, contrato.allowed or ()) \
        if certo else None
    if do_bonus is None:
        report.leave_out("program", L("o bónus", "the bonus", "le bonus"), L(
            "não consigo juntar os ficheiros dele",
            "I cannot put its files together",
            "je ne peux pas réunir ses fichiers") if certo else L(
            "só o vejo com a parte obrigatória certa",
            "I only look at it when the mandatory part is right",
            "je ne le regarde que si la partie obligatoire est juste"))
        return certo
    verificador.bonus(do_bonus)
    return certo
