# Arrays

## Declarar

    int     numeros[10];
    char    letras[5];

Um array é um bloco contíguo de memória com espaço para N valores do mesmo tipo.
O tamanho é fixo e tem de ser conhecido na declaração.

## Os índices começam em zero

    int a[5];       índices válidos: 0, 1, 2, 3, 4

`a[5]` está **fora** do array. Não é um erro de compilação — é um acesso a
memória que não te pertence.

Esta é a causa de mais bugs em C do que qualquer outra coisa. O compilador não
verifica os limites; o programa simplesmente lê ou escreve onde não devia.

## Fora dos limites: o que realmente acontece

Não dá erro. Às vezes nem dá segfault.

    int a[5];
    a[7] = 42;      escreve em memória vizinha

Se essa memória pertencer a outra variável, ela muda de valor sem razão
aparente. O programa parece funcionar e falha mais tarde, num sítio sem relação
com a causa.

É por isso que existem os sanitizers:

    cc -fsanitize=address -g main.c -o programa

Com isso, o acesso fora dos limites dá um erro imediato, com o ficheiro e a
linha. Vale sempre a pena enquanto desenvolves.

## Inicializar

    int a[5] = {1, 2, 3, 4, 5};
    int b[5] = {0};             todos a zero
    int c[] = {1, 2, 3};        tamanho 3, inferido

O `{0}` é o idioma para zerar um array: o primeiro elemento fica 0 e os
restantes são preenchidos a zero por regra da linguagem.

Sem inicialização, um array local contém **lixo** — o que estava naquele sítio
da pilha.

## Percorrer

    i = 0;
    while (i < 5)
    {
        soma += a[i];
        i++;
    }

O tamanho tem de ser conhecido. Um array **não sabe** o seu próprio tamanho: não
há `a.length`.

Isso tem uma consequência importante: quando passas um array a uma função, tens
de passar o tamanho também.

    int soma(int *a, int n)

## Array e ponteiro

Numa chamada de função, o nome de um array converte-se no **endereço do primeiro
elemento**. A função recebe um ponteiro, não uma cópia.

    void f(int a[]);        é o mesmo que
    void f(int *a);

Duas consequências:

**Alterar o array dentro da função altera o original.** Não há cópia.

**O `sizeof` deixa de funcionar.** Dentro da função, `sizeof(a)` dá o tamanho de
um ponteiro (8 bytes), não o do array. É por isso que o tamanho tem de viajar
num argumento separado.

## Arrays de duas dimensões

    int tabela[3][4];
    tabela[1][2] = 7;

A memória é contígua: as três linhas de quatro ficam uma atrás da outra.

Para percorrer, dois ciclos aninhados — e o índice interior tem de ser reposto a
zero **dentro** do ciclo de fora.
