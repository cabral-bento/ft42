# Relier des commandes avec des pipes

## L'idée la plus importante du shell

    ls | wc -l

La barre verticale relie la sortie d'une commande à l'entrée de la suivante. Les
deux tournent en même temps et aucun fichier n'est créé.

C'est ce qui rend le shell puissant : chaque commande fait une chose simple, et
les pipes les combinent. Au lieu d'un programme géant qui fait tout, tu enchaînes
des petits qui font peu.

## Comment se lit un pipeline

    grep ERREUR journal.txt | cut -d' ' -f1 | sort | uniq -c | sort -rn | head -3

Ça se lit de gauche à droite, comme une chaîne de montage :

1. `grep ERREUR` — ne garder que les lignes qui comptent
2. `cut -d' ' -f1` — extraire le premier champ
3. `sort` — rassembler les identiques
4. `uniq -c` — compter chaque groupe
5. `sort -rn` — trier par le compte, le plus grand d'abord
6. `head -3` — garder les trois premiers

## Comment se construit un pipeline

**Par morceaux.** Lance la première commande et regarde le résultat. Ajoute la
deuxième et regarde encore. Seulement ensuite la troisième.

Écrire six commandes d'un coup et essayer de deviner ce qui ne va pas est bien
plus difficile qu'il n'y paraît, et c'est l'erreur la plus courante de ceux qui
débutent.

## Les commandes qui se combinent bien

| commande | fait |
|---|---|
| `grep` | filtre des lignes |
| `sort` | trie |
| `uniq` | enlève les doublons **consécutifs** |
| `wc -l` | compte les lignes |
| `head` / `tail` | les premières / dernières |
| `cut` | extrait des colonnes par séparateur |
| `tr` | remplace ou supprime des caractères |
| `sed` | substitue du texte |
| `awk` | travaille avec des champs |

## La recette que tu utiliseras toujours

    sort f | uniq -c | sort -rn

« ce qui apparaît le plus souvent ». Le `sort` rassemble les identiques parce que
le `uniq` ne voit que les doublons consécutifs ; le `uniq -c` compte ; le
`sort -rn` trie par le compte.

Le `-n` est indispensable : sans lui le tri est alphabétique et `9` vient après
`10`.

## Seul le stdout voyage

Un pipe relie le **stdout** au stdin. Le stderr continue d'aller à l'écran.

C'est voulu et utile : les messages d'erreur ne contaminent pas les données que
tu traites. Si tu veux qu'ils voyagent aussi :

    commande 2>&1 | grep quelquechose

## Les programmes s'adaptent

Le `ls` imprime en colonnes quand il parle à un terminal et un nom par ligne
quand il parle à un pipe. Ce n'est pas magique : les programmes savent si leur
sortie est un terminal, et beaucoup changent de format.

C'est pour ça que `ls | wc -l` donne le bon nombre de fichiers.
