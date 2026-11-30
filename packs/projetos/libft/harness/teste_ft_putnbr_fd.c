#include "ft42.h"
#include "libft.h"

static void um(int n, const char *nome)
{
	char	buffer[64];
	char	esperado[32];

	snprintf(esperado, sizeof esperado, "%d", n);
	CAPTURAR(buffer, sizeof buffer, ft_putnbr_fd(n, _tubo[1]));
	IGUAL_STR(nome, esperado, buffer);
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
	um(2147483647, "INT_MAX");
	/* O INT_MIN, outra vez: negar o valor antes de imprimir nao funciona. */
	um(INT_MIN, "INT_MIN");
	um(100000, "cem mil");
}
