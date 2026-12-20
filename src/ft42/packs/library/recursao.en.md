# Recursion

## what it is

A function that calls itself. It is for problems that contain a smaller version
of themselves: walking a list, descending a tree, printing a number digit by
digit.

## how you write it

    int	factorial(int n)
    {
    	if (n <= 1)
    		return (1);              /* o caso base: para aqui */
    	return (n * factorial(n - 1));   /* o caso recursivo */
    }

    void	ft_putnbr(int n)
    {
    	if (n >= 10)
    		ft_putnbr(n / 10);       /* primeiro os dígitos de cima */
    	ft_putchar(n % 10 + '0');    /* depois este */
    }

    int	tamanho(t_list *lst)
    {
    	if (!lst)
    		return (0);
    	return (1 + tamanho(lst->next));
    }

## how it works

**Every recursion needs a base case.** It is the branch that does not call
itself. Without one, the function descends forever — until the stack runs out.

**Each call has its own variables.** An `int i` in a recursive function exists
once per call, in a frame of its own on the stack. That is what makes recursion
possible, and that is what makes it cost.

**The limit is the stack, not your patience.** A process's stack is a few
megabytes (8 MB is normal on Linux). Each call takes a few dozen bytes, so the
maximum depth is in the hundreds of thousands. Past that, the program dies with
`SIGSEGV` — a stack overflow.

**Work before or after the call changes the order.** In `ft_putnbr`, the call
comes before the `ft_putchar`, and that is what makes the digits come out in the
right order. Swapping the two lines prints the number backwards.

**Tail recursion is not optimised in C — not with any guarantee.** In
functional languages, a call that is the last thing a function does becomes a
loop. GCC does it with `-O2`, sometimes. You cannot count on it.

**Any recursion can be written as a loop.** With an explicit stack, always.
Recursion is not more powerful — it is shorter when the problem has the right
shape, and more confusing when it does not.

## examples

Summing a linked list, which is natural recursion:

    int	soma(t_list *lst)
    {
    	if (!lst)
    		return (0);
    	return (*(int *)lst->content + soma(lst->next));
    }

Searching a binary tree — the case where recursion is clearly better:

    t_no	*procura(t_no *raiz, int valor)
    {
    	if (!raiz || raiz->valor == valor)
    		return (raiz);
    	if (valor < raiz->valor)
    		return (procura(raiz->esquerda, valor));
    	return (procura(raiz->direita, valor));
    }

Recursive Fibonacci — the example that shows the danger:

    int	fib(int n)
    {
    	if (n < 2)
    		return (n);
    	return (fib(n - 1) + fib(n - 2));
    }
    /* fib(40) faz mais de 300 milhões de chamadas */

The same thing, iterative, in `n` steps:

    int	fib(int n)
    {
    	int	a = 0;
    	int	b = 1;
    	int	t;

    	while (n-- > 0)
    	{
    		t = a + b;
    		a = b;
    		b = t;
    	}
    	return (a);
    }

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| recursion with no base case | stack overflow and `SIGSEGV` | an `if` that returns without calling |
| the base case after the call | it is never reached | test **before** descending |
| `f(n)` instead of `f(n - 1)` | infinite call with the same value | move towards the base case |
| recursive `fib` for large `n` | minutes or hours | iterative version, or memoisation |
| recursion over a large array | stack exhausted | a loop |
| forgetting the `return` before the call | returns garbage | `return (f(...));` |
| allocating before the recursive error case | a leak at every level | free on the way back up |

## see also

- **linked lists** — the structure where recursion reads best
- **stack and heap** — where call frames live
- **syntax trees** — real recursion, in minishell
- **loops (while, for)** — the alternative, always available
- **declaring and calling functions** — what happens in a call
