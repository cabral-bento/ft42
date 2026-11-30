#include "ft42.h"
#include "libft.h"

static void libertar(char **v)
{
	size_t	i;

	if (!v)
		return ;
	i = 0;
	while (v[i])
		free(v[i++]);
	free(v);
}

static char	**referencia(char const *s, char c)
{
	char	**out;
	size_t	n;
	size_t	i;
	size_t	inicio;
	size_t	k;

	n = 0;
	i = 0;
	while (s[i])
	{
		while (s[i] == c)
			i++;
		if (s[i])
			n++;
		while (s[i] && s[i] != c)
			i++;
	}
	out = malloc(sizeof(char *) * (n + 1));
	if (!out)
		return (NULL);
	i = 0;
	k = 0;
	while (s[i])
	{
		while (s[i] == c)
			i++;
		inicio = i;
		while (s[i] && s[i] != c)
			i++;
		if (i > inicio)
		{
			out[k] = malloc(i - inicio + 1);
			memcpy(out[k], s + inicio, i - inicio);
			out[k][i - inicio] = '\0';
			k++;
		}
	}
	out[k] = NULL;
	return (out);
}

static void um(const char *s, char c, const char *nome)
{
	char	**esperado;
	char	**meu;

	esperado = referencia(s, c);
	meu = ft_split(s, c);
	IGUAL_SPLIT(nome, esperado, meu);
	libertar(esperado);
	libertar(meu);
}

void	testar(void)
{
	um("a b c", ' ', "tres palavras");
	um("abc", ' ', "sem separador");
	um("", ' ', "string vazia");
	/* Os casos que distinguem uma implementacao correcta: separadores
	   repetidos, nas pontas, e uma string que e so separadores. */
	um("  a  b  ", ' ', "separadores repetidos e nas pontas");
	um("   ", ' ', "so separadores");
	um("a", ' ', "um caractere");
	um(",a,,b,", ',', "virgula como separador");
	um("a\nb\nc", '\n', "newline como separador");
	um("aXbXc", 'X', "letra como separador");
	{
		/* O array tem de acabar em NULL, senao quem o percorre le fora. */
		char **meu = ft_split("a b", ' ');

		VERDADE("o array acaba em NULL",
			meu && meu[0] && meu[1] && meu[2] == NULL);
		libertar(meu);
	}
}
