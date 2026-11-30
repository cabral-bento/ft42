# Escopo e tempo de vida das variáveis

## Escopo: onde o nome é visível

    void f(void)
    {
        int x;          visível só dentro de f
    }

    int g(void)
    {
        return (x);     erro: x não existe aqui
    }

Uma variável declarada dentro de uma função é **local** a ela. Duas funções
podem ter variáveis com o mesmo nome sem se tocarem.

## Tempo de vida: quanto tempo o valor existe

    void f(void)
    {
        int x = 1;
    }                   aqui o x deixa de existir

Uma variável local vive na **pilha** (*stack*), e desaparece quando a função
termina. Isso tem uma consequência que é a causa de bugs reais:

    char *mau(void)
    {
        char buffer[10] = "ola";
        return (buffer);        ← devolve um endereço que já não é válido
    }

O `buffer` deixa de existir quando a função sai. O endereço devolvido aponta
para memória que vai ser reutilizada pela chamada seguinte.

O compilador avisa com `-Wall`:
`function returns address of local variable`.

Para devolver memória que sobrevive à função, precisas do `malloc`.

## Não inicializada contém lixo

    int x;              o que estava naquele sítio da pilha
    int y = 0;          zero, garantido

Ler uma variável local não inicializada é comportamento indefinido. Os bugs que
vêm daí são dos piores de encontrar, porque às vezes o lixo é zero e o programa
parece funcionar.

A Norma da 42 obriga a declarar tudo no topo da função, e nessa estrutura o
hábito é declarar em cima e atribuir logo abaixo:

    int     i;

    i = 0;

## static: o valor sobrevive

    int contar(void)
    {
        static int n = 0;

        n++;
        return (n);
    }

Uma variável `static` dentro de uma função é inicializada **uma vez** e mantém o
valor entre chamadas. Chamar `contar()` três vezes devolve 1, 2, 3.

Não vive na pilha: vive numa zona que dura o programa inteiro. O escopo continua
a ser local — só aquela função a vê.

É isto que o `get_next_line` usa para se lembrar do que sobrou da leitura
anterior.

## static num ficheiro

    static int ajudante(int n)
    {
        return (n * 2);
    }

Fora de uma função, `static` significa outra coisa: a função ou variável só é
visível **neste ficheiro**. Não entra no `.o` como símbolo público, e outro
ficheiro não a pode chamar.

É a forma de ter funções auxiliares que não poluem o espaço de nomes do projeto —
e a Norma da 42 exige que as funções auxiliares de um ficheiro sejam `static`.

## Blocos

    if (x)
    {
        int temp = 1;       só existe dentro destas chaves
    }

Qualquer par de chaves cria um escopo. Uma variável declarada lá dentro
desaparece no fecho.
