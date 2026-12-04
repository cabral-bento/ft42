# Function pointers

## what it is

A variable that holds the address of a function — and that you can call. It is
how you pass behaviour to a function in C: `ft_lstmap` takes the function that
transforms, `qsort` takes the one that compares.

## how you write it

    int		dobro(int n) { return (n * 2); }

    int		(*f)(int);          /* ponteiro para função que recebe int e devolve int */

    f = dobro;                  /* o nome da função já é o endereço */
    f = &dobro;                 /* o mesmo, explícito */
    printf("%d", f(21));        /* chamar */
    printf("%d", (*f)(21));     /* o mesmo, à mão */

    void	ft_lstiter(t_list *lst, void (*f)(void *));
    char	*ft_strmapi(char const *s, char (*f)(unsigned int, char));

    int		(*tabela[4])(int);  /* array de 4 ponteiros para função */

## how it works

**The type is the signature.** `int (*f)(int)` reads from the inside out: `f` is
a pointer to a function taking an `int` and returning an `int`. The parentheses
around the `*` are mandatory — without them, `int *f(int)` is a function
returning `int *`.

**A function's name is its address.** Unlike arrays, you do not need the `&`
(though it works). And calling through the pointer does not need the `*` either:
`f(21)` and `(*f)(21)` are the same thing.

**The signature must match exactly.** Passing a `void (*)(char *)` where a
`void (*)(void *)` is expected does not compile — and it is C's most confusing
warning, because the message shows two nearly identical types.

**A `typedef` makes this readable.** `typedef int (*t_op)(int, int);` and then
`t_op tabela[4];`. 42's Norm allows it, and it is what lets a minishell have a
table of builtins instead of fifteen `else if`s.

**You cannot convert it to `void *` in pure C.** The standard does not guarantee
that a function pointer and a data pointer are the same size. POSIX does (that
is what makes `dlsym` work), but the compiler warns.

**The cost is an indirect call.** The processor does not know where it is going
until it reads the pointer, so it predicts the jump less well. Irrelevant for
one call per element; measurable in a tight loop over millions.

## examples

Applying a function to every element — the `map` pattern:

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

A table of operations, replacing a chain of `if`s:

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

A comparison passed in from outside — what makes a sort generic:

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

The `del` libft asks for, and the reason it exists:

    void	ft_lstclear(t_list **lst, void (*del)(void *));
    /* a lista não sabe o que guarda, por isso não sabe como o libertar */

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `int *f(int)` | declares a function returning `int *` | `int (*f)(int)` |
| `f = dobro()` | calls it and stores the result | `f = dobro` |
| a signature with one extra parameter | does not compile, with a confusing error | copy the signature from the prototype |
| `void *` to hold a function | not guaranteed by the standard | a function pointer |
| calling `f` without a `NULL` check | jumps to address 0 | `if (f) f(x);` |
| passing a `static` function outwards | works, and the name stays invisible | that is right: the address travels |
| no `typedef` for an array | `int (*t[4])(int)` is unreadable | `typedef` and `t_op t[4]` |

## see also

- **declaring and calling functions** — what a function is before it is an address
- **pointers** — what an address is
- **linked lists** — where `del` and `f` show up in libft
- **structs** — keeping behaviour next to data
- **sorting algorithms and complexity** — why the comparison comes from outside
