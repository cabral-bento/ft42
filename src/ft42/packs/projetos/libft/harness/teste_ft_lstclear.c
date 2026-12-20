#include "ft42.h"
#include "libft.h"

static int	chamadas;

static void	apagar(void *conteudo)
{
	chamadas++;
	free(conteudo);
}

void	testar(void)
{
	t_list	*lista;

	lista = NULL;
	ft_lstadd_back(&lista, ft_lstnew(ft_strdup("a")));
	ft_lstadd_back(&lista, ft_lstnew(ft_strdup("b")));
	ft_lstadd_back(&lista, ft_lstnew(ft_strdup("c")));

	chamadas = 0;
	ft_lstclear(&lista, apagar);
	IGUAL_INT("chama o del uma vez por no", 3, chamadas);
	/* Recebe `t_list **` para poder pôr a cabeca a NULL -- senao o chamador
	   fica com um ponteiro para memoria libertada. */
	IGUAL_PTR("poe a cabeca a NULL", NULL, lista);

	lista = NULL;
	chamadas = 0;
	ft_lstclear(&lista, apagar);
	IGUAL_INT("lista vazia nao chama o del", 0, chamadas);
	IGUAL_PTR("lista vazia continua NULL", NULL, lista);
}
