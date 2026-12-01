# Robust scripts

## what it is

The difference between a script that works on your machine and a script you can
trust. It is half a dozen habits: fail early, quote everything, clean up what
you create, and never trust a filename.

## how you write it

    #!/bin/bash
    set -euo pipefail              as três linhas de defesa
    IFS=$'\n\t'                    sem o espaço como separador

    set -e      para no primeiro comando que falhe
    set -u      erro ao usar uma variável não definida
    set -o pipefail   um pipe falha se QUALQUER parte falhar
    set -x      mostra cada comando antes de o correr (depuração)

    trap 'rm -rf "$tmp"' EXIT      corre à saída, aconteça o que acontecer
    trap 'echo interrompido' INT   Ctrl-C

    tmp=$(mktemp -d)               pasta temporária com nome único
    exec > registo.txt 2>&1        redirecciona o resto do guião
    exec 3> saida.txt              abre o descritor 3
    echo x >&3                     escreve nele
    comando 2>&1                   stderr para onde o stdout vai
    comando >/dev/null 2>&1        cala tudo

    comando &                      em segundo plano
    wait                           espera por todos os filhos
    timeout 5 comando              mata-o depois de 5 segundos
    find ... -print0 | xargs -0 -P4 cmd    quatro em paralelo

## how it works

**`set -e` stops at the first error.** Without it, a script happily carries on
after a `cd` that failed — and the `rm -rf *` on the next line runs in the wrong
directory. It is the line that separates a script from an accident.

It has known limits: it does not fire inside an `if`, nor on the left of a
`&&`, nor on a command whose value is being tested. And it does not fire in the
middle of a pipe — that is what `pipefail` is for.

**`set -u` refuses undefined variables.** `rm -rf "$PASTA/"` with an empty
variable is `rm -rf /`. With `set -u`, the script stops first. It is the
cheapest protection there is.

**`set -o pipefail` counts failures in the middle of a pipe.** Without it,
`failing_command | tee f` returns `tee`'s code, which succeeded — and the script
thinks all is well.

**`IFS` is what the shell uses to split words.** By default it includes the
space, which is why a line with spaces gets split into words. Putting
`IFS=$'\n\t'` at the top makes loops walk **lines**, not words.

**`trap` guarantees the cleanup.** `trap 'rm -rf "$tmp"' EXIT` runs when the
script ends — well, badly, or interrupted. It is Go's `defer` and Python's
`finally`, and it is the only way not to leave temporary files behind.

**`mktemp` creates with a unique name and closed permissions.** Writing to
`/tmp/my-file` is a risk: another process may already have created a link with
that name pointing somewhere else. `mktemp` does not have that problem.

**A filename can contain spaces, newlines and a leading `-`.** That is why
`find -print0 | xargs -0` exists, and why `rm ./"$f"` (with the `./`) is safer
than `rm "$f"` when the name may start with `-`.

**A script should be idempotent.** Running it twice should give the same
result: `mkdir -p` instead of `mkdir`, `rm -f` instead of `rm`, check before
creating. That is what lets you re-run after a failure halfway.

**A script that reads from another program must not wait forever.** `timeout`
is what stops a CI script from hanging all night.

**`set -x` is how you debug.** It shows each command with the variables already
expanded — exactly what you want to see when "the variable should have had the
path".

## examples

The top of any script going to production:

    #!/bin/bash
    set -euo pipefail
    IFS=$'\n\t'

A temporary directory that cleans itself up:

    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT

    cp dados.csv "$tmp/"
    processar "$tmp/dados.csv" > resultado.txt
    # a limpeza acontece aqui, aconteça o que acontecer

Walking files safely, with strange names:

    find . -name '*.txt' -print0 | while IFS= read -r -d '' f; do
        echo "a tratar: $f"
    done

Keeping everything the script writes in a log, without touching the rest:

    exec > >(tee registo.txt) 2>&1

A required value, with its own message:

    : "${DESTINO:?define o DESTINO antes de correr}"

Running four things at once and waiting for all of them:

    for f in *.c; do
        gcc -c "$f" &
    done
    wait

Not waiting forever for a program that may hang:

    if ! timeout 10 ./programa_lento; then
        echo "demorou demasiado" >&2
        exit 1
    fi

An idempotent script: running it twice is safe:

    mkdir -p "$destino"
    rm -f "$destino/antigo.txt"
    cp "$origem" "$destino/"

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| a script with no `set -e` | carries on after an error | `set -euo pipefail` |
| `rm -rf "$PASTA/"` | with an empty variable, deletes the root | `set -u`, or `${PASTA:?}` |
| `cd "$d"` without checking | the rest runs in the wrong directory | `cd "$d" \|\| exit 1` |
| `tmp=/tmp/mine` | collisions and malicious links | `tmp=$(mktemp -d)` |
| temporaries with no `trap` | litter left behind on every failure | `trap ... EXIT` |
| `fails \| tee f` with no `pipefail` | the script thinks it worked | `set -o pipefail` |
| `for f in $(ls)` | splits names with spaces | `for f in *` |
| `comando &` with no `wait` | the script ends before its children | `wait` |
| `set -e` and `(( i++ ))` with `i=0` | the script stops, with no visible error | `i=$(( i + 1 ))` |

## see also

- **shell scripts** — the language, before the discipline
- **redirection** — the descriptors and `2>&1`
- **finding, archiving and comparing files** — `find -print0` and `xargs -0`
- **processes and signals** — what `trap` catches
- **Python: exceptions** — the `try/finally` that does what `trap` does
