# Stack e heap

## Duas zonas de memória, com regras diferentes

| | stack (pilha) | heap (monte) |
|---|---|---|
| quem gere | o compilador | tu |
| tempo de vida | até a função sair | até fazeres `free` |
| tamanho | pequeno (uns 8 MB) | limitado pela máquina |
| velocidade | muito rápido | mais lento |
| como se usa | `int x;` | `malloc` |

## A stack

Cada chamada de função empilha um **frame**: as variáveis locais, os
argumentos, e o endereço de retorno. Quando a função termina, o frame é
desempilhado.

    void f(void)
    {
        int x = 1;      vive no frame de f
    }                   desaparece aqui

É rápido porque é só mover um apontador. E é automático: não há como esquecer de
libertar.

A limitação é o tempo de vida. Um endereço de uma variável local deixa de ser
válido quando a função sai:

    char *mau(void)
    {
        char buffer[10];
        return (buffer);        ← inválido
    }

## Stack overflow

A pilha é pequena. Duas formas de a esgotar:

**Recursão sem fim.** Cada chamada empilha um frame; sem caso de parada, a pilha
enche.

    void f(void) { f(); }       stack overflow

**Arrays locais enormes.**

    void f(void)
    {
        int enorme[10000000];   10 MB na pilha: estoura
    }

Para dados grandes, a heap.

## A heap

    char *s = malloc(100);
    ...
    free(s);

Pedes um bloco, usas, devolves. O bloco vive até ao `free`, independentemente de
que funções entraram e saíram.

É isto que permite uma função devolver memória:

    char *bom(void)
    {
        char *s = malloc(10);

        if (!s)
            return (NULL);
        s[0] = '\0';
        return (s);           ← válido: a memória é da heap
    }

**Quem recebe fica responsável por libertar.** É um contrato implícito, e vale a
pena documentá-lo: "o chamador deve libertar o resultado".

## Os problemas da heap

**Fuga de memória.** Alocar e não libertar. O programa cresce até acabar a
memória. Num exercício não se nota; num servidor que corre meses, mata a máquina.

**Double free.** Libertar duas vezes o mesmo bloco. Corrompe as estruturas
internas do alocador e o programa aborta, muitas vezes bem longe da causa.

**Use after free.** Usar o ponteiro depois do `free`. O endereço continua lá, a
memória já não é tua.

O hábito que evita os dois últimos: **pôr o ponteiro a NULL depois de libertar.**

    free(s);
    s = NULL;

`free(NULL)` é seguro e não faz nada, por isso um double free passa a ser
inofensivo.

## Como se encontram

    cc -fsanitize=address -g main.c -o programa
    ./programa

    valgrind --leak-check=full ./programa

O sanitizer é mais rápido e dá a linha exacta. O valgrind não precisa de
recompilar e encontra mais tipos de problema. Usa os dois.

## Onde vivem as outras coisas

Além da stack e da heap, um programa tem:

- a zona de **código**, só de leitura;
- as **constantes**, incluindo as strings literais — é por isso que
  `char *s = "ola"; s[0] = 'O';` rebenta;
- as variáveis **globais e `static`**, que duram o programa inteiro.
