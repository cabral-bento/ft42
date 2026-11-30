/*  Arrancador dos testes de função. Compilado com um `teste_*.c` e o libft.a
 *  do aluno. Sai com o número de casos falhados.
 */

#include "ft42.h"

int ft42_falhas = 0;
int ft42_casos = 0;

int main(void)
{
	testar();
	printf("%d/%d\n", ft42_casos - ft42_falhas, ft42_casos);
	if (ft42_falhas > 120)
		return (120);
	return (ft42_falhas);
}
