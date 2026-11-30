# Opérateurs arithmétiques et logiques

## Arithmétiques

| opérateur | fait |
|---|---|
| `+` `-` `*` | additionner, soustraire, multiplier |
| `/` | diviser |
| `%` | reste de la division |

## La division entière tronque

    7 / 2       donne 3, pas 3,5

Avec deux entiers, la division est entière et la partie décimale est
**jetée**, pas arrondie.

Pour obtenir des décimales, au moins un côté doit être un `double` :

    7 / 2.0         3,5
    (double)7 / 2   3,5

C'est une cause fréquente de résultats faux dans les moyennes et les
pourcentages.

## Le reste est plus utile qu'il n'y paraît

    n % 2 == 0      n est pair
    n % 10          le dernier chiffre de n
    n / 10          n sans son dernier chiffre

Ces deux dernières lignes sont le moteur de toute fonction qui imprime un nombre
chiffre par chiffre — le `ft_putnbr`, le `ft_itoa`, le `%d` du `ft_printf`.

**Avec les négatifs, le signe du reste suit le dividende :** `-7 % 2` donne `-1`.
C'est pour ça que ces fonctions traitent le signe à part avant de commencer à
diviser.

## Comparaison

| opérateur | teste |
|---|---|
| `==` | égal |
| `!=` | différent |
| `<` `>` `<=` `>=` | l'ordre |

**`=` affecte, `==` compare.** `if (n = 0)` affecte zéro à `n` et est toujours
faux ; `if (n == 0)` compare. Le compilateur prévient avec `-Wall`, et c'est pour
ça que le `-Werror` est ton ami.

## Logiques

| opérateur | est vrai quand |
|---|---|
| `&&` | les deux côtés sont vrais |
| `\|\|` | au moins un l'est |
| `!` | le côté est faux |

## Le court-circuit : ça te protège

Le `&&` et le `||` **s'arrêtent dès que le résultat est connu**.

    if (p != NULL && p->valeur == 1)

Si `p` est NULL, le côté droit n'est jamais évalué, et le programme ne plante
pas. Si l'ordre était inversé, il planterait.

C'est l'idiome le plus utilisé en C pour vérifier avant d'utiliser :

    if (s && s[0])              s existe et n'est pas vide
    if (i < len && str[i])      ne lit pas hors des limites

## En C il n'y a pas de type booléen (dans les projets de la 42)

Zéro est faux ; **toute autre valeur** est vraie.

    if (strcmp(a, b))           vrai quand elles sont DIFFÉRENTES

C'est le piège classique : le `strcmp` renvoie `0` quand les chaînes sont égales,
donc `if (strcmp(a, b))` se déclenche quand elles diffèrent. Écris
`if (strcmp(a, b) == 0)` quand tu veux dire « égales ».

## L'incrémentation

    i++     utilise la valeur, puis incrémente
    ++i     incrémente, puis utilise la valeur

    s[i++] = c;     écrit dans s[i] puis avance
    s[++i] = c;     avance puis écrit

Les deux apparaissent dans du vrai code C. Quand la différence ne compte pas,
choisis le plus lisible ; quand elle compte, écris deux lignes au lieu d'être
malin.
