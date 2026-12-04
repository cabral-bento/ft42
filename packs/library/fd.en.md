# File descriptors

## what it is

An integer the kernel gives you to refer to something you read from or write
to: a file, the terminal, a pipe, a network connection. In Unix it is all the
same thing, and that is why `write` works for the screen and for a file.

## how you write it

    0    STDIN_FILENO    a entrada  — o que te escrevem
    1    STDOUT_FILENO   a saída    — o resultado
    2    STDERR_FILENO   os erros   — as mensagens

    int	fd = open("dados.txt", O_RDONLY);
    if (fd < 0)
    	return (1);                  /* -1 é o único sinal de erro */

    char	buf[64];
    ssize_t	lidos = read(fd, buf, 64);   /* 0 = fim, -1 = erro */

    write(2, "erro\n", 5);               /* para o stderr */
    close(fd);

## how it works

**It is an index, not a pointer.** The kernel keeps a per-process table; the
number is a position in it. That is why one process's `fd` means nothing in
another, and why it survives a `fork` (the table is copied).

**The first three come open.** Every program starts with 0, 1 and 2 ready. A
new `open` gets the **lowest free number** — after closing 3, the next `open`
gives 3 again. That is what makes redirection tricks work.

**`read` returns three different things.** A positive number (how many bytes it
read, **possibly fewer** than you asked for), `0` (end of file) or `-1` (error).
Handling all three is what separates code that works from code that works on
your test file.

**A partial read is not an error.** From a file, `read` usually gives what you
asked; from a pipe, a terminal or a socket, it gives what was there. Whoever
assumes `read(fd, buf, 100)` returns 100 has written a bug that shows up in
production.

**There is no buffering.** `read` and `write` are system calls: each one is a
trip into the kernel. The libc `printf` gathers everything in a buffer and
writes once — that is why mixing `printf` and `write(1, ...)` comes out
scrambled.

**Closing gives the number back.** A process has a limit (typically 1024 or
more); forgetting `close` in a loop exhausts it and `open` starts returning -1.

**There is no terminator.** `read` does not put a `'\0'` at the end: it writes
the bytes it read, and nothing else. Using the buffer as a string without
terminating it reads whatever was in memory after it.

## examples

Reading a whole file, handling all three returns:

    int		fd;
    char	buf[1024];
    ssize_t	lidos;

    fd = open("dados.txt", O_RDONLY);
    if (fd < 0)
    	return (1);
    lidos = read(fd, buf, 1023);
    while (lidos > 0)
    {
    	buf[lidos] = '\0';          /* o read não termina nada */
    	write(1, buf, (size_t)lidos);
    	lidos = read(fd, buf, 1023);
    }
    close(fd);
    if (lidos < 0)
    	return (1);

Writing to stderr, which is what an error message deserves:

    write(2, "push_swap: Error\n", 17);

Reading from stdin, which is just descriptor 0:

    lidos = read(0, buf, 64);

What `get_next_line` has to survive, and why:

    /* BUFFER_SIZE = 1       → uma chamada por byte            */
    /* BUFFER_SIZE = 42      → o caso normal                   */
    /* BUFFER_SIZE = 9999999 → o ficheiro inteiro numa chamada */
    /* fd inválido           → read devolve -1, e não se mente */

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `if (fd)` to test `open` | 0 is a valid fd | `if (fd < 0)` |
| `if (read(...))` alone | confuses error with end | tell `0` from `-1` |
| assuming it read everything | fails on pipes and sockets | loop until `0` |
| using the buffer as a string | reads memory past it | `buf[lidos] = '\0'` |
| `char lidos = read(...)` | -1 and 255 become the same | `ssize_t` |
| forgetting `close` in a loop | exhausts descriptors | always close |
| mixing `printf` and `write` | scrambled output | pick one |

## see also

- **reading from a file (open, read, close)** — the full sequence
- **writing to the screen with write** — the other side
- **static variables and state between calls** — how get_next_line remembers
- **pipes at the system level** — descriptors that join processes
- **processes and fork** — what happens to the descriptor table
