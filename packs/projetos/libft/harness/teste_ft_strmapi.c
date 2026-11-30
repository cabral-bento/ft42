#include "ft42.h"
#include "libft.h"

static char	maiuscula(unsigned int i, char c)
{
	(void)i;
	if (c >= 'a' && c <= 'z')
		return (c - 32);
	return (c);
}

static char	usa_o_indice(unsigned int i, char c)
{
	(void)c;
	return ('0' + (char)(i % 10));
}

void	testar(void)
{
	char	*meu;

	meu = ft_strmapi("abc", maiuscula);
	IGUAL_STR("converte cada caractere", "ABC", meu);
	free(meu);

	/* O indice e passado, e tem de comecar em zero e avancar de um. */
	meu = ft_strmapi("xxxxx", usa_o_indice);
	IGUAL_STR("o indice comeca em zero", "01234", meu);
	free(meu);

	meu = ft_strmapi("", maiuscula);
	IGUAL_STR("string vazia", "", meu);
	free(meu);

	meu = ft_strmapi("a", maiuscula);
	IGUAL_STR("um caractere", "A", meu);
	free(meu);

	meu = ft_strmapi("Ola Mundo", maiuscula);
	IGUAL_STR("com espaco e maiusculas", "OLA MUNDO", meu);
	free(meu);

	meu = ft_strmapi("abc", maiuscula);
	VERDADE("termina a string", meu != NULL && meu[3] == '\0');
	free(meu);
}
