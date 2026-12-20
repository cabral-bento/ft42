# Makefile : .PHONY et les cibles qui ne sont pas des fichiers

## Le problème

Le make traite les cibles comme des fichiers. S'il existe un fichier appelé
`clean` et que la cible `clean` n'a pas de dépendances, le make conclut qu'elle est
à jour :

    $ make clean
    make: 'clean' is up to date.

Et la recette **ne tourne pas**. La personne reste à regarder l'écran sans rien
comprendre.

Ça a l'air absurde jusqu'à ce que ça arrive : un fichier `clean` oublié, un dossier
appelé `all`, un `test` resté d'un brouillon.

## La solution

    .PHONY: all clean fclean re

`.PHONY` est une cible spéciale. Elle dit au make : ces noms ne sont pas des
fichiers, donc ne compare jamais les dates — lance toujours la recette.

## Lesquelles déclarer

Toutes celles qui **ne produisent pas** un fichier portant leur nom. À la 42 ce
sont toujours celles-là :

    .PHONY: all clean fclean re bonus

Et lesquelles **ne pas** déclarer : `$(NAME)`, `main.o`, `programme`. Ceux-là sont
de vrais fichiers, et c'est justement de leurs dates que le make a besoin pour
éviter du travail.

Déclarer un fichier comme `.PHONY` le force à être reconstruit chaque fois — c'est
donc causer un relink exprès.

## Le relink qui vient de là

Une cible phony n'est **jamais à jour**. Donc si un fichier dépend d'une cible
phony, ce fichier est aussi toujours refait :

    $(NAME): $(OBJS) all        ← ne fais jamais ça

Règle : **ne mets jamais une cible phony comme dépendance d'un fichier.**

## Quand tu as vraiment besoin d'un phony comme dépendance

Ça arrive avec les sous-projets : tu veux appeler le make du sous-dossier chaque
fois (pour qu'il décide s'il y a du travail), mais tu ne veux pas relier chaque
fois.

La solution est la dépendance **d'ordre seulement**, avec `|` :

    $(LIBFT): | libft_build

    libft_build:
    →   @$(MAKE) -C libft

    .PHONY: libft_build

Le `|` dit : construis ça d'abord, mais **ne compare pas sa date** pour décider si
je refais la cible. Le make lance le `libft_build`, et la décision de relier
continue de ne dépendre que de la vraie date du `.a`.

La même technique sert pour les dossiers :

    obj/%.o: %.c | obj

Sans le `|`, la date du dossier — qui change dès que quelque chose y est écrit —
provoquait des recompilations.

C'est l'une des parties les moins connues du make et l'une des plus utiles.

## Où la mettre

Par convention, à la fin du Makefile, sur une seule ligne. La position n'importe
pas au make.
