# Makefile : les variables automatiques

## Les trois qui comptent

| variable | vaut |
|---|---|
| `$@` | le nom de la cible |
| `$<` | la première dépendance |
| `$^` | toutes les dépendances, sans répétitions |

Elles n'existent qu'**à l'intérieur d'une recette**.

## $@ — la cible

    $(NAME): $(OBJS)
    →   $(CC) $^ -o $@

`$@` vaut `programme`. Ça donne le même résultat que `$(NAME)`, et c'est mieux
pour deux raisons.

**Ça supprime la cause numéro un de relink.** Avec `-o $@`, il est impossible que
la cible s'appelle une chose et que la recette produise une autre.

**C'est la seule façon dans une règle de motif.** Une règle qui sert beaucoup de
cibles n'a pas de nom fixe à écrire.

## $< — la première dépendance

    main.o: main.c libft.h
    →   $(CC) $(CFLAGS) -c $< -o $@

`$<` vaut `main.c`. Le `libft.h` est dans la liste pour que le make sache quand
recompiler, mais il n'entre pas dans la ligne de compilation — et il ne doit pas :
un en-tête ne se compile pas.

**L'ordre des dépendances compte ici.** `main.o: libft.h main.c` compilerait
l'en-tête, ce qui donne une erreur. Le `.c` doit venir en premier.

## $^ — toutes

    $(NAME): $(OBJS)
    →   $(CC) $^ -o $@

`$^` se développe en la liste entière, séparée par des espaces, les doublons
enlevés.

**Attention :** si la règle d'édition de liens liste aussi des en-têtes comme
dépendances, le `$^` les inclut, et passer un `.h` au linker donne une erreur.
C'est pour ça que la règle d'édition de liens dépend de `$(OBJS)` et pas de
`$(SRCS)`.

## Les autres

| variable | vaut |
|---|---|
| `$+` | toutes les dépendances, **avec** les doublons |
| `$?` | seulement les dépendances plus récentes que la cible |
| `$*` | la partie que le `%` a capturée dans une règle de motif |

Le `$*` est utile quand tu as besoin du nom sans l'extension :

    %.o: %.c
    →   @echo Compilation de $*

## Pourquoi l'habitude vaut la peine

Écrire `-o $@` au lieu de `-o $(NAME)` n'économise rien aujourd'hui. Ça économise
quand tu passes aux règles de motif, où il n'y a pas d'alternative — et ça t'évite
d'avoir à réécrire toutes les recettes à ce moment-là.
