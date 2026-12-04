# Ponteiros para funções

## o que é

Uma variável que guarda o endereço de uma função — e que se pode chamar. É
assim que se passa comportamento a uma função em C: o `ft_lstmap` recebe a
função que transforma, o `qsort` recebe a que compara.

## como se escreve

    int		dobro(int n) { return (n * 2); }

    int		(*f)(int);          /* ponteiro para função que recebe int e devolve int */

    f = dobro;                  /* o nome da função já é o endereço */
    f = &dobro;                 /* o mesmo, explícito */
    printf("%d", f(21));        /* chamar */
    printf("%d", (*f)(21));     /* o mesmo, à mão */

    void	ft_lstiter(t_list *lst, void (*f)(void *));
    char	*ft_strmapi(char const *s, char (*f)(unsigned int, char));

    int		(*tabela[4])(int);  /* array de 4 ponteiros para função */

## como funciona

**O tipo é a assinatura.** `int (*f)(int)` lê-se de dentro para fora: `f` é um
ponteiro para uma função que recebe um `int` e devolve um `int`. Os parênteses
em volta do `*` são obrigatórios — sem eles, `int *f(int)` é uma função que
devolve `int *`.

**O nome da função é o endereço.** Ao contrário dos arrays, não precisas do `&`
(embora funcione). E chamar através do ponteiro também dispensa o `*`: `f(21)` e
`(*f)(21)` são a mesma coisa.

**A assinatura tem de encaixer exactamente.** Passar uma função
`void (*)(char *)` onde se espera `void (*)(void *)` não compila — e é o aviso
mais confuso do C, porque a mensagem mostra dois tipos quase iguais.

**Um `typedef` torna isto legível.** `typedef int (*t_op)(int, int);` e depois
`t_op tabela[4];`. A Norma da 42 permite-o e é o que faz um minishell ter uma
tabela de builtins em vez de quinze `else if`.

**Não se pode converter para `void *` em C puro.** A norma não garante que um
ponteiro para função e um ponteiro para dados tenham o mesmo tamanho. O POSIX
garante (é o que faz o `dlsym` funcionar), mas o compilador avisa.

**O custo é uma chamada indirecta.** O processador não sabe para onde vai até
ler o ponteiro, por isso não pode prever o salto tão bem. Irrelevante numa
chamada por elemento; mede-se num ciclo apertado de milhões.

## exemplos

Aplicar uma função a cada elemento — o padrão `map`:

    void	aplica(int *tab, int n, int (*f)(int))
    {
    	int	i;

    	i = 0;
    	while (i < n)
    	{
    		tab[i] = f(tab[i]);
    		i++;
    	}
    }

Uma tabela de operações, que substitui uma cadeia de `if`:

    typedef int	(*t_op)(int, int);

    static int	soma(int a, int b) { return (a + b); }
    static int	sub(int a, int b) { return (a - b); }

    int	calcula(char operador, int a, int b)
    {
    	const char	*nomes = "+-";
    	t_op		ops[2] = {soma, sub};
    	int			i;

    	i = 0;
    	while (nomes[i])
    	{
    		if (nomes[i] == operador)
    			return (ops[i](a, b));
    		i++;
    	}
    	return (0);
    }

Uma comparação passada de fora — o que torna uma ordenação genérica:

    void	ordena(int *tab, int n, int (*antes)(int, int))
    {
    	int	i;
    	int	j;
    	int	t;

    	i = 0;
    	while (i < n)
    	{
    		j = i + 1;
    		while (j < n)
    		{
    			if (!antes(tab[i], tab[j]))
    			{
    				t = tab[i];
    				tab[i] = tab[j];
    				tab[j] = t;
    			}
    			j++;
    		}
    		i++;
    	}
    }

O `del` que a libft pede, e a razão de ele existir:

    void	ft_lstclear(t_list **lst, void (*del)(void *));
    /* a lista não sabe o que guarda, por isso não sabe como o libertar */

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `int *f(int)` | declara uma função que devolve `int *` | `int (*f)(int)` |
| `f = dobro()` | chama a função e guarda o resultado | `f = dobro` |
| assinatura com um parâmetro a mais | não compila, com erro confuso | copiar a assinatura do protótipo |
| `void *` para guardar a função | não é garantido pela norma | um ponteiro para função |
| chamar `f` sem verificar `NULL` | salto para o endereço 0 | `if (f) f(x);` |
| passar uma função `static` para fora | funciona, e o nome não é visível | está certo: o endereço é que viaja |
| esquecer o `typedef` num array | `int (*t[4])(int)` ilegível | `typedef` e `t_op t[4]` |

## ver também

- **declarar e chamar funções** — o que é uma função antes de ser endereço
- **ponteiros** — o que um endereço é
- **listas ligadas** — onde o `del` e o `f` aparecem na libft
- **structs** — guardar comportamento ao lado dos dados
- **algoritmos de ordenação e complexidade** — porque a comparação vem de fora
