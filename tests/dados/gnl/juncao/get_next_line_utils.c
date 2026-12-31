#include "get_next_line.h"

size_t	gnl_len(const char *s)
{
	size_t	i;

	i = 0;
	while (s && s[i])
		i++;
	return (i);
}

int	gnl_has_newline(const char *s)
{
	while (s && *s)
		if (*s++ == '\n')
			return (1);
	return (0);
}

char	*gnl_copy(const char *s, size_t size)
{
	char	*made;
	size_t	i;

	made = malloc(size + 1);
	if (!made)
		return (NULL);
	i = 0;
	while (i < size)
	{
		made[i] = s[i];
		i++;
	}
	made[i] = '\0';
	return (made);
}

char	*gnl_join(char *old, const char *more)
{
	char	*made;
	size_t	i;
	size_t	j;

	made = malloc(gnl_len(old) + gnl_len(more) + 1);
	i = 0;
	while (made && old && old[i])
	{
		made[i] = old[i];
		i++;
	}
	j = 0;
	while (made && more[j])
		made[i++] = more[j++];
	if (made)
		made[i] = '\0';
	free(old);
	return (made);
}
