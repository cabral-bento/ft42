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
	/* Sem conversoes. */
	COMPARAR("texto simples", "ola mundo");
	COMPARAR("string vazia", "%s", "");
	COMPARAR("com newline", "linha\n");
	COMPARAR("com tab", "a\tb");

	/* %c */
	COMPARAR("%c letra", "[%c]", 'a');
	COMPARAR("%c digito", "[%c]", '0');
	COMPARAR("%c espaco", "[%c]", ' ');
	/* O caractere nulo conta 1 no valor devolvido, e e um byte impresso. */
	COMPARAR("%c nulo", "[%c]", '\0');
	COMPARAR("%c varios", "%c%c%c", 'a', 'b', 'c');

	/* %s */
	COMPARAR("%s normal", "[%s]", "abc");
	COMPARAR("%s vazia", "[%s]", "");
	COMPARAR("%s NULL", "[%s]", (char *)NULL);
	COMPARAR("%s varias", "%s-%s", "a", "b");

	/* %d e %i */
	COMPARAR("%d zero", "[%d]", 0);
	COMPARAR("%d positivo", "[%d]", 42);
	COMPARAR("%d negativo", "[%d]", -42);
	COMPARAR("%d INT_MAX", "[%d]", 2147483647);
	/* O INT_MIN: negar antes de imprimir nao funciona. */
	COMPARAR("%d INT_MIN", "[%d]", INT_MIN);
	COMPARAR("%i igual ao %d", "[%i]", -7);

	/* %u */
	COMPARAR("%u zero", "[%u]", 0u);
	COMPARAR("%u normal", "[%u]", 42u);
	COMPARAR("%u UINT_MAX", "[%u]", 4294967295u);
	/* Um negativo passado a %u le-se como unsigned. */
	COMPARAR("%u com bits de um negativo", "[%u]", (unsigned)-1);

	/* %x e %X */
	COMPARAR("%x zero", "[%x]", 0u);
	COMPARAR("%x minusculas", "[%x]", 255u);
	COMPARAR("%X maiusculas", "[%X]", 255u);
	COMPARAR("%x UINT_MAX", "[%x]", 4294967295u);
	COMPARAR("%X UINT_MAX", "[%X]", 4294967295u);
	COMPARAR("%x so letras", "[%x]", 48879u);

	/* %% */
	COMPARAR("%% sozinho", "[%%]");
	COMPARAR("%% entre texto", "100%% feito");

	/* Combinacoes, que e onde o contador de caracteres se perde. */
	COMPARAR("tudo junto", "%c %s %d %i %u %x %X %%",
		'z', "txt", -1, 2, 3u, 4u, 5u);
	COMPARAR("muitas conversoes", "%d%d%d%d%d%d%d%d%d%d",
		1, 2, 3, 4, 5, 6, 7, 8, 9, 0);
	COMPARAR("texto entre conversoes", "a%db%sc%dd", 1, "x", 2);
	{
		char	grande[2048];

		memset(grande, 'k', sizeof grande - 1);
		grande[sizeof grande - 1] = '\0';
		COMPARAR("string de 2047 caracteres", "%s", grande);
	}
}
