"""No C exercise fails a right answer over something its statement leaves out.

Each row is one exercise that did. Either the statement now says the rule, in
both languages, or the test program changed. `certa` follows the statement and
is written differently from the reference; `errada` is the usual mistake, and
has to keep failing.
"""

from __future__ import annotations

import dataclasses
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import traducao  # noqa: E402
from ft42.core.cex import CRunner  # noqa: E402
from ft42.core.cpack import load_c_pack  # noqa: E402

PACK = {e.id: e for e in load_c_pack()}

#: One function calling itself twice with no `;` between: the order in which C
#: evaluates arguments is up to the compiler. With `&&` or `||` it is not.
ORDEM_POR_DECIDIR = re.compile(r"\b(\w+)\((?:(?!&&|\|\|)[^;])*\b\1\(")

LISTA = '#include <stdlib.h>\n#include "lista.h"\n'

#: The array and the number of elements, before anything reads them.
VAZIO = "tab == 0 || n < 1"

COPIA_ARGV = """
#include <stdlib.h>
static char *dup(char *s)
{
	int n = 0;
	char *d;
	while (s[n]) n++;
	d = malloc(n + 1);
	if (!d) return (0);
	while (n >= 0) { d[n] = s[n]; n--; }
	return (d);
}
char **copia_argv(char **argv)
{
	int n = 0;
	int i = -1;
	char **c;
	GUARDA
	while (argv[n]) n++;
	c = malloc((n + 1) * sizeof(*c));
	if (!c) return (0);
	while (++i < n)
	{
		c[i] = dup(argv[i]);
		if (!c[i])
		{
			while (i-- > 0) free(c[i]);
			free(c);
			return (0);
		}
	}
	c[n] = 0;
	return (c);
}
"""

SPLIT = """
#include <stdlib.h>
char **split_espacos(const char *s)
{
	int n = 0;
	int t;
	int i = 0;
	char **c;
	GUARDA
	while (s[i]) i++;
	c = malloc((i / 2 + 2) * sizeof(*c));
	if (!c) return (0);
	while (*s)
	{
		if (*s == ' ') { s++; continue ; }
		t = 0;
		while (s[t] && s[t] != ' ') t++;
		c[n] = malloc(t + 1);
		if (!c[n])
		{
			while (n-- > 0) free(c[n]);
			free(c);
			return (0);
		}
		c[n][t] = 0;
		i = -1;
		while (++i < t) c[n][i] = s[i];
		n++;
		s += t;
	}
	c[n] = 0;
	return (c);
}
"""

CRESCE = """
#include <stdlib.h>
int *cresce_array(int *tab, int n, int valor)
{
	int *novo;
	int i = n;
	GUARDA
	novo = malloc((n + 1) * sizeof(int));
	if (!novo) return (0);
	novo[n] = valor;
	while (i-- > 0) novo[i] = tab[i];
	free(tab);
	return (novo);
}
"""

MATRIZ = """
#include <stdlib.h>
void liberta_matriz(int **m, int linhas)
{
	GUARDA_M
	while (linhas-- > 0) free(m[linhas]);
	free(m);
}
int **cria_matriz(int linhas, int colunas)
{
	int **m;
	int i = 0;
	int j;
	GUARDA_N
	m = malloc(linhas * sizeof(*m));
	if (!m) return (0);
	while (i < linhas)
	{
		m[i] = malloc(colunas * sizeof(int));
		if (!m[i]) { liberta_matriz(m, i); return (0); }
		j = colunas;
		while (j-- > 0) m[i][j] = 0;
		i++;
	}
	return (m);
}
"""

JUNTA = """
#include <stdlib.h>
#include <unistd.h>
int main(int ac, char **av)
{
	int n = 0;
	int i = 0;
	int j;
	char *s;
	while (++i < ac) { j = 0; while (av[i][j]) j++; n += j + 1; }
	s = malloc(n + 1);
	if (!s) return (1);
	n = 0;
	i = 0;
	while (++i < ac)
	{
		if (SEPARA) s[n++] = ' ';
		j = 0;
		while (av[i][j]) s[n++] = av[i][j++];
	}
	s[n++] = '\\n';
	write(1, s, n);
	free(s);
	return (0);
}
"""

REMOVE = LISTA + """
int remove_primeiro(t_list **lst)
{
	t_list *no;
	GUARDA
	no = *lst;
	if (no == NULL) return (0);
	*lst = no->next;
	free(no->content);
	free(no);
	return (1);
}
"""

LIBERTA = LISTA + """
void liberta_lista(t_list **lst)
{
	t_list *no;
	GUARDA
	while (*lst)
	{
		no = *lst;
		*lst = no->next;
		free(no->content);
		free(no);
	}
}
"""

CONTADOR = """
#include "contador.h"
void conta_para(t_contador *c, const char *s)
{
	GUARDA
	for (; *s; s++)
	{
		if (*s >= '0' && *s <= '9') c->digitos += 1;
		else if ((*s | 32) >= 'a' && (*s | 32) <= 'z') c->letras += 1;
		else c->outros += 1;
	}
}
"""

ORDENA = LISTA + """
void ordena_lista(t_list **lst)
{
	t_list **p;
	t_list *a;
	t_list *b;
	int trocou = 1;
	GUARDA
	while (trocou)
	{
		trocou = 0;
		p = lst;
		while (*p && (*p)->next)
		{
			a = *p;
			b = a->next;
			if (*(int *)a->content > *(int *)b->content)
			{
				a->next = b->next;
				b->next = a;
				*p = b;
				trocou = 1;
			}
			p = &(*p)->next;
		}
	}
}
"""

INVERTE = """
#include <unistd.h>
void inverte_recursivo(const char *s)
{
	GUARDA
	if (*s)
	{
		inverte_recursivo(&s[1]);
		write(1, s, 1);
	}
}
"""

PALINDROMO = """
static const char *fim(const char *s) { return (*s ? fim(s + 1) : s); }
static int iguais(const char *a, const char *b)
{
	return (a >= b || (*a == *b && iguais(a + 1, b - 1)));
}
int palindromo_recursivo(const char *s)
{
	GUARDA
	return (*s == 0 || iguais(s, fim(s) - 1));
}
"""

PRIMO = """
int is_prime(int n)
{
	int d = 2;
	if (n < 2) return (0);
	while (LIMITE) { if (n % d == 0) return (0); d++; }
	return (1);
}
"""

COLLATZ = """
int collatz_steps(int n)
{
	TIPO v = n;
	int p = 0;
	if (n < 1) return (-1);
	while (v > 1) { v = v % 2 ? 3 * v + 1 : v / 2; p++; }
	return (p);
}
"""

LE_LINHAS = """
#include <fcntl.h>
#include <unistd.h>
static void nbr(int n)
{
	if (n > 9) nbr(n / 10);
	write(1, &"0123456789"[n % 10], 1);
}
int main(void)
{
	char b[4];
	char antes = '\\n';
	int linha = 0;
	int n;
	int i;
	int fd = open("dados.txt", O_RDONLY);
	if (fd == -1) return (1);
	while ((n = read(fd, b, 4)) > 0)
	{
		i = -1;
		while (++i < n)
		{
			if (antes == '\\n') { nbr(++linha); write(1, ": ", 2); }
			write(1, b + i, 1);
			antes = b[i];
		}
	}
	FIM
	close(fd);
	return (0);
}
"""

PARSE = """
#include <stdlib.h>
static char *corta(const char *s, int n)
{
	char *d = malloc(n + 1);
	if (!d) return (0);
	d[n] = 0;
	while (n-- > 0) d[n] = s[n];
	return (d);
}
int parse_par(const char *s, char **chave, char **valor)
{
	int i = 0;
	int f;
	while (s[i] && s[i] != '=') i++;
	if (SEM_PAR) return (0);
	f = i + 1;
	while (s[f]) f++;
	*chave = corta(s, i);
	if (!*chave) return (0);
	*valor = corta(s + i + 1, f - i - 1);
	if (*valor) return (1);
	free(*chave);
	return (0);
}
"""

STRCMP = """
int ft_strcmp(char *s1, char *s2)
{
	while (*s1 && *s1 == *s2) { s1++; s2++; }
	if (*s1 == *s2) return (0);
	return (SINAL);
}
"""


def _arrays(nome: str, sem_elementos: str, resto: str) -> tuple[str, str]:
    """The function with the guard the statement asks for, and with half of it."""
    texto = "%s\n{\n\tint i = 0;\n\tif (%s) %s\n%s}\n"
    return (texto % (nome, VAZIO, sem_elementos, resto),
            texto % (nome, "n < 1", sem_elementos, resto))


def _par(codigo: str, marca: str, certo: str, errado: str) -> tuple[str, str]:
    assert marca in codigo
    return codigo.replace(marca, certo), codigo.replace(marca, errado)


ARRAY_VAZIO = ("Se `tab` for `NULL`, ou `n` for menor ou igual a zero,",
               "If `tab` is `NULL`, or `n` is less than or equal to zero,")
LST_NULO = ("se `lst` for `NULL`", "if `lst` is `NULL`")
NADA = ("Se `lst` for `NULL`, nao faz nada.", "If `lst` is `NULL`, it does nothing.")

#: id, (right answer, usual mistake), what the statement says in pt and in en.
#: With no sentence, the fix is in the test program.
CASOS = [
    ("014-min_and_max", _arrays(
        "void min_and_max(int *tab, int n, int *min, int *max)",
        "{ *min = 0; *max = 0; return ; }",
        "\t*min = *tab;\n\t*max = *tab;\n\twhile (++i < n)\n\t{\n"
        "\t\tif (*max < tab[i]) *max = tab[i];\n"
        "\t\tif (*min > tab[i]) *min = tab[i];\n\t}\n"), ARRAY_VAZIO),
    ("014-count_in_array", _arrays(
        "int count_in_array(int *tab, int n, int valor)", "return (0);",
        "\tint c = 0;\n\tfor (; i < n; i++) c += tab[i] == valor;\n"
        "\treturn (c);\n"), ARRAY_VAZIO),
    ("014-max_in_array", _arrays(
        "int max_in_array(int *tab, int n)", "return (0);",
        "\tint m = *tab;\n\tfor (; i < n; i++) m = tab[i] > m ? tab[i] : m;\n"
        "\treturn (m);\n"), ARRAY_VAZIO),
    ("014-array_is_sorted", _arrays(
        "int array_is_sorted(int *tab, int n)", "return (1);",
        "\tfor (; i + 1 < n; i++) if (tab[i] > tab[i + 1]) return (0);\n"
        "\treturn (1);\n"),
     ("Se `tab` for `NULL`, devolve 1.", "If `tab` is `NULL`, return 1.")),
    ("015-copia_argv", _par(COPIA_ARGV, "GUARDA", "if (!argv) return (0);", ""),
     ("Se `argv` for `NULL`, devolve `NULL`.", "If `argv` is `NULL`, return `NULL`.")),
    ("015-split_espacos", _par(SPLIT, "GUARDA", "if (!s) return (0);", ""),
     ("Se `s` for `NULL`, devolve `NULL`.", "If `s` is `NULL`, return `NULL`.")),
    ("015-cresce_array", _par(CRESCE, "GUARDA", "if (n < 0) return (0);", ""),
     ("ou se `n` for negativo.", "or if `n` is negative.")),
    ("015-matriz", (
        MATRIZ.replace("GUARDA_M", "if (!m) return ;")
        .replace("GUARDA_N", "if (linhas < 1 || colunas < 1) return (0);"),
        MATRIZ.replace("GUARDA_M", "")
        .replace("GUARDA_N", "if (linhas < 1 || colunas < 1) return (0);")),
     ("se `linhas` ou `colunas` for menor ou igual a zero. "
      "A segunda nao faz nada se `m` for `NULL`.",
      "if `linhas` or `colunas` is less than or equal to zero. "
      "The second one does nothing if `m` is `NULL`.")),
    ("015-junta_argv", _par(JUNTA, "SEPARA", "i > 1", "1"),
     ("Allowed functions: malloc, free, write",) * 2),
    ("016-remove_primeiro",
     _par(REMOVE, "GUARDA", "if (!lst) return (0);", ""), LST_NULO),
    ("016-liberta_lista",
     _par(LIBERTA, "GUARDA", "if (!lst) return ;", ""), LST_NULO),
    ("016-struct_contador",
     _par(CONTADOR, "GUARDA", "if (!c || !s) return ;", ""),
     ("Se `c` ou `s` for `NULL`, nao faz nada.",
      "If `c` or `s` is `NULL`, it does nothing.")),
    ("016-ordena_lista",
     _par(ORDENA, "GUARDA", "if (!lst) return ;", ""), NADA),
    ("017-inverte_recursivo", _par(INVERTE, "GUARDA", "if (!s) return ;", ""),
     ("Se `s` for `NULL`, nao imprime nada.", "If `s` is `NULL`, it prints nothing.")),
    ("017-palindromo_recursivo",
     _par(PALINDROMO, "GUARDA", "if (!s) return (0);", ""),
     ("Se `s` for `NULL`, devolve 0.", "If `s` is `NULL`, return 0.")),
    ("012-is_prime", _par(PRIMO, "LIMITE", "d <= n / d", "d < n"),
     ("O maior `int`, 2147483647, tambem e testado:",
      "The largest `int`, 2147483647, is tested too:")),
    ("012-collatz_steps", _par(COLLATZ, "TIPO", "long long", "int"),
     ("os valores pelo caminho podem nao caber.",
      "the values along the way may not.")),
    ("018-le_ate_newline",
     _par(LE_LINHAS, "FIM", "if (antes != '\\n') write(1, \"\\n\", 1);", ""),
     ("imprime-se com a mudanca de linha que lhe falta.",
      "is printed with the newline it is missing.")),
    ("018-parse_par", _par(PARSE, "SEM_PAR", "!i || !s[i]", "!s[i]"),
     ("Allowed functions: malloc, free",) * 2),
    ("018-contador_static", _par(
        "int quantas_vezes(void)\n{\n\tTIPO n = 1;\n\treturn (n++);\n}\n",
        "TIPO", "static int", "int"), None),
    ("018-id_unico", _par(
        "static int g_id = 100;\nint proximo_id(void) { return (g_id++); }\n"
        "void reinicia_ids(void) { REINICIA }\n",
        "REINICIA", "g_id = 100;", ""), None),
    ("021-ft_strcmp", _par(
        STRCMP, "SINAL", "*s1 > *s2 ? 1 : -1", "*s1 < *s2 ? 1 : -1"), None),
]


@pytest.mark.parametrize("nome, respostas, dito", CASOS, ids=[c[0] for c in CASOS])
def test_o_enunciado_chega_para_acertar(nome, respostas, dito):
    exercicio = PACK[f"exame/{nome}"]
    certa, errada = respostas

    report = CRunner(exercicio).check(certa)
    assert report.resolvido and report.total_cases, [
        (f.title, f.evidence) for f in report.findings]

    if dito:
        for lingua, frase in zip(("pt", "en"), dito, strict=True):
            texto = traducao.localiza(exercicio, lingua).statement
            assert frase in " ".join(texto.split()), (lingua, frase)
    assert not ORDEM_POR_DECIDIR.search(exercicio.given.get("main.c", ""))

    #: Two of the mistakes only show up as «did not finish»: no need for 10 s.
    depressa = dataclasses.replace(exercicio, cases=tuple(
        dataclasses.replace(c, timeout=2.0) for c in exercicio.cases))
    assert not CRunner(depressa).check(errada).resolvido
