#include "ft42.h"
#include "libft.h"
#include <ctype.h>

void	testar(void)
{
	int	c;

	c = -128;
	while (c <= 255)
	{
		/* O subject pede apenas "diferente de zero", nao o mesmo valor. */
		char desc[64];
		snprintf(desc, sizeof desc, "c = %d", c);
		CONTA();
		if ((isalpha(c) != 0) != (ft_isalpha(c) != 0))
			FALHOU(desc, isalpha(c) ? "diferente de zero" : "zero",
				ft_isalpha(c) ? "diferente de zero" : "zero");
		c++;
	}
}
