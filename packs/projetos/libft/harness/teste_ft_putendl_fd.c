#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	char	buffer[128];

	/* A unica diferenca do putstr_fd: a mudanca de linha no fim. */
	CAPTURAR(buffer, sizeof buffer, ft_putendl_fd("ola", _tubo[1]));
	IGUAL_STR("acrescenta a mudanca de linha", "ola\n", buffer);

	CAPTURAR(buffer, sizeof buffer, ft_putendl_fd("", _tubo[1]));
	IGUAL_STR("string vazia da so a mudanca de linha", "\n", buffer);

	CAPTURAR(buffer, sizeof buffer, ft_putendl_fd("a b c", _tubo[1]));
	IGUAL_STR("com espacos", "a b c\n", buffer);

	CAPTURAR(buffer, sizeof buffer, ft_putendl_fd("ja\ntem", _tubo[1]));
	IGUAL_STR("acrescenta mesmo se ja tem newline", "ja\ntem\n", buffer);
}
