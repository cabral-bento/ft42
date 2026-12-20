# Portée et durée de vie des variables

## La portée : où le nom est visible

    void f(void)
    {
        int x;          visible seulement dans f
    }

    int g(void)
    {
        return (x);     erreur : x n'existe pas ici
    }

Une variable déclarée dans une fonction lui est **locale**. Deux fonctions
peuvent avoir des variables du même nom sans se toucher.

## La durée de vie : combien de temps la valeur existe

    void f(void)
    {
        int x = 1;
    }                   ici le x cesse d'exister

Une variable locale vit sur la **pile** (*stack*), et disparaît quand la fonction
se termine. Ça a une conséquence qui est la cause de vrais bugs :

    char *mauvais(void)
    {
        char buffer[10] = "salut";
        return (buffer);        ← renvoie une adresse qui n'est plus valide
    }

Le `buffer` cesse d'exister quand la fonction sort. L'adresse renvoyée pointe
vers de la mémoire qui sera réutilisée par l'appel suivant.

Le compilateur prévient avec `-Wall` :
`function returns address of local variable`.

Pour renvoyer de la mémoire qui survit à la fonction, il te faut le `malloc`.

## Non initialisée, elle contient des déchets

    int x;              ce qui était à cet endroit de la pile
    int y = 0;          zéro, garanti

Lire une variable locale non initialisée est un comportement indéfini. Les bugs
qui en viennent sont parmi les plus difficiles à trouver, parce que parfois les
déchets valent zéro et le programme a l'air de marcher.

La Norme de la 42 oblige à déclarer tout en haut de la fonction, et dans cette
structure l'habitude est de déclarer en haut et d'affecter juste en dessous :

    int     i;

    i = 0;

## static : la valeur survit

    int compter(void)
    {
        static int n = 0;

        n++;
        return (n);
    }

Une variable `static` dans une fonction est initialisée **une seule fois** et
garde sa valeur entre les appels. Appeler `compter()` trois fois renvoie 1, 2, 3.

Elle ne vit pas sur la pile : elle vit dans une zone qui dure tout le programme.
La portée reste locale — seule cette fonction la voit.

C'est ce que le `get_next_line` utilise pour se souvenir de ce qui restait de la
lecture précédente.

## static sur un fichier

    static int auxiliaire(int n)
    {
        return (n * 2);
    }

En dehors d'une fonction, `static` veut dire autre chose : la fonction ou la
variable n'est visible que **dans ce fichier**. Elle n'entre pas dans le `.o`
comme symbole public, et un autre fichier ne peut pas l'appeler.

C'est la façon d'avoir des fonctions auxiliaires qui ne polluent pas l'espace de
noms du projet — et la Norme de la 42 exige que les fonctions auxiliaires d'un
fichier soient `static`.

## Les blocs

    if (x)
    {
        int temp = 1;       n'existe qu'à l'intérieur de ces accolades
    }

Toute paire d'accolades crée une portée. Une variable déclarée dedans disparaît à
l'accolade fermante.
