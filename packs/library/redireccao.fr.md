# Rediriger l'entrée et la sortie

## Les trois canaux

Tout programme naît avec trois canaux ouverts :

| numéro | nom | à quoi il sert |
|---|---|---|
| 0 | stdin | l'entrée |
| 1 | stdout | les résultats |
| 2 | stderr | les messages d'erreur |

Par défaut, le 0 est branché au clavier et le 1 et le 2 à l'écran. Rediriger,
c'est les brancher sur autre chose.

## Les opérateurs

| opérateur | fait |
|---|---|
| `>` | envoie le stdout vers un fichier, en **effaçant** ce qui y était |
| `>>` | envoie le stdout à la fin du fichier |
| `<` | lit le stdin depuis un fichier |
| `2>` | envoie le stderr vers un fichier |
| `2>&1` | envoie le stderr là où va le stdout |

## `>` efface, `>>` ajoute

    echo ligne1 > f.txt      f.txt a une ligne
    echo ligne2 > f.txt      f.txt a une ligne (la première est perdue)
    echo ligne3 >> f.txt     f.txt a deux lignes

Le `>` tronque le fichier à zéro octet **avant** d'écrire. C'est la cause de
beaucoup de travail perdu.

Une habitude utile : pendant que tu construis une commande avec `>`, lance-la
d'abord sans aucune redirection et regarde à l'écran ce qui allait être écrit.

## `<` et la différence qui compte

    cat f.txt       le cat reçoit un nom et ouvre le fichier lui-même
    cat < f.txt     le shell ouvre le fichier et le livre déjà ouvert

Le résultat a l'air pareil, mais la mécanique non — et ça explique une chose qui
embrouille :

    wc -l f.txt       imprime « 3 f.txt »
    wc -l < f.txt     imprime « 3 »

Quand tu donnes le nom, le `wc` connaît le nom et le montre, parce qu'il peut
être en train de compter plusieurs fichiers. Avec `<`, il reçoit un canal anonyme
et n'a pas de nom à montrer.

La forme avec `<` marche avec n'importe quelle commande qui lit le stdin, même
celles qui n'acceptent pas de noms de fichiers — le `tr`, par exemple.

## Séparer les erreurs

    cat existe.txt existepas.txt 2> erreurs.txt

Le contenu va à l'écran ; le message d'erreur va dans le fichier.

La séparation existe pour une raison pratique : **dans un pipe, seul le stdout
voyage**. Ainsi tu traites les résultats sans que les messages d'erreur s'y
mélangent, et tu continues à les voir.

Pour mettre les deux au même endroit :

    commande > tout.txt 2>&1

**L'ordre compte.** `2>&1` veut dire « envoie le canal 2 là où le canal 1 va **en
ce moment** », donc il doit venir après le `> tout.txt`. À l'envers, les erreurs
iraient encore à l'écran.

## /dev/null — le trou noir

    commande 2> /dev/null

`/dev/null` jette tout ce qu'il reçoit. C'est la façon de faire taire les erreurs
sans créer de fichiers.

Utilise-le avec jugement. Faire taire les erreurs, c'est cacher de
l'information, et quand un script ne marche pas et ne dit pas pourquoi, c'est
d'habitude parce que quelqu'un a mis un `2> /dev/null` là où il ne fallait pas.
