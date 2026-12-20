# Makefile : une cible et sa recette

## La forme

    cible: dependances
    <TAB>recette

Un Makefile est une liste de cibles. Chacune dit **quoi produire**, **de quoi
c'est fait**, et **comment ça se fait**.

    programme: main.c
    →   cc -Wall -Wextra -Werror main.c -o programme

(le `→` est une tabulation)

## La tabulation n'est pas négociable

Toute recette commence par une **tabulation**, jamais par des espaces. Si tu
utilises des espaces :

    Makefile:2: *** missing separator.  Stop.

Le message ne dit rien sur les tabulations, et c'est pour ça que cette erreur
coûte si cher à ceux qui débutent. C'est la règle la plus ancienne et la plus
surprenante du make, et elle vient de 1976 — l'auteur a reconnu plus tard que
c'était une erreur de conception, mais il y avait déjà trop d'utilisateurs pour la
changer.

Les définitions de variables, en revanche, ne prennent **pas** de tabulation. Les
tabulations sont seulement pour les recettes.

## La première cible est celle qui tourne par défaut

`make` sans argument lance la **première cible du fichier**. Il n'y a rien de
spécial dans un nom.

C'est pour ça que pratiquement tous les Makefiles commencent par `all` : non parce
que `all` est magique, mais parce qu'il est en premier. Si tu mets `clean` devant,
`make` tout seul se met à nettoyer.

Règle pratique : mets toujours la cible qui construit le projet en premier.

## Une cible peut n'avoir aucune recette

    all: programme

Parfaitement valide : le travail de cette cible est seulement de rassembler des
dépendances. Le make construit le `programme` et considère le `all` fait.

## Une cible peut n'avoir aucune dépendance

    clean:
    →   rm -f *.o

Valide aussi. Mais ça a une conséquence : une cible sans dépendances n'est
construite **que si le fichier portant son nom n'existe pas**. C'est ce qui rend
le `.PHONY` nécessaire.

## Plusieurs lignes de recette

    $(NAME): $(OBJS)
    →   @echo Compilation de $@
    →   @$(CC) $^ -o $@

Chaque ligne tourne dans un **shell séparé**. Ça a une conséquence importante :

    →   cd autre_dossier
    →   pwd                 toujours dans le dossier d'origine

Pour les enchaîner, réunis-les avec `&&` sur la même ligne.

## @ et -

Un `@` en début de ligne cache la commande (elle tourne, mais n'apparaît pas). Un
`-` dit au make de continuer même si la commande échoue.

    →   @echo compilation
    →   -rm -f fichier_qui_nexiste_peut_etre_pas

Utilise le `@` avec jugement : un Makefile qui fait tout taire te laisse sans
savoir avec quels flags il a compilé quand quelque chose va mal.
