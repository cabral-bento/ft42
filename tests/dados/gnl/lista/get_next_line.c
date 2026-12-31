#include "get_next_line.h"

static ssize_t	add_piece(int fd, t_piece **list)
{
	t_piece	*made;
	ssize_t	got;

	made = malloc(sizeof(*made));
	if (!made)
		return (-1);
	made->next = NULL;
	made->text = malloc(BUFFER_SIZE);
	got = -1;
	if (made->text)
		got = read(fd, made->text, BUFFER_SIZE);
	made->size = got;
	if (got <= 0)
	{
		free(made->text);
		free(made);
		return (got);
	}
	while (*list)
		list = &(*list)->next;
	*list = made;
	return (1);
}

static ssize_t	all_of_it(t_piece *list)
{
	ssize_t	total;

	total = 0;
	while (list)
	{
		total += list->size;
		list = list->next;
	}
	return (total);
}

char	*get_next_line(int fd)
{
	static t_piece	*lists[1024];
	ssize_t			size;
	ssize_t			got;

	if (fd < 0 || fd > 1023 || BUFFER_SIZE < 1)
		return (NULL);
	size = until_newline(lists[fd]);
	got = 1;
	while (size < 0 && got > 0)
	{
		got = add_piece(fd, &lists[fd]);
		size = until_newline(lists[fd]);
	}
	if (size < 0 && got == 0)
		size = all_of_it(lists[fd]);
	if (size > 0)
		return (take(&lists[fd], size));
	drop_all(&lists[fd]);
	return (NULL);
}
