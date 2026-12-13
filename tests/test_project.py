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
    #  O subject 19.3 exige um README.md na raiz. Sem ele, a fase dos ficheiros
    #  obrigatórios bloqueia e as fases seguintes nem correm — que é o
    #  comportamento certo, e tornava mudos os testes que vêm a seguir.
    (root / "README.md").write_text(
        "*This project has been created as part of the 42 curriculum by "
        "um-login.*\n\n## Description\n\nUm libft mínimo para os testes.\n\n"
        "## Instructions\n\n`make`\n"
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


def test_apanha_readme_em_falta_sem_parar_o_pipeline(libft):
    """Faltar o README é grave e **não** é razão para parar de compilar.

    A distinção existe porque tratá-lo como entregável obrigatório tinha dois
    efeitos maus: o motor deixava de reconhecer o projeto (a detecção conta
    ficheiros obrigatórios) e as fases seguintes nem corriam — ou seja, quem
    não tinha README não ficava a saber mais nada sobre o seu código.
    """
    (libft / "README.md").unlink()
    report = evaluate(libft, load_subjects()["libft"])
    falta = next((f for f in report.findings
                  if "README.md" in f.title and "Falta" in f.title), None)
    assert falta is not None, [f.title for f in report.findings]
    assert int(falta.severity) >= 50
    assert falta.fault.blames_student
    #  e o pipeline continuou: a fase do build correu e não se queixou
    assert not any("não correu" in f.title for f in report.findings)
    assert not any("make all" in f.title for f in report.findings)


def test_apanha_a_primeira_linha_do_readme(libft):
    """O subject escreve a frase por extenso, em itálico, como primeira linha."""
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
    """Um tipo de retorno trocado num protótipo de bónus.

    O subject 19.3 pede `unsigned int ft_lstsize`; aqui declara-se `int`, que
    é o erro. Usa-se um protótipo de **bónus** de propósito: só declarado, o
    projeto continua a compilar e a fase dos protótipos chega a correr. Um
    protótipo obrigatório com o tipo errado faz o build falhar primeiro — o que
    também é correcto, mas testa outra coisa.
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


def projeto_real(*candidatos: str) -> Path | None:
    """O primeiro candidato que é um projeto a sério — não uma casca vazia.

    Os projetos desta máquina mudam de sítio. O `Push_Swap2.0` passou de
    `milestone01/` para dentro de `milestone01/Push_Swap/` depois de um
    checkout lhe ter levado as fontes e de a cópia ter voltado de outro sítio;
    a pasta antiga ficou lá, vazia. Um teste que fixe o caminho falha por isso
    e não por um defeito do motor: procura-se, e exige-se que haja fontes e
    Makefile antes de chamar àquilo um projeto.
    """
    for nome in candidatos:
        alvo = REPO / nome
        if not alvo.is_dir():
            continue
        if any(alvo.rglob("*.c")) and (alvo / "Makefile").is_file():
            return alvo
    return None


#: O primeiro é o da versão das quatro estratégias, fora do `42-School`: um
#: caminho absoluto sobrepõe-se ao `REPO` na junção. Só se lê: o `evaluate`
#: trabalha numa cópia.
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
    """O contrário do que este teste dizia antes, e é o ponto.

    O `libft.h` deste repositório declara `unsigned int ft_lstsize`, o contrato
    do ft42 dizia `int`, e o motor acusava um protótipo errado. Lido o subject
    (19.3), quem estava errado era o contrato. Este teste passou a guardar a
    ausência da acusação: um falso positivo contra código correcto é o pior
    defeito que esta ferramenta pode ter.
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
    alvo = projeto_real(*PUSH_SWAP_REAL)
    if alvo is None:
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
    #: Os casos repetidos juntam-se num achado com a contagem: são poucos
    #: achados, mas cada um diz quantos casos falharam.
    assert len(report.findings) >= 5
    assert any("não ordenam" in f.title and "e mais" in f.title
               for f in report.findings)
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
    alvo = projeto_real(*PUSH_SWAP_REAL)
    if alvo is None:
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


def test_os_contratos_carregam():
    subjects = load_subjects()
    em_c = {k for k, s in subjects.items() if s.linguagem == "c"}
    assert em_c == {"libft", "ft_printf", "push_swap", "get_next_line",
                    "born2beroot", "codexion"}
    assert sum(s.linguagem == "python" for s in subjects.values()) == 17
    assert {k for k, s in subjects.items()
            if s.linguagem == "docker"} == {"inception"}


# ===========================================================================
#  Memory safety, e a premissa que a torna atribuível
# ===========================================================================


@real
def test_o_harness_nao_tem_fugas():
    """A premissa de que toda a atribuição de fugas depende.

    A pilha `malloc ← ft_strdup ← teste` é a mesma em dois casos: o teste não
    libertou o que recebeu, ou o `ft_strdup` perdeu memória lá dentro. Não os
    distingue.

    Com um harness **provado** livre de fugas, o primeiro caso não existe e o
    que sobra é o segundo — e só por isso se pode culpar o aluno. Este teste é
    essa prova, e se falhar o `trust_harness=True` do pipeline deixa de ser
    legítimo.

    Foi assim que a francinette falhou: o harness dela tinha um `malloc(15)` sem
    `free` no próprio `main.c`, e a fuga foi atribuída ao aluno.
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
    """As flags do sanitizer existiam, o módulo que atribui a culpa existia e
    estava testado, e **nada chamava nenhum dos dois**.

    Memory safety é um dos quatro requisitos declarados do projeto, e o pipeline
    só dizia ao aluno para correr o sanitizer ele próprio.
    """
    from ft42.core.project import PIPELINE, check_memory

    nomes = [nome for nome, _, _ in PIPELINE]
    assert "memória" in nomes
    fases = [fase for _, fase, _ in PIPELINE]
    assert check_memory in fases
    #: Depois das funções: não vale correr o sanitizer sobre código que já se
    #: sabe que não compila ou não passa.
    assert nomes.index("memória") > nomes.index("funções")


def test_o_sanitizer_e_de_facto_usado():
    """`runner.SANITIZE` era código morto: ninguém passava `sanitize=True`."""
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
    """Sem a premissa do harness provado, segue-se a posse: na dúvida, não se
    culpa ninguém."""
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

    #: Com o harness provado limpo, o mesmo rastro é do aluno.
    confiado = Attributor(
        student_roots=[Path("/tmp/aluno")],
        harness_roots=[Path("/tmp/harness")],
        trust_harness=True,
    )
    achado = findings_from_memory_output(trace, confiado)[0]
    assert achado.fault is Fault.STUDENT
    assert achado.counts_against_student


# ===========================================================================
#  Desempenho: no push_swap, é a nota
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
    """As faixas da secção «Performance Benchmark» do subject das quatro
    estratégias: os limites são estritos («less than»)."""
    v = _verificador("push_swap")
    assert v.nota(tamanho, operacoes)[0] == faixa


def test_a_faixa_acima_diz_o_alvo():
    v = _verificador("push_swap")
    assert v.nota(100, 850) == ("bom", 700)
    assert v.nota(500, 13000) == ("chumba", 12000)
    # Na melhor faixa não há faixa acima.
    assert v.nota(100, 600)[1] is None


def test_varias_amostras_por_tamanho():
    """Uma só amostra não diz nada sobre o algoritmo: diz sobre a sorte daquela
    permutação. O que conta é a pior."""
    v = _verificador("push_swap")
    assert v.AMOSTRAS >= 3
    fonte = (PROJETOS / "push_swap" / "verificar.py").read_text()
    assert "random.Random(1000 + semente)" in fonte, \
        "as sementes têm de ser fixas: uma falha que não se repete não se corrige"


def test_um_push_swap_lento_e_correcto_chumba_no_desempenho(tmp_path):
    """Correcto mas ineficiente: as operações ordenam, e fica abaixo de
    «passa». Aceita as flags e ignora-as: o que se testa é o desempenho.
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

    #: Ordena correctamente: nenhuma falha de correcção.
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
#  push_swap: as quatro estratégias, a desordem, o --bench e o checker
# ===========================================================================

#: Um push_swap falso e correcto, em Python: ordena por selecção, aceita as
#: flags e escreve o --bench como o subject pede. Os erros plantados nos
#: testes trocam uma linha dele, para cada teste ter um só defeito.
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
    """O subject diz o que mostrar, não como: uma linha por operação, `=` em
    vez de `:`, e o `ra` não pode casar dentro do `rra`."""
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
    """Um defeito plantado de cada vez, num push_swap que de resto está
    certo: cada um tem de ser apanhado, e pelo achado certo."""
    from ft42.core.verdict import Report

    v = _verificador("push_swap")
    report = Report(target="x")
    v._bench(_push_swap_falso(tmp_path, troca), report)
    assert any(procura in f.title for f in report.findings), \
        [f.title for f in report.findings]


def test_uma_flag_que_nao_ordena_e_apanhada(tmp_path):
    """«Any selector flag should work regardless of input size or disorder.»
    Aqui o --medium devolve a pilha por ordenar."""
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
    """Medido no projeto real com a janela fixa em 8: ×55.7 de 100 para 1000,
    contra ×31.6 de O(n√n). O verdadeiro deu ×23, e o quick sort ×15.7 —
    acima dos ×15 teóricos, e por isso a margem."""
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
    """Um teste que não corre tem de o dizer.

    Sem a `libasan` o `-fsanitize=address` falha a ligar, e a fase ficava
    silenciosamente sem fazer nada — o que se lê como "não há fugas".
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
    """O ASan não é um binário no PATH: é uma capacidade do compilador mais a
    `libasan`."""
    from ft42.core import runner

    assert hasattr(runner, "sanitizer_works")
    #: Tem de ser uma sonda real, não um `which`.
    import inspect
    fonte = inspect.getsource(runner.sanitizer_works)
    assert "sanitize=True" in fonte
    assert "shutil.which" not in fonte


@real
def test_a_fase_de_memoria_nao_recompila_por_cada_teste():
    """As fontes do aluno compilam-se **uma vez**.

    A primeira versão recompilava-as por cada um dos 43 testes, e a avaliação do
    libft levava 67 segundos em vez de 15. Numa ferramenta que se corre antes de
    cada entrega, isso é tempo que se paga muitas vezes.
    """
    import inspect
    import time

    from ft42.core import project

    fonte = inspect.getsource(project.check_memory)
    #: Os objectos são construídos fora do ciclo dos testes.
    assert "objetos: list[Path] = []" in fonte
    assert "*objetos]" in fonte

    alvo = REPO / "milestone00" / "Libft"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    inicio = time.perf_counter()
    evaluate(alvo, load_subjects()["libft"])
    gasto = time.perf_counter() - inicio
    #: Margem larga: o que se prende é a ordem de grandeza, não o número.
    assert gasto < 45, f"{gasto:.0f}s — a fase de memória voltou a recompilar?"


def test_o_relatorio_diz_a_linha_que_o_norminette_deu():
    """Os achados têm `file` e `line`, e o `Finding.location` que os formata
    **nunca era chamado**.

    O relatório dizia `Norma: libft.h` quando tinha `libft.h:63` na mão. Saber a
    linha é a diferença entre corrigir e procurar.
    """
    from ft42.core.project import _linha_do_erro

    assert _linha_do_erro(
        "Error: MISALIGNED_FUNC_DECL      (line:  63, col:  25):\tmisaligned"
    ) == 63
    assert _linha_do_erro("Error: SEM_LINHA") is None


def test_o_relatorio_imprime_a_localizacao(capsys, tmp_path):
    from ft42.cli import main

    projeto = _fake_libft(tmp_path / "libft")
    #: Um erro de norma com linha conhecida.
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
    """Um falso-FAIL que a própria ferramenta introduziu.

    A fase de memória compila `ft_strlen.asan.o` dentro de `.ft42-asan/`, e o
    `check_clean` contava-o: dizia ao aluno que o `make clean` dele não tinha
    apagado tudo, quando o que ficou foi nosso.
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
    """O `make clean` do repositório funciona, e com a fase de memória ligada
    passou a ser acusado de não funcionar."""
    alvo = REPO / "milestone00" / "Libft"
    if not alvo.is_dir():
        pytest.skip("não está nesta máquina")
    report = evaluate(alvo, load_subjects()["libft"])
    assert not any("clean" in f.title.lower() for f in report.findings), \
        [f.title for f in report.findings if "clean" in f.title.lower()]


def test_nenhuma_fase_rebenta(libft):
    """Uma fase que lança uma excepção é um bug do ft42.

    O pipeline apanha-a e reporta-a como aviso de ambiente — o que está certo
    para quem usa a ferramenta, porque um bug meu não deve contar contra o
    aluno. Mas nos testes tem de falhar **alto**: um `NameError` que eu
    introduzi degradou a fase de build em silêncio, e só foi apanhado porque
    outro teste procurava um achado que deixou de aparecer.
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
