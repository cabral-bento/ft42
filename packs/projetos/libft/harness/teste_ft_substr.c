#include "ft42.h"
#include "libft.h"

/*  Referencia escrita da descricao do subject: nao ha equivalente na libc. */
static char	*referencia(char const *s, unsigned int inicio, size_t n)
{
	size_t	comprimento;
	size_t	resto;
	char	*out;

	if (!s)
		return (NULL);
	comprimento = strlen(s);
	if (inicio >= comprimento)
		resto = 0;
	else
		resto = comprimento - inicio;
	if (n < resto)
		resto = n;
	out = malloc(resto + 1);
	if (!out)
		return (NULL);
	if (resto)
		memcpy(out, s + inicio, resto);
	out[resto] = '\0';
	return (out);
}

static void um(const char *s, unsigned int inicio, size_t n, const char *nome)
{
	char	*esperado;
	char	*meu;

	esperado = referencia(s, inicio, n);
	meu = ft_substr(s, inicio, n);
	IGUAL_STR(nome, esperado, meu);
	free(esperado);
	free(meu);
}

void	testar(void)
{
	um("abcdef", 0, 6, "a string toda");
	um("abcdef", 2, 3, "do meio");
	um("abcdef", 0, 0, "comprimento zero");
	um("abcdef", 0, 100, "comprimento maior que a string");
	/* Os casos que quase todos erram: o inicio fora da string tem de dar uma
	   string vazia, nao NULL nem uma leitura fora dos limites. */
	um("abcdef", 10, 3, "inicio depois do fim");
	um("abcdef", 6, 3, "inicio exactamente no fim");
	um("abcdef", 4, 100, "inicio perto do fim e n grande");
	um("", 0, 5, "string vazia");
	um("", 3, 5, "string vazia com inicio adiante");
	um("a", 0, 1, "um caractere");
}
