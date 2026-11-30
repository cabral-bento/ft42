#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	unsigned char	meu[32];
	unsigned char	real[32];
	void			*devolvido;

	memset(meu, 'A', sizeof meu);
	memset(real, 'A', sizeof real);
	devolvido = ft_memset(meu + 4, 'Z', 8);
	memset(real + 4, 'Z', 8);
	IGUAL_MEM("escreve 8 bytes no meio", real, meu, sizeof meu);
	IGUAL_PTR("devolve o ponteiro recebido", meu + 4, devolvido);

	memset(meu, 'A', sizeof meu);
	memset(real, 'A', sizeof real);
	ft_memset(meu, 'Z', 0);
	IGUAL_MEM("n = 0 nao escreve nada", real, meu, sizeof meu);

	memset(real, 0, sizeof real);
	ft_memset(meu, 0, sizeof meu);
	IGUAL_MEM("preenche com zero", real, meu, sizeof meu);

	/* O `int` e convertido para `unsigned char`: so o byte de baixo conta. */
	memset(real, 0, sizeof real);
	memset(real, 0x141 & 0xFF, 16);
	ft_memset(meu, 0, sizeof meu);
	ft_memset(meu, 0x141, 16);
	IGUAL_MEM("converte o int para unsigned char", real, meu, sizeof meu);

	memset(real, 0, sizeof real);
	memset(real, -1, 16);
	ft_memset(meu, 0, sizeof meu);
	ft_memset(meu, -1, 16);
	IGUAL_MEM("aceita valores negativos", real, meu, sizeof meu);
}
