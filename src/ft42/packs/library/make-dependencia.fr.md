# Makefile : dépendances et dates des fichiers

## L'idée centrale du make

    programme: main.c
    →   cc -Wall -Wextra -Werror main.c -o programme

Ce qui vient après les deux-points, ce sont les **dépendances** : les fichiers dont
la cible est faite.

Avec ça, le make compare les **dates de modification**. Si `programme` existe et
est plus récent que `main.c`, il n'y a rien à faire :

    make: 'programme' is up to date.

C'est **l'**idée du make. Tout le reste est du détail.

## Deux règles qui en découlent

**Le nom de la cible doit être le fichier que la recette crée.** Sinon le make ne
le trouve pas pour comparer la date, et recompile chaque fois.

    prog: main.c
    →   cc main.c -o programme     ← crée « programme », pas « prog »

Le make cherche un fichier appelé `prog`, ne le trouve jamais, et refait le travail
à chaque exécution. Ça s'appelle le *relink*.

**Lancer `make` deux fois de suite ne doit rien faire.** C'est le test le plus
simple d'un Makefile correct, et c'est un motif de recalage à la défense quand ça
ne tient pas.

## Sans dépendances, la cible ne se met jamais à jour

    programme:
    →   cc main.c -o programme

Ça ne fait **pas** de relink : une cible sans dépendances n'est construite que si
le fichier n'existe pas.

Mais ça a un problème pire, parce qu'il est silencieux : tu touches au `main.c`, tu
lances `make`, et il ne fait rien. Il a compilé la première fois et ensuite il
ignore tous tes changements.

## Les dépendances en chaîne

    programme: main.o util.o
    main.o: main.c
    util.o: util.c

Le make construit un **graphe** et le parcourt de bas en haut :

    programme  ←  main.o  ←  main.c
               ←  util.o  ←  util.c

Tu déclares les relations ; c'est lui qui découvre l'ordre d'exécution. C'est pour
ça que l'ordre des règles dans le fichier n'importe pas — seule la première, qui
est la cible par défaut.

## Une cible peut dépendre d'une autre cible

    rapport.txt: donnees.txt
    donnees.txt:
    →   echo 1 > donnees.txt

Le `donnees.txt` est construit d'abord, même s'il apparaît plus loin dans le
fichier.

## Quand la dépendance n'existe pas

    make: *** No rule to make target 'manque.c', needed by 'programme'.  Stop.

Le make s'arrête avec une erreur, ce qui est le bon comportement : mieux vaut
échouer que construire sur quelque chose d'incomplet.

Le message est l'un des plus utiles du make, parce qu'il dit les deux choses — ce
qui manque et qui en a besoin. Dans un gros projet, c'est presque toujours un nom
mal écrit dans la liste des sources.

## Un fichier manquant compte comme ancien

Le make traite un fichier qui n'existe pas comme infiniment ancien : il doit être
construit. Mais **seulement celui-là**.

Supprime un `.o` au hasard, lance `make`, et vérifie que seul celui-là revient.
S'ils reviennent tous, tu as des dépendances en trop quelque part.
