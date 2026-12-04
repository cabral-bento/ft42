# Linked lists

## what it is

A chain of nodes: each one holds a value and the address of the next. It is for
collections that grow without a known size, and it is the structure of libft's
bonus, of `push_swap` and of half of `minishell`.

## how you write it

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

## how it works

**The list *is* the pointer to the first node.** There is no «list» object: an
empty list is a `NULL`. That is why functions that modify it take a
`t_list **` — so they can swap the head.

**The last node has `next` set to `NULL`.** It is the only end marker, and it is
what makes `while (no)` work. A new node is born with `next` at `NULL`;
forgetting it means walking random memory.

**Inserting at the front is immediate; at the back, you walk the whole list.**
`O(1)` against `O(n)`. That is why `ft_lstadd_front` exists, and why a stack is
always built from the front.

**There are no indices.** Reaching element 500 costs 500 steps. An array gets
there in one. In exchange, inserting in the middle of a list is two pointer
writes, where an array shifts everything after it.

**Each node is one allocation.** A thousand elements are a thousand `malloc`s
and a thousand `free`s, scattered across memory. An array of a thousand is one
contiguous allocation — and the processor's cache makes the rest of the
difference.

**The `void *content` is the price of being generic.** The list does not know
what it holds, so whoever uses it must cast (`*(int *)no->content`) and decide
who frees the content. That is what the `del` function of `ft_lstdelone` is for.

## examples

Adding at the front, the natural operation:

    void	ft_lstadd_front(t_list **lst, t_list *novo)
    {
    	novo->next = *lst;
    	*lst = novo;
    }

Adding at the back, which has to get there:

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

Freeing everything — and the order is what matters:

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

Reversing a list, with three pointers:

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

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `free(no)` then `no->next` | reads freed memory | save the `next` first |
| a new node with no `next = NULL` | walks heap garbage | set it to `NULL` on creation |
| `t_list *lst` in a function that inserts | the caller sees no change | `t_list **lst` |
| `while (no->next)` to walk | misses the last node | `while (no)` |
| freeing only the list | the `content` is left dangling | free it with the `del` function |
| comparing lists with `==` | compares addresses | walk and compare contents |
| `ft_lstsize` returning `int` | subject 19.3 asks for `unsigned int` | read the subject |

## see also

- **structs** — a node is a struct pointing at itself
- **pointers to pointers** — why you take a `t_list **`
- **dynamic memory (malloc, free)** — each node is an allocation
- **memory leaks and how to find them** — where they hide best
- **recursion** — the shortest way to walk a list
