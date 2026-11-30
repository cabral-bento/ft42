#include "ft42.h"
#include "libft.h"

static size_t	referencia(char *destino, const char *origem, size_t tamanho)
{
	size_t	usado;
	size_t	i;

	usado = 0;
	while (usado < tamanho && destino[usado])
		usado++;
	if (usado == tamanho)
		return (usado + strlen(origem));
	i = 0;
	while (origem[i] && usado + i + 1 < tamanho)
	{
		destino[usado + i] = origem[i];
		i++;
	}
	destino[usado + i] = '\0';
	return (usado + strlen(origem));
}

static void um(const char *destino_inicial, const char *origem,
		size_t tamanho, const char *nome)
{
	char	meu[64];
	char	real[64];
	size_t	rm;
	size_t	rr;
	char	desc[160];

	memset(meu, '@', sizeof meu);
	memset(real, '@', sizeof real);
	memcpy(meu, destino_inicial, strlen(destino_inicial) + 1);
	memcpy(real, destino_inicial, strlen(destino_inicial) + 1);
	rm = ft_strlcat(meu, origem, tamanho);
	rr = referencia(real, origem, tamanho);
	snprintf(desc, sizeof desc, "%s: valor devolvido", nome);
	IGUAL_INT(desc, rr, rm);
	snprintf(desc, sizeof desc, "%s: conteudo do destino", nome);
	IGUAL_MEM(desc, real, meu, 32);
}

void	testar(void)
{
	um("abc", "def", 10, "cabe de sobra");
	um("abc", "def", 7, "cabe exactamente");
	um("abc", "def", 5, "truncado");
	um("abc", "def", 3, "tamanho igual ao destino");
	/* Os tres casos que distinguem uma implementacao correcta. */
	um("abc", "def", 2, "tamanho menor que o destino");
	um("abc", "def", 0, "tamanho zero");
	um("", "def", 10, "destino vazio");
	um("abc", "", 10, "origem vazia");
	um("abcdefgh", "ij", 4, "destino maior que o tamanho");
}
