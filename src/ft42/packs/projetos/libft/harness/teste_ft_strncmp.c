#include "ft42.h"
#include "libft.h"

static void um(const char *a, const char *b, size_t n, const char *nome)
{
	/* O subject pede o SINAL, nao o valor: a norma C diz apenas "menor,
	   igual ou maior que zero". Exigir o valor exacto reprova codigo certo. */
	MESMO_SINAL(nome, strncmp(a, b, n), ft_strncmp(a, b, n));
}

void	testar(void)
{
	um("abc", "abc", 3, "iguais");
	um("abc", "abd", 3, "menor no ultimo");
	um("abd", "abc", 3, "maior no ultimo");
	um("abc", "abd", 2, "n para antes da diferenca");
	um("", "", 1, "ambas vazias");
	um("", "a", 1, "primeira vazia");
	um("a", "", 1, "segunda vazia");
	um("abc", "abc", 0, "n = 0 e sempre igual");
	um("abc", "abcdef", 6, "a primeira acaba antes");
	um("abcdef", "abc", 6, "a segunda acaba antes");
	/* Compara como unsigned char: 200 e maior que 'a', nao menor. */
	um("\200", "\0", 1, "byte alto compara como unsigned");
	um("\377", "\1", 1, "0xFF e maior que 0x01");
}
