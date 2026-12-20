# Les chaînes en C et le terminateur nul

## Une chaîne est un tableau de char qui finit par zéro

    char s[] = "salut";

En mémoire :

    ['s']['a']['l']['u']['t']['\0']
      0    1    2    3    4    5

Ça fait **six** octets, pas cinq. Le `'\0'` — l'octet qui vaut zéro — marque la
fin.

## Le terminateur, c'est tout

En C il n'existe pas de type « chaîne ». Il existe un pointeur vers `char` et une
convention : le texte finit au premier octet zéro.

Toutes les fonctions de chaînes dépendent de cette convention. Le `strlen` compte
jusqu'à trouver le zéro ; le `printf("%s")` imprime jusqu'à trouver le zéro ; le
`write` non, parce qu'il reçoit la taille séparément.

**Une chaîne sans terminateur fait lire les fonctions au-delà de la fin** —
jusqu'à ce qu'elles trouvent un zéro par hasard, ou jusqu'à ce qu'elles plantent.

## L'erreur d'allocation la plus courante

    char *copie = malloc(strlen(s));        FAUX
    char *copie = malloc(strlen(s) + 1);    juste

Le `strlen` ne compte pas le terminateur. Oublier le `+ 1` réserve un octet de
moins, et écrire le `'\0'` dans cet octet corrompt la mémoire voisine.

C'est le bug numéro un du `ft_strdup`, du `ft_substr` et du `ft_strjoin`.

## '\0' n'est ni '0' ni "0"

| écriture | est |
|---|---|
| `'\0'` | l'octet zéro, le terminateur |
| `'0'` | le caractère zéro, qui vaut 48 |
| `"0"` | une chaîne de deux octets : `'0'` et `'\0'` |

Confondre les trois donne des bugs silencieux.

## Guillemets simples et doubles sont des types différents

    char    c = 'a';        un char
    char    *s = "a";       un pointeur vers deux octets

`'a'` est un nombre. `"a"` est un tableau en mémoire.

## Les littéraux sont en lecture seule

    char *s = "salut";
    s[0] = 'S';             comportement indéfini — segfault probable

Une chaîne littérale vit dans une zone de mémoire en lecture seule. Pour pouvoir
la modifier, il te faut une copie à toi :

    char s[] = "salut";     tableau sur la pile, modifiable
    s[0] = 'S';             marche

La différence entre `char *s = "..."` et `char s[] = "..."` est exactement
celle-là, et elle mord quand on s'y attend le moins.

## Le parcourir

    i = 0;
    while (s[i] != '\0')
        i++;

Ou, plus court, `while (s[i])`, parce que zéro est faux.

## Vérifier avant d'utiliser

    if (!s)
        return (NULL);

Une fonction qui reçoit une chaîne vérifie si le pointeur est nul.
`strlen(NULL)` ne renvoie pas zéro — il plante.

Les fonctions du libft doivent décider quoi faire avec NULL, et le subject dit ce
qui est attendu dans chaque cas. Quand il ne le dit pas, suis le comportement de
la vraie fonction : le `man 3` le décrit.
