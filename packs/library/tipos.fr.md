# Types et variables en C

## Déclarer

    int     nombre;
    char    lettre;
    double  decimal;

En C, une variable doit être **déclarée** avant d'être utilisée, et son type est
fixe. Contrairement au shell ou à Python, on ne peut pas garder du texte dans une
variable déclarée comme `int`.

## Les types que tu utiliseras

| type | garde | taille typique |
|---|---|---|
| `char` | un caractère, ou un petit nombre | 1 octet |
| `int` | un nombre entier | 4 octets |
| `unsigned int` | entier sans signe (positifs seulement) | 4 octets |
| `long` | un entier plus grand | 8 octets |
| `size_t` | une taille ou un indice, jamais négatif | 8 octets |
| `double` | un nombre avec des décimales | 8 octets |

Le `size_t` est le bon type pour compter des choses et indexer. C'est ce que le
`strlen` renvoie et ce que le `malloc` reçoit. Utiliser `int` pour une taille
marche jusqu'à ce que la taille dépasse deux milliards — et après, non.

## Les limites comptent

Un `int` de 4 octets va de **-2 147 483 648** à **2 147 483 647**.

Ce n'est pas une anecdote : c'est l'origine de vrais bugs. Ajouter 1 au maximum
ne donne pas le maximum plus un — ça donne le minimum. Ça s'appelle
*l'overflow*, et en C avec des types signés c'est un comportement indéfini.

Le `ft_atoi` du libft doit gérer ça, et `INT_MIN` est le cas que presque tout le
monde rate : `-INT_MIN` ne tient pas dans un `int`.

## char est un nombre

    char c = 'A';
    printf("%d\n", c);     imprime 65

Un `char` garde un petit nombre, et la table ASCII dit quel nombre correspond à
quel caractère. C'est pour ça que ceci marche :

    char majuscule = minuscule - 32;

et c'est pour ça que `'0'` n'est pas `0` : le caractère `'0'` vaut 48. Pour
convertir un chiffre écrit en nombre : `c - '0'`.

## Attention : char peut être négatif

Sur x86 Linux, `char` est **signé** et va de -128 à 127. Un octet valant 200 lu
comme un `char` donne -56.

Ça mord dans les fonctions qui travaillent avec la mémoire. C'est pour ça que les
vraies signatures utilisent `unsigned char` :

    void *memset(void *s, int c, size_t n);

et l'implémentation convertit : `unsigned char *p = (unsigned char *)s;`

## Initialiser

    int n;              valeur indéfinie — des déchets de ce qui était en mémoire
    int n = 0;          une valeur connue

Une variable locale non initialisée contient ce qui se trouvait à cet endroit de
la pile. Lire cette valeur est un comportement indéfini, et les bugs qui en
viennent sont parmi les plus difficiles à trouver, parce que parfois les déchets
valent zéro et le programme a l'air de marcher.

La Norme de la 42 oblige à déclarer tout en haut de la fonction, et dans cette
structure l'habitude est de déclarer en haut et d'affecter juste en dessous :

    int     i;

    i = 0;
