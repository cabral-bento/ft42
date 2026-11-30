# Variables de shell et d'environnement

## Lire et définir

    nom=valeur          définir
    echo "$nom"         lire

**Pas d'espaces autour du `=`.** `nom = valeur` est lu comme la commande `nom`
avec deux arguments, et donne `command not found`. C'est l'erreur la plus
courante.

## Celles qui existent déjà

| variable | contient |
|---|---|
| `HOME` | ton dossier personnel |
| `USER` | ton nom d'utilisateur |
| `PWD` | le dossier courant |
| `PATH` | où le shell cherche les programmes |
| `SHELL` | quel shell tu utilises |

Pour les voir toutes : `env`.

## Mets toujours des guillemets

    echo "$nom"         correct
    echo $nom           risqué

Si la valeur contient des espaces, sans guillemets le shell la découpe en
plusieurs arguments. Avec un fichier appelé `mon propre fichier.txt` :

    f="mon propre fichier.txt"
    rm $f               essaie de supprimer trois fichiers : "mon", "propre", "fichier.txt"
    rm "$f"             supprime le bon fichier

C'est la source d'une quantité énorme de bugs dans les scripts, et la règle est
simple : **des guillemets doubles sur toutes les expansions de variables**,
toujours.

## Guillemets simples et doubles

| forme | développe les variables ? |
|---|---|
| `"$nom"` | oui |
| `'$nom'` | non — imprime littéralement `$nom` |

Les guillemets simples sont utiles quand tu veux que le `$` arrive intact à un
autre programme — dans un motif de `grep` ou un programme `awk`, par exemple.

## Les accolades

    $nom        marche
    ${nom}      aussi, et c'est obligatoire quand du texte suit

    f=rapport
    echo "$f_final"      cherche la variable « f_final » — vide
    echo "${f}_final"    imprime « rapport_final »

## Capturer la sortie d'une commande

    total=$(ls | wc -l)
    echo "Il y a $total fichiers"

`$(commande)` lance la commande et remplace l'expression par sa sortie. Ça
s'appelle la *substitution de commande*.

Les retours à la ligne de la fin sont enlevés, ce qui est normalement ce que tu
veux.

Tu verras l'ancienne forme `` `commande` `` dans les vieux scripts. Elle fait la
même chose, mais ne s'imbrique pas et se confond avec les guillemets. Utilise
`$( )`.

## L'arithmétique

    n=$((n + 1))
    moitie=$((total / 2))

`$(( ))` fait des calculs avec des **entiers**. Pour les décimaux il faut `bc` ou
`awk` — le shell n'a pas de virgule flottante.

## export et les processus fils

    nom=valeur          seul ce shell la voit
    export nom=valeur   les programmes qu'il lance la voient aussi

Sans `export`, la variable est locale au shell. Avec `export`, elle entre dans
l'**environnement** et est héritée par tout ce que tu lances à partir de là.

C'est pour ça qu'on parle de « variable d'environnement » : c'est la part qui
voyage vers les fils.
