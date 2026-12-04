# Structs

## what it is

A `struct` is a type you build yourself: several named values, stored together
and handled as one. It is how you stop passing seven parameters to every
function.

## how you write it

    typedef struct s_pilha
    {
    	int		*valores;
    	int		tamanho;
    	char	nome;
    }	t_pilha;

    t_pilha		a;
    t_pilha		*p;

    a.tamanho = 0;        /* num valor: ponto */
    p->tamanho = 0;       /* num ponteiro: flecha */
    (*p).tamanho = 0;     /* o mesmo, escrito à mão */

    t_pilha		vazia;

    vazia = (t_pilha){0};              /* tudo a zeros */
    ft_memset(&a, 0, sizeof(a));       /* o mesmo, à moda antiga */

## how it works

**The `typedef` is what saves you writing `struct` every time.** Without it you
write `struct s_pilha a;` forever. 42's Norm requires `struct` names to start
with `s_` and `typedef` names with `t_`, which is why you always see the pair.

**The dot and the arrow are the same thing.** `p->x` is exactly `(*p).x`. The
arrow exists because the hand-written version needs parentheses — without them,
`*p.x` would try to dereference `p.x`.

**A struct is copied by value.** Passing it to a function copies every byte, and
the function works on the copy. That is why you almost always pass a pointer:
for the cost, and so the function can change the original.

**The compiler adds holes.** Between a `char` and an `int` there are three
padding bytes, so the `int` lands on an address divisible by 4. That is why
`sizeof` a struct can exceed the sum of its fields, and why comparing two
structs with `memcmp` can say they differ when the fields match — the padding
holds garbage.

**Field order changes the size.** `char, int, char` takes 12 bytes;
`char, char, int` takes 8. Declaring from largest to smallest is the habit that
avoids waste.

**A pointer to an incomplete struct is enough to declare.** You can write
`struct s_no *next;` inside `struct s_no` itself — a pointer has a known size
even when the type is not finished yet. That is what makes linked lists
possible.

## examples

The libft `t_list`, the struct you will see most often:

    typedef struct s_list
    {
    	void			*content;
    	struct s_list	*next;
    }	t_list;

Passing by pointer so you can change it:

    void	empurra(t_pilha *p, int valor)
    {
    	p->valores[p->tamanho] = valor;
    	p->tamanho++;
    }

    empurra(&a, 42);      /* o & dá o endereço */

A struct holding everything a program needs — the minishell pattern:

    typedef struct s_estado
    {
    	char	**ambiente;
    	int		ultimo_codigo;
    	int		entrada;
    	int		saida;
    }	t_estado;

    int	executa(t_estado *estado, char **comando);

Initialising without forgetting a field:

    t_pilha	nova;

    nova = (t_pilha){0};          /* C99: tudo a zeros, campo novo incluído */
    nova.valores = malloc(sizeof(int) * 100);
    if (!nova.valores)
    	return (0);

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `p.campo` on a pointer | does not compile | `p->campo` |
| `*p.campo` | dereferences the wrong thing | `(*p).campo` or `p->campo` |
| passing the struct and expecting a change | the function edits the copy | pass `&a` |
| `memcmp(&a, &b, sizeof(a))` | the padding holds garbage | compare field by field |
| `t_pilha a;` then reading `a.tamanho` | stack garbage | initialise before reading |
| `struct s_no next;` inside itself | incomplete type: does not compile | `struct s_no *next;` |
| `sizeof(p)` for the struct's size | gives 8, the pointer's | `sizeof(*p)` or `sizeof(t_pilha)` |

## see also

- **linked lists** — structs pointing at structs
- **pointers** — what the arrow does underneath
- **dynamic memory (malloc, free)** — where long-lived structs live
- **header files and include guards** — where a struct is declared
- **42's Norm** — the `s_` and `t_` naming rules
