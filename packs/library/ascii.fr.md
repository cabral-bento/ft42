# Les caractères et la table ASCII

## ce que c'est

En C, un caractère **est** un nombre. `'A'` vaut 65, `'0'` vaut 48, et la table
ASCII est la carte entre les deux. Le comprendre résout la moitié des exercices
d'examen du rank 02.

## comment on l'écrit

    char    c = 'A';          65
    int     n = c + 1;        66, que é 'B'
    write(1, &c, 1);          escreve um caractere

    '0'  48      '9'  57      os dígitos, seguidos
    'A'  65      'Z'  90      as maiúsculas, seguidas
    'a'  97      'z'  122     as minúsculas, seguidas
    ' '  32      '\t' 9       '\n' 10      o espaço e os brancos

    c - '0'                   de caractere para dígito: '7' -> 7
    n + '0'                   de dígito para caractere: 7 -> '7'
    c - 'a' + 'A'             de minúscula para maiúscula
    c + 32                    o mesmo, pela distância fixa

## comment ça marche

**Les trois plages sont contiguës.** `'0'` à `'9'`, `'A'` à `'Z'` et `'a'` à
`'z'` sont des blocs de codes consécutifs. C'est ce qui fait marcher
`c >= '0' && c <= '9'` comme test de chiffre, et `c - '0'` comme valeur.

**La distance entre majuscule et minuscule vaut 32 — une puissance de deux.**
`'a'` est `'A'` avec le bit 5 allumé, ce qui explique pourquoi `c | 32` met en
minuscule et `c & ~32` en majuscule. C'est une astuce historique ; aujourd'hui
on écrit `c + 32`, qui se lit.

**Le `char` est signé (sur la plupart des systèmes).** Un `char` qui contient
une valeur au-dessus de 127 est négatif, et c'est pourquoi les fonctions de la
libc prennent un `int` et pas un `char` : `isdigit(c)` avec un `char` négatif
est un comportement **indéfini**.

**Le `'\0'` est le nombre 0 et c'est la fin d'une chaîne.** `'0'` (48) et `'\0'`
(0) sont deux choses différentes, et les confondre est l'erreur la plus
classique du C.

**Un caractère entre apostrophes est un `int` en C.** `sizeof('A')` vaut 4, pas
1 — contrairement au C++, où il vaut 1. Ça n'a jamais d'importance en pratique,
et ça explique des avertissements bizarres.

**Les 32 premiers codes ne se voient pas.** Ce sont des codes de contrôle :
`\0`, `\t` (9), `\n` (10), `\r` (13), et l'`ESC` (27) qui commence les séquences
de couleur du terminal. Le 127 est le `DEL`.

## exemples

Tester un chiffre et le convertir, sans aucune fonction de la libc :

    int	e_digito(char c)
    {
    	return (c >= '0' && c <= '9');
    }

    int	valor(char c)
    {
    	return (c - '0');
    }

Transformer une chaîne en nombre — le `atoi` à la main :

    int	ft_atoi(char *s)
    {
    	int	n;

    	n = 0;
    	while (*s >= '0' && *s <= '9')
    	{
    		n = n * 10 + (*s - '0');
    		s++;
    	}
    	return (n);
    }

Afficher un nombre sans `printf`, l'exercice d'examen le plus fréquent :

    void	ft_putnbr(int n)
    {
    	char	c;

    	if (n >= 10)
    		ft_putnbr(n / 10);
    	c = n % 10 + '0';
    	write(1, &c, 1);
    }

Majuscules et minuscules, des deux façons :

    if (c >= 'a' && c <= 'z')
    	c = c - 'a' + 'A';       /* ou c - 32 */

Compter les lettres, les chiffres et le reste :

    while (*s)
    {
    	if ((*s >= 'a' && *s <= 'z') || (*s >= 'A' && *s <= 'Z'))
    		letras++;
    	else if (*s >= '0' && *s <= '9')
    		digitos++;
    	else
    		outros++;
    	s++;
    }

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `if (c == 0)` pour un chiffre zéro | compare avec `'\0'` | `if (c == '0')` |
| `n = c` pour la valeur d'un chiffre | on obtient 55 au lieu de 7 | `n = c - '0'` |
| `write(1, c, 1)` | passe la valeur comme adresse : crash | `write(1, &c, 1)` |
| `isdigit(c)` avec un `char` négatif | comportement indéfini | convertir en `unsigned char` |
| `c + 32` sans tester que c'est une lettre | abîme chiffres et ponctuation | tester la plage d'abord |
| `'0' + 10` en attendant `'10'` | on obtient le caractère `:` | afficher chiffre par chiffre |
| `char` pour le retour de `read` | ne distingue pas `0` d'une erreur | `int` |

## voir aussi

- **les chaînes en C et le terminateur nul** — le `'\0'` et ce qu'il veut dire
- **écrire à l'écran avec write** — la seule sortie permise aux examens
- **les types et variables en C** — pourquoi le `char` est signé
- **les bases numériques et la conversion** — le même problème, dans d'autres bases
- **les boucles (while, for)** — ce qui parcourt la chaîne
