#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	char	meu[32];
	char	real[32];
	void	*devolvido;

	/* O que distingue o memmove do memcpy: blocos que se sobrepoem. */
	memcpy(meu, "0123456789abcdef", 17);
	memcpy(real, "0123456789abcdef", 17);
	devolvido = ft_memmove(meu + 4, meu, 8);
	memmove(real + 4, real, 8);
	IGUAL_MEM("sobreposicao com destino a frente", real, meu, 17);
	IGUAL_PTR("devolve o destino", meu + 4, devolvido);

	memcpy(meu, "0123456789abcdef", 17);
	memcpy(real, "0123456789abcdef", 17);
	ft_memmove(meu, meu + 4, 8);
	memmove(real, real + 4, 8);
	IGUAL_MEM("sobreposicao com destino atras", real, meu, 17);

	memcpy(meu, "0123456789abcdef", 17);
	memcpy(real, "0123456789abcdef", 17);
	ft_memmove(meu, meu, 10);
	IGUAL_MEM("origem igual ao destino", real, meu, 17);

	memcpy(meu, "0123456789abcdef", 17);
	memcpy(real, "0123456789abcdef", 17);
	ft_memmove(meu + 2, meu, 0);
	IGUAL_MEM("n = 0 nao escreve nada", real, meu, 17);

	memset(meu, '.', sizeof meu);
	memset(real, '.', sizeof real);
	ft_memmove(meu, "sem sobreposicao", 16);
	memmove(real, "sem sobreposicao", 16);
	IGUAL_MEM("sem sobreposicao", real, meu, sizeof meu);
}
