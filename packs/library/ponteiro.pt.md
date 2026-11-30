# Ponteiros

## Um ponteiro guarda um endereço

    int     n = 42;
    int     *p = &n;

| escrita | significa |
|---|---|
| `&n` | o **endereço** de `n` |
| `int *p` | `p` é um ponteiro para `int` |
| `*p` | o **valor** que está nesse endereço |

Na memória:

    n em 0x7ffd1000:  [42]
    p em 0x7ffd1008:  [0x7ffd1000]  ──→ aponta para o n

`*p` vale 42. E `*p = 99` muda o `n`.

## O asterisco tem dois sentidos

Isto confunde todos, e vale a pena separar:

    int *p;         na DECLARAÇÃO: "p é um ponteiro"
    *p = 5;         no USO: "o valor apontado por p"

São o mesmo símbolo com dois papéis diferentes. Por isso se escreve `int *p` e
não `int* p`: o `*` liga-se ao nome, não ao tipo. Numa declaração de dois,
vê-se porquê:

    int *a, b;      a é ponteiro, b é um int normal

## Para que servem

**Alterar o original numa função.** C passa tudo por valor, por isso uma função
recebe cópias. Para alterar o que o chamador tem, recebe-se o endereço:

    void dobrar(int *n)
    {
        *n = *n * 2;
    }

    dobrar(&x);

É por isso que o `ft_swap` recebe `int *a, int *b`.

**Trabalhar com arrays e strings.** O nome de um array converte-se no endereço
do primeiro elemento, e é assim que uma string chega a uma função.

**Devolver memória que sobrevive à função**, com o `malloc`.

## NULL: o ponteiro que não aponta para nada

    char *s = NULL;

`NULL` é o ponteiro inválido por convenção. Seguir um ponteiro nulo — `*s` —
é um segfault imediato.

É por isso que o idioma mais importante de C é verificar antes de usar:

    if (s == NULL)
        return (NULL);

Ou, mais curto, `if (!s)`, porque `NULL` é falso.

E com o curto-circuito do `&&`, isto fica numa linha:

    if (!s || !s[0])
        return (0);

Se `s` for NULL, o lado direito nunca é avaliado.

## void *: um ponteiro sem tipo

    void *memset(void *s, int c, size_t n);

`void *` é um endereço sem dizer para o quê. Serve para funções que trabalham
com memória crua, seja do que for.

Não se pode fazer `*p` num `void *` — o compilador não sabe quantos bytes ler.
Converte-se primeiro:

    unsigned char *q = (unsigned char *)s;

É o que todas as funções `mem*` do libft fazem na primeira linha.

## Os três erros que mais custam

**Seguir NULL.** Segfault imediato. Verifica sempre.

**Seguir memória libertada.** Depois de `free(p)`, o `p` continua a ter o
endereço, mas a memória já não é tua. Chama-se *use after free*.

**Devolver o endereço de uma variável local.** Ela deixa de existir quando a
função sai.

Os três são detectados pelo AddressSanitizer:

    cc -fsanitize=address -g main.c -o programa

Vale sempre a pena enquanto desenvolves.
