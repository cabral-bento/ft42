# Fugas de memória e como as encontrar

## o que é

Uma fuga é memória pedida ao sistema e nunca devolvida. O programa continua a
funcionar — até que não. Na 42, uma fuga reprova um projeto que passa todos os
testes de output.

## como se escreve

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

## como funciona

**Cada `malloc` precisa de um `free`.** Não «mais ou menos»: um por um. O
`total heap usage` do valgrind mostra os dois números, e têm de ser iguais.

**A fuga é perder o endereço, não esquecer o `free`.** Depois de
`p = malloc(10); p = malloc(20);` o primeiro bloco é inalcançável: não há
nenhum ponteiro para ele, e nem com um `free` depois se consegue devolver.

**O sistema devolve tudo no fim.** Quando o processo morre, o kernel recupera
toda a memória. Uma fuga num programa que corre num segundo é invisível; a
mesma fuga num servidor que corre meses consome a máquina.

**«Definitely lost» e «still reachable» são diferentes.** O primeiro é uma
fuga a sério. O segundo é memória ainda alcançável no fim do programa — na 42
conta como fuga, porque o subject exige que tudo seja libertado.

**O ASan é rápido e o valgrind é minucioso.** O ASan instrumenta na compilação
(duas a três vezes mais lento) e apanha também escritas fora do bloco. O
valgrind corre o binário numa máquina virtual (vinte a cinquenta vezes mais
lento) e vê mais.

**Libertar duas vezes é pior que não libertar.** Um `free` repetido corrompe as
estruturas internas do alocador, e o crash aparece muito depois, noutro
`malloc` qualquer.

## exemplos

A fuga clássica: o retorno que se perde.

    char	*s;

    s = ft_strdup("ola");
    s = ft_strdup("mundo");    /* o primeiro bloco perdeu-se */
    free(s);                   /* liberta um, falta outro */

A fuga no caminho do erro, que é a mais comum:

    char	**tab;

    tab = malloc(sizeof(char *) * 3);
    if (!tab)
    	return (NULL);
    tab[0] = ft_strdup("a");
    tab[1] = ft_strdup("b");
    if (!tab[1])
    	return (NULL);         /* perde o tab e o tab[0] */

E a correcção: libertar o que já se tem antes de desistir.

    if (!tab[1])
    {
    	free(tab[0]);
    	free(tab);
    	return (NULL);
    }

Libertar um `char **` é um ciclo e só depois o array:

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

O padrão que evita o uso depois do `free`:

    free(no);
    no = NULL;        /* agora um `if (no)` detecta-o */

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `free(tab)` num `char **` | liberta o array, perde as strings | ciclo a libertar cada uma |
| `return (NULL)` depois de alocar | fuga no caminho do erro | libertar antes de desistir |
| `free(p)` e usar `p` depois | *use after free*: lixo ou crash | `p = NULL` depois do `free` |
| `free(p)` duas vezes | corrompe o alocador | libertar uma vez, pôr a `NULL` |
| `free(p + 1)` | o endereço não é o do `malloc` | libertar o ponteiro original |
| `malloc` sem verificar o retorno | segfault quando a memória acaba | `if (!p) return (NULL);` |
| libertar memória da stack | crash imediato | só se liberta o que veio do `malloc` |

## ver também

- **memória dinâmica (malloc, free)** — quem pede e quem devolve
- **stack e heap** — porque é que só uma delas se liberta
- **depurar com gdb e sanitizers** — as ferramentas, em detalhe
- **listas ligadas** — a estrutura onde as fugas se escondem melhor
- **ponteiros** — o que se perde quando se perde um endereço
