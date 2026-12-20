# Arithmétique des pointeurs

## Ajouter à un pointeur avance en éléments, pas en octets

    int     a[5] = {10, 20, 30, 40, 50};
    int     *p = a;

    *p          10
    *(p + 1)    20
    *(p + 2)    30

`p + 1` n'ajoute pas 1 à l'adresse : il ajoute **la taille d'un `int`**, soit 4
octets. Le compilateur connaît le type et fait le calcul.

Avec un `char *`, `p + 1` avance d'1 octet. Avec un `int *`, de 4. Avec une
`struct` de 24 octets, de 24.

## a[i] est du sucre pour *(a + i)

C'est littéralement la même chose :

    a[2]        ≡    *(a + 2)
    p[2]        ≡    *(p + 2)

C'est pour ça qu'un pointeur peut être indexé comme un tableau, et qu'un tableau
peut être utilisé comme un pointeur. En C il n'y a pas grande différence entre
les deux dans un contexte d'expression.

Une curiosité qui montre à quel point c'est littéral : `2[a]` compile et fait la
même chose, parce que `*(2 + a)` est égal à `*(a + 2)`. N'écris jamais ça, mais
ça montre la mécanique.

## Parcourir avec le pointeur

Les deux formes sont équivalentes :

    i = 0;
    while (s[i])
        i++;

    while (*s)
        s++;

La seconde déplace le pointeur lui-même. C'est courant dans le code C, et il y a
un piège : après la boucle, le `s` ne pointe plus vers le début. Si tu as besoin
du début, garde-le avant :

    char *debut = s;
    while (*s)
        s++;
    return (s - debut);        ← la longueur

## Soustraire des pointeurs donne une distance

    s - debut

Soustraire deux pointeurs du même type donne **combien d'éléments** il y a entre
eux. C'est comme ça qu'on calcule une longueur sans compteur.

Ça n'a de sens qu'à l'intérieur du même tableau. Soustraire des pointeurs de
blocs différents est un comportement indéfini.

## Ce qu'on ne peut pas faire

**Additionner deux pointeurs.** Ça n'a pas de sens.

**Avancer en dehors du tableau.** `p + 10` dans un tableau de 5 est un
comportement indéfini, même si tu ne lis jamais la valeur. En pratique, c'est y
lire ou y écrire qui pose problème — et l'AddressSanitizer les attrape.

**Faire de l'arithmétique sur un `void *`.** Le compilateur ne connaît pas la
taille de l'élément. Convertis d'abord en `char *`, ce que font toutes les
fonctions `mem*`.

## L'idiome du memcpy

    void *ft_memcpy(void *dst, const void *src, size_t n)
    {
        unsigned char       *d;
        const unsigned char *s;
        size_t              i;

        d = (unsigned char *)dst;
        s = (const unsigned char *)src;
        i = 0;
        while (i < n)
        {
            d[i] = s[i];
            i++;
        }
        return (dst);
    }

Trois choses qui valent la peine d'être notées : la conversion en
`unsigned char *` pour pouvoir avancer octet par octet, le `const` du côté qui
n'est pas modifié, et le retour du `dst` d'origine — pas du pointeur qui s'est
déplacé.
