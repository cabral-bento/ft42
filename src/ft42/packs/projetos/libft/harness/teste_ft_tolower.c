#include "ft42.h"
#include "libft.h"

/*  A referencia e a DEFINICAO do subject, nao a libc.
 *
 *  Passar um valor negativo (que nao seja EOF) ao `toupper` da libc e
 *  comportamento indefinido: o glibc indexa uma tabela e pode devolver
 *  qualquer coisa. Comparar com isso reprova codigo correcto em 127 dos 384
 *  casos -- apanhado ao correr contra um libft real.
 *
 *  E a mesma licao do MESMO_SINAL no ft_strncmp: nao se compara com
 *  comportamento que a norma nao define.
 */
static int	referencia(int c)
{
	if (c >= 'A' && c <= 'Z')
		return (c + 32);
	return (c);
}

void	testar(void)
{
	int	c;

	c = -128;
	while (c <= 255)
	{
		char	desc[64];

		snprintf(desc, sizeof desc, "c = %d", c);
		IGUAL_INT(desc, referencia(c), ft_tolower(c));
		c++;
	}
	/* As letras, explicitamente, para o relatorio dizer o que importa. */
	IGUAL_INT("maiuscula vira minuscula", referencia('A'), ft_tolower('A'));
	IGUAL_INT("digito fica igual", '5', ft_tolower('5'));
	IGUAL_INT("espaco fica igual", ' ', ft_tolower(' '));
	IGUAL_INT("zero fica igual", 0, ft_tolower(0));
}
