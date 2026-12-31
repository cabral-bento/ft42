#include "get_next_line.h"

/* 1 with a character, 0 at the end of the file, -1 if `read` failed. */
int	next_char(int fd, t_read *from, char *c)
{
	ssize_t	got;

	if (from->at >= from->size)
	{
		from->at = 0;
		got = read(fd, from->text, BUFFER_SIZE);
		from->size = got * (got > 0);
		if (got <= 0)
			return (got);
	}
	*c = from->text[from->at++];
	return (1);
}

char	*wider(char *line, size_t used, size_t *room)
{
	char	*made;
	size_t	i;

	if (used + 1 < *room)
		return (line);
	*room = *room * 2 + 2;
	made = malloc(*room);
	i = -1;
	while (made && ++i < used)
		made[i] = line[i];
	free(line);
	return (made);
}
