#include "get_next_line.h"

static char	*fill(int fd, char *rest)
{
	char	*buffer;
	ssize_t	got;

	buffer = malloc((size_t)BUFFER_SIZE + 1);
	if (!buffer)
		return (free(rest), NULL);
	got = 1;
	while (!gnl_has_newline(rest))
	{
		got = read(fd, buffer, BUFFER_SIZE);
		if (got <= 0)
			break ;
		buffer[got] = '\0';
		rest = gnl_join(rest, buffer);
	}
	free(buffer);
	if (got < 0)
		return (free(rest), NULL);
	return (rest);
}

char	*get_next_line(int fd)
{
	static char	*rest;
	char		*line;
	char		*left;
	size_t		size;

	if (fd < 0 || BUFFER_SIZE <= 0)
		return (NULL);
	rest = fill(fd, rest);
	if (!rest || !*rest)
		return (free(rest), rest = NULL, NULL);
	size = 0;
	while (rest[size] && rest[size] != '\n')
		size++;
	if (rest[size] == '\n')
		size++;
	line = gnl_copy(rest, size);
	left = NULL;
	if (rest[size])
		left = gnl_copy(rest + size, gnl_len(rest + size));
	free(rest);
	rest = left;
	return (line);
}
