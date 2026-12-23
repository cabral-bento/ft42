"""Wrong answers that used to pass in the make and shell exercises.

Each wrong answer is the reference with one usual mistake in it, or a line that
only pretends. The right ones are written another way, and have to pass: a case
that catches a mistake by refusing a right answer is worse than none.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.makeex import MakeRunner  # noqa: E402
from ft42.core.makepack import load_make_pack  # noqa: E402
from ft42.core.shellex import ShellRunner  # noqa: E402
from ft42.core.shellpack import load_shell_pack  # noqa: E402

TUDO = {e.id: e for e in (*load_make_pack(), *load_shell_pack())}

PHONY = ("\n.PHONY:", "\n#")
WALL = ("-Wall ", "")
WEXTRA = ("-Wextra ", "")
WERROR = ("-Werror", "")
G3 = (" -g3", "")
CPP98 = (" -std=c++98", "")
RELINK = ("$(NAME): ", "FORCE:\n$(NAME): FORCE ")

#: exercise: the mistakes, each one a list of (what to change, for what).
#: `None` for what to change: the whole answer is the second one.
ERRADAS = {
    "make/001": [[("echo ola", "echo adeus")], [("echo ola", "true")]],
    "make/002": [[("echo a", "echo b")], [("echo b", "echo a")]],
    "make/003": [[WALL], [WEXTRA], [WERROR]],
    "make/006": [[("echo 1 >", "echo 1>")], [("echo pronto", "echo")]],
    "make/009": [[WALL], [WEXTRA], [WERROR], [("$(CC) $(CFLAGS)", "$(CC)")]],
    "make/022": [[PHONY]],
    "make/024": [[("$(NAME) a.o b.o\n\na", "$(NAME) a.o\n\na")]],
    "make/032": [[WALL], [WEXTRA], [WERROR]],
    "make/036": [[("CC ?= cc", "CC = cc")], [("$(CC)", "cc")]],
    "make/043": [[PHONY], [("$(NAME) $(OBJS)", "$(NAME) $<")]],
    "make/044": [[PHONY], [("PHONY: all bonus", "PHONY: all")],
                 [("bonus clean fclean re", "bonus")],
                 [("$(NAME) $(OBJS) $(BONUS_OBJS)", "$(NAME) $(OBJS)")]],
    "make/050": [[PHONY]],
    "make/063": [[("$(OBJS)", "obj/main.o obj/util.o")]],
    "make/068": [[("$(A)", "valor"), ("$(B)", "")]],
    "make/074": [[("$@ $(OBJS)", "$@ $<")]],
    "make/083": [[("@x=ola; echo $$x", "@echo $(x)"),
                  ("mostrar:\n", "x = ola\nmostrar:\n")]],
    "make/091": [[("$(MODO)", "rapido")], [("= normal", "= lento")]],
    "make/098": [[PHONY], [("CFLAGS += -g3", "CFLAGS +=")],
                 [("ifdef DEBUG", "ifndef DEBUG")]],
    "make/119": [[("$(info sistema: $(UNAME))", "")],
                 [("$(info sistema: $(UNAME))", "$(info sistema: Plan9)")]],
    "make/147": [[("[compilar]", "[c]")], [('@echo "[ligar] $@"', "@true")],
                 [("$<\"", "$@\"")]],
    "make/169": [[WEXTRA]],
    "make/172": [[(None, "norm:\n\t@exit 1\n")],
                 [("echo \"$$f: linha", "echo \"linha")]],
    "make/173": [[(" -fsanitize=address", "")]],
    "make/184": [[("$(CC) $(CFLAGS) $(OBJS) -o $@", "touch $@")],
                 [("ifeq ($(wildcard author),)\n", ""), ("endif\n", "")]],
    "make/192": [[(None, "verificar:\n\t@echo ok: fontes; echo ok: header; "
                         "echo 'ok: sem .o'; echo problemas: 0\n")],
                 [('\t[ "$$problemas" -eq 0 ]', "\ttrue")]],
    "make/200": [[PHONY], [("exit $$erro", "exit 0")], [WALL], [WEXTRA],
                 [WERROR], [("$(SRCS) $(HEADERS); do", "$(SRCS); do")]],
    **{f"make/{n}": [[PHONY]] for n in (
        "025", "041", "046", "051", "071", "090", "110", "150", "151", "153",
        "175", "212")},
    "make/118": [[PHONY], [("+= -g3", "+=")]],
    "make/037": [[WALL], [WEXTRA], [WERROR]],
    "make/048": [[WALL], [WEXTRA], [WERROR], [("override ", "")]],
    "make/049": [[(" -g\n", "\n")], [("ifdef DEBUG", "ifndef DEBUG")]],
    "make/099": [[G3], [("debug: CFLAGS", "CFLAGS")]],
    "make/161": [[WALL], [WEXTRA], [WERROR], [CPP98]],
    "make/162": [[CPP98]],
    "make/178": [[CPP98]],
    "make/185": [[G3], [(" -fsanitize=address", "")]],
    "make/186": [[WALL], [WEXTRA], [WERROR], [("override ", "")]],
    "make/189": [[CPP98]],
    "shell/113": [[(None, "find . -maxdepth 1 -type f")]],
    "shell/123": [[("ln -s", "cp")], [("ln -s", "ln")]],
}

#: A second `make` that links again. These already failed, and have to go on.
RELIGA = ("022", "030", "032", "043", "050", "074", "119", "131", "160", "200")

W = "-Wall -Wextra -Werror"


def limpa(objetos: str, alvo: str) -> str:
    """`clean` and `fclean` that do not depend on each other, `re` by make."""
    return (f"clean:\n\trm -f {objetos}\nfclean:\n\trm -f {objetos} {alvo}\n"
            "re:\n\t$(MAKE) fclean\n\t$(MAKE) all\n"
            ".PHONY: re fclean clean all\n")


def com_obj(compilador: str, alvo: str, fim: str, flags: str) -> str:
    """Objects in `obj/`, with what the compiler writes about the headers."""
    return (f"all: {alvo}\n{alvo}: $O\n\t{compilador} $^ -o $@\n"
            f"obj/%.o: src/%.{fim} | obj\n"
            f"\t{compilador} {flags} -MMD -MP -Iinc -c $< -o $@\n"
            "obj:\n\tmkdir $@\n-include $(O:.o=.d)\n.DELETE_ON_ERROR:\n"
            + limpa("$O $(O:.o=.d)", alvo))


#: Right answers that are not the reference.
CERTAS = {
    "make/025": ["all: libteste.a\nlibteste.a: a.o b.o\n\tar rcs $@ $^\n"
                 "a.o: a.c\n\tcc -c a.c\nb.o: b.c\n\tcc -c b.c\n"
                 + limpa("a.o b.o", "libteste.a")],
    "make/037": [f"CFLAGS = {W}\nCFLAGS += -I includes\n"
                 "programa: main.o\n\tcc -o $@ $^\n"
                 "main.o: main.c includes/projeto.h\n\tcc $(CFLAGS) -c main.c\n"],
    "make/041": ["all: programa\nprograma: main.o a.o b.o\n\tcc $^ -o $@\n"
                 "%.o: %.c\n\tcc -c $<\n" + limpa("main.o a.o b.o", "programa")],
    "make/046": ["programa: main.o ft_printf.o libft/libft.a\n\tcc $^ -o $@\n"
                 "%.o: %.c ft_printf.h\n\tcc -c $<\n"
                 "libft/libft.a: | libft_build\n"
                 "libft_build:\n\tcd libft && $(MAKE)\n.PHONY: libft_build\n"],
    "make/048": [f"override CFLAGS := {W}\n"
                 "programa: main.o\n\tcc $(CFLAGS) $^ -o $@\n"
                 "fclean:\n\trm -f main.o programa\n.PHONY: fclean\n"],
    "make/049": ["CFLAGS = -Wall\nifdef DEBUG\nCFLAGS := $(CFLAGS) -g\nendif\n"
                 "programa: main.o\n\tcc $^ -o $@\n"
                 "main.o: main.c\n\tcc $(CFLAGS) -c $<\n"
                 "fclean:\n\trm -f main.o programa\n"],
    "make/051": ["SRCS = main.c util.c\n.PHONY: mostrar\n"
                 "OBJS := $(subst .c,.o,$(SRCS))\nmostrar:\n\t@echo $(OBJS)\n"],
    "make/071": ["SRCS := main.c util.c\nOBJS := $(SRCS:%.c=%.o)\n"
                 "all: programa\nprograma: $(OBJS)\n\tcc $^ -o $@\n"
                 "%.o: %.c\n\tcc -c $<\n" + limpa("$(OBJS)", "programa")],
    "make/090": ["O := $(patsubst src/%.c,obj/%.o,$(shell find src -name '*.c'))\n"
                 "I := $(addprefix -I,$(sort $(dir $(shell find inc -name '*.h'))))\n"
                 "all: programa\nprograma: $O\n\tcc $^ -o $@\n"
                 "obj/%.o: src/%.c inc/util.h\n\t@mkdir -p $(@D)\n"
                 "\tcc $I -c $< -o $@\n" + limpa("$O", "programa")],
    "make/099": ["all: programa\ndebug: CFLAGS += -g3\ndebug: re\n"
                 "programa: main.o\n\tcc $^ -o $@\n"
                 "main.o: main.c\n\tcc $(CFLAGS) -c $<\n"
                 "fclean:\n\trm -f main.o programa\nre: fclean all\n"
                 ".PHONY: all debug fclean re\n"],
    "make/110": ["all: programa\nprograma: main.o libft/libft.a\n\tcc $^ -o $@\n"
                 "main.o: main.c\n\tcc -c $<\nlibft/libft.a:\n\tmake -C libft\n"
                 "clean:\n\trm -f main.o\n\tmake -C libft clean\n"
                 "fclean:\n\trm -f main.o programa\n\tmake -C libft fclean\n"
                 ".PHONY: all clean fclean\n"],
    "make/118": ["include config.mk\nifdef DEBUG\nG = -g3\nendif\n"
                 "all: programa\nprograma: main.o\n\t$(CC) $^ -o $@\n"
                 "main.o: main.c\n\t$(CC) $G -MMD -MP -c $<\n-include main.d\n"
                 + limpa("main.o main.d", "programa")],
    "make/150": ["MAKEFLAGS += --no-print-directory\n"
                 "O := $(patsubst src/%.c,obj/%.o,$(shell find src -name '*.c'))\n"
                 + com_obj("cc", "programa", "c", W)
                 .replace(" | obj\n", "\n\t@mkdir -p $(@D)\n")
                 .replace("obj:\n\tmkdir $@\n", "")],
    "make/151": ["NAME = libft.a\nall: $(NAME)\n"
                 "$(NAME): ft_strlen.o ft_strdup.o\n\tar rcs $@ $^\n"
                 "%.o: %.c libft.h\n\tcc -c $<\n"
                 + limpa("ft_strlen.o ft_strdup.o", "$(NAME)")],
    "make/153": ["NAME = libftprintf.a\nall: $(NAME)\n"
                 "$(NAME): ft_printf.o ft_putchar.o\n\tar rcs $@ $^\n"
                 "%.o: %.c ft_printf.h\n\tcc -c $<\n"
                 + limpa("ft_printf.o ft_putchar.o", "$(NAME)")],
    "make/161": ["all: zombie\nzombie: Zombie.o main.o\n\tc++ $^ -o $@\n"
                 f"%.o: %.cpp Zombie.hpp\n\tc++ -std=c++98 {W} -c $<\n"
                 + limpa("main.o Zombie.o", "zombie")],
    "make/162": ["B = ex01/ex01 ex00/ex00\nall: $B\n.SECONDEXPANSION:\n"
                 "$B: $$(@D)/main.cpp\n\tc++ -std=c++98 -o $@ $<\n"
                 "fclean:\n\trm -f $B\n.PHONY: all fclean\n"],
    "make/175": ["NAME = libft.a\nO = ft_strlen.o ft_strdup.o\nB = ft_lstnew.o\n"
                 "all: $(NAME)\n$(NAME): $O\n\tar rcs $@ $^\n"
                 "bonus: $O $B\n\tar rcs $(NAME) $^\n"
                 "%.o: %.c libft.h\n\tcc -c $<\n"
                 "norm:\n\t@! grep -nE '.{81}' *.c *.h\n.PHONY: bonus norm\n"
                 + limpa("$O $B", "$(NAME)")],
    "make/178": ["O = obj/Dog.o obj/main.o\n"
                 + com_obj("c++", "programa", "cpp", "-std=c++98")],
    "make/185": ["all: programa\ndebug: G = -g3\n"
                 "sanitize: G = -g3 -fsanitize=address\ndebug sanitize: re\n"
                 "programa: main.o\n\tcc $G $^ -o $@\n"
                 "main.o: main.c\n\tcc $G -c $<\n"
                 "fclean:\n\trm -f main.o programa\nre: fclean all\n"
                 ".PHONY: all debug sanitize re fclean\n"],
    "make/186": [f"CC ?= cc\nCFLAGS ?= {W}\noverride CFLAGS += {W}\n"
                 "ifeq ($(shell uname),Linux)\nL = -lm\nendif\n"
                 "programa: main.o\n\t$(CC) $^ $L -o $@\n"
                 "main.o: main.c\n\t$(CC) $(CFLAGS) -c $<\n"
                 "fclean:\n\trm -f main.o programa\n"],
    "make/189": ["O = obj/Dog.o obj/Animal.o obj/main.o\n"
                 + com_obj("c++", "animais", "cpp", "-std=c++98")],
    "make/212": ["OBJ_DIR = obj\nO = obj/util.o obj/main.o\n"
                 + com_obj("cc", "prog", "c", W)
                 .replace("clean:\n", "clean:\n\t@[ -n \"$(OBJ_DIR)\" ]\n", 1)],
    "make/001": ["ola:\n\t@printf ola > $@.txt\n"],
    "make/002": ["primeiro:\n\t@printf a > a.txt\nsegundo:\n\tprintf 'b\\n' "
                 "| tee b.txt\n"],
    "make/003": ["programa: main.c\n\tgcc -Werror -Wextra -Wall -o $@ $<\n"],
    "make/006": ["relatorio.txt: dados.txt\n\t@printf pronto > $@\n"
                 "dados.txt:\n\t@echo '1' > $@\n"],
    "make/009": ["NAME = programa\nCC = cc\nCFLAGS = -Wall -Wextra -Werror\n"
                 "all: $(NAME)\n$(NAME): main.c\n\t$(CC) $(CFLAGS) $^ -o $@\n"],
    "make/024": ["libteste.a: a.o b.o\n\tar rc $@ $^\n\tranlib $@\n"
                 "%.o: %.c\n\tcc -c $<\n"],
    "make/032": ["CFLAGS = -Wall -Wextra -Werror\nLDLIBS = -lm\n"
                 "programa: mat.o main.o\n\tcc $^ $(LDLIBS) -o $@\n"
                 "main.o: main.c\n\tcc $(CFLAGS) -c main.c\n"
                 "mat.o: mat.c\n\tcc $(CFLAGS) -c mat.c\n"],
    "make/044": ["NAME = libft.a\nO = ft_atoi.o ft_strlen.o\n"
                 "B = ft_lstnew.o ft_lstsize.o\nall: $(NAME)\n"
                 "$(NAME): $O\n\tar rcs $@ $^\n"
                 "bonus: all $B\n\tar rcs $(NAME) $B\n"
                 "%.o: %.c libft.h\n\tcc -Wall -Wextra -Werror -c $<\n"
                 "clean:\n\trm -f *.o\nfclean: clean\n\trm -f $(NAME)\n"
                 "re: fclean all\n.PHONY: all bonus clean fclean re\n"],
    "make/063": ["SRCS := src/main.c src/util.c\nmostrar:\n\t"
                 "@printf '%s\\n' '$(SRCS:src/%.c=obj/%.o)'\n"],
    "make/083": ["mostrar:\n\t@x=ola && printf '%s\\n' \"$${x}\"\n"],
    "make/091": ["MODO = normal\nifeq \"$(O)\" \"2\"\nMODO = rapido\nendif\n"
                 "mostrar:\n\t@echo $(MODO)\n"],
    "make/098": ["CFLAGS = -Wall $(if $(DEBUG),-g3)\nall: programa\n"
                 "programa: main.o\n\tcc $^ -o $@\n"
                 "main.o: main.c\n\tcc $(CFLAGS) -c $<\n"
                 "clean:\n\trm -f main.o\nfclean:\n\trm -f main.o programa\n"
                 ".PHONY: all clean fclean\n"],
    "make/173": ["S = -fsanitize=address\nall: programa\n"
                 "sanitize: F = $S\nsanitize: re\n"
                 "programa: main.o\n\tcc $F $^ -o $@\n"
                 "main.o: main.c\n\tcc $F -c $<\n"
                 "fclean:\n\trm -f main.o programa\nre: fclean all\n"
                 ".PHONY: all sanitize fclean re\n"],
    "shell/113": ["find . -maxdepth 1 -type f -name \"*.txt\""],
    "shell/123": ["ln -s ./original.txt atalho.txt; cat < atalho.txt",
                  "ln -s \"$PWD/original.txt\" atalho.txt\ncat atalho.txt"],
}


def troca(ident: str, mudancas: list) -> str:
    texto = TUDO[ident].solution + "\n"
    for antes, depois in mudancas:
        if antes is None:
            return depois
        assert antes in texto, f"{ident}: {antes!r} is not in the reference"
        texto = texto.replace(antes, depois)
    return texto


def corrige(ident: str, resposta: str):
    corredor = MakeRunner if ident.startswith("make/") else ShellRunner
    return corredor(TUDO[ident]).check(resposta)


def porque(relatorio) -> str:
    return "\n".join(f"{f.title}\n{f.why}\n{f.evidence}"
                     for f in relatorio.sorted_findings())


@pytest.mark.parametrize("ident, n", [(i, n) for i, todas in ERRADAS.items()
                                      for n in range(len(todas))])
def test_o_erro_tipico_chumba(ident, n):
    relatorio = corrige(ident, troca(ident, ERRADAS[ident][n]))
    assert not relatorio.resolvido, f"{ident} accepts {ERRADAS[ident][n]}"


@pytest.mark.parametrize("numero", RELIGA)
def test_o_segundo_make_que_volta_a_ligar_chumba(numero):
    ident = f"make/{numero}"
    assert not corrige(ident, troca(ident, [RELINK])).resolvido


@pytest.mark.parametrize("ident", ERRADAS)
def test_a_referencia_passa(ident):
    relatorio = corrige(ident, TUDO[ident].solution)
    assert relatorio.resolvido, porque(relatorio)


@pytest.mark.parametrize("ident, resposta",
                         [(i, r) for i, todas in CERTAS.items()
                          for r in todas])
def test_o_certo_escrito_de_outra_forma_passa(ident, resposta):
    relatorio = corrige(ident, resposta)
    assert relatorio.resolvido, porque(relatorio)
