#include "ft42.h"
#include "libft.h"

static int	criados;

static void	*duplicar(void *conteudo)
{
	criados++;
	return (ft_strdup((char *)conteudo));
}

static void	*para_null(void *conteudo)
{
	(void)conteudo;
	return (NULL);
}

static void	apagar(void *conteudo)
{
	free(conteudo);
}

static void	nao_libertar(void *conteudo)
{
	/*  Um `del` que nao faz nada.
	 *
	 *  NAO se passa NULL como `del`: o subject nao define esse caso, e uma
	 *  implementacao correcta pode fazer `if (!lst || !del) return;` -- o que
	 *  nao liberta nada. O meu teste passava NULL, nao libertava a lista, e o
	 *  sanitizer reportava a fuga no `ft_lstnew` do aluno: o falso-FAIL da
	 *  francinette, reproduzido por mim.
	 *
	 *  Os nos destas listas tem literais como conteudo, por isso o `del` tem
	 *  de existir e nao pode libertar nada.
	 */
	(void)conteudo;
}

void	testar(void)
{
	t_list	*origem;
	t_list	*nova;

	origem = NULL;
	ft_lstadd_back(&origem, ft_lstnew("a"));
	ft_lstadd_back(&origem, ft_lstnew("b"));
	ft_lstadd_back(&origem, ft_lstnew("c"));

	criados = 0;
	nova = ft_lstmap(origem, duplicar, apagar);
	VERDADE("devolve uma lista nova", nova != NULL);
	IGUAL_INT("chama o f uma vez por no", 3, criados);
	IGUAL_INT("com o mesmo numero de nos", 3, ft_lstsize(nova));
	if (nova && nova->next && nova->next->next)
	{
		IGUAL_STR("o primeiro conteudo foi transformado", "a",
			(char *)nova->content);
		IGUAL_STR("o segundo", "b", (char *)nova->next->content);
		IGUAL_STR("o terceiro", "c", (char *)nova->next->next->content);
		VERDADE("e uma copia, nao o mesmo ponteiro",
			nova->content != origem->content);
		IGUAL_PTR("a lista nova termina", NULL, nova->next->next->next);
	}
	ft_lstclear(&nova, apagar);

	/*  Um `f` que devolve NULL NAO e um erro.
	 *
	 *  O subject nao diz que e, e um conteudo NULL e valido -- o proprio
	 *  ft_lstnew o aceita. Uma versao anterior deste teste exigia que o
	 *  ft_lstmap devolvesse NULL nesse caso, e reprovava codigo correcto:
	 *  apanhado ao correr contra um libft real.
	 *
	 *  O que o subject implica, e que nao se consegue testar aqui, e o caminho
	 *  em que o `malloc` falha: a lista parcial tem de ser libertada com o
	 *  `del`. Testa-lo exigia interpor o malloc, que este harness nao faz.
	 */
	nova = ft_lstmap(origem, para_null, apagar);
	IGUAL_INT("um f que devolve NULL da uma lista com 3 nos", 3,
		ft_lstsize(nova));
	ft_lstclear(&nova, apagar);

	criados = 0;
	nova = ft_lstmap(NULL, duplicar, apagar);
	IGUAL_PTR("lista vazia devolve NULL", NULL, nova);
	IGUAL_INT("e nao chama o f", 0, criados);

	ft_lstclear(&origem, nao_libertar);
}
