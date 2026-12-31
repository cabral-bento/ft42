"""Wrong C answers that used to pass, and right ones that have to keep passing.

Each wrong answer passed before its exercise got a new check (the `ft_calloc`
that does not guard the product was only seen by the sanitizer). Each exercise also
has two right answers written in another way: refusing right code is worse than
letting a wrong one through.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from ft42.core import cex, runner
from ft42.core.cex import CRunner
from ft42.core.cpack import load_c_pack

PACK = {e.id.removeprefix("exame/"): e for e in load_c_pack()}

pytestmark = pytest.mark.skipif(
    not runner.tool_available("cc"), reason="sem compilador de C")

COM_FUGAS = (
    "015-liberta_tab", "015-copia_argv", "015-split_espacos", "015-matriz",
    "015-cresce_array", "015-sem_fuga_no_erro", "015-junta_argv", "015-join3",
    "016-liberta_lista", "016-remove_primeiro", "016-lista_de_argv",
    "018-parse_par", "031-broken_gnl",
)


def _troca(nome: str, *pares: tuple[str, str]) -> str:
    """The reference with one mistake in it."""
    codigo = PACK[nome].solution
    for velho, novo in pares:
        assert velho in codigo, (nome, velho)
        codigo = codigo.replace(velho, novo, 1)
    return codigo


#: `join3` in two steps: the string in the middle is the student's to free.
CONCATENA = (
    "#include <stdlib.h>\n\nstatic char\t*une(const char *a, const char *b)\n{\n"
    "\tsize_t\ti;\n\tsize_t\tj;\n\tchar\t*d;\n\n\ti = 0;\n\tj = 0;\n"
    "\twhile (a && a[i])\n\t\ti++;\n\twhile (b && b[j])\n\t\tj++;\n"
    "\td = malloc(i + j + 1);\n\tif (!d)\n\t\treturn (NULL);\n\td[i + j] = 0;\n"
    "\twhile (j--)\n\t\td[i + j] = b[j];\n\twhile (i--)\n\t\td[i] = a[i];\n"
    "\treturn (d);\n}\n\n"
    "char\t*join3(const char *a, const char *b, const char *c)\n{\n")

#: Wrong answers only the leak check sees: they need the sanitizer.
SO_A_FUGA = [
    ("015-liberta_tab", "vazia",
     "void\tliberta_tab(char **tab)\n{\n\t(void)tab;\n}\n"),
    ("015-liberta_tab", "esquece o array",
     _troca("015-liberta_tab", ("\tfree(tab);\n", ""))),
    ("015-liberta_tab", "esquece as strings",
     _troca("015-liberta_tab", ("\t\tfree(tab[i]);\n", ""))),
    ("015-matriz", "liberta so as linhas",
     _troca("015-matriz", ("\tfree(m);\n", ""))),
    ("015-cresce_array", "nao liberta o antigo",
     _troca("015-cresce_array", ("\tfree(tab);\n", ""))),
    ("015-junta_argv", "nao liberta",
     _troca("015-junta_argv", ("\tfree(fora);\n", ""))),
    ("016-liberta_lista", "esquece o conteudo",
     _troca("016-liberta_lista", ("\t\tfree(actual->content);\n", ""))),
    ("016-liberta_lista", "so poe a NULL",
     '#include "lista.h"\n\nvoid\tliberta_lista(t_list **lst)\n{\n'
     "\tif (lst)\n\t\t*lst = 0;\n}\n"),
    ("016-remove_primeiro", "esquece o no",
     _troca("016-remove_primeiro", ("\tfree(morto);\n", ""))),
    ("016-remove_primeiro", "esquece o conteudo",
     _troca("016-remove_primeiro", ("\tfree(morto->content);\n", ""))),
    ("015-join3", "esquece a do meio",
     CONCATENA + "\treturn (une(une(a, b), c));\n}\n"),
    ("031-broken_gnl", "esquece a linha antiga",
     _troca("031-broken_gnl",
            ("\tnova[tamanho + n] = '\\0';\n\tfree(linha);\n",
             "\tnova[tamanho + n] = '\\0';\n"))),
]

#: Wrong answers the output gives away, with or without the sanitizer.
PELA_SAIDA = [
    ("015-sem_fuga_no_erro", "poe a NULL sem libertar",
     _troca("015-sem_fuga_no_erro",
            ("free(blocos[--i]);", "i--;"))),
    ("015-sem_fuga_no_erro", "desiste sem limpar",
     "#include <stdlib.h>\n\nint\ttres_blocos(char **blocos, size_t tamanho)\n"
     "{\n\tint\ti;\n\n\ti = 0;\n\twhile (i < 3)\n\t\tblocos[i++] = 0;\n"
     "\tif (!tamanho)\n\t\treturn (0);\n\ti = 0;\n\twhile (i < 3)\n\t{\n"
     "\t\tblocos[i] = malloc(tamanho);\n\t\tif (!blocos[i])\n"
     "\t\t\treturn (0);\n\t\ti++;\n\t}\n\treturn (1);\n}\n"),
    ("015-copia_argv", "no erro nao liberta",
     _troca("015-copia_argv", ("\t\t\tdesfaz(fora, i);\n", "\t\t\t(void)desfaz;\n"))),
    ("015-split_espacos", "no erro nao liberta",
     _troca("015-split_espacos",
            ("return (desfaz(fora, posta), (char **)0);",
             "return ((void)desfaz, (char **)0);"))),
    ("015-matriz", "no erro nao liberta",
     _troca("015-matriz", ("\t\t\tliberta_matriz(m, i);\n", ""))),
    ("016-lista_de_argv", "no erro nao liberta",
     _troca("016-lista_de_argv",
            ("return (desfaz(cabeca), (t_list *)0);",
             "return ((void)desfaz, (t_list *)0);"))),
    ("018-parse_par", "no erro nao liberta a chave",
     _troca("018-parse_par", ("\t\tfree(*chave);\n", ""))),
    ("015-ft_calloc", "nao poe a zeros",
     _troca("015-ft_calloc", ("\t\tmemoria[i] = 0;\n", ""))),
    ("015-ft_calloc", "nao guarda a multiplicacao",
     _troca("015-ft_calloc",
            ("\tif (count && size && count > (size_t)-1 / size)\n"
             "\t\treturn (0);\n", ""))),
    ("011-ft_putnbr", "o 10 fica de fora",
     _troca("011-ft_putnbr", ("valor >= 10", "valor > 10"))),
    ("013-ft_strupcase", "o z fica de fora",
     _troca("013-ft_strupcase", ("<= 'z'", "< 'z'"))),
    ("013-count_words", "o 10 fica de fora",
     _troca("013-count_words", ("n >= 10", "n > 10"))),
    ("018-parse_int", "o 9 fica de fora",
     _troca("018-parse_int", ("<= '9'", "< '9'"))),
    ("011-count_chars", "o Z fica de fora",
     _troca("011-count_chars", ("<= 'Z'", "< 'Z'"))),
    ("011-swap_case", "o Z fica de fora",
     _troca("011-swap_case", ("<= 'Z'", "< 'Z'"))),
    ("012-print_square", "o 9 fica de fora",
     _troca("012-print_square", ("> '9'", ">= '9'"))),
    ("013-ft_str_is_alpha", "o z fica de fora",
     _troca("013-ft_str_is_alpha", ("<= 'z'", "< 'z'"))),
    ("013-ft_strcapitalize", "o 9 separa palavras",
     _troca("013-ft_strcapitalize", ("<= '9'", "< '9'"))),
    ("013-ft_strcapitalize", "o z nao passa a maiuscula",
     _troca("013-ft_strcapitalize", ("str[i] <= 'z'", "str[i] < 'z'"))),
    ("013-ft_strlowcase", "o Z fica de fora",
     _troca("013-ft_strlowcase", ("<= 'Z'", "< 'Z'"))),
    ("013-ft_strncmp", "compara com sinal",
     _troca("013-ft_strncmp",
            ("((unsigned char)s1[i] - (unsigned char)s2[i])",
             "((signed char)s1[i] - (signed char)s2[i])"))),
    ("014-count_args", "o 10 fica de fora",
     _troca("014-count_args", ("n >= 10", "n > 10"))),
    ("016-ordena_lista", "troca os conteudos",
     '#include "lista.h"\n\nvoid\tordena_lista(t_list **lst)\n{\n\tt_list\t*a;\n'
     "\tt_list\t*b;\n\tvoid\t*c;\n\n\tif (!lst)\n\t\treturn ;\n"
     "\tfor (a = *lst; a; a = a->next)\n\t\tfor (b = a->next; b; b = b->next)\n"
     "\t\t\tif (*(int *)b->content < *(int *)a->content)\n\t\t\t{\n"
     "\t\t\t\tc = a->content;\n\t\t\t\ta->content = b->content;\n"
     "\t\t\t\tb->content = c;\n\t\t\t}\n}\n"),
    ("016-struct_contador", "o z e o 9 ficam de fora",
     _troca("016-struct_contador", ("<= 'z'", "< 'z'"), ("<= '9'", "< '9'"))),
    ("017-mdc_recursivo", "recusa o zero a esquerda",
     _troca("017-mdc_recursivo", ("a < 0", "a <= 0"))),
]

TAMANHO = ("static size_t\ttam(const char *s)\n{\n\tsize_t\ti;\n\n\ti = 0;\n"
           "\twhile (s[i])\n\t\ti++;\n\treturn (i);\n}\n\n")
COPIA = ("static char\t*copia(const char *s, size_t n)\n{\n\tchar\t*d;\n\n"
         "\td = malloc(n + 1);\n\tif (!d)\n\t\treturn (NULL);\n\td[n] = 0;\n"
         "\twhile (n--)\n\t\td[n] = s[n];\n\treturn (d);\n}\n\n")
LIB = "#include <stdlib.h>\n\n"
LISTA = '#include <stdlib.h>\n#include "lista.h"\n\n'
ESCREVE = "#include <unistd.h>\n\n"

CERTAS = [
    ("015-liberta_tab", "ponteiro que anda", LIB +
     "void\tliberta_tab(char **tab)\n{\n\tchar\t**p;\n\n\tp = tab;\n"
     "\twhile (p && *p)\n\t\tfree(*p++);\n\tfree(tab);\n}\n"),
    ("015-liberta_tab", "de tras para a frente", LIB +
     "void\tliberta_tab(char **tab)\n{\n\tint\tn;\n\n\tif (tab == NULL)\n"
     "\t\treturn ;\n\tn = 0;\n\twhile (tab[n])\n\t\tn++;\n\twhile (n > 0)\n"
     "\t\tfree(tab[--n]);\n\tfree(tab);\n}\n"),
    ("015-copia_argv", "for e desfaz no sitio", LIB + TAMANHO + COPIA +
     "char\t**copia_argv(char **argv)\n{\n\tchar\t**t;\n\tint\t\tn;\n"
     "\tint\t\ti;\n\n\tif (!argv)\n\t\treturn (NULL);\n"
     "\tfor (n = 0; argv[n]; n++)\n\t\t;\n"
     "\tt = malloc((n + 1) * sizeof(*t));\n\tif (!t)\n\t\treturn (NULL);\n"
     "\tfor (i = 0; i < n; i++)\n\t{\n\t\tt[i] = copia(argv[i], tam(argv[i]));\n"
     "\t\tif (!t[i])\n\t\t{\n\t\t\twhile (i--)\n\t\t\t\tfree(t[i]);\n"
     "\t\t\tfree(t);\n\t\t\treturn (NULL);\n\t\t}\n\t}\n\tt[n] = NULL;\n"
     "\treturn (t);\n}\n"),
    ("015-copia_argv", "limpa no fim se algo falhou", LIB + TAMANHO + COPIA +
     "char\t**copia_argv(char **argv)\n{\n\tchar\t**t;\n\tint\t\tn;\n"
     "\tint\t\ti;\n\tint\t\tmau;\n\n\tif (!argv)\n\t\treturn (NULL);\n\tn = 0;\n"
     "\twhile (argv[n])\n\t\tn++;\n\tt = malloc((n + 1) * sizeof(char *));\n"
     "\tif (!t)\n\t\treturn (NULL);\n\tmau = 0;\n\ti = -1;\n\twhile (++i < n)\n"
     "\t{\n\t\tt[i] = copia(argv[i], tam(argv[i]));\n\t\tmau |= !t[i];\n\t}\n"
     "\tt[n] = NULL;\n\tif (!mau)\n\t\treturn (t);\n\twhile (i-- > 0)\n"
     "\t\tfree(t[i]);\n\tfree(t);\n\treturn (NULL);\n}\n"),
    ("015-split_espacos", "ponteiros", LIB + COPIA +
     "char\t**split_espacos(const char *s)\n{\n\tchar\t\t**t;\n\tconst char\t*p;\n"
     "\tint\t\t\tn;\n\n\tif (!s)\n\t\treturn (NULL);\n\tn = 1;\n\tp = s;\n"
     "\twhile (*p)\n\t\tn += (*p++ == ' ');\n"
     "\tt = malloc((n + 1) * sizeof(char *));\n\tif (!t)\n\t\treturn (NULL);\n"
     "\tn = 0;\n\twhile (*s)\n\t{\n\t\tp = s;\n\t\twhile (*s && *s != ' ')\n"
     "\t\t\ts++;\n\t\tif (s != p)\n\t\t{\n\t\t\tt[n] = copia(p, s - p);\n"
     "\t\t\tif (!t[n++])\n\t\t\t{\n\t\t\t\twhile (n--)\n\t\t\t\t\tfree(t[n]);\n"
     "\t\t\t\tfree(t);\n\t\t\t\treturn (NULL);\n\t\t\t}\n\t\t}\n"
     "\t\telse\n\t\t\ts++;\n\t}\n\tt[n] = NULL;\n\treturn (t);\n}\n"),
    ("015-split_espacos", "copia primeiro a frase", LIB + TAMANHO + COPIA +
     "static char\t**fim(char **t, int n, char *frase, int mau)\n{\n"
     "\tfree(frase);\n\tif (t)\n\t\tt[n] = NULL;\n\tif (!mau)\n\t\treturn (t);\n"
     "\twhile (t && n--)\n\t\tfree(t[n]);\n\tfree(t);\n\treturn (NULL);\n}\n\n"
     "char\t**split_espacos(const char *s)\n{\n\tchar\t*f;\n\tchar\t**t;\n"
     "\tsize_t\ti;\n\tint\t\tn;\n\n\tif (!s)\n\t\treturn (NULL);\n"
     "\tf = copia(s, tam(s));\n\tif (!f)\n\t\treturn (NULL);\n\tn = 0;\n"
     "\tfor (i = 0; s[i]; i++)\n\t{\n\t\tif (f[i] == ' ')\n\t\t\tf[i] = 0;\n"
     "\t\telse if (i == 0 || !f[i - 1])\n\t\t\tn++;\n\t}\n"
     "\tt = malloc((n + 1) * sizeof(char *));\n\tn = 0;\n"
     "\tfor (i = 0; t && s[i]; i++)\n\t\tif (f[i] && (i == 0 || !f[i - 1]))\n"
     "\t\t{\n\t\t\tt[n] = copia(f + i, tam(f + i));\n\t\t\tif (!t[n])\n"
     "\t\t\t\treturn (fim(t, n, f, 1));\n\t\t\tn++;\n\t\t}\n"
     "\treturn (fim(t, n, f, 0));\n}\n"),
    ("015-matriz", "colunas ao contrario", LIB +
     "void\tliberta_matriz(int **m, int linhas)\n{\n\tif (!m)\n\t\treturn ;\n"
     "\twhile (linhas-- > 0)\n\t\tfree(m[linhas]);\n\tfree(m);\n}\n\n"
     "int\t**cria_matriz(int linhas, int colunas)\n{\n\tint\t**m;\n\tint\ti;\n"
     "\tint\tj;\n\n\tif (linhas < 1 || colunas < 1)\n\t\treturn (NULL);\n"
     "\tm = malloc(linhas * sizeof(*m));\n\tfor (i = 0; m && i < linhas; i++)\n"
     "\t{\n\t\tm[i] = malloc(colunas * sizeof(int));\n\t\tif (!m[i])\n"
     "\t\t\treturn (liberta_matriz(m, i), NULL);\n\t\tj = colunas;\n"
     "\t\twhile (j--)\n\t\t\tm[i][j] = 0;\n\t}\n\treturn (m);\n}\n"),
    ("015-matriz", "ponteiros a NULL primeiro", LIB +
     "void\tliberta_matriz(int **m, int linhas)\n{\n\tint\ti;\n\n\ti = 0;\n"
     "\twhile (m && i < linhas)\n\t\tfree(m[i++]);\n\tfree(m);\n}\n\n"
     "int\t**cria_matriz(int linhas, int colunas)\n{\n\tint\t**m;\n\tint\ti;\n"
     "\tint\tj;\n\n\tif (linhas <= 0 || colunas <= 0)\n\t\treturn (NULL);\n"
     "\tm = malloc(linhas * sizeof(int *));\n\tif (!m)\n\t\treturn (NULL);\n"
     "\ti = 0;\n\twhile (i < linhas)\n\t\tm[i++] = NULL;\n\ti = -1;\n"
     "\twhile (++i < linhas)\n\t{\n\t\tm[i] = malloc(colunas * sizeof(int));\n"
     "\t\tif (!m[i])\n\t\t{\n\t\t\tliberta_matriz(m, linhas);\n"
     "\t\t\treturn (NULL);\n\t\t}\n\t\tj = 0;\n\t\twhile (j < colunas)\n"
     "\t\t\tm[i][j++] = 0;\n\t}\n\treturn (m);\n}\n"),
    ("015-cresce_array", "de tras para a frente", LIB +
     "int\t*cresce_array(int *tab, int n, int valor)\n{\n\tint\t*d;\n\n"
     "\td = NULL;\n\tif (n >= 0)\n\t\td = malloc((n + 1) * sizeof(*d));\n"
     "\tif (d == NULL)\n\t\treturn (NULL);\n\td[n] = valor;\n\twhile (n-- > 0)\n"
     "\t\td[n] = tab[n];\n\tfree(tab);\n\treturn (d);\n}\n"),
    ("015-cresce_array", "for e if", LIB +
     "int\t*cresce_array(int *tab, int n, int valor)\n{\n\tint\t*d;\n\tint\ti;\n\n"
     "\tif (n < 0)\n\t\treturn (NULL);\n\td = malloc(sizeof(int) * (n + 1));\n"
     "\tif (d)\n\t{\n\t\tfor (i = 0; i <= n; i++)\n"
     "\t\t\td[i] = (i == n) ? valor : tab[i];\n\t\tif (tab)\n\t\t\tfree(tab);\n"
     "\t}\n\treturn (d);\n}\n"),
    ("015-sem_fuga_no_erro", "tres malloc seguidos", LIB +
     "int\ttres_blocos(char **b, size_t tamanho)\n{\n\tb[0] = NULL;\n"
     "\tb[1] = NULL;\n\tb[2] = NULL;\n\tif (tamanho == 0)\n\t\treturn (0);\n"
     "\tb[0] = malloc(tamanho);\n\tb[1] = malloc(tamanho);\n"
     "\tb[2] = malloc(tamanho);\n\tif (b[0] && b[1] && b[2])\n\t\treturn (1);\n"
     "\tfree(b[0]);\n\tfree(b[1]);\n\tfree(b[2]);\n\tb[0] = NULL;\n"
     "\tb[1] = NULL;\n\tb[2] = NULL;\n\treturn (0);\n}\n"),
    ("015-sem_fuga_no_erro", "recursiva", LIB +
     "static int\tpede(char **b, size_t tamanho, int quantos)\n{\n"
     "\tif (quantos == 0)\n\t\treturn (1);\n\t*b = NULL;\n\tif (tamanho)\n"
     "\t\t*b = malloc(tamanho);\n\tif (pede(b + 1, *b ? tamanho : 0, quantos - 1)"
     " && *b)\n\t\treturn (1);\n\tfree(*b);\n\t*b = NULL;\n\treturn (0);\n}\n\n"
     "int\ttres_blocos(char **blocos, size_t tamanho)\n{\n"
     "\treturn (pede(blocos, tamanho, 3));\n}\n"),
    ("015-junta_argv", "um write", "#include <unistd.h>\n" + LIB + TAMANHO +
     "int\tmain(int ac, char **av)\n{\n\tchar\t*s;\n\tsize_t\tn;\n\tint\t\ti;\n\n"
     "\tn = 1;\n\tfor (i = 1; i < ac; i++)\n\t\tn += tam(av[i]) + 1;\n"
     "\ts = malloc(n);\n\tif (!s)\n\t\treturn (1);\n\tn = 0;\n"
     "\tfor (i = 1; i < ac; i++)\n\t{\n\t\tif (i > 1)\n\t\t\ts[n++] = ' ';\n"
     "\t\twhile (*av[i])\n\t\t\ts[n++] = *av[i]++;\n\t}\n\ts[n++] = '\\n';\n"
     "\twrite(1, s, n);\n\tfree(s);\n\treturn (0);\n}\n"),
    ("015-junta_argv", "sem argumentos a parte", "#include <unistd.h>\n" + LIB +
     TAMANHO + "int\tmain(int ac, char **av)\n{\n\tchar\t*s;\n\tchar\t*p;\n"
     "\tchar\t*q;\n\tsize_t\tn;\n\tint\t\ti;\n\n\tif (ac < 2)\n"
     "\t\treturn (write(1, \"\\n\", 1) != 1);\n\tn = 0;\n\ti = 0;\n"
     "\twhile (++i < ac)\n\t\tn += tam(av[i]) + 1;\n\ts = malloc(n);\n\tif (!s)\n"
     "\t\treturn (1);\n\tp = s;\n\ti = 0;\n\twhile (++i < ac)\n\t{\n\t\tq = av[i];\n"
     "\t\twhile (*q)\n\t\t\t*p++ = *q++;\n\t\t*p++ = ' ';\n\t}\n\tp[-1] = 0;\n"
     "\twrite(1, s, tam(s));\n\twrite(1, \"\\n\", 1);\n\tfree(s);\n\treturn (0);\n}\n"),
    ("016-liberta_lista", "recursiva", LISTA +
     "void\tliberta_lista(t_list **lst)\n{\n\tif (!lst || !*lst)\n\t\treturn ;\n"
     "\tliberta_lista(&(*lst)->next);\n\tfree((*lst)->content);\n\tfree(*lst);\n"
     "\t*lst = NULL;\n}\n"),
    ("016-liberta_lista", "pela cabeca", LISTA +
     "void\tliberta_lista(t_list **lst)\n{\n\tt_list\t*no;\n\n"
     "\twhile (lst && *lst)\n\t{\n\t\tno = *lst;\n\t\t*lst = no->next;\n"
     "\t\tfree(no->content);\n\t\tfree(no);\n\t}\n}\n"),
    ("016-remove_primeiro", "guarda o seguinte", LISTA +
     "int\tremove_primeiro(t_list **lst)\n{\n\tt_list\t*seg;\n\n\tif (lst == NULL)\n"
     "\t\treturn (0);\n\tif (*lst == NULL)\n\t\treturn (0);\n\tseg = (*lst)->next;\n"
     "\tfree((*lst)->content);\n\tfree(*lst);\n\t*lst = seg;\n\treturn (1);\n}\n"),
    ("016-remove_primeiro", "um so if", LISTA +
     "int\tremove_primeiro(t_list **lst)\n{\n\tt_list\t*no;\n\n\tno = NULL;\n"
     "\tif (lst && *lst)\n\t{\n\t\tno = *lst;\n\t\t*lst = no->next;\n"
     "\t\tfree(no->content);\n\t\tfree(no);\n\t\treturn (1);\n\t}\n\treturn (0);\n}\n"),
    ("016-lista_de_argv", "do fim, e desfaz recursivo", LISTA +
     "static void\tdesfaz(t_list *no)\n{\n\tif (!no)\n\t\treturn ;\n"
     "\tdesfaz(no->next);\n\tfree(no);\n}\n\n"
     "t_list\t*lista_de_argv(int ac, char **av)\n{\n\tt_list\t*cabeca;\n"
     "\tt_list\t*no;\n\n\tcabeca = NULL;\n\twhile (ac-- > 1)\n\t{\n"
     "\t\tno = malloc(sizeof(*no));\n\t\tif (!no)\n\t\t{\n\t\t\tdesfaz(cabeca);\n"
     "\t\t\treturn (NULL);\n\t\t}\n\t\tno->content = av[ac];\n"
     "\t\tno->next = cabeca;\n\t\tcabeca = no;\n\t}\n\treturn (cabeca);\n}\n"),
    ("016-lista_de_argv", "ponteiro para ponteiro", LISTA +
     "t_list\t*lista_de_argv(int ac, char **av)\n{\n\tt_list\t*cabeca;\n"
     "\tt_list\t**fim;\n\tint\t\ti;\n\n\tcabeca = NULL;\n\tfim = &cabeca;\n"
     "\tfor (i = 1; i < ac; i++)\n\t{\n\t\t*fim = malloc(sizeof(t_list));\n"
     "\t\tif (!*fim)\n\t\t{\n\t\t\twhile (cabeca)\n\t\t\t{\n"
     "\t\t\t\tt_list\t*seg = cabeca->next;\n\n\t\t\t\tfree(cabeca);\n"
     "\t\t\t\tcabeca = seg;\n\t\t\t}\n\t\t\treturn (NULL);\n\t\t}\n"
     "\t\t(*fim)->content = av[i];\n\t\t(*fim)->next = NULL;\n"
     "\t\tfim = &(*fim)->next;\n\t}\n\treturn (cabeca);\n}\n"),
    ("018-parse_par", "os dois malloc juntos", LIB + TAMANHO + COPIA +
     "int\tparse_par(const char *s, char **chave, char **valor)\n{\n\tsize_t\ti;\n\n"
     "\ti = 0;\n\twhile (s[i] && s[i] != '=')\n\t\ti++;\n\tif (i == 0 || !s[i])\n"
     "\t\treturn (0);\n\t*chave = copia(s, i);\n"
     "\t*valor = copia(s + i + 1, tam(s + i + 1));\n\tif (*chave && *valor)\n"
     "\t\treturn (1);\n\tfree(*chave);\n\tfree(*valor);\n\treturn (0);\n}\n"),
    ("018-parse_par", "o valor primeiro", LIB + TAMANHO + COPIA +
     "int\tparse_par(const char *s, char **chave, char **valor)\n{\n"
     "\tconst char\t*p;\n\tchar\t\t*v;\n\n\tp = s;\n\twhile (*p && *p != '=')\n"
     "\t\tp++;\n\tif (p == s || *p == 0)\n\t\treturn (0);\n"
     "\tv = copia(p + 1, tam(p + 1));\n\tif (!v)\n\t\treturn (0);\n"
     "\t*chave = copia(s, p - s);\n\tif (!*chave)\n\t{\n\t\tfree(v);\n"
     "\t\treturn (0);\n\t}\n\t*valor = v;\n\treturn (1);\n}\n"),
    ("015-ft_calloc", "divide depois", LIB +
     "void\t*ft_calloc(size_t count, size_t size)\n{\n\tchar\t*p;\n\tsize_t\tn;\n\n"
     "\tn = count * size;\n\tif (size != 0 && n / size != count)\n"
     "\t\treturn (NULL);\n\tp = malloc(n);\n\twhile (p && n > 0)\n"
     "\t\tp[--n] = 0;\n\treturn (p);\n}\n"),
    ("015-ft_calloc", "zero elementos dao um byte", LIB +
     "void\t*ft_calloc(size_t count, size_t size)\n{\n\tunsigned char\t*p;\n"
     "\tsize_t\t\t\ti;\n\n\tif (count == 0 || size == 0)\n\t{\n\t\tcount = 1;\n"
     "\t\tsize = 1;\n\t}\n\tif (size > (size_t)-1 / count)\n\t\treturn (NULL);\n"
     "\tp = malloc(count * size);\n\tif (!p)\n\t\treturn (NULL);\n"
     "\tfor (i = 0; i < count * size; i++)\n\t\tp[i] = 0;\n\treturn (p);\n}\n"),
    ("011-ft_putnbr", "com long", ESCREVE +
     "static void\tpoe(long n)\n{\n\tchar\tc;\n\n\tif (n > 9)\n\t\tpoe(n / 10);\n"
     "\tc = '0' + n % 10;\n\twrite(1, &c, 1);\n}\n\nvoid\tft_putnbr(int n)\n{\n"
     "\tlong\tv;\n\n\tv = n;\n\tif (v < 0)\n\t{\n\t\twrite(1, \"-\", 1);\n"
     "\t\tv = -v;\n\t}\n\tpoe(v);\n}\n"),
    ("011-ft_putnbr", "com buffer", ESCREVE +
     "void\tft_putnbr(int n)\n{\n\tchar\tb[12];\n\tint\t\ti;\n\tint\t\tneg;\n\n"
     "\ti = 12;\n\tneg = n < 0;\n\tif (n == 0)\n\t\tb[--i] = '0';\n\twhile (n)\n"
     "\t{\n\t\tb[--i] = '0' + (neg ? -(n % 10) : n % 10);\n\t\tn /= 10;\n\t}\n"
     "\tif (neg)\n\t\tb[--i] = '-';\n\twrite(1, b + i, 12 - i);\n}\n"),
    ("013-ft_strupcase", "ponteiro",
     "char\t*ft_strupcase(char *str)\n{\n\tchar\t*p;\n\n\tp = str;\n\twhile (*p)\n"
     "\t{\n\t\tif (*p > 96 && *p < 123)\n\t\t\t*p -= 32;\n\t\tp++;\n\t}\n"
     "\treturn (str);\n}\n"),
    ("013-ft_strupcase", "for",
     "char\t*ft_strupcase(char *str)\n{\n\tint\ti;\n\n"
     "\tfor (i = 0; str[i] != '\\0'; i++)\n"
     "\t\tif (!(str[i] < 'a' || str[i] > 'z'))\n"
     "\t\t\tstr[i] = str[i] - 'a' + 'A';\n\treturn (str);\n}\n"),
    ("013-count_words", "com estado", ESCREVE +
     "static void\tpoe(int n)\n{\n\tchar\tc;\n\n\tif (n > 9)\n\t\tpoe(n / 10);\n"
     "\tc = n % 10 + '0';\n\twrite(1, &c, 1);\n}\n\n"
     "int\tmain(int ac, char **av)\n{\n\tint\tn;\n\tint\tdentro;\n\tchar\t*s;\n\n"
     "\tn = 0;\n\tdentro = 0;\n\ts = ac == 2 ? av[1] : \"\";\n\twhile (*s)\n\t{\n"
     "\t\tif (*s == ' ' || *s == '\\t')\n\t\t\tdentro = 0;\n\t\telse if (!dentro)\n"
     "\t\t{\n\t\t\tdentro = 1;\n\t\t\tn++;\n\t\t}\n\t\ts++;\n\t}\n\tpoe(n);\n"
     "\twrite(1, \"\\n\", 1);\n\treturn (0);\n}\n"),
    ("013-count_words", "conta os fins de palavra", ESCREVE +
     "static int\tbranco(char c)\n{\n\treturn (c == ' ' || c == '\\t' || c == 0);\n}\n\n"
     "int\tmain(int ac, char **av)\n{\n\tchar\tb[12];\n\tint\t\tn;\n\tint\t\ti;\n\n"
     "\tn = 0;\n\ti = 0;\n\twhile (ac == 2 && av[1][i])\n\t{\n"
     "\t\tn += !branco(av[1][i]) && branco(av[1][i + 1]);\n\t\ti++;\n\t}\n"
     "\ti = 11;\n\tb[i] = '\\n';\n\tdo\n\t{\n\t\tb[--i] = '0' + n % 10;\n"
     "\t\tn /= 10;\n\t} while (n);\n\twrite(1, b + i, 12 - i);\n\treturn (0);\n}\n"),
    ("018-parse_int", "acumula ja com o sinal",
     "int\tparse_int(const char *s, int *fora)\n{\n\tint\tsinal;\n\tint\tv;\n\n"
     "\tsinal = (*s == '-') ? -1 : 1;\n\tif (*s == '-' || *s == '+')\n\t\ts++;\n"
     "\tif (!*s)\n\t\treturn (0);\n\tv = 0;\n\twhile (*s)\n\t{\n"
     "\t\tif (*s < '0' || *s > '9')\n\t\t\treturn (0);\n"
     "\t\tv = v * 10 + sinal * (*s++ - '0');\n\t}\n\t*fora = v;\n\treturn (1);\n}\n"),
    ("018-parse_int", "valida primeiro",
     "int\tparse_int(const char *s, int *fora)\n{\n\tint\ti;\n\tint\tcomeco;\n"
     "\tlong\tv;\n\n\tcomeco = (s[0] == '+' || s[0] == '-');\n\ti = comeco;\n"
     "\twhile (s[i] >= '0' && s[i] <= '9')\n\t\ti++;\n"
     "\tif (i == comeco || s[i] != '\\0')\n\t\treturn (0);\n\tv = 0;\n"
     "\tfor (i = comeco; s[i]; i++)\n\t\tv = 10 * v + s[i] - '0';\n"
     "\t*fora = s[0] == '-' ? -v : v;\n\treturn (1);\n}\n"),
    ("015-join3", "em dois passos, e liberta o do meio", CONCATENA +
     "\tchar\t*meio;\n\tchar\t*tudo;\n\n\tmeio = une(a, b);\n\tif (!meio)\n"
     "\t\treturn (NULL);\n\ttudo = une(meio, c);\n\tfree(meio);\n"
     "\treturn (tudo);\n}\n"),
    ("031-broken_gnl", "um byte de cada vez, com o resto a mao",
     '#include "get_next_line.h"\n\nstatic int\tproximo(int fd, char *c)\n{\n'
     "\tstatic char\tbuf[BUFFER_SIZE];\n\tstatic ssize_t\tn;\n"
     "\tstatic ssize_t\ti;\n\n\tif (i >= n)\n\t{\n\t\ti = 0;\n"
     "\t\tn = read(fd, buf, BUFFER_SIZE);\n\t\tif (n <= 0)\n\t\t\treturn (n);\n"
     "\t}\n\t*c = buf[i++];\n\treturn (1);\n}\n\nchar\t*get_next_line(int fd)\n"
     "{\n\tchar\t*l;\n\tchar\t*maior;\n\tchar\tc;\n\tsize_t\tn;\n\tsize_t\ti;\n"
     "\tint\t\tr;\n\n\tl = NULL;\n\tn = 0;\n\twhile ((r = proximo(fd, &c)) > 0)\n"
     "\t{\n\t\tmaior = malloc(n + 2);\n\t\tif (!maior)\n"
     "\t\t\treturn (free(l), NULL);\n\t\ti = -1;\n\t\twhile (++i < n)\n"
     "\t\t\tmaior[i] = l[i];\n\t\tmaior[n++] = c;\n\t\tmaior[n] = 0;\n"
     "\t\tfree(l);\n\t\tl = maior;\n\t\tif (c == '\\n')\n\t\t\treturn (l);\n"
     "\t}\n\tif (r < 0)\n\t\treturn (free(l), NULL);\n\treturn (l);\n}\n"),
    ("013-ft_strncmp", "ponteiros sem sinal e -1, 0 ou 1",
     "int\tft_strncmp(char *s1, char *s2, unsigned int n)\n{\n"
     "\tconst unsigned char\t*a = (unsigned char *)s1;\n"
     "\tconst unsigned char\t*b = (unsigned char *)s2;\n\n"
     "\twhile (n && *a && *a == *b)\n\t{\n\t\ta++;\n\t\tb++;\n\t\tn--;\n\t}\n"
     "\tif (!n)\n\t\treturn (0);\n\treturn ((*a > *b) - (*a < *b));\n}\n"),
    ("016-ordena_lista", "bolha a trocar ligacoes",
     '#include "lista.h"\n\nvoid\tordena_lista(t_list **lst)\n{\n'
     "\tt_list\t**p;\n\tt_list\t*a;\n\tt_list\t*b;\n\tint\t\tmexeu;\n\n"
     "\tmexeu = 1;\n\twhile (lst && mexeu)\n\t{\n\t\tmexeu = 0;\n\t\tp = lst;\n"
     "\t\twhile (*p && (*p)->next)\n\t\t{\n\t\t\ta = *p;\n\t\t\tb = a->next;\n"
     "\t\t\tif (*(int *)a->content > *(int *)b->content)\n\t\t\t{\n"
     "\t\t\t\ta->next = b->next;\n\t\t\t\tb->next = a;\n\t\t\t\t*p = b;\n"
     "\t\t\t\tmexeu = 1;\n\t\t\t}\n\t\t\tp = &(*p)->next;\n\t\t}\n\t}\n}\n"),
    ("016-ordena_lista", "tira sempre o maior e poe a frente",
     '#include "lista.h"\n\nvoid\tordena_lista(t_list **lst)\n{\n'
     "\tt_list\t*pronta;\n\tt_list\t**maior;\n\tt_list\t**p;\n\tt_list\t*no;\n\n"
     "\tif (!lst)\n\t\treturn ;\n\tpronta = 0;\n\twhile (*lst)\n\t{\n"
     "\t\tmaior = lst;\n\t\tfor (p = lst; *p; p = &(*p)->next)\n"
     "\t\t\tif (*(int *)(*p)->content >= *(int *)(*maior)->content)\n"
     "\t\t\t\tmaior = p;\n\t\tno = *maior;\n\t\t*maior = no->next;\n"
     "\t\tno->next = pronta;\n\t\tpronta = no;\n\t}\n\t*lst = pronta;\n}\n"),
    ("011-count_chars", "ctype a mao e printf nenhum", ESCREVE +
     "static void\tnbr(int n)\n{\n\tif (n > 9)\n\t\tnbr(n / 10);\n"
     '\twrite(1, &"0123456789"[n % 10], 1);\n}\n\n'
     "int\tmain(int c, char **v)\n{\n\tint\tn[3] = {0, 0, 0};\n\tchar\t*s;\n\n"
     "\tif (c == 2)\n\t{\n\t\tfor (s = v[1]; *s; s++)\n"
     "\t\t\tif ((*s | 32) >= 'a' && (*s | 32) <= 'z')\n\t\t\t\tn[0]++;\n"
     "\t\t\telse if (*s >= '0' && *s <= '9')\n\t\t\t\tn[1]++;\n"
     '\t\t\telse\n\t\t\t\tn[2]++;\n\t\tnbr(n[0]);\n\t\twrite(1, " ", 1);\n'
     '\t\tnbr(n[1]);\n\t\twrite(1, " ", 1);\n\t\tnbr(n[2]);\n\t}\n'
     '\twrite(1, "\\n", 1);\n\treturn (0);\n}\n'),
    ("011-swap_case", "troca o bit 32", ESCREVE +
     "int\tmain(int c, char **v)\n{\n\tchar\t*s;\n\n\tif (c == 2)\n\t{\n"
     "\t\tfor (s = v[1]; *s; s++)\n\t\t{\n"
     "\t\t\tif ((*s | 32) >= 'a' && (*s | 32) <= 'z')\n\t\t\t\t*s ^= 32;\n"
     '\t\t\twrite(1, s, 1);\n\t\t}\n\t}\n\twrite(1, "\\n", 1);\n\treturn (0);\n}\n'),
    ("012-print_square", "uma linha de cada vez", ESCREVE +
     "int\tmain(int c, char **v)\n{\n\tint\tn;\n\tint\ti;\n\n"
     "\tif (c != 2 || v[1][0] == 0 || v[1][1])\n\t\treturn (0);\n\tn = v[1][0] - 48;\n"
     "\tif (n < 1 || n > 9)\n\t\treturn (0);\n\tfor (i = 0; i < n; i++)\n\t{\n"
     '\t\twrite(1, "*********", n);\n\t\twrite(1, "\\n", 1);\n\t}\n\treturn (0);\n}\n'),
    ("013-ft_str_is_alpha", "de ponteiro, com o bit 32",
     "int\tft_str_is_alpha(char *str)\n{\n"
     "\twhile ((*str | 32) >= 'a' && (*str | 32) <= 'z')\n\t\tstr++;\n"
     "\treturn (*str == '\\0');\n}\n"),
    ("013-ft_strcapitalize", "tudo a minusculas, depois as primeiras",
     "static int\tletra(char c)\n{\n\treturn (c >= 'a' && c <= 'z');\n}\n\n"
     "char\t*ft_strcapitalize(char *str)\n{\n\tint\ti;\n\n"
     "\tfor (i = 0; str[i]; i++)\n\t\tif (str[i] >= 'A' && str[i] <= 'Z')\n"
     "\t\t\tstr[i] += 32;\n\twhile (--i >= 0)\n"
     "\t\tif (letra(str[i]) && (i == 0 || !(letra(str[i - 1])\n"
     "\t\t\t\t\t|| (str[i - 1] >= '0' && str[i - 1] <= '9'))))\n"
     "\t\t\tstr[i] -= 32;\n\treturn (str);\n}\n"),
    ("013-ft_strlowcase", "de ponteiro",
     "char\t*ft_strlowcase(char *str)\n{\n\tchar\t*p;\n\n\tfor (p = str; *p; p++)\n"
     "\t\tif (*p > 64 && *p < 91)\n\t\t\t*p |= 32;\n\treturn (str);\n}\n"),
    ("014-count_args", "sem o argc, com um buffer", ESCREVE +
     "int\tmain(int argc, char **argv)\n{\n\tchar\tb[12];\n\tint\t\ti;\n\tint\t\tn;\n\n"
     "\t(void)argc;\n\tn = 0;\n\twhile (*++argv)\n\t\tn++;\n\ti = 12;\n"
     "\tb[--i] = '\\n';\n\tdo\n\t{\n\t\tb[--i] = '0' + n % 10;\n\t\tn /= 10;\n"
     "\t} while (n);\n\twrite(1, b + i, 12 - i);\n\treturn (0);\n}\n"),
    ("016-struct_contador", "tres contadores locais",
     '#include "contador.h"\n\nvoid\tconta_para(t_contador *c, const char *s)\n{\n'
     "\tint\tl;\n\tint\td;\n\tint\tn;\n\n\tif (s == 0 || c == 0)\n\t\treturn ;\n"
     "\tl = 0;\n\td = 0;\n\tfor (n = 0; s[n]; n++)\n\t{\n"
     "\t\tl += (s[n] | 32) >= 'a' && (s[n] | 32) <= 'z';\n"
     "\t\td += s[n] >= '0' && s[n] <= '9';\n\t}\n\tc->letras += l;\n"
     "\tc->digitos += d;\n\tc->outros += n - l - d;\n}\n"),
    ("017-mdc_recursivo", "o caso base primeiro",
     "int\tmdc_recursivo(int a, int b)\n{\n\tif (a < 0 || b < 0)\n\t\treturn (0);\n"
     "\treturn (b ? mdc_recursivo(b, a % b) : a);\n}\n"),
]

MUDADOS = sorted({nome for nome, _, _ in SO_A_FUGA + PELA_SAIDA + CERTAS})
ERRADAS = SO_A_FUGA + PELA_SAIDA


def _ids(lista):
    return [f"{nome}: {o_que}" for nome, o_que, _ in lista]


def _porque(report) -> list[str]:
    return [f"{f.title}: {f.why}" for f in report.findings]


@pytest.mark.parametrize("nome,_o_que,codigo", PELA_SAIDA, ids=_ids(PELA_SAIDA))
def test_a_errada_chumba_pela_saida(nome, _o_que, codigo):
    report = CRunner(PACK[nome]).check(codigo)
    assert not report.resolvido
    assert "ompil" not in report.findings[0].title, _porque(report)


@pytest.mark.skipif(not cex.leaks_work(), reason="aqui não se veem fugas")
@pytest.mark.parametrize("nome,_o_que,codigo", SO_A_FUGA, ids=_ids(SO_A_FUGA))
def test_a_errada_chumba_pela_fuga(nome, _o_que, codigo):
    report = CRunner(PACK[nome]).check(codigo)
    assert not report.resolvido
    assert "Memória perdida" in report.findings[0].title, _porque(report)


@pytest.mark.parametrize("nome,_o_que,codigo", CERTAS, ids=_ids(CERTAS))
def test_a_certa_escrita_de_outra_forma_passa(nome, _o_que, codigo):
    report = CRunner(PACK[nome]).check(codigo)
    assert report.resolvido and report.findings == [], _porque(report)


@pytest.mark.parametrize("nome", MUDADOS)
def test_a_referencia_passa(nome):
    report = CRunner(PACK[nome]).check(PACK[nome].solution)
    assert report.resolvido and report.findings == [], _porque(report)


def test_as_fugas_contam_nestas_e_so_nestas():
    """The 55 of rank 02 stay out: several of their `main` never free."""
    ligadas = {nome for nome, e in PACK.items() if e.leaks_fail}
    assert ligadas == set(COM_FUGAS)


@pytest.mark.parametrize("nome", ["015-liberta_tab", "015-sem_fuga_no_erro"])
def test_sem_detetor_de_fugas_o_exercicio_corrige_se_na_mesma(nome, monkeypatch):
    monkeypatch.setattr(cex, "leaks_work", lambda: False)
    report = CRunner(PACK[nome]).check(PACK[nome].solution)
    assert report.resolvido and report.findings == [], _porque(report)
    assert "não vê fugas" in _por_ver(report)


#: `ft_list_remove_if`, of rank 02: its `main` never frees what stays.
SEM_FREE = _troca("023-ft_list_remove_if", ("\t\tfree(cur);\n", ""))
COM_PONTEIRO_DUPLO = """#include <stdlib.h>
#include "ft_list.h"

void\tft_list_remove_if(t_list **l, void *ref, int (*cmp)())
{
\tt_list\t*fora;

\twhile (l && *l)
\t{
\t\tfora = *l;
\t\tif ((*cmp)(fora->data, ref))
\t\t\tl = &fora->next;
\t\telse
\t\t{
\t\t\t*l = fora->next;
\t\t\tfree(fora);
\t\t}
\t}
}
"""


def _por_ver(report) -> str:
    return " ".join(f"{u.what} {u.why}" for u in report.unchecked)


@pytest.mark.skipif(not cex.leaks_work(), reason="aqui não se veem fugas")
def test_o_que_a_resposta_nao_liberta_e_dito_e_nao_chumba():
    report = CRunner(PACK["023-ft_list_remove_if"]).check(SEM_FREE)
    assert report.resolvido and report.findings == [], _porque(report)
    assert "4 com a tua resposta, 3 com a referência" in _por_ver(report)


@pytest.mark.skipif(not cex.leaks_work(), reason="aqui não se veem fugas")
def test_o_que_o_main_nao_liberta_nao_se_diz_a_quem_acertou():
    certa = CRunner(PACK["023-ft_list_remove_if"]).check(COM_PONTEIRO_DUPLO)
    assert certa.resolvido and certa.unchecked == [], _por_ver(certa)
    #: More bytes in as many blocks: each answer chooses its sizes.
    suja = ("#include <stdlib.h>\nint main(void)\n{\n"
            "\tchar *volatile p = malloc(10);\n\n\tp = NULL;\n"
            "\treturn (p != NULL);\n}\n")
    exercicio = replace(PACK["022-pgcd"], solution=suja, given={},
                        cases=(cex.CCase(),))
    maior = CRunner(exercicio).check(suja.replace("10", "4000"))
    assert maior.resolvido and maior.unchecked == [], _por_ver(maior)
    #: Only `malloc` is allowed here: nobody could free what they no longer use.
    split = PACK["023-ft_split"]
    ajuda = split.solution.replace(
        "\tnum_words = count_words(str);\n",
        "\tchar *volatile a = malloc(8);\n\ta = NULL;\n"
        "\tnum_words = count_words(str) + (a != NULL);\n")
    assert ajuda != split.solution
    sem_free = CRunner(split).check(ajuda)
    assert sem_free.resolvido and sem_free.unchecked == [], _por_ver(sem_free)


@pytest.mark.skipif(not cex.leaks_work(), reason="aqui não se veem fugas")
def test_uma_procura_que_nao_acabou_nao_compara_e_diz_que_nao_acabou(monkeypatch):
    corre = CRunner._sanitized

    def sem_tempo(program, case, leaks, lsan=""):
        feito = corre(program, case, leaks, lsan)
        return replace(feito, stderr="", signal_name="TIMEOUT") \
            if "asan-ref" in str(program) else feito

    monkeypatch.setattr(CRunner, "_sanitized", staticmethod(sem_tempo))
    report = CRunner(PACK["023-ft_list_remove_if"]).check(SEM_FREE)
    assert report.resolvido and report.findings == [], _porque(report)
    assert _por_ver(report) == "fugas a procura não terminou"

    monkeypatch.setattr(CRunner, "_sanitized", staticmethod(corre))
    pronto = CRunner._sanitized_built
    monkeypatch.setattr(CRunner, "_sanitized_built", lambda self, onde, pasta:
                        pasta != "asan-ref" and pronto(self, onde, pasta))
    report = CRunner(PACK["023-ft_list_remove_if"]).check(SEM_FREE)
    assert _por_ver(report) == "fugas a procura não terminou"


def test_com_ou_sem_o_leitor_em_rust_as_fugas_contam(monkeypatch):
    """`leaks_fail` was written in a pack and no reader passed it on. A reader
    compiled before it falls back to the Python one, and does not forget it."""
    from ft42.core import cpack, packsnative

    nativo = packsnative.parse

    def antigo(tipo, caminho):
        lido = nativo(tipo, caminho)
        return lido and [{c: v for c, v in e.items() if c != "leaks_fail"}
                         for e in lido]

    def ligadas() -> set[str]:
        return {e.id for e in cpack.load_c_pack() if e.leaks_fail}

    com = ligadas()
    assert len(com) == len(COM_FUGAS)
    for leitor in (antigo, lambda tipo, caminho: None):
        monkeypatch.setattr(packsnative, "parse", leitor)
        assert ligadas() == com
