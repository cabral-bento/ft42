# Guiões de shell

## o que é

Um guião é um ficheiro com comandos — e, a partir do momento em que tem uma
condição ou um ciclo, é um programa. A shell é uma linguagem de programação
estranha: tudo é texto, tudo é um comando, e o espaço é significativo.

## como se escreve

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

## como funciona

**A atribuição não leva espaços.** `nome = "ana"` é um comando chamado `nome`
com dois argumentos. `nome="ana"` é uma atribuição. A shell não avisa.

**Toda a expansão de variável vai entre aspas duplas.** Sem elas, a shell parte
o valor por espaços e expande globs: um ficheiro chamado `o meu.txt` em
`rm $f` são dois ficheiros, e um `*` dentro da variável apaga a pasta. A regra
é mecânica: `"$var"`, sempre, sem pensar.

**`[` é um comando, não sintaxe.** Daí os espaços obrigatórios: `[ "$a" = "$b" ]`
com espaços a seguir ao `[` e antes do `]`. Sem eles, a shell procura um
programa chamado `["$a"`.

**Números e texto comparam-se com operadores diferentes.** `-eq` compara
números, `=` compara texto. `[ 10 = 10.0 ]` é falso e `[ 010 -eq 10 ]` é
verdadeiro.

**O `[[ ]]` do bash é melhor, e não é portável.** Faz globbing (`== pad*`),
aceita `&&` e `||` dentro, e não parte variáveis vazias. Num guião com shebang
`#!/bin/bash`, usa-se. Num com `#!/bin/sh`, não existe.

**Zero é êxito.** O código de saída `0` significa «correu bem»; qualquer outro é
erro. É o contrário da convenção de verdade do resto do mundo, e é por isso que
`if comando; then` quer dizer «se correu bem».

**O `$?` é o código do último comando** e perde-se depressa: guarda-se numa
variável se for preciso mais do que uma vez.

**`"$@"` não é `"$*"`.** Com `"$@"`, cada argumento continua um argumento —
mesmo os que têm espaços. Com `"$*"`, todos viram um texto só. Em 99% dos casos
quer-se `"$@"`.

**Uma função devolve um código, não um valor.** Para «devolver» texto,
imprime-se e quem chama captura com `$(funcao)`. O `return` só aceita um número
de 0 a 255.

**As variáveis são globais por omissão.** Dentro de uma função, `local x` é o
que evita que ela estrague uma variável de fora com o mesmo nome.

**O `while read -r linha` é a forma de percorrer linhas.** O `-r` impede que as
barras invertidas sejam interpretadas, e o `IFS=` antes impede que os espaços
das pontas sejam cortados: `while IFS= read -r linha; do`.

**Um `for` sobre `$(ls)` está errado.** Parte nomes com espaços e engasga-se com
nomes estranhos. O `for f in *.c` usa o globbing da shell e é seguro.

## exemplos

Um guião que valida os argumentos antes de fazer nada:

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

Percorrer os argumentos, e percorrer ficheiros:

    for arg in "$@"; do
        echo "argumento: $arg"
    done

    for f in *.c; do
        [ -e "$f" ] || continue        # a pasta pode não ter nenhum
        echo "$f: $(wc -l < "$f") linhas"
    done

Percorrer as linhas de um ficheiro, sem perder nada:

    while IFS= read -r linha; do
        echo "[$linha]"
    done < dados.txt

Uma função com valor por omissão e aritmética:

    saudar() {
        local nome="${1:-mundo}"
        echo "ola, $nome"
    }

    total=$(( $(wc -l < a.txt) + $(wc -l < b.txt) ))

Escolher entre vários casos:

    case "$1" in
        start)   arrancar ;;
        stop)    parar ;;
        restart) parar && arrancar ;;
        *)       echo "uso: $0 {start|stop|restart}" >&2; exit 1 ;;
    esac

Opções com `getopts`, como um programa de verdade:

    verboso=0
    while getopts "vn:" opcao; do
        case "$opcao" in
            v) verboso=1 ;;
            n) nome="$OPTARG" ;;
            *) exit 1 ;;
        esac
    done
    shift $((OPTIND - 1))

Expansões que poupam `sed` e `cut`:

    f="src/main.c"
    echo "${f##*/}"      # main.c      (basename)
    echo "${f%/*}"       # src         (dirname)
    echo "${f%.c}.o"     # src/main.o  (trocar a extensão)
    echo "${#f}"         # 12          (comprimento)

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `nome = "ana"` | comando `nome` não encontrado | `nome="ana"` |
| `rm $ficheiro` | parte nomes com espaços | `rm "$ficheiro"` |
| `[ $a = $b ]` com `$a` vazio | erro de sintaxe do `[` | `[ "$a" = "$b" ]` |
| `[ "$n" = 10 ]` para números | compara texto | `[ "$n" -eq 10 ]` |
| `if [$a = $b]` | sem espaços, `[` não é um comando | `if [ "$a" = "$b" ]` |
| `for f in $(ls)` | parte nomes, expande globs | `for f in *` |
| `funcao` que devolve texto com `return` | o `return` só leva números | `echo` e `$(funcao)` |
| `echo $?` depois de dois comandos | é o do segundo | guardar logo numa variável |
| `exit` sem código depois de um erro | sai com 0 e finge que correu bem | `exit 1` |

## ver também

- **guiões robustos** — `set -euo pipefail`, `trap`, `mktemp` e os sinais
- **variáveis de ambiente** — o que o guião herda e o que exporta
- **os filtros de texto da shell** — o que um guião encadeia
- **códigos de saída** — o `0` que quer dizer êxito, e o `$?`
- **Python: funções** — para quando o guião passa das cem linhas
