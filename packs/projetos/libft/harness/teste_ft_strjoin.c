#include "ft42.h"
#include "libft.h"

static void um(const char *a, const char *b, const char *nome)
{
	char	esperado[1100];
	char	*meu;

	snprintf(esperado, sizeof esperado, "%s%s", a, b);
	meu = ft_strjoin(a, b);
	IGUAL_STR(nome, esperado, meu);
	free(meu);
}

void	testar(void)
{
	um("abc", "def", "duas strings");
	um("", "def", "primeira vazia");
	um("abc", "", "segunda vazia");
	um("", "", "ambas vazias");
	um("a", "b", "um caractere cada");
	{
		char a[512];
		char b[512];

		memset(a, 'x', sizeof a - 1);
		a[sizeof a - 1] = '\0';
		memset(b, 'y', sizeof b - 1);
		b[sizeof b - 1] = '\0';
		um(a, b, "duas strings grandes");
	}
	{
		/* O +1 do terminador: aqui e strlen(a) + strlen(b) + 1. */
		char *meu = ft_strjoin("abc", "def");

		VERDADE("termina a string", meu != NULL && meu[6] == '\0');
		free(meu);
	}
}
