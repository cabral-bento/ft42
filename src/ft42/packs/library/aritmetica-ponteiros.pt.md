# Aritmética de ponteiros

## Somar a um ponteiro anda em elementos, não em bytes

    int     a[5] = {10, 20, 30, 40, 50};
    int     *p = a;

    *p          10
    *(p + 1)    20
    *(p + 2)    30

`p + 1` não soma 1 ao endereço: soma **o tamanho de um `int`**, que são 4 bytes.
O compilador sabe o tipo e faz a conta.

Com `char *`, `p + 1` anda 1 byte. Com `int *`, anda 4. Com uma `struct` de 24
bytes, anda 24.

## a[i] é açúcar para *(a + i)

São literalmente a mesma coisa:

    a[2]        ≡    *(a + 2)
    p[2]        ≡    *(p + 2)

É por isso que um ponteiro se pode indexar como um array, e que um array se pode
usar como ponteiro. Em C não há grande diferença entre os dois num contexto de
expressão.

Curiosidade que mostra como é literal: `2[a]` compila e faz o mesmo, porque
`*(2 + a)` é igual a `*(a + 2)`. Nunca escrevas isso, mas mostra a mecânica.

## Percorrer com o ponteiro

As duas formas são equivalentes:

    i = 0;
    while (s[i])
        i++;

    while (*s)
        s++;

A segunda move o próprio ponteiro. É comum em código de C, e tem uma pegadilha:
depois do ciclo, o `s` já não aponta para o início. Se precisares do início,
guarda-o antes:

    char *inicio = s;
    while (*s)
        s++;
    return (s - inicio);        ← o comprimento

## Subtrair ponteiros dá uma distância

    s - inicio

Subtrair dois ponteiros do mesmo tipo dá **quantos elementos** há entre eles. É
assim que se calcula um comprimento sem contador.

Só faz sentido dentro do mesmo array. Subtrair ponteiros de blocos diferentes é
comportamento indefinido.

## O que não se pode fazer

**Somar dois ponteiros.** Não tem significado.

**Andar para fora do array.** `p + 10` num array de 5 é comportamento indefinido,
mesmo que nunca leias o valor. Na prática, ler ou escrever lá é que dá problemas
— e o AddressSanitizer apanha-os.

**Fazer aritmética num `void *`.** O compilador não sabe o tamanho do elemento.
Converte para `char *` primeiro, que é o que todas as funções `mem*` fazem.

## O idioma do memcpy

    void *ft_memcpy(void *dst, const void *src, size_t n)
    {
        unsigned char       *d;
        const unsigned char *s;
        size_t              i;

        d = (unsigned char *)dst;
        s = (const unsigned char *)src;
        i = 0;
        while (i < n)
        {
            d[i] = s[i];
            i++;
        }
        return (dst);
    }

Três coisas que valem a pena notar: a conversão para `unsigned char *` para poder
andar byte a byte, o `const` no lado que não se altera, e o retorno de `dst`
original — não do ponteiro que se moveu.
