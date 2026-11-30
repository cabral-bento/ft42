# La mémoire dynamique

## Le duo malloc/free

    char *s = malloc(100);
    if (!s)
        return (NULL);
    ...
    free(s);

Le `malloc` demande des octets au tas et renvoie l'adresse. Le `free` les rend.
Entre les deux, la mémoire est à toi.

    #include <stdlib.h>

## Vérifie TOUJOURS le retour

    s = malloc(100);
    if (!s)
        return (NULL);

Le `malloc` renvoie `NULL` quand il n'y arrive pas. Utiliser ce NULL est un
segfault immédiat.

En pratique ça échoue rarement dans un petit exercice — et c'est pour ça qu'on
l'oublie. Mais les tests de projet de la 42 **forcent le `malloc` à échouer** pour
voir si tu as vérifié. C'est l'une des vérifications les plus courantes de
l'évaluation.

## La taille en octets, pas en éléments

    int     *a = malloc(sizeof(int) * 10);      10 ints
    char    *s = malloc(strlen(t) + 1);         la chaîne et le terminateur
    char    **v = malloc(sizeof(char *) * (n + 1));   n chaînes et le NULL

Trois erreurs classiques, toutes de taille :

**Oublier le `+ 1` du terminateur.** `malloc(strlen(s))` réserve un octet de
moins, et écrire le `'\0'` corrompt la mémoire voisine. C'est le bug numéro un du
`ft_strdup`, du `ft_substr` et du `ft_strjoin`.

**Utiliser le mauvais `sizeof`.** `sizeof(char)` vaut 1 et `sizeof(char *)` vaut
8. Dans un tableau de pointeurs, le premier réserve huit fois moins que ce qu'il
te faut.

**Oublier le `+ 1` du NULL** dans un tableau de chaînes.

Utilise toujours `sizeof(type)` au lieu d'écrire le nombre : le code reste correct
sur n'importe quelle machine et dit ce qu'il veut dire.

## Le malloc ne nettoie pas

La mémoire arrive avec ce qui s'y trouvait. Pour l'avoir à zéro :

    char *s = calloc(10, sizeof(char));

Le `calloc` prend **deux** arguments — combien et de quelle taille — et met tout à
zéro. C'est ce que fait le `ft_calloc`, et c'est pratique pour les chaînes : le
terminateur est déjà en place.

## Nettoyer quand ça échoue à mi-chemin

    i = 0;
    while (i < n)
    {
        out[i] = malloc(10);
        if (!out[i])
        {
            while (i > 0)
                free(out[--i]);
            free(out);
            return (NULL);
        }
        i++;
    }

Si la troisième allocation échoue, les deux premières sont déjà faites. Renvoyer
NULL sans les libérer est une fuite — et c'est précisément ce que les tests
cherchent.

Ça vaut la peine d'écrire une petite fonction de nettoyage et de l'appeler depuis
tous les chemins d'erreur.

## free : les règles

| | |
|---|---|
| `free(NULL)` | sûr, ne fait rien |
| libérer deux fois | *double free*, corrompt l'allocateur |
| libérer quelque chose qui ne vient pas du `malloc` | comportement indéfini |
| utiliser après le `free` | *use after free* |

L'habitude qui évite la moitié de ceux-là :

    free(s);
    s = NULL;

Comme `free(NULL)` est sûr, un second `free` devient inoffensif.

## Qui libère ?

C'est un contrat, et il doit être clair. Une fonction qui renvoie de la mémoire
allouée transfère la responsabilité :

    /* L'appelant doit libérer le résultat. */
    char *ft_strdup(const char *s);

Quand ce n'est pas clair, il y a des fuites ou des double frees. Documente-le dans
un commentaire.

## Trouver les problèmes

    cc -fsanitize=address -g main.c -o programme && ./programme
    valgrind --leak-check=full ./programme

Le sanitizer donne la ligne exacte et est rapide. Le valgrind n'a pas besoin de
recompiler et montre les fuites avec la pile depuis laquelle elles ont été
allouées.

Lance l'un des deux avant de rendre n'importe quel projet qui utilise le
`malloc`.
