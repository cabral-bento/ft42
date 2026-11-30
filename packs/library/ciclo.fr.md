# Les boucles

## while

    while (condition)
    {
        corps();
    }

Elle teste, exécute, répète. Si la condition est fausse la première fois, le
corps ne tourne jamais.

C'est la boucle que la Norme de la 42 favorise, et celle que tu verras dans
presque tout le code du cursus.

## La boucle la plus courante du C

    i = 0;
    while (s[i] != '\0')
        i++;

Parcourir une chaîne jusqu'au terminateur. C'est littéralement le `strlen`, et le
motif se répète des dizaines de fois dans un projet.

Ça s'écrit aussi `while (s[i])`, parce que `'\0'` vaut zéro et zéro est faux. Les
deux formes sont équivalentes ; la seconde est plus courte et plus utilisée.

## for

    for (i = 0; i < n; i++)
        corps();

Elle réunit les trois parties — initialisation, condition, avancement — sur une
ligne. C'est la même chose que :

    i = 0;
    while (i < n)
    {
        corps();
        i++;
    }

La Norme de la 42 **interdit le `for`** dans les projets en C. Pas parce qu'il
est pire : c'est pour t'obliger à voir la structure de la boucle séparément.
Utilise `while`.

## do while

    do
    {
        corps();
    } while (condition);

Elle exécute le corps **avant** de tester, donc elle tourne au moins une fois.
Rare, et hors Norme aussi.

## break et continue

    while (s[i])
    {
        if (s[i] == c)
            break;          sort de la boucle
        if (s[i] == ' ')
        {
            i++;
            continue;       saute au tour suivant
        }
        i++;
    }

Attention au `continue` dans un `while` : si l'avancement de l'indice est à la fin
du corps, le `continue` le saute et la boucle ne finit jamais. C'est une cause
courante de boucle infinie.

## Les boucles infinies

Trois causes, par ordre de fréquence :

**Oublier l'avancement.**

    while (i < n)
        somme += a[i];      i ne change jamais

**Avancer dans la mauvaise branche.** Un `continue` qui saute le `i++`.

**La condition qui ne devient jamais fausse.** Un `while (i != n)` où le `i` saute
de deux en deux et le `n` est impair.

Si un programme est bloqué, Ctrl+C le tue. Ensuite cherche la variable qui
contrôle la boucle et vérifie qu'elle change sur **tous** les chemins.

## Les boucles imbriquées

    i = 0;
    while (i < lignes)
    {
        j = 0;
        while (j < colonnes)
        {
            table[i][j] = 0;
            j++;
        }
        i++;
    }

**Le `j = 0` doit être à l'intérieur de la boucle extérieure.** S'il est dehors,
la boucle intérieure ne tourne qu'au premier tour. C'est une erreur qui coûte
beaucoup de temps à voir, parce que le code a l'air juste.

## Ne lis pas hors des limites

    while (i < len && s[i] != c)

L'ordre compte : teste la limite **avant** d'accéder. Par le court-circuit du
`&&`, si `i >= len` alors le `s[i]` n'est jamais lu.

À l'envers, tu lirais un octet en dehors du tableau avant de découvrir que tu ne
devais pas.
