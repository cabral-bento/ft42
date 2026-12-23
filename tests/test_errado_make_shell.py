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
    "shell/113": [[(None, "find . -maxdepth 1 -type f")]],
    "shell/123": [[("ln -s", "cp")], [("ln -s", "ln")]],
}

#: A second `make` that links again. These already failed, and have to go on.
RELIGA = ("022", "030", "032", "043", "050", "074", "119", "131", "160", "200")

#: Right answers that are not the reference.
CERTAS = {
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
