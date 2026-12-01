# Les scripts shell

## ce que c'est

Un script est un fichier avec des commandes — et dès qu'il a une condition ou
une boucle, c'est un programme. Le shell est un langage de programmation
étrange : tout est du texte, tout est une commande, et l'espace est
significatif.

## comment on l'écrit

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

## comment ça marche

**L'affectation ne prend pas d'espaces.** `nome = "ana"` est une commande
appelée `nome` avec deux arguments. `nome="ana"` est une affectation. Le shell
ne prévient pas.

**Toute expansion de variable va entre guillemets doubles.** Sans eux, le shell
découpe la valeur sur les espaces et développe les globs : un fichier appelé
`o meu.txt` dans `rm $f` fait deux fichiers, et un `*` dans la variable supprime
le dossier. La règle est mécanique : `"$var"`, toujours, sans réfléchir.

**Le `[` est une commande, pas de la syntaxe.** D'où les espaces
obligatoires : `[ "$a" = "$b" ]`, avec un espace après le `[` et avant le `]`.
Sans eux, le shell cherche un programme appelé `["$a"`.

**Les nombres et le texte se comparent avec des opérateurs différents.** Le
`-eq` compare des nombres, le `=` compare du texte. `[ 10 = 10.0 ]` est faux et
`[ 010 -eq 10 ]` est vrai.

**Le `[[ ]]` du bash est meilleur, et n'est pas portable.** Il fait du globbing
(`== pad*`), accepte `&&` et `||` dedans, et ne casse pas sur une variable vide.
Dans un script avec `#!/bin/bash`, on l'utilise. Dans un `#!/bin/sh`, il
n'existe pas.

**Zéro vaut succès.** Le code de sortie `0` veut dire « ça s'est bien passé » ;
tout le reste est une erreur. C'est l'inverse de la convention de vérité du
reste du monde, et c'est pourquoi `if comando; then` veut dire « si ça a
marché ».

**Le `$?` est le code de la dernière commande** et il se perd vite : on le range
dans une variable s'il faut le relire.

**`"$@"` n'est pas `"$*"`.** Avec `"$@"`, chaque argument reste un argument —
même ceux qui ont des espaces. Avec `"$*"`, ils deviennent tous un seul texte.
Dans 99 % des cas on veut `"$@"`.

**Une fonction renvoie un code, pas une valeur.** Pour « renvoyer » du texte, on
l'affiche et l'appelant le capture avec `$(funcao)`. Le `return` n'accepte qu'un
nombre de 0 à 255.

**Les variables sont globales par défaut.** Dans une fonction, `local x` est ce
qui l'empêche d'écraser une variable extérieure du même nom.

**Le `while read -r linha` est la façon de parcourir des lignes.** Le `-r`
empêche l'interprétation des barres obliques inverses, et le `IFS=` devant
empêche la coupe des espaces des extrémités : `while IFS= read -r linha; do`.

**Un `for` sur `$(ls)` est faux.** Il découpe les noms avec espaces et
s'étrangle sur les noms étranges. Le `for f in *.c` utilise le globbing du shell
et il est sûr.

## exemples

Un script qui valide ses arguments avant de rien faire :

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

Parcourir les arguments, et parcourir des fichiers :

    for arg in "$@"; do
        echo "argumento: $arg"
    done

    for f in *.c; do
        [ -e "$f" ] || continue        # a pasta pode não ter nenhum
        echo "$f: $(wc -l < "$f") linhas"
    done

Parcourir les lignes d'un fichier sans rien perdre :

    while IFS= read -r linha; do
        echo "[$linha]"
    done < dados.txt

Une fonction avec une valeur par défaut, et de l'arithmétique :

    saudar() {
        local nome="${1:-mundo}"
        echo "ola, $nome"
    }

    total=$(( $(wc -l < a.txt) + $(wc -l < b.txt) ))

Choisir entre plusieurs cas :

    case "$1" in
        start)   arrancar ;;
        stop)    parar ;;
        restart) parar && arrancar ;;
        *)       echo "uso: $0 {start|stop|restart}" >&2; exit 1 ;;
    esac

Des options avec `getopts`, comme un vrai programme :

    verboso=0
    while getopts "vn:" opcao; do
        case "$opcao" in
            v) verboso=1 ;;
            n) nome="$OPTARG" ;;
            *) exit 1 ;;
        esac
    done
    shift $((OPTIND - 1))

Des expansions qui épargnent un `sed` et un `cut` :

    f="src/main.c"
    echo "${f##*/}"      # main.c      (basename)
    echo "${f%/*}"       # src         (dirname)
    echo "${f%.c}.o"     # src/main.o  (trocar a extensão)
    echo "${#f}"         # 12          (comprimento)

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `nome = "ana"` | commande `nome` introuvable | `nome="ana"` |
| `rm $ficheiro` | casse les noms avec espaces | `rm "$ficheiro"` |
| `[ $a = $b ]` avec `$a` vide | erreur de syntaxe du `[` | `[ "$a" = "$b" ]` |
| `[ "$n" = 10 ]` pour des nombres | compare du texte | `[ "$n" -eq 10 ]` |
| `if [$a = $b]` | sans espaces, le `[` n'est pas une commande | `if [ "$a" = "$b" ]` |
| `for f in $(ls)` | découpe les noms, développe les globs | `for f in *` |
| une fonction qui renvoie du texte avec `return` | le `return` ne prend que des nombres | `echo` et `$(funcao)` |
| `echo $?` après deux commandes | c'est celui de la seconde | le ranger tout de suite |
| `exit` sans code après une erreur | sort avec 0 et fait comme si tout allait bien | `exit 1` |

## voir aussi

- **les scripts robustes** — `set -euo pipefail`, `trap`, `mktemp` et les signaux
- **les variables d'environnement** — ce que le script hérite et ce qu'il exporte
- **les filtres de texte du shell** — ce qu'un script enchaîne
- **les codes de sortie** — le `0` qui veut dire succès, et le `$?`
- **Python : fonctions** — pour quand le script dépasse la centaine de lignes
