#include "ft42.h"
#include "libft.h"
#include <strings.h>

void	testar(void)
{
	unsigned char	meu[32];
	unsigned char	real[32];

	memset(meu, 'A', sizeof meu);
	memset(real, 'A', sizeof real);
	ft_bzero(meu + 8, 16);
	bzero(real + 8, 16);
	IGUAL_MEM("zera 16 bytes no meio", real, meu, sizeof meu);

	memset(meu, 'A', sizeof meu);
	memset(real, 'A', sizeof real);
	ft_bzero(meu, 0);
	IGUAL_MEM("n = 0 nao escreve nada", real, meu, sizeof meu);

	memset(meu, 'A', sizeof meu);
	memset(real, 'A', sizeof real);
	ft_bzero(meu, sizeof meu);
	bzero(real, sizeof real);
	IGUAL_MEM("zera tudo", real, meu, sizeof meu);
}
