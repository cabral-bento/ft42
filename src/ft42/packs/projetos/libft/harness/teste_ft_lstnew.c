#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	t_list	*no;
	int		valor;

	valor = 42;
	no = ft_lstnew(&valor);
	VERDADE("devolve um no", no != NULL);
	if (no)
	{
		IGUAL_PTR("guarda o conteudo recebido", &valor, no->content);
		IGUAL_PTR("o next comeca a NULL", NULL, no->next);
		free(no);
	}

	/* NULL e um conteudo valido: o subject nao o proibe. */
	no = ft_lstnew(NULL);
	VERDADE("aceita conteudo NULL", no != NULL);
	if (no)
	{
		IGUAL_PTR("guarda o NULL", NULL, no->content);
		IGUAL_PTR("o next continua NULL", NULL, no->next);
		free(no);
	}
}
