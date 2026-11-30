#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	t_list	*lista;
	t_list	*a;
	t_list	*b;
	t_list	*c;
	int		v;

	v = 0;
	lista = NULL;
	a = ft_lstnew(&v);
	/* Numa lista vazia tem de mudar a cabeca -- e e por isso que recebe
	   `t_list **`. E o caso que mais se erra. */
	ft_lstadd_back(&lista, a);
	IGUAL_PTR("numa lista vazia, a cabeca passa a ser o no", a, lista);

	b = ft_lstnew(&v);
	ft_lstadd_back(&lista, b);
	IGUAL_PTR("a cabeca nao muda", a, lista);
	IGUAL_PTR("o novo fica no fim", b, a->next);
	IGUAL_PTR("o fim termina", NULL, b->next);

	c = ft_lstnew(&v);
	ft_lstadd_back(&lista, c);
	IGUAL_PTR("o terceiro tambem vai para o fim", c, b->next);
	IGUAL_INT("a lista tem tres nos", 3, ft_lstsize(lista));

	free(a);
	free(b);
	free(c);
}
