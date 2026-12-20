# O Makefile de um projeto da 42

## o que é

As regras que a moulinette verifica, e a forma que o Makefile de cada arquétipo
de projeto tem: biblioteca, programa, dois binários, com bónus, com `-D`, com
duas bibliotecas, em C++.

## como se escreve

O esqueleto que serve 90% dos projetos:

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

E as variações por arquétipo:

    biblioteca      ar rcs $(NAME) $(OBJS)        NAME = libft.a
    com bónus       bonus: $(OBJS) $(BONUS_OBJS)
    com -D          CFLAGS += -D BUFFER_SIZE=42
    com libft       $(NAME): $(OBJS) $(LIBFT)  +  $(MAKE) -C libft
    dois binários   all: $(CLIENT) $(SERVER)
    pthreads        LDFLAGS += -lpthread
    MLX no Linux    -Lmlx -lmlx -lXext -lX11 -lm -lz
    C++             CXX = c++   CXXFLAGS = -Wall -Wextra -Werror -std=c++98

## como funciona

**As cinco regras obrigatórias são `all`, `clean`, `fclean`, `re` e `$(NAME)`.**
Falta uma, o projeto é `0`. E têm de fazer exactamente o que o nome diz: o
`clean` apaga os objectos, o `fclean` apaga os objectos **e** o binário, o `re`
é `fclean` seguido de `all`.

**Não pode haver relink.** Correr `make` duas vezes seguidas não pode refazer
nada na segunda. As causas são sempre as mesmas: um alvo que não corresponde ao
ficheiro produzido, o `all` sem `.PHONY`, uma dependência que muda de data
sozinha (uma pasta, um alvo falso).

**As flags `-Wall -Wextra -Werror` são obrigatórias.** E têm de estar na
compilação dos objectos, não só na ligação — é lá que os avisos aparecem.

**O `wildcard` costuma ser proibido.** A lista de fontes escreve-se à mão, e a
razão é concreta: a moulinette avalia o que o **git** segue, e um `wildcard`
pode apanhar ficheiros que não estão no repositório, ou deixar de apanhar os que
estão.

**Nada de `.o` no repositório.** O `.gitignore` tem de os excluir, e o `fclean`
tem de os apagar — incluindo os das subpastas e os da biblioteca.

**Uma biblioteca própria liga-se como ficheiro, não como alvo falso.** O
`$(NAME)` depende de `libft/libft.a`, e esse tem uma regra que chama
`$(MAKE) -C libft`. Com um `.PHONY` como dependência, o programa religa sempre.

**As bibliotecas vão no fim da linha de ligação.** O linker lê da esquerda para
a direita: uma biblioteca antes dos objectos que a usam é descartada, e o erro é
«undefined reference» a uma função que está mesmo lá.

**O bónus compila mais ficheiros, e obriga a reconstruir.** A forma que não
mente:

    bonus: fclean $(BONUS_OBJS) $(OBJS)
    →   ...

ou um ficheiro-marca que distinga as duas construções. Um `make bonus` depois de
um `make` que só ligue o que já existia não inclui o bónus.

**Em C++ é `c++` e `-std=c++98`.** O compilador é o `c++` (não o `g++`), e o
`-std=c++98` é obrigatório nos módulos — e é por isso que `auto` e `nullptr` não
compilam.

## exemplos

A libft, com bónus:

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

O `get_next_line`, com o `BUFFER_SIZE` que vem de fora:

    BUFFER_SIZE ?= 42
    CFLAGS = -Wall -Wextra -Werror -D BUFFER_SIZE=$(BUFFER_SIZE)

E compila-se com `make BUFFER_SIZE=1` para o avaliar nos extremos.

O `minitalk`, com dois binários:

    CLIENT = client
    SERVER = server

    all: $(CLIENT) $(SERVER)

    $(CLIENT): client.o $(LIBFT)
    →   $(CC) $(CFLAGS) client.o $(LIBFT) -o $(CLIENT)

    $(SERVER): server.o $(LIBFT)
    →   $(CC) $(CFLAGS) server.o $(LIBFT) -o $(SERVER)

    fclean: clean
    →   rm -f $(CLIENT) $(SERVER)

O `so_long`, com a MiniLibX e dois sistemas:

    UNAME := $(shell uname)
    ifeq ($(UNAME),Darwin)
        MLX_FLAGS = -Lmlx -lmlx -framework OpenGL -framework AppKit
    else
        MLX_FLAGS = -Lmlx -lmlx -lXext -lX11 -lm -lz
    endif

Um alvo que corre o `norminette` antes de entregar:

    norm:
    →   norminette $(SRCS) $(HEADERS)

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `make` duas vezes refaz coisas | relink: reprova | `-o $@` e `.PHONY` |
| `clean` que não apaga os da libft | lixo no repositório | `$(MAKE) -C libft clean` |
| `fclean` que não apaga o binário | é só um `clean` | `rm -f $(NAME)` |
| `$(NAME): libft` com `libft` falso | religa sempre | depender de `libft/libft.a` |
| `$(CC) $(LIBFT) $(OBJS) -o $@` | undefined reference | bibliotecas no **fim** |
| `SRCS = $(wildcard *.c)` | proibido, e apanha o que não devia | lista à mão |
| `-Werror` só na ligação | os avisos não aparecem | nas duas |
| `make bonus` sem reconstruir | liga o que já havia, sem o bónus | `fclean` antes, ou marca |
| `g++ -std=c++11` nos módulos | reprova | `c++ -std=c++98` |

## ver também

- **o make a sério** — ordem, paralelismo e `.DELETE_ON_ERROR`
- **condicionais e inclusão** — `uname`, `-MMD -MP`, `$(MAKE) -C`
- **funções de texto do make** — como as listas se derivam
- **bibliotecas estáticas** — o `ar`, o `ranlib` e a ordem na ligação
- **a Norma 42** — o que o `norminette` verifica, e porque está no Makefile
