# Makefile : un projet entier

## Le modèle

    NAME = programme
    CC = cc
    CFLAGS = -Wall -Wextra -Werror
    SRCS = main.c a.c b.c
    OBJS = $(SRCS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS)
    →   $(CC) $(OBJS) -o $@

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

    clean:
    →   rm -f $(OBJS)

    fclean: clean
    →   rm -f $(NAME)

    re: fclean all

    .PHONY: all clean fclean re

Vingt lignes. Change le `NAME`, le `SRCS`, et la ligne d'édition de liens — et ça
sert pour n'importe quel projet du cursus.

## Pour une bibliothèque

Seule la ligne de la cible change :

    $(NAME): $(OBJS)
    →   ar rcs $(NAME) $(OBJS)

Avec `NAME = libft.a`. Le `ar` est l'archiveur : `r` insère, `c` crée sans
prévenir, `s` écrit l'index des symboles dont le linker a besoin.

Un `.a` n'est qu'un conteneur de `.o`. Tu vois le contenu avec `ar -t` et les
symboles avec `nm`.

## La liste de vérification avant de rendre

| vérification | comment |
|---|---|
| compile avec les bons flags | `-Wall -Wextra -Werror` présents |
| ne fait pas de relink | `make && make` — la seconde fois ne fait rien |
| `clean` supprime les objets | `make clean && ls *.o` ne donne rien |
| `fclean` nettoie tout | `make && make fclean && git status` propre |
| `re` marche | reconstruit de zéro |
| `.PHONY` déclaré | `all clean fclean re` et `bonus` s'il y en a |
| sous-dossiers | `clean` et `fclean` y descendent |
| sources | listées à la main, sans `wildcard` |

Si ça passe, le Makefile ne sera pas un problème à la défense.

## Les trois causes de relink

**1. Le nom de la cible n'est pas le fichier que la recette crée.** Utilise
toujours `-o $@`.

**2. Une dépendance qui est refaite chaque fois.** Une cible `.PHONY` comme
dépendance d'un fichier : un phony n'est jamais à jour, donc le fichier non plus.

**3. Un dossier comme dépendance.** La date d'un dossier change dès que quelque
chose y est écrit. Utilise le `|` pour en faire une dépendance d'ordre seulement.

## Deux cibles dans le même Makefile

    all: programme

    programme: main.o commun.o
    →   $(CC) $^ -o $@

    test: test.o commun.o
    →   $(CC) $^ -o $@

Le `commun.o` est dépendance des deux et n'est compilé **qu'une seule fois** : le
make construit chaque cible au maximum une fois par exécution.

Le `test` en dehors du `all` est voulu : `make` construit le projet, et celui qui
veut les tests demande `make test`. S'il était dans le `all`, la moulinette
compilerait tes tests.

C'est comme ça que marche le `bonus` : une seconde cible, en dehors du `all`.

## Quand une recette échoue

Le make s'arrête à la première recette qui échoue et sort avec un code différent
de zéro. Les objets déjà construits restent — le build reste à mi-chemin, et
relancer `make` continue d'où il s'était arrêté.

Ça veut dire que la présence de quelques `.o` ne veut pas dire que le build s'est
bien passé.

Le `make -k` continue malgré les erreurs, pour voir tous les fichiers à problème
d'un coup. Utile après un gros changement.

## Les dépendances automatiques

    CFLAGS = -Wall -Wextra -Werror -MMD
    DEPS = $(OBJS:.o=.d)
    ...
    -include $(DEPS)

Le `-MMD` fait écrire au compilateur, à côté de chaque `.o`, un `.d` avec les
**vraies** dépendances d'en-têtes. Le `-include` amène ces règles dans le
Makefile.

Le trait d'union est essentiel : à la première compilation les `.d` n'existent pas
encore, et sans lui le make échouerait.

C'est la différence entre recompiler tout quand tu touches à n'importe quel
en-tête et ne recompiler que ce qui l'inclut vraiment. Et il n'y a pas de risque
d'oublier de déclarer un en-tête.
