/*
 * The reference of the get_next_line cases, in a single file. It keeps what was
 * left over by descriptor, so it is also the reference of the bonus.
 */
#include <stdlib.h>
#include <unistd.h>

#ifndef BUFFER_SIZE
# define BUFFER_SIZE 42
#endif
#define DESCRIPTORS 1024

/* The size of the first line, with its newline; 0 if it has not ended. */
static size_t	line_size(const char *text, size_t size)
{
	size_t	i;

	i = 0;
	while (i < size)
		if (text[i++] == '\n')
			return (i);
	return (0);
}

/* `size` bytes of `from`, after the `kept` of `old`, which is freed. */
static char	*joined(char *old, size_t kept, const char *from, size_t size)
{
	char	*made;
	size_t	i;

	made = malloc(kept + size + 1);
	if (made)
	{
		i = -1;
		while (++i < kept)
			made[i] = old[i];
		i = -1;
		while (++i < size)
			made[kept + i] = from[i];
		made[kept + size] = '\0';
	}
	free(old);
	return (made);
}

char	*get_next_line(int fd)
{
	static char		*rest[DESCRIPTORS];
	static size_t	kept[DESCRIPTORS];
	char			*buffer;
	char			*line;
	ssize_t			got;
	size_t			size;

	if (fd < 0 || fd >= DESCRIPTORS || BUFFER_SIZE <= 0)
		return (NULL);
	buffer = malloc(BUFFER_SIZE);
	got = 1;
	while (buffer && got > 0 && !line_size(rest[fd], kept[fd]))
	{
		got = read(fd, buffer, BUFFER_SIZE);
		if (got > 0)
			rest[fd] = joined(rest[fd], kept[fd], buffer, got);
		if (got > 0)
			kept[fd] += got;
		if (got > 0 && !rest[fd])
			got = -1;
	}
	free(buffer);
	if (!rest[fd])
		kept[fd] = 0;
	size = line_size(rest[fd], kept[fd]);
	if (!size)
		size = kept[fd];
	line = NULL;
	if (buffer && got >= 0 && rest[fd] && size)
		line = joined(NULL, 0, rest[fd], size);
	if (line && kept[fd] > size)
	{
		buffer = joined(NULL, 0, rest[fd] + size, kept[fd] - size);
		free(rest[fd]);
		rest[fd] = buffer;
		kept[fd] -= size;
		return (line);
	}
	free(rest[fd]);
	rest[fd] = NULL;
	kept[fd] = 0;
	return (line);
}
