# Memory leaks and how to find them

## what it is

A leak is memory asked of the system and never given back. The program keeps
working — until it does not. At 42, a leak fails a project that passes every
output test.

## how you write it

    valgrind --leak-check=full ./programa          o relatório completo
    valgrind --leak-check=full --show-leak-kinds=all ./programa
    cc -g3 -fsanitize=address ficheiros.c          o ASan, mais rápido
    ASAN_OPTIONS=detect_leaks=1 ./a.out            ligar a detecção

    ==1234== HEAP SUMMARY:
    ==1234==     in use at exit: 42 bytes in 1 blocks
    ==1234==   total heap usage: 3 allocs, 2 frees, 1,066 bytes allocated
    ==1234==
    ==1234== 42 bytes in 1 blocks are definitely lost
    ==1234==    at 0x...: malloc (vg_replace_malloc.c:381)
    ==1234==    by 0x...: ft_strdup (ft_strdup.c:12)
    ==1234==    by 0x...: main (main.c:7)

## how it works

**Every `malloc` needs a `free`.** Not «roughly»: one for one. Valgrind's
`total heap usage` prints both numbers, and they have to match.

**A leak is losing the address, not forgetting the `free`.** After
`p = malloc(10); p = malloc(20);` the first block is unreachable: no pointer
holds it, and no later `free` can give it back.

**The system reclaims everything at the end.** When the process dies, the
kernel takes all its memory back. A leak in a program that runs for a second is
invisible; the same leak in a server that runs for months eats the machine.

**«Definitely lost» and «still reachable» are different.** The first is a real
leak. The second is memory still reachable when the program ends — at 42 it
counts as a leak, because the subject requires everything to be freed.

**ASan is fast, valgrind is thorough.** ASan instruments at compile time (two
to three times slower) and also catches writes past the end of a block.
Valgrind runs the binary on a virtual machine (twenty to fifty times slower)
and sees more.

**Freeing twice is worse than not freeing.** A repeated `free` corrupts the
allocator's internal structures, and the crash shows up much later, in some
unrelated `malloc`.

## examples

The classic leak: the return value you drop.

    char	*s;

    s = ft_strdup("ola");
    s = ft_strdup("mundo");    /* o primeiro bloco perdeu-se */
    free(s);                   /* liberta um, falta outro */

The leak on the error path, which is the most common one:

    char	**tab;

    tab = malloc(sizeof(char *) * 3);
    if (!tab)
    	return (NULL);
    tab[0] = ft_strdup("a");
    tab[1] = ft_strdup("b");
    if (!tab[1])
    	return (NULL);         /* perde o tab e o tab[0] */

And the fix: free what you already hold before giving up.

    if (!tab[1])
    {
    	free(tab[0]);
    	free(tab);
    	return (NULL);
    }

Freeing a `char **` is a loop, and only then the array:

    void	liberta_tab(char **tab)
    {
    	int	i;

    	if (!tab)
    		return ;
    	i = 0;
    	while (tab[i])
    	{
    		free(tab[i]);
    		i++;
    	}
    	free(tab);
    }

The pattern that prevents use-after-free:

    free(no);
    no = NULL;        /* agora um `if (no)` detecta-o */

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `free(tab)` on a `char **` | frees the array, loses the strings | a loop freeing each one |
| `return (NULL)` after allocating | leak on the error path | free before giving up |
| `free(p)` then using `p` | *use after free*: garbage or crash | `p = NULL` after the `free` |
| `free(p)` twice | corrupts the allocator | free once, set to `NULL` |
| `free(p + 1)` | that is not the address `malloc` gave | free the original pointer |
| `malloc` without checking the return | segfault when memory runs out | `if (!p) return (NULL);` |
| freeing stack memory | immediate crash | only free what came from `malloc` |

## see also

- **dynamic memory (malloc, free)** — who asks and who gives back
- **stack and heap** — why only one of them is freed
- **debugging with gdb and sanitizers** — the tools, in detail
- **linked lists** — the structure where leaks hide best
- **pointers** — what is lost when an address is lost
