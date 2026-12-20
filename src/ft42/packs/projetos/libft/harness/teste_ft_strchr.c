#include "ft42.h"
#include "libft.h"

static void um(const char *s, int c, const char *nome)
{
	IGUAL_PTR(nome, strchr(s, c), ft_strchr(s, c));
}

void	testar(void)
{
	um("abcdef", 'c', "no meio");
	um("abcdef", 'a', "o primeiro");
	um("abcdef", 'f', "o ultimo");
	um("abcdef", 'z', "nao existe");
	um("", 'a', "string vazia");
	/* O terminador conta como caractere a procurar: devolve o seu endereco. */
	um("abcdef", '\0', "procurar o terminador");
	um("", '\0', "terminador numa string vazia");
	um("aXbXc", 'X', "primeira de varias ocorrencias");
	/* O `int` e convertido para `char`: 'a' + 256 encontra o 'a'. */
	um("abc", 'a' + 256, "o int e convertido para char");
	um("abc", -1, "valor negativo");
}
