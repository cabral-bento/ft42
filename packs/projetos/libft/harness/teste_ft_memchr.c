#include "ft42.h"
#include "libft.h"

static void um(const void *s, int c, size_t n, const char *nome)
{
	IGUAL_PTR(nome, memchr(s, c, n), ft_memchr(s, c, n));
}

void	testar(void)
{
	um("abcdef", 'c', 6, "no meio");
	um("abcdef", 'a', 6, "o primeiro");
	um("abcdef", 'f', 6, "o ultimo");
	um("abcdef", 'z', 6, "nao existe");
	um("abcdef", 'c', 2, "n para antes");
	um("abcdef", 'a', 0, "n = 0 nao encontra nada");
	/* Ao contrario do strchr, procura em n bytes e nao para no terminador. */
	{
		char buffer[8] = {'a', '\0', 'b', 'c', 'd', 'e', 'f', 'g'};
		um(buffer, 'b', 8, "atravessa o terminador");
		um(buffer, '\0', 8, "encontra o byte zero");
	}
	um("abc", 'a' + 256, 3, "o int e convertido para unsigned char");
	{
		char alto[4] = {(char)200, 'b', 'c', 'd'};
		um(alto, 200, 4, "byte alto");
	}
}
