#include "get_next_line.h"

void	drop_all(t_piece **list)
{
	t_piece	*next;

	while (*list)
	{
		next = (*list)->next;
		free((*list)->text);
		free(*list);
		*list = next;
	}
}

/* The bytes of the first line, or -1 if it has not ended. */
ssize_t	until_newline(t_piece *list)
{
	ssize_t	total;
	ssize_t	i;

	total = 0;
	while (list)
	{
		i = 0;
		while (i < list->size)
			if (list->text[i++] == '\n')
				return (total + i);
		total += list->size;
		list = list->next;
	}
	return (-1);
}

/* The first `size` bytes, taken out of the list. */
char	*take(t_piece **list, ssize_t size)
{
	char	*line;
	ssize_t	done;
	ssize_t	i;
	t_piece	*first;

	line = malloc(size + 1);
	done = 0;
	while (line && done < size)
	{
		first = *list;
		i = 0;
		while (i < first->size && done < size)
			line[done++] = first->text[i++];
		first->size -= i;
		if (first->size)
		{
			done = 0;
			while (done < first->size)
			{
				first->text[done] = first->text[done + i];
				done++;
			}
			break ;
		}
		*list = first->next;
		free(first->text);
		free(first);
	}
	if (line)
		line[size] = '\0';
	return (line);
}
