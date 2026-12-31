"""What runs after the answer, to see what it left behind.

A script that only prints the right words passes when only its output is looked
at. A `verifica` command runs the script of the student and the one of the
reference with other arguments, and compares what the two write and their exit
codes, where they matter (`_igual`).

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

from . import cena, ferramentas, guarda, jail, runner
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

#: For what runs with the person's own environment. The messages come in English,
#: for `faltou` to read, and letters are read as before; and no file of theirs
#: runs first, writing what the exercise did not.
SO_O_EXERCICIO = {"LANGUAGE": "en", "BASH_ENV": "", "ENV": ""}

#: What any exercise with commands needs. `cat` stands for the coreutils, which
#: come all together: a reference may hide the errors that say it is missing.
DE_SHELL = ("bash", "cat")

#: The same for everybody, or the verdict on the permissions would depend on
#: whose machine it is. Set in the child: in this process it is shared.
UMASK = 0o022
COM_UMASK = ("/bin/sh", "-c", f'umask {UMASK:03o}; exec "$@"', "sh")


@dataclass(frozen=True, slots=True)
class Visto:
    """One command, and what came of it."""

    comando: str
    result: runner.Result


#: `ft42-watch trap ./x.sh f.txt`: see `_observa`.
_WATCH = re.compile(
    r"ft42-watch (?P<what>-[eu]|exec|trap) \./(?P<script>[\w-]+(?:\.[\w-]+)*)"
    r"(?: (?P<file>[\w-]+(?:\.[\w-]+)*))?")


def recusa_o_caso(verifica: Sequence[str], cena: str) -> None:
    """A mistake of whoever writes the exercise, said when it is loaded."""
    for comando in verifica:
        visto = _WATCH.fullmatch(comando)
        if "ft42-watch" in comando and (
                visto is None or cena.strip()
                or visto["file"] and visto["what"] != "trap"):
            raise ValueError(L(
                f"não percebi `{comando}`: é `ft42-watch -e ./x.sh`, com `-e`, "
                "`-u`, `exec` ou `trap`, e sem `cena`",
                f"I did not understand `{comando}`: it is `ft42-watch -e "
                "./x.sh`, with `-e`, `-u`, `exec` or `trap`, and no `cena`",
                f"je n'ai pas compris `{comando}` : c'est `ft42-watch -e "
                "./x.sh`, avec `-e`, `-u`, `exec` ou `trap`, et sans `cena`"))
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
    return _sem_os_programas(faltam) if faltam else None


#: How bash, sh, `make`, `env` and `xargs` say that a program is not there.
_NAO_HA = re.compile(
    r"(?:^|[:\s])([\w.+-]+): (?:command not found|not found)$"
    r"|(?:^|\s)(?:make(?:\[\d+\])?|env|xargs): [`'\"]?([\w.+-]+)['\"]?: "
    r"(?:No such file or directory|Command not found)$", re.MULTILINE)


def faltou(*erros: str) -> Finding | None:
    """What the **reference** asked for and this machine does not have.

    Two sides that stop at the same missing program always agree, and any
    answer passed. Only for what the reference wrote: an answer that calls a
    program that does not exist has failed.

    And only for the programs of `packs/ferramentas.tsv`, where all those the
    exercises use are: any other name is there on purpose (a lesson on the exit
    code 127), or is a file, or a message of its own.
    """
    conhecidos = ferramentas._tabela()
    nomes = [a or b for erro in erros for a, b in _NAO_HA.findall(erro)]
    faltam = [n for n in dict.fromkeys(nomes) if n in conhecidos and not jail.chega_a(n)]
    return _sem_os_programas(faltam) if faltam else None


def _sem_os_programas(faltam: Sequence[str]) -> Finding:
    nomes = ", ".join(f"`{p}`" for p in dict.fromkeys(faltam))
    instala = ferramentas.comando(faltam)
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
              f"`{instala}`.",
              f"Install it and submit again. On Ubuntu and Debian: "
              f"`{instala}`.",
              f"Installe-le et soumets à nouveau. Sur Ubuntu et Debian : "
              f"`{instala}`."),
    )


# ---------------------------------------------------------------------------
#  Running
# ---------------------------------------------------------------------------


class NaoAvaliavel(Exception):
    """The answer cannot be graded here, and it is not its fault."""

    def __init__(self, achado: Finding) -> None:
        super().__init__(achado.title)
        self.achado = achado


class SemRelatorio(RuntimeError):
    """The box ended without saying what it saw."""


#: Languages somebody may have written a script in, and not have here. Any other
#: name in the first line is a slip of the student's: no machine has it. The
#: versions are the ones there are, or may come: `python33` is `python3.3` with
#: a dot missing.
_LINGUAGENS = re.compile(r"""
    (ba|rba|da|a|ya|po|z|k|rk|mk|ok|lok|pdk|fi|c|tc|o|y|xon|pw)?sh
    |ksh(88|93|2020)|elvish|nu|busybox
    |python([23]|2\.[0-7]|3\.[12]?\d)?|pypy([23]|2\.7|3\.[12]?\d)?|ipython3?
    |perl([56]|5\.\d{1,2}(\.\d{1,2})?)?|raku|ruby([1-4]\.\d)?|jruby
    |node(js)?|deno|bun|ts-node|tsx|php([5-9](\.\d)?)?
    |lua(5\.?[1-5])?|luajit|(tcl|wi)sh(8\.\d|9\.\d)?|expect
    |([gmn]|original-)?awk|g?sed|g?make|m4|[bd]c|jq
    |Rscript|julia|octave|guile(-\d\.\d)?|racket|sbcl|clisp
    |runghc|runhaskell|ocaml|escript|elixir|groovy|scala|kotlin|java|swift
    |crystal|gnuplot|nix-shell|uv|emacs""", re.VERBOSE)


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


#: What each `ft42-watch` looks for, before each command of the script.
_PROCURA = {
    "-e": '[[ $- != *e* ]] || echo yes >> "$_ft42_saw"',
    "-u": '[[ $- != *u* ]] || echo yes >> "$_ft42_saw"',
    "exec": """if [[ $BASH_COMMAND =~ \
^([A-Za-z_][A-Za-z_0-9]*=[^\\ ]*\\ )*(builtin\\ |command\\ )?exec([^A-Za-z_0-9]|$) ]]
  then echo yes >> "$_ft42_saw"; fi""",
}

#: `$BASH_COMMAND` stays the same while a trap runs: a command equal to the
#: last one may be inside the student's own `trap`, and is not looked at.
_ESPREITA = """hook=$(mktemp) saw=$(mktemp) tmp=$(mktemp -d)
cat > "$hook" <<'FT42'
unset BASH_ENV
export -n _ft42_saw
_ft42_last=
_ft42() {{
  if [[ $BASH_COMMAND == "$_ft42_last" ]]; then return 0; fi
  _ft42_last=$BASH_COMMAND
  {procura}
  return 0
}}
trap _ft42 DEBUG
FT42
_ft42_saw=$saw TMPDIR=$tmp BASH_ENV=$hook \
  bash -T {options} ./{script} </dev/null >/dev/null 2>&1
if [ -s "$saw" ]; then echo yes; else echo no; fi
rm -rf "$hook" "$saw" "$tmp"
"""

#: Whether it was the `trap` that cleaned. The script runs to its end: if there is
#: something to clean when its `trap` on `EXIT` starts, and nothing after it, that
#: is proof. Without it, somebody cleaned by hand before. Then it runs again, and
#: is stopped at each command that found something: one where the `trap` cleans is
#: enough, for in the others it may lack what it needs, or be halfway through
#: itself. Only a `trap` that never cleans fails.
#:
#: A note of ours goes before the command of the student's `trap`: through a
#: function with that name, for one in the last line, and before each command for
#: whoever went round it (`builtin trap`, `set -o posix`); that one, being seen
#: late, is not failed for lack of proof. The `set +e` keeps `$?` for it.
_ESPREITA_TRAP = """hook=$(mktemp) saw=$(mktemp) tmp=$(mktemp -d)
cat > "$hook" <<'FT42'
unset BASH_ENV
export -n _ft42_saw _ft42_file _ft42_tmp _ft42_stop
_ft42_n=0 _ft42_off=
_ft42_dirty() {{ [[ -e $_ft42_file || -n $(command ls -A "$_ft42_tmp") ]]; }}
_ft42_ends() {{
  _ft42_off=1
  if _ft42_dirty; then echo cleaning >> "$_ft42_saw"; fi
  return "$_ft42_c"
}}
_ft42_wrap() {{
  local from=$1
  eval "set -- $(builtin trap -p EXIT)"
  if [[ -n ${{3-}} && $3 != '_ft42_c=$?; set +e; _ft42_ends'* ]]; then
    echo "$from" >> "$_ft42_saw"
    builtin trap '_ft42_c=$?; set +e; _ft42_ends'$'\n'"$3" EXIT
  fi
}}
trap() {{
  local _ft42_c=0
  _ft42_off=1
  builtin trap "$@" || _ft42_c=$?
  _ft42_wrap trap
  _ft42_off=
  return "$_ft42_c"
}}
_ft42() {{
  if [[ -n $_ft42_off ]]; then return 0; fi
  _ft42_n=$((_ft42_n + 1))
  if [[ $_ft42_n == "$_ft42_stop" ]]; then
    builtin trap - DEBUG
    exit 9
  fi
  # The notes are of the first run. The others only count, and are fast.
  if [[ $_ft42_stop != 0 ]]; then return 0; fi
  _ft42_wrap round
  if _ft42_dirty; then
    if [[ -n $(builtin trap -p EXIT) ]]; then echo "at $_ft42_n" >> "$_ft42_saw"
    else echo early >> "$_ft42_saw"; fi
  fi
  return 0
}}
builtin trap _ft42 DEBUG
FT42
file=$PWD/{file}
[ {file} = . ] && file=
run() {{
  [ -z "$file" ] || rm -f "$file"
  rm -rf "$tmp"; mkdir "$tmp"
  _ft42_saw=$2 _ft42_file=$file _ft42_tmp=$tmp _ft42_stop=$1 TMPDIR=$tmp \
    BASH_ENV=$hook bash -T {options} ./{script} </dev/null >/dev/null 2>&1
}}
left() {{ [ -n "$file" ] && [ -e "$file" ] || [ -n "$(ls -A "$tmp")" ]; }}
says() {{ grep -qx "$1" "$saw"; }}
run 0 "$saw"
if ! says trap && ! says round; then echo no
elif left; then echo left
elif says cleaning; then echo yes
else
  found=yes
  if ! says round; then
    if says 'at .*'; then found=left; elif says early; then found=late; fi
  fi
  for n in $(sed -n 's/^at //p' "$saw" | sort -rnu | head -n 12); do
    [ $found = left ] || break
    # Out of time, and the command has a limit too: nothing was proven.
    if [ $SECONDS -ge 4 ]; then found=yes; break; fi
    run "$n" /dev/null
    left || found=yes
  done
  echo $found
fi
rm -rf "$hook" "$saw" "$tmp"
[ -z "$file" ] || rm -f "$file"
"""


def _observa(comando: str, pasta: Path) -> str:
    """The command that is run for `comando`: itself, or what an `ft42-watch`
    stands for.

    What a statement asks for is not always seen in the output: a script with
    `rm` in its last line and one with a `trap` write the same. So this runs it
    and looks at the shell from inside, before each command: whether `-e` or
    `-u` is on, whether an `exec` runs, whether it is a `trap` on `EXIT` that
    cleans. A comment does nothing, and every way of writing it counts.

    Always with `bash`, that reads what is written for `sh`: the commands
    before this one already ran it in its own language.
    """
    pedido = _WATCH.fullmatch(comando)
    if pedido is None:
        return comando
    opcoes = cena.options_of(cena.declared(str(pasta / pedido["script"])))
    if pedido["what"] == "trap":
        return _ESPREITA_TRAP.format(
            script=pedido["script"], file=pedido["file"] or ".",
            options=" ".join(opcoes))
    return _ESPREITA.format(
        procura=_PROCURA[pedido["what"]], script=pedido["script"],
        options=" ".join(opcoes))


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
            guiao.write(_observa(comando, pasta) + "\n")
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
             "stdin": stdin, "checks": list(comandos), "timeout": prazo,
             "grace": guarda.FOLGA}
    fora = runner.run([*COM_UMASK, *argv], cwd=pasta, stdin=json.dumps(ordem), env=env,
                      timeout=prazo * (2 + len(comandos)) + 5, limpo=True)
    if fora.encheu or fora.excedeu or fora.timed_out:
        return fora, ()
    try:
        dito = json.loads(fora.stdout)
        corridas = [Visto(c[0], _resultado(*c[1:])) for c in dito["runs"]]
        sem = dito.get("missing")
    except (ValueError, KeyError, TypeError, RecursionError):
        raise SemRelatorio(L(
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
    """What it writes, and its exit code where it says something: the reference
    ends with an error, or writes nothing, or only the answer complains. In the
    others, a right script may end with a test that is false.

    The errors are not compared: `line 3:` depends on where each one wrote the
    command."""
    a, b = quer.result, veio.result
    if (a.stdout, a.signal_name) != (b.stdout, b.signal_name):
        return False
    conta = a.status or not a.stdout or (b.stderr and not a.stderr)
    return a.status == b.status or not conta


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

    pedido = _WATCH.fullmatch(comando)
    parou = _parou(label if pedido else quem, quer.result, veio.result,
                   "" if pedido else prova)
    if parou is not None:
        return parou
    if pedido:
        return _nao_fez(pedido["what"], pedido["script"],
                        veio.result.stdout.strip())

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


def _nao_fez(pede: str, guiao: str, visto: str) -> Finding:
    """What an `ft42-watch` did not see in the script."""
    if visto == "left":
        return Finding(
            severity=Severity.FAIL,
            title=L(f"o `trap` do `{guiao}` não limpa tudo",
                    f"the `trap` in `{guiao}` does not clean everything",
                    f"le `trap` de `{guiao}` ne nettoie pas tout"),
            why=L("Ele correu, e ficou lá alguma coisa que o guião criou. O que "
                  "outra linha apaga não conta: se o guião parar antes dela, "
                  "ninguém o apaga.",
                  "It ran, and something the script created stayed there. What "
                  "another line deletes does not count: if the script stops "
                  "before it, nobody does.",
                  "Il a tourné, et quelque chose que le script a créé est resté "
                  "là. Ce qu'une autre ligne efface ne compte pas : si le script "
                  "s'arrête avant, personne ne l'efface."),
            fix=L("Põe no comando do `trap` o `rm` de tudo o que crias.",
                  "Put in the command of the `trap` the `rm` of everything you "
                  "create.",
                  "Mets dans la commande du `trap` le `rm` de tout ce que tu "
                  "crées."))
    if visto == "late":
        return Finding(
            severity=Severity.FAIL,
            title=L(f"o `trap` do `{guiao}` chega tarde",
                    f"the `trap` in `{guiao}` comes too late",
                    f"le `trap` de `{guiao}` arrive trop tard"),
            why=L("Quando é registado, outra linha já apagou tudo.",
                  "When it is registered, another line has deleted everything.",
                  "Quand il est enregistré, une autre ligne a déjà tout "
                  "effacé."),
            fix=L("Regista-o logo a seguir a criares o que ele apaga.",
                  "Register it right after creating what it deletes.",
                  "Enregistre-le juste après avoir créé ce qu'il efface."))
    nome = {"trap": "trap ... EXIT", "exec": "exec"}.get(pede, f"set {pede}")
    porque = {
        "trap": L("A limpeza numa linha normal só acontece se o guião lá "
                  "chegar.",
                  "Cleaning in an ordinary line only happens if the script "
                  "gets there.",
                  "Le nettoyage dans une ligne normale n'a lieu que si le "
                  "script y arrive."),
        "exec": L("Mandar para o ficheiro só um grupo de comandos não muda o "
                  "resto do guião.",
                  "Sending only a group of commands to the file does not "
                  "change the rest of the script.",
                  "Envoyer seulement un groupe de commandes dans le fichier "
                  "ne change pas le reste du script."),
    }.get(pede, L("O resultado é o mesmo, mas quem parou o guião foi outra "
                  "coisa. Uma linha que começa por `#` não conta.",
                  "The result is the same, but something else stopped the "
                  "script. A line that starts with `#` does not count.",
                  "Le résultat est le même, mais c'est autre chose qui a "
                  "arrêté le script. Une ligne qui commence par `#` ne compte "
                  "pas."))
    return Finding(
        severity=Severity.FAIL,
        title=L(f"o `{guiao}` nunca usa o `{nome}`",
                f"`{guiao}` never uses `{nome}`",
                f"`{guiao}` n'utilise jamais `{nome}`"),
        why=L("Corri o guião e vi cada comando que ele executa. ",
              "I ran the script and saw every command it runs. ",
              "J'ai lancé le script et vu chaque commande exécutée. ") + porque,
        fix=L("O enunciado pede-o: escreve-o antes do que ele tem de "
              "apanhar.",
              "The statement asks for it: write it before what it has to "
              "catch.",
              "L'énoncé le demande : écris-le avant ce qu'il doit "
              "attraper."))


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
