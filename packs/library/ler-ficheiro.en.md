# Reading from a file (open, read, close)

## what it is

The sequence any program goes through to read from disk: ask the kernel for a
descriptor, read in chunks until the end, and give it back. Three system calls,
and none of them hands you a finished line.

## how you write it

    #include <fcntl.h>     /* open  */
    #include <unistd.h>    /* read, close */

    int		fd;
    char	buf[BUFFER_SIZE];
    ssize_t	lidos;

    fd = open("dados.txt", O_RDONLY);
    if (fd < 0)
    	return (1);
    lidos = read(fd, buf, BUFFER_SIZE);
    while (lidos > 0)
    {
    	trata(buf, (size_t)lidos);
    	lidos = read(fd, buf, BUFFER_SIZE);
    }
    close(fd);
    if (lidos < 0)
    	return (1);           /* erro a meio: não se finge que acabou */

## how it works

**`open` returns -1 on error, and `errno` says which.** Missing file, no
permission, it is a directory: all -1, and the difference is in `errno`. In 42
projects handling the -1 is enough.

**`read` advances a cursor.** Each read continues where the last one stopped.
There is no «read line 5»: there is reading bytes, in order, and counting.

**The chunk size is a choice, not a limit.** Reading one byte at a time works
and makes one system call per byte — thousands of times slower. 4096 is the
usual, because it is a memory page and what the disk hands over at once.

**A file has no lines.** It has bytes, some of which are `'\n'`. Handing a line
to whoever asks is your work: accumulate what you read, look for the `'\n'`,
return up to it, and **keep the rest** for the next call.

**What is left over between calls has to live somewhere.** In a `static`
variable, in a struct the caller passes, or in a global buffer. That is
`get_next_line`'s design decision, and it is why the project exists.

**Opening a directory is not an `open` error.** It is a `read` error: `open` on
a directory with `O_RDONLY` succeeds on Linux, and `read` returns -1 with
`EISDIR`. It is one of the cases the moulinette tests.

**End and error are not the same.** `0` is «finished»; `-1` is «I could not».
A `while (read(...) > 0)` treats them alike, and a program that reports «read
the whole file» when the disk failed is lying.

## examples

Counting a file's lines, which is `wc -l` by hand:

    int		fd;
    char	buf[4096];
    ssize_t	lidos;
    int		linhas;
    ssize_t	i;

    fd = open(caminho, O_RDONLY);
    if (fd < 0)
    	return (-1);
    linhas = 0;
    lidos = read(fd, buf, 4096);
    while (lidos > 0)
    {
    	i = 0;
    	while (i < lidos)
    	{
    		if (buf[i] == '\n')
    			linhas++;
    		i++;
    	}
    	lidos = read(fd, buf, 4096);
    }
    close(fd);
    if (lidos < 0)
    	return (-1);
    return (linhas);

The heart of `get_next_line`: accumulate until there is a `'\n'`:

    static char	*resto;            /* o que sobrou da chamada anterior */

    while (!tem_newline(resto))
    {
    	lidos = read(fd, buf, BUFFER_SIZE);
    	if (lidos <= 0)
    		break ;
    	buf[lidos] = '\0';
    	resto = junta_e_liberta(resto, buf);
    }

Opening to write, which takes other flags:

    fd = open("saida.txt", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    /* O_APPEND em vez de O_TRUNC acrescenta ao fim */

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `if (fd)` | 0 is a valid descriptor | `if (fd < 0)` |
| `while (read(fd, buf, n))` | -1 looks like data | `while (lidos > 0)` |
| using `buf` as a string | `read` does not terminate | `buf[lidos] = '\0'` |
| `char lidos` | -1 becomes 255 | `ssize_t lidos` |
| forgetting `close` | exhausts descriptors | always close, even on error |
| `open` with `O_CREAT` and no mode | random permissions | `open(..., O_CREAT, 0644)` |
| keeping the leftover in a local | lost between calls | `static`, or passed by the caller |

## see also

- **file descriptors** — what the number `open` returns is
- **static variables and state between calls** — where the leftover lives
- **dynamic memory (malloc, free)** — the line you return is allocated
- **memory leaks and how to find them** — `get_next_line` is where they live
- **writing to the screen with write** — the same idea, backwards
