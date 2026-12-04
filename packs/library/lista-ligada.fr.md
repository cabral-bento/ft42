# Les listes liées

## ce que c'est

Une chaîne de nœuds : chacun garde une valeur et l'adresse du suivant. Elle sert
aux collections qui grandissent sans taille connue, et c'est la structure du
bonus de la libft, de `push_swap` et de la moitié de `minishell`.

## comment on l'écrit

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

## comment ça marche

**La liste *est* le pointeur vers le premier nœud.** Il n'y a pas d'objet
« liste » : une liste vide est un `NULL`. C'est pourquoi les fonctions qui la
modifient prennent un `t_list **` — pour pouvoir changer la tête.

**Le dernier nœud a `next` à `NULL`.** C'est le seul signal de fin, et c'est ce
qui fait marcher `while (no)`. Un nœud neuf naît avec `next` à `NULL` ;
l'oublier, c'est parcourir de la mémoire au hasard.

**Insérer en tête est immédiat ; en queue, il faut tout parcourir.** `O(1)`
contre `O(n)`. D'où l'existence de `ft_lstadd_front`, et d'où le fait qu'une
pile se construit toujours par l'avant.

**Il n'y a pas d'indices.** Atteindre l'élément 500 coûte 500 pas. Un tableau y
arrive en un. En échange, insérer au milieu d'une liste, c'est deux écritures de
pointeur, là où un tableau décale tout ce qui suit.

**Chaque nœud est une allocation.** Mille éléments font mille `malloc` et mille
`free`, éparpillés en mémoire. Un tableau de mille est une seule allocation
contiguë — et le cache du processeur fait le reste de la différence.

**Le `void *content` est le prix de la généricité.** La liste ne sait pas ce
qu'elle contient : il faut convertir (`*(int *)no->content`) et décider qui
libère le contenu. C'est à ça que sert la fonction `del` de `ft_lstdelone`.

## exemples

Ajouter en tête, l'opération naturelle :

    void	ft_lstadd_front(t_list **lst, t_list *novo)
    {
    	novo->next = *lst;
    	*lst = novo;
    }

Ajouter en queue, ce qui demande d'y arriver :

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

Tout libérer — et l'ordre est ce qui compte :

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

Inverser une liste, avec trois pointeurs :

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

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `free(no)` puis `no->next` | lit de la mémoire libérée | garder le `next` d'abord |
| un nœud neuf sans `next = NULL` | parcourt des déchets du tas | le mettre à `NULL` à la création |
| `t_list *lst` dans une fonction qui insère | l'appelant ne voit rien | `t_list **lst` |
| `while (no->next)` pour parcourir | rate le dernier nœud | `while (no)` |
| libérer seulement la liste | le `content` reste pendu | le libérer avec la fonction `del` |
| comparer des listes avec `==` | compare des adresses | parcourir et comparer les contenus |
| `ft_lstsize` qui renvoie `int` | le sujet 19.3 demande `unsigned int` | lire le sujet |

## voir aussi

- **les structures** — un nœud est une structure qui pointe vers elle-même
- **les pointeurs de pointeurs** — pourquoi on prend un `t_list **`
- **la mémoire dynamique (malloc, free)** — chaque nœud est une allocation
- **les fuites de mémoire et comment les trouver** — où elles se cachent le mieux
- **la récursion** — la façon la plus courte de parcourir une liste
