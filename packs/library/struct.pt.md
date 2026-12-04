# Structs

## o que é

Uma `struct` é um tipo que juntas tu: vários valores com nome, guardados juntos
e tratados como um só. É a forma de parar de passar sete parâmetros a cada
função.

## como se escreve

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

## como funciona

**O `typedef` é o que te poupa o `struct` em cada uso.** Sem ele, escreves
`struct s_pilha a;` toda a vida. A Norma da 42 exige que os nomes de `struct`
comecem por `s_` e os de `typedef` por `t_`, e é por isso que vês sempre o par.

**O ponto e a flecha são a mesma coisa.** `p->x` é exactamente `(*p).x`. A
flecha existe porque a versão à mão precisa de parênteses — sem eles, `*p.x`
tentaria desreferenciar `p.x`.

**Uma struct copia-se por valor.** Passá-la a uma função copia todos os bytes,
e a função mexe na cópia. É por isso que se passa quase sempre um ponteiro: por
custo, e para a função poder alterar o original.

**O compilador acrescenta buracos.** Entre um `char` e um `int` há três bytes
de enchimento, para o `int` ficar num endereço múltiplo de 4. É por isso que
`sizeof` de uma struct pode ser maior que a soma dos campos, e que comparar duas
structs com `memcmp` pode dizer que são diferentes quando os campos são iguais —
o enchimento tem lixo.

**A ordem dos campos muda o tamanho.** `char, int, char` ocupa 12 bytes;
`char, char, int` ocupa 8. Declarar do maior para o menor é o hábito que evita
desperdício.

**Um ponteiro para struct incompleta basta para declarar.** Podes escrever
`struct s_no *next;` dentro da própria `struct s_no` — um ponteiro tem tamanho
conhecido mesmo quando o tipo ainda não está fechado. É o que torna as listas
ligadas possíveis.

## exemplos

O `t_list` da libft, que é a struct que vais ver mais vezes:

    typedef struct s_list
    {
    	void			*content;
    	struct s_list	*next;
    }	t_list;

Passar por ponteiro para poder alterar:

    void	empurra(t_pilha *p, int valor)
    {
    	p->valores[p->tamanho] = valor;
    	p->tamanho++;
    }

    empurra(&a, 42);      /* o & dá o endereço */

Uma struct que junta tudo o que um programa precisa — o padrão do minishell:

    typedef struct s_estado
    {
    	char	**ambiente;
    	int		ultimo_codigo;
    	int		entrada;
    	int		saida;
    }	t_estado;

    int	executa(t_estado *estado, char **comando);

Inicializar sem esquecer campos:

    t_pilha	nova;

    nova = (t_pilha){0};          /* C99: tudo a zeros, campo novo incluído */
    nova.valores = malloc(sizeof(int) * 100);
    if (!nova.valores)
    	return (0);

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `p.campo` num ponteiro | não compila | `p->campo` |
| `*p.campo` | desreferencia o campo errado | `(*p).campo` ou `p->campo` |
| passar a struct e esperar alteração | a função mexe na cópia | passar `&a` |
| `memcmp(&a, &b, sizeof(a))` | o enchimento tem lixo | comparar campo a campo |
| `t_pilha a;` e usar `a.tamanho` | lixo da stack | inicializar antes de ler |
| `struct s_no next;` dentro de si | tipo incompleto: não compila | `struct s_no *next;` |
| `sizeof(p)` para o tamanho da struct | dá 8, o do ponteiro | `sizeof(*p)` ou `sizeof(t_pilha)` |

## ver também

- **listas ligadas** — structs que apontam para structs
- **ponteiros** — o que a flecha faz por baixo
- **memória dinâmica (malloc, free)** — onde vivem as structs que duram
- **ficheiros de cabeçalho e guardas de inclusão** — onde a struct se declara
- **a Norma da 42** — as regras dos nomes `s_` e `t_`
