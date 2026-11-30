# A função main e o primeiro programa

## O ponto de entrada

    int main(void)
    {
        return (0);
    }

Todo o programa em C começa no `main`. O sistema chama-a, e quando ela acaba o
programa termina.

Não é um nome escolhido por convenção: o *linker* procura literalmente o símbolo
`main`. Sem ele, recebes `undefined reference to main`.

## O que o return significa

O número que o `main` devolve é o **código de saída** do programa. `0` significa
sucesso; qualquer outro significa falha.

    $ ./programa
    $ echo $?
    0

É isto que faz `make && ./programa` funcionar: o `&&` só corre o segundo se o
primeiro devolveu zero.

Por convenção, os programas usam códigos diferentes para problemas diferentes —
`1` para uso errado, `2` para ficheiro em falta, por exemplo. Quem chama o
programa pode distinguir os casos.

## As duas formas

    int main(void)                      sem argumentos
    int main(int argc, char **argv)      com argumentos da linha de comandos

A segunda é o tema da página sobre `argc` e `argv`.

Escrever `int main()` com parêntesis vazios funciona, mas `void` é explícito e é
o que a Norma da 42 espera.

## O primeiro programa que imprime

Com a biblioteca padrão:

    #include <stdio.h>

    int main(void)
    {
        printf("ola\n");
        return (0);
    }

Nos projetos da 42, muitas vezes o `printf` não é permitido. Usa-se o `write`:

    #include <unistd.h>

    int main(void)
    {
        write(1, "ola\n", 4);
        return (0);
    }

O `1` é o descritor do stdout, e o `4` é o número de bytes — contando o `\n`.

## O \n não é decoração

Sem ele, a saída fica na mesma linha da prompt:

    $ ./programa
    ola$

Imprime sempre a mudança de linha no fim. É o que todos os programas de terminal
fazem, e é o que os testes esperam.

## Compilar e correr

    cc -Wall -Wextra -Werror main.c -o programa
    ./programa

O `./` é obrigatório, porque a shell não procura programas na pasta actual.
