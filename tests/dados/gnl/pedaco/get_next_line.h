#ifndef GET_NEXT_LINE_H
# define GET_NEXT_LINE_H
# include <stdlib.h>
# include <unistd.h>
# ifndef BUFFER_SIZE
#  define BUFFER_SIZE 1
# endif
# define MOST 1024

typedef struct s_read
{
	char	text[BUFFER_SIZE + 1];
	ssize_t	size;
	ssize_t	at;
}	t_read;

char	*get_next_line(int fd);
int		next_char(int fd, t_read *from, char *c);
char	*wider(char *line, size_t used, size_t *room);

#endif
