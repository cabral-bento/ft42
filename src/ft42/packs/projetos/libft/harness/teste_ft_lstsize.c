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

	IGUAL_INT("lista vazia", 0, ft_lstsize(NULL));
	IGUAL_INT("um no", 1, ft_lstsize(&n3));
	IGUAL_INT("dois nos", 2, ft_lstsize(&n2));
	IGUAL_INT("tres nos", 3, ft_lstsize(&n1));

	/* O subject pede `int`, nao `unsigned int`. Este repositorio tinha-o
	   declarado como unsigned, e a moulinette rejeita. */
	VERDADE("devolve zero para NULL, nao rebenta", ft_lstsize(NULL) == 0);
}
