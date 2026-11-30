# Chercher du texte et des fichiers

## Deux commandes, deux questions différentes

    grep    cherche DANS les fichiers
    find    cherche des fichiers

C'est la distinction qui embrouille le plus au début. « Où est le mot TODO ? »
c'est `grep`. « Où est le fichier main.c ? » c'est `find`.

## grep

    grep motif fichier
    ls | grep .txt

Imprime les lignes qui correspondent.

Les options qui valent la peine d'être sues par cœur :

| option | fait |
|---|---|
| `-i` | ignore majuscules et minuscules |
| `-v` | inverse : montre ce qui ne correspond **pas** |
| `-n` | montre le numéro de ligne |
| `-c` | compte au lieu de montrer |
| `-w` | mots entiers seulement |
| `-r` | descend dans les sous-dossiers |

La combinaison de tous les jours :

    grep -rn TODO .

cherche dans tout à partir d'ici et montre fichier et ligne, pour que tu puisses
sauter directement là.

## Les expressions régulières, le minimum

| symbole | veut dire |
|---|---|
| `^` | début de ligne |
| `$` | fin de ligne |
| `.` | n'importe quel caractère |
| `*` | zéro ou plus du précédent |
| `[abc]` | un parmi ceux-là |

    grep -v '^#' config.txt

montre les lignes qui ne **commencent** pas par `#`. Sans le `^`, ça cacherait
aussi `port=80 # commentaire`, qui est de la configuration et pas un
commentaire.

**Mets le motif entre guillemets simples.** Sinon le shell essaie d'interpréter
les symboles avant que le `grep` ne les voie.

## find

    find . -name '*.txt'
    find . -type d
    find /tmp -size +1M

La forme est `find <où> <conditions>`.

| condition | filtre |
|---|---|
| `-name 'motif'` | par le nom |
| `-type f` / `-type d` | fichiers / dossiers |
| `-size +1M` | plus grands qu'1 Mo |
| `-mtime -7` | modifiés dans les 7 derniers jours |
| `-empty` | vides |

L'ordre dans lequel le `find` parcourt l'arbre n'est pas garanti. Quand tu as
besoin d'un résultat prévisible, ajoute `| sort`.

## Mettre les deux ensemble

    find . -name '*.c' | xargs grep -n TODO

Le `xargs` transforme des lignes de l'entrée en arguments d'une commande. Il
règle le désaccord entre les commandes qui lisent le stdin et celles qui
n'acceptent que des arguments.

Avec des noms qui peuvent contenir des espaces, la forme sûre utilise l'octet
zéro comme séparateur :

    find . -name '*.c' -print0 | xargs -0 grep -n TODO
