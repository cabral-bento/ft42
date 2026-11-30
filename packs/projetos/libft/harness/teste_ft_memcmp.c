#include "ft42.h"
#include "libft.h"

static void um(const void *a, const void *b, size_t n, const char *nome)
{
	MESMO_SINAL(nome, memcmp(a, b, n), ft_memcmp(a, b, n));
}

void	testar(void)
{
	um("abc", "abc", 3, "iguais");
	um("abc", "abd", 3, "menor no ultimo");
	um("abd", "abc", 3, "maior no ultimo");
	um("abc", "abd", 2, "n para antes da diferenca");
	um("abc", "abc", 0, "n = 0 e sempre igual");
	{
		char a[6] = {'a', '\0', 'b', 'c', 'd', 'e'};
		char b[6] = {'a', '\0', 'b', 'c', 'd', 'f'};
		um(a, b, 6, "atravessa o terminador");
		um(a, b, 5, "iguais antes da diferenca");
	}
	{
		char a[2] = {(char)200, 0};
		char b[2] = {1, 0};
		um(a, b, 1, "compara como unsigned char");
	}
}
