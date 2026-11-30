#include "ft42.h"
#include "libft.h"

static int	chamadas;

static void	maiuscula(void *conteudo)
{
	char	*s;

	chamadas++;
	s = (char *)conteudo;
	if (*s >= 'a' && *s <= 'z')
		*s -= 32;
}

void	testar(void)
{
	t_list	*lista;
	char	a[2];
	char	b[2];
	t_list	n2;
	t_list	n1;

	strcpy(a, "x");
	strcpy(b, "y");
	n2.content = b;
	n2.next = NULL;
	n1.content = a;
	n1.next = &n2;
	lista = &n1;

	chamadas = 0;
	ft_lstiter(lista, maiuscula);
	IGUAL_INT("chama o f uma vez por no", 2, chamadas);
	/* Altera o conteudo NO LUGAR: nao constroi lista nova. */
	IGUAL_STR("alterou o primeiro conteudo", "X", a);
	IGUAL_STR("alterou o segundo conteudo", "Y", b);

	chamadas = 0;
	ft_lstiter(NULL, maiuscula);
	IGUAL_INT("lista vazia nao chama o f", 0, chamadas);
}
