/*
 * What calls get_next_line in each case. ft42 runs it with the reference and
 * with the answer, and compares the two outputs.
 *
 * One line for each call: where it reads from, the number of the call, and
 * what came back, between quotes and with the invisible characters written
 * out. The start of the line goes out before the call: if the program crashes,
 * what is missing says where.
 *
 *	each N FILE...	N calls for one file, then N for the next one
 *	turn N FILE...	one call for each file, N times
 *	bad FILE		a descriptor that is -1, and one that was closed
 *	folder			the descriptor of a folder: `read` fails
 *	broken			one that gives a line and a half, and then fails
 *	size FILE		whether some `read` of one call asks for BUFFER_SIZE
 *	pipe N TEXT		N calls for a pipe that has TEXT and stays open
 *
 * It includes no header of the answer: whether the prototype is there is seen
 * by another phase. A failure of its own ends in `abort`, so that the
 * reference is the one that fails, and not the answer.
 */
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

char	*get_next_line(int fd);

static char		g_out[65536];
static size_t	g_used;
/* Whether some `read` asked for BUFFER_SIZE bytes. */
static int		g_asked;

static void	send_out(void);
static void	put(const char *text);

/*
 * The `read` that the answer calls, to see a loop that never ends without
 * waiting for a time limit: with the few calls of a case, nobody needs to be
 * told a thousand times in a row that there is nothing more. A `read` of zero
 * bytes only asks whether the descriptor is good. The sanitizer has a `read` of
 * its own, that checks the buffer: there this one is left out.
 */
#ifndef __SANITIZE_ADDRESS__
static int		g_nothing;

ssize_t	read(int fd, void *buffer, size_t size)
{
	ssize_t	got;

#ifdef BUFFER_SIZE
	if (size && size == (size_t)BUFFER_SIZE)
		g_asked = 1;
#endif
	got = syscall(SYS_read, fd, buffer, size);
	if (got > 0)
		g_nothing = 0;
	else if (size && ++g_nothing == 1000)
	{
		put(got ? "LOOPS -1\n" : "LOOPS 0\n");
		send_out();
		_exit(0);
	}
	return (got);
}
#endif

static void	send_out(void)
{
	size_t	sent;
	ssize_t	now;

	sent = 0;
	while (sent < g_used)
	{
		now = write(1, g_out + sent, g_used - sent);
		if (now <= 0)
			abort();
		sent += now;
	}
	g_used = 0;
}

static void	put(const char *text)
{
	while (*text)
	{
		if (g_used == sizeof(g_out))
			send_out();
		g_out[g_used++] = *text++;
	}
}

static void	put_line(const char *line)
{
	char	code[8];

	if (!line)
	{
		put("NULL\n");
		return ;
	}
	put("\"");
	while (*line)
	{
		if (*line == '\n')
			put("\\n");
		else if (*line < ' ' || *line > '~' || *line == '\\')
		{
			snprintf(code, sizeof(code), "\\x%02x", (unsigned char)*line);
			put(code);
		}
		else
		{
			code[0] = *line;
			code[1] = '\0';
			put(code);
		}
		line++;
	}
	put("\"\n");
}

static void	say_call(const char *from, int number)
{
	char	text[16];

	snprintf(text, sizeof(text), " %d: ", number);
	put(from);
	put(text);
	send_out();
}

static void	call(const char *from, int number, int fd)
{
	char	*line;

	say_call(from, number);
	line = get_next_line(fd);
	put_line(line);
	send_out();
	free(line);
}

static int	open_or_abort(const char *path)
{
	int	fd;

	fd = open(path, O_RDONLY);
	if (fd < 0)
		abort();
	return (fd);
}

static void	each(int calls, int files, char **names)
{
	int	fd;
	int	i;
	int	n;

	i = -1;
	while (++i < files)
	{
		fd = open_or_abort(names[i]);
		n = 0;
		while (n++ < calls)
			call(names[i], n, fd);
		close(fd);
	}
}

static void	turn(int calls, int files, char **names)
{
	int	fd[8];
	int	i;
	int	n;

	if (files > 8)
		abort();
	i = -1;
	while (++i < files)
		fd[i] = open_or_abort(names[i]);
	n = 0;
	while (n++ < calls)
	{
		i = -1;
		while (++i < files)
			call(names[i], n, fd[i]);
	}
	while (i--)
		close(fd[i]);
}

/* The letter the system gives to what a process is doing: `S` is waiting. */
static char	state_of(pid_t pid)
{
	char	text[512];
	char	*after;
	int		fd;
	ssize_t	size;

	snprintf(text, sizeof(text), "/proc/%d/stat", (int)pid);
	fd = open(text, O_RDONLY);
	if (fd < 0)
		return ('?');
	size = read(fd, text, sizeof(text) - 1);
	close(fd);
	if (size <= 0)
		return ('?');
	text[size] = '\0';
	after = strrchr(text, ')');
	if (!after || !after[1])
		return ('?');
	return (after[2]);
}

/*
 * Whether the reader got stuck: the pipe is empty and it is still waiting, five
 * looks in a row. It is not a time limit: a slow reader is running, and not
 * waiting. Whoever reads once more than it needs waits here for ever.
 */
static int	got_stuck(pid_t reader, int from, int done)
{
	struct pollfd	end;
	int				left;
	int				seen;

	end.fd = done;
	end.events = POLLIN;
	seen = 0;
	while (seen < 5)
	{
		if (poll(&end, 1, 20) != 0)
			return (0);
		if (ioctl(from, FIONREAD, &left) == 0 && left == 0
			&& state_of(reader) == 'S')
			seen++;
		else
			seen = 0;
	}
	return (1);
}

static void	from_pipe(int calls, const char *all)
{
	ssize_t	size;
	int		n;
	int		text[2];
	int		done[2];
	int		status;
	pid_t	watcher;
	char	*line;

	size = strlen(all);
	if (pipe(text) || pipe(done) || write(text[1], all, size) != size)
		abort();
	watcher = fork();
	if (watcher < 0)
		abort();
	if (watcher == 0)
	{
		close(done[1]);
		_exit(got_stuck(getppid(), text[0], done[0]));
	}
	close(text[1]);
	close(done[0]);
	n = 0;
	while (++n < calls)
		call("pipe", n, text[0]);
	say_call("pipe", n);
	line = get_next_line(text[0]);
	close(done[1]);
	if (waitpid(watcher, &status, 0) < 0)
		abort();
	if (WIFEXITED(status) && WEXITSTATUS(status) == 1)
		put("WAITED\n");
	else
		put_line(line);
	send_out();
	free(line);
	close(text[0]);
}

/*
 * A `read` that really fails after half a line, with the sanitizer's `read` as
 * well: closing the other end with something there still to read is an error
 * here, which comes after the text that had arrived. Two more calls after the
 * line: the one that fails, and one that shows whether what was kept is gone.
 */
static void	broken(void)
{
	int	end[2];
	int	n;

	if (socketpair(AF_UNIX, SOCK_STREAM, 0, end) || write(end[0], "x", 1) != 1
		|| write(end[1], "ok\numa l", 8) != 8 || close(end[1]))
		abort();
	n = 0;
	while (n++ < 3)
		call("broken", n, end[0]);
	close(end[0]);
}

int	main(int argc, char **argv)
{
	int	fd;

	if (argc > 3 && !strcmp(argv[1], "each"))
		each(atoi(argv[2]), argc - 3, argv + 3);
	else if (argc > 3 && !strcmp(argv[1], "turn"))
		turn(atoi(argv[2]), argc - 3, argv + 3);
	else if (argc == 3 && !strcmp(argv[1], "bad"))
	{
		call("fd -1", 1, -1);
		fd = open_or_abort(argv[2]);
		close(fd);
		call("closed fd", 1, fd);
	}
	else if (argc == 3 && !strcmp(argv[1], "size"))
	{
		fd = open_or_abort(argv[2]);
		call(argv[2], 1, fd);
		put(g_asked ? "ASKED\n" : "NOT ASKED\n");
		send_out();
		close(fd);
	}
	else if (argc == 2 && !strcmp(argv[1], "folder"))
	{
		fd = open_or_abort(".");
		call("folder fd", 1, fd);
		close(fd);
	}
	else if (argc == 2 && !strcmp(argv[1], "broken"))
		broken();
	else if (argc == 4 && !strcmp(argv[1], "pipe"))
		from_pipe(atoi(argv[2]), argv[3]);
	else
		abort();
	return (0);
}
