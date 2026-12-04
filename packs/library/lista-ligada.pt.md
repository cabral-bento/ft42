# Listas ligadas

## o que é

Uma corrente de nós: cada um guarda um valor e o endereço do seguinte. Serve
para coleções que crescem sem se saber o tamanho, e é a estrutura do bónus da
libft, do `push_swap` e de metade do `minishell`.

## como se escreve

    typedef struct s_list
    {
    	void			*content;
    	struct s_list	*next;
    }	t_list;

    t_list	*no;

    no = malloc(sizeof(t_list));
    if (!no)
    	return (NULL);
    no->content = valor;
    no->next = NULL;          /* um nó novo acaba a lista */

    while (no)                /* percorrer até ao fim */
    {
    	usa(no->content);
    	no = no->next;
    }

## como funciona

**A lista é o ponteiro para o primeiro nó.** Não há objecto «lista»: uma lista
vazia é um `NULL`. É por isso que as funções que a modificam recebem
`t_list **` — para poderem trocar a cabeça.

**O último nó tem `next` a `NULL`.** É o único sinal de fim, e é o que faz
`while (no)` funcionar. Um nó novo nasce com `next` a `NULL`; esquecê-lo é
percorrer memória ao calhas.

**Inserir no início é imediato; no fim, é percorrer tudo.** `O(1)` contra
`O(n)`. É a razão de o `ft_lstadd_front` existir e de uma pilha se fazer
sempre pela frente.

**Não há índices.** Chegar ao elemento 500 custa 500 passos. Um array chega em
um. Em troca, inserir no meio de uma lista é mudar dois ponteiros, e num array
é deslocar tudo o que vem depois.

**Cada nó é uma alocação.** Mil elementos são mil `malloc` e mil `free`,
espalhados pela memória. Um array de mil é uma alocação contígua — e a cache do
processador faz o resto da diferença.

**O `void *content` é o preço da generalidade.** A lista não sabe o que guarda,
por isso quem a usa tem de converter (`*(int *)no->content`) e decidir quem
liberta o conteúdo. É para isso que o `ft_lstdelone` recebe uma função `del`.

## exemplos

Acrescentar à frente, que é a operação natural:

    void	ft_lstadd_front(t_list **lst, t_list *novo)
    {
    	novo->next = *lst;
    	*lst = novo;
    }

Acrescentar ao fim, que precisa de chegar lá:

    void	ft_lstadd_back(t_list **lst, t_list *novo)
    {
    	t_list	*ultimo;

    	if (!*lst)
    	{
    		*lst = novo;
    		return ;
    	}
    	ultimo = *lst;
    	while (ultimo->next)
    		ultimo = ultimo->next;
    	ultimo->next = novo;
    }

Libertar tudo — e a ordem é o que importa:

    void	ft_lstclear(t_list **lst, void (*del)(void *))
    {
    	t_list	*seguinte;

    	while (*lst)
    	{
    		seguinte = (*lst)->next;      /* guarda antes de libertar */
    		del((*lst)->content);
    		free(*lst);
    		*lst = seguinte;
    	}
    }

Inverter uma lista, com três ponteiros:

    t_list	*inverte(t_list *lst)
    {
    	t_list	*anterior;
    	t_list	*seguinte;

    	anterior = NULL;
    	while (lst)
    	{
    		seguinte = lst->next;
    		lst->next = anterior;
    		anterior = lst;
    		lst = seguinte;
    	}
    	return (anterior);
    }

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `free(no)` e depois `no->next` | lê memória libertada | guardar o `next` antes |
| nó novo sem `next = NULL` | percorre lixo da heap | pôr a `NULL` ao criar |
| `t_list *lst` numa função que insere | o chamador não vê a mudança | `t_list **lst` |
| `while (no->next)` para percorrer | perde o último nó | `while (no)` |
| `free` só da lista | o `content` fica pendurado | libertar com a função `del` |
| comparar listas com `==` | compara endereços | percorrer e comparar conteúdos |
| `ft_lstsize` com `int` | o subject 19.3 pede `unsigned int` | ler o subject |

## ver também

- **structs** — o nó é uma struct que aponta para si própria
- **ponteiros para ponteiros** — porque é que se recebe `t_list **`
- **memória dinâmica (malloc, free)** — cada nó é uma alocação
- **fugas de memória e como as encontrar** — onde elas se escondem melhor
- **recursão** — a forma mais curta de percorrer uma lista
