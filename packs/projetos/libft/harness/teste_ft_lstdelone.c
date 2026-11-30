#include "ft42.h"
#include "libft.h"

static int	chamadas;
static void	*ultimo;

static void	apagar(void *conteudo)
{
	chamadas++;
	ultimo = conteudo;
	free(conteudo);
}

void	testar(void)
{
	t_list	*no;
	char	*conteudo;

	conteudo = ft_strdup("abc");
	no = ft_lstnew(conteudo);
	chamadas = 0;
	ultimo = NULL;
	ft_lstdelone(no, apagar);
	IGUAL_INT("chama o del uma vez", 1, chamadas);
	IGUAL_PTR("passa o conteudo ao del", conteudo, ultimo);

	/* O no e libertado pela funcao, mas o `next` NAO e seguido: so apaga um. */
	{
		t_list	*a;
		t_list	*b;
		char	*ca;

		ca = ft_strdup("a");
		a = ft_lstnew(ca);
		b = ft_lstnew(ft_strdup("b"));
		a->next = b;
		chamadas = 0;
		ft_lstdelone(a, apagar);
		IGUAL_INT("apaga so um no, nao a lista", 1, chamadas);
		ft_lstdelone(b, apagar);
	}
}
