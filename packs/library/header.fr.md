# Les fichiers d'en-tête et les gardes d'inclusion

## À quoi ils servent

Un `.h` garde les **déclarations** que plusieurs `.c` ont besoin de partager :
prototypes de fonctions, `typedef`, `struct`, macros.

    /* libft.h */
    #ifndef LIBFT_H
    # define LIBFT_H

    # include <stddef.h>

    size_t  ft_strlen(const char *s);
    char    *ft_strdup(const char *s);

    #endif

## Le #include est une copie littérale

Le préprocesseur remplace la ligne `#include "libft.h"` par le **contenu entier**
du fichier. Ce n'est pas un import intelligent : c'est du copier-coller.

    #include "libft.h"      cherche à côté du .c, et dans les dossiers du -I
    #include <stdio.h>      cherche dans les dossiers du système

Les guillemets sont pour tes fichiers ; les chevrons pour ceux du système.

## La garde d'inclusion

    #ifndef LIBFT_H
    # define LIBFT_H
    ...
    #endif

Ça se lit : « si `LIBFT_H` n'est pas encore défini, définis-le et inclus ceci ».

**Pourquoi elle est nécessaire :** si deux fichiers incluent le même en-tête, le
contenu apparaît deux fois. Un prototype répété est inoffensif, mais une `struct`
ou un `typedef` répété est une erreur de compilation :

    error: redefinition of 'struct s_list'

La garde garantit que le contenu n'entre qu'une fois, peu importe combien de fois
il est inclus.

Le nom de la macro est par convention celui du fichier en majuscules avec `_H`. Il
doit être **unique** dans le projet : deux gardes du même nom font que le second
en-tête est silencieusement ignoré, et l'erreur qui s'ensuit
(`undefined reference`) ne pointe pas vers la cause.

## L'espace après le dièse

    #ifndef LIBFT_H
    # define LIBFT_H
    # include <stddef.h>
    #endif

La Norme de la 42 exige que les directives à l'intérieur d'un bloc conditionnel
soient indentées d'un espace après le `#`. Le `#ifndef` et le `#endif` restent en
colonne zéro.

Ce n'est pas cosmétique pour le norminette : c'est une règle vérifiée.

## Ce qui va dans le .h et ce qui n'y va pas

**Y va :** les prototypes, les `typedef`, les `struct`, les macros, les `#include`
du système dont l'en-tête lui-même a besoin.

**N'y va pas :** les définitions de fonctions, ni les variables globales. Si le
corps d'une fonction est dans un `.h` inclus par deux `.c`, le *linker* voit la
fonction deux fois et donne `multiple definition of`.

## L'en-tête comme dépendance du Makefile

Le make ne lit pas ton code : il ne sait rien des `#include`. Si tu ne déclares pas
l'en-tête dans les dépendances, tu changes une signature et tu te retrouves avec
des objets compilés contre l'ancienne version.

    %.o: %.c libft.h
            $(CC) $(CFLAGS) -c $< -o $@

La solution automatique est le `-MMD`, qui fait générer au compilateur la vraie
liste des dépendances.
