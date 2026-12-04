# Static variables and state between calls

## what it is

A variable declared `static` inside a function: it exists once, lasts for the
whole program, and only that function sees it. It is C's only mechanism for a
function to remember something without taking it as a parameter or using a
global.

## how you write it

    int	contador(void)
    {
    	static int	vezes;      /* criada uma vez, começa a ZERO */

    	vezes++;
    	return (vezes);
    }

    static int	escondida = 42;   /* fora de função: só este ficheiro a vê */

    static void	ajuda(void)       /* função que não sai do ficheiro */
    {
    }

    char	*get_next_line(int fd)
    {
    	static char	*resto;       /* o que sobrou da chamada anterior */

    	/* ... */
    }

## how it works

**It lasts for the whole program, but is visible only there.** The lifetime is
global, the visibility is local. That combination is what makes it useful:
nobody outside touches it, and it does not vanish when the function returns.

**It starts at zero, guaranteed.** A local starts with whatever was on the
stack; a `static` with no initialiser starts at zero (or `NULL`, for pointers).
It is in the standard, and that is why `static int n;` without `= 0` is
correct.

**The initialiser must be a constant.** `static int n = 5;` compiles;
`static int n = f();` does not. It is initialised before the program starts,
when there is nobody to call anything yet.

**The word `static` means two things.** Inside a function it is about lifetime.
Outside one — before a global variable or a function — it is about visibility:
this file only. Same word, two different things.

**It is not a disguised global, as far as the Norm is concerned.** 42's Norm
forbids global variables and allows `static`. The difference it protects is
real: a global can be changed by any file in the project; a `static` only by the
function that declares it.

**It kills reentrancy.** A function with state cannot be called by two threads
at once, nor reset, nor used in two independent places. `get_next_line` with one
`static` cannot read two files in parallel — which is why the project's bonus
asks for a version with one state per descriptor.

## examples

Remembering between calls, which is `get_next_line`'s heart:

    char	*proxima_linha(int fd)
    {
    	static char	*resto;
    	char		*linha;

    	resto = enche_ate_newline(fd, resto);
    	linha = corta_ate_newline(resto);
    	resto = avanca(resto);
    	return (linha);
    }

Initialising once, whatever it costs:

    int	tabela(int i)
    {
    	static int	valores[256];
    	static int	pronta;

    	if (!pronta)
    	{
    		enche(valores);
    		pronta = 1;
    	}
    	return (valores[i]);
    }

A whole file kept hidden, which is the most common use at 42:

    static int	e_branco(char c)      /* não aparece nos símbolos do .o */
    {
    	return (c == ' ' || c == '\t');
    }

And what `static` does **not** solve: two independent calls.

    /* isto lê dois ficheiros e mistura-os, porque o `resto` é um só */
    linha_a = proxima_linha(fd_a);
    linha_b = proxima_linha(fd_b);

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `static char *resto;` and never freeing | a leak at program exit | free when the reading ends |
| relying on a local to remember | lost at every call | `static` |
| `static int n = calcula();` | does not compile | initialise on the first call |
| one `static` shared by two fds | mixes the two files | state per descriptor |
| a global with no `static` in a 42 project | fails the Norm | `static` |
| expecting the `static` to reset | it lasts the whole program | a function that resets it |
| `static` in a recursive function | it is **one** for every call | a parameter, if it is per call |

## see also

- **reading from a file (open, read, close)** — where `static` earns its place
- **scope and variable lifetime** — the other durations
- **stack and heap** — where a `static` does **not** live
- **42's Norm** — why `static` passes and global does not
- **threads** — why hidden state becomes a problem
