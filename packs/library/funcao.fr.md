# Déclarer et appeler des fonctions

## La forme

    int additionner(int a, int b)
    {
        return (a + b);
    }

| partie | est |
|---|---|
| `int` | le type qu'elle renvoie |
| `additionner` | le nom |
| `(int a, int b)` | les paramètres, avec leur type |
| `return` | renvoie la valeur et termine la fonction |

## void des deux côtés

    void imprimer(char *s)      ne renvoie rien
    int  compter(void)          ne reçoit rien

`compter()` avec des parenthèses vides marche mais veut dire « paramètres non
spécifiés » en vieux C. Écris `void` ; c'est ce que la Norme attend et c'est sans
ambiguïté.

## Le prototype

Le C lit les fichiers de haut en bas. Pour appeler une fonction avant qu'elle
n'apparaisse, on la déclare d'abord :

    int additionner(int a, int b);      prototype : signature et point-virgule

    int main(void)
    {
        return (additionner(1, 2));
    }

    int additionner(int a, int b)       définition : le corps
    {
        return (a + b);
    }

Sans le prototype : `implicit declaration of function 'additionner'` — et avec
`-Werror`, c'est une erreur.

Les prototypes vivent dans un fichier `.h`, pour pouvoir être inclus par
plusieurs `.c`.

## Les arguments sont des copies

    void f(int n)
    {
        n = 99;             modifie la copie
    }

    int x = 1;
    f(x);                   x vaut toujours 1

Le C passe **par valeur**. La fonction reçoit une copie.

Pour modifier l'original, on passe l'adresse :

    void f(int *n)
    {
        *n = 99;
    }

    f(&x);                  maintenant x vaut 99

C'est pour ça que le `ft_swap` prend `int *a, int *b` et pas `int a, int b`.

## Les tableaux sont l'exception apparente

    void f(int a[])
    {
        a[0] = 99;          modifie l'original
    }

Ce n'est pas une exception à la règle : ce qui est copié, c'est le **pointeur**
vers le premier élément. La fonction reçoit une copie de l'adresse, et par elle
atteint le vrai tableau.

## Renvoie ce qui a été demandé

Une fonction déclarée `int` doit renvoyer un `int` sur **tous** les chemins :

    int f(int n)
    {
        if (n > 0)
            return (1);
    }                       le chemin pour n <= 0 manque

Avec `-Wall -Werror`, c'est une erreur. Sans lui, la fonction renvoie des
déchets.

## Une fonction fait une chose

La Norme de la 42 limite chaque fonction à **25 lignes** et à 4 paramètres. Ça a
l'air arbitraire et ça a un effet concret : ça t'oblige à séparer les
responsabilités.

Quand une fonction ne tient pas en 25 lignes, elle est presque toujours en train
de faire deux choses qui pourraient être deux fonctions — et les deux deviennent
plus faciles à tester.
