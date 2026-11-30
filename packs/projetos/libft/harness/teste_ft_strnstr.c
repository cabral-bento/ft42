#include "ft42.h"
#include "libft.h"

/*  O `strnstr` é exclusivo do BSD: não existe no glibc. Escreve-se aqui a
 *  referência, directamente da descrição do subject — é a única forma de ter
 *  um oráculo numa máquina Linux.
 */
static char	*referencia(const char *palheiro, const char *agulha, size_t n)
{
	size_t	comprimento;
	size_t	i;

	comprimento = strlen(agulha);
	if (comprimento == 0)
		return ((char *)palheiro);
	i = 0;
	while (palheiro[i] && i + comprimento <= n)
	{
		if (strncmp(palheiro + i, agulha, comprimento) == 0)
			return ((char *)palheiro + i);
		i++;
	}
	return (NULL);
}

static void um(const char *palheiro, const char *agulha, size_t n,
		const char *nome)
{
	IGUAL_PTR(nome, referencia(palheiro, agulha, n),
		ft_strnstr(palheiro, agulha, n));
}

void	testar(void)
{
	um("abcdef", "cd", 6, "no meio");
	um("abcdef", "ab", 6, "no inicio");
	um("abcdef", "ef", 6, "no fim");
	um("abcdef", "xy", 6, "nao existe");
	/* O caso mais importante: a agulha vazia devolve o palheiro. */
	um("abcdef", "", 6, "agulha vazia");
	um("", "", 6, "ambos vazios");
	um("", "a", 6, "palheiro vazio");
	/* O n limita a busca, e a agulha nao pode passar dele. */
	um("abcdef", "ef", 5, "a agulha nao cabe em n");
	um("abcdef", "cd", 4, "cabe exactamente em n");
	um("abcdef", "cd", 3, "n para a meio da agulha");
	um("abcdef", "ab", 0, "n = 0");
	um("aaab", "aab", 4, "prefixos repetidos");
	um("abababc", "ababc", 7, "recomeco depois de falhar");
	um("abcdef", "abcdef", 6, "agulha igual ao palheiro");
	um("abc", "abcdef", 6, "agulha maior que o palheiro");
}
