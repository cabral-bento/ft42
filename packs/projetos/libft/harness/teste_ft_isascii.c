#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	int	c;

	c = -128;
	while (c <= 300)
	{
		char	desc[64];
		int		esperado;

		/* A definicao e exacta: um caractere ASCII e 0..127. */
		esperado = (c >= 0 && c <= 127);
		snprintf(desc, sizeof desc, "c = %d", c);
		CONTA();
		if (esperado != (ft_isascii(c) != 0))
			FALHOU(desc, esperado ? "diferente de zero" : "zero",
				ft_isascii(c) ? "diferente de zero" : "zero");
		c++;
	}
}
