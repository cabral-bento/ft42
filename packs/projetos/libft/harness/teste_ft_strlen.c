#include "ft42.h"
#include "libft.h"

static void um(const char *s, const char *nome)
{
	IGUAL_INT(nome, strlen(s), ft_strlen(s));
}

void	testar(void)
{
	um("", "string vazia");
	um("a", "um caractere");
	um("ola mundo", "com espaco");
	um("linha\n", "com newline");
	um("com\ttab", "com tab");
	um("acentuacao: cão", "bytes multibyte contam como bytes");
	{
		char longa[4096];
		memset(longa, 'x', sizeof longa - 1);
		longa[sizeof longa - 1] = '\0';
		um(longa, "4095 caracteres");
	}
	{
		/* O terminador tem de parar a contagem, mesmo com dados depois. */
		char buffer[10] = {'a', 'b', '\0', 'c', 'd', '\0'};
		IGUAL_INT("para no primeiro terminador", 2, (int)ft_strlen(buffer));
	}
}
