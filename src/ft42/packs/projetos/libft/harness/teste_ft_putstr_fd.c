#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	char	buffer[256];
	char	grande[200];

	CAPTURAR(buffer, sizeof buffer, ft_putstr_fd("ola", _tubo[1]));
	IGUAL_STR("tres letras", "ola", buffer);

	/* Nao acrescenta mudanca de linha: isso e o putendl_fd. */
	CAPTURAR(buffer, sizeof buffer, ft_putstr_fd("ola", _tubo[1]));
	VERDADE("nao acrescenta newline", strcmp(buffer, "ola\n") != 0);

	CAPTURAR(buffer, sizeof buffer, ft_putstr_fd("", _tubo[1]));
	IGUAL_STR("string vazia", "", buffer);

	CAPTURAR(buffer, sizeof buffer, ft_putstr_fd("com\nnewline", _tubo[1]));
	IGUAL_STR("com newline no meio", "com\nnewline", buffer);

	memset(grande, 'x', sizeof grande - 1);
	grande[sizeof grande - 1] = '\0';
	CAPTURAR(buffer, sizeof buffer, ft_putstr_fd(grande, _tubo[1]));
	IGUAL_STR("199 caracteres", grande, buffer);
}
