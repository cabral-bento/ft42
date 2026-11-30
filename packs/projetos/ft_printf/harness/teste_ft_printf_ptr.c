#include "ft42.h"
#include "ft_printf.h"

/*  Compara o teu ft_printf com o printf real: o conteudo impresso E o valor
 *  devolvido.
 *
 *  Cada lado corre com o stdout desviado para um tubo, com `fflush` antes e
 *  depois. Sem o flush, o `printf` acumula no buffer e o `write` nao, os blocos
 *  saem trocados, e a comparacao da falso-negativo. Medimos isso.
 */
#define COMPARAR(nome, ...)                                                   \
    do {                                                                      \
        char    _meu[8192];                                                   \
        char    _real[8192];                                                  \
        int     _rm;                                                          \
        int     _rr;                                                          \
        char    _d[192];                                                      \
                                                                              \
        CAPTURA_STDOUT(_meu, sizeof _meu, _rm, ft_printf(__VA_ARGS__));       \
        CAPTURA_STDOUT(_real, sizeof _real, _rr, printf(__VA_ARGS__));        \
        snprintf(_d, sizeof _d, "%s: o que foi impresso", (nome));            \
        IGUAL_STR(_d, _real, _meu);                                           \
        snprintf(_d, sizeof _d, "%s: valor devolvido", (nome));               \
        IGUAL_INT(_d, _rr, _rm);                                              \
    } while (0)

void	testar(void)
{
	int	x;

	/* O %p e o unico cujo formato exacto varia entre implementacoes, mas no
	   Linux com glibc e "0x" seguido de hexadecimal minusculo -- e e isso que
	   a moulinette compara. */
	COMPARAR("%p NULL", "[%p]", (void *)NULL);
	COMPARAR("%p um endereco", "[%p]", (void *)&x);
	COMPARAR("%p valor baixo", "[%p]", (void *)1);
	COMPARAR("%p valor alto", "[%p]", (void *)0x7fffffffffff);
	COMPARAR("%p varios", "%p %p", (void *)&x, (void *)NULL);
}
