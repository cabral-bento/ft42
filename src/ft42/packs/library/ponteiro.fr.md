# Les pointeurs

## Un pointeur garde une adresse

    int     n = 42;
    int     *p = &n;

| écriture | veut dire |
|---|---|
| `&n` | l'**adresse** de `n` |
| `int *p` | `p` est un pointeur vers `int` |
| `*p` | la **valeur** qui se trouve à cette adresse |

En mémoire :

    n en 0x7ffd1000:  [42]
    p en 0x7ffd1008:  [0x7ffd1000]  ──→ pointe vers le n

`*p` vaut 42. Et `*p = 99` change le `n`.

## L'astérisque a deux sens

Ça embrouille tout le monde, et ça vaut la peine de séparer :

    int *p;         dans la DÉCLARATION : « p est un pointeur »
    *p = 5;         à l'USAGE : « la valeur pointée par p »

C'est le même symbole avec deux rôles différents. C'est pour ça qu'on écrit
`int *p` et pas `int* p` : le `*` se lie au nom, pas au type. Dans une
déclaration de deux, on voit pourquoi :

    int *a, b;      a est un pointeur, b est un int normal

## À quoi ils servent

**Modifier l'original dans une fonction.** Le C passe tout par valeur, donc une
fonction reçoit des copies. Pour modifier ce que l'appelant a, on prend
l'adresse :

    void doubler(int *n)
    {
        *n = *n * 2;
    }

    doubler(&x);

C'est pour ça que le `ft_swap` prend `int *a, int *b`.

**Travailler avec des tableaux et des chaînes.** Le nom d'un tableau se convertit
en l'adresse du premier élément, et c'est comme ça qu'une chaîne arrive à une
fonction.

**Renvoyer de la mémoire qui survit à la fonction**, avec le `malloc`.

## NULL : le pointeur qui ne pointe vers rien

    char *s = NULL;

`NULL` est le pointeur invalide par convention. Suivre un pointeur nul — `*s` —
est un segfault immédiat.

C'est pour ça que l'idiome le plus important du C est de vérifier avant
d'utiliser :

    if (s == NULL)
        return (NULL);

Ou, plus court, `if (!s)`, parce que `NULL` est faux.

Et avec le court-circuit du `&&`, ça tient sur une ligne :

    if (!s || !s[0])
        return (0);

Si `s` est NULL, le côté droit n'est jamais évalué.

## void * : un pointeur sans type

    void *memset(void *s, int c, size_t n);

`void *` est une adresse sans dire vers quoi. Ça sert aux fonctions qui
travaillent avec de la mémoire brute, quoi qu'elle contienne.

On ne peut pas faire `*p` sur un `void *` — le compilateur ne sait pas combien
d'octets lire. On convertit d'abord :

    unsigned char *q = (unsigned char *)s;

C'est ce que font toutes les fonctions `mem*` du libft à leur première ligne.

## Les trois erreurs qui coûtent le plus

**Suivre NULL.** Segfault immédiat. Vérifie toujours.

**Suivre de la mémoire libérée.** Après `free(p)`, le `p` a toujours l'adresse,
mais la mémoire n'est plus à toi. Ça s'appelle *use after free*.

**Renvoyer l'adresse d'une variable locale.** Elle cesse d'exister quand la
fonction sort.

Les trois sont détectées par l'AddressSanitizer :

    cc -fsanitize=address -g main.c -o programme

Ça vaut toujours la peine pendant que tu développes.
