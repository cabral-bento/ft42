# Makefile : clean, fclean et re

## La convention de la 42

| cible | supprime |
|---|---|
| `clean` | les objets (`.o`) |
| `fclean` | les objets **et** la cible finale |
| `re` | tout, et reconstruit |

## clean

    clean:
    →   rm -f $(OBJS)

**Le `-f` compte.** Sans lui, le `rm` échoue quand le fichier n'existe pas, le make
voit une commande échouée et s'arrête avec une erreur. Et `make clean` deux fois de
suite est une chose parfaitement normale à faire.

Que le `clean` laisse l'exécutable a l'air étrange, mais ça a sa logique : ça sert
à libérer de la place ou à forcer une recompilation, tout en gardant un binaire qui
marche.

## fclean

    fclean: clean
    →   rm -f $(NAME)

Le `fclean` **dépend** du `clean`, donc le make lance le `clean` d'abord et le
`fclean` ne supprime que ce qui reste. Ça évite de répéter la liste des objets à
deux endroits — et les listes répétées se désalignent toujours.

Le `f` vient de *full*.

**Le test du fclean :** après `make && make fclean`, le `git status` doit être aussi
propre qu'il l'était avant. S'il reste quelque chose, le `fclean` est incomplet.

## re

    re: fclean all

Sans recette : les deux dépendances font le travail.

**Un avertissement qui vaut la peine d'être su.** Le make peut construire les
dépendances en parallèle (`make -j`), et dans ce cas c'est une course : le `all`
peut commencer avant que le `fclean` n'ait fini et supprimer ce qui venait d'être
construit.

Avec `make -j` ça casse de façon non déterministe — parfois ça marche, parfois non.
La version robuste force l'ordre :

    re:
    →   $(MAKE) fclean
    →   $(MAKE) all

Pour la 42, `re: fclean all` est accepté et c'est ce que presque tout le monde
écrit. Mais si un jour tu vois un `re` échouer de façon aléatoire, tu sais
pourquoi.

## N'oublie pas le bonus

Si le projet a une partie bonus avec ses propres sources, le `clean` doit supprimer
**les objets des deux listes** :

    clean:
    →   rm -f $(OBJS) $(BONUS_OBJS)

C'est un oubli courant : tu fais `make bonus`, puis `make clean`, et les `.o` du
bonus restent derrière.

## Et dans les sous-dossiers

Si le projet utilise un sous-projet, le `clean` et le `fclean` doivent y descendre :

    clean:
    →   rm -f $(OBJS)
    →   $(MAKE) -C libft clean

Sinon le `fclean` laisse le `libft.a` et les `.o` du libft derrière.

## Déclare-les comme .PHONY

Aucune de ces cibles ne produit un fichier portant son nom, et ça amène un problème
que le `.PHONY` règle.
