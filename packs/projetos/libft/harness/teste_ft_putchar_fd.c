#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	char	buffer[64];

	CAPTURAR(buffer, sizeof buffer, ft_putchar_fd('a', _tubo[1]));
	IGUAL_STR("uma letra", "a", buffer);

	CAPTURAR(buffer, sizeof buffer, ft_putchar_fd('\n', _tubo[1]));
	IGUAL_STR("uma mudanca de linha", "\n", buffer);

	CAPTURAR(buffer, sizeof buffer, ft_putchar_fd('0', _tubo[1]));
	IGUAL_STR("um digito", "0", buffer);

	CAPTURAR(buffer, sizeof buffer, ft_putchar_fd(' ', _tubo[1]));
	IGUAL_STR("um espaco", " ", buffer);
}
