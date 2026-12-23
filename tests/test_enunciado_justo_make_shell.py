"""No make or shell exercise fails a right answer over something left unsaid.

Each row was one that did. Either the statement now says the detail, in both
languages, or the case stopped asking for it. The right answers are not the
references: most were written by someone who saw only the statement. The wrong
ones are the usual mistakes, and have to keep failing.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import traducao  # noqa: E402
from ft42.core.cpack import load_c_pack  # noqa: E402
from ft42.core.makeex import MakeRunner  # noqa: E402
from ft42.core.makepack import load_make_pack  # noqa: E402
from ft42.core.pyex import load_py_pack  # noqa: E402
from ft42.core.shellex import ShellRunner  # noqa: E402
from ft42.core.shellpack import load_shell_pack  # noqa: E402

MAKE = {e.id[5:]: e for e in load_make_pack()}
SHELL = {e.id[6:]: e for e in load_shell_pack()}
TUDO = {e.id: e for e in (*MAKE.values(), *SHELL.values(), *load_c_pack(),
                          *load_py_pack())}

#: number: (right answer, [(what to change in it, for what), ...])
MAKEFILES = {
    '028': (r'''main.o: main.c util.h
	cc -Wall -Wextra -Werror -c $< -o $@
''', [
        ('$< -o', '$^ -o'),
        ('-o $@', '-o programa'),
    ]),
    '094': (r'''ifndef DESTINO
$(error define o DESTINO)
endif
instalar:
	@echo a instalar em $(DESTINO)
.PHONY: instalar
''', [
        ('$(error define o DESTINO)', ''),
        ('error define o', 'error falta o'),
    ]),
    '120': (r'''.DEFAULT_GOAL := help
all:
	@true
help:
	@echo "make all     constroi o programa"
	@echo "make clean   apaga os objectos"
	@echo "make DEBUG=1 compila com simbolos"
.PHONY: all help
''', [
        ('.DEFAULT_GOAL := help\n', ''),
        ('make clean   apaga', 'make clean apaga'),
    ]),
    '127': (r'''all: a.out b.out
%.out: %.txt
	echo $* > $@
mostrar: all
	@cat a.out b.out
clean:
	rm -f a.out b.out
.PHONY: all mostrar clean
''', [
        ('echo $*', 'echo $@'),
        ('cat a.out b.out', 'cat a.out'),
    ]),
    '128': (r'''obj/sub/ficheiro.txt:
	@echo $(@D)
	@echo $(@F)
	@mkdir -p $(@D)
	@touch $@
clean:
	@rm -rf obj
.PHONY: clean
''', [
        ('echo $(@F)', 'echo $@'),
        ('touch $@', 'touch $(@F)'),
    ]),
    '141': (r'''COISAS = um dois
all: $(COISAS)
define REGRA
$(1):
	@echo feito: $(1)
endef
$(foreach c,$(COISAS),$(eval $(call REGRA,$(c))))
.PHONY: all $(COISAS)
''', [
        ('$(eval $(call REGRA,$(c)))', '$(call REGRA,$(c))'),
        ('all: $(COISAS)', 'all: um'),
    ]),
    '144': (r'''.NOTPARALLEL:
all: um dois tres
um:
	echo um > um.txt
dois:
	echo dois > dois.txt
tres:
	echo tres > tres.txt
clean:
	rm -f um.txt dois.txt tres.txt
.PHONY: all um dois tres clean
''', [
        ('all: um dois tres', 'all: um dois'),
        ('dois.txt tres.txt', 'dois.txt'),
    ]),
    '147': (r'''NAME = programa
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = a.c b.c
OBJS = $(SRCS:.c=.o)

all: $(NAME)

$(NAME): $(OBJS)
	@echo "[ligar] $@"
	@$(CC) $(CFLAGS) $(OBJS) -o $@

%.o: %.c
	@echo "[compilar] $<"
	@$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS)

fclean: clean
	rm -f $(NAME)

re: fclean all

.PHONY: all clean fclean re
''', [
        ('$(OBJS) -o', 'a.o -o'),
        ('rm -f $(OBJS)', '@true'),
    ]),
    '156': (r'''NAME = push_swap
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = main.c
OBJS = $(SRCS:.c=.o)
LIBFT = libft/libft.a
all: $(NAME)

$(NAME): $(OBJS) $(LIBFT)
	$(CC) $(CFLAGS) $(OBJS) $(LIBFT) -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS)
	$(MAKE) -C libft clean

fclean: clean
	rm -f $(NAME)
	$(MAKE) -C libft fclean

re: fclean all

$(LIBFT):
	$(MAKE) -C libft

.PHONY: all clean fclean re
''', [
        ('$(OBJS) $(LIBFT) -o', '$(LIBFT) $(OBJS) -o'),
        ('\t$(MAKE) -C libft fclean', '\t@true'),
    ]),
    '160': (r'''NAME = programa
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = main.c
OBJS = $(SRCS:.c=.o)
LIBS = ft_printf/libftprintf.a libft/libft.a
all: $(NAME)

$(NAME): $(OBJS) $(LIBS)
	$(CC) $(CFLAGS) $(OBJS) $(LIBS) -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS)
	$(MAKE) -C libft clean
	$(MAKE) -C ft_printf clean

fclean: clean
	rm -f $(NAME)
	$(MAKE) -C libft fclean
	$(MAKE) -C ft_printf fclean

re: fclean all

ft_printf/libftprintf.a:
	$(MAKE) -C ft_printf
libft/libft.a:
	$(MAKE) -C libft

.PHONY: all clean fclean re
''', [
        ('$(OBJS) $(LIBS) -o', '$(LIBS) $(OBJS) -o'),
        ('\t$(MAKE) -C ft_printf fclean', '\t@true'),
    ]),
    '166': (r'''NAME = programa
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = main.c
OBJS = $(SRCS:.c=.o)
LIBFT = libft/libft.a
all: $(NAME)

$(NAME): $(OBJS) $(LIBFT)
	$(CC) $(CFLAGS) $(OBJS) $(LIBFT) -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS)
	$(MAKE) -C libft clean

fclean: clean
	rm -f $(NAME)
	$(MAKE) -C libft fclean

re: fclean all

$(LIBFT):
	$(MAKE) -C libft

.PHONY: all clean fclean re
''', [
        ('$(OBJS) $(LIBFT) -o', '$(LIBFT) $(OBJS) -o'),
        ('\t$(MAKE) -C libft fclean', '\t@true'),
    ]),
    '167': (r'''NAME = programa
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = main.c
OBJS = $(SRCS:.c=.o)
LIBFT = libft/libft.a
all: $(NAME)

$(NAME): $(OBJS) $(LIBFT)
	$(CC) $(CFLAGS) $(OBJS) $(LIBFT) -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS)
	$(MAKE) -C libft clean

fclean: clean
	rm -f $(NAME)
	$(MAKE) -C libft fclean

re: fclean all

$(LIBFT):
	$(MAKE) -C libft

.PHONY: all clean fclean re
''', [
        ('$(OBJS) $(LIBFT) -o', '$(LIBFT) $(OBJS) -o'),
        ('\t$(MAKE) -C libft fclean', '\t@true'),
    ]),
    '168': (r'''NAME = programa
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = main.c
OBJS = $(SRCS:.c=.o)

all: $(NAME)

$(NAME): $(OBJS)
	$(CC) $(CFLAGS) $(OBJS) -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS)

fclean: clean
	rm -f $(NAME)

re: fclean all

.PHONY: all clean fclean re
''', [
        ('.PHONY: all clean fclean re', '.PHONY: all'),
        ('.PHONY: all clean fclean re', ''),
    ]),
    '171': (r'''SRCS = $(filter-out teste_util.c,$(wildcard *.c))
OBJS = $(SRCS:.c=.o)
all: programa
programa: $(OBJS)
	@cc $^ -o $@
teste: teste_util.o util.o
	@cc $^ -o $@
test: teste
	@./teste
%.o: %.c
	@cc -Wall -Wextra -Werror -c $<
clean:
	@rm -f *.o
fclean: clean
	@rm -f programa teste
re: fclean all
.PHONY: all test clean fclean re
''', [
        ('@./teste', '@true'),
        ('$(filter-out teste_util.c,$(wildcard *.c))', '$(wildcard *.c)'),
    ]),
    '175': (r'''NAME = libft.a
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = ft_strlen.c ft_strdup.c
OBJS = $(SRCS:.c=.o)
BSRCS = ft_lstnew.c
BOBJS = $(BSRCS:.c=.o)
all: $(NAME)

$(NAME): $(OBJS)
	ar rcs $@ $^

%.o: %.c libft.h
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS) $(BOBJS)

fclean: clean
	rm -f $(NAME)

re: fclean all

bonus: $(OBJS) $(BOBJS)
	ar rcs $(NAME) $^

norm:
	@! awk 'length > 80 {print FILENAME}' $(SRCS) $(BSRCS) libft.h | grep .

.PHONY: all bonus norm clean fclean re
''', [
        ('bonus: $(OBJS) $(BOBJS)', 'bonus: $(BOBJS)'),
        ('rm -f $(OBJS) $(BOBJS)', 'rm -f $(OBJS)'),
    ]),
    '177': (r'''NAME = cub3D
CC = cc
CFLAGS = -Wall -Wextra -Werror -Iinc -Imlx
SRCS = src/main.c
OBJS = $(SRCS:src/%.c=obj/%.o)

all: $(NAME)

$(NAME): $(OBJS)
	$(CC) $(CFLAGS) $(OBJS) -o $@ -Lmlx -lmlx -lm

obj/%.o: src/%.c inc/cub3d.h
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -rf obj

fclean: clean
	rm -f $(NAME)

re: fclean all

.PHONY: all clean fclean re
''', [
        ('-Lmlx -lmlx -lm', '-lm'),
        ('rm -rf obj', '@true'),
    ]),
    '178': (r'''NAME = programa
CC = c++
CFLAGS = -Wall -Wextra -Werror -Iinc -MMD -MP -std=c++98
SRCS = src/main.cpp src/Dog.cpp
OBJS = $(SRCS:src/%.cpp=obj/%.o)

all: $(NAME)

$(NAME): $(OBJS)
	$(CC) $(CFLAGS) $(OBJS) -o $@ 

obj/%.o: src/%.cpp
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -rf obj

fclean: clean
	rm -f $(NAME)

re: fclean all
-include $(OBJS:.o=.d)
.PHONY: all clean fclean re
''', [
        ('-include', '#-include'),
        (' -MMD -MP', ''),
    ]),
    '180': (r'''NAME = programa
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = main.c
OBJS = $(SRCS:.c=.o)
PREFIX ?= destino
all: $(NAME)

$(NAME): $(OBJS)
	@$(CC) $(CFLAGS) $(OBJS) -o $@

%.o: %.c
	@$(CC) $(CFLAGS) -c $< -o $@

clean:
	@rm -f $(OBJS)

fclean: clean
	@rm -f $(NAME)

re: fclean all

install: $(NAME)
	@mkdir -p $(PREFIX)/bin
	@cp $(NAME) $(PREFIX)/bin

.PHONY: all clean fclean re install
''', [
        ('cp $(NAME) $(PREFIX)/bin', 'cp $(NAME) $(PREFIX)'),
        ('mkdir -p $(PREFIX)/bin', 'true'),
    ]),
    '181': (r'''NAME = programa
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = main.c util.c
OBJS = $(SRCS:.c=.o)

all: $(NAME)

$(NAME): $(OBJS)
	@$(CC) $(CFLAGS) $(OBJS) -o $@

%.o: %.c libft.h
	@$(CC) $(CFLAGS) -c $< -o $@

clean:
	@rm -f $(OBJS)

fclean: clean
	@rm -f $(NAME) fontes.tar

re: fclean all

dist:
	@tar -cf fontes.tar $(SRCS) libft.h
	@tar -tf fontes.tar

.PHONY: all clean fclean re dist
''', [
        ('$(SRCS) libft.h\n', '$(SRCS)\n'),
        ('tar $(SRCS) libft.h\n', 'tar *\n'),
    ]),
    '190': (r'''NAME = programa
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = main.c
OBJS = $(SRCS:.c=.o)
LIBFT = libft/libft.a
all: $(NAME)

$(NAME): $(OBJS) $(LIBFT)
	$(CC) $(CFLAGS) $(OBJS) $(LIBFT) -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS)
	$(MAKE) -C libft clean

fclean: clean
	rm -f $(NAME)
	$(MAKE) -C libft fclean

re: fclean all

$(LIBFT):
	$(MAKE) -C libft bonus

.PHONY: all clean fclean re
''', [
        ('$(OBJS) $(LIBFT) -o', '$(LIBFT) $(OBJS) -o'),
        ('libft bonus', 'libft'),
    ]),
    '191': (r'''NAME ?= a
SRC ?= $(NAME).c
all: $(NAME)
$(NAME): $(SRC:.c=.o)
	cc $^ -o $@
%.o: %.c
	cc -Wall -Wextra -Werror -c $<
clean:
	rm -f $(SRC:.c=.o)
fclean: clean
	rm -f $(NAME)
re: fclean all
.PHONY: all clean fclean re
''', [
        ('rm -f $(SRC:.c=.o)', '@true'),
        ('?= $(NAME).c', '?= a.c'),
    ]),
    '192': (r'''SRCS = main.c util.c
verificar:
	@n=0; \
	if [ -f main.c ] && [ -f util.c ]; then echo "ok: fontes"; else echo "falta: fontes"; n=$$((n+1)); fi; \
	if [ -f libft.h ]; then echo "ok: header"; else echo "falta: header"; n=$$((n+1)); fi; \
	if ls *.o > /dev/null 2>&1; then echo "falta: sem .o"; n=$$((n+1)); else echo "ok: sem .o"; fi; \
	echo "problemas: $$n"; [ $$n -eq 0 ]
.PHONY: verificar
''', [
        ('problemas: $$n', 'problemas: nenhum'),
        ('ok: header', 'header ok'),
    ]),
    '196': (r'''test: teste
	./teste
teste: teste.o util.o
	cc $^ -o $@
%.o: %.c
	cc -Wall -Wextra -Werror -c $<
clean:
	rm -f teste.o util.o
fclean: clean
	rm -f teste
.PHONY: test clean fclean
''', [
        ('teste: teste.o util.o', 'teste: teste.o'),
        ('rm -f teste\n', '@true\n'),
    ]),
    '197': (r'''test: teste
	./teste
teste: teste.o util.o
	cc $^ -o $@
%.o: %.c
	cc -Wall -Wextra -Werror -c $<
clean:
	rm -f teste.o util.o
fclean: clean
	rm -f teste
.PHONY: test clean fclean
''', [
        ('\t./teste', '\t-./teste'),
        ('\t./teste', '\t@true'),
    ]),
    '202': (r'''OBJ_DIR = obj
prepara:
	@mkdir -p $(OBJ_DIR) && touch $(OBJ_DIR)/a.o
clean:
	@test -n "$(OBJ_DIR)" || { echo "sem pasta"; exit 1; }
	rm -rf $(OBJ_DIR)
.PHONY: prepara clean
''', [
        ('\t@test', '\t@: test'),
        ('rm -rf $(OBJ_DIR)', 'rm -f $(OBJ_DIR)/a.o'),
    ]),
    '206': (r'''PREFIX ?= /usr/local
ola: ola.c
	cc -Wall -Wextra -Werror $< -o $@
install: ola
	mkdir -p $(DESTDIR)$(PREFIX)/bin
	cp ola $(DESTDIR)$(PREFIX)/bin/ola
	chmod 755 $(DESTDIR)$(PREFIX)/bin/ola
.PHONY: install
''', [
        ('chmod 755', 'chmod 644'),
        ('cp ola $(DESTDIR)$(PREFIX)/bin/ola', 'cp ola $(DESTDIR)$(PREFIX)/ola'),
    ]),
    '210': (r'''prog: main.o
	cc main.o -o prog
main.o: main.c versao.h
	cc -Wall -Wextra -Werror -c main.c
versao.h: VERSAO
	echo "#define VERSAO $$(cat VERSAO)" > versao.h
''', [
        ('main.o: main.c versao.h', 'main.o: main.c'),
        ('versao.h: VERSAO', 'versao.h:'),
    ]),
}

#: number: (right answer, wrong answers)
COMANDOS = {
    '030': ('grep -R TODO src', [
        'grep -rn TODO src',
        'grep -rl TODO src',
    ]),
    '032': ('find . -type d -print | sort', [
        'find . -mindepth 1 -type d | sort',
        'find . | sort',
    ]),
    '033': (r'''printf '%s\n' *.txt''', [
        'echo *.txt',
        'ls *.*',
    ]),
    '042': ("awk '/ERRO/ {print $1}' registo.txt | sort | uniq -c | sort -k1,1nr | head -n 2", [
        "cut -d' ' -f1 registo.txt | sort | uniq -c | sort -rn | head -2",
        "grep ERRO registo.txt | cut -d' ' -f1 | sort | uniq -c | head -2",
    ]),
    '080': ('sort acessos.txt | uniq -c | sort -k1,1nr | head -3', [
        'uniq -c acessos.txt | sort -rn | head -3',
        'sort acessos.txt | uniq -c | head -3',
    ]),
    '112': ('find . -type d -print', [
        'find . -mindepth 1 -type d',
        'find . -type f',
    ]),
    '113': ("find . -maxdepth 1 -type f -name '*.txt'", [
        "find . -name '*.txt'",
        'find . -maxdepth 1',
    ]),
    '116': ("find . -type f -name '*.txt' -exec wc -l '{}' ';'", [
        "find . -name '*.txt' -exec wc -l {} +",
        r'''find . -name '*.txt' -exec wc -c {} \;''',
    ]),
    '117': ("find . -type f -name '*.txt' -exec wc -l '{}' +", [
        r'''find . -name '*.txt' -exec wc -l {} \;''',
        "find . -name '*.txt' -exec wc -c {} +",
    ]),
    '118': ("find . -type f -name '*.txt' -print0 | xargs -0 wc -l | sort", [
        "find . -name '*.txt' | xargs wc -l | sort",
        "find . -name '*.txt' -print0 | xargs -0 wc -c | sort",
    ]),
    '125': ('tar cf copia.tar projeto; tar tf copia.tar', [
        'tar -cf copia.tar projeto && tar -tvf copia.tar',
        'tar -cf copia.tar projeto/a.txt && tar -tf copia.tar',
    ]),
    '128': ('diff --unified antes.txt depois.txt', [
        'diff antes.txt depois.txt',
        'diff -u depois.txt antes.txt',
    ]),
    '142': ('nome=ana; echo "ola $nome"; echo \'ola $nome\'', [
        'nome=ana; echo "ola $nome"; echo "ola $nome"',
        'nome=ana; echo \'ola $nome\'; echo "ola $nome"',
    ]),
    '147': ('a=ola; b=ola; if [ "$a" = "$b" ]; then echo iguais; else echo diferentes; fi', [
        'a=ola; b=ola; if [ "$a" != "$b" ]; then echo iguais; else echo diferentes; fi',
        'if [ "$a"="$b" ]; then echo igual; fi',
    ]),
    '148': ('n=7; [ "$n" -gt 5 ] && echo grande || echo pequeno', [
        'n=7; if [ "$n" -lt 5 ]; then echo grande; else echo pequeno; fi',
        'if [ "$n" -gt 5 ]; then echo grande; else echo pequeno; fi',
    ]),
    '150': ('n=0; if [ "$n" -gt 0 ]; then echo positivo; elif [ "$n" -lt 0 ]; then echo negativo; else echo zero; fi', [
        'n=0; if [ "$n" -ge 0 ]; then echo positivo; else echo negativo; fi',
        'n=0; if [ "$n" -gt 0 ]; then echo positivo; elif [ "$n" -le 0 ]; then echo negativo; else echo zero; fi',
    ]),
    '160': ('x=fora; f() { local x=dentro; echo $x; }; f; echo $x', [
        'x=fora; f() { x=dentro; echo $x; }; f; echo $x',
        'x=fora; f() { local x=dentro; echo $x; }; echo $x',
    ]),
    '168': ('f=src/main.c; echo "${f##*/}"; echo "${f%/*}"; echo "${f%.c}.o"; echo "${#f}"', [
        'f=src/main.c; echo "${f#*.}"; echo "${f%/*}"; echo "${f%.c}.o"; echo "${#f}"',
        'f=src/main.c; echo "${f##*/}"; echo "${f%/*}"; echo "$f.o"; echo "${#f}"',
    ]),
    '169': ('s=a-b-c; echo "${s/-/_}"; echo "${s//-/_}"', [
        's=a-b-c; echo "${s/-/_}"; echo "${s/-/_}"',
        's=a-b-c; echo "${s//-/_}"; echo "${s/-/_}"',
    ]),
    '170': ('a=7; b=2; echo $((a+b)); echo $((a/b)); echo $((a%b))', [
        'a=7; b=2; echo a+b; echo a/b; echo a%b',
        'a=7; b=2; echo $((a+b)); echo $((a%b)); echo $((a/b))',
    ]),
    '172': ('x=fora; ( x=dentro ); echo $x; { x=dentro; }; echo $x', [
        'x=fora; { x=dentro; }; echo $x; ( x=dentro ); echo $x',
        'x=fora; ( x=dentro ); echo $x; ( x=dentro ); echo $x',
    ]),
    '178': ('ls /nao-existe 2>/dev/null | wc -l >/dev/null; echo $?; set -o pipefail; ls /nao-existe 2>/dev/null | wc -l >/dev/null; echo $?', [
        'ls /nao-existe 2>/dev/null | wc -l; echo $?; set -o pipefail; ls /nao-existe 2>/dev/null | wc -l; echo $?',
        'ls /nao-existe 2>/dev/null | wc -l >/dev/null; echo $?; ls /nao-existe 2>/dev/null | wc -l >/dev/null; echo $?',
    ]),
    '180': (r'''linha='a b c'; for x in $linha; do echo $x; done; IFS=$'\n'; for x in $linha; do echo "$x"; done''', [
        "linha='a b c'; for x in $linha; do echo $x; done; for x in $linha; do echo $x; done",
        r'''linha='a b c'; for x in "$linha"; do echo "$x"; done; IFS=$'\n'; for x in $linha; do echo "$x"; done''',
    ]),
    '188': (r'''cat > registar.sh <<'E'
#!/bin/bash
exec > registo.txt 2>&1
echo "normal"
echo "erro" >&2
E
bash registar.sh
cat registo.txt''', [
        r'''cat > registar.sh <<'E'
#!/bin/bash
exec > registo.txt
echo "normal"
echo "erro" >&2
E
bash registar.sh
cat registo.txt''',
        r'''cat > registar.sh <<'E'
#!/bin/bash
exec > registo.txt 2>&1
echo "normal"
echo "erro" >&2
E
bash registar.sh
''',
    ]),
    '191': (r''': > a &
: > b &
: > c &
wait
ls | wc -l''', [
        r'''touch a &
touch b &
wait
ls | wc -l''',
        r'''touch a b &
wait
ls''',
    ]),
    '193': ("find . -name '*.txt' -print0 | xargs -0 -n 1 -P 4 wc -l | sort", [
        'ls *.txt | xargs -n1 -P4 wc -l | sort',
        "find . -name '*.txt' -print0 | xargs -0 -P4 wc -l | sort",
    ]),
    '196': (r'''cat > analisar.sh <<'E'
awk '{print $2}' registo.txt | sort | uniq -c | sort -k1,1nr | awk '{print $1, $2}'
E
bash analisar.sh
''', [
        r'''cat > analisar.sh <<'E'
awk '{print $2}' registo.txt | sort | uniq -c | sort -k1,1nr
E
bash analisar.sh
''',
        r'''cat > analisar.sh <<'E'
awk '{print $2}' registo.txt | sort | uniq -c | awk '{print $1, $2}'
E
bash analisar.sh
''',
    ]),
    '200': (r'''cat > doctor.sh <<'E'
#!/bin/bash
n=0
for f in Makefile author; do
  if [ -e "$f" ]; then echo "ok: $f"; else echo "falta: $f"; n=$((n+1)); fi
done
if ls *.o > /dev/null 2>&1; then echo "falta: .o"; n=$((n+1)); else echo "ok: .o"; fi
echo "problemas: $n"
[ $n -eq 0 ]
E
bash doctor.sh
echo $?
''', [
        r'''cat > doctor.sh <<'E'
#!/bin/bash
n=0
for f in Makefile author; do
  if [ -e "$f" ]; then echo "ok: $f"; else echo "falta: $f"; fi
done
if ls *.o > /dev/null 2>&1; then echo "falta: .o"; n=$((n+1)); else echo "ok: .o"; fi
echo "problemas: $n"
[ $n -eq 0 ]
E
bash doctor.sh
echo $?
''',
        r'''cat > doctor.sh <<'E'
#!/bin/bash
n=0
for f in Makefile author; do
  if [ -e "$f" ]; then echo "ok: $f"; else echo "falta: $f"; n=$((n+1)); fi
done
if ls *.o > /dev/null 2>&1; then echo "falta: .o"; n=$((n+1)); else echo "ok: .o"; fi
echo "problemas: $n"
true
E
bash doctor.sh
echo $?
''',
    ]),
}

#: The commands make shows are not what these ask for.
COMANDOS_NO_ECRA = ("124", "127", "135", "138", "139", "166", "169", "171",
                    "180", "181", "206", "210")

#: What a statement has to say, because the case depends on it.
DITO = {
    "make/094": ("logo ao ler o Makefile", "while still reading the Makefile"),
    "make/144": ("chamam-se `um.txt`", "are called `um.txt`"),
    "make/160": ("`ft_printf/libftprintf.a`",) * 2,
    "make/177": ("chama-se `cub3D`", "is called `cub3D`"),
    "make/181": ("o Makefile não entra", "the Makefile stays out"),
    "make/191": ("primeiro para um `.o`", "first compiled to a `.o`"),
    "make/192": ("`sem .o`, por esta ordem", "`sem .o`, in this order"),
    "make/210": ("compila-se para `main.o`", "is compiled to `main.o`"),
    "make/211": ("logo ao ler o Makefile", "while still reading the Makefile"),
    "shell/030": ("sem o número dela", "without its number"),
    "shell/032": ("(`.`) também conta", "(`.`) counts too"),
    "shell/033": ("um nome por linha", "on its own line"),
    "shell/112": ("(`.`) também conta", "(`.`) counts too"),
    "shell/113": ("saem como `./a.txt`", "come out as `./a.txt`"),
    "shell/116": ("a saída não se ordena", "the output is not sorted"),
    "shell/117": ("a saída não se ordena", "the output is not sorted"),
    "shell/118": ("Uma só chamada do `wc`", "A single `wc` call"),
    "shell/125": ("sem datas nem permissões", "without dates or permissions"),
    "shell/128": ("é o do `diff`", "the one `diff` gives"),
    "shell/142": ("começa por `nome=ana`", "starts with `nome=ana`"),
    "shell/147": ("começa por `a=ola`", "starts with `a=ola`"),
    "shell/148": ("começa por `n=7`", "starts with `n=7`"),
    "shell/150": ("começa por `n=0`", "starts with `n=0`"),
    "shell/160": ("começa por `x=fora`", "starts with `x=fora`"),
    "shell/168": ("começa por `f=", "starts with `f="),
    "shell/169": ("começa por `s=", "starts with `s="),
    "shell/170": ("começa por `a=7`", "starts with `a=7`"),
    "shell/172": ("começa por `x=fora`", "starts with `x=fora`"),
    "shell/178": ("só os dois códigos", "only the two codes"),
    "shell/180": ("começa por `linha=", "starts with `linha="),
    "shell/188": ("a de erro é `erro`", "the error one is `erro`"),
    "shell/191": ("ficam vazios", "are left empty"),
    "shell/193": ("saem como `./a.txt`", "come out as `./a.txt`"),
    "shell/200": ("`author` e `.o`, por esta", "`author` and `.o`, in this"),
    "exame/012-is_prime": ("ou ate metade", "up to half of it"),
    "exame/018-parse_par": ("Se uma alocacao falhar", "If an allocation fails"),
    "python/010": ("escreve-se sem `.0`", "written without `.0`"),
}


def _enunciados(exercicio):
    return [" ".join(traducao.localiza(exercicio, lingua).statement.split())
            for lingua in ("pt", "en")]


def _titulos(report):
    return [(f.title, f.why, f.evidence) for f in report.findings]


@pytest.mark.parametrize("numero", MAKEFILES)
def test_makefile(numero):
    certa, erros = MAKEFILES[numero]
    report = MakeRunner(MAKE[numero]).check(certa)
    assert report.resolvido and report.total_cases, _titulos(report)
    for antes, depois in erros:
        assert antes in certa
        errada = certa.replace(antes, depois, 1)
        assert not MakeRunner(MAKE[numero]).check(errada).resolvido, depois


@pytest.mark.parametrize("numero", COMANDOS)
def test_comando(numero):
    certa, erradas = COMANDOS[numero]
    report = ShellRunner(SHELL[numero]).check(certa)
    assert report.resolvido and report.total_cases, _titulos(report)
    for errada in erradas:
        assert not ShellRunner(SHELL[numero]).check(errada).resolvido, errada


@pytest.mark.parametrize("numero", COMANDOS_NO_ECRA)
def test_esconder_os_comandos_nao_chumba(numero):
    calado = re.sub(r"(?m)^\t(?!@)", "\t@", MAKE[numero].solution)
    assert calado != MAKE[numero].solution
    report = MakeRunner(MAKE[numero]).check(calado)
    assert report.resolvido and report.total_cases, _titulos(report)


#: Three ways to refuse an empty OBJ_DIR, and what goes before `clean:`.
GUARDAS = {
    "error": ("", "\t$(if $(OBJ_DIR),,$(error sem pasta))\n"),
    "ifeq": ("ifeq ($(strip $(OBJ_DIR)),)\n$(error sem pasta)\nendif\n", ""),
    "shell": ("", '\t@test -n "$(OBJ_DIR)" || exit 1\n'),
}

#: With no guard, some of these stopped only because `rm` itself complained.
APAGA = ("rm -rf -- $(OBJ_DIR)", "rm -r $(OBJ_DIR)", "rm -rf ./$(OBJ_DIR)",
         "rm -rf $(OBJ_DIR)/")


def _clean(numero, antes, guarda, apaga):
    ref = MAKE[numero].solution
    actual = re.search(r"(?m)^clean:\n\t\$\(if .*\n\trm -rf -- .*\n", ref)[0]
    return ref.replace(actual, f"{antes}clean:\n{guarda}\t{apaga}\n")


@pytest.mark.parametrize("guarda", GUARDAS)
@pytest.mark.parametrize("numero", ("202", "212"))
def test_qualquer_guarda_serve(numero, guarda):
    certa = _clean(numero, *GUARDAS[guarda], "rm -rf $(OBJ_DIR)")
    report = MakeRunner(MAKE[numero]).check(certa)
    assert report.resolvido and report.total_cases, _titulos(report)


@pytest.mark.parametrize("apaga", APAGA)
@pytest.mark.parametrize("numero", ("202", "212"))
def test_o_rm_nao_e_uma_guarda(numero, apaga):
    report = MakeRunner(MAKE[numero]).check(_clean(numero, "", "", apaga))
    assert not report.resolvido
    assert any("devia ter recusado" in f.title or "should have refused"
               in f.title for f in report.findings), _titulos(report)


def test_o_212_inclui_as_dependencias():
    ref = MAKE["212"].solution
    errada = ref.replace("-include", "#-include")
    assert not MakeRunner(MAKE["212"]).check(errada).resolvido


@pytest.mark.parametrize("ident", DITO)
def test_o_enunciado_diz(ident):
    for frase, texto in zip(DITO[ident], _enunciados(TUDO[ident]), strict=True):
        assert frase in texto


def test_o_nome_do_que_se_constroi_esta_no_enunciado():
    #: No step of these builds the program: any name passes.
    livres = {"028", "040", "169", "172", "184", "192"}
    faltam = []
    for numero, e in MAKE.items():
        nome = re.search(r"(?m)^NAME\s*\??:?=\s*(\S+)$", e.solution)
        if nome and numero not in livres and any(
                f"`{nome[1]}`" not in t and f"= {nome[1]}" not in t
                for t in _enunciados(e)):
            faltam.append((numero, nome[1]))
    assert not faltam


def test_os_alvos_dos_passos_estao_no_enunciado():
    faltam = []
    for numero, e in MAKE.items():
        pedidos = {alvo for c in e.cases for passo in c.steps
                   for args in re.findall(r"\bmake((?: +[^\s;&|>]+)*)", passo)
                   for alvo in args.split()
                   if re.fullmatch(r"[a-z][\w.-]*", alvo)}
        for texto in _enunciados(e):
            if re.search("cinco regras|regras obrigat|five( mandatory)? rules"
                         "|mandatory rules", texto):
                continue
            faltam += [(numero, alvo) for alvo in sorted(pedidos)
                       if not re.search(rf"(?<![\w-]){re.escape(alvo)}(?![\w-])",
                                        texto)]
    assert not faltam
