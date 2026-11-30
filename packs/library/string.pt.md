# Strings em C e o terminador nulo

## Uma string é um array de char que acaba em zero

    char s[] = "ola";

Na memória:

    ['o']['l']['a']['\0']
      0    1    2    3

São **quatro** bytes, não três. O `'\0'` — o byte com valor zero — marca o fim.

## O terminador é tudo

Em C não existe um tipo "string". Existe um ponteiro para `char` e uma
convenção: o texto acaba no primeiro byte zero.

Todas as funções de string dependem dessa convenção. O `strlen` conta até
encontrar o zero; o `printf("%s")` imprime até encontrar o zero; o `write` não,
porque recebe o tamanho em separado.

**Uma string sem terminador faz as funções lerem para além do fim** — até
encontrarem um zero por acaso, ou até rebentarem.

## O erro de alocação mais comum

    char *copia = malloc(strlen(s));        ERRADO
    char *copia = malloc(strlen(s) + 1);    certo

O `strlen` não conta o terminador. Esquecer o `+ 1` reserva um byte a menos, e
escrever o `'\0'` nesse byte corrompe a memória vizinha.

É o bug número um do `ft_strdup`, do `ft_substr` e do `ft_strjoin`.

## '\0' não é '0' nem "0"

| escrita | é |
|---|---|
| `'\0'` | o byte zero, o terminador |
| `'0'` | o caractere zero, que vale 48 |
| `"0"` | uma string de dois bytes: `'0'` e `'\0'` |

Confundir os três dá bugs silenciosos.

## Aspas simples e duplas são tipos diferentes

    char    c = 'a';        um char
    char    *s = "a";       um ponteiro para dois bytes

`'a'` é um número. `"a"` é um array na memória.

## Literais são só de leitura

    char *s = "ola";
    s[0] = 'O';             comportamento indefinido — segfault provável

Uma string literal vive numa zona de memória só de leitura. Para poder alterar,
precisas de uma cópia tua:

    char s[] = "ola";       array na pilha, alterável
    s[0] = 'O';             funciona

A diferença entre `char *s = "..."` e `char s[] = "..."` é exactamente esta, e
morde quando menos se espera.

## Percorrer

    i = 0;
    while (s[i] != '\0')
        i++;

Ou, mais curto, `while (s[i])`, porque zero é falso.

## Verificar antes de usar

    if (!s)
        return (NULL);

Uma função que recebe uma string verifica se o ponteiro é nulo. `strlen(NULL)`
não devolve zero — rebenta.

As funções do libft têm de decidir o que fazer com NULL, e o subject diz o que se
espera em cada caso. Quando não diz, segue o comportamento da função real: o
`man 3` descreve-o.
