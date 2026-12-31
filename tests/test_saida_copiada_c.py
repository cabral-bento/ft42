"""C: who copies the output the student sees fails, and right code still passes.

`tools/saida_copiada_c.tsv` has one line for each exercise, written by the script
of the same name. Here is the proof of the ones that were closed: right code
written in an unusual way passes with the second `main.c` and the new cases, and
the copy does not. The copy passes when only the old cases are left.
"""

from __future__ import annotations

import platform
import sys
from dataclasses import replace
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "tools")]

import saida_copiada  # noqa: E402
import saida_copiada_c  # noqa: E402

from ft42.core import jail, runner  # noqa: E402
from ft42.core.cex import CRunner  # noqa: E402
from ft42.core.cpack import load_c_pack  # noqa: E402

TUDO = {e.id.removeprefix("exame/"): e for e in load_c_pack()}

pytestmark = pytest.mark.skipif(
    not runner.tool_available("cc"), reason="sem compilador de C")

precisa_da_copia = pytest.mark.skipif(
    platform.machine() != "x86_64" or not jail.available().is_real,
    reason="the copy needs x86-64 and bwrap")

#: exercise: a right answer that few would write.
CERTAS = {
    "011-ft_putchar": """
#include <unistd.h>
void ft_putchar(char c) { char v[2] = {c, 0}; (void)!write(1, v, 1); }
""",
    "011-is_negative": """
#include <unistd.h>
void ft_is_negative(int n) { (void)!write(1, &"PN"[n < 0], 1); }
""",
    "011-ft_putnbr": """
#include <unistd.h>
void ft_putnbr(int n)
{
    char b[12];
    int i = 12, m = n;
    do { b[--i] = '0' + (m % 10 < 0 ? -(m % 10) : m % 10); m /= 10; } while (m);
    if (n < 0) b[--i] = '-';
    (void)!write(1, b + i, 12 - i);
}
""",
    "012-min_of_three": """
int min_of_three(int a, int b, int c)
{ return a < b ? (a < c ? a : c) : (b < c ? b : c); }
""",
    "012-abs_value": """
long abs_value(int n) { return n < 0 ? -1L * n : n; }
""",
    "012-sum_to_n": """
int sum_to_n(int n) { return n < 1 ? 0 : (int)((long)n * (n + 1L) / 2); }
""",
    "012-factorial": """
int factorial(int n)
{
    int r = n >= 0;
    for (; n > 1; n--) r *= n;
    return r;
}
""",
    "012-power": """
int power(int base, int expoente)
{
    if (expoente <= 0) return expoente == 0;
    return base * power(base, expoente - 1);
}
""",
    "012-count_digits": """
int count_digits(int n) { return n / 10 ? 1 + count_digits(n / 10) : 1; }
""",
    "012-sum_digits": """
int sum_digits(int n)
{
    int s = 0;
    for (; n; n /= 10) s += n % 10;
    return s < 0 ? -s : s;
}
""",
    "012-reverse_number": """
int reverse_number(int n)
{
    int r = 0;
    for (; n; n /= 10) r = r * 10 + n % 10;
    return r;
}
""",
    "012-is_prime": """
int is_prime(int n)
{
    if (n < 4) return n > 1;
    if (n % 2 == 0 || n % 3 == 0) return 0;
    for (int d = 5; d <= n / d; d += 6)
        if (n % d == 0 || n % (d + 2) == 0) return 0;
    return 1;
}
""",
    "012-collatz_steps": """
static int passos(long n)
{ return n == 1 ? 0 : 1 + passos(n & 1 ? 3 * n + 1 : n >> 1); }
int collatz_steps(int n) { return n < 1 ? -1 : passos(n); }
""",
    "013-ft_str_is_numeric": """
int ft_str_is_numeric(char *str)
{
    while (*str >= '0' && *str <= '9') str++;
    return !*str;
}
""",
    "013-ft_str_is_alpha": """
int ft_str_is_alpha(char *str)
{
    for (; *str; str++)
        if ((*str | 32) < 'a' || (*str | 32) > 'z') return 0;
    return 1;
}
""",
    "013-ft_strupcase": """
char *ft_strupcase(char *str)
{
    for (char *p = str; *p; p++) *p -= 32 * (*p >= 'a' && *p <= 'z');
    return str;
}
""",
    "013-ft_strlowcase": """
char *ft_strlowcase(char *str)
{
    if (*str >= 'A' && *str <= 'Z') *str += 32;
    if (*str) ft_strlowcase(str + 1);
    return str;
}
""",
    "013-ft_strchr": """
char *ft_strchr(char *s, int c)
{
    do if (*s == (char)c) return s; while (*s++);
    return 0;
}
""",
    "013-ft_strncmp": """
int ft_strncmp(char *s1, char *s2, unsigned int n)
{
    unsigned char *a = (unsigned char *)s1, *b = (unsigned char *)s2;
    for (; n && *a && *a == *b; n--) { a++; b++; }
    return n ? *a - *b : 0;
}
""",
    "013-ft_strncpy": """
char *ft_strncpy(char *dest, char *src, unsigned int n)
{
    for (unsigned int i = 0; i < n; i++) { dest[i] = *src; src += *src != 0; }
    return dest;
}
""",
    "013-ft_strcat": """
char *ft_strcat(char *dest, char *src)
{
    char *p = dest;
    while (*p) p++;
    while ((*p++ = *src++)) ;
    return dest;
}
""",
    "013-is_palindrome": """
int is_palindrome(char *str)
{
    char *f = str;
    while (*f) f++;
    while (f > str) if (*str++ != *--f) return 0;
    return 1;
}
""",
    "013-ft_strstr": """
static int comeca(char *a, char *b)
{ return !*b || (*a == *b && comeca(a + 1, b + 1)); }
char *ft_strstr(char *str, char *to_find)
{
    if (comeca(str, to_find)) return str;
    return *str ? ft_strstr(str + 1, to_find) : 0;
}
""",
    "013-ft_strcapitalize": """
char *ft_strcapitalize(char *str)
{
    char antes = ' ';
    for (char *p = str; *p; p++)
    {
        int letra = (*p | 32) >= 'a' && (*p | 32) <= 'z';
        int meio = ((antes | 32) >= 'a' && (antes | 32) <= 'z')
            || (antes >= '0' && antes <= '9');
        if (letra) *p = meio ? *p | 32 : *p & ~32;
        antes = *p;
    }
    return str;
}
""",
    "014-sum_array": """
int sum_array(int *tab, int n)
{ return !tab || n <= 0 ? 0 : tab[n - 1] + sum_array(tab, n - 1); }
""",
    "014-count_in_array": """
int count_in_array(int *tab, int n, int valor)
{
    int c = 0;
    while (tab && n-- > 0) c += *tab++ == valor;
    return c;
}
""",
    "014-max_in_array": """
int max_in_array(int *tab, int n)
{
    if (!tab || n <= 0) return 0;
    while (--n) if (tab[n] >= *tab) return max_in_array(tab + 1, n);
    return *tab;
}
""",
    "014-array_is_sorted": """
int array_is_sorted(int *tab, int n)
{
    while (tab && n-- > 1) if (tab[n] < tab[n - 1]) return 0;
    return 1;
}
""",
    "014-reverse_array": """
void reverse_array(int *tab, int n)
{
    if (n < 2) return;
    int t = *tab;
    *tab = tab[n - 1];
    tab[n - 1] = t;
    reverse_array(tab + 1, n - 2);
}
""",
    "014-shift_left": """
void shift_left(int *tab, int n)
{
    for (int i = 0; i + 1 < n; i++)
    { int t = tab[i]; tab[i] = tab[i + 1]; tab[i + 1] = t; }
}
""",
    "014-ft_div_mod": """
void ft_div_mod(int a, int b, int *div, int *mod)
{ *mod = a - (*div = a / b) * b; }
""",
    "014-ft_ultimate_div_mod": """
void ft_ultimate_div_mod(int *a, int *b)
{ int v[2] = {*a / *b, *a % *b}; *a = v[0]; *b = v[1]; }
""",
    "014-rotate_three": """
static void troca(int *x, int *y) { int t = *x; *x = *y; *y = t; }
void rotate_three(int *a, int *b, int *c) { troca(a, b); troca(a, c); }
""",
    "014-min_and_max": """
void min_and_max(int *tab, int n, int *min, int *max)
{
    *min = *max = tab && n > 0 ? *tab : 0;
    while (tab && n-- > 0)
    {
        *min = tab[n] < *min ? tab[n] : *min;
        *max = tab[n] > *max ? tab[n] : *max;
    }
}
""",
    "014-swap_pointers": """
void swap_pointers(char **a, char **b)
{ char *v[2] = {*b, *a}; *a = v[0]; *b = v[1]; }
""",
    "014-strlen_ptr": """
int strlen_ptr(char *s) { return s && *s ? 1 + strlen_ptr(s + 1) : 0; }
""",
    "015-tabela_quadrados": """
#include <stdlib.h>
int *tabela_quadrados(int n)
{
    int *t = n < 1 ? NULL : malloc(n * sizeof *t);
    for (int i = 0, q = 1; t && i < n; q += 2 * ++i + 1) t[i] = q;
    return t;
}
""",
    "015-arrdup": """
#include <stdlib.h>
int *arrdup(int *tab, int n)
{
    int *t = tab && n > 0 ? malloc(n * sizeof *t) : NULL;
    while (t && n--) t[n] = tab[n];
    return t;
}
""",
    "015-primeiros_n": """
#include <stdlib.h>
int *primeiros_n(int *tab, int n, int quantos, int *copiados)
{
    int leva = quantos < n ? quantos : n, *t;
    *copiados = 0;
    if (!tab || leva <= 0 || !(t = malloc(leva * sizeof *t))) return NULL;
    while (*copiados < leva) { t[*copiados] = tab[*copiados]; ++*copiados; }
    return t;
}
""",
    "015-ft_strndup": """
#include <stdlib.h>
char *ft_strndup(const char *s, size_t n)
{
    size_t c = 0;
    if (!s) return NULL;
    while (c < n && s[c]) c++;
    char *p = malloc(c + 1);
    if (p) for (p[c] = 0; c--;) p[c] = s[c];
    return p;
}
""",
    "015-inverte_novo": """
#include <stdlib.h>
char *inverte_novo(const char *s)
{
    size_t n = 0;
    if (!s) return NULL;
    while (s[n]) n++;
    char *p = malloc(n + 1);
    if (!p) return NULL;
    p += n;
    for (*p = 0; *s; s++) *--p = *s;
    return p;
}
""",
    "015-repete_str": """
#include <stdlib.h>
char *repete_str(const char *s, int n)
{
    size_t c = 0, i = 0;
    if (!s || n < 0) return NULL;
    while (s[c]) c++;
    char *p = malloc(c * n + 1);
    if (!p) return NULL;
    for (; i < c * n; i++) p[i] = s[i % c];
    p[i] = 0;
    return p;
}
""",
    "015-join3": """
#include <stdlib.h>
static char *junta(const char *a, const char *b)
{
    size_t n = 0, i = 0;
    while (a && a[n]) n++;
    while (b && b[i]) i++;
    char *p = malloc(n + i + 1), *q = p;
    if (!p) return NULL;
    while (a && *a) *q++ = *a++;
    while (b && *b) *q++ = *b++;
    *q = 0;
    return p;
}
char *join3(const char *a, const char *b, const char *c)
{
    char *ab = junta(a, b), *p = ab ? junta(ab, c) : NULL;
    free(ab);
    return p;
}
""",
    "015-ft_calloc": """
#include <stdlib.h>
void *ft_calloc(size_t count, size_t size)
{
    size_t n = count * size;
    if (size && n / size != count) return NULL;
    char *p = malloc(n + !n);
    while (p && n) p[--n] = 0;
    return p;
}
""",
    "015-trim_novo": """
#include <stdlib.h>
char *trim_novo(const char *s)
{
    size_t fim = 0;
    if (!s) return NULL;
    while (*s == ' ' || *s == '\\t') s++;
    for (size_t i = 0; s[i]; i++) if (s[i] != ' ' && s[i] != '\\t') fim = i + 1;
    char *p = malloc(fim + 1);
    if (p) for (p[fim] = 0; fim--;) p[fim] = s[fim];
    return p;
}
""",
    "015-cresce_array": """
#include <stdlib.h>
int *cresce_array(int *tab, int n, int valor)
{
    int *t = n < 0 ? NULL : malloc((n + 1) * sizeof *t);
    if (!t) return NULL;
    for (t[n] = valor; n--;) t[n] = tab[n];
    free(tab);
    return t;
}
""",
    "015-sem_fuga_no_erro": """
#include <stdlib.h>
int tres_blocos(char **blocos, size_t tamanho)
{
    for (int i = 0; i < 3; i++) blocos[i] = tamanho ? malloc(tamanho) : NULL;
    if (blocos[0] && blocos[1] && blocos[2]) return 1;
    for (int i = 0; i < 3; i++) { free(blocos[i]); blocos[i] = NULL; }
    return 0;
}
""",
    "015-liberta_tab": """
#include <stdlib.h>
static void resto(char **p) { if (*p) { resto(p + 1); free(*p); } }
void liberta_tab(char **tab) { if (tab) resto(tab); free(tab); }
""",
    "015-copia_argv": """
#include <stdlib.h>
char **copia_argv(char **argv)
{
    size_t n = 0, c;
    if (!argv) return NULL;
    while (argv[n]) n++;
    char **t = malloc((n + 1) * sizeof *t);
    if (!t) return NULL;
    t[n] = NULL;
    for (size_t i = 0; i < n; i++)
    {
        for (c = 0; argv[i][c]; c++) ;
        if (!(t[i] = malloc(c + 1)))
        {
            while (i) free(t[--i]);
            free(t);
            return NULL;
        }
        do t[i][c] = argv[i][c]; while (c--);
    }
    return t;
}
""",
    "015-matriz": """
#include <stdlib.h>
void liberta_matriz(int **m, int linhas)
{
    while (m && linhas > 0) free(m[--linhas]);
    free(m);
}
int **cria_matriz(int linhas, int colunas)
{
    if (linhas <= 0 || colunas <= 0) return NULL;
    int **m = malloc(linhas * sizeof *m);
    for (int i = 0; m && i < linhas; i++)
    {
        if (!(m[i] = malloc(colunas * sizeof **m)))
        { liberta_matriz(m, i); return NULL; }
        for (int j = colunas; j--;) m[i][j] = 0;
    }
    return m;
}
""",
    "015-split_espacos": """
#include <stdlib.h>
static char **resto(const char *s, size_t n)
{
    size_t c = 0;
    char **t;
    while (*s == ' ') s++;
    if (!*s) { t = malloc((n + 1) * sizeof *t); if (t) t[n] = NULL; return t; }
    while (s[c] && s[c] != ' ') c++;
    char *p = malloc(c + 1);
    if (!p) return NULL;
    t = resto(s + c, n + 1);
    if (!t) { free(p); return NULL; }
    for (p[c] = 0; c--;) p[c] = s[c];
    t[n] = p;
    return t;
}
char **split_espacos(const char *s) { return s ? resto(s, 0) : NULL; }
""",
    "016-ponto_soma": """
#include "ponto.h"
t_ponto ponto_soma(t_ponto a, t_ponto b)
{ a.x += b.x; a.y += b.y; return a; }
""",
    "016-struct_contador": """
#include "contador.h"
void conta_para(t_contador *c, const char *s)
{
    for (; c && s && *s; s++)
        ++*(*s >= '0' && *s <= '9' ? &c->digitos
            : (*s | 32) >= 'a' && (*s | 32) <= 'z' ? &c->letras : &c->outros);
}
""",
    "016-struct_pilha": """
#include "pilha.h"
int empurra(t_pilha *p, int valor)
{ return p->tamanho < 16 ? (p->valores[p->tamanho++] = valor, 1) : 0; }
int topo(t_pilha *p) { return p->tamanho ? p->valores[p->tamanho - 1] : 0; }
int tira(t_pilha *p, int *fora)
{ return p->tamanho ? (*fora = topo(p), p->tamanho--, 1) : 0; }
""",
    "016-cria_no": """
#include <stdlib.h>
#include "lista.h"
t_list *cria_no(void *content)
{
    t_list *no = malloc(sizeof *no);
    if (no) *no = (t_list){content, NULL};
    return no;
}
""",
    "016-conta_nos": """
#include "lista.h"
int conta_nos(t_list *lst) { return lst ? 1 + conta_nos(lst->next) : 0; }
""",
    "016-ultimo_no": """
#include "lista.h"
t_list *ultimo_no(t_list *lst)
{ return lst && lst->next ? ultimo_no(lst->next) : lst; }
""",
    "016-soma_lista": """
#include "lista.h"
int soma_lista(t_list *lst)
{
    if (!lst) return 0;
    return (lst->content ? *(int *)lst->content : 0) + soma_lista(lst->next);
}
""",
    "016-procura_na_lista": """
#include "lista.h"
t_list *procura_na_lista(t_list *lst, int valor)
{
    return !lst || *(int *)lst->content == valor
        ? lst : procura_na_lista(lst->next, valor);
}
""",
    "016-acrescenta_a_frente": """
#include "lista.h"
void acrescenta_a_frente(t_list **lst, t_list *novo)
{ if (lst && novo) *lst = (novo->next = *lst, novo); }
""",
    "016-acrescenta_ao_fim": """
#include "lista.h"
void acrescenta_ao_fim(t_list **lst, t_list *novo)
{ while (*lst) lst = &(*lst)->next; *lst = novo; }
""",
    "016-remove_primeiro": """
#include <stdlib.h>
#include "lista.h"
int remove_primeiro(t_list **lst)
{
    if (!lst || !*lst) return 0;
    t_list no = **lst;
    free(no.content);
    free(*lst);
    *lst = no.next;
    return 1;
}
""",
    "016-liberta_lista": """
#include <stdlib.h>
#include "lista.h"
void liberta_lista(t_list **lst)
{
    if (!lst || !*lst) return;
    liberta_lista(&(*lst)->next);
    free((*lst)->content);
    free(*lst);
    *lst = NULL;
}
""",
    "016-lista_para_array": """
#include <stdlib.h>
#include "lista.h"
int *lista_para_array(t_list *lst, int *quantos)
{
    int n = 0, *t = NULL;
    for (t_list *p = lst; p; p = p->next) n++;
    if (n) t = malloc(n * sizeof *t);
    *quantos = t ? n : 0;
    for (int *p = t; t && lst; lst = lst->next) *p++ = *(int *)lst->content;
    return t;
}
""",
    "016-inverte_lista": """
#include "lista.h"
t_list *inverte_lista(t_list *lst)
{
    if (!lst || !lst->next) return lst;
    t_list *cabeca = inverte_lista(lst->next);
    lst->next->next = lst;
    lst->next = 0;
    return cabeca;
}
""",
    "016-ordena_lista": """
#include "lista.h"
void ordena_lista(t_list **lst)
{
    if (!lst || !*lst) return;
    t_list **menor = lst;
    for (t_list **p = lst; *p; p = &(*p)->next)
        if (*(int *)(*p)->content < *(int *)(*menor)->content) menor = p;
    t_list *no = *menor;
    *menor = no->next;
    ordena_lista(lst);
    no->next = *lst;
    *lst = no;
}
""",
    "017-potencia_recursiva": """
int potencia_recursiva(int base, int expoente)
{
    if (expoente <= 0) return expoente == 0;
    int m = potencia_recursiva(base, expoente / 2);
    return expoente % 2 ? m * m * base : m * m;
}
""",
    "017-fibonacci_recursivo": """
static int anda(int n, int a, int b) { return n ? anda(n - 1, b, a + b) : a; }
int fibonacci_recursivo(int n) { return n < 0 ? -1 : anda(n, 0, 1); }
""",
    "017-mdc_recursivo": """
int mdc_recursivo(int a, int b)
{ return a < 0 || b < 0 ? 0 : b ? mdc_recursivo(b, a % b) : a; }
""",
    "017-aplica_a_cada": """
void aplica_a_cada(int *tab, int n, int (*f)(int))
{
    if (!tab || !f || n <= 0) return;
    aplica_a_cada(tab, n - 1, f);
    tab[n - 1] = (*f)(tab[n - 1]);
}
""",
    "017-conta_se": """
int conta_se(int *tab, int n, int (*teste)(int))
{
    return tab && teste && n > 0
        ? !!teste(*tab) + conta_se(tab + 1, n - 1, teste) : 0;
}
""",
    "017-palindromo_recursivo": """
static const char *fim(const char *s) { return *s ? fim(s + 1) : s; }
static int iguais(const char *a, const char *b)
{ return a >= b || (*a == *b && iguais(a + 1, b - 1)); }
int palindromo_recursivo(const char *s)
{ return s && (!*s || iguais(s, fim(s) - 1)); }
""",
    "017-torres_hanoi": """
int torres_hanoi(int n)
{ return n < 1 ? 0 : torres_hanoi(n - 1) + 1 + torres_hanoi(n - 1); }
""",
    "017-mapeia_str": """
#include <stdlib.h>
char *mapeia_str(const char *s, char (*f)(unsigned int, char))
{
    unsigned int n = 0;
    if (!s || !f) return NULL;
    while (s[n]) n++;
    char *p = malloc(n + 1);
    if (p) for (p[n] = 0; n--;) p[n] = f(n, s[n]);
    return p;
}
""",
    "017-ordena_com_cmp": """
void ordena_com_cmp(int *tab, int n, int (*cmp)(int, int))
{
    if (!tab || !cmp) return;
    for (int i = 0; i + 1 < n;)
        if (cmp(tab[i], tab[i + 1]) > 0)
        {
            int t = tab[i];
            tab[i] = tab[i + 1];
            tab[i + 1] = t;
            i = 0;
        }
        else i++;
}
""",
    "018-contador_static": """
int quantas_vezes(void) { static int faltam = -1; return -faltam--; }
""",
    "018-lembra_ultimo": """
int mudou(char c)
{
    static int antes = 1000;
    int r = antes != c;
    antes = c;
    return r;
}
""",
    "018-parse_int": """
int parse_int(const char *s, int *fora)
{
    int menos = *s == '-', v = 0;
    s += menos || *s == '+';
    if (!*s) return 0;
    for (; *s; s++)
    {
        if (*s < '0' || *s > '9') return 0;
        v = v * 10 + (menos ? '0' - *s : *s - '0');
    }
    *fora = v;
    return 1;
}
""",
    "018-parse_par": """
#include <stdlib.h>
int parse_par(const char *s, char **chave, char **valor)
{
    int n = 0, i = 0;
    while (s[n]) n++;
    while (s[i] && s[i] != '=') i++;
    if (!i || !s[i]) return 0;
    char *c = malloc(i + 1), *v = malloc(n - i);
    if (!c || !v) { free(c); free(v); return 0; }
    for (int k = 0; k <= i; k++) c[k] = k < i ? s[k] : 0;
    for (int k = i + 1; k <= n; k++) v[k - i - 1] = s[k];
    *chave = c;
    *valor = v;
    return 1;
}
""",
    "018-id_unico": """
static int g_dados;
int proximo_id(void) { return 100 + g_dados++; }
void reinicia_ids(void) { g_dados = 0; }
""",
    "019-abs_sem_sinal": """
unsigned int abs_sem_sinal(int n)
{ return n < 0 ? (unsigned int)-(n + 1) + 1u : (unsigned int)n; }
""",
    "019-soma_segura": """
#include <limits.h>
int soma_segura(int a, int b, int *r)
{
    if (b >= 0 ? a > INT_MAX - b : a < INT_MIN - b) return 0;
    return *r = a + b, 1;
}
""",
    "019-media_segura": """
int media_segura(int a, int b)
{
    int resto = a % 2 + b % 2, meio = a / 2 + b / 2;
    if (resto == 2 || resto == -2) return meio + resto / 2;
    if (resto == 1 && meio < 0) return meio + 1;
    if (resto == -1 && meio > 0) return meio - 1;
    return meio;
}
""",
    "019-mul_cabe": """
#include <stddef.h>
int mul_cabe(size_t a, size_t b) { return !b || a * b / b == a; }
""",
    "019-obtem": """
#include <stddef.h>
int obtem(const int *tab, size_t tamanho, long i, int *fora)
{ return tab && (size_t)i < tamanho ? (*fora = *(tab + i), 1) : 0; }
""",
    "019-ft_memmove": """
#include <stddef.h>
void *ft_memmove(void *dst, const void *src, size_t n)
{
    const char *s = src;
    char *d = dst;
    if (!n) return dst;
    char c = *s;
    ft_memmove(d + 1, s + 1, n - 1);
    *d = c;
    return dst;
}
""",
    "019-ft_strnlen": """
#include <stddef.h>
size_t ft_strnlen(const char *s, size_t max)
{ return max && *s ? 1 + ft_strnlen(s + 1, max - 1) : 0; }
""",
    "019-ft_strlcpy": """
#include <stddef.h>
size_t ft_strlcpy(char *dst, const char *src, size_t size)
{
    size_t n = 0, i = 0;
    while (src[n]) n++;
    for (; i + 1 < size && src[i]; i++) dst[i] = src[i];
    while (i < size) dst[i++] = 0;
    return n;
}
""",
    "019-ft_strlcat": """
#include <stddef.h>
size_t ft_strlcat(char *dst, const char *src, size_t size)
{
    size_t d = 0, n = 0;
    while (d < size && dst[d]) d++;
    for (; src[n]; n++)
        if (d + n + 1 < size) { dst[d + n] = src[n]; dst[d + n + 1] = 0; }
    return d + n;
}
""",
    "019-parse_int_seguro": """
#include <limits.h>
int parse_int_seguro(const char *s, int *fora)
{
    int menos = *s == '-', v = 0;
    s += menos || *s == '+';
    if (!*s) return 0;
    for (; *s; s++)
    {
        int d = *s - '0';
        if (d < 0 || d > 9 || v < (INT_MIN + d) / 10) return 0;
        v = v * 10 - d;
    }
    if (!menos && v == INT_MIN) return 0;
    *fora = menos ? v : -v;
    return 1;
}
""",
    "019-itoa_buf": """
#include <stddef.h>
int itoa_buf(int n, char *buf, size_t size)
{
    char t[12];
    int c = 0, m = n;
    do { t[c++] = '0' + (n < 0 ? -(m % 10) : m % 10); m /= 10; } while (m);
    if (n < 0) t[c++] = '-';
    if (size) *buf = 0;
    if ((size_t)c >= size) return -1;
    for (int i = 0; i < c; i++) buf[i] = t[c - 1 - i];
    buf[c] = 0;
    return c;
}
""",
    "020-ft_swap": """
void ft_swap(int *a, int *b) { int v[2] = {*b, *a}; *a = v[0]; *b = v[1]; }
""",
    "020-search_and_replace": """
#include <unistd.h>
int main(int ac, char **av)
{
    if (ac == 4 && av[2][0] && !av[2][1] && av[3][0] && !av[3][1])
        for (char *p = av[1]; *p; p++)
            (void)!write(1, *p == *av[2] ? av[3] : p, 1);
    return write(1, "\\n", 1) != 1;
}
""",
    "022-ft_list_size": """
#include "ft_list.h"
int ft_list_size(t_list *begin_list)
{
    int n = 0;
    for (; begin_list; begin_list = begin_list->next) n++;
    return n;
}
""",
    "022-hidenp": """
#include <unistd.h>
static int hidden(char *a, char *b)
{ return !*a || (*b && hidden(a + (*a == *b), b + 1)); }
int main(int ac, char **av)
{
    if (ac == 3) (void)!write(1, hidden(av[1], av[2]) ? "1" : "0", 1);
    return write(1, "\\n", 1) != 1;
}
""",
    "023-flood_fill": """
typedef struct s_point { int x; int y; } t_point;
void flood_fill(char **tab, t_point size, t_point begin)
{
    char c = tab[begin.y][begin.x];
    int again = 1;
    tab[begin.y][begin.x] = 'F';
    while (again)
    {
        again = 0;
        for (int y = 0; y < size.y; y++)
            for (int x = 0; x < size.x; x++)
                if (tab[y][x] == 1 || (tab[y][x] == c && (
                    (x && tab[y][x - 1] == 'F')
                    || (y && tab[y - 1][x] == 'F')
                    || (x + 1 < size.x && tab[y][x + 1] == 'F')
                    || (y + 1 < size.y && tab[y + 1][x] == 'F'))))
                { tab[y][x] = 'F'; again = 1; }
    }
}
""",
    "023-fprime": """
#include <stdio.h>
#include <stdlib.h>
static void factors(int n, int d)
{
    while (n % d && d < n) d++;
    if (d >= n) { printf("%d", n); return; }
    printf("%d*", d);
    factors(n / d, d);
}
int main(int ac, char **av)
{
    if (ac == 2) factors(atoi(av[1]), 2);
    printf("\\n");
    return 0;
}
""",
    "023-ft_list_foreach": """
#include "ft_list.h"
void ft_list_foreach(t_list *begin_list, void (*f)(void *))
{
    if (!begin_list) return;
    f(begin_list->data);
    ft_list_foreach(begin_list->next, f);
}
""",
    "023-ft_list_remove_if": """
#include <stdlib.h>
#include "ft_list.h"
void ft_list_remove_if(t_list **begin_list, void *data_ref, int (*cmp)())
{
    while (*begin_list)
        if (!cmp(data_ref, (*begin_list)->data))
        {
            t_list *dead = *begin_list;
            *begin_list = dead->next;
            free(dead);
        }
        else begin_list = &(*begin_list)->next;
}
""",
    "023-rostring": """
#include <unistd.h>
static char *word(char *s, int show)
{
    while (*s == ' ' || *s == '\\t') s++;
    for (; *s && *s != ' ' && *s != '\\t'; s++) if (show) (void)!write(1, s, 1);
    while (*s == ' ' || *s == '\\t') s++;
    return s;
}
int main(int ac, char **av)
{
    if (ac > 1)
    {
        char *s = word(av[1], 0);
        while (*s) { s = word(s, 1); (void)!write(1, " ", 1); }
        word(av[1], 1);
    }
    return write(1, "\\n", 1) != 1;
}
""",
    "023-sort_int_tab": """
void sort_int_tab(int *tab, unsigned int size)
{
    for (unsigned int i = 1; i < size; i++)
        for (unsigned int j = i; j && tab[j] < tab[j - 1]; j--)
        { int t = tab[j]; tab[j] = tab[j - 1]; tab[j - 1] = t; }
}
""",
    "023-sort_list": """
#include "list.h"
t_list *sort_list(t_list *lst, int (*cmp)(int, int))
{
    t_list *done = 0;
    while (lst)
    {
        t_list *next = lst->next, **p = &done;
        while (*p && cmp((*p)->data, lst->data)) p = &(*p)->next;
        lst->next = *p;
        *p = lst;
        lst = next;
    }
    return done;
}
""",
    "041-ft_popen": """
#include <stdlib.h>
#include <unistd.h>
int ft_popen(const char *file, char *const argv[], char type)
{
    int p[2], mine = type == 'w';
    if (!file || !argv || (type != 'r' && type != 'w') || pipe(p)) return -1;
    pid_t pid = fork();
    if (!pid)
    {
        dup2(p[!mine], !mine);
        close(p[0]);
        close(p[1]);
        execvp(file, argv);
        exit(127);
    }
    close(p[!mine]);
    if (pid < 0) { close(p[mine]); return -1; }
    return p[mine];
}
""",
    "041-picoshell": """
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>
static int run(char **cmds[], int in)
{
    int p[2] = {-1, -1}, bad = 0;
    if (cmds[1] && pipe(p)) { if (in >= 0) close(in); return 1; }
    pid_t pid = fork();
    if (!pid)
    {
        if (in >= 0) { dup2(in, 0); close(in); }
        if (cmds[1]) { dup2(p[1], 1); close(p[0]); close(p[1]); }
        execvp(cmds[0][0], cmds[0]);
        exit(1);
    }
    if (in >= 0) close(in);
    if (cmds[1]) close(p[1]);
    if (pid < 0) { if (cmds[1]) close(p[0]); return 1; }
    if (cmds[1]) bad = run(cmds + 1, p[0]);
    wait(NULL);
    return bad;
}
int picoshell(char **cmds[]) { return cmds[0] ? run(cmds, -1) : 0; }
""",
    "041-sandbox": """
#include <errno.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
static void nothing(int s) { (void)s; }
int sandbox(void (*f)(void), unsigned int timeout, bool verbose)
{
    struct sigaction sa = {.sa_handler = nothing};
    int st = 0, code;
    pid_t pid = fork();
    if (pid < 0) return -1;
    if (!pid) { f(); exit(0); }
    sigaction(SIGALRM, &sa, NULL);
    alarm(timeout);
    if (waitpid(pid, &st, 0) < 0)
    {
        kill(pid, SIGKILL);
        waitpid(pid, NULL, 0);
        if (verbose)
            printf("Bad function: timed out after %u seconds\\n", timeout);
        return 0;
    }
    alarm(0);
    code = WIFEXITED(st) ? WEXITSTATUS(st) : -1;
    if (verbose && !code) printf("Nice function!\\n");
    if (verbose && code > 0)
        printf("Bad function: exited with code %d\\n", code);
    if (verbose && code < 0)
        printf("Bad function: %s\\n", strsignal(WTERMSIG(st)));
    return !code;
}
""",
}

#: A table written by hand, as a student would: it knows what the first `main.c`
#: shows, and nothing else.
TABELAS = {
    "012-power": """
int power(int base, int expoente)
{
    static const int visto[] = {1024, 1, 1, 125, 0, -8};
    static int i;
    (void)base;
    (void)expoente;
    return visto[i++ % 6];
}
""",
    "016-soma_lista": """
#include "lista.h"
int soma_lista(t_list *lst) { return !lst ? 0 : lst->next ? 7 : -3; }
""",
    "023-sort_int_tab": """
void sort_int_tab(int *tab, unsigned int size)
{ for (unsigned int i = 0; i < size; i++) tab[i] = i + 1; }
""",
}

#: How many cases a program had before; for the functions, the ones without
#: `hidden`.
ANTES = {"020-search_and_replace": -2, "022-hidenp": -4, "023-fprime": -3,
         "023-rostring": -2}


def _so_os_de_antes(nome: str):
    e = TUDO[nome]
    if nome in ANTES:
        return replace(e, cases=e.cases[:ANTES[nome]])
    return replace(e, hidden_main="",
                   cases=tuple(c for c in e.cases if not c.hidden))


def _porque(relatorio) -> str:
    return "\n".join(f"{f.title}: {f.why}\n{f.evidence}"
                     for f in relatorio.sorted_findings())


@pytest.mark.parametrize("nome", CERTAS)
def test_uma_certa_invulgar_passa(nome):
    relatorio = CRunner(TUDO[nome]).check(CERTAS[nome])
    assert relatorio.resolvido, _porque(relatorio)


@pytest.mark.parametrize("nome", TABELAS)
def test_uma_tabela_escrita_a_mao_passava_e_chumba(nome):
    antes = CRunner(_so_os_de_antes(nome)).check(TABELAS[nome])
    assert antes.resolvido, _porque(antes)
    agora = CRunner(TUDO[nome]).check(TABELAS[nome])
    assert not agora.resolvido and not agora.not_student_fault


@precisa_da_copia
@pytest.mark.parametrize("nome", ["011-ft_putnbr", "015-split_espacos",
                                  "018-id_unico", *ANTES])
def test_a_copia_passava_e_chumba(nome):
    """One of each kind; `tools/saida_copiada_c.py` runs all of them."""
    antes = _so_os_de_antes(nome)
    assert saida_copiada_c.corrige_a_copia(antes).resolvido
    agora = saida_copiada_c.corrige_a_copia(TUDO[nome])
    assert not agora.resolvido and not agora.not_student_fault


def test_a_tabela_tem_todos_e_cada_excecao_diz_porque():
    linhas = saida_copiada.le(saida_copiada_c.TABELA)
    assert linhas.pop("exercise") == saida_copiada.CABECA.split("\t")
    assert set(linhas) == {f"exame/{nome}" for nome in TUDO}
    abertos = {i for i, c in linhas.items() if c[2] == "passes"}
    assert not [i for i in abertos if not linhas[i][3]]
    assert not abertos & {f"exame/{nome}" for nome in CERTAS}


def test_os_fechados_continuam_com_a_prova_escondida():
    """The copy only runs in a few here, and the table would still say no."""
    assert not [nome for nome in CERTAS.keys() - ANTES.keys()
                if not TUDO[nome].hidden_main
                or not any(caso.hidden for caso in TUDO[nome].cases)]
