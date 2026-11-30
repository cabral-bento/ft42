#include "ft42.h"
#include "libft.h"

/*  A referencia e a DEFINICAO do subject, nao a libc: passar um valor negativo
 *  as funcoes `is*` da libc e comportamento indefinido.
 *
 *  O subject pede apenas "diferente de zero", nao o mesmo valor -- a libc pode
 *  devolver 1024 onde a tua devolve 1.
 */
static int	referencia(int c)
{
	return ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'));
}

void	testar(void)
{
	int	c;

	c = -128;
	while (c <= 255)
	{
		char	desc[64];

		snprintf(desc, sizeof desc, "c = %d", c);
		CONTA();
		if (referencia(c) != (ft_isalpha(c) != 0))
			FALHOU(desc, referencia(c) ? "diferente de zero" : "zero",
				ft_isalpha(c) ? "diferente de zero" : "zero");
		c++;
	}
}
