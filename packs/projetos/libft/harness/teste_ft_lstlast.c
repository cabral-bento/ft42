#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	t_list	n3;
	t_list	n2;
	t_list	n1;
	int		v;

	v = 0;
	n3.content = &v;
	n3.next = NULL;
	n2.content = &v;
	n2.next = &n3;
	n1.content = &v;
	n1.next = &n2;

	IGUAL_PTR("lista vazia devolve NULL", NULL, ft_lstlast(NULL));
	IGUAL_PTR("um no devolve-se a si mesmo", &n3, ft_lstlast(&n3));
	IGUAL_PTR("dois nos", &n3, ft_lstlast(&n2));
	IGUAL_PTR("tres nos", &n3, ft_lstlast(&n1));
}
