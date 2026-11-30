#include "ft42.h"
#include "libft.h"

static void um(const char *s, const char *nome)
{
	char	*meu;
	char	desc[128];

	meu = ft_strdup(s);
	snprintf(desc, sizeof desc, "%s: conteudo", nome);
	IGUAL_STR(desc, s, meu);
	if (meu)
	{
		snprintf(desc, sizeof desc, "%s: e uma copia, nao o mesmo ponteiro", nome);
		CONTA();
		if (meu == s)
			FALHOU(desc, "um bloco novo", "o mesmo endereco");
		meu[0] = 'Z';
		free(meu);
	}
}

void	testar(void)
{
	um("", "string vazia");
	um("a", "um caractere");
	um("ola mundo", "com espaco");
	um("com\nnewline", "com newline");
	{
		char longa[1024];
		memset(longa, 'x', sizeof longa - 1);
		longa[sizeof longa - 1] = '\0';
		um(longa, "1023 caracteres");
	}
	{
		/* O +1 do terminador: o erro numero um desta funcao. Se faltar, o byte
		   do terminador corrompe a memoria vizinha -- e com o sanitizer ligado
		   o programa rebenta aqui. */
		char *meu = ft_strdup("abcdef");
		VERDADE("aloca espaco para o terminador",
			meu != NULL && meu[6] == '\0');
		free(meu);
	}
}
