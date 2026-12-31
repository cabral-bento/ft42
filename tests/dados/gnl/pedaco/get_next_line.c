#include "get_next_line.h"

char	*get_next_line(int fd)
{
	static t_read	from[MOST];
	char			blank[43] = {0};
	char			*line;
	size_t			used;
	size_t			room;
	int				got;

	if (fd < 0 || fd >= MOST || BUFFER_SIZE <= 0)
		return (NULL);
	line = NULL;
	used = 0;
	room = 0;
	got = next_char(fd, &from[fd], blank);
	while (got > 0)
	{
		line = wider(line, used, &room);
		if (!line)
			return (NULL);
		line[used++] = blank[0];
		line[used] = '\0';
		if (blank[0] == '\n')
			break ;
		got = next_char(fd, &from[fd], blank);
	}
	if (got < 0)
		return (free(line), NULL);
	return (line);
}
