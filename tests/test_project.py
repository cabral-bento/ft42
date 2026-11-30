"""Testes do tester de projeto.

A ideia que se está a prender: **o subject como dados**. O relatório é o diff
entre o contrato declarado e a realidade do projeto, e é daí que saem as dicas
do que falta.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core.project import (  # noqa: E402
    SubjectError,
    delivered_sources,
    detect,
    evaluate,
    header_prototypes,
    load_subject,
    load_subjects,
    normalize_prototype,
    project_copies,
)


# ===========================================================================
#  Normalização de protótipos
# ===========================================================================


@pytest.mark.parametrize(
    "a,b",
    [
        ("char *ft_strdup(const char *s);", "char   *ft_strdup(const char *str);"),
        ("int ft_atoi(const char *nptr);", "int\tft_atoi(const char *s);"),
        ("void ft_bzero(void *s, size_t n);", "void ft_bzero(void *b, size_t len);"),
        ("size_t ft_strlen(const char *s);", "size_t ft_strlen(const char *str)"),
    ],
)
def test_nomes_de_parametros_nao_contam(a, b):
    assert normalize_prototype(a) == normalize_prototype(b)


@pytest.mark.parametrize(
    "a,b",
    [
        # O caso real: o subject pede int, o header tinha unsigned int.
        ("int ft_lstsize(t_list *lst);", "unsigned int ft_lstsize(t_list *lst);"),
        ("char *ft_strdup(const char *s);", "char ft_strdup(const char *s);"),
        ("int ft_atoi(const char *s);", "int ft_atoi(char *s);"),
        ("void f(void);", "void f(int);"),
    ],
)
def test_tipos_diferentes_nao_comparam_iguais(a, b):
    assert normalize_prototype(a) != normalize_prototype(b)


def test_ponteiros_de_funcao_sobrevivem():
    proto = "char *ft_strmapi(char const *s, char (*f)(unsigned int, char));"
    assert "(*f)" in normalize_prototype(proto)


# ===========================================================================
#  Leitura de headers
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
    """A primeira versão usava DOTALL e engoliu o header inteiro como se fosse
    um protótipo só."""
    header = "typedef struct s_list { void *c; } t_list;\nint f(int a);\n"
    found = header_prototypes(header)
    assert set(found) == {"f"}


def test_ignora_comentarios():
    header = "/* int escondido(void); */\n// char *outro(void);\nint real(void);\n"
    assert set(header_prototypes(header)) == {"real"}


# ===========================================================================
#  Contratos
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
#  Descoberta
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
    return root


def test_detecta_pelos_ficheiros_nao_pelo_nome(tmp_path):
    """O teu libft está em `milestone00/Libft` e o de um colega em `Adm/ppoco`."""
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
    """O norminette imprime só o nome base, por isso dois `libft.h` em pastas
    diferentes apareciam como o mesmo e os erros somavam-se."""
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
#  O pipeline
# ===========================================================================


@pytest.fixture()
def libft(tmp_path):
    return _fake_libft(tmp_path / "libft")


def test_um_projeto_que_compila_passa_a_fase_de_build(libft):
    """O fixture é mínimo — falha a norma por não ter o header da 42 e faltam-lhe
    33 protótipos. O que este teste prende é que o **build** passa."""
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


def test_apanha_ficheiros_proibidos(libft):
    """A sandbox descarta `.o` e `.a` por desenho — é o que impede um artefacto
    esquecido de fazer o teste passar. Por isso esta verificação tem de olhar
    para o **original**, e não para a cópia."""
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
    """O `libft.a` depende de um alvo .PHONY, por isso nunca está actualizado.

    É a segunda causa mais comum de relink: um alvo phony nunca está feito, logo
    o ficheiro que dele depende também não.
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
    """O caso real deste repositório: `unsigned int ft_lstsize`.

    Usa-se um protótipo de **bónus** declarado com o tipo errado: só declarado,
    o projeto continua a compilar, e a fase dos protótipos chega a correr. Um
    protótipo obrigatório com o tipo errado faz o build falhar primeiro — o que
    também é correcto, mas testa outra coisa.
    """
    (libft / "libft.h").write_text(
        "#ifndef LIBFT_H\n# define LIBFT_H\n# include <stddef.h>\n"
        "typedef struct s_list\n{\n\tvoid\t\t\t*content;\n"
        "\tstruct s_list\t*next;\n}\t\t\t\t\tt_list;\n"
        "size_t\tft_strlen(const char *s);\n"
        "unsigned int\tft_lstsize(t_list *lst);\n"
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
    """Num `.a`, o `nm -u` lista o que falta em cada membro — e um membro pode
    precisar de algo que outro membro do mesmo arquivo define.

    Sem subtrair o que o arquivo define, o relatório acusava o aluno de usar
    11 funções proibidas que eram as dele próprias.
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
#  Contra os projetos reais deste repositório
# ===========================================================================

REPO = Path("/home/cabral/Desktop/42-School")
real = pytest.mark.skipif(
    not (REPO / "milestone00" / "Libft").is_dir(),
    reason="os projetos reais não estão nesta máquina",
)


@real
def test_apanha_o_bug_real_do_libft_deste_repositorio():
    """O `libft.h` declara `unsigned int ft_lstsize` e o subject pede `int`.

    O norminette apanha o desalinhamento mas não o tipo, e a moulinette
    rejeita. É o achado que motivou a fase dos protótipos.
    """
    alvo = REPO / "milestone00" / "Libft"
    report = evaluate(alvo, detect(alvo, load_subjects()))
    achado = next(
        (f for f in report.findings if "ft_lstsize" in f.title), None
    )
    assert achado is not None
    assert "unsigned int" in achado.why
    assert int(achado.severity) >= 50


@real
def test_avalia_projetos_de_colegas_sem_lhes_tocar():
    """A pasta `Adm/` tem libfts de colegas, para avaliação."""
    import subprocess as sp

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

    sujo = sp.run(["git", "status", "--short", "Adm/"], cwd=REPO,
                  capture_output=True, text=True).stdout
    assert sujo.strip() == "", f"o original foi tocado: {sujo}"


# ===========================================================================
#  O harness de funções
# ===========================================================================


PROJETOS = Path(__file__).resolve().parents[1] / "packs" / "projetos"
COMUM = PROJETOS / "comum"
HARNESS = PROJETOS / "libft" / "harness"


def test_a_infraestrutura_e_partilhada():
    """O `ft42.h` e o `main.c` são comuns a todos os projetos; os `teste_*.c`
    são de cada um. Antes estavam duplicados por projeto."""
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
    """Um `f` que devolve NULL **não** é um erro.

    O subject não diz que é, e um conteúdo NULL é válido — o próprio
    `ft_lstnew` o aceita. Uma versão anterior deste teste exigia que o
    `ft_lstmap` devolvesse NULL nesse caso, e reprovava código correcto.
    """
    texto = (HARNESS / "teste_ft_lstmap.c").read_text()
    assert "NAO e um erro" in texto or "NÃO é um erro" in texto
    assert "interpor o malloc" in texto, "a limitação tem de estar documentada"


def test_bonus_ausente_nao_gera_dica(tmp_path):
    """As funções de bónus são opcionais: a sua ausência não se aponta."""
    projeto = _fake_libft(tmp_path / "libft")
    report = evaluate(projeto, load_subjects()["libft"])
    bonus = {p.name for p in load_subjects()["libft"].bonus_prototypes}
    dicas = [f.title for f in report.findings
             if "não está no teu projeto" in f.title]
    for nome in bonus:
        assert not any(nome in d for d in dicas), \
            f"{nome} é bónus, não devia gerar dica"


def test_nao_compara_com_comportamento_indefinido():
    """As `is*`, o `toupper` e o `tolower` da libc com valores negativos são
    comportamento indefinido: o glibc indexa uma tabela e devolve qualquer
    coisa. Comparar com isso reprovava código correcto em 127 de 384 casos.

    A referência tem de ser a **definição do subject**. É a mesma lição do
    `MESMO_SINAL` no `ft_strncmp`.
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
    """O `strnstr` é exclusivo do BSD e o libbsd não está em todas as máquinas.

    Os testes têm de trazer a sua própria referência, senão não compilam.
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
    """Erros reais, de cabeça, escritos sobre o libft deste repositório."""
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
#  O que o git segue é o que a moulinette vê
# ===========================================================================


def test_artefacto_ignorado_pelo_git_nao_e_acusado(tmp_path):
    """Um `.o` em disco mas ignorado pelo .gitignore não é entregue.

    Acusá-lo é um falso positivo, e aconteceu com o ft_printf e o push_swap:
    os objectos estavam em disco de uma compilação e devidamente ignorados.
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
    """Sem .gitignore, o `.o` entra no repositório e a moulinette vê-o."""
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
    """Com um contrato que exige só o Makefile, qualquer subpasta com um
    Makefile contaria como cópia — e o push_swap, que tem Makefiles em
    subpastas de testes, dava seis falsos positivos."""
    projeto = tmp_path / "prog"
    projeto.mkdir()
    (projeto / "Makefile").write_text("all:\n\t@true\n")
    (projeto / "tests").mkdir()
    (projeto / "tests" / "Makefile").write_text("all:\n\t@true\n")
    assert project_copies(projeto, ("Makefile",)) == []
    assert project_copies(projeto, ("Makefile", "libft.h")) == []


# ===========================================================================
#  Os três contratos
# ===========================================================================


def test_todos_os_contratos_tem_versao_e_notas():
    subjects = load_subjects()
    for subject in subjects.values():
        assert subject.version, subject.id
        assert subject.notes.strip(), f"{subject.id}: sem notas sobre o subject"


def test_o_ft_printf_proibe_o_printf():
    subject = load_subjects()["ft_printf"]
    assert "printf" not in (subject.allowed or ())
    # Sem as macros de stdarg não há funções variádicas.
    assert {"va_start", "va_arg", "va_end"} <= set(subject.allowed)


@real
def test_o_ft_printf_real_deste_repositorio_passa():
    """A versão em `entregavel/` é a que está limpa; a da raiz é a de trabalho."""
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
    alvo = REPO / "milestone01" / "Push_Swap2.0"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    subject = detect(alvo, load_subjects())
    assert subject is not None and subject.id == "push_swap"
    report = evaluate(alvo, subject)
    assert not any("make all" in f.title for f in report.findings)


# ===========================================================================
#  Projetos sem Makefile (get_next_line)
# ===========================================================================


def _cabecalho_42(nome: str) -> str:
    """Um cabeçalho da 42 válido, para o fixture passar o norminette.

    Copiado de um ficheiro real do repositório em vez de escrito à mão: o
    alinhamento do cabeçalho é verificado ao caractere, e um feito à mão falha.
    """
    modelo = REPO / "milestone00" / "Libft" / "ft_strlen.c"
    if not modelo.exists():
        pytest.skip("sem um cabeçalho real para copiar")
    texto = modelo.read_text()
    return texto[: texto.index("#include")]


def _fake_gnl(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "get_next_line.h").write_text(
        _cabecalho_42("get_next_line.h")
        + "#ifndef GET_NEXT_LINE_H\n# define GET_NEXT_LINE_H\n\n"
        "# include <stdlib.h>\n# include <unistd.h>\n\n"
        "char\t*get_next_line(int fd);\n"
        "size_t\tgnl_strlen(const char *s);\n\n#endif\n"
    )
    (root / "get_next_line_utils.c").write_text(
        _cabecalho_42("get_next_line_utils.c")
        + '#include "get_next_line.h"\n\n'
        "size_t\tgnl_strlen(const char *s)\n{\n\tsize_t\ti;\n\n\ti = 0;\n"
        "\twhile (s && s[i])\n\t\ti++;\n\treturn (i);\n}\n"
    )
    (root / "get_next_line.c").write_text(
        _cabecalho_42("get_next_line.c")
        + '#include "get_next_line.h"\n\n'
        "char\t*get_next_line(int fd)\n{\n"
        "\tstatic char\tresto[BUFFER_SIZE + 1];\n\n"
        "\tif (fd < 0 || BUFFER_SIZE <= 0)\n\t\treturn (NULL);\n"
        "\tif (gnl_strlen(resto) > 0)\n\t\tresto[0] = '\\0';\n"
        "\treturn (NULL);\n}\n"
    )
    return root


def test_o_contrato_do_gnl_nao_leva_makefile():
    subject = load_subjects()["get_next_line"]
    assert subject.produces == ""
    assert "Makefile" not in subject.required_files
    assert len(subject.sources) == 2
    # O BUFFER_SIZE é onde os bugs se escondem; o 1 e o 1000000 são os extremos.
    assert "BUFFER_SIZE=1" in subject.defines
    assert any("1000000" in d for d in subject.defines)


def test_deteta_um_gnl(tmp_path):
    projeto = _fake_gnl(tmp_path / "gnl")
    subject = detect(projeto, load_subjects())
    assert subject is not None and subject.id == "get_next_line"


def test_gnl_valido_passa(tmp_path):
    projeto = _fake_gnl(tmp_path / "gnl")
    report = evaluate(projeto, load_subjects()["get_next_line"])
    bloqueios = [f for f in report.findings if int(f.severity) >= 50]
    assert bloqueios == [], [f"{f.title}: {f.evidence[:200]}" for f in bloqueios]


def test_gnl_apanha_erro_so_visivel_com_um_buffer_size(tmp_path):
    """É por isto que se compila uma vez por `-D`: um `[BUFFER_SIZE - 1]`
    compila com 42 e falha com 1."""
    projeto = _fake_gnl(tmp_path / "gnl")
    (projeto / "get_next_line.c").write_text(
        _cabecalho_42("get_next_line.c")
        + '#include "get_next_line.h"\n\n'
        "char\t*get_next_line(int fd)\n{\n"
        "\tstatic char\tresto[BUFFER_SIZE - 2];\n\n"
        "\tif (fd < 0)\n\t\treturn (NULL);\n"
        "\tif (gnl_strlen(resto) > 0)\n\t\tresto[0] = '\\0';\n"
        "\treturn (NULL);\n}\n"
    )
    report = evaluate(projeto, load_subjects()["get_next_line"])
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
    """`cc -c a.c b.c -o algo` é inválido: não se pode dar `-o` com `-c` e
    vários ficheiros. A primeira versão disto reportava "não compila" em código
    perfeitamente correcto."""
    projeto = _fake_gnl(tmp_path / "gnl")
    report = evaluate(projeto, load_subjects()["get_next_line"])
    assert not any("cannot specify" in (f.evidence or "")
                   for f in report.findings)




# ===========================================================================
#  O harness do ft_printf
# ===========================================================================


PRINTF_HARNESS = PROJETOS / "ft_printf" / "harness"


def test_o_harness_do_printf_existe():
    testes = sorted(PRINTF_HARNESS.glob("teste_*.c"))
    assert len(testes) == 2
    texto = (PRINTF_HARNESS / "teste_ft_printf.c").read_text()
    # As nove conversões obrigatórias.
    for conversao in ("%c", "%s", "%d", "%i", "%u", "%x", "%X", "%%"):
        assert conversao in texto, f"não testa {conversao}"
    assert "%p" in (PRINTF_HARNESS / "teste_ft_printf_ptr.c").read_text()


def test_o_harness_do_printf_compara_em_processos_separados():
    """O `printf` acumula num buffer e o `write` não.

    Sem `fflush` entre os dois lados, os blocos saem trocados e a comparação dá
    falso-negativo. É a armadilha que medimos na primeira sondagem deste
    projeto, e o `CAPTURA_STDOUT` existe por causa dela.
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
#  O verificador do push_swap
# ===========================================================================


def _verificador(nome: str):
    """Carrega o verificador de um projeto, como o pipeline o carrega."""
    import importlib.util

    caminho = PROJETOS / nome / "verificar.py"
    spec = importlib.util.spec_from_file_location(f"v_{nome}", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_o_replay_e_o_oraculo_do_push_swap():
    """Não há uma saída certa: há muitas sequências válidas para a mesma
    entrada. O que importa é o efeito de as aplicar."""
    v = _verificador("push_swap")

    certo, _ = v.replay([2, 1], ["sa"])
    assert certo

    certo, porque = v.replay([2, 1], [])
    assert not certo and "ordenada" in porque

    certo, porque = v.replay([2, 1], ["pb"])
    assert not certo and "B não ficou vazia" in porque

    certo, porque = v.replay([2, 1], ["xx"])
    assert not certo and "desconhecida" in porque

    # Uma sequência mais longa que também ordena.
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
        # Numa pilha com menos de dois elementos, não fazem nada.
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
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    falso = tmp_path / "push_swap"
    falso.write_text("#!/bin/bash\necho sa\necho sa\n")
    falso.chmod(0o755)

    report = Report(target="x")
    assert v.verificar(falso, report) is False
    assert len(report.findings) > 10
    assert any("não ordenam" in f.title for f in report.findings)
    assert any("já ordenada" in f.title for f in report.findings)


def test_o_verificador_exige_error_no_stderr(tmp_path):
    """O subject pede `Error` no **stderr**, e stdout vazio."""
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    falso = tmp_path / "push_swap"
    # Ordena qualquer coisa mal, mas o que se testa aqui é o erro no stdout.
    falso.write_text(
        "#!/bin/bash\n"
        'if [ "$#" -eq 0 ]; then exit 0; fi\n'
        'echo Error\n'          # no stdout, e devia ser no stderr
        "exit 1\n"
    )
    falso.chmod(0o755)

    report = Report(target="x")
    v.verificar(falso, report)
    assert any("sem `Error` no stderr" in f.title for f in report.findings)
    assert any("escreveu no stdout" in f.title for f in report.findings)


@real
def test_o_push_swap_real_passa_o_verificador():
    alvo = REPO / "milestone01" / "Push_Swap2.0"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    report = evaluate(alvo, load_subjects()["push_swap"])
    falhas = [f for f in report.findings if int(f.severity) == 40]
    assert falhas == [], [f"{f.title}: {f.why}" for f in falhas]


def test_o_mecanismo_de_verificador_e_opcional(tmp_path):
    """Um projeto sem `verificar.py` não é afectado."""
    projeto = _fake_libft(tmp_path / "libft")
    report = evaluate(projeto, load_subjects()["libft"])
    assert not any("não ordenam" in f.title for f in report.findings)


# ===========================================================================
#  Born2beroot: um projeto que não se avalia de fora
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
    # O que a defesa pergunta, por ordem de peso.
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
    """Corre-o nesta máquina, que não é uma VM do Born2beroot.

    Não se espera que passe — espera-se que **corra até ao fim** e diga o que
    falta, em vez de rebentar a meio. Um script de auditoria que rebenta é pior
    que nenhum.
    """
    from ft42.core import runner
    from ft42.core.project import audit_script

    original = audit_script(load_subjects()["born2beroot"]).read_text()
    # Sem o travão do root, para percorrer todas as verificações.
    copia = tmp_path / "auditoria.sh"
    copia.write_text(original.replace('if [ "$(id -u)" != "0" ]', "if false"))

    resultado = runner.run(["bash", str(copia)], timeout=120)
    assert not resultado.crashed, resultado.diagnosis
    assert not resultado.timed_out, "o `find /` era lento; devia estar limitado"
    assert "RESUMO" in resultado.stdout, "não chegou ao fim"
    assert "SISTEMA" in resultado.stdout
    assert "certo(s)" in resultado.stdout
    # Nesta máquina há coisas por corrigir, por isso sai com erro.
    assert resultado.status == 1


def test_o_script_diz_o_que_nao_consegue_verificar():
    """Uma auditoria que não distingue "está certo" de "não sei" mente."""
    from ft42.core.project import audit_script

    texto = audit_script(load_subjects()["born2beroot"]).read_text()
    assert "NÃO CONSEGUE VERIFICAR" in texto
    assert "ÚLTIMO lugar" in texto, "o erro do hash gerado antes de ligar a VM"


def test_um_projeto_de_auditoria_nao_devolve_relatorio_vazio(tmp_path):
    """Um relatório vazio leria-se como "está tudo bem"."""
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
    # Não é culpa do aluno: é uma limitação da ferramenta.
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
    """Reconhecer um projeto a que falta o entregável não pode tornar a deteção
    permissiva nos outros."""
    vazio = tmp_path / "nada"
    vazio.mkdir()
    (vazio / "qualquer.c").write_text("int main(void){return (0);}\n")
    assert detect(vazio, load_subjects()) is None


def test_os_cinco_contratos_carregam():
    assert set(load_subjects()) == {
        "libft", "ft_printf", "push_swap", "get_next_line", "born2beroot"}
