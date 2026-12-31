"""Why an answer with several files, or with a second `main.c`, does not
compile or link, in words.

The compiler says it with twenty errors in files the student did not write: a
header without a guard shows up as a `struct` defined twice, and a function that
is missing as a line of the linker. What is recognised here gets its own name;
the rest shows the compiler's first error, as always.
"""

from __future__ import annotations

import re

from .corretor import mal_configurado
from .idioma import L
from .verdict import Fault, Finding, Severity

_LINHA = re.compile(r"^(?:.*/)?([^/:\s]+):(\d+:\d+): "
                    r"(?:fatal )?(error|note|warning): (.*)$")
_POR_LIGAR = re.compile(
    r"undefined reference to [`'\"](\w+)|\"_(\w+)\", referenced from")
_REPETIDO = re.compile(
    r"multiple definition of [`'\"](\w+)|duplicate symbol '_?(\w+)'")
#: The note of an error that says the same thing had been said before.
_JA_DITO = re.compile(r"\b(?:previous(?:ly)?|originally|first) "
                      r"(?:\w+ )?(?:defin|declar)", re.IGNORECASE)
_POR_ABRIR = re.compile(r"error: (?:'([^'\n]+)' file not found"
                        r"|([^:\n]+): No such file)")


def outro_main() -> str:
    """What a failure of a hidden case has to say: the error may be in a file
    the student does not have, and looking in their `main.c` is no use."""
    return L(
        "Este caso corre com outro `main.c`, que não vês: chama a mesma função "
        "com outros valores.",
        "This case runs with another `main.c`, that you do not see: it calls "
        "the same function with other values.",
        "Ce cas utilise un autre `main.c`, que tu ne vois pas : il appelle la "
        "même fonction avec d'autres valeurs.")


def com_outro_main(porque: str) -> str:
    """`porque`, the reason of a failure, with that after it."""
    porque = porque.rstrip()
    ponto = "" if porque.endswith((".", "!", "?")) else "."
    return f"{porque}{ponto} {outro_main()}"


def nao_terminou() -> Finding:
    """The compiler was stopped: nobody saw an error."""
    return Finding(
        severity=Severity.BLOCKER,
        title=L("A compilação não terminou", "The compilation did not finish",
                "La compilation n'a pas terminé"),
        fault=Fault.ENVIRONMENT,
        why=L("O compilador passou o tempo máximo. O teu código não foi "
              "avaliado.",
              "The compiler went over the time limit. Your code was not "
              "evaluated.",
              "Le compilateur a dépassé le temps maximal. Ton code n'a pas "
              "été évalué."),
        fix=L("Não conta contra ti. Corrige outra vez.",
              "It does not count against you. Grade again.",
              "Cela ne compte pas contre toi. Corrige à nouveau."))


def memoria_por_ver() -> tuple[str, str]:
    """What an answer whose memory nobody saw has to say, and how to see it."""
    return (L("fugas e acessos inválidos", "leaks and invalid accesses",
              "fuites et accès invalides"),
            L("corre-o com `valgrind --leak-check=full`",
              "run it with `valgrind --leak-check=full`",
              "lance-le avec `valgrind --leak-check=full`"))


def sem_sanitizer() -> str:
    return L("o sanitizer não corre nesta máquina",
             "the sanitizer does not run on this machine",
             "le sanitizer ne tourne pas sur cette machine")


def falta_um_pedido(faltam: list[str], pedidos: tuple[str, ...]) -> Finding:
    nomes = _nomes(faltam)
    return Finding(
        severity=Severity.BLOCKER,
        title=L(f"Falta um ficheiro pedido: {nomes}",
                f"A file the statement asks for is missing: {nomes}",
                f"Il manque un fichier demandé : {nomes}")
        if len(faltam) == 1 else
        L(f"Faltam ficheiros pedidos: {nomes}",
          f"Files the statement asks for are missing: {nomes}",
          f"Il manque des fichiers demandés : {nomes}"),
        why=L(f"O enunciado pede {_nomes(pedidos)}.",
              f"The statement asks for {_nomes(pedidos)}.",
              f"L'énoncé demande {_nomes(pedidos)}."),
        fix=L("Cria-o na pasta do exercício, com esse nome exato.",
              "Create it in the exercise's folder, with that exact name.",
              "Crée-le dans le dossier de l'exercice, avec ce nom exact."))


def por_ligar(log: str) -> str:
    """The names nobody defined, as they are shown."""
    return _nomes(sorted({a or b for a, b in _POR_LIGAR.findall(log)}))


def nao_liga(log: str) -> Finding:
    """The answer compiled and does not link with the hidden `main.c`."""
    names = por_ligar(log)
    if names:
        return Finding(
            severity=Severity.BLOCKER,
            title=L(f"Falta uma função pedida: {names}",
                    f"A function the statement asks for is missing: {names}",
                    f"Il manque une fonction demandée : {names}"),
            why=L("O teu código compila, mas não a tem visível. Este caso "
                  "corre com outro `main.c`, que não vês, e que a chama.",
                  "Your code compiles, but does not have it visible. This "
                  "case runs with another `main.c`, that you do not see, and "
                  "that calls it.",
                  "Ton code compile, mais ne l'a pas de visible. Ce cas "
                  "utilise un autre `main.c`, que tu ne vois pas, et qui "
                  "l'appelle."),
            fix=L("Confirma o nome no enunciado, e que não a escreveste "
                  "`static`.",
                  "Check the name in the statement, and that you did not make "
                  "it `static`.",
                  "Vérifie le nom dans l'énoncé, et que tu ne l'as pas mise "
                  "en `static`."),
        )
    if (m := _REPETIDO.search(log)):
        #: Nothing the student could have known: it is not a failure.
        nome = m[1] or m[2]
        return Finding(
            severity=Severity.BLOCKER,
            title=L(f"Não avaliado: o nome `{nome}` também existe no outro "
                    "`main.c`",
                    f"Not evaluated: the name `{nome}` is also in the other "
                    "`main.c`",
                    f"Non évalué : le nom `{nome}` existe aussi dans l'autre "
                    "`main.c`"),
            fault=Fault.EXERCISE,
            why=L("O exercício também corre com outro `main.c`, que não vês, "
                  "e os dois não podem ter o mesmo nome visível. Não conta "
                  "contra ti.",
                  "The exercise also runs with another `main.c`, that you do "
                  "not see, and the two cannot have the same visible name. It "
                  "does not count against you.",
                  "L'exercice utilise aussi un autre `main.c`, que tu ne vois "
                  "pas, et les deux ne peuvent pas avoir le même nom visible. "
                  "Cela ne compte pas contre toi."),
            fix=L(f"Muda o nome `{nome}` no teu código, ou põe-lhe `static` "
                  "antes.",
                  f"Change the name `{nome}` in your code, or put `static` "
                  "before it.",
                  f"Change le nom `{nome}` dans ton code, ou mets `static` "
                  "devant."))
    return mal_configurado(
        L("Segundo `main.c`", "Second `main.c`", "Second `main.c`"),
        ValueError(log[:600] or L("a ligação não acabou",
                                  "the link did not finish",
                                  "l'édition de liens n'a pas fini")),
        L("Não conta contra ti: o teu código compila com o `main.c` dado.",
          "It does not count against you: your code compiles with the given "
          "`main.c`.",
          "Cela ne compte pas contre toi : ton code compile avec le `main.c` "
          "donné."))


def nao_compila(log: str, flags: str, pedidos: tuple[str, ...] = (),
                main_dado: bool = False, inline: bool = False) -> Finding:
    """The answer does not compile. `pedidos` when there are several files,
    `main_dado` when the exercise brings a `main.c`, `inline` when the answer
    has that word."""
    if not log:
        return nao_terminou()
    if main_dado and any("main" in m.groups()
                         for m in _REPETIDO.finditer(log)):
        return _main_a_mais(log)
    if len(pedidos) > 1 and (
            visto := _entre_ficheiros(log, pedidos, inline)):
        return visto
    return Finding(
        severity=Severity.BLOCKER,
        title=L("O teu código não compila",
                "Your code does not compile",
                "Ton code ne compile pas"),
        why=L(f"Com as flags do exame: {flags}",
              f"With the exam flags: {flags}",
              f"Avec les options de l'examen : {flags}")
        + _no_main(log, pedidos),
        fix=L("Lê o primeiro erro do compilador; os outros costumam ser "
              "consequência dele.",
              "Read the compiler's first error; the others usually follow "
              "from it.",
              "Lis la première erreur du compilateur ; les autres en "
              "découlent souvent."),
        evidence=log[:1500],
    )


def _main_a_mais(log: str) -> Finding:
    """The `main` they tried it with stayed in the answer."""
    return Finding(
        severity=Severity.BLOCKER,
        title=L("O teu código tem um `main`, e o exercício já traz outro",
                "Your code has a `main`, and the exercise already brings one",
                "Ton code a un `main`, et l'exercice en apporte déjà un"),
        why=L("O corretor junta o teu código ao `main.c` dado, e um programa "
              "só pode ter um `main`.",
              "The grader puts your code together with the given `main.c`, and "
              "a program can only have one `main`.",
              "Le correcteur réunit ton code et le `main.c` donné, et un "
              "programme ne peut avoir qu'un seul `main`."),
        fix=L("Tira o teu `main` antes de corrigir. Para experimentar, guarda-o "
              "noutro ficheiro.",
              "Take your `main` out before grading. To try things, keep it in "
              "another file.",
              "Enlève ton `main` avant de corriger. Pour tes essais, garde-le "
              "dans un autre fichier."),
        evidence=log[:600])


def _no_main(log: str, pedidos: tuple[str, ...]) -> str:
    """An error in the exercise's `main.c`, when the header is the student's."""
    cabecalhos = [n for n in pedidos if n.endswith(".h")]
    primeiro = next((m for m in map(_LINHA.match, log.splitlines())
                     if m and m[3] == "error"), None)
    if not cabecalhos or not primeiro or primeiro[1] != "main.c":
        return ""
    nomes = _nomes(cabecalhos)
    return ". " + L(
        f"O erro aparece no `main.c` do exercício, que inclui {nomes}: o que "
        "ele usa tem de estar declarado aí.",
        f"The error shows up in the exercise's `main.c`, which includes "
        f"{nomes}: what it uses has to be declared there.",
        f"L'erreur apparaît dans le `main.c` de l'exercice, qui inclut "
        f"{nomes} : ce qu'il utilise doit y être déclaré.")


def _inline() -> str:
    """The one name that is written and that the linker does not find."""
    return " " + L(
        "Se já lá está como `inline`, escreve `static inline`: só com "
        "`inline`, o programa não a encontra.",
        "If it is already there as `inline`, write `static inline`: with "
        "`inline` alone, the program does not find it.",
        "Si elle y est déjà en `inline`, écris `static inline` : avec "
        "`inline` seul, le programme ne la trouve pas.")


def _entre_ficheiros(log: str, pedidos: tuple[str, ...],
                     inline: bool) -> Finding | None:
    """What goes wrong between files, and never inside one."""
    if (sem_guarda := _sem_guarda(log, pedidos)):
        return sem_guarda
    so_estes = L(f"Só se usam os ficheiros pedidos: {_nomes(pedidos)}.",
                 f"Only the files asked for are used: {_nomes(pedidos)}.",
                 "Seuls les fichiers demandés sont utilisés : "
                 f"{_nomes(pedidos)}.")
    if (m := _POR_ABRIR.search(log)):
        nome = (m[1] or m[2]).strip()
        return Finding(
            severity=Severity.BLOCKER,
            title=L(f"O teu código inclui um ficheiro que não há: `{nome}`",
                    f"Your code includes a file that is not there: `{nome}`",
                    f"Ton code inclut un fichier absent : `{nome}`"),
            why=so_estes,
            fix=L("Confirma o nome no `#include`. O que puseste noutro "
                  "ficheiro tem de ir para um dos pedidos.",
                  "Check the name in the `#include`. What you put in another "
                  "file has to go in one of those asked for.",
                  "Vérifie le nom dans le `#include`. Ce que tu as mis dans un "
                  "autre fichier doit aller dans un de ceux demandés."),
            evidence=log[:600])
    if any(m and m[3] == "error" for m in map(_LINHA.match, log.splitlines())):
        return None
    if (nomes := por_ligar(log)):
        return Finding(
            severity=Severity.BLOCKER,
            title=L(f"Nenhum dos teus ficheiros tem {nomes}",
                    f"None of your files has {nomes}",
                    f"Aucun de tes fichiers n'a {nomes}"),
            why=L("Cada ficheiro compila, mas falta uma função que o programa "
                  "chama, ou está `static`. ",
                  "Each file compiles, but a function the program calls is "
                  "missing, or is `static`. ",
                  "Chaque fichier compile, mais une fonction appelée par le "
                  "programme manque, ou est `static`. ") + so_estes,
            fix=L("Escreve-a num deles, com o nome do enunciado e sem "
                  "`static`.",
                  "Write it in one of them, with the statement's name and "
                  "without `static`.",
                  "Écris-la dans l'un d'eux, avec le nom de l'énoncé et sans "
                  "`static`.")
            + (_inline() if inline else ""),
            evidence=log[:600])
    if (m := _REPETIDO.search(log)):
        nome = m[1] or m[2]
        return Finding(
            severity=Severity.BLOCKER,
            title=L(f"`{nome}` está definida em mais de um ficheiro",
                    f"`{nome}` is defined in more than one file",
                    f"`{nome}` est définie dans plusieurs fichiers"),
            why=L("Cada ficheiro compila sozinho, mas o programa só pode ter "
                  "uma com esse nome.",
                  "Each file compiles by itself, but the program can only have "
                  "one with that name.",
                  "Chaque fichier compile seul, mais le programme ne peut en "
                  "avoir qu'une de ce nom."),
            fix=L("Deixa-a num só `.c`. No `.h` fica só a declaração, com "
                  "`;` e sem corpo nem valor.",
                  "Leave it in a single `.c`. The `.h` only has the "
                  "declaration, with `;` and no body or value.",
                  "Laisse-la dans un seul `.c`. Le `.h` n'a que la "
                  "déclaration, avec `;`, sans corps ni valeur."),
            evidence=log[:600])
    return None


def _sem_guarda(log: str, pedidos: tuple[str, ...]) -> Finding | None:
    """A header the compiler read twice in the same file.

    It is an error in the header whose note says that it was already declared,
    at the very same place, column included: that place against itself. In
    `poe(t_no *a, int a)` the columns differ; and other errors have a note at
    their own place, such as the `#include` that is missing, that says
    something else.
    """
    erro = None
    for linha in log.splitlines():
        m = _LINHA.match(linha)
        if not m:
            continue
        if m[3] == "error":
            erro = m if m[1].endswith(".h") and m[1] in pedidos else None
        #: clang sees by itself a guard with two different names.
        if erro and ("-Wheader-guard" in erro[4] or m[3] == "note" and (
                (m[1], m[2]) == (erro[1], erro[2]) and _JA_DITO.search(m[4])
                or "unguarded header" in m[4])):
            nome, linha = erro[1], erro[2].split(":")[0]
            guarda = re.sub(r"\W", "_", nome).upper()
            return Finding(
                severity=Severity.BLOCKER,
                title=L(f"`{nome}` não tem guarda, ou ela não funciona",
                        f"`{nome}` has no guard, or the guard does not work",
                        f"`{nome}` n'a pas de garde, ou elle ne marche pas"),
                why=L("Foi incluído duas vezes no mesmo ficheiro, e à segunda "
                      "tudo o que lá está aparece repetido. Num programa com "
                      "vários ficheiros isso acontece sempre.",
                      "It was included twice in the same file, and the second "
                      "time everything in it shows up repeated. In a program "
                      "with several files that always happens.",
                      "Il a été inclus deux fois dans le même fichier, et la "
                      "deuxième fois tout son contenu est répété. Dans un "
                      "programme à plusieurs fichiers, cela arrive toujours."),
                fix=L(f"Começa-o com `#ifndef {guarda}` e "
                      f"`# define {guarda}`, com o mesmo nome nas duas "
                      "linhas, e acaba-o com `#endif`.",
                      f"Start it with `#ifndef {guarda}` and "
                      f"`# define {guarda}`, with the same name in both "
                      "lines, and end it with `#endif`.",
                      f"Commence-le par `#ifndef {guarda}` et "
                      f"`# define {guarda}`, avec le même nom sur les deux "
                      "lignes, et finis-le par `#endif`."),
                file=nome,
                line=int(linha),
                evidence=f"{nome}:{linha}: {erro[4]}")
    return None


def visivel_a_mais(nomes: list[str]) -> Finding:
    ditos = _nomes(nomes)
    return Finding(
        severity=Severity.FAIL,
        title=L(f"Visível fora do ficheiro sem precisar: {ditos}",
                f"Visible outside its file for no reason: {ditos}",
                f"Visible hors de son fichier sans raison : {ditos}"),
        why=L("O resultado está certo, mas nenhum outro ficheiro usa este "
              "nome, e sem `static` qualquer outro ficheiro do programa o vê. Dois "
              "ficheiros com o mesmo nome visível não ligam.",
              "The result is right, but no other file uses this "
              "name, and without `static` every other file of the program sees "
              "it. Two files with the same visible name do not link.",
              "Le résultat est juste, mais aucun autre fichier n'utilise ce "
              "nom, et "
              "sans `static` tous les autres fichiers du programme le voient. "
              "Deux fichiers avec le même nom visible ne se lient pas."),
        fix=L(f"Escreve `static` antes de {ditos}, no `.c` que o usa.",
              f"Write `static` before {ditos}, in the `.c` that uses it.",
              f"Écris `static` avant {ditos}, dans le `.c` qui l'utilise."))


def _nomes(nomes) -> str:
    return ", ".join(f"`{n}`" for n in nomes)
