# Makefile : variables et substitution

## Définir et utiliser

    NAME = programme
    CC = cc
    CFLAGS = -Wall -Wextra -Werror

    $(NAME): main.c
    →   $(CC) $(CFLAGS) main.c -o $(NAME)

La définition ne prend **pas** de tabulation. On la lit avec `$(NOM)`, et les
parenthèses sont obligatoires pour les noms de plus d'une lettre : `$NAME` se lit
comme `$(N)AME`.

Contrairement au shell, les espaces autour du `=` sont permis et habituels.

## Les noms conventionnels

| variable | à quoi elle sert |
|---|---|
| `NAME` | ce qui est produit |
| `CC` | le compilateur |
| `CFLAGS` | les flags de compilation (`-Wall`, `-I`, `-g`) |
| `LDFLAGS` | où chercher les bibliothèques (`-L`) |
| `LDLIBS` | quelles bibliothèques utiliser (`-lm`) |
| `SRCS` | les fichiers sources |
| `OBJS` | les objets |

Ça vaut la peine de les utiliser : les outils et les gens s'attendent à les
trouver.

## Les quatre opérateurs d'affectation

| opérateur | fait |
|---|---|
| `=` | affecte, en développant **tard** (quand elle est utilisée) |
| `:=` | affecte, en développant **tout de suite** |
| `?=` | affecte seulement si elle n'a pas encore de valeur |
| `+=` | ajoute à la valeur actuelle |

La différence entre `=` et `:=` mord quand une variable renvoie à une autre :

    A = 1
    B = $(A)
    A = 2           → $(B) vaut 2

    A = 1
    B := $(A)
    A = 2           → $(B) vaut toujours 1

En pratique, `=` sert pour presque tout. Le `:=` est utile quand la variable vient
d'une commande coûteuse et que tu ne veux pas qu'elle tourne plusieurs fois.

## La substitution de suffixe

    SRCS = a.c b.c c.c
    OBJS = $(SRCS:.c=.o)        → a.o b.o c.o

`$(VAR:ancien=nouveau)` substitue à la **fin** de chaque mot.

Pour changer aussi le chemin, la forme avec motif :

    OBJS = $(SRCS:%.c=obj/%.o)  → obj/a.o obj/b.o obj/c.o

Le `%` capture le nom et réapparaît de l'autre côté.

C'est ce qui permet de garder la liste des fichiers **à un seul endroit**. Deux
listes parallèles se désalignent toujours.

## += et les conditions

    CFLAGS = -Wall -Wextra -Werror
    CFLAGS += -I includes

Ça sépare les flags obligatoires de ceux propres au projet, ce qui rend clair ce
qu'on ne peut pas enlever.

Avec des conditionnelles :

    ifdef DEBUG
        CFLAGS += -g -fsanitize=address
        LDFLAGS += -fsanitize=address
    endif

Et alors `make DEBUG=1` compile avec les sanitizers. Remarque qu'ils doivent être
dans les flags de compilation **et** d'édition de liens.

Un avertissement : si tu changes de mode, fais `make re`. Le make compare les
dates des fichiers, pas les valeurs des variables, donc les anciens `.o` ne sont
pas recompilés juste parce que tu as changé un flag.

## La priorité

Du plus fort au plus faible :

1. `override` dans le Makefile
2. la ligne de commande (`make CFLAGS=...`)
3. le Makefile
4. l'environnement
5. les valeurs intégrées du make

Sans `override`, `make CFLAGS=` effface tes flags. Avec
`override CFLAGS += ...`, non.

## wildcard : commode et risqué

    SRCS = $(wildcard *.c)

Il découvre les sources au lieu que tu les listes. Le coût, c'est que **tu cesses
de contrôler ce qui entre dans la compilation** : un brouillon `test.c` oublié
entre dans le build, et un fichier manquant disparaît sans donner d'erreur.

Pour la 42, liste les sources à la main. Ça te donne une liste explicite de ce que
le projet contient, ce qui est exactement ce que tu veux à la défense.
