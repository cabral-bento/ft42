"""Tests for the project tester.

The idea being pinned down: **the subject as data**. The report is the diff
between the declared contract and the project's reality, and that is where the
hints about what is missing come from.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import project  # noqa: E402
from ft42.core.verdict import Report  # noqa: E402
from ft42.core.project import (  # noqa: E402
    SubjectError,
    delivered_sources,
    detect,
    evaluate,
    header_prototypes,
    load_subject,
    load_subjects,
    project_copies,
)


# ===========================================================================
#  Prototypes: the compiler compares them
# ===========================================================================


def _comparam(pasta, do_subject, do_header):
    """What the compiler says of `do_header` against the subject's prototype."""
    (pasta / "x.h").write_text(
        "#include <stddef.h>\ntypedef struct s_list { int a; } t_list;\n"
        + do_header.rstrip(";") + ";\n")
    nome = re.search(r"(\w+)\s*\(", do_subject).group(1)
    proto = project.Prototype(nome, do_subject)
    subject = project.Subject(id="x", name="x", version="1", header="x.h",
                              prototypes=(proto,))
    vistos, queixa = project.compiled_prototypes(
        project.Context(subject=subject, source=pasta, work=pasta,
                        report=Report("x")), (proto,))
    assert not queixa or vistos[nome] == "differs"
    return vistos[nome]


@pytest.mark.parametrize(
    "a,b",
    [
        ("char *ft_strdup(const char *s);", "char   *ft_strdup(const char *str);"),
        # The same type, written in two ways: six blocks on a right libft.
        ("char *ft_strjoin(char const *a, char const *b);",
         "char *ft_strjoin(const char *a, const char *b);"),
        ("char *ft_strmapi(char const *s, char (*f)(unsigned int, char));",
         "char *ft_strmapi(const char *s, char (*f)(unsigned int i, char c));"),
        ("int ft_atoi(const char *s);",
         "int ft_atoi(const char *s) __attribute__((pure));"),
        ("int ft_atoi(const char *nptr);", "int\tft_atoi(const char *s);"),
        ("void ft_bzero(void *s, size_t n);", "void ft_bzero(void *b, size_t len);"),
        ("size_t ft_strlen(const char *s);", "size_t ft_strlen(const char *str)"),
    ],
)
def test_nomes_de_parametros_nao_contam(tmp_path, a, b):
    assert _comparam(tmp_path, a, b) == "same"


@pytest.mark.parametrize(
    "a,b",
    [
        # The real case: the subject asks for int, the header had unsigned int.
        ("int ft_lstsize(t_list *lst);", "unsigned int ft_lstsize(t_list *lst);"),
        ("char *ft_strdup(const char *s);", "char ft_strdup(const char *s);"),
        ("int ft_atoi(const char *s);", "int ft_atoi(char *s);"),
        ("void f(void);", "void f(int);"),
    ],
)
def test_tipos_diferentes_nao_comparam_iguais(tmp_path, a, b):
    assert _comparam(tmp_path, a, b) == "differs"


# ===========================================================================
#  Reading headers
# ===========================================================================


def test_le_os_protipos_de_um_header():
    header = """
#ifndef LIBFT_H
# define LIBFT_H
# include <stddef.h>

typedef struct s_list
{
\tvoid\t\t\t*content;
\tstruct s_list\t*next;
}\t\t\t\t\tt_list;

size_t\tft_strlen(const char *s);
char\t*ft_strdup(const char *s1);

#endif
"""
    found = header_prototypes(header)
    assert set(found) == {"ft_strlen", "ft_strdup"}


def test_nao_confunde_o_typedef_com_um_prototipo():
    """The first version used DOTALL and swallowed the whole header as if it
    were a single prototype."""
    header = "typedef struct s_list { void *c; } t_list;\nint f(int a);\n"
    found = header_prototypes(header)
    assert set(found) == {"f"}


def test_ignora_comentarios():
    header = "/* int escondido(void); */\n// char *outro(void);\nint real(void);\n"
    assert set(header_prototypes(header)) == {"real"}


# ===========================================================================
#  Contracts
# ===========================================================================


def test_o_contrato_do_libft_carrega():
    subjects = load_subjects()
    assert "libft" in subjects
    libft = subjects["libft"]
    assert libft.produces == "libft.a"
    assert libft.is_library
    assert len(libft.prototypes) == 34
    assert len(libft.bonus_prototypes) == 9
    assert libft.version


def test_o_contrato_declara_as_funcoes_permitidas():
    libft = load_subjects()["libft"]
    assert set(libft.allowed) == {"malloc", "free", "write"}


def test_contrato_sem_id(tmp_path):
    path = tmp_path / "subject.toml"
    path.write_text('[subject]\nname = "X"\nversion = "v1"\nproduces = "a.a"\n')
    with pytest.raises(SubjectError, match="falta 'id'"):
        load_subject(path)


def test_contrato_sem_tabela(tmp_path):
    path = tmp_path / "subject.toml"
    path.write_text('nada = 1\n')
    with pytest.raises(SubjectError, match=r"\[subject\]"):
        load_subject(path)


def test_prototipo_irreconhecivel(tmp_path):
    path = tmp_path / "subject.toml"
    path.write_text(
        '[subject]\nid = "x"\nname = "X"\nversion = "v1"\n'
        'produces = "a.a"\nprototypes = ["isto nao e um prototipo"]\n'
    )
    with pytest.raises(SubjectError, match="não reconheço"):
        load_subject(path)


# ===========================================================================
#  Discovery
# ===========================================================================


def _fake_libft(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "Makefile").write_text(
        "NAME = libft.a\nOBJS = ft_strlen.o\n\n"
        "all: $(NAME)\n\n"
        "$(NAME): $(OBJS)\n\tar rcs $(NAME) $(OBJS)\n\n"
        "%.o: %.c libft.h\n\tcc -Wall -Wextra -Werror -c $< -o $@\n\n"
        "clean:\n\trm -f $(OBJS)\n\n"
        "fclean: clean\n\trm -f $(NAME)\n\n"
        "re: fclean all\n\n"
        ".PHONY: all clean fclean re\n"
    )
    (root / "libft.h").write_text(
        "#ifndef LIBFT_H\n# define LIBFT_H\n# include <stddef.h>\n"
        "size_t\tft_strlen(const char *s);\n#endif\n"
    )
    (root / "ft_strlen.c").write_text(
        '#include "libft.h"\n\n'
        "size_t\tft_strlen(const char *s)\n{\n"
        "\tsize_t\ti;\n\n\ti = 0;\n\twhile (s[i])\n\t\ti++;\n"
        "\treturn (i);\n}\n"
    )
    #  The 19.3 subject requires a README.md at the root. Without it, the
    #  mandatory-files phase blocks and the following phases do not even run —
    #  which is the right behaviour, and silenced the tests that come after.
    (root / "README.md").write_text(
        "*This project has been created as part of the 42 curriculum by "
        "um-login.*\n\n## Description\n\nUm libft mínimo para os testes.\n\n"
        "## Instructions\n\n`make`\n"
    )
    return root


def test_detecta_pelos_ficheiros_nao_pelo_nome(tmp_path):
    """Your libft is in `milestone00/Libft` and a colleague's in `Adm/ppoco`."""
    projeto = _fake_libft(tmp_path / "uma-pasta-com-nome-qualquer")
    subject = detect(projeto, load_subjects())
    assert subject is not None and subject.id == "libft"


def test_pasta_que_nao_e_projeto(tmp_path):
    (tmp_path / "leia.txt").write_text("nada")
    assert detect(tmp_path, load_subjects()) is None


def test_deteta_copias_do_projeto(tmp_path):
    projeto = _fake_libft(tmp_path / "libft")
    _fake_libft(projeto / "pronto" / "entrega_2")
    copias = project_copies(projeto, ("Makefile", "libft.h"))
    assert len(copias) == 1
    assert copias[0].name == "entrega_2"


def test_as_copias_saem_do_ambito_da_norma(tmp_path):
    """The norminette prints only the base name, so two `libft.h` in different
    folders appeared as the same one and the errors added up."""
    projeto = _fake_libft(tmp_path / "libft")
    _fake_libft(projeto / "pronto" / "entrega_2")
    fontes = delivered_sources(projeto, ("Makefile", "libft.h"))
    assert all("entrega_2" not in str(f) for f in fontes)
    assert len(fontes) == 2


def test_pastas_escondidas_saem_do_ambito(tmp_path):
    projeto = _fake_libft(tmp_path / "libft")
    (projeto / ".lixo").mkdir()
    (projeto / ".lixo" / "rascunho.c").write_text("int main(void){return 0;}")
    fontes = delivered_sources(projeto, ("Makefile", "libft.h"))
    assert all(".lixo" not in str(f) for f in fontes)


# ===========================================================================
#  The pipeline
# ===========================================================================


@pytest.fixture()
def libft(tmp_path):
    return _fake_libft(tmp_path / "libft")


def test_um_projeto_que_compila_passa_a_fase_de_build(libft):
    """The fixture is minimal — it fails the norm for lacking the 42 header and
    is missing 33 prototypes. What this test pins down is that the **build** passes."""
    report = evaluate(libft, load_subjects()["libft"])
    assert not any("make all" in f.title for f in report.findings)
    assert not any("relink" in f.title for f in report.findings)
    assert not any("Regras em falta" in f.title for f in report.findings)
    assert not any("fclean" in f.title for f in report.findings)


def test_nunca_escreve_no_original(libft):
    antes = {p.name for p in libft.rglob("*")}
    evaluate(libft, load_subjects()["libft"])
    assert {p.name for p in libft.rglob("*")} == antes


def test_apanha_ficheiro_obrigatorio_em_falta(libft):
    (libft / "libft.h").unlink()
    report = evaluate(libft, load_subjects()["libft"])
    assert any("em falta" in f.title for f in report.findings)
    assert not report.ok


def test_apanha_readme_em_falta_sem_parar_o_pipeline(libft):
    """A missing README is serious and is **not** a reason to stop compiling.

    The distinction exists because treating it as a mandatory deliverable had
    two bad effects: the engine stopped recognizing the project (detection
    counts mandatory files) and the following phases did not even run — that is,
    whoever had no README learned nothing more about their code.
    """
    (libft / "README.md").unlink()
    report = evaluate(libft, load_subjects()["libft"])
    falta = next((f for f in report.findings
                  if "README.md" in f.title and "Falta" in f.title), None)
    assert falta is not None, [f.title for f in report.findings]
    assert int(falta.severity) >= 50
    assert falta.fault.blames_student
    #  and the pipeline continued: the build phase ran and did not complain
    assert not any("não correu" in f.title for f in report.findings)
    assert not any("make all" in f.title for f in report.findings)


def test_apanha_a_primeira_linha_do_readme(libft):
    """The subject writes the sentence out in full, in italics, as the first line."""
    (libft / "README.md").write_text("# Libft\n\nA minha biblioteca.\n")
    report = evaluate(libft, load_subjects()["libft"])
    achado = next((f for f in report.findings
                   if "primeira linha do README" in f.title), None)
    assert achado is not None, [f.title for f in report.findings]
    assert int(achado.severity) < 50, "não é motivo de zero, é um aviso"
    assert "42 curriculum" in achado.why


def test_o_readme_certo_nao_da_achado(libft):
    report = evaluate(libft, load_subjects()["libft"])
    assert not any("README" in f.title for f in report.findings), \
        [f.title for f in report.findings]


def test_apanha_ficheiros_proibidos(libft):
    """The sandbox discards `.o` and `.a` by design — it is what stops a
    forgotten artifact from making the test pass. So this check has to look at
    the **original**, and not at the copy."""
    (libft / "sobrou.o").write_bytes(b"obsoleto")
    (libft / "libft.a").write_bytes(b"!<arch>")
    report = evaluate(libft, load_subjects()["libft"])
    achado = next(
        (f for f in report.findings if "não deviam ser entregues" in f.title),
        None,
    )
    assert achado is not None
    assert "sobrou.o" in achado.title or "libft.a" in achado.title


def test_apanha_regra_em_falta(libft):
    texto = (libft / "Makefile").read_text().replace("re: fclean all", "")
    (libft / "Makefile").write_text(texto)
    report = evaluate(libft, load_subjects()["libft"])
    assert any("Regras em falta" in f.title and "re" in f.title
               for f in report.findings)


def test_apanha_relink(libft):
    """The `libft.a` depends on a .PHONY target, so it is never up to date.

    It is the second most common cause of relinking: a phony target is never
    made, so neither is the file that depends on it.
    """
    (libft / "Makefile").write_text(
        "all: libft.a\n\n"
        "libft.a: sempre\n"
        "\tcc -Wall -Wextra -Werror -c ft_strlen.c -o ft_strlen.o\n"
        "\tar rcs libft.a ft_strlen.o\n\n"
        "sempre:\n\n"
        "clean:\n\trm -f *.o\n\n"
        "fclean: clean\n\trm -f libft.a\n\n"
        "re: fclean all\n\n"
        ".PHONY: all clean fclean re sempre\n"
    )
    report = evaluate(libft, load_subjects()["libft"])
    assert any("relink" in f.title for f in report.findings), \
        [f.title for f in report.findings]


def test_apanha_prototipo_errado(libft):
    """A swapped return type in a bonus prototype.

    The 19.3 subject asks for `unsigned int ft_lstsize`; here `int` is declared,
    which is the error. A **bonus** prototype is used on purpose: merely
    declared, the project still compiles and the prototypes phase gets to run. A
    mandatory prototype with the wrong type makes the build fail first — which
    is also correct, but tests something else.
    """
    (libft / "libft.h").write_text(
        "#ifndef LIBFT_H\n# define LIBFT_H\n# include <stddef.h>\n"
        "typedef struct s_list\n{\n\tvoid\t\t\t*content;\n"
        "\tstruct s_list\t*next;\n}\t\t\t\t\tt_list;\n"
        "size_t\tft_strlen(const char *s);\n"
        "int\tft_lstsize(t_list *lst);\n"
        "#endif\n"
    )
    report = evaluate(libft, load_subjects()["libft"])
    achado = next(
        (f for f in report.findings
         if "Protótipo diferente" in f.title and "ft_lstsize" in f.title),
        None,
    )
    assert achado is not None, [f.title for f in report.findings]
    assert "unsigned int" in achado.why
    assert achado.subject_ref


def test_apanha_funcao_proibida(libft):
    (libft / "ft_strlen.c").write_text(
        '#include <string.h>\n#include "libft.h"\n\n'
        "size_t\tft_strlen(const char *s)\n{\n\treturn (strlen(s));\n}\n"
    )
    report = evaluate(libft, load_subjects()["libft"])
    assert any("não permitidas" in f.title and "strlen" in f.title
               for f in report.findings)


def test_nao_acusa_funcoes_internas_da_biblioteca(libft):
    """In a `.a`, `nm -u` lists what each member is missing — and a member may
    need something another member of the same archive defines.

    Without subtracting what the archive defines, the report accused the student
    of using 11 forbidden functions that were their own.
    """
    (libft / "ft_strdup.c").write_text(
        '#include <stdlib.h>\n#include "libft.h"\n\n'
        "char\t*ft_strdup(const char *s)\n{\n"
        "\tchar\t*out;\n\n"
        "\tout = malloc(ft_strlen(s) + 1);\n"
        "\treturn (out);\n}\n"
    )
    (libft / "libft.h").write_text(
        "#ifndef LIBFT_H\n# define LIBFT_H\n# include <stddef.h>\n"
        "size_t\tft_strlen(const char *s);\n"
        "char\t*ft_strdup(const char *s1);\n#endif\n"
    )
    texto = (libft / "Makefile").read_text().replace(
        "OBJS = ft_strlen.o", "OBJS = ft_strlen.o ft_strdup.o")
    (libft / "Makefile").write_text(texto)

    report = evaluate(libft, load_subjects()["libft"])
    proibidas = [f for f in report.findings if "não permitidas" in f.title]
    assert proibidas == [], [f.title for f in proibidas]


def test_apanha_fclean_incompleto(libft):
    texto = (libft / "Makefile").read_text().replace(
        "fclean: clean\n\trm -f $(NAME)", "fclean: clean")
    (libft / "Makefile").write_text(texto)
    report = evaluate(libft, load_subjects()["libft"])
    assert any("fclean" in f.title for f in report.findings)


def test_da_a_dica_do_bonus(libft):
    report = evaluate(libft, load_subjects()["libft"])
    dica = next((f for f in report.findings if "bonus" in f.title), None)
    assert dica is not None
    assert int(dica.severity) == 10, "é uma dica, não um bloqueio"


def test_uma_fase_que_rebenta_nao_mata_o_relatorio(libft, monkeypatch):
    from ft42.core import project

    def explodir(ctx):
        raise RuntimeError("boom")

    monkeypatch.setattr(project, "PIPELINE", (
        ("entregáveis", project.check_deliverables, True),
        ("a que explode", explodir, False),
        ("build", project.check_build, True),
    ))
    report = project.evaluate(libft, load_subjects()["libft"])
    avaria = next((f for f in report.findings if "não correu" in f.title), None)
    assert avaria is not None
    assert not avaria.fault.blames_student


# ===========================================================================
#  Against this repository's real projects
# ===========================================================================

REPO = Path("/home/cabral/Desktop/42-School")


def projeto_real(*candidatos: str) -> Path | None:
    """The first candidate that is a real project — not an empty shell.

    This machine's projects move around. The `Push_Swap2.0` moved from
    `milestone01/` into `milestone01/Push_Swap/` after a checkout took its
    sources and the copy came back from somewhere else; the old folder stayed
    there, empty. A test that fixes the path fails because of that and not
    because of an engine defect: it searches, and requires there to be sources
    and a Makefile before calling that a project.
    """
    for nome in candidatos:
        alvo = REPO / nome
        if not alvo.is_dir():
            continue
        if any(alvo.rglob("*.c")) and (alvo / "Makefile").is_file():
            return alvo
    return None


#: The first is the four-strategy version's, outside `42-School`: an absolute
#: path overrides `REPO` in the join. It is only read: `evaluate` works on a copy.
PUSH_SWAP_REAL = ("/home/cabral/Desktop/ps/Push_Swap",
                  "milestone01/Push_Swap",
                  "milestone01/Push_Swap/Push_Swap2.0",
                  "milestone01/Push_Swap2.0")
real = pytest.mark.skipif(
    not (REPO / "milestone00" / "Libft").is_dir(),
    reason="os projetos reais não estão nesta máquina",
)


@real
def test_nao_acusa_o_ft_lstsize_do_libft_real():
    """The opposite of what this test said before, and that is the point.

    This repository's `libft.h` declares `unsigned int ft_lstsize`, the ft42
    contract said `int`, and the engine accused a wrong prototype. Having read
    the subject (19.3), the one in the wrong was the contract. This test now
    guards the absence of the accusation: a false positive against correct code
    is the worst defect this tool can have.
    """
    alvo = REPO / "milestone00" / "Libft"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    report = evaluate(alvo, detect(alvo, load_subjects()))
    acusacoes = [f for f in report.findings
                 if "ft_lstsize" in f.title and "Protótipo" in f.title]
    assert acusacoes == [], [f.title for f in report.findings]
    exigido = next(p for p in load_subjects()["libft"].bonus_prototypes
                   if p.name == "ft_lstsize")
    assert "unsigned int" in exigido.declaration


@real
def test_avalia_projetos_de_colegas_sem_lhes_tocar():
    """The `Adm/` folder has colleagues' libfts, for evaluation."""
    import subprocess as sp

    def estado() -> str:
        """What git sees in `Adm/`, content included.

        Compared with **before**, and not with «clean»: whoever has work of
        their own to commit in there failed this test without ft42 touching
        anything.
        """
        return "".join(
            sp.run(["git", "--no-optional-locks", *args, "--", "Adm/"],
                   cwd=REPO, capture_output=True, text=True,
                   errors="replace").stdout
            for args in (["status", "--short"], ["diff"]))

    antes = estado()
    subjects = load_subjects()
    avaliados = 0
    for nome in ("jesrodri", "ppoco", "ppoco2"):
        alvo = REPO / "Adm" / nome
        if not alvo.is_dir():
            continue
        subject = detect(alvo, subjects)
        assert subject is not None, nome
        report = evaluate(alvo, subject)
        assert report.findings, f"{nome}: nenhum achado é suspeito"
        avaliados += 1
    assert avaliados >= 1

    assert estado() == antes, "o original foi tocado"


# ===========================================================================
#  The function harness
# ===========================================================================


PROJETOS = Path(__file__).resolve().parents[1] / "src" / "ft42" / "packs" / "projetos"
COMUM = PROJETOS / "comum"
HARNESS = PROJETOS / "libft" / "harness"


def test_a_infraestrutura_e_partilhada():
    """The `ft42.h` and `main.c` are common to all projects; the `teste_*.c` are
    per project. Before, they were duplicated per project."""
    assert (COMUM / "ft42.h").exists()
    assert (COMUM / "main.c").exists()
    for projeto in PROJETOS.iterdir():
        harness = projeto / "harness"
        if harness.is_dir():
            assert not (harness / "ft42.h").exists(), \
                f"{projeto.name}: duplica o ft42.h"


def test_o_harness_cobre_as_43_funcoes():
    testes = {t.stem.removeprefix("teste_") for t in HARNESS.glob("teste_*.c")}
    subject = load_subjects()["libft"]
    obrigatorias = {p.name for p in subject.prototypes}
    bonus = {p.name for p in subject.bonus_prototypes}
    assert obrigatorias <= testes, f"sem teste: {sorted(obrigatorias - testes)}"
    assert bonus <= testes, f"sem teste de bónus: {sorted(bonus - testes)}"
    assert len(testes) == 43


def test_o_lstmap_nao_exige_comportamento_indefinido():
    """An `f` that returns NULL is **not** an error.

    The subject does not say it is, and a NULL content is valid — `ft_lstnew`
    itself accepts it. An earlier version of this test required `ft_lstmap` to
    return NULL in that case, and failed correct code.
    """
    texto = (HARNESS / "teste_ft_lstmap.c").read_text()
    assert "NAO e um erro" in texto or "NÃO é um erro" in texto
    assert "interpor o malloc" in texto, "a limitação tem de estar documentada"


def test_bonus_ausente_nao_gera_dica(tmp_path):
    """The bonus functions are optional: their absence is not flagged."""
    projeto = _fake_libft(tmp_path / "libft")
    report = evaluate(projeto, load_subjects()["libft"])
    bonus = {p.name for p in load_subjects()["libft"].bonus_prototypes}
    dicas = [f.title for f in report.findings
             if "não está no teu projeto" in f.title]
    for nome in bonus:
        assert not any(nome in d for d in dicas), \
            f"{nome} é bónus, não devia gerar dica"


def test_nao_compara_com_comportamento_indefinido():
    """The libc `is*`, `toupper` and `tolower` with negative values are
    undefined behaviour: glibc indexes a table and returns anything. Comparing
    against that failed correct code in 127 of 384 cases.

    The reference has to be the **subject's definition**. It is the same lesson
    as `MESMO_SINAL` in `ft_strncmp`.
    """
    for nome in ("ft_isalpha", "ft_isdigit", "ft_isalnum", "ft_isprint",
                 "ft_isascii", "ft_toupper", "ft_tolower"):
        texto = (HARNESS / f"teste_{nome}.c").read_text()
        assert "ctype.h" not in texto, \
            f"{nome}: compara com a libc, que é UB para negativos"
        assert "referencia" in texto or "esperado =" in texto, \
            f"{nome}: sem referência própria"


def test_cada_teste_declara_a_funcao_que_testa():
    for teste in sorted(HARNESS.glob("teste_*.c")):
        nome = teste.stem.removeprefix("teste_")
        texto = teste.read_text()
        assert nome in texto, f"{teste.name} não chama {nome}"
        assert "void\ttestar(void)" in texto or "void testar(void)" in texto, \
            f"{teste.name} não define testar()"


def test_nao_depende_de_libbsd():
    """The `strnstr` is BSD-exclusive and libbsd is not on every machine.

    The tests have to bring their own reference, otherwise they do not compile.
    """
    for teste in sorted(HARNESS.glob("teste_*.c")):
        assert "bsd/string.h" not in teste.read_text(), teste.name


@real
def test_o_libft_real_passa_as_funcoes_testadas():
    alvo = REPO / "milestone00" / "Libft"
    report = evaluate(alvo, detect(alvo, load_subjects()))
    falhas = [f for f in report.findings
              if "caso(s) falhado" in f.title or "não compila" in f.title]
    assert falhas == [], [f.title for f in falhas]
    assert report.passed_cases >= 43


@pytest.mark.parametrize(
    "ficheiro,codigo,nome",
    [
        (
            "ft_strlcpy.c",
            '#include "libft.h"\n\n'
            "size_t\tft_strlcpy(char *dst, const char *src, size_t dsize)\n{\n"
            "\tsize_t\ti;\n\n\ti = 0;\n"
            "\twhile (src[i] && i < dsize)\n\t{\n\t\tdst[i] = src[i];\n"
            "\t\ti++;\n\t}\n\tdst[i] = '\\0';\n\treturn (i);\n}\n",
            "devolve o copiado em vez do comprimento da origem",
        ),
        (
            "ft_strncmp.c",
            '#include "libft.h"\n\n'
            "int\tft_strncmp(const char *s1, const char *s2, size_t n)\n{\n"
            "\tsize_t\ti;\n\n\ti = 0;\n"
            "\twhile (i < n && s1[i] && s1[i] == s2[i])\n\t\ti++;\n"
            "\tif (i == n)\n\t\treturn (0);\n"
            "\treturn ((char)s1[i] - (char)s2[i]);\n}\n",
            "compara como char com sinal em vez de unsigned",
        ),
        (
            "ft_memmove.c",
            '#include "libft.h"\n\n'
            "void\t*ft_memmove(void *dst, const void *src, size_t len)\n{\n"
            "\tsize_t\t\t\t\ti;\n\tunsigned char\t\t*d;\n"
            "\tconst unsigned char\t*s;\n\n"
            "\td = (unsigned char *)dst;\n\ts = (const unsigned char *)src;\n"
            "\ti = 0;\n\twhile (i < len)\n\t{\n\t\td[i] = s[i];\n\t\ti++;\n\t}\n"
            "\treturn (dst);\n}\n",
            "copia sempre para a frente, ignorando a sobreposição",
        ),
    ],
)
@real
def test_apanha_os_erros_classicos_do_libft(tmp_path, ficheiro, codigo, nome):
    """Real errors, from memory, written over this repository's libft."""
    import shutil

    alvo = tmp_path / "Libft"
    shutil.copytree(
        REPO / "milestone00" / "Libft", alvo,
        ignore=shutil.ignore_patterns(
            ".git", ".lixo", "pronto", "*.o", "*.a", "a.out"),
    )
    (alvo / ficheiro).write_text(codigo)

    report = evaluate(alvo, load_subjects()["libft"])
    achado = next(
        (f for f in report.findings
         if ficheiro[:-2] in f.title and "caso" in f.title),
        None,
    )
    assert achado is not None, f"não apanhou: {nome}"
    assert achado.evidence, "um caso falhado tem de dizer o que esperava"
    assert "man 3" in achado.fix


@real
def test_relatorio_diz_quantas_funcoes_passaram():
    alvo = REPO / "milestone00" / "Libft"
    report = evaluate(alvo, detect(alvo, load_subjects()))
    assert report.total_cases >= 43
    assert report.passed_cases == report.total_cases


# ===========================================================================
#  What git tracks is what the moulinette sees
# ===========================================================================


def test_artefacto_ignorado_pelo_git_nao_e_acusado(tmp_path):
    """A `.o` on disk but ignored by .gitignore is not delivered.

    Accusing it is a false positive, and it happened with ft_printf and
    push_swap: the objects were on disk from a build and properly ignored.
    """
    import subprocess as sp

    projeto = _fake_libft(tmp_path / "libft")
    (projeto / ".gitignore").write_text("*.o\n*.a\n")
    (projeto / "sobrou.o").write_bytes(b"obsoleto")
    sp.run(["git", "init", "-q"], cwd=projeto, check=True)
    sp.run(["git", "add", "-A"], cwd=projeto, check=True)
    sp.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
            "commit", "-qm", "x"], cwd=projeto, check=True)

    report = evaluate(projeto, load_subjects()["libft"])
    assert not any("não deviam ser entregues" in f.title
                   for f in report.findings)


def test_artefacto_seguido_pelo_git_e_acusado(tmp_path):
    """Without .gitignore, the `.o` enters the repository and the moulinette sees it."""
    import subprocess as sp

    projeto = _fake_libft(tmp_path / "libft")
    (projeto / "sobrou.o").write_bytes(b"obsoleto")
    sp.run(["git", "init", "-q"], cwd=projeto, check=True)
    sp.run(["git", "add", "-A", "-f"], cwd=projeto, check=True)
    sp.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
            "commit", "-qm", "x"], cwd=projeto, check=True)

    report = evaluate(projeto, load_subjects()["libft"])
    achado = next(
        (f for f in report.findings if "não deviam ser entregues" in f.title),
        None,
    )
    assert achado is not None
    assert "sobrou.o" in achado.title


def test_contrato_com_um_ficheiro_nao_deteta_copias(tmp_path):
    """With a contract that requires only the Makefile, any subfolder with a
    Makefile would count as a copy — and push_swap, which has Makefiles in test
    subfolders, gave six false positives."""
    projeto = tmp_path / "prog"
    projeto.mkdir()
    (projeto / "Makefile").write_text("all:\n\t@true\n")
    (projeto / "tests").mkdir()
    (projeto / "tests" / "Makefile").write_text("all:\n\t@true\n")
    assert project_copies(projeto, ("Makefile",)) == []
    assert project_copies(projeto, ("Makefile", "libft.h")) == []


# ===========================================================================
#  The three contracts
# ===========================================================================


def test_todos_os_contratos_tem_versao_e_notas():
    subjects = load_subjects()
    for subject in subjects.values():
        assert subject.version, subject.id
        assert subject.notes.strip(), f"{subject.id}: sem notas sobre o subject"


def test_o_ft_printf_proibe_o_printf():
    subject = load_subjects()["ft_printf"]
    assert "printf" not in (subject.allowed or ())
    # Without the stdarg macros there are no variadic functions.
    assert {"va_start", "va_arg", "va_end"} <= set(subject.allowed)


@real
def test_o_ft_printf_real_deste_repositorio_passa():
    """The version in `entregavel/` is the clean one; the root one is the working one."""
    alvo = REPO / "milestone01" / "ft_printf" / "entregavel"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    subject = detect(alvo, load_subjects())
    assert subject is not None and subject.id == "ft_printf"
    report = evaluate(alvo, subject)
    bloqueios = [f for f in report.findings if int(f.severity) >= 50]
    assert bloqueios == [], [f.title for f in bloqueios]


@real
def test_o_push_swap_real_e_reconhecido():
    alvo = projeto_real(*PUSH_SWAP_REAL)
    if alvo is None:
        pytest.skip("não está nesta máquina")
    subject = detect(alvo, load_subjects())
    assert subject is not None and subject.id == "push_swap"
    report = evaluate(alvo, subject)
    assert not any("make all" in f.title for f in report.findings)


# ===========================================================================
#  Projects without a Makefile (get_next_line)
# ===========================================================================


def _cabecalho_42(nome: str) -> str:
    """A valid 42 header, so the fixture passes the norminette.

    Copied from a real file in the repository instead of written by hand: the
    header's alignment is checked to the character, and a hand-made one fails.
    """
    modelo = REPO / "milestone00" / "Libft" / "ft_strlen.c"
    if not modelo.exists():
        pytest.skip("sem um cabeçalho real para copiar")
    texto = modelo.read_text()
    return texto[: texto.index("#include")]


def _fake_gnl(root: Path) -> Path:
    """The form of a get_next_line. What it does is in `test_get_next_line`."""
    shutil.copytree(Path(__file__).parent / "dados" / "gnl" / "juncao", root)
    return root


def test_o_contrato_do_gnl_nao_leva_makefile():
    subject = load_subjects()["get_next_line"]
    assert subject.produces == ""
    assert "Makefile" not in subject.required_files
    assert len(subject.sources) == 2
    # BUFFER_SIZE is where the bugs hide; 1 and 1000000 are the extremes.
    assert "BUFFER_SIZE=1" in subject.defines
    assert any("1000000" in d for d in subject.defines)


def test_deteta_um_gnl(tmp_path):
    projeto = _fake_gnl(tmp_path / "gnl")
    subject = detect(projeto, load_subjects())
    assert subject is not None and subject.id == "get_next_line"


def test_gnl_apanha_erro_so_visivel_com_um_buffer_size(tmp_path):
    """This is why it compiles once per `-D`: a `[BUFFER_SIZE - 2]` compiles with
    42 and fails with 1."""
    projeto = _fake_gnl(tmp_path / "gnl")
    (projeto / "get_next_line.c").write_text(
        '#include "get_next_line.h"\n\n'
        "char\t*get_next_line(int fd)\n{\n"
        "\tstatic char\tresto[BUFFER_SIZE - 2];\n\n"
        "\tif (fd < 0)\n\t\treturn (NULL);\n"
        "\tif (gnl_len(resto) > 0)\n\t\tresto[0] = '\\0';\n"
        "\treturn (NULL);\n}\n"
    )
    report = evaluate(projeto, load_subjects()["get_next_line"], only={"build"})
    achado = next(
        (f for f in report.findings if "não compila" in f.title), None
    )
    assert achado is not None
    assert "BUFFER_SIZE=1" in achado.title


def test_gnl_apanha_fonte_em_falta(tmp_path):
    projeto = _fake_gnl(tmp_path / "gnl")
    (projeto / "get_next_line_utils.c").unlink()
    report = evaluate(projeto, load_subjects()["get_next_line"])
    assert any("em falta" in f.title for f in report.findings)


def test_compila_cada_fonte_em_separado(tmp_path):
    """`cc -c a.c b.c -o algo` is invalid: you cannot give `-o` with `-c` and
    several files. The first version of this reported "does not compile" on
    perfectly correct code."""
    projeto = _fake_gnl(tmp_path / "gnl")
    report = evaluate(projeto, load_subjects()["get_next_line"], only={"build"})
    assert not any("cannot specify" in (f.evidence or "")
                   for f in report.findings)




# ===========================================================================
#  The ft_printf harness
# ===========================================================================


PRINTF_HARNESS = PROJETOS / "ft_printf" / "harness"


def test_o_harness_do_printf_existe():
    testes = sorted(PRINTF_HARNESS.glob("teste_*.c"))
    assert len(testes) == 2
    texto = (PRINTF_HARNESS / "teste_ft_printf.c").read_text()
    # The nine mandatory conversions.
    for conversao in ("%c", "%s", "%d", "%i", "%u", "%x", "%X", "%%"):
        assert conversao in texto, f"não testa {conversao}"
    assert "%p" in (PRINTF_HARNESS / "teste_ft_printf_ptr.c").read_text()


def test_o_harness_do_printf_compara_em_processos_separados():
    """The `printf` buffers and `write` does not.

    Without `fflush` between the two sides, the blocks come out swapped and the
    comparison gives a false negative. It is the trap we measured in this
    project's first probe, and `CAPTURA_STDOUT` exists because of it.
    """
    comum = (COMUM / "ft42.h").read_text()
    assert "CAPTURA_STDOUT" in comum
    assert "fflush(stdout)" in comum
    assert comum.count("fflush(stdout)") >= 2, "antes e depois da chamada"


def test_o_harness_testa_os_limites():
    texto = (PRINTF_HARNESS / "teste_ft_printf.c").read_text()
    assert "INT_MIN" in texto, "o caso que quase todos erram"
    assert "4294967295" in texto, "UINT_MAX"
    assert "NULL" in texto, "%s com NULL, que a moulinette testa"


@real
def test_o_ft_printf_real_passa_os_testes_funcionais():
    alvo = REPO / "milestone01" / "ft_printf" / "entregavel"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    report = evaluate(alvo, load_subjects()["ft_printf"])
    falhas = [f for f in report.findings
              if "caso(s) falhado" in f.title or "não compila" in f.title]
    assert falhas == [], [f"{f.title}: {f.evidence[:300]}" for f in falhas]
    assert report.passed_cases == report.total_cases == 2


@pytest.mark.parametrize(
    "ficheiro,corpo,nome",
    [
        (
            "ft_print_char.c",
            "int\tft_print_char(va_list args)\n{\n\tchar\tc;\n\n"
            "\tc = (char)va_arg(args, int);\n\twrite(1, &c, 1);\n"
            "\treturn (0);\n}\n",
            "devolve 0 em vez de 1, e o contador perde-se",
        ),
        (
            "ft_print_nbr.c",
            "int\tft_print_nbr(va_list args)\n{\n\tint\tn;\n\tint\tlen;\n\n"
            "\tn = va_arg(args, int);\n\tlen = 0;\n\tif (n < 0)\n\t{\n"
            "\t\tlen += write(1, \"-\", 1);\n\t\tn = -n;\n\t}\n"
            "\treturn (len + ft_putbase((unsigned long)n, \"0123456789\"));\n}\n",
            "nega o INT_MIN antes de imprimir",
        ),
    ],
)
@real
def test_o_harness_do_printf_apanha_erros_classicos(
    tmp_path, ficheiro, corpo, nome
):
    import shutil

    origem = REPO / "milestone01" / "ft_printf" / "entregavel"
    if not origem.is_dir():
        pytest.skip("não está nesta máquina")
    alvo = tmp_path / "entregavel"
    shutil.copytree(
        origem, alvo,
        ignore=shutil.ignore_patterns("*.o", "*.a", "a.out"),
    )
    (alvo / ficheiro).write_text(
        _cabecalho_42(ficheiro) + '#include "ft_printf.h"\n\n' + corpo
    )

    report = evaluate(alvo, load_subjects()["ft_printf"])
    achado = next(
        (f for f in report.findings if "caso(s) falhado" in f.title), None
    )
    assert achado is not None, f"não apanhou: {nome}"
    assert achado.evidence


# ===========================================================================
#  The push_swap verifier
# ===========================================================================


def _verificador(nome: str):
    """Loads a project's verifier, the way the pipeline loads it."""
    import importlib.util

    caminho = PROJETOS / nome / "verificar.py"
    spec = importlib.util.spec_from_file_location(f"v_{nome}", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_o_replay_e_o_oraculo_do_push_swap():
    """There is no single right output: there are many valid sequences for the
    same input. What matters is the effect of applying them."""
    v = _verificador("push_swap")

    certo, _ = v.replay([2, 1], ["sa"])
    assert certo

    certo, porque = v.replay([2, 1], [])
    assert not certo and "ordenada" in porque

    certo, porque = v.replay([2, 1], ["pb"])
    assert not certo and "B não ficou vazia" in porque

    certo, porque = v.replay([2, 1], ["xx"])
    assert not certo and "desconhecida" in porque

    # A longer sequence that also sorts.
    certo, _ = v.replay([3, 2, 1], ["sa", "rra"])
    assert certo


@pytest.mark.parametrize(
    "op,antes,depois",
    [
        ("sa", ([1, 2, 3], []), ([2, 1, 3], [])),
        ("sb", ([], [1, 2]), ([], [2, 1])),
        ("ss", ([1, 2], [3, 4]), ([2, 1], [4, 3])),
        ("pa", ([1], [2]), ([2, 1], [])),
        ("pb", ([1, 2], []), ([2], [1])),
        ("ra", ([1, 2, 3], []), ([2, 3, 1], [])),
        ("rb", ([], [1, 2, 3]), ([], [2, 3, 1])),
        ("rr", ([1, 2], [3, 4]), ([2, 1], [4, 3])),
        ("rra", ([1, 2, 3], []), ([3, 1, 2], [])),
        ("rrb", ([], [1, 2, 3]), ([], [3, 1, 2])),
        ("rrr", ([1, 2], [3, 4]), ([2, 1], [4, 3])),
        # On a stack with fewer than two elements, they do nothing.
        ("sa", ([1], []), ([1], [])),
        ("ra", ([1], []), ([1], [])),
        ("pa", ([1], []), ([1], [])),
    ],
)
def test_cada_operacao_faz_o_que_deve(op, antes, depois):
    v = _verificador("push_swap")
    a, b = list(antes[0]), list(antes[1])
    v.aplicar(a, b, op)
    assert (a, b) == (list(depois[0]), list(depois[1])), op


def test_o_verificador_apanha_um_programa_errado(tmp_path):
    v = _verificador("push_swap")
    falso = tmp_path / "push_swap"
    falso.write_text("#!/bin/bash\necho sa\necho sa\n")
    falso.chmod(0o755)

    report = Report(target="x")
    assert v.verificar(falso, report) is False
    #: Repeated cases are grouped into one finding with the count: few findings,
    #: but each says how many cases failed.
    assert len(report.findings) >= 5
    assert any("não ordenam" in f.title and "e mais" in f.title
               for f in report.findings)
    assert any("já ordenada" in f.title for f in report.findings)


def test_o_verificador_exige_error_no_stderr(tmp_path):
    """The subject asks for `Error` on **stderr**, and empty stdout."""
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    falso = tmp_path / "push_swap"
    # Sorts something wrong, but what is tested here is the error on stdout.
    falso.write_text(
        "#!/bin/bash\n"
        'if [ "$#" -eq 0 ]; then exit 0; fi\n'
        'echo Error\n'          # on stdout, and it should be on stderr
        "exit 1\n"
    )
    falso.chmod(0o755)

    report = Report(target="x")
    v.verificar(falso, report)
    assert any("sem `Error` no stderr" in f.title for f in report.findings)
    assert any("escreveu no stdout" in f.title for f in report.findings)


@real
def test_o_push_swap_real_passa_o_verificador():
    alvo = projeto_real(*PUSH_SWAP_REAL)
    if alvo is None:
        pytest.skip("não está nesta máquina")
    report = evaluate(alvo, load_subjects()["push_swap"])
    falhas = [f for f in report.findings if int(f.severity) == 40]
    assert falhas == [], [f"{f.title}: {f.why}" for f in falhas]


def test_o_mecanismo_de_verificador_e_opcional(tmp_path):
    """A project without `verificar.py` is not affected."""
    projeto = _fake_libft(tmp_path / "libft")
    report = evaluate(projeto, load_subjects()["libft"])
    assert not any("não ordenam" in f.title for f in report.findings)


# ===========================================================================
#  Born2beroot: a project that is not evaluated from the outside
# ===========================================================================


def test_o_contrato_do_born2beroot_e_de_auditoria():
    subject = load_subjects()["born2beroot"]
    assert subject.audit_only
    assert subject.produces == ""
    assert subject.norm is False
    assert subject.required_files == ("signature.txt",)


def test_ha_um_script_de_auditoria():
    from ft42.core.project import audit_script

    script = audit_script(load_subjects()["born2beroot"])
    assert script is not None and script.exists()
    texto = script.read_text()
    # What the defense asks, in order of weight.
    for esperado in (
        "4242", "PermitRootLogin", "lvm", "ufw",
        "PASS_MAX_DAYS", "minlen", "user42", "passwd_tries",
        "monitoring.sh", "SHA-1",
    ):
        assert esperado in texto, f"a auditoria não verifica {esperado}"


def test_o_script_de_auditoria_tem_sintaxe_valida():
    from ft42.core import runner
    from ft42.core.project import audit_script

    script = audit_script(load_subjects()["born2beroot"])
    resultado = runner.run(["bash", "-n", str(script)], timeout=20)
    assert resultado.ok, resultado.stderr


def test_o_script_de_auditoria_corre_de_facto(tmp_path):
    """Runs it on this machine, which is not a Born2beroot VM.

    It is not expected to pass — it is expected to **run to the end** and say
    what is missing, instead of crashing midway. An audit script that crashes is
    worse than none.
    """
    from ft42.core import runner
    from ft42.core.project import audit_script

    original = audit_script(load_subjects()["born2beroot"]).read_text()
    # Without the root guard, to go through all the checks.
    copia = tmp_path / "auditoria.sh"
    copia.write_text(original.replace('if [ "$(id -u)" != "0" ]', "if false"))

    resultado = runner.run(["bash", str(copia)], timeout=120)
    assert not resultado.crashed, resultado.diagnosis
    assert not resultado.timed_out, "o `find /` era lento; devia estar limitado"
    assert "RESUMO" in resultado.stdout, "não chegou ao fim"
    assert "SISTEMA" in resultado.stdout
    assert "certo(s)" in resultado.stdout
    # On this machine there are things to fix, so it exits with an error.
    assert resultado.status == 1


def test_o_script_diz_o_que_nao_consegue_verificar():
    """An audit that does not distinguish "it is right" from "I do not know" lies."""
    from ft42.core.project import audit_script

    texto = audit_script(load_subjects()["born2beroot"]).read_text()
    assert "NÃO CONSEGUE VERIFICAR" in texto
    assert "ÚLTIMO lugar" in texto, "o erro do hash gerado antes de ligar a VM"


def test_um_projeto_de_auditoria_nao_devolve_relatorio_vazio(tmp_path):
    """An empty report would read as "all is well"."""
    projeto = tmp_path / "b2br"
    projeto.mkdir()
    (projeto / "signature.txt").write_text("deadbeef\n")

    subject = detect(projeto, load_subjects())
    assert subject is not None and subject.id == "born2beroot"

    report = evaluate(projeto, subject)
    assert report.findings, "não disse nada"
    dica = report.findings[0]
    assert "não se avalia de fora" in dica.title
    assert "auditoria.sh" in dica.fix
    # It is not the student's fault: it is a limitation of the tool.
    assert not dica.counts_against_student


def test_falta_o_signature_txt(tmp_path):
    projeto = tmp_path / "b2br"
    projeto.mkdir()
    (projeto / "monitoring.sh").write_text("#!/bin/bash\n")

    subject = detect(projeto, load_subjects())
    assert subject is not None and subject.id == "born2beroot", \
        "sem o entregável, devia reconhecer-se pelo monitoring.sh"

    report = evaluate(projeto, subject)
    achado = next(f for f in report.findings if "em falta" in f.title)
    assert "signature.txt" in achado.title
    assert "ÚLTIMO lugar" in achado.fix


def test_detect_files_nao_afeta_os_outros_projetos(tmp_path):
    """Recognizing a project that is missing the deliverable cannot make the
    detection permissive on the others."""
    vazio = tmp_path / "nada"
    vazio.mkdir()
    (vazio / "qualquer.c").write_text("int main(void){return (0);}\n")
    assert detect(vazio, load_subjects()) is None


def test_os_contratos_carregam():
    subjects = load_subjects()
    em_c = {k for k, s in subjects.items() if s.linguagem == "c"}
    assert em_c == {"libft", "ft_printf", "push_swap", "get_next_line",
                    "born2beroot", "codexion"}
    assert sum(s.linguagem == "python" for s in subjects.values()) == 17
    assert {k for k, s in subjects.items()
            if s.linguagem == "docker"} == {"inception"}


# ===========================================================================
#  Memory safety, and the premise that makes it attributable
# ===========================================================================


@real
def test_o_harness_nao_tem_fugas():
    """The premise that all leak attribution depends on.

    The `malloc ← ft_strdup ← teste` stack is the same in two cases: the test
    did not free what it received, or `ft_strdup` lost memory inside. It does
    not distinguish them.

    With a harness **proven** free of leaks, the first case does not exist and
    what remains is the second — and only for that reason can the student be
    blamed. This test is that proof, and if it fails the pipeline's
    `trust_harness=True` stops being legitimate.

    This is how francinette failed: its harness had a `malloc(15)` without a
    `free` in its own `main.c`, and the leak was attributed to the student.
    """
    alvo = REPO / "milestone00" / "Libft"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")

    report = evaluate(alvo, load_subjects()["libft"])
    fugas = [f for f in report.findings if int(f.severity) == 30]
    assert fugas == [], [
        f"{f.title} ({f.fault.name})\n{f.evidence[:400]}" for f in fugas
    ]


def test_a_fase_de_memoria_esta_no_pipeline():
    """The sanitizer flags existed, the module that assigns blame existed and was
    tested, and **nothing called either one**.

    Memory safety is one of the project's four declared requirements, and the
    pipeline only told the student to run the sanitizer themselves.
    """
    from ft42.core.project import PIPELINE, check_memory

    nomes = [nome for nome, _, _ in PIPELINE]
    assert "memória" in nomes
    fases = [fase for _, fase, _ in PIPELINE]
    assert check_memory in fases
    #: After the functions: no point running the sanitizer over code already
    #: known not to compile or not to pass.
    assert nomes.index("memória") > nomes.index("funções")


def test_o_sanitizer_e_de_facto_usado():
    """`runner.SANITIZE` was dead code: nobody passed `sanitize=True`."""
    import inspect

    from ft42.core import project

    fonte = inspect.getsource(project.check_memory)
    assert "sanitize=True" in fonte
    assert "findings_from_memory_output" in fonte
    assert "trust_harness=True" in fonte


@pytest.mark.parametrize(
    "ficheiro,corpo,nome",
    [
        (
            "ft_strdup.c",
            "char\t*ft_strdup(const char *s)\n{\n\tchar\t*copia;\n"
            "\tsize_t\ti;\n\n\tif (!malloc(32))\n\t\treturn (NULL);\n"
            "\tcopia = malloc(ft_strlen(s) + 1);\n\tif (!copia)\n"
            "\t\treturn (NULL);\n\ti = 0;\n\twhile (s[i])\n\t{\n"
            "\t\tcopia[i] = s[i];\n\t\ti++;\n\t}\n\tcopia[i] = '\\0';\n"
            "\treturn (copia);\n}\n",
            "perde 32 bytes dentro do ft_strdup",
        ),
    ],
)
@real
def test_apanha_uma_fuga_do_aluno(tmp_path, ficheiro, corpo, nome):
    import shutil

    origem = REPO / "milestone00" / "Libft"
    if not origem.is_dir():
        pytest.skip("não está nesta máquina")
    alvo = tmp_path / "Libft"
    shutil.copytree(
        origem, alvo,
        ignore=shutil.ignore_patterns(
            "*.o", "*.a", "a.out", ".git", ".lixo", "pronto"),
    )
    (alvo / ficheiro).write_text(
        _cabecalho_42(ficheiro) + '#include "libft.h"\n\n' + corpo
    )

    report = evaluate(alvo, load_subjects()["libft"])
    fugas = [f for f in report.findings if int(f.severity) == 30]
    assert fugas, f"não apanhou: {nome}"
    assert any(f.counts_against_student for f in fugas), \
        "apanhou a fuga mas não a atribuiu ao aluno"
    assert report.exit_code == 1


def test_uma_fuga_do_harness_nao_conta_contra_o_aluno(tmp_path):
    """Without the proven-harness premise, ownership is followed: when in doubt,
    nobody is blamed."""
    from ft42.core.attribution import Attributor, findings_from_memory_output
    from ft42.core.verdict import Fault

    trace = (
        "Direct leak of 16 byte(s) in 1 object(s) allocated from:\n"
        "    #0 0x1 in malloc asan_malloc_linux.cpp:67\n"
        "    #1 0x2 in ft_lstnew /tmp/aluno/ft_lstnew.c:19\n"
        "    #2 0x3 in testar /tmp/harness/teste.c:29\n"
        "    #3 0x4 in main /tmp/harness/main.c:12\n"
    )
    duvidoso = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
        trust_harness=False,
    )
    achado = findings_from_memory_output(trace, duvidoso)[0]
    assert achado.fault is Fault.HARNESS
    assert not achado.counts_against_student

    #: With the harness proven clean, the same trace is the student's.
    confiado = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
        trust_harness=True,
    )
    achado = findings_from_memory_output(trace, confiado)[0]
    assert achado.fault is Fault.STUDENT
    assert achado.counts_against_student


# ===========================================================================
#  Performance: in push_swap, it is the grade
# ===========================================================================


@pytest.mark.parametrize(
    "tamanho,operacoes,faixa",
    [
        (100, 600, "excelente"), (100, 699, "excelente"), (100, 700, "bom"),
        (100, 1499, "bom"), (100, 1500, "passa"), (100, 1999, "passa"),
        (100, 2000, "chumba"),
        (500, 5499, "excelente"), (500, 5500, "bom"), (500, 7999, "bom"),
        (500, 8000, "passa"), (500, 11999, "passa"), (500, 12000, "chumba"),
    ],
)
def test_as_faixas_do_push_swap(tamanho, operacoes, faixa):
    """The bands from the four-strategy subject's «Performance Benchmark»
    section: the limits are strict («less than»)."""
    v = _verificador("push_swap")
    assert v.nota(tamanho, operacoes)[0] == faixa


def test_a_faixa_acima_diz_o_alvo():
    v = _verificador("push_swap")
    assert v.nota(100, 850) == ("bom", 700)
    assert v.nota(500, 13000) == ("chumba", 12000)
    # In the best band there is no band above.
    assert v.nota(100, 600)[1] is None


def test_varias_amostras_por_tamanho():
    """A single sample says nothing about the algorithm: it says about the luck
    of that permutation. What counts is the worst."""
    v = _verificador("push_swap")
    assert v.AMOSTRAS >= 3
    fonte = (PROJETOS / "push_swap" / "verificar.py").read_text()
    assert "random.Random(1000 + semente)" in fonte, \
        "as sementes têm de ser fixas: uma falha que não se repete não se corrige"


def test_um_push_swap_lento_e_correcto_chumba_no_desempenho(tmp_path):
    """Correct but inefficient: the operations sort, and it stays below «passa».
    It accepts the flags and ignores them: what is tested is performance.
    """
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    lento = tmp_path / "lento.py"
    lento.write_text(
        "import sys\n"
        "args = [a for a in sys.argv[1:] if a not in (\n"
        "    '--simple', '--medium', '--complex', '--adaptive', '--bench')]\n"
        "if not args:\n    sys.exit(0)\n"
        "try:\n    vals = [int(a) for a in args]\n"
        "except ValueError:\n"
        "    print('Error', file=sys.stderr); sys.exit(1)\n"
        "if len(set(vals)) != len(vals) or any(\n"
        "        v < -2**31 or v > 2**31 - 1 for v in vals):\n"
        "    print('Error', file=sys.stderr); sys.exit(1)\n"
        "if vals == sorted(vals):\n    sys.exit(0)\n"
        "a, b, ops = list(vals), [], []\n"
        "def op(n):\n"
        "    ops.append(n)\n"
        "    if n == 'ra' and len(a) >= 2: a.append(a.pop(0))\n"
        "    elif n == 'pb' and a: b.insert(0, a.pop(0))\n"
        "    elif n == 'pa' and b: a.insert(0, b.pop(0))\n"
        "while a:\n"
        "    menor = min(a)\n"
        "    while a[0] != menor: op('ra')\n"
        "    op('pb')\n"
        "while b: op('pa')\n"
        "print('\\n'.join(ops))\n"
    )
    falso = tmp_path / "push_swap"
    falso.write_text(f'#!/bin/bash\nexec python3 "{lento}" "$@"\n')
    falso.chmod(0o755)

    report = Report(target="push_swap")
    assert v.verificar(falso, report) is False

    #: Sorts correctly: no correctness failure.
    assert not any("não ordenam" in f.title for f in report.findings)

    desempenho = [f for f in report.findings if "acima do mínimo" in f.title]
    assert len(desempenho) == 2, [f.title for f in report.findings]
    for achado in desempenho:
        assert "amostras" in achado.why
        assert "Faixas do subject" in achado.why
        assert "operações a menos" in achado.fix
        assert int(achado.severity) == 40, "abaixo de «passa» não valida"


@real
def test_o_push_swap_real_e_excelente():
    alvo = projeto_real(*PUSH_SWAP_REAL)
    if alvo is None:
        pytest.skip("não está nesta máquina")
    report = evaluate(alvo, load_subjects()["push_swap"])
    desempenho = [f for f in report.findings
                  if "números:" in f.title and "operações" in f.title]
    assert len(desempenho) == 2, [f.title for f in report.findings]
    for achado in desempenho:
        assert "excelente" in achado.title
        assert int(achado.severity) == 10, "excelente é uma dica, não um aviso"


# ===========================================================================
#  push_swap: the four strategies, the disorder, the --bench and the checker
# ===========================================================================

#: A fake and correct push_swap, in Python: it sorts by selection, accepts the
#: flags and writes the --bench as the subject asks. The errors planted in the
#: tests swap one line of it, so each test has a single defect.
_PS_FALSO = """
import itertools, sys
FLAGS = {'--simple': ('Simple', 'O(n^2)'), '--medium': ('Medium', 'O(n√n)'),
         '--complex': ('Complex', 'O(n log n)'), '--adaptive': None}
args, estrategia, bench = sys.argv[1:], '--adaptive', False
while args and (args[0] in FLAGS or args[0] == '--bench'):
    if args[0] == '--bench':
        bench = True
    else:
        estrategia = args[0]
    args = args[1:]
if not args:
    sys.exit(0)
try:
    vals = [int(a) for a in args]
except ValueError:
    print('Error', file=sys.stderr); sys.exit(1)
if len(set(vals)) != len(vals) or any(
        v < -2**31 or v > 2**31 - 1 for v in vals):
    print('Error', file=sys.stderr); sys.exit(1)
pares = len(vals) * (len(vals) - 1) // 2
erros = sum(1 for i, j in itertools.combinations(range(len(vals)), 2)
            if vals[i] > vals[j])
d = erros / pares if pares else 0.0
a, b, ops = list(vals), [], []
def op(n):
    ops.append(n)
    if n == 'ra' and len(a) >= 2: a.append(a.pop(0))
    elif n == 'rra' and len(a) >= 2: a.insert(0, a.pop())
    elif n == 'pb' and a: b.insert(0, a.pop(0))
    elif n == 'pa' and b: a.insert(0, b.pop(0))
if a != sorted(a):
    while a:
        i = a.index(min(a))
        if i <= len(a) // 2:
            for _ in range(i): op('ra')
        else:
            for _ in range(len(a) - i): op('rra')
        op('pb')
    while b: op('pa')
sys.stdout.write(''.join(o + '\\n' for o in ops))
if bench:
    if FLAGS[estrategia]:
        nome, classe = FLAGS[estrategia]
    else:
        nome = 'Adaptive'
        classe = 'O(n^2)' if d < 0.2 else 'O(n√n)' if d < 0.5 else 'O(n log n)'
    DESORDEM = d
    TOTAL = len(ops)
    sys.stderr.write(f'[bench] disorder: {DESORDEM * 100:.2f}%\\n')
    sys.stderr.write(f'[bench] strategy: {nome} / {classe}\\n')
    sys.stderr.write(f'[bench] total_ops: {TOTAL}\\n[bench]')
    for o in ('sa','sb','ss','pa','pb','ra','rb','rr','rra','rrb','rrr'):
        sys.stderr.write(f' {o}: {ops.count(o)}')
    sys.stderr.write('\\n')
"""


def _push_swap_falso(pasta: Path, troca: tuple[str, str] | None = None,
                     nome: str = "push_swap") -> Path:
    fonte = _PS_FALSO
    if troca:
        assert troca[0] in fonte, troca[0]
        fonte = fonte.replace(troca[0], troca[1])
    script = pasta / f"{nome}.py"
    script.write_text(fonte)
    binario = pasta / nome
    binario.write_text(f'#!/bin/bash\nexec python3 "{script}" "$@"\n')
    binario.chmod(0o755)
    return binario


def test_ler_bench_no_formato_do_projeto_real():
    v = _verificador("push_swap")
    bench = v.ler_bench(
        "[bench] disorder: 53.41%\n"
        "[bench] strategy: Medium / O(n√n)\n"
        "[bench] total_ops: 548\n"
        "[bench] sa: 20 sb: 0 ss: 0 pa: 100 pb: 100\n"
        "[bench] ra: 105 rb: 96 rr: 19 rra: 0 rrb: 108 rrr: 0\n")
    assert bench.desordem == 53.41 and bench.duas_casas
    assert bench.classes == {"O(n√n)"}
    assert bench.total == 548
    assert bench.contagens == {"sa": 20, "sb": 0, "ss": 0, "pa": 100,
                               "pb": 100, "ra": 105, "rb": 96, "rr": 19,
                               "rra": 0, "rrb": 108, "rrr": 0}


def test_ler_bench_noutro_formato():
    """The subject says what to show, not how: one line per operation, `=`
    instead of `:`, and `ra` cannot match inside `rra`."""
    v = _verificador("push_swap")
    texto = ("Disorder = 7.5 %\nStrategy: adaptive, O(n * log(n))\n"
             "Total operations = 12\n"
             + "".join(f"{o} = {i}\n" for i, o in enumerate(
                 ("rra", "rrb", "rrr", "sa", "sb", "ss", "pa", "pb", "ra",
                  "rb", "rr"))))
    bench = v.ler_bench(texto)
    assert bench.desordem == 7.5 and not bench.duas_casas
    assert bench.classes == {"O(n log n)"}
    assert bench.total == 12
    assert bench.contagens["rra"] == 0 and bench.contagens["ra"] == 8
    assert bench.contagens["rr"] == 10 and bench.contagens["rrr"] == 2


@pytest.mark.parametrize("texto,classe", [
    ("O(n^2)", "O(n²)"), ("O(n²)", "O(n²)"), ("O(n*n)", "O(n²)"),
    ("O(n√n)", "O(n√n)"), ("O(n sqrt n)", "O(n√n)"),
    ("O(n * sqrt(n))", "O(n√n)"), ("O(n^1.5)", "O(n√n)"),
    ("O(n log n)", "O(n log n)"), ("O(nlog(n))", "O(n log n)"),
    ("O(n)", None),
])
def test_as_grafias_das_classes(texto, classe):
    v = _verificador("push_swap")
    bench = v.ler_bench(texto)
    assert bench.classes == ({classe} if classe else set())


def test_a_desordem_e_os_regimes_do_subject():
    v = _verificador("push_swap")
    assert v.desordem([1, 2, 3]) == 0
    assert v.desordem([3, 2, 1]) == 1
    assert v.desordem([2, 1, 3]) == pytest.approx(1 / 3)
    assert v.desordem([7]) == 0
    assert v.regime(0.199) == "O(n²)"
    assert v.regime(0.2) == "O(n√n)"
    assert v.regime(0.499) == "O(n√n)"
    assert v.regime(0.5) == "O(n log n)"


@pytest.mark.parametrize("minimo,maximo", [(0.05, 0.15), (0.28, 0.42),
                                           (0.6, 0.85)])
def test_entradas_com_a_desordem_pedida(minimo, maximo):
    import random as _random

    v = _verificador("push_swap")
    valores = v.com_desordem(100, minimo, maximo, _random.Random(3))
    assert minimo <= v.desordem(valores) <= maximo
    assert len(set(valores)) == 100


@pytest.mark.parametrize("saida,certo", [
    ("", True), ("sa\n", True), ("sa\npb\nrra\n", True),
    ("sa", False), ("sa \n", False), ("sa\n\npb\n", False),
    ("sa pb\n", False), ("ok\n", False),
])
def test_o_formato_da_saida(saida, certo):
    """«Operations must be separated by a \\n and nothing else.»"""
    v = _verificador("push_swap")
    assert (v.formato_valido(saida) == "") is certo


def test_um_push_swap_correcto_passa_o_bench(tmp_path):
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    report = Report(target="x")
    assert v._bench(_push_swap_falso(tmp_path), report), \
        [f"{f.title}: {f.why}" for f in report.findings]
    assert not [f for f in report.findings if int(f.severity) >= 20]


@pytest.mark.parametrize("troca,procura", [
    (("TOTAL = len(ops)", "TOTAL = len(ops) + 1"), "o bench diz"),
    (("DESORDEM = d", "DESORDEM = 0.0"), "devia ser"),
    (("{DESORDEM * 100:.2f}%", "{DESORDEM * 100:.1f}%"), "duas casas"),
    (("for o in ('sa','sb',", "for o in ('sb',"), "falta a contagem de sa"),
    (("'--complex': ('Complex', 'O(n log n)')",
      "'--complex': ('Complex', 'O(n^2)')"), "esperava O(n log n)"),
    (("classe = 'O(n^2)' if d < 0.2", "classe = 'O(n log n)' if d < 0.2"),
     "esperava O(n²)"),
    (("if bench:", "if False:"), "o stderr está vazio"),
])
def test_o_bench_apanha_cada_defeito(tmp_path, troca, procura):
    """One planted defect at a time, in a push_swap that is otherwise correct:
    each one has to be caught, and by the right finding."""
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    report = Report(target="x")
    v._bench(_push_swap_falso(tmp_path, troca), report)
    assert any(procura in f.title for f in report.findings), \
        [f.title for f in report.findings]


def test_uma_flag_que_nao_ordena_e_apanhada(tmp_path):
    """«Any selector flag should work regardless of input size or disorder.»
    Here --medium returns the stack unsorted."""
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    falso = _push_swap_falso(tmp_path, ("if a != sorted(a):",
                                        "if a != sorted(a) and estrategia "
                                        "!= '--medium':"))
    report = Report(target="x")
    ok, _ = v._estrategias(falso, report)
    assert not ok
    titulos = [f.title for f in report.findings]
    assert any(t.startswith("--medium:") and "não ordenam" in t
               for t in titulos), titulos
    assert not any(t.startswith(("--simple", "--complex", "--adaptive"))
                   for t in titulos), titulos


def test_o_crescimento_denuncia_um_chunk_sort_de_largura_fixa():
    """Measured on the real project with the window fixed at 8: ×55.7 from 100 to
    1000, against ×31.6 for O(n√n). The real one gave ×23, and quick sort ×15.7
    — above the theoretical ×15, hence the margin."""
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    report = Report(target="x")
    v._crescimento({
        "--medium": {100: [566], 1000: [31511]},
        "--complex": {100: [599], 1000: [9403]},
        "--simple": {100: [576], 1000: [14215]},
    }, report)
    assert [f.title.split(":")[0] for f in report.findings] == ["--medium"]
    assert int(report.findings[0].severity) == 20


_CHECKER_FALSO = """
import sys
OPS = {'sa','sb','ss','pa','pb','ra','rb','rr','rra','rrb','rrr'}
args = sys.argv[1:]
if not args:
    sys.exit(0)
try:
    a = [int(x) for x in args]
    assert len(set(a)) == len(a) and all(-2**31 <= x < 2**31 for x in a)
except (ValueError, AssertionError):
    print('Error', file=sys.stderr); sys.exit(1)
linhas = sys.stdin.read().split('\\n')
if linhas[-1] == '':
    linhas.pop()
b = []
for op in linhas:
    if op not in OPS:
        print('Error', file=sys.stderr); sys.exit(1)
    if op in ('sa', 'ss') and len(a) > 1: a[0], a[1] = a[1], a[0]
    if op in ('sb', 'ss') and len(b) > 1: b[0], b[1] = b[1], b[0]
    if op == 'pa' and b: a.insert(0, b.pop(0))
    if op == 'pb' and a: b.insert(0, a.pop(0))
    if op in ('ra', 'rr') and len(a) > 1: a.append(a.pop(0))
    if op in ('rb', 'rr') and len(b) > 1: b.append(b.pop(0))
    if op in ('rra', 'rrr') and len(a) > 1: a.insert(0, a.pop())
    if op in ('rrb', 'rrr') and len(b) > 1: b.insert(0, b.pop())
print('OK' if not b and a == sorted(a) else 'KO')
"""


def _checker_falso(pasta: Path, troca: tuple[str, str] | None = None) -> Path:
    fonte = _CHECKER_FALSO
    if troca:
        assert troca[0] in fonte, troca[0]
        fonte = fonte.replace(troca[0], troca[1])
    script = pasta / "checker.py"
    script.write_text(fonte)
    binario = pasta / "checker"
    binario.write_text(f'#!/bin/bash\nexec python3 "{script}" "$@"\n')
    binario.chmod(0o755)
    return binario


def test_um_checker_correcto_passa(tmp_path):
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    report = Report(target="x")
    assert v._checker(_checker_falso(tmp_path), _push_swap_falso(tmp_path),
                      report), [f"{f.title}: {f.why}" for f in report.findings]


@pytest.mark.parametrize("troca,procura", [
    (("'OK' if not b and a == sorted(a) else 'KO'", "'OK'"), "esperava KO"),
    (("'OK' if not b and", "'OK' if"), "B não vazia"),
    (("if op not in OPS:", "if op.strip() not in OPS:"),
     "instrução com espaço"),
    (("if not args:\n    sys.exit(0)", "if not args:\n    print('KO')"),
     "devia não mostrar nada"),
])
def test_um_checker_errado_e_apanhado(tmp_path, troca, procura):
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    report = Report(target="x")
    assert not v._checker(_checker_falso(tmp_path, troca),
                          _push_swap_falso(tmp_path), report)
    assert any(procura in f.title for f in report.findings), \
        [f.title for f in report.findings]


def test_o_readme_do_push_swap(tmp_path):
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    (tmp_path / "README.md").write_text(
        "*This project has been created as part of the 42 curriculum by "
        "alguem.*\n\n# push_swap\n\n## Description\n\nOrdena.\n")
    report = Report(target="x")
    v._readme(tmp_path, report)
    titulos = " | ".join(f.title for f in report.findings)
    assert "Instructions, Resources" in titulos
    assert "um só login" in titulos
    assert "limiares" in titulos
    assert "IA" in titulos

    (tmp_path / "README.md").write_text(
        "*This project has been created as part of the 42 curriculum by "
        "um, dois.*\n\n## Description\n\nThe disorder thresholds are "
        "0.2 and 0.5.\n\n## Instructions\n\n`make`\n\n## Resources\n\n"
        "AI was used to review the README.\n")
    report = Report(target="x")
    v._readme(tmp_path, report)
    assert report.findings == [], [f.title for f in report.findings]


def test_sem_sanitizer_a_fase_avisa_em_vez_de_passar(tmp_path, monkeypatch):
    """A test that does not run has to say so.

    Without `libasan`, `-fsanitize=address` fails to link, and the phase
    silently did nothing — which reads as "there are no leaks".
    """
    from ft42.core import project
    from ft42.core.verdict import Fault

    monkeypatch.setattr(project.runner, "sanitizer_works", lambda: False)
    projeto = _fake_libft(tmp_path / "libft")
    report = evaluate(projeto, load_subjects()["libft"])

    achado = next(
        (f for f in report.findings if "memória não correu" in f.title), None
    )
    assert achado is not None
    assert achado.fault is Fault.ENVIRONMENT
    assert not achado.counts_against_student
    assert "não diz nada sobre fugas" in achado.fix


def test_o_doctor_sonda_o_sanitizer_em_vez_de_o_procurar_no_path(capsys):
    """ASan is not a binary on the PATH: it is a compiler capability plus
    `libasan`."""
    from ft42.core import runner

    assert hasattr(runner, "sanitizer_works")
    #: It has to be a real probe, not a `which`.
    import inspect
    fonte = inspect.getsource(runner.sanitizer_works)
    assert "sanitize=True" in fonte
    assert "shutil.which" not in fonte


@real
def test_a_fase_de_memoria_nao_recompila_por_cada_teste():
    """The student's sources are compiled **once**.

    The first version recompiled them for each of the 43 tests, and evaluating
    the libft took 67 seconds instead of 15. In a tool run before each delivery,
    that is time paid many times over.
    """
    import inspect
    import time

    from ft42.core import project

    fonte = inspect.getsource(project.check_memory)
    #: The objects are built outside the test loop.
    assert "objetos: list[Path] = []" in fonte
    assert "*objetos]" in fonte

    alvo = REPO / "milestone00" / "Libft"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    inicio = time.perf_counter()
    evaluate(alvo, load_subjects()["libft"])
    gasto = time.perf_counter() - inicio
    #: Wide margin: what is pinned down is the order of magnitude, not the number.
    assert gasto < 45, f"{gasto:.0f}s — a fase de memória voltou a recompilar?"


def test_o_relatorio_diz_a_linha_que_o_norminette_deu():
    """The findings have `file` and `line`, and the `Finding.location` that
    formats them **was never called**.

    The report said `Norma: libft.h` when it had `libft.h:63` in hand. Knowing
    the line is the difference between fixing and searching.
    """
    from ft42.core.norma import linha_do_erro

    assert linha_do_erro(
        "Error: MISALIGNED_FUNC_DECL      (line:  63, col:  25):\tmisaligned"
    ) == 63
    assert linha_do_erro("Error: SEM_LINHA") is None


def test_o_relatorio_imprime_a_localizacao(capsys, tmp_path):
    from ft42.cli import main

    projeto = _fake_libft(tmp_path / "libft")
    #: A norm error with a known line.
    (projeto / "libft.h").write_text(
        (projeto / "libft.h").read_text() + "\nint  mal_alinhado(void);\n"
    )
    main(["--db", str(tmp_path / "p.db"), "--no-color", "--no-clear",
          "project", str(projeto)])
    out = capsys.readouterr().out
    if "Norma:" not in out:
        pytest.skip("o norminette não acusou este ficheiro")
    assert "libft.h:" in out, out[:600]


@real
def test_o_libft_real_mostra_a_linha_do_erro_de_norma(capsys):
    from ft42.cli import main

    alvo = REPO / "milestone00" / "Libft"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    main(["--no-color", "--no-clear", "project", str(alvo)])
    out = capsys.readouterr().out
    assert "libft.h:63" in out, "o `ft_lstsize` está na linha 63"


def test_as_nossas_pastas_nao_contam_como_do_aluno(tmp_path):
    """A false FAIL that the tool itself introduced.

    The memory phase compiles `ft_strlen.asan.o` inside `.ft42-asan/`, and
    `check_clean` counted it: it told the student that their `make clean` had
    not deleted everything, when what was left was ours.
    """
    from ft42.core.project import nossos, objetos_do_aluno

    assert nossos(Path(".ft42-asan/ft_strlen.asan.o"))
    assert nossos(Path(".ft42-harness/main.o"))
    assert not nossos(Path("ft_strlen.o"))
    assert not nossos(Path("obj/ft_strlen.o"))

    raiz = tmp_path
    (raiz / ".ft42-asan").mkdir()
    (raiz / ".ft42-asan" / "a.asan.o").write_bytes(b"")
    (raiz / "obj").mkdir()
    (raiz / "obj" / "b.o").write_bytes(b"")
    (raiz / "c.o").write_bytes(b"")

    nomes = sorted(p.name for p in objetos_do_aluno(raiz))
    assert nomes == ["b.o", "c.o"]


@real
def test_o_libft_real_nao_e_acusado_de_clean_incompleto():
    """The repository's `make clean` works, and with the memory phase enabled it
    started being accused of not working."""
    alvo = REPO / "milestone00" / "Libft"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    report = evaluate(alvo, load_subjects()["libft"])
    assert not any("clean" in f.title.lower() for f in report.findings), \
        [f.title for f in report.findings if "clean" in f.title.lower()]


def test_nenhuma_fase_rebenta(libft):
    """A phase that raises an exception is an ft42 bug.

    The pipeline catches it and reports it as an environment warning — which is
    right for whoever uses the tool, because a bug of mine should not count
    against the student. But in the tests it has to fail **loud**: a `NameError`
    I introduced degraded the build phase silently, and was only caught because
    another test looked for a finding that stopped appearing.
    """
    report = evaluate(libft, load_subjects()["libft"])
    rebentadas = [f for f in report.findings if "não correu" in f.title]
    assert rebentadas == [], [f"{f.title}: {f.why}" for f in rebentadas]


@real
@pytest.mark.parametrize(
    "projeto", ["milestone00/Libft", "milestone01/ft_printf/entregavel",
                "push_swap"]
)
def test_nenhuma_fase_rebenta_nos_projetos_reais(projeto):
    if projeto == "push_swap":
        alvo = projeto_real(*PUSH_SWAP_REAL)
    else:
        alvo = projeto_real(projeto)
    if alvo is None:
        pytest.skip("não está nesta máquina")
    subject = detect(alvo, load_subjects())
    assert subject is not None
    report = evaluate(alvo, subject)
    rebentadas = [f for f in report.findings if "não correu" in f.title]
    assert rebentadas == [], [f"{f.title}: {f.why}" for f in rebentadas]


# ===========================================================================
#  The same error is said once
# ===========================================================================


def _ecra(capsys, tmp_path, projeto: Path, lingua: str = "en",
          *mais: str) -> tuple[int, str]:
    from ft42.cli import main

    codigo = main(["--db", str(tmp_path / "p.db"), "--no-color", "--no-clear",
                   "--lang", lingua, "project", str(projeto), "--skip", "norm",
                   *mais])
    lido = capsys.readouterr()
    assert not lido.err
    return codigo, lido.out


@pytest.mark.parametrize("lingua, titulo", [
    ("pt", "✘ Faltam 33 das 34 funções"),
    ("en", "✘ 33 of the 34 functions are missing"),
    ("fr", "✘ Il manque 33 des 34 fonctions"),
])
def test_as_funcoes_que_faltam_sao_um_so_erro(capsys, tmp_path, libft, lingua,
                                              titulo):
    """A libft with only `ft_strlen` filled 350 lines: each missing function
    was said by the archive, by the header and by the tests."""
    codigo, out = _ecra(capsys, tmp_path, libft, lingua)
    assert codigo == 1
    assert [linha.strip() for linha in out.splitlines()
            if "✘" in linha] == [titulo]
    assert " 23" in " ".join(out.split())
    assert "ft_atoi" not in out  # the 11th on: with `-v`
    #: Whoever reads the findings by code still has all of them.
    report = evaluate(libft, load_subjects()["libft"], skip={"norm"})
    assert sum("ft_atoi" in f.title for f in report.findings) == 2
    assert len(report.student_failures) == 34 and report.exit_code == 1
    assert (report.passed_cases, report.total_cases) == (1, 34)
    _, tudo = _ecra(capsys, tmp_path, libft, lingua, "-v")
    assert "ft_atoi" in tudo


@pytest.mark.parametrize("lingua, titulo", [
    ("pt", "✘ Falta a função ft_printf"),
    ("en", "✘ The ft_printf function is missing"),
    ("fr", "✘ Il manque la fonction ft_printf"),
])
def test_uma_so_funcao_em_falta_diz_se_uma_vez(capsys, tmp_path, libft, lingua,
                                               titulo):
    """In English the prototype came first, by its title, and was said too."""
    for nome in ("Makefile", "ft_strlen.c"):
        texto = (libft / nome).read_text().replace("libft.a", "libftprintf.a")
        (libft / nome).write_text(texto.replace("libft.h", "ft_printf.h"))
    (libft / "libft.h").rename(libft / "ft_printf.h")
    _, out = _ecra(capsys, tmp_path, libft, lingua, "--subject", "ft_printf")
    ditos = [linha.strip() for linha in out.splitlines() if "✘" in linha]
    assert [d for d in ditos if "ft_printf" in d] == [titulo], out


def test_uma_funcao_que_existe_sem_prototipo_e_outro_erro(capsys, tmp_path,
                                                          libft):
    """`ft_strlen` is written and not declared: it is not one of the missing."""
    (libft / "libft.h").write_text("#ifndef LIBFT_H\n# define LIBFT_H\n"
                                   "# include <stddef.h>\n#endif\n")
    (libft / "ft_strlen.c").write_text(
        "#include <stddef.h>\nsize_t\tft_strlen(const char *s)\n{\n"
        "\tsize_t\ti;\n\n\ti = 0;\n\twhile (s[i])\n\t\ti++;\n"
        "\treturn (i);\n}\n")
    _, out = _ecra(capsys, tmp_path, libft)
    assert [linha.strip() for linha in out.splitlines() if "✘" in linha] == [
        "✘ 33 of the 34 functions are missing",
        "✘ Prototype missing: ft_strlen",
        "✘ ft_strlen: the test does not compile against your libft.a"]


def test_so_se_junta_o_que_e_o_mesmo_erro(capsys, tmp_path, libft, monkeypatch):
    """The same error in eight files: one, with the count and the names. One
    that only looks like it, or whose severity is another, stays."""
    from ft42.core import project
    from ft42.core.verdict import Finding, Severity

    def acha(gravidade, nome, erro):
        return Finding(gravidade, f"{nome}: wrong output", why="It differs.",
                       error=erro, names=(nome,))

    def avalia(*_, **__):
        report = Report(target="libft")
        report.extend([acha(Severity.FAIL, f"a{n}", "x") for n in range(8)])
        report.extend([acha(Severity.FAIL, "b1", "y"),
                       acha(Severity.WARN, "b2", "x"),
                       acha(Severity.FAIL, "c1", ""),
                       acha(Severity.FAIL, "c2", ""),
                       acha(Severity.FAIL, "d1", "z"),
                       acha(Severity.FAIL, "d2", "z")])
        return report

    monkeypatch.setattr(project, "evaluate", avalia)
    codigo, out = _ecra(capsys, tmp_path, libft)
    assert codigo == 1 and "13 failing · 1 warnings" in out
    assert [linha.split()[1] for linha in out.splitlines()
            if linha.startswith(("  ✘", "  ⚠"))] == [
        "a0:", "b1:", "c1:", "c2:", "d1:", "b2:"]
    assert "The same in 7 more: a1, a2, a3, a4, a5, a6 and 1 more" in out
    assert "The same in 1 more: d2\n" in out
