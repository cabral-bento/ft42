"""get_next_line runs: right deliveries pass, and each planted error fails in
its own case, with the line and the `BUFFER_SIZE` in the message.

The three right ones are in `dados/gnl/`, and none is the reference: `juncao`
joins strings, `lista` keeps a linked list of pieces and has no default
`BUFFER_SIZE`, and `pedaco` reads into a static array.

Most deliveries are only evaluated once, a few at a time, and each test looks at
the report of its own.
"""

from __future__ import annotations

import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.cli import main  # noqa: E402
from ft42.core import cex, jail, runner  # noqa: E402
from ft42.core.project import evaluate, load_subjects  # noqa: E402
from ft42.core.verdict import Outcome, Severity  # noqa: E402

CERTAS = Path(__file__).parent / "dados" / "gnl"
CONTRATO = load_subjects()["get_next_line"]
C, UTILS, H = CONTRATO.required_files

precisa_da_caixa = pytest.mark.skipif(
    not jail.available().is_real, reason="sem bwrap não se corre")


def entrega(raiz: Path, qual: str = "juncao", **trocas) -> Path:
    """A copy of a right delivery. `trocas`: (before, after) in each file."""
    shutil.copytree(CERTAS / qual, raiz)
    for ficheiro, (antes, depois) in trocas.items():
        alvo = raiz / {"c": C, "utils": UTILS, "h": H}[ficheiro]
        texto = alvo.read_text()
        assert antes in texto, "the planted error is not planted"
        alvo.write_text(texto.replace(antes, depois, 1))
    return raiz


def avalia(raiz: Path):
    #: The Norm has tests of its own, and is not what is seen here.
    return evaluate(raiz, CONTRATO, skip={"norm"})


def poe_bonus(raiz: Path, qual: str, **trocas) -> Path:
    outra = entrega(raiz.parent / f"{raiz.name}-bonus", qual, **trocas)
    for nome in (C, UTILS, H):
        texto = (outra / nome).read_text()
        base, ponto, fim = nome.rpartition(".")
        (raiz / f"{base}_bonus.{fim}").write_text(
            texto.replace("get_next_line.h", "get_next_line_bonus.h"))
    return raiz


#: A bonus that keeps a list, with one node for each descriptor.
POR_DESCRITOR = """
typedef struct s_file
{
	int				fd;
	char			*rest;
	struct s_file	*next;
}	t_file;

static char	*next_of(int fd, char **from);

char	*get_next_line(int fd)
{
	static t_file	*files;
	t_file			*one;
	t_file			**at;
	char			*line;

	at = &files;
	while (*at && (*at)->fd != fd)
		at = &(*at)->next;
	if (!*at)
	{
		*at = malloc(sizeof(**at));
		if (!*at)
			return (NULL);
		**at = (t_file){fd, NULL, NULL};
	}
	line = next_of(fd, &(*at)->rest);
	if (!line)
	{
		one = *at;
		*at = one->next;
		free(one);
	}
	return (line);
}

static char	*next_of(int fd, char **from)
{
	char		*rest;"""


def lista_de_descritores() -> dict:
    texto = (CERTAS / "juncao" / C).read_text()
    corpo = texto[texto.index("char\t*get_next_line(int fd)"):]
    novo = corpo.replace("char\t*get_next_line(int fd)\n{\n"
                         "\tstatic char\t*rest;", POR_DESCRITOR)
    novo = novo.replace("\trest = fill(fd, rest);",
                        "\trest = fill(fd, *from);\n\t*from = NULL;")
    novo = novo.replace("rest = NULL, NULL", "NULL")
    novo = novo.replace("\trest = left;", "\t*from = left;")
    return dict(c=(corpo, novo))


#: One letter for each call, asking each time whether the descriptor is good.
#: With a full buffer that is thousands of `read` in a row that give 0.
LETRA_A_LETRA = r"""#include "get_next_line.h"

static int	next_letter(int fd)
{
	static char		buffer[BUFFER_SIZE + 1];
	static ssize_t	size;
	static ssize_t	at;

	if (fd < 0 || BUFFER_SIZE <= 0 || read(fd, 0, 0) < 0)
		return (-2);
	if (at == size)
	{
		at = 0;
		size = read(fd, buffer, BUFFER_SIZE);
		if (size < 0)
			return (size = 0, -2);
		if (size == 0)
			return (-1);
	}
	return ((unsigned char)buffer[at++]);
}

char	*get_next_line(int fd)
{
	char	*line;
	char	*wider;
	size_t	size;
	int		letter;

	line = NULL;
	size = 0;
	letter = 0;
	while (letter != '\n')
	{
		letter = next_letter(fd);
		if (letter == -2 || (letter == -1 && !size))
			return (free(line), NULL);
		if (letter == -1)
			break ;
		if (!(size & (size + 1)))
		{
			wider = malloc(2 * size + 2);
			for (size_t i = 0; wider && i < size; i++)
				wider[i] = line[i];
			free(line);
			line = wider;
		}
		line[size++] = letter;
		line[size] = '\0';
	}
	return (line);
}
"""


def nada_contra(report) -> None:
    assert not report.student_failures, [
        (f.title, f.why, f.evidence[:300]) for f in report.student_failures]
    assert not report.not_student_fault, report.findings


# ===========================================================================
#  Right deliveries
# ===========================================================================


@precisa_da_caixa
@pytest.mark.parametrize("qual", ["juncao", "lista", "pedaco"])
def test_uma_entrega_certa_passa_em_todos_os_casos(avaliadas, qual):
    """And its bonus too: each one keeps the rests in a way of its own."""
    report, vistos = avaliadas(qual)
    nada_contra(report)
    assert report.outcome is Outcome.CLEAN and report.exit_code == 0
    assert report.passed_cases == report.total_cases > 50
    assert sum(nome.startswith("bónus:") for nome in vistos) == 4
    por_ver = {u.phase for u in report.unchecked}
    assert "forbidden" not in por_ver and "functions" not in por_ver
    assert not [u for u in report.unchecked if "bónus" in u.what]
    if runner.sanitizer_works():
        assert "memory" not in por_ver
    #: Without a default value it is only said, and nothing else is. With 0,
    #: a recent gcc refuses its `malloc(BUFFER_SIZE)`.
    assert {f.title for f in report.findings
            if qual != "lista" or "BUFFER_SIZE=0" not in f.title} == (
        {"Não compila sem `-D BUFFER_SIZE`"} if qual == "lista" else set())


@precisa_da_caixa
def test_perguntar_pelo_descritor_a_cada_letra_esta_certo(tmp_path):
    raiz = entrega(tmp_path / "gnl")
    (raiz / C).write_text(LETRA_A_LETRA)
    report = avalia(raiz)
    nada_contra(report)
    assert report.outcome is Outcome.CLEAN and not report.findings


@precisa_da_caixa
@pytest.mark.parametrize("quanto", [42, 4096])
def test_quem_ignora_o_buffer_size_e_avisado(tmp_path, quanto):
    raiz = entrega(tmp_path / "gnl")
    texto = (raiz / C).read_text()
    for antes, depois in (("(size_t)BUFFER_SIZE + 1",
                           f"{quanto + 1}"),
                          ("read(fd, buffer, BUFFER_SIZE)",
                           f"read(fd, buffer, {quanto})")):
        assert antes in texto
        texto = texto.replace(antes, depois)
    (raiz / C).write_text(texto)
    report = avalia(raiz)
    nada_contra(report)
    assert report.outcome is Outcome.CLEAN
    assert [(f.title, f.severity) for f in report.findings] == [
        ("Nenhum `read` pede BUFFER_SIZE bytes", Severity.WARN)]


@precisa_da_caixa
def test_funcoes_noutro_ficheiro_so_avisam(tmp_path):
    """It needs a file the contract does not ask for: who compiles only those of
    the subject does not have it. The rest of the root is not touched."""
    raiz = entrega(tmp_path / "gnl")
    texto = (raiz / UTILS).read_text()
    corte = texto.index("char\t*gnl_copy")
    (raiz / UTILS).write_text(texto[:corte])
    (raiz / "gnl_copias.c").write_text(f'#include "{H}"\n\n' + texto[corte:])
    #: Under a name the C library also has: it is theirs, and not forbidden.
    for nome in (C, UTILS, H, "gnl_copias.c"):
        (raiz / nome).write_text((raiz / nome).read_text().replace(
            "gnl_copy", "strndup"))
    (raiz / "main.c").write_text("int\tmain(void)\n{\n\treturn (0);\n}\n")
    (raiz / "ensaio.c").write_text("isto nao e C\n")
    report = avalia(raiz)
    nada_contra(report)
    aviso = next(f for f in report.findings if "gnl_copias.c" in f.title)
    assert aviso.severity is Severity.WARN
    assert "ensaio" not in aviso.title and "main" not in aviso.title


@precisa_da_caixa
def test_uma_funcao_numa_subpasta_fica_por_avaliar(tmp_path):
    """Only the root is read, and it is not said that nobody has it."""
    raiz = entrega(tmp_path / "gnl", utils=("char\t*gnl_join(",
                                            "char\t*gnl_join(char *old, "
                                            "const char *more);\n"
                                            "char\t*gnl_outra("))
    (raiz / "src").mkdir()
    (raiz / "src" / "x.c").write_text("/* gnl_join */\n")
    report = avalia(raiz)
    nada_contra(report)
    assert report.outcome is Outcome.UNKNOWN


@precisa_da_caixa
def test_um_cabecalho_numa_subpasta_fica_por_avaliar(tmp_path):
    raiz = entrega(tmp_path / "gnl", h=("char\t*get", '# include "inc/a.h"\n'
                                                     "char\t*get"))
    (raiz / "inc").mkdir()
    (raiz / "inc" / "a.h").write_text("/* nada */\n")
    report = avalia(raiz)
    nada_contra(report)
    assert report.outcome is Outcome.UNKNOWN


@precisa_da_caixa
@pytest.mark.parametrize("qual", ["2000 descritores", "4096 descritores"])
def test_uma_static_de_mais_de_um_giga_nao_chumba(avaliadas, qual):
    """One place for each descriptor, of BUFFER_SIZE bytes: with a million it
    does not start here, or does not even link, and it is right."""
    report, _ = avaliadas(qual)
    nada_contra(report)
    assert report.outcome is Outcome.CLEAN
    por_ver = [u for u in report.unchecked if "1000000" in u.what]
    assert por_ver and "não chegou a arrancar" in por_ver[0].why


# ===========================================================================
#  Planted errors
# ===========================================================================

NOVA_LINHA = "\tif (rest[size] == '\\n')\n\t\tsize++;\n"
FIM = "\tif (!rest || !*rest)\n\t\treturn (free(rest), rest = NULL, NULL);\n"
RESTO = "\tfree(rest);\n\trest = left;\n"
CICLO = "\t\tif (got <= 0)\n\t\t\tbreak ;\n"

#: What to change, how the title starts, and what the message says.
ERRADAS = {
    "sempre NULL": (
        dict(c=("\tline = gnl_copy(rest, size);", "\tline = NULL;")),
        "três linhas, BUFFER_SIZE=1: linha 1", "Ainda havia texto"),
    "sem a mudanca de linha": (
        dict(c=("\tline = gnl_copy(rest, size);",
                "\tline = gnl_copy(rest, size - (rest[size - 1] == '\\n'));")),
        "três linhas, BUFFER_SIZE=1: linha 1", "Falta o `\\n`"),
    "perde o que sobrou": (
        dict(c=("\tif (rest[size])\n", "\tif (!rest)\n")),
        "três linhas, BUFFER_SIZE=42: linha 2", "Ainda havia texto"),
    "devolve o que sobrou": (
        dict(c=("\tline = gnl_copy(rest, size);",
                "\tline = gnl_copy(rest, gnl_len(rest));")),
        "três linhas, BUFFER_SIZE=42: linha 1", "letras depois do `\\n`"),
    "perde a ultima linha": (
        dict(c=(NOVA_LINHA, "\tif (!rest[size])\n"
                "\t\treturn (free(rest), rest = NULL, NULL);\n\tsize++;\n")),
        "última linha sem `\\n`, BUFFER_SIZE=1: linha 3", "pode não ter `\\n`"),
    "junta uma mudanca de linha": (
        dict(c=("\tleft = NULL;", "\tif (!gnl_has_newline(line))\n"
                "\t\tline = gnl_join(line, \"\\n\");\n\tleft = NULL;")),
        "última linha sem `\\n`, BUFFER_SIZE=1: linha 3", "não lho juntes"),
    "ficheiro vazio da uma string vazia": (
        dict(c=(FIM, "\tif (!rest)\n\t\treturn (gnl_copy(\"\", 0));\n")),
        "ficheiro vazio, BUFFER_SIZE=1: linha 1", "não uma string vazia"),
    "salta linhas vazias": (
        dict(c=("\tsize = 0;", "\twhile (rest[0] == '\\n' && rest[1])\n"
                "\t{\n\t\tleft = gnl_copy(rest + 1, gnl_len(rest + 1));\n"
                "\t\tfree(rest);\n\t\trest = left;\n\t}\n\tsize = 0;")),
        "só linhas vazias, BUFFER_SIZE=42: linha 2", "Ainda havia texto"),
    "linha de 4096 no maximo": (
        dict(c=("rest[size] != '\\n')\n\t\tsize++",
                "rest[size] != '\\n' && size < 4096)\n\t\tsize++")),
        "linha muito comprida, BUFFER_SIZE=1: linha 1",
        "São 5001 caracteres, e devolveste 4096"),
    "repete a ultima": (
        dict(c=(RESTO, "\tif (line[size - 1] != '\\n')\n\t\treturn (line);\n"
                + RESTO)),
        "chamadas depois do fim, BUFFER_SIZE=1: a.txt, linha 3",
        "Já não havia nada"),
    "nao olha para o -1": (
        dict(c=(CICLO, "\t\tif (got == 0)\n\t\t\tbreak ;\n\t\tif (got < 0)\n"
                "\t\t\tcontinue ;\n")),
        "descritor inválido, BUFFER_SIZE=1: fd fechado", "deu sempre -1"),
    "so conhece um dos erros do read": (
        dict(c=(CICLO, "\t\tif (got == 0 || (got < 0 && errno == EBADF))\n"
                "\t\t\tbreak ;\n\t\tif (got < 0)\n\t\t\tcontinue ;\n"),
             h=("# include <stdlib.h>",
                "# include <stdlib.h>\n# include <errno.h>")),
        "`read` que falha, BUFFER_SIZE=1: fd de uma pasta", "deu sempre -1"),
    "da uma string vazia num erro": (
        dict(c=("\tif (fd < 0 || BUFFER_SIZE <= 0)\n\t\treturn (NULL);",
                "\tif (fd < 0 || BUFFER_SIZE <= 0)\n"
                "\t\treturn (gnl_copy(\"\", 0));")),
        "descritor inválido, BUFFER_SIZE=1: fd -1",
        "não uma string vazia"),
    "nunca acaba no fim do ficheiro": (
        dict(c=(CICLO, "\t\tif (got < 0)\n\t\t\tbreak ;\n")),
        "última linha sem `\\n`, BUFFER_SIZE=1: linha 3", "deu sempre 0"),
    "acaba a string num acento": (
        dict(utils=("while (s && s[i])", "while (s && s[i] > 0)")),
        "letras com acento, BUFFER_SIZE=", "Sem acentos correu bem"),
    "devolve o que tinha quando o read falha": (
        dict(c=("\tif (got < 0)\n\t\treturn (free(rest), NULL);\n", "")),
        "`read` que falha a meio da linha, BUFFER_SIZE=1: linha 2",
        'a seguir -1. Esperava NULL, veio "uma l"'),
    "guarda o texto depois do erro": (
        dict(qual="lista", c=("\tdrop_all(&lists[fd]);\n\treturn (NULL);",
                              "\tif (got == 0)\n\t\tdrop_all(&lists[fd]);\n"
                              "\treturn (NULL);")),
        "`read` que falha a meio da linha, BUFFER_SIZE=1: linha 3",
        "põe a `static` a `NULL`"),
    #: What comes of it depends on what `free` left there.
    "a static aponta para o que libertou no erro": (
        dict(c=("\trest = fill(fd, rest);\n\tif (!rest || !*rest)\n",
                "\tleft = fill(fd, rest);\n\tif (!left)\n\t\treturn (NULL);\n"
                "\trest = left;\n\tif (!*rest)\n")),
        "`read` que falha a meio da linha, BUFFER_SIZE=",
        "põe a `static` a `NULL`"),
    "le tudo antes de devolver": (
        dict(c=("while (!gnl_has_newline(rest))", "while (got > 0)")),
        "tubo aberto, BUFFER_SIZE=1: linha 1", "voltou a chamar o `read`"),
}


UMA_POR_DESCRITOR = "static t_piece\t*lists[1024];"
#: The bonus, over a right mandatory part: which one, what to change in it, how
#: the warning starts and what it says.
BONUS_ERRADOS = {
    "bonus com uma so static": (
        "juncao", {}, "O bónus não contaria: dois ficheiros à vez, "
        "BUFFER_SIZE=42: b.txt, linha 1", "por descritor"),
    "bonus com cinco lugares": (
        "lista", dict(c=(UMA_POR_DESCRITOR, "static t_piece\t*lists[5];")),
        "O bónus ", "oito ficheiros à vez, BUFFER_SIZE="),
    "bonus que recusa os fd altos": (
        "lista", dict(c=("fd > 1023", "fd > 4")),
        "O bónus não contaria: oito ficheiros à vez, BUFFER_SIZE=1: ",
        "quantos descritores cabem"),
    "bonus que rebenta": (
        "lista", dict(c=("\tsize = until_newline(lists[fd]);\n\tgot = 1;",
                         "\tif (fd > 7)\n\t\t*(volatile int *)0 = 0;\n"
                         "\tsize = until_newline(lists[fd]);\n\tgot = 1;")),
        "O bónus pode custar o projeto todo: oito ficheiros à vez, "
        "BUFFER_SIZE=1", "e não só o bónus"),
    "bonus com uma funcao proibida e uma fuga": (
        "lista", dict(c=("\tsize = until_newline(lists[fd]);\n\tgot = 1;",
                         "\tsize = until_newline(lists[fd]);\n\tgot = 1;\n"
                         "\tlseek(fd, 0, SEEK_CUR);"),
                      utils=("\t\tfree(first->text);\n", "")),
        "O bónus pode custar o projeto todo: Funções não permitidas: lseek",
        "e não só o bónus"),
}

#: What to change, how the title starts, and the file it points to.
DE_MEMORIA = {
    "sem o + 1 do fim": (
        dict(c=("(size_t)BUFFER_SIZE + 1", "(size_t)BUFFER_SIZE")),
        "Erro de memória: heap-buffer-overflow", C),
    "o buffer fica por libertar no fim": (
        dict(c=("\tfree(buffer);\n\tif (got < 0)",
                "\tif (got == 0)\n\t\treturn (rest);\n\tfree(buffer);\n"
                "\tif (got < 0)")), "Memória perdida", C),
    "perde o que tinha em cada juncao": (
        dict(utils=("\tfree(old);\n", "")), "Memória perdida", UTILS),
    #: Only seen with the sanitizer's `read`, and it is there that it is said.
    "o read escreve fora do buffer": (
        dict(qual="lista", c=("malloc(BUFFER_SIZE)",
                              "malloc(BUFFER_SIZE - (BUFFER_SIZE > 1))")),
        "Erro de memória: heap-buffer-overflow", C),
}

#: What is done when it is compiled with `-D BUFFER_SIZE=0`.
COM_ZERO = {
    "rebenta com zero": "*(volatile int *)0 = 0",
    "string vazia com zero": "return (gnl_copy(\"\", 0))",
}

ENTREGAS = {
    "juncao": lambda r: poe_bonus(entrega(r), "lista"),
    "lista": lambda r: poe_bonus(entrega(r, "lista"), "juncao",
                                 **lista_de_descritores()),
    "pedaco": lambda r: poe_bonus(entrega(r, "pedaco"), "pedaco"),
    **{f"{n} descritores": lambda r, n=n: entrega(
        r, "pedaco", h=("MOST 1024", f"MOST {n}")) for n in (2000, 4096)},
    **{nome: lambda r, trocas=trocas: entrega(r, **trocas)
       for nome, (trocas, *_) in {**ERRADAS, **DE_MEMORIA}.items()},
    **{nome: lambda r, feito=feito: entrega(r, c=(
        "\tif (fd < 0 || BUFFER_SIZE <= 0)\n",
        f"\tif (BUFFER_SIZE == 0)\n\t{{\n\t\t{feito};\n\t}}\n"
        "\tif (fd < 0)\n")) for nome, feito in COM_ZERO.items()},
    **{nome: lambda r, qual=qual, trocas=trocas: poe_bonus(
        entrega(r), qual, **trocas)
       for nome, (qual, trocas, *_) in BONUS_ERRADOS.items()},
}


@pytest.fixture(scope="module")
def avaliadas(request, tmp_path_factory):
    """The report of a delivery, and the names of its cases. Those of the tests
    that were chosen run four at a time, which also shows that evaluations do
    not get in each other's way."""
    raiz = tmp_path_factory.mktemp("gnl")

    def ve(nome: str):
        casos = []
        pasta = ENTREGAS[nome](raiz / str(list(ENTREGAS).index(nome)))
        return evaluate(pasta, CONTRATO, skip={"norm"}, listener=lambda *e: (
            casos.append(e[1]) if e[0] == "case" else None)), casos

    pedidas = [p["qual"] for item in request.session.items
               if item.path == request.path
               and "avaliadas" in item.fixturenames
               for p in [item.callspec.params]]
    with ThreadPoolExecutor(4) as fios:
        feitas = {nome: fios.submit(ve, nome)
                  for nome in dict.fromkeys(pedidas)}
        yield lambda nome: feitas[nome].result()


def a_falha(report):
    assert report.outcome is Outcome.FAILS and report.exit_code == 1, (
        report.findings, report.unchecked)
    return report.student_failures[0]


@precisa_da_caixa
@pytest.mark.parametrize("qual", list(ERRADAS))
def test_um_erro_plantado_chumba_no_seu_caso(avaliadas, qual):
    _, titulo, diz = ERRADAS[qual]
    falha = a_falha(avaliadas(qual)[0])
    assert falha.title.startswith(titulo), falha
    assert diz in f"{falha.why} {falha.fix}", falha


@precisa_da_caixa
def test_quem_nao_limpa_a_static_rebenta_depois_do_fim(tmp_path):
    """The `static` still points to what was freed: the next call uses it."""
    raiz = entrega(tmp_path / "gnl", c=(
        "\tleft = NULL;", "\tleft = NULL;\n\tif (!rest[size] && size"
        " && rest[size - 1] != '\\n')\n\t\treturn (free(rest), line);"))
    falha = a_falha(avalia(raiz))
    assert falha.title.startswith("chamadas depois do fim, BUFFER_SIZE="), falha
    assert "a.txt, linha 3" in falha.title, falha


@precisa_da_caixa
def test_uma_linha_que_nao_se_pode_libertar_di_lo(tmp_path):
    raiz = entrega(tmp_path / "gnl", c=(
        "\tleft = NULL;", "\tline = gnl_join(gnl_copy(\"x\", 1), line) + 1;\n"
        "\tleft = NULL;"))
    falha = a_falha(avalia(raiz))
    assert "BUFFER_SIZE=1" in falha.title and "linha 1" in falha.title
    assert "`free` da linha que devolveste" in falha.why


@precisa_da_caixa
@pytest.mark.skipif(not runner.sanitizer_works(), reason="sem sanitizer")
@pytest.mark.parametrize("qual", list(DE_MEMORIA))
def test_um_erro_de_memoria_diz_a_linha_do_codigo(avaliadas, tmp_path, qual):
    trocas, tipo, ficheiro = DE_MEMORIA[qual]
    raiz = entrega(tmp_path / "gnl", **trocas)
    falha = a_falha(avaliadas(qual)[0])
    assert falha.title.startswith(tipo), falha
    assert "BUFFER_SIZE=" in falha.title
    assert falha.file == ficheiro and falha.line
    linha = (raiz / ficheiro).read_text().splitlines()[falha.line - 1]
    assert "malloc(" in linha or "buffer[got]" in linha \
        or "read(" in linha, linha


@precisa_da_caixa
def test_as_funcoes_proibidas_chumbam_com_a_linha(tmp_path):
    """The first one, and not the comment that names it."""
    raiz = entrega(tmp_path / "gnl", c=(
        "\tgot = 1;", "\t/* lseek() */\n\tgot = 1;\n\tlseek(fd, 0, SEEK_CUR);\n"
        "\tmemset(buffer, 0, 1);"), h=(
        "# include <stdlib.h>",
        "# include <string.h>\n# include <stdlib.h>"))
    falha = a_falha(avalia(raiz))
    assert falha.title == "Funções não permitidas: lseek, memset"
    assert falha.file == C
    assert "lseek(fd" in (raiz / C).read_text().splitlines()[falha.line - 1]


@precisa_da_caixa
@pytest.mark.skipif(not shutil.which("clang"), reason="sem clang")
def test_o_que_o_compilador_chama_por_si_nao_e_proibido(tmp_path, monkeypatch):
    """`pedaco` has a `= {0}`: clang makes of it a `memset` nobody wrote."""
    a_serio = runner.compile_c
    monkeypatch.setattr(runner, "compile_c", lambda *a, **k: a_serio(
        *a, **{**k, "compiler": "clang"}))
    #: It asks `cc` which one it is.
    monkeypatch.setattr(cex, "_few_errors", tuple)
    report = avalia(entrega(tmp_path / "gnl", "pedaco"))
    nada_contra(report)
    assert report.outcome is Outcome.CLEAN


@precisa_da_caixa
def test_quem_chama_exit_sabe_em_que_linha_do_ficheiro(tmp_path):
    raiz = entrega(tmp_path / "gnl", c=(
        FIM, "\tif (!rest || !*rest)\n\t\texit(0);\n"))
    falhas = avalia(raiz).student_failures
    assert [f.title for f in falhas] == [
        "Funções não permitidas: exit",
        "ficheiro vazio, BUFFER_SIZE=1: linha 1"]
    assert "não pode chamar `exit`" in falhas[1].fix


@precisa_da_caixa
@pytest.mark.parametrize("qual", list(BONUS_ERRADOS))
def test_um_bonus_errado_avisa_e_nao_chumba(avaliadas, qual):
    """The mandatory part is right, and the verdict is its own."""
    *_, titulo, diz = BONUS_ERRADOS[qual]
    report, _ = avaliadas(qual)
    nada_contra(report)
    assert report.outcome is Outcome.CLEAN and report.exit_code == 0
    assert report.passed_cases == report.total_cases
    avisos = [f for f in report.findings if f.title.startswith("O bónus")]
    assert avisos and all(f.severity is Severity.WARN for f in avisos)
    assert avisos[0].title.startswith(titulo), avisos
    assert diz in f"{avisos[0].title} {avisos[0].why} {avisos[0].fix}", avisos
    assert "o resto do bónus" in {u.what for u in report.unchecked} \
        or "lseek" in titulo
    if "fuga" in qual and runner.sanitizer_works():
        assert avisos[1].title.startswith(
            "O bónus pode custar o projeto todo: Memória perdida")


@precisa_da_caixa
def test_um_bonus_que_nao_se_viu_e_dito(tmp_path):
    report = avalia(poe_bonus(entrega(tmp_path / "gnl", **ERRADAS[
        "sem a mudanca de linha"][0]), "lista"))
    a_falha(report)
    assert "o bónus" in {u.what for u in report.unchecked}


@precisa_da_caixa
def test_uma_funcao_que_ninguem_tem_chumba(tmp_path):
    raiz = entrega(tmp_path / "gnl", utils=("char\t*gnl_copy(",
                                            "char\t*gnl_copia("))
    texto = (raiz / UTILS).read_text()
    (raiz / UTILS).write_text(texto.replace(
        "char\t*gnl_copia(", "char\t*gnl_copia(const char *s, size_t size);\n\n"
        "char\t*gnl_copia("))
    assert "gnl_copy" in a_falha(avalia(raiz)).title


# ===========================================================================
#  What only warns, and what is not graded
# ===========================================================================


@precisa_da_caixa
@pytest.mark.parametrize("qual", list(COM_ZERO))
def test_buffer_size_zero_so_avisa(avaliadas, qual):
    report, _ = avaliadas(qual)
    nada_contra(report)
    assert report.outcome is Outcome.CLEAN
    avisos = [f for f in report.findings if "BUFFER_SIZE=0" in f.title]
    assert [f.severity for f in avisos] == [Severity.WARN]


@precisa_da_caixa
def test_o_que_so_se_avisa_aparece_sem_mudar_o_veredito(tmp_path):
    """One that reads before looking at what it has, that leaves an empty string
    in its variable, and that has that variable outside the function."""
    raiz = entrega(tmp_path / "gnl", c=(
        "\twhile (!gnl_has_newline(rest))\n\t{\n",
        "\twhile (got > 0)\n\t{\n"))
    texto = (raiz / C).read_text()
    for antes, depois in (
            ("\t\trest = gnl_join(rest, buffer);\n",
             "\t\trest = gnl_join(rest, buffer);\n"
             "\t\tif (gnl_has_newline(rest))\n\t\t\tbreak ;\n"),
            (FIM, "\tif (!rest || !*rest)\n\t\treturn (NULL);\n"),
            ("\tif (rest[size])\n\t\tleft", "\t\tleft"),
            ("\tstatic char\t*rest;\n", ""),
            ("static char\t*fill", "const char\t*const g_names[] = {\"a\"};\n"
             "char\t\t\t*g_rest;\n\nstatic char\t*fill")):
        assert antes in texto
        texto = texto.replace(antes, depois, 1)
    cabeca, corpo = texto.split("char\t*get_next_line(int fd)")
    (raiz / C).write_text(cabeca + "char\t*get_next_line(int fd)"
                          + re.sub(r"\brest\b", "g_rest", corpo))
    report = avalia(raiz)
    nada_contra(report)
    assert report.outcome is Outcome.CLEAN and report.exit_code == 0
    titulos = {"Variável global: g_rest",
               "Lê outra vez com uma linha já guardada"}
    if runner.sanitizer_works() and cex.leaks_work():
        titulos.add("Fica memória guardada depois do `NULL`")
    assert {f.title for f in report.findings} == titulos
    assert {f.severity for f in report.findings} == {Severity.WARN}


@precisa_da_caixa
def test_quem_junta_letra_a_letra_sabe_que_e_lento(tmp_path, monkeypatch):
    """The loop moves on: the message is not about a `read` that gives 0."""
    a_serio = runner.run
    monkeypatch.setattr(runner, "run", lambda *a, timeout=10.0, **k: a_serio(
        *a, timeout=2.0 if timeout == 20.0 else timeout, **k))
    raiz = entrega(tmp_path / "gnl", c=(
        "\t\trest = gnl_join(rest, buffer);\n",
        "\t\tfor (ssize_t i = 0; i < got; i++)\n"
        "\t\t\trest = gnl_join(rest, (char [2]){buffer[i], 0});\n"))
    report = avalia(raiz)
    nada_contra(report)
    assert report.exit_code == 3
    dito = next(u for u in report.unchecked if "não terminou" in u.why)
    assert dito.what.startswith("linha muito comprida, BUFFER_SIZE=")
    assert "letra a letra" in dito.fix and "`read` devolve 0" not in dito.fix


@precisa_da_caixa
def test_um_prazo_esgotado_nao_chumba_nem_passa(tmp_path, monkeypatch):
    a_serio = runner.run
    monkeypatch.setattr(runner, "run", lambda *a, timeout=10.0, **k: a_serio(
        *a, timeout=2.0 if timeout == 20.0 else timeout, **k))
    raiz = entrega(tmp_path / "gnl", c=(
        "\tleft = NULL;", "\twhile (line[0] == 'f')\n\t\t;\n\tleft = NULL;"))
    report = avalia(raiz)
    nada_contra(report)
    assert report.outcome is Outcome.UNKNOWN and report.exit_code == 3
    dito = next(u for u in report.unchecked if "não terminou" in u.why)
    assert dito.what == "última linha sem `\\n`, BUFFER_SIZE=1, linha 3"
    assert "`read` devolve 0 ou -1" in dito.fix


def test_sem_a_caixa_nao_se_avalia_e_diz_o_que_instalar(
        tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    raiz = entrega(tmp_path / "gnl")
    assert main(["--no-color", "--lang", "pt", "project", str(raiz), "--skip",
                 "norm", "--no-notes"]) == 3
    out = " ".join(capsys.readouterr().out.split())
    assert "não consegui avaliar" in out and "não avaliada" in out
    assert "bubblewrap" in out
    assert "casos passaram" not in out


@precisa_da_caixa
def test_o_ecra_diz_a_linha_e_o_tamanho(tmp_path, capsys):
    raiz = entrega(tmp_path / "gnl", **ERRADAS["sem a mudanca de linha"][0])
    assert main(["--no-color", "--lang", "pt", "project", str(raiz), "--skip",
                 "norm", "--no-notes"]) == 1
    out = capsys.readouterr().out
    assert "três linhas, BUFFER_SIZE=1: linha 1" in out
    assert 'Esperava "uma\\n", veio "uma".' in out
