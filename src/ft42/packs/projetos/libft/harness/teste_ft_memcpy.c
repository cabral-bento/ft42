#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	char	meu[64];
	char	real[64];
	void	*devolvido;

	memset(meu, '.', sizeof meu);
	memset(real, '.', sizeof real);
	devolvido = ft_memcpy(meu, "abcdefgh", 8);
	memcpy(real, "abcdefgh", 8);
	IGUAL_MEM("copia 8 bytes", real, meu, sizeof meu);
	IGUAL_PTR("devolve o destino", meu, devolvido);

	memset(meu, '.', sizeof meu);
	memset(real, '.', sizeof real);
	ft_memcpy(meu + 3, "xyz", 0);
	IGUAL_MEM("n = 0 nao escreve nada", real, meu, sizeof meu);

	/* Copia bytes crus, nao strings: o terminador do meio nao para nada. */
	{
		char origem[8] = {'a', '\0', 'b', '\0', 'c', 'd', 'e', 'f'};
		memset(meu, '.', sizeof meu);
		memset(real, '.', sizeof real);
		ft_memcpy(meu, origem, 8);
		memcpy(real, origem, 8);
		IGUAL_MEM("copia bytes, nao para no terminador", real, meu, 8);
	}
	{
		char grande[2048];
		memset(grande, 'k', sizeof grande);
		ft_memcpy(meu, grande, 60);
		memcpy(real, grande, 60);
		IGUAL_MEM("60 bytes de um bloco grande", real, meu, 60);
	}
}
