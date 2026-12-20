#include "ft42.h"
#include "libft.h"

static size_t	referencia(char *destino, const char *origem, size_t tamanho)
{
	size_t	comprimento;
	size_t	i;

	comprimento = strlen(origem);
	if (tamanho == 0)
		return (comprimento);
	i = 0;
	while (origem[i] && i + 1 < tamanho)
	{
		destino[i] = origem[i];
		i++;
	}
	destino[i] = '\0';
	return (comprimento);
}

static void um(const char *origem, size_t tamanho, const char *nome)
{
	char	meu[64];
	char	real[64];
	size_t	rm;
	size_t	rr;
	char	desc[128];

	memset(meu, '@', sizeof meu);
	memset(real, '@', sizeof real);
	rm = ft_strlcpy(meu, origem, tamanho);
	rr = referencia(real, origem, tamanho);
	snprintf(desc, sizeof desc, "%s: valor devolvido", nome);
	IGUAL_INT(desc, rr, rm);
	snprintf(desc, sizeof desc, "%s: conteudo do destino", nome);
	IGUAL_MEM(desc, real, meu, sizeof meu);
}

void	testar(void)
{
	um("abcdef", 10, "cabe de sobra");
	um("abcdef", 7, "cabe exactamente");
	um("abcdef", 4, "truncado");
	um("abcdef", 1, "so o terminador");
	/* O caso que quase todos erram: devolve o comprimento da origem, e nao
	   escreve nada -- nem o terminador. */
	um("abcdef", 0, "tamanho zero");
	um("", 10, "origem vazia");
	um("", 0, "origem vazia e tamanho zero");
	um("a", 2, "um caractere");
}
