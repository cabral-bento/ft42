#include "ft42.h"
#include "libft.h"

static char	*referencia(char const *s, char const *set)
{
	size_t	inicio;
	size_t	fim;
	char	*out;

	if (!s || !set)
		return (NULL);
	inicio = 0;
	while (s[inicio] && strchr(set, s[inicio]))
		inicio++;
	fim = strlen(s);
	while (fim > inicio && strchr(set, s[fim - 1]))
		fim--;
	out = malloc(fim - inicio + 1);
	if (!out)
		return (NULL);
	memcpy(out, s + inicio, fim - inicio);
	out[fim - inicio] = '\0';
	return (out);
}

static void um(const char *s, const char *set, const char *nome)
{
	char	*esperado;
	char	*meu;

	esperado = referencia(s, set);
	meu = ft_strtrim(s, set);
	IGUAL_STR(nome, esperado, meu);
	free(esperado);
	free(meu);
}

void	testar(void)
{
	um("  abc  ", " ", "espacos nos dois lados");
	um("abc", " ", "nada a cortar");
	um("   ", " ", "tudo a cortar");
	um("", " ", "string vazia");
	um("abc", "", "set vazio");
	um("xxabcxx", "x", "um caractere no set");
	um("xyabcyx", "xy", "varios caracteres no set");
	um("\t\n abc \n\t", " \t\n", "brancos variados");
	um("aaa", "a", "tudo igual ao set");
	um("abcabc", "abc", "tudo no set");
	/* So as pontas cortam, mesmo que o set apareca no meio. */
	um("xaxbxcx", "x", "o set tambem aparece no meio");
}
