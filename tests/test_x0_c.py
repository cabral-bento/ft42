"""The four C exercises of `rank01-012-passos.toml`: right answers written in
another way pass, and typical wrong ones, the empty one, the copied outputs and
the answer to a neighbouring exercise do not."""

from __future__ import annotations

import re
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path

import pytest

import ft42
from ft42.core import idioma, runner
from ft42.core.cex import CRunner
from ft42.core.cpack import load_c_pack
from ft42.core.toml import tomllib

PACK = {e.id.removeprefix("exame/"): e for e in load_c_pack()}

pytestmark = pytest.mark.skipif(
    not runner.tool_available("cc"), reason="sem compilador de C")

DIAS, HORA = "012-dias_de_agua", "012-hora_de_chegada"
COFRES, TAMANHOS = "012-cofres", "013-tamanhos"
NOVOS = (DIAS, HORA, COFRES, TAMANHOS)


def _troca(nome: str, *pares: tuple[str, str]) -> str:
    """The reference with something changed in it."""
    codigo = PACK[nome].solution
    for velho, novo in pares:
        assert velho in codigo, (nome, velho)
        codigo = codigo.replace(velho, novo, 1)
    return codigo


CERTAS = {
    "dias: no loop at all": (DIAS, """
int dias_de_agua(int litros)
{
    return (litros <= 0 ? 0 : litros / 10 + litros % 10);
}
"""),
    "dias: recursion": (DIAS, """
int dias_de_agua(int litros)
{
    if (litros < 1)
        return 0;
    if (litros < 10)
        return 1 + dias_de_agua(litros - 1);
    return litros / 10 + dias_de_agua(litros % 10);
}
"""),
    "dias: two loops": (DIAS, """
int dias_de_agua(int litros)
{
    int d = 0;
    for (; litros > 9; litros -= 10) d++;
    for (; litros > 0; litros--) d++;
    return d;
}
"""),
    "hora: a day at a time": (HORA, """
int hora_de_chegada(int hora, int minuto, int duracao)
{
    minuto += duracao;
    while (minuto >= 60) {
        minuto -= 60;
        if (++hora == 24)
            hora = 0;
    }
    return hora * 100 + minuto;
}
"""),
    "hora: hours and minutes apart": (HORA, """
int hora_de_chegada(int h, int m, int d)
{
    int soma = m + d % 60;
    return ((h + d / 60 + soma / 60) % 24) * 100 + soma % 60;
}
"""),
    "cofres: the last function first, backwards": (COFRES, """
int abre(int codigo);
int soma_digitos(int codigo);
int quantos_abrem(int a, int b)
{
    int n = 0;
    for (int i = b; i >= a; i--)
        n += abre(i);
    return n;
}
int abre(int codigo) { return codigo && !(codigo % soma_digitos(codigo)); }
int soma_digitos(int c) { return c ? c % 10 + soma_digitos(c / 10) : 0; }
"""),
    "cofres: its own helper": (COFRES, """
static int resto(int c, int s) { return s ? c % s : 1; }
int soma_digitos(int c)
{
    int s = 0;
    do { s += c % 10; } while (c /= 10);
    return s;
}
int abre(int c)
{
    if (resto(c, soma_digitos(c)) != 0)
        return 0;
    return 1;
}
int quantos_abrem(int p, int u)
{
    int n = 0;
    for (; p <= u; p++)
        if (abre(p))
            n++;
    return n;
}
"""),
    "tamanhos: remembers whether it is inside a word": (TAMANHOS, r"""
#include <unistd.h>
void nbr(int n) { if (n > 9) nbr(n / 10); write(1, &"0123456789"[n % 10], 1); }
int main(int ac, char **av)
{
    int n = 0, ja = 0;
    char *s = ac == 2 ? av[1] : "";
    for (;; s++) {
        if (*s && *s != ' ' && *s != '\t') { n++; continue; }
        if (n) { if (ja) write(1, " ", 1); nbr(n); ja = 1; n = 0; }
        if (!*s) break;
    }
    write(1, "\n", 1);
    return 0;
}
"""),
    "tamanhos: two pointers": (TAMANHOS, r"""
#include <unistd.h>
static int branco(char c) { return c == ' ' || c == '\t'; }
static void nbr(long n) { char c = n % 10 + 48; if (n / 10) nbr(n / 10); write(1, &c, 1); }
int main(int argc, char *argv[])
{
    char *fim, *p;
    if (argc != 2) { write(1, "\n", 1); return 0; }
    p = argv[1];
    while (branco(*p)) p++;
    while (*p) {
        fim = p;
        while (*fim && !branco(*fim)) fim++;
        nbr(fim - p);
        while (branco(*fim)) fim++;
        if (*fim) write(1, " ", 1);
        p = fim;
    }
    write(1, "\n", 1);
}
"""),
}

ERRADAS = {
    "dias: 10 is not 10 or more": (DIAS, _troca(DIAS, (">= 10", "> 10"))),
    "dias: a day with nothing left": (DIAS, _troca(DIAS, ("> 0", ">= 0"))),
    "dias: two ifs, no else": (DIAS, _troca(DIAS, ("else", "if (litros < 10)"))),
    "dias: forgets the saving": (DIAS, """
int dias_de_agua(int litros) { return (litros + 9) / 10; }
"""),
    "dias: negative litres": (DIAS, """
int dias_de_agua(int litros) { return litros / 10 + litros % 10; }
"""),
    "hora: never wraps": (HORA, _troca(HORA, ("total % (24 * 60)", "total"))),
    "hora: wraps only once": (HORA, _troca(
        HORA, ("total = total % (24 * 60);",
               "if (total >= 1440)\n\t\ttotal = total - 1440;"))),
    "hora: midnight is 24": (HORA, _troca(
        HORA, ("total = total % (24 * 60);",
               "while (total > 1440)\n\t\ttotal = total - 1440;"))),
    "hora: / and % swapped": (HORA, _troca(
        HORA, ("total / 60 * 100 + total % 60",
               "total % 60 * 100 + total / 60"))),
    "hora: minutes not carried": (HORA, """
int hora_de_chegada(int h, int m, int d)
{
    return (h + d / 60) % 24 * 100 + (m + d) % 60;
}
"""),
    "cofres: divides by zero": (COFRES, _troca(
        COFRES, ("if (codigo == 0)\n\t\treturn (0);\n\t", ""))),
    "cofres: 0 opens": (COFRES, _troca(COFRES, ("return (0);", "return (1);"))),
    "cofres: the last one left out": (COFRES, _troca(
        COFRES, ("primeiro <= ultimo", "primeiro < ultimo"))),
    "cofres: forgets the first digit": (COFRES, _troca(
        COFRES, ("codigo > 0", "codigo >= 10"))),
    "cofres: only the first function": (COFRES, PACK[COFRES].solution.split(
        "int\tabre")[0]),
    "tamanhos: loses the last word": (TAMANHOS, r"""
#include <unistd.h>
static void nbr(int n) { char c = n % 10 + '0'; if (n > 9) nbr(n / 10); write(1, &c, 1); }
int main(int ac, char **av)
{
    int i = 0, n = 0, ja = 0;
    while (ac == 2 && av[1][i]) {
        if (av[1][i] != ' ' && av[1][i] != '\t') n++;
        else if (n) { if (ja) write(1, " ", 1); nbr(n); ja = 1; n = 0; }
        i++;
    }
    write(1, "\n", 1);
    return 0;
}
"""),
    "tamanhos: tabs are letters": (TAMANHOS, _troca(
        TAMANHOS, (" && str[i] != '\\t'", ""))),
    "tamanhos: a space after each number": (TAMANHOS, _troca(
        TAMANHOS, ("\t\t\tif (!primeira)\n\t\t\t\twrite(1, \" \", 1);\n", ""),
        ("escreve_nbr(tamanho);", "escreve_nbr(tamanho);\n\t\t\twrite(1, \" \", 1);"))),
    "tamanhos: two digits only": (TAMANHOS, _troca(
        TAMANHOS, ("\t\tescreve_nbr(n / 10);\n",
                   "\t{\n\t\tc = n / 10 + '0';\n\t\twrite(1, &c, 1);\n\t}\n"))),
    "tamanhos: one digit only": (TAMANHOS, _troca(
        TAMANHOS, ("if (n >= 10)\n\t\tescreve_nbr(n / 10);\n\t", ""))),
}

VAZIAS = {
    DIAS: "int dias_de_agua(int l) { (void)l; return 0; }",
    HORA: ("int hora_de_chegada(int h, int m, int d)"
           "{ (void)h; (void)m; (void)d; return 0; }"),
    COFRES: ("int soma_digitos(int c) { (void)c; return 0; }"
             "int abre(int c) { (void)c; return 0; }"
             "int quantos_abrem(int p, int u) { (void)p; (void)u; return 0; }"),
    TAMANHOS: "int main(void) { return 0; }",
}

#: What the statement shows, copied instead of worked out.
COPIADAS = {
    DIAS: """
int dias_de_agua(int l)
{
    if (l == 3) return 3;
    if (l == 10) return 1;
    if (l == 25) return 7;
    return 0;
}
""",
    HORA: """
int hora_de_chegada(int h, int m, int d)
{
    (void)m; (void)d;
    if (h == 9) return 1005;
    if (h == 8) return 805;
    return 15;
}
""",
    COFRES: """
int soma_digitos(int c) { return c == 407 ? 11 : 0; }
int abre(int c) { return c == 12; }
int quantos_abrem(int p, int u) { return p == 10 && u == 20 ? 4 : 0; }
""",
    TAMANHOS: r"""
#include <unistd.h>
int main(void) { write(1, "3 3 6\n", 6); return 0; }
""",
}

#: Exercises whose answer has the same shape. The functions are renamed to the
#: name asked for: otherwise they would fail for not linking, which proves little.
VIZINHAS = {
    DIAS: ("012-sum_to_n", "012-factorial", "012-count_digits",
           "012-sum_digits", "012-reverse_number", "012-is_prime",
           "012-abs_value", "012-collatz_steps"),
    HORA: ("012-min_of_three",),
    COFRES: ("012-is_prime", "012-count_digits", "012-reverse_number"),
    TAMANHOS: ("013-count_words", "013-print_words", "013-squeeze_spaces",
               "020-first_word", "021-last_word", "022-epur_str",
               "022-str_capitalizer", "011-count_chars"),
}


def _da_vizinha(nome: str, vizinha: str) -> str:
    codigo = PACK[vizinha].solution
    if PACK[nome].has_main:
        pedida = {DIAS: "dias_de_agua", HORA: "hora_de_chegada",
                  COFRES: "soma_digitos"}[nome]
        funcao = re.findall(r"^\w+\s+(\w+)\(", codigo, re.M)[-1]
        codigo = re.sub(rf"\b{funcao}\b", pedida, codigo)
    if nome == COFRES:
        codigo += PACK[COFRES].solution[PACK[COFRES].solution.index("int\tabre"):]
    return codigo


def _passa(nome: str, codigo: str):
    return CRunner(PACK[nome]).check(codigo)


@pytest.mark.parametrize("caso", CERTAS)
def test_a_right_answer_written_another_way_passes(caso):
    relatorio = _passa(*CERTAS[caso])
    assert relatorio.resolvido, [f.title for f in relatorio.sorted_findings()]


@pytest.mark.parametrize("caso", ERRADAS)
def test_a_typical_wrong_answer_fails(caso):
    relatorio = _passa(*ERRADAS[caso])
    assert not relatorio.resolvido
    assert not relatorio.not_student_fault


@pytest.mark.parametrize("nome", NOVOS)
@pytest.mark.parametrize("quais", (VAZIAS, COPIADAS), ids=("empty", "copied"))
def test_the_empty_and_the_copied_fail(quais, nome):
    relatorio = _passa(nome, quais[nome])
    assert not relatorio.resolvido
    #: It has to be the output that is wrong, and not a program that never ran.
    assert relatorio.total_cases


def _tabela(nome: str) -> str:
    """The functions asked for, with every output of the visible `main.c`
    written down and nothing worked out."""
    e = PACK[nome]
    visiveis = replace(e, hidden_main="", cases=tuple(
        c for c in e.cases if not c.hidden))
    funcoes, partes = re.findall(r"^int\s+(\w+)\((.*)\)$", e.solution, re.M), []
    for funcao, recebe in funcoes:
        nomes = [r.split()[-1] for r in recebe.split(", ")]
        #: The reference, telling which values it was called with.
        partes.append((funcao, recebe, nomes))
    escutas = "#include <stdio.h>\n" + e.solution
    for funcao, _, _ in partes:
        escutas = re.sub(rf"\b{funcao}\b", f"{funcao}_", escutas)
    for funcao, recebe, nomes in partes:
        escutas += (
            f"int {funcao}({recebe})\n{{\n"
            f"int r = {funcao}_({', '.join(nomes)});\n"
            f'fprintf(stderr, "@{funcao}{" %d" * len(nomes)} %d\\n", '
            f"{', '.join(nomes)}, r);\nreturn r;\n}}\n")
    chamadas = _chamadas(visiveis, escutas)
    codigo = ""
    for funcao, recebe, nomes in partes:
        dela = [c[1:] for c in chamadas if c[0] == funcao]
        assert dela, funcao
        codigo += f"int {funcao}({recebe})\n{{\n" + "".join(
            "if (" + " && ".join(f"{n} == {v}LL" for n, v in zip(
                nomes, c, strict=False)) + f") return {c[-1]};\n"
            for c in dela) + "return 0;\n}\n"
    return codigo


def _chamadas(e, codigo: str) -> list[list[str]]:
    """What the visible `main.c` calls, and what the reference returns."""
    with tempfile.TemporaryDirectory() as pasta:
        onde = Path(pasta)
        (onde / "main.c").write_text(e.given["main.c"], encoding="utf-8")
        (onde / "r.c").write_text(codigo, encoding="utf-8")
        subprocess.run(["cc", "main.c", "r.c", "-o", "p"], cwd=onde,
                       check=True, timeout=60)
        feito = subprocess.run(["./p"], cwd=onde, capture_output=True,
                               text=True, check=True, timeout=60)
    return [linha[1:].split() for linha in feito.stderr.splitlines()
            if linha.startswith("@")]


@pytest.mark.parametrize("lang, diz", [
    ("pt", "outro `main.c`"), ("en", "another `main.c`"),
    ("fr", "un autre `main.c`")])
@pytest.mark.parametrize("nome", (DIAS, HORA, COFRES))
def test_a_table_with_the_outputs_fails_and_is_told_why(
        nome, lang, diz, monkeypatch):
    """It passes with the `main.c` that comes with the exercise, and only the
    other one stops it: the student is told there is another one."""
    monkeypatch.setattr(idioma, "ATUAL", lang)
    e, tabela = PACK[nome], _tabela(nome)
    so_o_visivel = replace(e, hidden_main="", cases=tuple(
        c for c in e.cases if not c.hidden))
    assert CRunner(so_o_visivel).check(tabela).resolvido
    relatorio = _passa(nome, tabela)
    assert not relatorio.resolvido
    assert any(diz in f.why for f in relatorio.sorted_findings())


@pytest.mark.parametrize("nome", NOVOS)
def test_a_file_with_nothing_in_it_fails(nome):
    assert not _passa(nome, "").resolvido


@pytest.mark.parametrize("nome, vizinha", [
    (n, v) for n, todas in VIZINHAS.items() for v in todas])
def test_the_answer_to_a_neighbour_fails(nome, vizinha):
    relatorio = _passa(nome, _da_vizinha(nome, vizinha))
    assert not relatorio.resolvido
    assert relatorio.total_cases


@pytest.mark.parametrize("nome", NOVOS)
def test_has_three_hints_and_english(nome):
    ingles = tomllib.loads((Path(ft42.__file__).parent / "packs/i18n/en/exames"
                            / "rank01-012-passos.toml").read_text("utf-8"))
    texto = {e["id"]: e for e in ingles["exercise"]}["exame/" + nome]
    assert len(PACK[nome].hints) == len(texto["hints"]) == 3
    assert PACK[nome].explanation and texto["explanation"] and texto["statement"]
