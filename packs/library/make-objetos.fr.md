# Makefile : compiler des objets séparés

## Deux étapes au lieu d'une

    cc -c main.c -o main.o      compile : le .c devient un .o
    cc main.o util.o -o prog    lie : les .o deviennent un exécutable

Le `-c` arrête la compilation à mi-chemin et produit un **fichier objet** : du
code machine avec des trous là où les fonctions d'autres fichiers devraient être.

L'édition de liens assemble les `.o`, remplit les trous, et produit l'exécutable.

## Pourquoi ça vaut la peine

Ça a l'air de travail en plus et c'est exactement le contraire.

Avec une cible unique qui compile tout d'un coup, changer une ligne recompile
**tous** les fichiers. Dans un projet de 40, ça fait 40 compilations pour un
changement.

Avec des objets séparés, le make ne recompile que le fichier qui a changé et relie.
C'est la différence entre une seconde et une demi-minute, multipliée par toutes les
fois où tu lances `make` dans une journée.

## La structure

    programme: main.o util.o
    →   cc main.o util.o -o programme

    main.o: main.c
    →   cc -Wall -Wextra -Werror -c main.c -o main.o

    util.o: util.c
    →   cc -Wall -Wextra -Werror -c util.c -o util.o

Le graphe a trois niveaux, et c'est ça qui permet la recompilation sélective.

## Chaque .o ne dépend que de son .c

C'est le point qu'on rate le plus souvent :

    main.o util.o: main.c util.c      FAUX

Ça dit « les deux objets dépendent des deux sources », ce qui est vrai au sens
large et inutile en pratique : toucher à un fichier recompile les deux.

## La liste dans une variable

    SRCS = main.c util.c
    OBJS = $(SRCS:.c=.o)

`$(VAR:ancien=nouveau)` substitue à la fin de chaque mot. L'`OBJS` devient dérivé,
et les deux listes ne peuvent plus se désaligner.

Ajouter un fichier au projet devient un mot dans le `SRCS`.

Pour les longues listes, la continuation avec `\` :

    SRCS = ft_strlen.c \
           ft_strdup.c \
           ft_split.c

La barre oblique inverse doit être le **dernier** caractère de la ligne. Un espace
après elle et le make cesse de la reconnaître.

## Les flags ne sont pas les mêmes aux deux étapes

L'édition de liens n'a pas besoin de `-Wall -Wextra -Werror` : ces flags sont pour
compiler du code, et à cette phase il n'y a plus de code à compiler. Ça ne fait pas
de mal de les laisser, mais ils ne servent à rien.

Les bibliothèques (`-lm`, `-lpthread`), en revanche, n'ont de sens qu'à l'édition
de liens, et elles doivent aller à la **fin** de la ligne.

## Une règle par objet, c'est répétitif

Avec 40 fichiers ça ferait 40 règles identiques. La règle de motif règle ça en deux
lignes.
