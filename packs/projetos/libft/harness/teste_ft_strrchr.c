#include "ft42.h"
#include "libft.h"

static void um(const char *s, int c, const char *nome)
{
	IGUAL_PTR(nome, strrchr(s, c), ft_strrchr(s, c));
}

void	testar(void)
{
	um("abcdef", 'c', "no meio");
	um("abcdef", 'a', "o primeiro");
	um("abcdef", 'f', "o ultimo");
	um("abcdef", 'z', "nao existe");
	um("", 'a', "string vazia");
	um("abcdef", '\0', "procurar o terminador");
	/* O que distingue do strchr: a ULTIMA ocorrencia. */
	um("aXbXc", 'X', "ultima de varias ocorrencias");
	um("aaa", 'a', "todas iguais");
	um("abc", 'a' + 256, "o int e convertido para char");
}
