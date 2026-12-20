# Écrire un script shell

## Les trois étapes

Un script est un fichier avec des commandes dedans.

**1. L'écrire**, avec le shebang sur la première ligne :

    #!/bin/bash
    echo salut

**2. Lui donner le droit :**

    chmod +x lancer.sh

**3. Le lancer :**

    ./lancer.sh

## Le shebang

`#!/bin/bash` dit au système quel programme interprète le fichier. Les deux
caractères `#!` doivent être les **premiers** du fichier, sans espace devant.

Sans shebang, le comportement dépend de qui appelle le script. Mets-en toujours
un.

## Les arguments

| variable | est |
|---|---|
| `$0` | le nom du script lui-même |
| `$1`, `$2`, … | le premier, deuxième, … argument |
| `$#` | combien d'arguments ont été passés |
| `"$@"` | tous, chacun séparé |
| `"$*"` | tous, comme un seul mot |

Utilise `"$@"` presque toujours : il garde chaque argument intact, même avec des
espaces.

## Les conditions

    if [ -f "$1" ]; then
        echo existe
    else
        echo "n'existe pas"
    fi

**Les espaces à l'intérieur des crochets sont obligatoires.** `[` n'est pas de
la syntaxe : c'est une **commande**. `[ -f x ]` est la commande `[` avec les
arguments `-f`, `x` et `]`. C'est pour ça que `[-f "$1"]` donne
`command not found`, et c'est l'erreur la plus courante de ceux qui commencent à
écrire des scripts.

Les tests de fichiers :

| test | vrai quand |
|---|---|
| `-f f` | existe et est un fichier normal |
| `-d f` | existe et est un dossier |
| `-e f` | existe, quoi que ce soit |
| `-r`, `-w`, `-x` | est lisible, inscriptible, exécutable |

Les tests de texte et de nombres :

| test | compare |
|---|---|
| `[ "$a" = "$b" ]` | textes égaux |
| `[ "$a" -eq "$b" ]` | nombres égaux |
| `-lt -gt -le -ge -ne` | plus petit, plus grand, … |
| `[ -z "$a" ]` | vide |
| `[ -n "$a" ]` | non vide |

Et `fi` est `if` à l'envers. La même astuce revient ailleurs.

## Les boucles

    for n in 1 2 3 4 5; do
        echo "$n"
    done

La liste peut venir de beaucoup d'endroits : littérale, d'un motif
(`for f in *.txt`), d'une commande (`for n in $(seq 1 5)`), ou des arguments
(`for a in "$@"`).

Pour lire un fichier ligne par ligne :

    while IFS= read -r ligne; do
        echo "$ligne"
    done < fichier

Les trois détails ne sont pas de la décoration : `IFS=` empêche que les espaces
du début et de la fin soient coupés, `-r` empêche l'interprétation des barres
obliques inverses, et `done < fichier` alimente le `read` à chaque tour. Ça
s'écrit toujours comme ça.

## Les codes de sortie

Toute commande renvoie un nombre : `0` c'est la réussite, tout le reste c'est un
échec. Ça atterrit dans `$?`.

    commande && echo ok         lance le echo seulement si ça a réussi
    commande || echo echoue     lance le echo seulement si ça a échoué

Et dans ton script, `exit 1` termine avec une erreur.

## Trois habitudes qui font la différence

**Valide les arguments d'abord.** `[ "$#" -ne 1 ]` avant de toucher à `$1`.

**Les erreurs vont au stderr :** `echo "erreur : ..." >&2`. Comme ça, celui qui
redirige la sortie continue de voir les erreurs.

**Mets `set -euo pipefail` après le shebang.** Il s'arrête à la première erreur
(`-e`), refuse les variables non définies (`-u`), et détecte les échecs au milieu
d'un pipe (`-o pipefail`). Il transforme les échecs silencieux en échecs
visibles.
