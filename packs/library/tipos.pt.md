# Tipos e variáveis em C

## Declarar

    int     numero;
    char    letra;
    double  decimal;

Em C, uma variável tem de ser **declarada** antes de ser usada, e o tipo é fixo.
Ao contrário da shell ou do Python, não se pode guardar texto numa variável
declarada como `int`.

## Os tipos que vais usar

| tipo | guarda | tamanho típico |
|---|---|---|
| `char` | um caractere, ou um número pequeno | 1 byte |
| `int` | um número inteiro | 4 bytes |
| `unsigned int` | inteiro sem sinal (só positivos) | 4 bytes |
| `long` | inteiro maior | 8 bytes |
| `size_t` | um tamanho ou um índice, nunca negativo | 8 bytes |
| `double` | número com decimais | 8 bytes |

O `size_t` é o tipo certo para contar coisas e indexar. É o que o `strlen`
devolve e o que o `malloc` recebe. Usar `int` para um tamanho funciona até o
tamanho passar de dois mil milhões — e depois não.

## Os limites importam

Um `int` de 4 bytes vai de **-2 147 483 648** a **2 147 483 647**.

Isso não é trivia: é a origem de bugs reais. Somar 1 ao máximo não dá o máximo
mais um — dá o mínimo. Chama-se *overflow*, e em C com tipos com sinal é
comportamento indefinido.

O `ft_atoi` do libft tem de lidar com isto, e o `INT_MIN` é o caso que quase
todos falham: `-INT_MIN` não cabe num `int`.

Os limites estão em `<limits.h>`: `INT_MAX`, `INT_MIN`, `CHAR_MAX`.

## char é um número

    char c = 'A';
    printf("%d\n", c);     imprime 65

Um `char` guarda um número pequeno, e a tabela ASCII diz que número corresponde a
que caractere. É por isso que isto funciona:

    char maiuscula = minuscula - 32;

e é por isso que `'0'` não é `0`: o caractere `'0'` vale 48. Para converter um
dígito escrito num número: `c - '0'`.

## Atenção: char pode ser negativo

Em x86 Linux, `char` é **com sinal** e vai de -128 a 127. Um byte com o valor 200
lido como `char` dá -56.

Isto morde nas funções que trabalham com memória. É por isso que as assinaturas
reais usam `unsigned char`:

    void *memset(void *s, int c, size_t n);

e a implementação converte: `unsigned char *p = (unsigned char *)s;`

## Inicializar

    int n;              valor indefinido — lixo do que estava na memória
    int n = 0;          valor conhecido

Uma variável local não inicializada contém o que estava naquele sítio da pilha.
Ler esse valor é comportamento indefinido, e os bugs que daí vêm são dos piores
de encontrar, porque às vezes o lixo é zero e o programa parece funcionar.

A Norma da 42 obriga a declarar tudo no topo da função, e nessa estrutura o
hábito é declarar em cima e atribuir logo abaixo:

    int     i;

    i = 0;
