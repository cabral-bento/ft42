# Escrever no ecrã com write

## A chamada

    #include <unistd.h>

    write(1, "ola\n", 4);

Três argumentos: **para onde**, **o quê**, **quantos bytes**.

    ssize_t write(int fd, const void *buf, size_t count);

## O primeiro argumento é um descritor

| número | é |
|---|---|
| 0 | stdin |
| 1 | stdout — o ecrã |
| 2 | stderr — os erros |

`write(1, ...)` escreve no ecrã. `write(2, ...)` escreve nos erros, o que é o
certo para mensagens de erro: assim quem redirecionar a saída continua a vê-las.

## O terceiro argumento conta bytes

    write(1, "ola\n", 4);

Quatro, não três: `o`, `l`, `a` e a mudança de linha. O `\n` é **um** caractere.

Contar à mão é fonte de erros. Para uma string, usa o comprimento:

    write(1, s, strlen(s));

E para um caractere:

    write(1, &c, 1);

O `&` é obrigatório: o `write` quer um endereço, e `c` é um valor. Sem o `&`, o
compilador queixa-se — e com razão.

## O que o write devolve

Devolve quantos bytes escreveu, ou `-1` em caso de erro.

Isso importa no `ft_printf`, que tem de devolver o número de caracteres
impressos. Somam-se os retornos de cada `write`, e `-1` propaga-se como falha:

    n = write(1, s, len);
    if (n == -1)
        return (-1);

## write não tem buffer. printf tem.

Esta é a diferença que mais confunde, e dá bugs difíceis de perceber.

O `printf` acumula o que escreves num buffer e só o entrega ao sistema quando o
buffer enche, quando aparece um `\n`, ou quando o programa termina. O `write`
entrega imediatamente.

Misturar os dois no mesmo programa produz saída **fora de ordem**:

    printf("A");
    write(1, "B", 1);
    printf("C");

Imprime `BAC`: o `B` sai logo, e o `A` e o `C` ficam no buffer até ao fim.

É por isso que não se pode comparar um `ft_printf` com o `printf` real no mesmo
processo. Para comparar, cada um corre no seu processo, ou chama-se
`fflush(stdout)` antes de cada `write`.

## Porque é que a 42 usa write

Nos primeiros projetos, o `printf` não é permitido. A razão é pedagógica: o
`printf` faz formatação, conversão de números e gestão de buffer — e são
exactamente essas coisas que te vão pedir para escrever tu, no `ft_printf`.

Com o `write`, começas com a operação mais simples que existe: entregar bytes ao
sistema.
