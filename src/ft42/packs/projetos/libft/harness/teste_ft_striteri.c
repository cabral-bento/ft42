#include "ft42.h"
#include "libft.h"

static void	maiuscula(unsigned int i, char *c)
{
	(void)i;
	if (*c >= 'a' && *c <= 'z')
		*c -= 32;
}

static void	marca_o_indice(unsigned int i, char *c)
{
	*c = '0' + (char)(i % 10);
}

void	testar(void)
{
	char	buffer[32];

	/* Ao contrario do strmapi, altera a string NO LUGAR e nao devolve nada. */
	strcpy(buffer, "abc");
	ft_striteri(buffer, maiuscula);
	IGUAL_STR("altera no lugar", "ABC", buffer);

	strcpy(buffer, "xxxxx");
	ft_striteri(buffer, marca_o_indice);
	IGUAL_STR("o indice comeca em zero", "01234", buffer);

	strcpy(buffer, "");
	ft_striteri(buffer, maiuscula);
	IGUAL_STR("string vazia", "", buffer);

	strcpy(buffer, "Ola Mundo");
	ft_striteri(buffer, maiuscula);
	IGUAL_STR("com espaco", "OLA MUNDO", buffer);

	strcpy(buffer, "abc");
	ft_striteri(buffer, maiuscula);
	VERDADE("nao mexe no terminador", buffer[3] == '\0');
}
