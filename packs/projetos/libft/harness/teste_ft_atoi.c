#include "ft42.h"
#include "libft.h"

static void um(const char *s, const char *nome)
{
	IGUAL_INT(nome, atoi(s), ft_atoi(s));
}

void	testar(void)
{
	um("0", "zero");
	um("42", "positivo");
	um("-42", "negativo");
	um("+42", "com mais explicito");
	um("", "string vazia");
	um("   42", "espacos antes");
	um("\t\n\v\f\r 42", "todos os brancos antes");
	um("42abc", "para no primeiro nao-digito");
	um("abc42", "comeca por letra");
	um("4 2", "espaco pelo meio");
	um("--42", "dois sinais");
	um("+-42", "sinais misturados");
	um("-", "so o sinal");
	/* Os limites: o INT_MIN e o caso que quase todos erram, porque -INT_MIN
	   nao cabe num int. */
	um("2147483647", "INT_MAX");
	um("-2147483648", "INT_MIN");
	um("0000000042", "zeros a frente");
	um("   -0", "menos zero");
}
