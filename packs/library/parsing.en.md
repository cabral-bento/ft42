# Parsing text

## what it is

Turning text into something the program can work with: numbers, words,
commands, a tree. It starts at an `atoi` that knows how to fail and ends at the
minishell.

## how you write it

    /* 1. medir, 2. validar, 3. converter — por esta ordem */

    int	le_numero(const char *s, int *fora)
    {
    	long	valor;
    	int		digitos;

    	valor = 0;
    	digitos = 0;
    	while (*s >= '0' && *s <= '9')
    	{
    		valor = valor * 10 + (*s - '0');
    		s++;
    		digitos++;
    	}
    	if (!digitos || *s)        /* nada, ou lixo depois */
    		return (0);
    	*fora = (int)valor;
    	return (1);
    }

    /* o ciclo de qualquer parser: salta separadores, lê um campo, repete */
    while (*s)
    {
    	while (*s && separador(*s))
    		s++;
    	inicio = s;
    	while (*s && !separador(*s))
    		s++;
    	trata(inicio, s - inicio);
    }

## how it works

**Validating is not optional, it is the job.** A parser that accepts everything
is not a parser, it is optimistic conversion. The difference between `atoi` and
a parser is that the second can say «this is not a number».

**Say **what** and **where**.** A parser's right return value is rarely just
the value: it is the value plus whether it worked, or the value plus where it
stopped. That is why `strtol` takes a `char **endptr` — so the caller knows how
far it read.

**Separate measuring from building.** Counting the words in a first pass and
allocating once is simpler and safer than growing as you go. It is what makes
`ft_split` fit in your head.

**State becomes unavoidable past a point.** «I am inside a word», «I am inside
quotes», «the previous one was a backslash». When the flags go past three, what
you have is a **state machine** — and writing it as one is shorter than the
chain of `if`s.

**Quotes change everything.** `echo "a b"` has two arguments for a naive parser
and one for the correct one. Splitting on spaces only works until someone can
write a space inside a field — and that is where the minishell starts being
hard.

**Failing early beats failing late.** A parser that validates everything before
acting can refuse without undoing anything. One that converts as it goes has to
clean up what it already did — and that is where leaks are born.

## examples

`push_swap`: validate **every** argument before pushing any.

    int	i;
    int	valor;

    i = 1;
    while (i < ac)
    {
    	if (!le_numero(av[i], &valor))
    		return (erro());       /* nada foi construído ainda */
    	i++;
    }
    /* só agora se constrói a pilha */

Splitting a line into fields, without allocating:

    const char	*inicio;

    while (*s)
    {
    	while (*s == ',')
    		s++;
    	inicio = s;
    	while (*s && *s != ',')
    		s++;
    	usa(inicio, (size_t)(s - inicio));
    }

A tiny state machine, which is what quotes demand:

    int		dentro;    /* 0 fora, 1 em ', 2 em " */
    char	c;

    dentro = 0;
    while (*s)
    {
    	c = *s;
    	if (!dentro && (c == '\'' || c == '"'))
    		dentro = 1 + (c == '"');
    	else if ((dentro == 1 && c == '\'') || (dentro == 2 && c == '"'))
    		dentro = 0;
    	else
    		acumula(c);
    	s++;
    }

And the question that decides the design: who owns the result?

    char	**ft_split(const char *s, char c);   /* devolve memória nova */
    void	percorre(const char *s, void (*f)(const char *, size_t));
    /* a segunda não aloca nada — e por isso não pode falhar */

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `atoi` to validate | `atoi("abc")` gives 0, so does `atoi("0")` | a parser that returns success |
| accepting `"12abc"` as 12 | the loop ends and nobody checks | require `'\0'` at the end |
| not requiring a digit | `"-"` and `""` pass | count the digits |
| building and validating together | has to clean up on error | validate everything first |
| splitting on spaces with quotes | `"a b"` becomes two fields | a state machine |
| ignoring overflow | `"99999999999"` gives garbage | accumulate in `long` and compare |
| each field a fresh allocation with no plan | leak on the error path | measure, allocate, fill |

## see also

- **strings in C and the null terminator** — the raw material
- **characters and the ASCII table** — from `'7'` to 7
- **argc and argv** — a parser's most common input
- **syntax trees** — where this leads, in minishell
- **dynamic memory (malloc, free)** — who ends up owning the result
