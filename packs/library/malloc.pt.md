# Memória dinâmica

## A dupla malloc/free

    char *s = malloc(100);
    if (!s)
        return (NULL);
    ...
    free(s);

O `malloc` pede bytes à heap e devolve o endereço. O `free` devolve-os. Entre os
dois, a memória é tua.

    #include <stdlib.h>

## Verifica SEMPRE o retorno

    s = malloc(100);
    if (!s)
        return (NULL);

O `malloc` devolve `NULL` quando não consegue. Usar esse NULL é um segfault
imediato.

Na prática raramente falha num exercício pequeno — e é por isso que se esquece.
Mas os testes de projeto da 42 **forçam o `malloc` a falhar** para ver se
verificaste. É uma das verificações mais comuns na avaliação.

## O tamanho em bytes, não em elementos

    int     *a = malloc(sizeof(int) * 10);      10 ints
    char    *s = malloc(strlen(t) + 1);         a string e o terminador
    char    **v = malloc(sizeof(char *) * (n + 1));   n strings e o NULL

Três erros clássicos, todos de tamanho:

**Esquecer o `+ 1` do terminador.** `malloc(strlen(s))` reserva um byte a menos,
e escrever o `'\0'` corrompe a memória vizinha. É o bug número um do
`ft_strdup`, do `ft_substr` e do `ft_strjoin`.

**Usar o `sizeof` errado.** `sizeof(char)` é 1 e `sizeof(char *)` é 8. Num array
de ponteiros, o primeiro reserva oito vezes menos do que precisas.

**Esquecer o `+ 1` do NULL** num array de strings.

Usa sempre `sizeof(tipo)` em vez de escrever o número: o código fica correcto em
qualquer máquina e diz o que pretende.

## O malloc não limpa

A memória vem com o que lá estava. Para a ter a zeros:

    char *s = calloc(10, sizeof(char));

O `calloc` recebe **dois** argumentos — quantos e de que tamanho — e zera tudo.
É o que o `ft_calloc` faz, e é conveniente para strings: o terminador já está no
lugar.

## Limpar quando falha a meio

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

Se a terceira alocação falha, as duas primeiras já estão feitas. Devolver NULL
sem as libertar é uma fuga — e é precisamente o que os testes procuram.

Vale a pena escrever uma função auxiliar de limpeza e chamá-la de todos os
caminhos de erro.

## free: as regras

| | |
|---|---|
| `free(NULL)` | seguro, não faz nada |
| libertar duas vezes | *double free*, corrompe o alocador |
| libertar algo que não veio do `malloc` | comportamento indefinido |
| usar depois do `free` | *use after free* |

O hábito que evita metade destes:

    free(s);
    s = NULL;

Como `free(NULL)` é seguro, um segundo `free` passa a ser inofensivo.

## Quem liberta?

É um contrato, e tem de estar claro. Uma função que devolve memória alocada
transfere a responsabilidade:

    /* O chamador deve libertar o resultado. */
    char *ft_strdup(const char *s);

Quando não está claro, há fugas ou double frees. Documenta-o num comentário.

## Encontrar os problemas

    cc -fsanitize=address -g main.c -o programa && ./programa
    valgrind --leak-check=full ./programa

O sanitizer dá a linha exacta e é rápido. O valgrind não precisa de recompilar e
mostra as fugas com a pilha de onde foram alocadas.

Corre um dos dois antes de entregar qualquer projeto que use `malloc`.
