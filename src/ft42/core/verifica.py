"""What runs after the answer, to see what it left behind.

A script that only prints the right words passes when only its output is looked
at. A `verifica` command runs the script of the student and the one of the
reference with other arguments, and compares what the two write and their exit
codes.

Each command has a box of its own, new, after the one of the answer is gone:
the text is ft42's, and nothing the answer changed (an alias, a function, the
`PATH`, a process left behind) exists there. Only the folder is the same, and
it is what is being judged. With a `cena` everything runs in one box, and
`cena.py` keeps them apart.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path

from . import cena, jail, runner
from .corretor import Dito, nao_avaliada, porque_parou, primeira_diferenca
from .idioma import L
from .verdict import CHAMADA, Fault, Finding, Severity, comparacao

#: A command to copy is one short line; a longer check is only a program that
#: says what it saw, and its output is what matters.
CABE_O_COMANDO = 120
CABE_NO_TITULO = 75

#: Python given no file imports from the folder, where the answer could have left
#: a `json.py`. With `-I` it does not.
_PYTHON_ABERTO = re.compile(
    r"\bpython[\d.]*(?![\w./-])(?!\s+-I[A-Za-z]*\b)\s*(?=[-<>|;&)`]|\n|$)")

#: Goes into a command to copy, and into a path: nothing the shell reads.
_NOME = re.compile(r"[A-Za-z0-9._+][A-Za-z0-9._+-]*")

_GUIAO = re.compile(r"(?<![\w./])\.{1,2}/([\w-]+(?:\.[\w-]+)*)")

#: The same for everybody, or the verdict on the permissions would depend on
#: whose machine it is. Set in the child: in this process it is shared.
UMASK = 0o022
COM_UMASK = ("/bin/sh", "-c", f'umask {UMASK:03o}; exec "$@"', "sh")

#: Where Debian and Ubuntu keep the ones whose package has another name.
_PACOTES = {
    "ss": "iproute2", "ip": "iproute2", "sfdisk": "fdisk",
    "dumpe2fs": "e2fsprogs", "debugfs": "e2fsprogs", "mkfs.ext4": "e2fsprogs",
    "ps": "procps", "pkill": "procps", "pgrep": "procps", "fuser": "psmisc",
    "python3": "python3", "cc": "build-essential", "ar": "binutils",
}


@dataclass(frozen=True, slots=True)
class Visto:
    """One command, and what came of it."""

    comando: str
    result: runner.Result


def recusa_o_caso(verifica: Sequence[str], cena: str) -> None:
    """A mistake of whoever writes the exercise, said when it is loaded."""
    if not all(c.strip() for c in verifica):
        raise ValueError(L("um comando de `verifica` está vazio",
                           "a `verifica` command is empty",
                           "une commande de `verifica` est vide"))
    if any(_PYTHON_ABERTO.search(c) for c in verifica):
        raise ValueError(L(
            "em `verifica`, o Python corre com `python3 -I`: sem isso importa "
            "ficheiros que a resposta deixou na pasta",
            "in `verifica`, Python runs with `python3 -I`: without it, it "
            "imports files the answer left in the folder",
            "dans `verifica`, Python tourne avec `python3 -I` : sans cela, il "
            "importe des fichiers laissés par la réponse"))
    if cena.strip() and not verifica:
        raise ValueError(L("uma `cena` precisa de um `verifica`",
                           "a `cena` needs a `verifica`",
                           "une `cena` a besoin d'un `verifica`"))


def recusa_os_nomes(precisa: Sequence[str], filename: str = "") -> None:
    """Only letters, digits and `._+-`; `/` too in `filename`, never upwards."""
    partes = filename.split("/") if filename else []
    maus = [n for n in (*precisa, *partes)
            if not _NOME.fullmatch(n) or n in (".", "..")]
    if maus:
        raise ValueError(L(f"não serve de nome: {maus[0]!r}",
                           f"not a name that can be used: {maus[0]!r}",
                           f"ce nom ne convient pas : {maus[0]!r}"))


def falta(precisa: Iterable[str], com_cena: bool) -> Finding | None:
    """Why this machine cannot grade the exercise. Never the student's fault."""
    if com_cena and not jail.available().is_real:
        return nao_avaliada(jail.Refusal(
            reason=L("Não é um chumbo. Este exercício põe programas a correr à "
                     "volta da tua resposta, e isso só se faz dentro de uma "
                     "caixa isolada, que aqui não há.",
                     "This is not a fail. This exercise has programs running "
                     "around your answer, and that is only done inside an "
                     "isolated box, which is missing here.",
                     "Ce n'est pas un échec. Cet exercice fait tourner des "
                     "programmes autour de ta réponse, ce qui ne se fait que "
                     "dans une boîte isolée, absente ici."),
            fix=jail._how_to_isolate()))
    faltam = [p for p in (*precisa, *(["python3"] if com_cena else []))
              if not jail.chega_a(p)]
    if not faltam:
        return None
    nomes = ", ".join(f"`{p}`" for p in dict.fromkeys(faltam))
    pacotes = " ".join(dict.fromkeys(_PACOTES.get(p, p) for p in faltam))
    return Finding(
        severity=Severity.BLOCKER,
        title=L(f"Resposta não avaliada: falta {nomes}",
                f"Answer not evaluated: {nomes} is missing",
                f"Réponse non évaluée : il manque {nomes}"),
        fault=Fault.ENVIRONMENT,
        why=L("Não é um chumbo. Este exercício usa um programa que não está "
              "nesta máquina.",
              "This is not a fail. This exercise uses a program that is not on "
              "this machine.",
              "Ce n'est pas un échec. Cet exercice utilise un programme absent "
              "de cette machine."),
        fix=L(f"Instala-o e submete outra vez. No Ubuntu e no Debian: "
              f"`sudo apt install {pacotes}`.",
              f"Install it and submit again. On Ubuntu and Debian: "
              f"`sudo apt install {pacotes}`.",
              f"Installe-le et soumets à nouveau. Sur Ubuntu et Debian : "
              f"`sudo apt install {pacotes}`."),
    )


# ---------------------------------------------------------------------------
#  Running
# ---------------------------------------------------------------------------


class NaoAvaliavel(Exception):
    """The answer cannot be graded here, and it is not its fault."""

    def __init__(self, achado: Finding) -> None:
        super().__init__(achado.title)
        self.achado = achado


#: Languages somebody may have written a script in, and not have here. Any other
#: name in the first line is a slip of the student's: no machine has it.
_LINGUAGENS = re.compile(r"""(ba|da|a|z|k|mk|fi|c|tc)?sh|python[\d.]*|pypy3?|perl
    |ruby|node|deno|bun|php|lua[\d.]*|tclsh|[gmn]?awk|sed""", re.VERBOSE)


def _sem_a_linguagem(guiao: str, programa: str) -> NaoAvaliavel:
    if not _LINGUAGENS.fullmatch(programa):
        return NaoAvaliavel(Finding(
            severity=Severity.BLOCKER,
            title=L(f"`{guiao}` não corre: não há nenhum programa `{programa}`",
                    f"`{guiao}` does not run: there is no program `{programa}`",
                    f"`{guiao}` ne se lance pas : aucun programme "
                    f"`{programa}`"),
            why=L("A primeira linha do guião diz que programa o lê. Com um nome "
                  "que não existe, `./" f"{guiao}` nem chega a começar.",
                  "The first line of a script says which program reads it. With "
                  "a name that does not exist, `./" f"{guiao}` never starts.",
                  "La première ligne d'un script dit quel programme le lit. Avec "
                  "un nom qui n'existe pas, `./" f"{guiao}` ne démarre pas."),
            fix=L("Vê se o nome está bem escrito: `#!/bin/bash`.",
                  "Check the spelling of the name: `#!/bin/bash`.",
                  "Vérifie l'orthographe du nom : `#!/bin/bash`.")))
    return NaoAvaliavel(Finding(
        severity=Severity.BLOCKER,
        title=L(f"Resposta não avaliada: falta `{programa}`",
                f"Answer not evaluated: `{programa}` is missing",
                f"Réponse non évaluée : il manque `{programa}`"),
        fault=Fault.ENVIRONMENT,
        why=L(f"Não é um chumbo. A primeira linha do `{guiao}` pede o "
              f"`{programa}`, que não está nesta máquina.",
              f"This is not a fail. The first line of `{guiao}` asks for "
              f"`{programa}`, which is not on this machine.",
              f"Ce n'est pas un échec. La première ligne de `{guiao}` demande "
              f"`{programa}`, absent de cette machine."),
        fix=L("O `#!/bin/bash` serve em todos estes exercícios.",
              "`#!/bin/bash` works in all of these exercises.",
              "`#!/bin/bash` convient à tous ces exercices.")))


def corre(comandos: Sequence[str], pasta: Path, prazo: float,
          esperados: Sequence[Visto] | None = None) -> tuple[Visto, ...]:
    """Each command in its own box. With `esperados`, up to the first that
    differs: what comes after it teaches nothing."""
    vistos: list[Visto] = []
    for n, comando in enumerate(comandos):
        try:
            comando = cena.in_its_language(comando, str(pasta), jail.chega_a)
        except cena.Missing as que:
            raise _sem_a_linguagem(*que.args) from None
        #: Outside the folder, and under a name nobody could have prepared.
        ficheiro, nome = tempfile.mkstemp(prefix="verifica-", dir=pasta.parent)
        with open(ficheiro, "w", encoding="utf-8") as guiao:
            guiao.write(comando + "\n")
        argv, env = jail.build_command(Path(nome), pasta,
                                       la_dentro="/tmp/verifica.sh")
        vistos.append(Visto(comando, runner.run(
            [*COM_UMASK, *argv], cwd=pasta, timeout=prazo, env=env, limpo=True)))
        os.unlink(nome)
        if esperados is not None and not _igual(esperados[n], vistos[-1]):
            break
    return tuple(vistos)


_CENA = ("bash", "-c", 'exec -a ft42 python3 -I "$0"')


def corre_com_cena(resposta: str, prepara: str, args: Sequence[str], stdin: str,
                   comandos: Sequence[str], pasta: Path, prazo: float,
                   ) -> tuple[runner.Result, tuple[Visto, ...]]:
    """The scene, the answer and the checks, in one box. The checks that ran
    come with it; `RuntimeError` when it was not the answer that failed."""
    argv, env = jail.build_command(
        Path(cena.__file__), pasta, programa=_CENA,
        la_dentro="/tmp/.ft42", primeiro=True)
    ordem = {"scene": prepara, "answer": resposta, "args": list(args),
             "stdin": stdin, "checks": list(comandos), "timeout": prazo}
    fora = runner.run([*COM_UMASK, *argv], cwd=pasta, stdin=json.dumps(ordem), env=env,
                      timeout=prazo * (2 + len(comandos)) + 5, limpo=True)
    if fora.encheu or fora.excedeu or fora.timed_out:
        return fora, ()
    try:
        dito = json.loads(fora.stdout)
        corridas = [Visto(c[0], _resultado(*c[1:])) for c in dito["runs"]]
        sem = dito.get("missing")
    except (ValueError, KeyError, TypeError, RecursionError):
        raise RuntimeError(L(
            f"a caixa não respondeu: {fora.stderr[-300:].strip()}",
            f"the box did not answer: {fora.stderr[-300:].strip()}",
            f"la boîte n'a pas répondu : {fora.stderr[-300:].strip()}"
        )) from None
    if dito["scene"] or not corridas:
        raise RuntimeError(L(f"a cena não arrancou: {dito['scene']}",
                             f"the scene did not start: {dito['scene']}",
                             f"la scène n'a pas démarré : {dito['scene']}"))
    if sem:
        raise _sem_a_linguagem(*sem)
    return corridas[0].result, tuple(corridas[1:])


def _resultado(code: int, out: str, err: str, como: str) -> runner.Result:
    return runner.Result(
        code, out, err, excedeu=como == "size", limite=cena.MOST,
        signal_name="TIMEOUT" if como == "time" else runner._signal_name(code))


# ---------------------------------------------------------------------------
#  Comparing
# ---------------------------------------------------------------------------


def _igual(quer: Visto, veio: Visto) -> bool:
    """What it writes and its exit code. The errors are not compared: `line 3:`
    depends on where each one wrote the command."""
    return ((quer.result.stdout, quer.result.status, quer.result.signal_name)
            == (veio.result.stdout, veio.result.status,
                veio.result.signal_name))


def compara(label: str, quer: Sequence[Visto], veio: Sequence[Visto],
            faltam: Iterable[str] = ()) -> Finding | None:
    """The first command that did not do the same on both sides.

    `faltam` are the files the reference left and the student did not.
    """
    for q, v in zip(quer, veio):
        if not _igual(q, v):
            return _diferente(label, q, v, set(faltam))
    return None


def _diferente(label: str, quer: Visto, veio: Visto,
               faltam: set[str]) -> Finding:
    comando = veio.comando.strip()
    copia = "\n" not in comando and len(comando) <= CABE_O_COMANDO
    quem = comando if copia else label
    prova = f"{CHAMADA}{comando}\n\n" if copia else ""
    experimenta = L("Depois da tua resposta, corre tu esse comando na mesma "
                    "pasta e compara com o que o enunciado pede.",
                    "After your answer, run that command yourself in the same "
                    "folder and compare with what the statement asks for.",
                    "Après ta réponse, lance toi-même cette commande dans le "
                    "même dossier et compare avec ce que demande l'énoncé.") \
        if copia else L("Lê outra vez o que o enunciado pede que fique feito.",
                        "Read again what the statement wants to be left done.",
                        "Relis ce que l'énoncé demande de laisser fait.")

    guiao = next((n for n in _GUIAO.findall(comando) if n in faltam), None)
    if guiao:
        return Finding(
            severity=Severity.FAIL,
            title=L(f"não encontrei o `{guiao}`", f"I did not find `{guiao}`",
                    f"je n'ai pas trouvé `{guiao}`"),
            why=L(f"Quis correr `{comando}`, mas a tua resposta não deixou "
                  "esse ficheiro na pasta.",
                  f"I wanted to run `{comando}`, but your answer did not leave "
                  "that file in the folder.",
                  f"J'ai voulu lancer `{comando}`, mais ta réponse n'a pas "
                  "laissé ce fichier dans le dossier."),
            fix=L(f"Cria o `{guiao}` com os comandos lá dentro. Escrever só o "
                  "resultado no ecrã não chega.",
                  f"Create `{guiao}` with the commands inside. Writing only "
                  "the result on the screen is not enough.",
                  f"Crée `{guiao}` avec les commandes dedans. Écrire seulement "
                  "le résultat à l'écran ne suffit pas."))

    parou = _parou(quem, quer.result, veio.result, prova)
    if parou is not None:
        return parou

    quis, deu = quer.result.stdout, veio.result.stdout
    erro = next((l.strip() for l in veio.result.stderr.splitlines()
                 if l.strip()), "")[:160]
    if quis == deu:
        a, b = veio.result.status, quer.result.status
        return Finding(
            severity=Severity.FAIL,
            title=_cabe(L(f"{quem} saiu com {a}, esperava {b}",
                          f"{quem} exited with {a}, expected {b}",
                          f"{quem} est sorti avec {a}, attendu {b}"),
                        L(f"o código de saída é {a}, esperava {b}",
                          f"the exit code is {a}, expected {b}",
                          f"le code de sortie est {a}, attendu {b}")),
            why=_o_codigo(erro), fix=experimenta,
            evidence=prova + f"esperado:\n{b}\n--- obtido:\n{a}")

    titulo = L("o resultado não é o esperado",
               "the result is not the expected one",
               "le résultat n'est pas celui attendu")
    valores = comparacao(quis, deu)
    um, _, outro = valores.partition("esperado:\n")[2].partition(
        "\n--- obtido:\n")
    if copia:
        titulo = L("esse comando escreveu outra coisa",
                   "that command wrote something else",
                   "cette commande a écrit autre chose")
        if "\n" not in um + outro:
            titulo = _cabe(L(f"{comando} escreveu {outro}, esperava {um}",
                             f"{comando} wrote {outro}, expected {um}",
                             f"{comando} a écrit {outro}, attendu {um}"),
                           titulo)
    else:
        par = _a_linha(quis, deu)
        titulo = f"{label}: " + (_cabe(
            L(f"ficou «{par[1]}», esperava «{par[0]}»",
              f"left “{par[1]}”, expected “{par[0]}”",
              f"reste « {par[1]} », attendu « {par[0]} »"), titulo)
            if all(par) else titulo)
    porque = []
    if copia:
        porque.append(L("Este comando corri-o eu, depois da tua resposta.",
                        "I ran this command myself, after your answer.",
                        "Cette commande, je l'ai lancée après ta réponse."))
    if erro:
        porque.append(L("O erro foi: ", "The error was: ",
                        "L'erreur était : ") + f"`{erro}`")
    elif not any(_a_linha(quis, deu)):
        #: A space or a newline cannot be seen side by side.
        porque.append(_maiuscula(primeira_diferenca(quis, deu)) + ".")
    return Finding(
        severity=Severity.FAIL, title=titulo, why=" ".join(porque),
        fix=experimenta, evidence=prova + valores)


def _a_linha(quis: str, deu: str) -> tuple[str, str]:
    """The first line that differs, on both sides."""
    for par in zip_longest(quis.splitlines(), deu.splitlines(), fillvalue=""):
        if par[0].strip() != par[1].strip():
            return par[0].strip(), par[1].strip()
    return "", ""


def _maiuscula(frase: str) -> str:
    return frase[:1].upper() + frase[1:]


def _cabe(titulo: str, curto: str) -> str:
    return titulo if len(titulo) <= CABE_NO_TITULO else curto


def _o_codigo(erro: str) -> str:
    texto = L("Corri este comando depois da tua resposta. O que escreve está "
              "certo, mas o código com que acaba não.",
              "I ran this command after your answer. What it writes is right, "
              "but the code it ends with is not.",
              "J'ai lancé cette commande après ta réponse. Ce qu'elle écrit "
              "est juste, mais pas son code de sortie.")
    if erro:
        texto += L(" O erro foi: ", " The error was: ",
                   " L'erreur était : ") + f"`{erro}`"
    return texto


def _parou(quem: str, quer: runner.Result, veio: runner.Result,
           prova: str) -> Finding | None:
    return porque_parou(
        quer, veio,
        espaco=Dito(L(f"{quem}: passou o limite de espaço",
                      f"{quem}: it went over the space limit",
                      f"{quem} : la limite d'espace est dépassée"),
                    evidence=prova),
        tempo=Dito(L(f"{quem}: não terminou", f"{quem}: it did not finish",
                     f"{quem} : elle ne s'est pas terminée"),
                   L("Vê se o guião ficou à espera de entrada, ou se há um "
                     "ciclo sem fim.",
                     "Check whether the script is waiting for input, or has "
                     "an endless loop.",
                     "Regarde si le script attend une entrée, ou s'il y a une "
                     "boucle sans fin."), evidence=prova),
        sinal=Dito(L(f"{quem}: foi interrompido", f"{quem}: it was interrupted",
                     f"{quem} : elle a été interrompue"),
                   L("Vê se o guião se mata a si próprio.",
                     "Check whether the script kills itself.",
                     "Regarde si le script se tue lui-même."), evidence=prova),
        escrita=Dito(L(f"{quem}: não para de escrever",
                       f"{quem}: it never stops writing",
                       f"{quem} : elle n'arrête pas d'écrire"),
                     L("Procura um ciclo sem fim.", "Look for an endless loop.",
                       "Cherche une boucle sans fin."), evidence=prova))


def rebentou(vistos: Sequence[Visto]) -> str:
    """Which command of the reference did not end by itself: a broken exercise."""
    for v in vistos:
        if v.result.crashed or v.result.timed_out or v.result.excedeu:
            return f"{v.comando.strip()[:80]}: {v.result.diagnosis}"
    return ""
