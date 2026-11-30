#include "ft42.h"
#include "libft.h"

static void um(int n, const char *nome)
{
	char	esperado[32];
	char	*meu;

	snprintf(esperado, sizeof esperado, "%d", n);
	meu = ft_itoa(n);
	IGUAL_STR(nome, esperado, meu);
	free(meu);
}

void	testar(void)
{
	um(0, "zero");
	um(1, "um");
	um(-1, "menos um");
	um(42, "positivo");
	um(-42, "negativo");
	um(9, "um digito");
	um(10, "dois digitos");
	um(100, "potencia de dez");
	um(2147483647, "INT_MAX");
	/* O caso que quase todos erram: -INT_MIN nao cabe num int, por isso negar
	   o valor antes de converter da comportamento indefinido. */
	um(INT_MIN, "INT_MIN");
	um(-2147483647, "INT_MIN mais um");
	um(1000000, "um milhao");
}
