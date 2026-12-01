# The Makefile of a 42 project

## what it is

The rules the moulinette checks, and the shape the Makefile of each project
archetype has: library, program, two binaries, with bonus, with `-D`, with two
libraries, in C++.

## how you write it

The skeleton that serves 90% of the projects:

    NAME = programa
    CC = cc
    CFLAGS = -Wall -Wextra -Werror
    SRCS = main.c util.c
    OBJS = $(SRCS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS)
    →   $(CC) $(CFLAGS) $(OBJS) -o $(NAME)

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

    clean:
    →   rm -f $(OBJS)

    fclean: clean
    →   rm -f $(NAME)

    re: fclean all

    .PHONY: all clean fclean re

And the variations by archetype:

    biblioteca      ar rcs $(NAME) $(OBJS)        NAME = libft.a
    com bónus       bonus: $(OBJS) $(BONUS_OBJS)
    com -D          CFLAGS += -D BUFFER_SIZE=42
    com libft       $(NAME): $(OBJS) $(LIBFT)  +  $(MAKE) -C libft
    dois binários   all: $(CLIENT) $(SERVER)
    pthreads        LDFLAGS += -lpthread
    MLX no Linux    -Lmlx -lmlx -lXext -lX11 -lm -lz
    C++             CXX = c++   CXXFLAGS = -Wall -Wextra -Werror -std=c++98

## how it works

**The five mandatory rules are `all`, `clean`, `fclean`, `re` and `$(NAME)`.**
Miss one and the project is a `0`. And they must do exactly what their name
says: `clean` removes the objects, `fclean` removes the objects **and** the
binary, `re` is `fclean` followed by `all`.

**There must be no relink.** Running `make` twice in a row must do nothing the
second time. The causes are always the same: a target that does not match the
file produced, `all` without `.PHONY`, a prerequisite whose timestamp changes on
its own (a directory, a phony target).

**The flags `-Wall -Wextra -Werror` are mandatory.** And they must be on the
object compilation, not only on the link — that is where the warnings appear.

**`wildcard` is usually forbidden.** The source list is written by hand, and the
reason is concrete: the moulinette grades what **git** tracks, and a `wildcard`
may pick up files that are not in the repository, or miss ones that are.

**No `.o` in the repository.** The `.gitignore` must exclude them, and `fclean`
must delete them — including the ones in subdirectories and in the library.

**Your own library is linked as a file, not as a phony target.** `$(NAME)`
depends on `libft/libft.a`, and that has a rule calling `$(MAKE) -C libft`. With
a `.PHONY` as a prerequisite, the program relinks every time.

**Libraries go at the end of the link line.** The linker reads left to right: a
library before the objects that use it is discarded, and the error is "undefined
reference" to a function that is right there.

**The bonus compiles more files, and forces a rebuild.** The form that does not
lie:

    bonus: fclean $(BONUS_OBJS) $(OBJS)
    →   ...

or a marker file that distinguishes the two builds. A `make bonus` after a
`make` that only links what already existed does not include the bonus.

**In C++ it is `c++` and `-std=c++98`.** The compiler is `c++` (not `g++`), and
`-std=c++98` is mandatory in the modules — which is why `auto` and `nullptr` do
not compile.

## examples

The libft, with bonus:

    NAME = libft.a
    SRCS = ft_strlen.c ft_strdup.c
    BONUS = ft_lstnew.c ft_lstadd_front.c
    OBJS = $(SRCS:.c=.o)
    BONUS_OBJS = $(BONUS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS)
    →   ar rcs $(NAME) $(OBJS)

    bonus: $(OBJS) $(BONUS_OBJS)
    →   ar rcs $(NAME) $(OBJS) $(BONUS_OBJS)

    .PHONY: all bonus clean fclean re

`get_next_line`, with the `BUFFER_SIZE` coming from outside:

    BUFFER_SIZE ?= 42
    CFLAGS = -Wall -Wextra -Werror -D BUFFER_SIZE=$(BUFFER_SIZE)

And you build it with `make BUFFER_SIZE=1` to grade it at the extremes.

`minitalk`, with two binaries:

    CLIENT = client
    SERVER = server

    all: $(CLIENT) $(SERVER)

    $(CLIENT): client.o $(LIBFT)
    →   $(CC) $(CFLAGS) client.o $(LIBFT) -o $(CLIENT)

    $(SERVER): server.o $(LIBFT)
    →   $(CC) $(CFLAGS) server.o $(LIBFT) -o $(SERVER)

    fclean: clean
    →   rm -f $(CLIENT) $(SERVER)

`so_long`, with MiniLibX and two systems:

    UNAME := $(shell uname)
    ifeq ($(UNAME),Darwin)
        MLX_FLAGS = -Lmlx -lmlx -framework OpenGL -framework AppKit
    else
        MLX_FLAGS = -Lmlx -lmlx -lXext -lX11 -lm -lz
    endif

A target that runs `norminette` before you hand in:

    norm:
    →   norminette $(SRCS) $(HEADERS)

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `make` twice rebuilds things | relink: fails | `-o $@` and `.PHONY` |
| `clean` that does not clean the libft | litter in the repository | `$(MAKE) -C libft clean` |
| `fclean` that does not delete the binary | it is just a `clean` | `rm -f $(NAME)` |
| `$(NAME): libft` with `libft` phony | relinks every time | depend on `libft/libft.a` |
| `$(CC) $(LIBFT) $(OBJS) -o $@` | undefined reference | libraries at the **end** |
| `SRCS = $(wildcard *.c)` | forbidden, and picks up the wrong files | list by hand |
| `-Werror` only on the link | the warnings never appear | on both |
| `make bonus` without rebuilding | links what was there, with no bonus | `fclean` first, or a marker |
| `g++ -std=c++11` in the modules | fails | `c++ -std=c++98` |

## see also

- **make for real** — order, parallelism and `.DELETE_ON_ERROR`
- **conditionals and inclusion** — `uname`, `-MMD -MP`, `$(MAKE) -C`
- **the make text functions** — how the lists are derived
- **static libraries** — `ar`, `ranlib` and the link order
- **the 42 Norm** — what `norminette` checks, and why it is in the Makefile
