# Les tableaux

## Déclarer

    int     nombres[10];
    char    lettres[5];

Un tableau est un bloc contigu de mémoire avec de la place pour N valeurs du même
type. La taille est fixe et doit être connue à la déclaration.

## Les indices commencent à zéro

    int a[5];       indices valides : 0, 1, 2, 3, 4

`a[5]` est **en dehors** du tableau. Ce n'est pas une erreur de compilation —
c'est un accès à de la mémoire qui ne t'appartient pas.

C'est la cause de plus de bugs en C que n'importe quoi d'autre. Le compilateur ne
vérifie pas les limites ; le programme lit ou écrit simplement là où il ne devait
pas.

## Hors des limites : ce qui se passe vraiment

Ça ne donne pas d'erreur. Parfois ça ne fait même pas de segfault.

    int a[5];
    a[7] = 42;      écrit dans la mémoire voisine

Si cette mémoire appartient à une autre variable, elle change de valeur sans
raison apparente. Le programme a l'air de marcher et échoue plus tard, à un
endroit sans rapport avec la cause.

C'est pour ça que les sanitizers existent :

    cc -fsanitize=address -g main.c -o programme

Avec ça, un accès hors des limites donne une erreur immédiate, avec le fichier et
la ligne. Ça vaut toujours la peine pendant que tu développes.

## Initialiser

    int a[5] = {1, 2, 3, 4, 5};
    int b[5] = {0};             tous à zéro
    int c[] = {1, 2, 3};        taille 3, déduite

Le `{0}` est l'idiome pour mettre un tableau à zéro : le premier élément devient 0
et les autres sont remplis de zéro par une règle du langage.

Sans initialisation, un tableau local contient des **déchets** — ce qui était à
cet endroit de la pile.

## Le parcourir

    i = 0;
    while (i < 5)
    {
        somme += a[i];
        i++;
    }

La taille doit être connue. Un tableau **ne connaît pas** sa propre taille : il
n'y a pas de `a.length`.

Ça a une conséquence importante : quand tu passes un tableau à une fonction, tu
dois passer la taille aussi.

    int somme(int *a, int n)

## Tableau et pointeur

Dans un appel de fonction, le nom d'un tableau se convertit en **adresse du
premier élément**. La fonction reçoit un pointeur, pas une copie.

    void f(int a[]);        c'est la même chose que
    void f(int *a);

Deux conséquences :

**Modifier le tableau dans la fonction modifie l'original.** Il n'y a pas de
copie.

**Le `sizeof` cesse de marcher.** Dans la fonction, `sizeof(a)` donne la taille
d'un pointeur (8 octets), pas celle du tableau. C'est pour ça que la taille doit
voyager dans un argument séparé.

## Les tableaux à deux dimensions

    int table[3][4];
    table[1][2] = 7;

La mémoire est contiguë : les trois lignes de quatre se suivent l'une après
l'autre.

Pour le parcourir, deux boucles imbriquées — et l'indice intérieur doit être remis
à zéro **à l'intérieur** de la boucle extérieure.
