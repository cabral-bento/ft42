#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	t_list	*lista;
	t_list	*a;
	t_list	*b;
	int		x;
	int		y;

	x = 1;
	y = 2;
	lista = NULL;
	a = ft_lstnew(&x);
	ft_lstadd_front(&lista, a);
	IGUAL_PTR("numa lista vazia, a cabeca passa a ser o no", a, lista);

	b = ft_lstnew(&y);
	ft_lstadd_front(&lista, b);
	IGUAL_PTR("a cabeca passa a ser o novo", b, lista);
	IGUAL_PTR("o antigo fica em segundo", a, lista->next);
	IGUAL_PTR("a cauda continua a terminar", NULL, a->next);

	/* Recebe `t_list **` precisamente para poder mudar a cabeca do chamador. */
	VERDADE("a cabeca do chamador foi alterada", lista == b);

	free(a);
	free(b);
}
