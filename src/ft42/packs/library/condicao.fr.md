# Les conditions

## if, else if, else

    if (n > 0)
        positif();
    else if (n < 0)
        negatif();
    else
        zero();

Les accolades sont optionnelles quand le corps n'a qu'une seule instruction —
mais mets-les dès qu'il y en a plus d'une, et beaucoup de gens les mettent
toujours.

## L'erreur des accolades manquantes

    if (n > 0)
        a();
        b();        ← tourne TOUJOURS, ça ne fait pas partie du if

L'indentation trompe ; le compilateur ne regarde que l'instruction suivante. Avec
des accolades, il n'y a pas de doute :

    if (n > 0)
    {
        a();
        b();
    }

## Le point-virgule en trop

    if (n > 0);
        a();        ← tourne toujours

Le `;` ferme le `if` avec un corps vide. Le compilateur prévient avec `-Wall`, et
c'est une raison de plus pour le `-Werror`.

## L'opérateur ternaire

    max = (a > b) ? a : b;

Ça se lit : si `a > b`, alors `a`, sinon `b`. C'est une **expression**, donc ça
peut être du côté droit d'une affectation ou dans un `return` :

    return (n < 0 ? -n : n);

Utilise-le quand l'alternative est un `if` de quatre lignes pour choisir entre
deux valeurs. Ne l'imbrique pas : deux ternaires imbriqués sont illisibles.

La Norme de la 42 l'autorise.

## switch

    switch (c)
    {
        case 'a':
            faire_a();
            break;
        case 'b':
            faire_b();
            break;
        default:
            autre();
    }

**Le `break` n'est pas optionnel.** Sans lui, l'exécution continue dans le cas
suivant — ça s'appelle le *fall-through* et c'est presque toujours un bug.

Le `switch` ne marche qu'avec des entiers et des caractères, pas avec des
chaînes. Pour trier par chaîne, c'est une suite de `if` avec `strcmp`.

## Vérifier avant d'utiliser

L'idiome le plus important du C :

    if (s == NULL)
        return (NULL);

Une fonction qui reçoit un pointeur le vérifie avant de le suivre. Suivre un
pointeur nul est un segfault immédiat.

Avec le court-circuit du `&&`, ça s'écrit sur une ligne :

    if (!s || !s[0])
        return (0);

`!s` est vrai quand `s` est NULL. Si c'est le cas, le côté droit n'est jamais
évalué.

## Comparer à une constante

Certains écrivent `if (0 == n)` au lieu de `if (n == 0)`, pour qu'un `=` écrit par
erreur donne une erreur de compilation au lieu d'une affectation. Ça s'appelle une
condition de Yoda.

Avec `-Wall -Werror`, le compilateur te prévient déjà, alors écris la forme
naturelle.
