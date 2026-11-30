#include "ft42.h"
#include "libft.h"

void	testar(void)
{
	unsigned char	*meu;
	unsigned char	zeros[64];

	memset(zeros, 0, sizeof zeros);

	meu = ft_calloc(10, sizeof(char));
	VERDADE("devolve memoria", meu != NULL);
	if (meu)
	{
		IGUAL_MEM("vem a zeros", zeros, meu, 10);
		free(meu);
	}

	meu = ft_calloc(5, sizeof(int));
	VERDADE("conta vezes tamanho", meu != NULL);
	if (meu)
	{
		IGUAL_MEM("20 bytes a zeros", zeros, meu, 5 * sizeof(int));
		free(meu);
	}

	/* Zero elementos: a norma permite NULL ou um ponteiro libertavel. As duas
	   formas estao certas, por isso so se verifica que nao rebenta. */
	meu = ft_calloc(0, 10);
	CONTA();
	free(meu);
	meu = ft_calloc(10, 0);
	CONTA();
	free(meu);

	meu = ft_calloc(1, 1);
	VERDADE("um byte", meu != NULL);
	if (meu)
	{
		IGUAL_MEM("esse byte e zero", zeros, meu, 1);
		free(meu);
	}
}
