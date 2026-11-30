# Motifs et expansion dans le shell

## C'est le shell qui développe

    ls *.txt

Le shell regarde le dossier, trouve `a.txt` et `b.txt`, et lance en réalité
`ls a.txt b.txt`. **Le `ls` ne voit jamais l'astérisque.**

Ça s'appelle le *globbing*, et comprendre qui fait le travail explique tout le
reste.

## Les motifs

| motif | correspond à |
|---|---|
| `*` | n'importe quelle suite, y compris vide |
| `?` | exactement un caractère |
| `[abc]` | un parmi `a`, `b` ou `c` |
| `[0-9]` | un chiffre |
| `[a-z]` | une minuscule |
| `[!abc]` | n'importe lequel **sauf** ceux-là |

Ils se combinent : `log[0-9].txt` correspond à `log1.txt` mais pas à `log10.txt`
ni à `logA.txt`.

## Ce que `*` ne fait pas

**Il ne traverse pas les barres obliques.** `*.c` ne trouvera pas `src/a.c`. Pour
ça il te faut `*/*.c` ou `find`.

**Il ne voit pas les noms cachés.** `*` ne correspond pas aux noms qui commencent
par un point. C'est voulu : sinon `rm *` supprimerait tes réglages.

## Quand rien ne correspond

    $ ls *.xyz
    ls: cannot access '*.xyz': No such file or directory

Le shell n'a rien trouvé, alors il a laissé le `*.xyz` littéral et le `ls` s'est
plaint d'un fichier portant ce nom. Ce n'est pas une erreur du `ls` — c'est une
expansion qui n'avait rien à développer.

## C'est pour ça que find a besoin de guillemets

    find . -name '*.txt'       correct
    find . -name *.txt         risqué

Dans le second cas le shell développe le `*.txt` **avant** que le `find` ne le
reçoive, et le `find` se retrouve avec une liste de noms au lieu d'un motif.
Parfois ça marche par hasard ; presque toujours non.

La règle : quand tu veux que le programme reçoive l'astérisque, mets des
guillemets.

## Les accolades — une expansion sans regarder le disque

    echo {a,b,c}.txt        a.txt b.txt c.txt
    echo fichier{1..5}      fichier1 fichier2 ... fichier5
    mkdir -p projet/{src,include,obj}

Les accolades sont différentes du `*` : elles **ne vérifient pas si les fichiers
existent**. Elles génèrent du texte. C'est pour ça qu'elles servent à créer des
choses, alors que le `*` ne sert qu'à en trouver.

## Vérifier avant de supprimer

Avant un `rm` avec un motif, lance le même motif avec `ls` :

    ls *.tmp        regarde ce qui est sorti
    rm *.tmp        seulement ensuite

Ça coûte deux secondes et ça évite le genre d'erreur qui n'a pas de retour.
