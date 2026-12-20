# Shell scripts

## what it is

A script is a file with commands — and from the moment it has a condition or a
loop, it is a program. The shell is a strange programming language: everything
is text, everything is a command, and the space is significant.

## how you write it

    #!/bin/bash                  a primeira linha, sem espaço antes
    nome="ana"                   SEM espaços à volta do =
    echo "$nome"                 sempre entre aspas duplas
    echo "${nome}s"              as chaves separam o nome do resto

    "$1" "$2"                    os argumentos
    "$#"                         quantos são
    "$@"                         todos, cada um um argumento  <-- usa este
    "$*"                         todos, num argumento só
    "$0"                         o nome do guião
    "$?"                         o código de saída do último comando
    "$$"                         o PID deste processo

    if [ "$a" = "$b" ]; then ... elif ...; else ...; fi
    [ "$n" -eq 0 ]               números: -eq -ne -lt -le -gt -ge
    [ -f f ]  [ -d d ]  [ -e x ]  [ -z "$s" ]  [ -n "$s" ]
    [[ "$s" == pad* ]]           versão do bash: glob e && dentro

    for x in a b c; do ... done
    for f in *.c; do ... done
    while read -r linha; do ... done < f
    until [ ... ]; do ... done
    case "$x" in a) ...;; b|c) ...;; *) ...;; esac

    funcao() { local x="$1"; echo "$x"; }
    funcao argumento

    total=$(( 2 + 3 ))           aritmética
    saida=$(comando)             substituição de comando
    cat <<'FIM' ... FIM          here-document
    ${var:-omissao}              valor se vazio ou não definido
    ${var#prefixo}  ${var%sufixo}   corta do início / do fim
    ${var/a/b}  ${#var}          substitui / comprimento

## how it works

**Assignment takes no spaces.** `nome = "ana"` is a command called `nome` with
two arguments. `nome="ana"` is an assignment. The shell does not warn you.

**Every variable expansion goes in double quotes.** Without them the shell
splits the value on spaces and expands globs: a file called `o meu.txt` in
`rm $f` is two files, and a `*` inside the variable deletes the directory. The
rule is mechanical: `"$var"`, always, without thinking.

**`[` is a command, not syntax.** Hence the mandatory spaces:
`[ "$a" = "$b" ]`, with a space after `[` and before `]`. Without them the shell
looks for a program called `["$a"`.

**Numbers and text compare with different operators.** `-eq` compares numbers,
`=` compares text. `[ 10 = 10.0 ]` is false and `[ 010 -eq 10 ]` is true.

**bash's `[[ ]]` is better, and is not portable.** It globs (`== pad*`), accepts
`&&` and `||` inside, and does not break on empty variables. In a script with
`#!/bin/bash`, use it. In one with `#!/bin/sh`, it does not exist.

**Zero is success.** Exit code `0` means "it went well"; anything else is an
error. It is the opposite of the rest of the world's truth convention, and it is
why `if comando; then` means "if it went well".

**`$?` is the last command's code** and it is lost fast: store it in a variable
if you need it more than once.

**`"$@"` is not `"$*"`.** With `"$@"`, each argument stays one argument — even
the ones with spaces. With `"$*"`, they all become one text. In 99% of cases you
want `"$@"`.

**A function returns a code, not a value.** To "return" text, you print it and
the caller captures it with `$(funcao)`. `return` only takes a number from 0 to
255.

**Variables are global by default.** Inside a function, `local x` is what stops
it from clobbering an outer variable with the same name.

**`while read -r linha` is how you walk lines.** The `-r` stops backslashes from
being interpreted, and `IFS=` before it stops the leading and trailing spaces
from being trimmed: `while IFS= read -r linha; do`.

**A `for` over `$(ls)` is wrong.** It splits names with spaces and chokes on
strange names. `for f in *.c` uses the shell's globbing and is safe.

## examples

A script that validates its arguments before doing anything:

    #!/bin/bash
    if [ "$#" -ne 2 ]; then
        echo "uso: $0 <origem> <destino>" >&2
        exit 1
    fi
    origem="$1"
    destino="$2"
    if [ ! -f "$origem" ]; then
        echo "$0: $origem não existe" >&2
        exit 1
    fi
    cp "$origem" "$destino"

Walking the arguments, and walking files:

    for arg in "$@"; do
        echo "argumento: $arg"
    done

    for f in *.c; do
        [ -e "$f" ] || continue        # a pasta pode não ter nenhum
        echo "$f: $(wc -l < "$f") linhas"
    done

Walking a file's lines without losing anything:

    while IFS= read -r linha; do
        echo "[$linha]"
    done < dados.txt

A function with a default value, and arithmetic:

    saudar() {
        local nome="${1:-mundo}"
        echo "ola, $nome"
    }

    total=$(( $(wc -l < a.txt) + $(wc -l < b.txt) ))

Choosing between several cases:

    case "$1" in
        start)   arrancar ;;
        stop)    parar ;;
        restart) parar && arrancar ;;
        *)       echo "uso: $0 {start|stop|restart}" >&2; exit 1 ;;
    esac

Options with `getopts`, like a real program:

    verboso=0
    while getopts "vn:" opcao; do
        case "$opcao" in
            v) verboso=1 ;;
            n) nome="$OPTARG" ;;
            *) exit 1 ;;
        esac
    done
    shift $((OPTIND - 1))

Expansions that save you a `sed` and a `cut`:

    f="src/main.c"
    echo "${f##*/}"      # main.c      (basename)
    echo "${f%/*}"       # src         (dirname)
    echo "${f%.c}.o"     # src/main.o  (trocar a extensão)
    echo "${#f}"         # 12          (comprimento)

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `nome = "ana"` | command `nome` not found | `nome="ana"` |
| `rm $ficheiro` | breaks names with spaces | `rm "$ficheiro"` |
| `[ $a = $b ]` with `$a` empty | `[` syntax error | `[ "$a" = "$b" ]` |
| `[ "$n" = 10 ]` for numbers | compares text | `[ "$n" -eq 10 ]` |
| `if [$a = $b]` | with no spaces, `[` is not a command | `if [ "$a" = "$b" ]` |
| `for f in $(ls)` | splits names, expands globs | `for f in *` |
| a function returning text with `return` | `return` only takes numbers | `echo` and `$(funcao)` |
| `echo $?` after two commands | it is the second one's | store it immediately |
| `exit` with no code after an error | exits with 0 and pretends it worked | `exit 1` |

## see also

- **robust scripts** — `set -euo pipefail`, `trap`, `mktemp` and signals
- **environment variables** — what the script inherits and what it exports
- **the shell's text filters** — what a script chains together
- **exit codes** — the `0` that means success, and `$?`
- **Python: functions** — for when the script passes a hundred lines
