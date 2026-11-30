# Declarar e chamar funções

## A forma

    int somar(int a, int b)
    {
        return (a + b);
    }

| parte | é |
|---|---|
| `int` | o tipo que devolve |
| `somar` | o nome |
| `(int a, int b)` | os parâmetros, com tipo |
| `return` | devolve o valor e termina a função |

## void nos dois lados

    void imprimir(char *s)      não devolve nada
    int  contar(void)           não recebe nada

`contar()` com parêntesis vazios funciona mas significa "parâmetros não
especificados" em C antigo. Escreve `void`; é o que a Norma espera e é
inequívoco.

## O protótipo

O C lê os ficheiros de cima para baixo. Para chamar uma função antes de ela
aparecer, declara-se primeiro:

    int somar(int a, int b);        protótipo: assinatura e ponto e vírgula

    int main(void)
    {
        return (somar(1, 2));
    }

    int somar(int a, int b)         definição: o corpo
    {
        return (a + b);
    }

Sem o protótipo: `implicit declaration of function 'somar'` — e com `-Werror`,
isso é um erro.

Os protótipos vivem num ficheiro `.h`, para poderem ser incluídos por vários
`.c`.

## Os argumentos são cópias

    void f(int n)
    {
        n = 99;             altera a cópia
    }

    int x = 1;
    f(x);                   x continua 1

C passa **por valor**. A função recebe uma cópia.

Para alterar o original, passa-se o endereço:

    void f(int *n)
    {
        *n = 99;
    }

    f(&x);                  agora x é 99

É por isso que o `ft_swap` recebe `int *a, int *b` e não `int a, int b`.

## Arrays são a excepção aparente

    void f(int a[])
    {
        a[0] = 99;          altera o original
    }

Não é uma excepção à regra: o que é copiado é o **ponteiro** para o primeiro
elemento. A função recebe uma cópia do endereço, e através dele chega ao array
verdadeiro.

## Devolve o que foi pedido

Uma função declarada `int` tem de devolver um `int` em **todos** os caminhos:

    int f(int n)
    {
        if (n > 0)
            return (1);
    }                       falta o caminho quando n <= 0

Com `-Wall -Werror`, isso é um erro. Sem ele, a função devolve lixo.

## Uma função faz uma coisa

A Norma da 42 limita cada função a **25 linhas** e a 4 parâmetros. Parece
arbitrário e tem um efeito concreto: obriga-te a separar responsabilidades.

Quando uma função não cabe em 25 linhas, quase sempre está a fazer duas coisas
que podiam ser duas funções — e as duas ficam mais fáceis de testar.
