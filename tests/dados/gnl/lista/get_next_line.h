#ifndef GET_NEXT_LINE_H
# define GET_NEXT_LINE_H

# include <stdlib.h>
# include <unistd.h>

typedef struct s_piece
{
	char			*text;
	ssize_t			size;
	struct s_piece	*next;
}	t_piece;

char	*get_next_line(int fd);
ssize_t	until_newline(t_piece *list);
char	*take(t_piece **list, ssize_t size);
void	drop_all(t_piece **list);

#endif
