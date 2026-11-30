# La fonction main et le premier programme

## Le point d'entrée

    int main(void)
    {
        return (0);
    }

Tout programme en C commence au `main`. Le système l'appelle, et quand elle se
termine le programme s'arrête.

Ce n'est pas un nom choisi par convention : le *linker* cherche littéralement le
symbole `main`. Sans lui, tu reçois `undefined reference to main`.

## Ce que le return veut dire

Le nombre que le `main` renvoie est le **code de sortie** du programme. `0` veut
dire réussite ; tout le reste veut dire échec.

    $ ./programme
    $ echo $?
    0

C'est ce qui fait marcher `make && ./programme` : le `&&` ne lance le second que
si le premier a renvoyé zéro.

Par convention, les programmes utilisent des codes différents pour des problèmes
différents — `1` pour un mauvais usage, `2` pour un fichier manquant, par
exemple. Celui qui appelle le programme peut distinguer les cas.

## Les deux formes

    int main(void)                      sans arguments
    int main(int argc, char **argv)      avec les arguments de la ligne de commande

La seconde est le sujet de la page sur `argc` et `argv`.

Écrire `int main()` avec des parenthèses vides marche, mais `void` est explicite
et c'est ce que la Norme de la 42 attend.

## Le premier programme qui imprime

Avec la bibliothèque standard :

    #include <stdio.h>

    int main(void)
    {
        printf("salut\n");
        return (0);
    }

Dans les projets de la 42, souvent le `printf` n'est pas autorisé. On utilise le
`write` :

    #include <unistd.h>

    int main(void)
    {
        write(1, "salut\n", 6);
        return (0);
    }

Le `1` est le descripteur du stdout, et le `6` est le nombre d'octets — en
comptant le `\n`.

## Le \n n'est pas de la décoration

Sans lui, la sortie reste sur la même ligne que le prompt :

    $ ./programme
    salut$

Imprime toujours le retour à la ligne à la fin. C'est ce que font tous les
programmes de terminal, et c'est ce que les tests attendent.

## Compiler et lancer

    cc -Wall -Wextra -Werror main.c -o programme
    ./programme

Le `./` est obligatoire, parce que le shell ne cherche pas les programmes dans le
dossier courant.
