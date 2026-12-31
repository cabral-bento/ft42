#ifndef GET_NEXT_LINE_H
# define GET_NEXT_LINE_H

# include <stdlib.h>
# include <unistd.h>

# ifndef BUFFER_SIZE
#  define BUFFER_SIZE 42
# endif

char	*get_next_line(int fd);
size_t	gnl_len(const char *s);
int		gnl_has_newline(const char *s);
char	*gnl_join(char *old, const char *more);
char	*gnl_copy(const char *s, size_t size);

#endif
