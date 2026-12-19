"""Testers de projeto: descoberta, contrato e pipeline.

Um projeto da 42 não é um exercício: é uma pasta com um Makefile, vários
ficheiros, e um subject que diz o que tem de estar lá. Avaliá-lo é correr um
pipeline, e é isso que este módulo faz.

A ideia que torna tudo isto possível é **o subject como dados**. Cada projeto
tem um `subject.toml` que declara os ficheiros obrigatórios, as funções
externas permitidas, os protótipos esperados e as regras do Makefile. O
relatório é o diff entre a realidade e esse contrato — e é daí que saem as
dicas do que falta.

O pipeline é o de uma avaliação real, com fail-fast ordenado: não vale a pena
testar funções se o projeto não compila.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import runner
from .idioma import L
from .sandbox import Sandbox
from .attribution import Attributor, findings_from_memory_output
from .verdict import Fault, Finding, Report, Severity

DEFAULT_PROJECTS = Path(__file__).resolve().parents[3] / "packs" / "projetos"


class SubjectError(ValueError):
    """Erro no contrato de um projeto, não no código do aluno."""


# ---------------------------------------------------------------------------
#  O contrato
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Prototype:
    """Um protótipo que o subject exige, tal como o declara."""

    name: str
    declaration: str
    """A linha exacta do subject, ex. `unsigned int ft_lstsize(t_list *lst);`"""

    @property
    def normalized(self) -> str:
        """Sem espaços a mais, para comparar com o que está no header."""
        return normalize_prototype(self.declaration)


def normalize_prototype(text: str) -> str:
    """Reduz um protótipo à sua forma comparável.

    Remove espaços redundantes e o `;` final, junta o `*` ao tipo, e descarta os
    nomes dos parâmetros — que não fazem parte da assinatura. Assim
    `char *ft_strdup(const char *s)` e `char   *ft_strdup(const char *str)`
    comparam como iguais, mas `unsigned int ft_lstsize(t_list *)` e
    `int ft_lstsize(t_list *)` não.
    """
    text = text.strip().rstrip(";").strip()
    text = re.sub(r"\s+", " ", text)
    head, _, rest = text.partition("(")
    args, _, _ = rest.rpartition(")")

    # Nome da função: a última palavra da cabeça, sem asteriscos.
    head = head.replace("*", " * ")
    pieces = [p for p in head.split() if p]
    if not pieces:
        return text
    name = pieces[-1]
    kind = " ".join(pieces[:-1]).replace(" * ", "*").replace(" *", "*")

    cleaned: list[str] = []
    for arg in args.split(","):
        arg = arg.strip()
        if not arg:
            continue
        if arg == "void":
            cleaned.append("void")
            continue
        # Descarta o nome do parâmetro: a última palavra, se for um identificador
        # simples e não fizer parte do tipo.
        arg = re.sub(r"\s+", " ", arg).replace(" *", "*").replace("* ", "*")
        tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\*+|\[\]|\(|\)", arg)
        if len(tokens) > 1 and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tokens[-1]):
            known = {"void", "char", "int", "long", "short", "unsigned",
                     "signed", "size_t", "float", "double", "const"}
            if tokens[-1] not in known and not tokens[-1].startswith("t_"):
                arg = arg[: arg.rfind(tokens[-1])].strip()
        cleaned.append(arg.replace(" ", "") if "(" not in arg else arg)

    return f"{kind} {name}({','.join(cleaned)})".replace("  ", " ")


@dataclass(frozen=True, slots=True)
class Subject:
    """O contrato de um projeto, lido de um `subject.toml`."""

    id: str
    name: str
    version: str
    """Que versão do subject este contrato descreve. Os subjects mudam."""
    produces: str = ""
    """O que o `make` tem de produzir: `libft.a`, `push_swap`, …

    **Vazio** quando o projeto não leva Makefile. O get_next_line é assim: a
    moulinette compila as fontes com um `main` próprio e um `-D BUFFER_SIZE`,
    e as fases de build e limpeza não se aplicam.
    """

    sources: tuple[str, ...] = ()
    """Fontes a compilar quando não há Makefile."""

    defines: tuple[str, ...] = ()
    """Valores a passar com `-D`, um build por cada. Ex. `BUFFER_SIZE=1`."""
    required_files: tuple[str, ...] = ()
    forbidden_files: tuple[str, ...] = ()
    make_rules: tuple[str, ...] = ("all", "clean", "fclean", "re")
    phony: tuple[str, ...] = ()
    allowed: tuple[str, ...] | None = None
    prototypes: tuple[Prototype, ...] = ()
    header: str = ""
    bonus_rule: bool = False
    bonus_prototypes: tuple[Prototype, ...] = ()
    detect_files: tuple[str, ...] = ()
    readme: bool = False
    """O subject exige um `README.md` na raiz.

    Entrou nas versões recentes (libft 19.3, ft_printf 12.1, push_swap 1.2) e
    é **verificado à parte** dos ficheiros obrigatórios de propósito: faltar um
    README não é razão para parar de compilar, e tratá-lo como entregável
    impedia o motor de reconhecer o projeto para lhe dizer o que falta.
    """
    """Ficheiros que **identificam** o projeto sem serem obrigatórios.

    Serve para reconhecer um projeto a que falta precisamente o entregável. O
    Born2beroot entrega só o `signature.txt`: sem isto, uma pasta sem ele daria
    "não reconheci nenhum projeto" em vez de "falta o signature.txt", que é a
    coisa útil a dizer.
    """

    audit_only: bool = False
    """O projeto não se avalia de fora.

    O Born2beroot é assim: não há código para compilar, o que se avalia é a
    configuração de uma máquina virtual — e essa configuração está dentro da VM,
    não nesta pasta. O ft42 gera um script de auditoria para correr lá dentro.
    """

    norm: bool = True
    linguagem: str = "c"
    """`python` muda o pipeline inteiro: ver `pyprojeto`."""
    python: object = None
    """O contrato de Python (`pyprojeto.ContratoPy`), quando a linguagem o é."""
    notes: str = ""
    notes_en: str = ""
    """As notas em inglês; o francês recua para elas."""

    @property
    def notas(self) -> str:
        """As notas na língua actual (o português é o original)."""
        return L(self.notes, self.notes_en or self.notes)

    @property
    def is_library(self) -> bool:
        return self.produces.endswith(".a")


def load_subject(path: Path) -> Subject:
    with open(path, "rb") as handle:
        data = tomllib.load(handle)

    where = path.name
    block = data.get("subject")
    if not isinstance(block, dict):
        raise SubjectError(L(f"{where}: falta a tabela [subject]",
            f"{where}: the [subject] table is missing"))

    def text(key: str, required: bool = True, default: str = "") -> str:
        value = block.get(key, default)
        if not isinstance(value, str):
            raise SubjectError(L(f"{where}: '{key}' tem de ser texto",
                f"{where}: '{key}' must be text"))
        if required and not value.strip():
            raise SubjectError(L(f"{where}: falta '{key}'",
                f"{where}: '{key}' is missing"))
        return value

    def strings(key: str, default: tuple = ()) -> tuple[str, ...]:
        value = block.get(key)
        if value is None:
            return default
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise SubjectError(L(f"{where}: '{key}' tem de ser uma lista de texto",
                f"{where}: '{key}' must be a list of text"))
        return tuple(value)

    def protos(key: str) -> tuple[Prototype, ...]:
        found: list[Prototype] = []
        for line in strings(key):
            match = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", line)
            if match is None:
                raise SubjectError(L(f"{where}: não reconheço o protótipo {line!r}",
                    f"{where}: I do not recognise the prototype {line!r}"))
            found.append(Prototype(match.group(1), line))
        return tuple(found)

    linguagem = text("linguagem", required=False, default="c") or "c"
    python = None
    if linguagem == "python":
        from . import pyprojeto

        python = pyprojeto.le_contrato(data)
        #: Os ficheiros de cada exercício são os entregáveis — e também o que
        #: reconhece o projeto, mesmo quando falta algum.
        obrigatorios = pyprojeto.ficheiros_obrigatorios(python)
        if "required_files" not in block:
            block["required_files"] = list(obrigatorios)
        if "detect_files" not in block:
            block["detect_files"] = list(obrigatorios)
        block.setdefault("make_rules", [])
        block.setdefault("norm", False)

    return Subject(
        id=text("id"),
        name=text("name"),
        version=text("version"),
        produces=text("produces", required=False),
        sources=strings("sources"),
        defines=strings("defines"),
        required_files=strings("required_files"),
        forbidden_files=strings("forbidden_files"),
        make_rules=strings("make_rules", ("all", "clean", "fclean", "re")),
        phony=strings("phony"),
        allowed=strings("allowed") if "allowed" in block else None,
        prototypes=protos("prototypes"),
        header=text("header", required=False),
        detect_files=strings("detect_files"),
        readme=bool(block.get("readme", False)),
        audit_only=bool(block.get("audit_only", False)),
        bonus_rule=bool(block.get("bonus_rule", False)),
        bonus_prototypes=protos("bonus_prototypes"),
        norm=bool(block.get("norm", True)),
        linguagem=linguagem,
        python=python,
        notes=text("notes", required=False),
        notes_en=text("notes_en", required=False),
    )


def load_subjects(root: Path | None = None) -> dict[str, Subject]:
    directory = Path(root) if root else DEFAULT_PROJECTS
    if not directory.is_dir():
        return {}
    found: dict[str, Subject] = {}
    for path in sorted(directory.glob("*/subject.toml")):
        subject = load_subject(path)
        if subject.id in found:
            raise SubjectError(f"projeto duplicado: {subject.id}")
        found[subject.id] = subject
    return found


# ---------------------------------------------------------------------------
#  Descoberta
# ---------------------------------------------------------------------------


def detect(path: Path, subjects: dict[str, Subject]) -> Subject | None:
    """Qual projeto está nesta pasta.

    Pela presença dos ficheiros obrigatórios, não pelo nome da pasta: o teu
    libft pode estar em `milestone00/Libft` e o de um colega em `Adm/ppoco`.
    Escolhe o contrato com mais correspondências, para um projeto que inclui
    outro (o ft_printf tem um `libft/`) não ser confundido.
    """
    path = Path(path)
    best: Subject | None = None
    best_score = 0.0
    for subject in subjects.values():
        if not subject.required_files:
            continue
        present = sum(1 for f in subject.required_files if (path / f).exists())
        if present != len(subject.required_files):
            # Pode faltar justamente o entregável. Nesse caso reconhece-se o
            # projeto por outro sinal, para se poder dizer o que falta.
            pistas = sum(1 for f in subject.detect_files if (path / f).exists())
            if not pistas:
                continue
            present = pistas
        else:
            #: Dois projetos com os mesmos entregáveis (o call me maybe e o
            #: RAG são ambos `src/` + `pyproject.toml`): desempata quem tem
            #: mais pistas próprias.
            proprias = [f for f in subject.detect_files
                        if f not in subject.required_files]
            achadas = sum(1 for f in proprias if (path / f).exists())
            present += 0.1 * achadas
            #: E o Codexion e o push_swap só exigem um Makefile: quem tem
            #: pistas próprias e nenhuma está presente perde o empate.
            if proprias and not achadas:
                present -= 0.05
        if present > best_score:
            best, best_score = subject, present
    return best


# ---------------------------------------------------------------------------
#  Pipeline
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Context:
    """O que as fases partilham."""

    subject: Subject
    source: Path
    work: Path
    report: Report
    bonus: bool = False
    functions: list[str] = field(default_factory=list)
    """Funções que o projeto realmente define."""
    harness: Path | None = None
    """Pasta com os testes de função deste projeto."""


def check_deliverables(ctx: Context) -> bool:
    """Fase 1: os ficheiros obrigatórios estão lá? E os proibidos, fora?"""
    missing = [f for f in ctx.subject.required_files
               if not (ctx.work / f).exists()]
    if missing:
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L("Ficheiros obrigatórios em falta: " + ", ".join(missing),
                "Required files missing: " + ", ".join(missing)),
            why=L("O subject exige estes ficheiros, e a moulinette não os encontra.",
                "The subject requires these files, and the moulinette does not find them."),
            fix=L("Confirma os nomes; maiúsculas contam.",
                "Check the names; case matters."),
            subject_ref=ctx.subject.version,
        ))
        return False

    # Olha para o ORIGINAL, não para a cópia: a sandbox descarta `.o` e `.a`
    # por desenho — é o que impede um artefacto esquecido de fazer o teste
    # passar — e por isso a cópia nunca os teria.
    #
    # E só conta os ficheiros que o git **segue**. Um `.o` ignorado pelo
    # .gitignore não é entregue, e acusá-lo é um falso positivo: aconteceu com
    # o ft_printf e o push_swap, onde os objectos estavam em disco de uma
    # compilação e devidamente ignorados.
    tracked = tracked_files(ctx.source)
    for pattern in ctx.subject.forbidden_files:
        if tracked is None:
            candidatos = [
                p.relative_to(ctx.source) for p in ctx.source.rglob(pattern)
                if ".git" not in p.parts
            ]
        else:
            candidatos = [p for p in tracked if p.match(pattern)]
        found = sorted(str(p) for p in candidatos)
        if found:
            ctx.report.add(Finding(
                severity=Severity.BLOCKER,
                title=L("Ficheiros que não deviam ser entregues: "
                      + ", ".join(found[:8]),
                    "Files that should not be delivered: " + ", ".join(found[:8])),
                why=L(f"O subject proíbe `{pattern}`.",
                    f"The subject forbids `{pattern}`."),
                fix=L("Acrescenta-os ao .gitignore e remove-os do repositório "
                    "com `git rm --cached`.",
                    "Add them to .gitignore and remove them from the repository "
                    "with `git rm --cached`."),
                subject_ref=ctx.subject.version,
            ))
    return True


def check_readme(ctx: Context) -> bool:
    """Fase: o `README.md` que os subjects recentes exigem na raiz.

    Não bloqueia. Duas verificações, e a segunda é a que ninguém faz: a
    primeira linha tem de estar em itálico e dizer que o projeto faz parte do
    currículo da 42. O subject escreve-a por extenso, e a avaliação olha.
    """
    if not ctx.subject.readme:
        return True
    readme = ctx.work / "README.md"
    if not readme.is_file():
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L("Falta o README.md na raiz",
                "README.md is missing at the root"),
            why=L("Os subjects recentes exigem um README.md que explique o "
                "projeto a quem não o conhece.",
                "Recent subjects require a README.md that explains the project "
                "to someone who does not know it."),
            fix=L("Cria `README.md` com a primeira linha em itálico "
                "(*This project has been created as part of the 42 curriculum "
                "by <login>.*) e secções «Description» e «Instructions».",
                "Create `README.md` with the first line in italics "
                "(*This project has been created as part of the 42 curriculum "
                "by <login>.*) and «Description» and «Instructions» sections."),
            subject_ref=ctx.subject.version,
        ))
        return False
    linhas = [linha.strip() for linha in
              readme.read_text(errors="replace").splitlines() if linha.strip()]
    primeira = linhas[0] if linhas else ""
    italico = (primeira.startswith(("*", "_")) and primeira.endswith(("*", "_")))
    if not italico or "42" not in primeira:
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("A primeira linha do README.md não é a que o subject pede",
                "The first line of README.md is not the one the subject asks for"),
            why=L("O subject pede, em itálico e como primeira linha: This "
                "project has been created as part of the 42 curriculum by "
                "<login>.",
                "The subject asks, in italics and as the first line: This "
                "project has been created as part of the 42 curriculum by "
                "<login>."),
            fix=L("Põe essa frase entre asteriscos na primeira linha.",
                "Put that sentence between asterisks on the first line."),
            subject_ref=ctx.subject.version,
        ))
        return False
    return True


def check_norm(ctx: Context) -> bool:
    """Fase 2: norminette. Falhar a norma é zero na moulinette."""
    if not ctx.subject.norm:
        return True
    if not runner.tool_available("norminette"):
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("norminette não está instalado",
                "norminette is not installed"),
            fault=Fault.ENVIRONMENT,
            why=L("Não foi possível verificar a Norma.",
                "The Norm could not be checked."),
            fix="`pip install norminette`",
        ))
        return True

    sources = delivered_sources(ctx.work, ctx.subject.required_files)
    if not sources:
        return True
    # Caminhos RELATIVOS, de propósito: o norminette imprime o nome tal como o
    # recebe, e com caminhos absolutos dois `libft.h` em pastas diferentes
    # apareciam como o mesmo ficheiro — o relatório dizia 41 erros num ficheiro
    # que tem 1. Apanhado ao correr contra um libft com uma cópia de entrega
    # antiga lá dentro.
    relative = [str(s.relative_to(ctx.work)) for s in sources]
    result = runner.run(
        ["norminette", *relative], cwd=ctx.work, timeout=240
    )
    bad: dict[str, list[str]] = {}
    current = ""
    for line in result.stdout.splitlines():
        if line.endswith(": Error!"):
            current = line.split(":")[0]
            bad.setdefault(current, [])
        elif line.startswith("Error:") and current:
            bad[current].append(line.strip())

    for name, errors in bad.items():
        #: A linha do primeiro erro, que o norminette diz e que o relatório
        #: deitava fora. "Norma: libft.h" quando tinha "libft.h:63" na mão —
        #: saber a linha é a diferença entre corrigir e procurar.
        primeira = _linha_do_erro(errors[0]) if errors else None
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L(f"Norma: {name}", f"Norm: {name}"),
            #: A linha não se repete aqui: o relatório já a imprime a seguir
            #: ao título, em `ficheiro:linha`, que é a forma que se cola num
            #: editor.
            why=L(f"{len(errors)} erro(s) de norma.",
                f"{len(errors)} norm error(s)."),
            fix=L("Corre `norminette` nesse ficheiro e corrige de cima para baixo.",
                "Run `norminette` on that file and fix it from top to bottom."),
            file=name,
            line=primeira,
            evidence="\n".join(errors[:12]),
        ))
    return not bad


def _linha_do_erro(erro: str) -> int | None:
    """O número de linha que o norminette põe numa mensagem de erro.

    A forma é `Error: NOME  (line:  63, col:  25): descrição`.
    """
    achado = re.search(r"line:\s*(\d+)", erro)
    return int(achado.group(1)) if achado else None


def tracked_files(root: Path) -> list[Path] | None:
    """Ficheiros que o git segue, relativos à raiz. `None` fora de um repo.

    É esta a lista que a moulinette vê: o que está em disco mas ignorado não é
    entregue.
    """
    result = runner.run(["git", "-C", str(root), "ls-files", "-z"], timeout=60)
    if not result.ok or not result.stdout:
        return None
    return [Path(name) for name in result.stdout.split("\0") if name]


def project_copies(root: Path, required: tuple[str, ...]) -> list[Path]:
    """Subpastas que são elas próprias cópias do projeto.

    Têm Makefile e os ficheiros obrigatórios. Uma entrega antiga guardada em
    `pronto/entrega_2/` é o caso típico.
    """
    # Com um contrato que exige só o Makefile, qualquer subpasta com um
    # Makefile contaria como cópia — e o push_swap, que tem Makefiles em
    # subpastas de testes, dava seis falsos positivos. Por isso exige-se mais
    # do que um ficheiro para a correspondência valer.
    if len(required) < 2:
        return []
    found: list[Path] = []
    for path in sorted(root.rglob("Makefile")):
        if path.parent == root:
            continue
        if any(p.startswith(".") for p in path.relative_to(root).parts):
            continue
        if all((path.parent / f).exists() for f in required):
            found.append(path.parent)
    return found


def delivered_sources(root: Path, required: tuple[str, ...] = ()) -> list[Path]:
    """Os ficheiros que o projeto entrega, para a norma e para o relatório.

    Exclui as pastas que começam por ponto. Num libft real encontrámos um
    `.lixo/` com rascunhos antigos, e varrer tudo dava 119 ficheiros em vez dos
    44 do projeto — a norma passava a falar de código que ninguém entrega.

    Exclui também as **cópias do projeto** em subpastas. O norminette imprime
    só o nome base do ficheiro, por isso dois `libft.h` em pastas diferentes
    apareciam como o mesmo e o relatório somava os erros dos dois: dizia 41
    erros num ficheiro que tem 1.

    Isto não é só cosmético: a moulinette clona o repositório inteiro, por isso
    ficheiros a mais são um problema a sério. Mas é um problema **diferente** de
    "o teu código não passa a norma", e o relatório diz as duas coisas em
    separado.
    """
    excluded = [p for p in project_copies(root, required)]
    found: list[Path] = []
    for path in sorted([*root.rglob("*.c"), *root.rglob("*.h")]):
        relative = path.relative_to(root)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if any(path.is_relative_to(copy) for copy in excluded):
            continue
        found.append(path)
    return found


def check_strays(ctx: Context) -> bool:
    """Fontes em pastas que o projeto não devia entregar.

    Duas coisas diferentes, e as duas aparecem no relatório em separado:
    rascunhos em pastas escondidas, e **cópias do próprio projeto** em
    subpastas. A segunda é mais traiçoeira: uma entrega antiga em
    `pronto/entrega_2/` tem o seu próprio `libft.h` que também falha a norma, e
    a moulinette clona tudo.
    """
    copies = [
        str(p.relative_to(ctx.work))
        for p in project_copies(ctx.work, ctx.subject.required_files)
    ]
    if copies:
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L(f"{len(copies)} cópia(s) do projeto dentro do projeto",
                f"{len(copies)} copy(ies) of the project inside the project"),
            why=(
                L("Estas pastas têm os ficheiros obrigatórios e um Makefile "
                "próprio: " + ", ".join(copies[:4])
                + ". A moulinette clona o repositório inteiro, por isso o "
                "código delas também é avaliado.",
                    "These folders have the required files and their own Makefile: "
                    + ", ".join(copies[:4])
                    + ". The moulinette clones the whole repository, so their code "
                    "is evaluated too.")
            ),
            fix=L("Guarda as entregas antigas noutro sítio, ou em branches.",
                "Keep old submissions somewhere else, or in branches."),
        ))

    extras = []
    for path in sorted([*ctx.work.rglob("*.c"), *ctx.work.rglob("*.h")]):
        if nossos(path.relative_to(ctx.work)):
            continue
        relative = path.relative_to(ctx.work)
        if any(part.startswith(".") for part in relative.parts):
            extras.append(str(relative))
    if extras:
        ctx.report.add(Finding(
            severity=Severity.HINT,
            title=L(f"{len(extras)} ficheiro(s) de código em pastas escondidas",
                f"{len(extras)} code file(s) in hidden folders"),
            why=(
                L("A moulinette clona o repositório inteiro, incluindo pastas "
                "que começam por ponto. Exemplos: "
                + ", ".join(extras[:4]),
                    "The moulinette clones the whole repository, including folders "
                    "that start with a dot. Examples: " + ", ".join(extras[:4]))
            ),
            fix=L("Se são rascunhos, acrescenta-os ao .gitignore e remove-os do "
                "repositório com `git rm -r --cached`.",
                "If they are drafts, add them to .gitignore and remove them from "
                "the repository with `git rm -r --cached`."),
        ))
    return True


def check_build(ctx: Context) -> bool:
    """Fase 3: compila, não faz relink, e as regras existem."""
    if not ctx.subject.produces:
        return check_build_without_make(ctx)
    makefile = ctx.work / "Makefile"
    if not makefile.exists():
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L("Não há Makefile",
                "There is no Makefile"),
            why=L("Todos os projetos da 42 são entregues com um Makefile.",
                "Every 42 project is delivered with a Makefile."),
            fix=L("Escreve um com as regras all, clean, fclean e re.",
                "Write one with the rules all, clean, fclean and re."),
        ))
        return False

    text = makefile.read_text(errors="replace")
    declared = set(re.findall(r"^([A-Za-z_][\w.-]*)\s*:", text, re.MULTILINE))
    expanded = _expanded_targets(text)
    rules = declared | expanded

    missing = [r for r in ctx.subject.make_rules if r not in rules]
    if missing:
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L("Regras em falta no Makefile: " + ", ".join(missing),
                "Rules missing from the Makefile: " + ", ".join(missing)),
            why=L("O subject exige estas regras.",
                  "The subject requires these rules."),
            fix=L("Acrescenta-as. O `re` costuma ser `re: fclean all`.",
                "Add them. `re` is usually `re: fclean all`."),
            subject_ref=ctx.subject.version,
        ))

    ctx.bonus = "bonus" in rules
    if ctx.subject.bonus_rule and not ctx.bonus:
        ctx.report.add(Finding(
            severity=Severity.HINT,
            title=L("Não há regra `bonus`",
                "There is no `bonus` rule"),
            why=L("O subject prevê uma parte bónus, construída por `make bonus`.",
                "The subject has a bonus part, built by `make bonus`."),
            fix=L("Se fizeste o bónus, separa-o: `all` só com a parte "
                "obrigatória, e `bonus` com as duas.",
                "If you did the bonus, keep it apart: `all` with only the "
                "mandatory part, and `bonus` with both."),
            subject_ref=ctx.subject.version,
        ))

    phony = set()
    for line in text.splitlines():
        if line.strip().startswith(".PHONY"):
            phony |= set(line.split(":", 1)[1].split())
    falta_phony = [p for p in ctx.subject.phony if p in rules and p not in phony]
    if falta_phony:
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("Alvos sem .PHONY: " + ", ".join(falta_phony),
                "Targets without .PHONY: " + ", ".join(falta_phony)),
            why=L("Se existir um ficheiro com o nome do alvo, a receita não corre.",
                "If a file with the target's name exists, the recipe does not run."),
            fix=".PHONY: " + " ".join(sorted(ctx.subject.phony)),
        ))

    target = "bonus" if ctx.bonus else "all"
    result = runner.make(target, cwd=ctx.work, timeout=300)
    produced = ctx.work / ctx.subject.produces
    if not result.ok or not produced.exists():
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L(f"`make {target}` não produziu {ctx.subject.produces}",
                f"`make {target}` did not produce {ctx.subject.produces}"),
            why=(L(f"O make saiu com {result.status}.",
                f"make exited with {result.status}.")
                 if not result.ok else
                 L(f"O make correu bem mas o {ctx.subject.produces} não existe.",
                     f"make succeeded but {ctx.subject.produces} does not exist.")),
            fix=L("Confirma que o nome do alvo é o ficheiro que a receita cria.",
                "Check that the target's name is the file the recipe creates."),
            evidence=(result.stdout + result.stderr)[-1500:],
        ))
        return False

    second = runner.make(target, cwd=ctx.work, timeout=300)
    if runner.relinks_from(second):
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L("O Makefile faz relink",
                "The Makefile relinks"),
            why=L("Correr `make` duas vezes seguidas refez trabalho já feito.",
                "Running `make` twice in a row redid work already done."),
            fix=(
                L("Três causas, por ordem de frequência: o nome do alvo não é o "
                "ficheiro que a receita cria (usa `-o $@`); uma dependência é "
                "um alvo .PHONY; ou uma pasta é dependência sem o `|`.",
                    "Three causes, most frequent first: the target's name is not the "
                    "file the recipe creates (use `-o $@`); a dependency is a .PHONY "
                    "target; or a folder is a dependency without the `|`.")
            ),
            evidence=(second.stdout + second.stderr)[-800:],
        ))
    return True


def check_build_without_make(ctx: Context) -> bool:
    """Compila as fontes à mão, uma vez por valor de `-D`.

    É o que a moulinette faz num projeto sem Makefile: junta as tuas fontes a um
    `main` dela e compila com as flags e os defines do subject. O
    get_next_line é testado com vários `BUFFER_SIZE` precisamente porque o
    tamanho do buffer é onde os bugs se esondem.
    """
    sources = [ctx.work / f for f in ctx.subject.sources]
    faltam = [f for f, p in zip(ctx.subject.sources, sources) if not p.exists()]
    if faltam:
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L("Fontes em falta: " + ", ".join(faltam),
                "Missing sources: " + ", ".join(faltam)),
            why=L("O subject exige estes ficheiros.",
                  "The subject requires these files."),
            fix=L("Confirma os nomes; maiúsculas contam.",
                "Check the names; case matters."),
            subject_ref=ctx.subject.version,
        ))
        return False

    # Um objecto por fonte. `cc -c a.c b.c -o algo` é inválido: não se pode dar
    # `-o` com `-c` e vários ficheiros ao mesmo tempo, e a primeira versão disto
    # reportava "não compila" em código perfeitamente correcto.
    build = ctx.work / ".ft42-build"
    build.mkdir(exist_ok=True)
    defines = list(ctx.subject.defines) or [""]
    for define in defines:
        flags = [f"-D{define}"] if define else []
        for fonte in sources:
            compiled = runner.compile_c(
                [fonte],
                build / (fonte.stem + ".o"),
                cwd=ctx.work,
                include_dirs=[ctx.work],
                extra_flags=[*flags, "-c"],
                jaula=ctx.work,
            )
            if not compiled.ok:
                ctx.report.add(Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{fonte.name} não compila com "
                          f"{define or 'as flags do subject'}",
                        f"{fonte.name} does not compile with "
                        f"{define or 'the subject flags'}"),
                    why=f"Flags: {' '.join(runner.CFLAGS)} {' '.join(flags)}",
                    fix=L("Lê o primeiro erro; os outros costumam ser "
                        "consequência dele.",
                        "Read the first error; the others usually follow from it."),
                    evidence=compiled.log[-1200:],
                    subject_ref=ctx.subject.version,
                ))
                return False
    return True


def _expanded_targets(text: str) -> set[str]:
    """Alvos escritos como `$(NAME):`, resolvendo a variável."""
    variables = dict(
        re.findall(r"^\s*([A-Za-z_]\w*)\s*[:?+]?=\s*(.*)$", text, re.MULTILINE)
    )
    found: set[str] = set()
    for name in re.findall(r"^\$\((\w+)\)\s*:", text, re.MULTILINE):
        value = variables.get(name, "").strip()
        if value:
            found.add(value)
    return found


#: O que o compilador pode pôr no lugar de uma função permitida.
TROCAS_DO_COMPILADOR = {
    "printf": {"puts", "putchar"},
    "fprintf": {"fputs", "fputc", "fwrite"},
    "dprintf": set(),
}


def check_forbidden(ctx: Context) -> bool:
    """Fase 4: funções externas contra a lista do subject, por `nm -u`."""
    if ctx.subject.allowed is None or not ctx.subject.produces:
        return True
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return True

    from .cex import external_symbols

    permitted = {f.strip() for f in ctx.subject.allowed if f.strip()}
    #: O compilador troca chamadas por outras equivalentes: um
    #: `printf("x\n")` sai `puts`, um `fprintf(stderr, "Error\n")` sai
    #: `fwrite`. Acusar isso seria acusar código certo.
    for pedida, trocas in TROCAS_DO_COMPILADOR.items():
        if pedida in permitted:
            permitted |= trocas
    used = external_symbols(produced)
    extra = [
        s for s in used
        if s not in permitted
        and not s.startswith(("__", "_GLOBAL"))
        and s not in {"memcpy", "memset"}  # o compilador pode gerá-las
    ]
    if extra:
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L("Funções não permitidas: " + ", ".join(extra),
                "Functions not allowed: " + ", ".join(extra)),
            why=L("O subject permite apenas: "
                  + (", ".join(sorted(permitted)) or "nenhuma"),
                  "The subject allows only: "
                  + (", ".join(sorted(permitted)) or "none")),
            fix=L("Verifica com `nm -u " + ctx.subject.produces + "`.",
                "Check with `nm -u " + ctx.subject.produces + "`."),
            subject_ref=ctx.subject.version,
        ))
        return False
    return True


def check_prototypes(ctx: Context) -> bool:
    """Fase 5: as assinaturas no header são as que o subject exige.

    Esta fase existe por um caso real, e a história dele mudou de lado quando
    o subject foi lido a sério: o `libft.h` deste repositório declara
    `unsigned int ft_lstsize(t_list *lst);`, este contrato dizia `int`, e o
    motor acusava um protótipo errado. O subject **19.3 pede `unsigned int`** —
    quem estava errado era o contrato, não o aluno.

    A fase continua a ser necessária (um tipo de retorno trocado passa pelo
    norminette e é rejeitado pela moulinette), e ganhou uma lição: um contrato
    escrito de memória acusa gente inocente. Os factos vêm do subject, pelo
    `tools/ler_subject.py`, com a versão registada em `version`.
    """
    if not ctx.subject.prototypes or not ctx.subject.header:
        return True
    header = ctx.work / ctx.subject.header
    if not header.exists():
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L(f"Header em falta: {ctx.subject.header}",
                f"Header missing: {ctx.subject.header}"),
            why=L("O subject exige este ficheiro.",
                "The subject requires this file."),
            fix=L("Cria-o com os protótipos e uma guarda de inclusão.",
                "Create it with the prototypes and an include guard."),
        ))
        return False

    declared = header_prototypes(header.read_text(errors="replace"))

    wanted = list(ctx.subject.prototypes)
    # Os de bónus verificam-se quando **estão declarados**, mesmo sem regra
    # `bonus`. Se o header os declara, têm de estar certos — e era assim que o
    # um tipo de retorno trocado passava sem ser visto.
    wanted += [
        p for p in ctx.subject.bonus_prototypes
        if ctx.bonus or p.name in declared
    ]

    ok = True
    for proto in wanted:
        found = declared.get(proto.name)
        if found is None:
            ctx.report.add(Finding(
                severity=Severity.BLOCKER,
                title=L(f"Protótipo em falta: {proto.name}",
                    f"Prototype missing: {proto.name}"),
                why=L(f"O subject exige `{proto.declaration}`.",
                      f"The subject requires `{proto.declaration}`."),
                fix=L(f"Acrescenta-o ao {ctx.subject.header}.",
                      f"Add it to {ctx.subject.header}."),
                file=ctx.subject.header,
                subject_ref=ctx.subject.version,
            ))
            ok = False
            continue
        if normalize_prototype(found) != proto.normalized:
            ctx.report.add(Finding(
                severity=Severity.BLOCKER,
                title=L(f"Protótipo diferente do subject: {proto.name}",
                    f"Prototype differs from the subject: {proto.name}"),
                why=(L(f"O subject pede  `{proto.normalized}`\n"
                     f"e o teu header tem `{normalize_prototype(found)}`",
                    f"The subject asks for `{proto.normalized}`\n"
                    f"and your header has    `{normalize_prototype(found)}`")),
                fix=L("A moulinette compila contra o protótipo do subject; "
                    "qualquer diferença de tipo é rejeitada.",
                    "The moulinette compiles against the subject's prototype; "
                    "any type difference is rejected."),
                file=ctx.subject.header,
                subject_ref=ctx.subject.version,
            ))
            ok = False
    return ok


def header_prototypes(text: str) -> dict[str, str]:
    """Os protótipos declarados num header, por nome de função.

    A primeira versão usava uma expressão regular com `DOTALL`, e o `.` passou a
    corresponder a mudanças de linha — o resultado foi engolir o header inteiro
    como se fosse um protótipo só. Apanhado ao correr contra um libft real.

    Agora: tira comentários e linhas de pré-processador, junta as continuações,
    e divide por `;`. Cada pedaço que tenha parêntesis é um protótipo.
    """
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.DOTALL)
    text = re.sub(r"//[^\n]*", " ", text)
    text = text.replace("\\\n", " ")
    lines = [
        line for line in text.splitlines()
        if not line.lstrip().startswith("#")
    ]
    body = " ".join(lines)

    found: dict[str, str] = {}
    for chunk in body.split(";"):
        chunk = chunk.strip()
        if "(" not in chunk or "{" in chunk or "}" in chunk:
            continue
        if chunk.startswith(("typedef", "struct", "union", "enum")):
            continue
        # O nome é o identificador imediatamente antes do primeiro parêntesis.
        match = re.search(r"([A-Za-z_]\w*)\s*\(", chunk)
        if match is None:
            continue
        found[match.group(1)] = chunk
    return found


#: As pastas que o ft42 cria dentro da cópia: o harness compilado e os objectos
#: com sanitizer. **Não são do aluno**, e contá-las fazia o `make clean` dele
#: parecer errado — um falso-FAIL que a própria ferramenta introduzia.
_NOSSAS = ".ft42-"


def nossos(path: Path) -> bool:
    """Se este caminho está numa pasta de trabalho do ft42."""
    return any(parte.startswith(_NOSSAS) for parte in path.parts)


def objetos_do_aluno(root: Path) -> list[Path]:
    """Os `.o` que o projeto deixou, sem contar os nossos."""
    return [p for p in root.rglob("*.o") if not nossos(p.relative_to(root))]


def check_clean(ctx: Context) -> bool:
    """Fase 6: `clean` e `fclean` fazem o que dizem."""
    if not ctx.subject.produces:
        return True
    produced = ctx.work / ctx.subject.produces
    objects = objetos_do_aluno(ctx.work)

    if "clean" in ctx.subject.make_rules:
        runner.make("clean", cwd=ctx.work, timeout=120)
        left = objetos_do_aluno(ctx.work)
        if left:
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L("`make clean` não apagou todos os objectos",
                    "`make clean` did not remove every object"),
                why=L("Ficaram: ", "Left behind: ", "Restés : ")
                + ", ".join(p.name for p in left[:8]),
                fix=L("O `clean` tem de apagar `$(OBJS)`, e descer às subpastas "
                    "se houver.",
                    "`clean` must remove `$(OBJS)`, and go into subfolders if "
                    "there are any."),
            ))

    if "fclean" in ctx.subject.make_rules:
        runner.make("fclean", cwd=ctx.work, timeout=120)
        if produced.exists():
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"`make fclean` não apagou o {ctx.subject.produces}",
                    f"`make fclean` did not remove {ctx.subject.produces}"),
                why=L("Depois de `make fclean`, a pasta devia estar como estava.",
                    "After `make fclean`, the folder should be as it was."),
                fix=L(f"`fclean: clean` e `rm -f {ctx.subject.produces}`.",
                      f"`fclean: clean` and `rm -f {ctx.subject.produces}`.",
                      f"`fclean: clean` et `rm -f {ctx.subject.produces}`."),
            ))
        left = objetos_do_aluno(ctx.work)
        if left:
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L("`make fclean` deixou objectos atrás",
                    "`make fclean` left objects behind"),
                why=L("Ficaram: ", "Left behind: ", "Restés : ")
                + ", ".join(p.name for p in left[:8]),
                fix=L("Confirma que o `fclean` depende do `clean`.",
                    "Check that `fclean` depends on `clean`."),
            ))
    _ = objects
    return True


def check_functions(ctx: Context) -> bool:
    """Fase 7: cada função comparada com a sua referência.

    Cada função corre no **seu processo**. Um `ft_strdup` que rebenta não pode
    levar consigo os testes das outras 42 — é o mesmo princípio da atribuição:
    um problema num sítio não deve esconder o estado dos outros.

    Os testes vivem em `packs/projetos/<projeto>/harness/teste_<nome>.c` e são
    compilados contra o `libft.a` do aluno.
    """
    harness = ctx.harness
    if harness is None or not harness.is_dir():
        return True

    if not ctx.subject.produces:
        return True
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return True

    testes = sorted(harness.glob("teste_*.c"))
    if not testes:
        return True

    #: As de bónus são opcionais: se não estiverem no projeto, não se aponta
    #: nada. Só as obrigatórias é que geram a dica do que falta.
    opcionais = {p.name for p in ctx.subject.bonus_prototypes}
    #: Nomes de função que o subject exige. Um ficheiro de teste cujo nome não
    #: esteja aqui agrupa casos (`teste_ft_printf_ptr.c`) e corre sempre.
    exigidas = {p.name for p in ctx.subject.prototypes} | opcionais

    build = ctx.work / ".ft42-harness"
    build.mkdir(exist_ok=True)
    # A infraestrutura é partilhada por todos os projetos; os `teste_*.c` são
    # de cada um. Antes estava duplicada por projeto.
    for pasta in (DEFAULT_PROJECTS / "comum", harness):
        for extra in ("ft42.h", "main.c"):
            origem = pasta / extra
            if origem.exists():
                (build / extra).write_text(origem.read_text())

    extra_libs = ["-lbsd"] if _has_libbsd() else []
    falhadas: list[str] = []
    for teste in testes:
        nome = teste.stem.removeprefix("teste_")
        if ctx.functions and nome in exigidas and nome not in ctx.functions:
            if nome not in opcionais:
                ctx.report.add(Finding(
                    severity=Severity.HINT,
                    title=L(f"{nome} não está no teu projeto",
                        f"{nome} is not in your project"),
                    why=L("O subject exige esta função.",
                        "The subject requires this function."),
                    fix=L(f"Cria o {nome}.c e acrescenta-o ao SRCS do Makefile.",
                        f"Create {nome}.c and add it to SRCS in the Makefile."),
                    subject_ref=ctx.subject.version,
                ))
            continue

        alvo = build / nome
        copia = build / teste.name
        copia.write_text(teste.read_text())
        compiled = runner.compile_c(
            [copia, build / "main.c"],
            alvo,
            cwd=build,
            include_dirs=[build, ctx.work],
            # O harness testa casos que o compilador recusa avisar sobre, como
            # `%s` com NULL: é comportamento indefinido pela norma, mas a
            # moulinette testa-o e o glibc imprime `(null)`. Estas duas flags
            # valem **só para o harness**; o código do aluno continua a ser
            # compilado com `-Wall -Wextra -Werror` inteiros.
            extra_flags=["-Wno-format-overflow", "-Wno-format-truncation"],
            libs=[str(produced), *extra_libs],
            jaula=ctx.work,
        )
        if not compiled.ok:
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{nome}: o teste não compila contra o teu libft.a",
                    f"{nome}: the test does not compile against your libft.a"),
                why=L("Normalmente é o protótipo no header a não bater com o "
                    "que o subject pede, ou a função não estar no arquivo.",
                    "Usually the prototype in the header does not match what the "
                    "subject asks for, or the function is not in the archive."),
                fix=L(f"Confirma a assinatura de {nome} no {ctx.subject.header}.",
                    f"Check the signature of {nome} in {ctx.subject.header}."),
                evidence=compiled.log[-900:],
            ))
            falhadas.append(nome)
            continue

        result = runner.run([alvo], cwd=build, timeout=30, jaula=ctx.work)
        if result.crashed:
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{nome}: rebentou com SIG{result.signal_name}",
                    f"{nome}: crashed with SIG{result.signal_name}"),
                why=result.diagnosis,
                fix=L("Corre com `-fsanitize=address -g` para ter a linha exacta.",
                    "Run it with `-fsanitize=address -g` to get the exact line."),
                evidence=result.stdout[-600:],
            ))
            falhadas.append(nome)
        elif result.timed_out:
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{nome}: não terminou em 30s",
                    f"{nome}: did not finish in 30s"),
                why=L("Normalmente é um ciclo cuja condição nunca fica falsa.",
                    "Usually a loop whose condition never becomes false."),
                fix=L("Confirma que o índice avança em todos os caminhos.",
                    "Check that the index moves forward on every path."),
            ))
            falhadas.append(nome)
        elif result.status != 0:
            linhas = [l for l in result.stdout.splitlines() if l.strip()]
            resumo = linhas[-1] if linhas else ""
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{nome}: {result.status} caso(s) falhado(s)  [{resumo}]",
                    f"{nome}: {result.status} case(s) failed  [{resumo}]"),
                why=L("Cada caso diz o que se esperava e o que veio.",
                    "Each case says what was expected and what came."),
                fix=L(f"`man 3 {nome.removeprefix('ft_')}` descreve o "
                    "comportamento exacto que tens de reproduzir.",
                    f"`man 3 {nome.removeprefix('ft_')}` describes the exact "
                    "behaviour you have to reproduce."),
                evidence="\n".join(linhas[:-1][:14]),
            ))
            falhadas.append(nome)

    testadas = len(testes) - len(falhadas)
    ctx.report.total_cases = len(testes)
    ctx.report.passed_cases = testadas
    return not falhadas


def check_memory(ctx: Context) -> bool:
    """Fase 8: memory safety, com a culpa atribuída.

    Era o buraco maior da ferramenta: as flags do sanitizer existiam em
    `runner.SANITIZE`, o módulo que atribui a culpa existia e estava testado, e
    **nada chamava nenhum dos dois**. Memory safety é um dos quatro requisitos
    declarados deste projeto, e o pipeline só dizia ao aluno para correr o
    sanitizer ele próprio.

    Recompila-se o harness com `-fsanitize=address,undefined`, corre-se, e a
    saída passa pelo `Attributor`. **É aqui que a atribuição ganha sentido:** o
    `main.c` do harness pode ter a sua própria fuga, e culpar o aluno por ela é
    exactamente o falso-FAIL da francinette que motivou este projeto inteiro.

    Uma fuga do harness sai como `Fault.HARNESS` e **não conta contra a pessoa**
    (`Report.exit_code == 2`, não 1).
    """
    harness = ctx.harness
    if harness is None or not harness.is_dir() or not ctx.subject.produces:
        return True
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return True
    testes = sorted(harness.glob("teste_*.c"))
    if not testes:
        return True

    #: Sem a `libasan` o `-fsanitize=address` falha a ligar, e esta fase ficava
    #: silenciosamente sem fazer nada. Um teste que não corre tem de o dizer:
    #: senão lê-se como "não há fugas".
    if not runner.sanitizer_works():
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("A verificação de memória não correu",
                "The memory check did not run"),
            fault=Fault.ENVIRONMENT,
            why=L("O `-fsanitize=address` não produz um binário que corra nesta "
                "máquina: falta a biblioteca de runtime do sanitizer.",
                "`-fsanitize=address` does not produce a binary that runs on this "
                "machine: the sanitizer runtime library is missing."),
            fix=L("`sudo apt install libasan8` (ou o pacote equivalente do teu "
                "sistema). Até lá, **este relatório não diz nada sobre fugas** "
                "— o silêncio aqui não é um passe.",
                "`sudo apt install libasan8` (or your system's equivalent "
                "package). Until then, **this report says nothing about leaks** "
                "— silence here is not a pass."),
        ))
        return True

    build = ctx.work / ".ft42-asan"
    build.mkdir(exist_ok=True)
    for pasta in (DEFAULT_PROJECTS / "comum", harness):
        for extra in ("ft42.h", "main.c"):
            origem = pasta / extra
            if origem.exists():
                (build / extra).write_text(origem.read_text())

    #: O `.a` do aluno foi compilado **sem** sanitizer, e o ASan consegue
    #: instrumentar só o que vê. Para apanhar as fugas do código do aluno é
    #: preciso recompilar as fontes dele com o sanitizer, em vez de ligar o
    #: arquivo já feito.
    fontes = [
        f for f in sorted(ctx.work.glob("*.c"))
        if not f.name.startswith(("main", "test"))
    ]
    if not fontes:
        return True

    attributor = Attributor(
        student_roots=[ctx.work],
        harness_roots=[build, DEFAULT_PROJECTS],
        student_files=[f.name for f in fontes],
        #: O harness é nosso e há um teste que o prova livre de fugas contra um
        #: libft real. É essa premissa que torna uma fuga atribuível: sem ela,
        #: `malloc ← ft_strdup ← teste` não se distingue de "o teste não
        #: libertou", e não se podia culpar ninguém.
        trust_harness=True,
    )

    #: As fontes do aluno compilam-se **uma vez**. A primeira versão
    #: recompilava-as por cada um dos 43 testes, e a avaliação do libft levava
    #: 67 segundos em vez de 25 — numa ferramenta que se corre antes de cada
    #: entrega, isso é tempo que se paga muitas vezes.
    objetos: list[Path] = []
    for fonte in fontes:
        objeto = build / (fonte.stem + ".asan.o")
        compilado = runner.compile_c(
            [fonte], objeto, cwd=build, include_dirs=[build, ctx.work],
            extra_flags=["-c"], sanitize=True, timeout=120.0, jaula=ctx.work,
        )
        if not compilado.ok:
            #: Não compilar com sanitizer não é um achado contra o aluno: a
            #: fase das funções já compilou sem ele e reportou o que houvesse.
            return True
        objetos.append(objeto)

    extra_libs = ["-lbsd"] if _has_libbsd() else []
    achados: list[Finding] = []
    corridos = 0
    for teste in testes:
        nome = teste.stem.removeprefix("teste_")
        if ctx.functions and nome not in ctx.functions and nome in {
            p.name for p in (*ctx.subject.prototypes,
                             *ctx.subject.bonus_prototypes)
        }:
            continue
        copia = build / teste.name
        copia.write_text(teste.read_text())
        compiled = runner.compile_c(
            [copia, build / "main.c", *objetos],
            build / f"asan_{nome}",
            cwd=build,
            include_dirs=[build, ctx.work],
            extra_flags=["-Wno-format-overflow", "-Wno-format-truncation"],
            libs=extra_libs,
            sanitize=True,
            timeout=120.0,
            jaula=ctx.work,
        )
        if not compiled.ok:
            #: Não compilar com sanitizer não é um achado contra o aluno: a
            #: fase das funções já compilou sem ele e reportou o que houvesse.
            continue

        #: `detect_leaks=1` é o padrão no Linux, mas vale declará-lo; o
        #: `abort_on_error=0` deixa o programa acabar para se verem **todas** as
        #: fugas e não só a primeira.
        result = runner.run(
            [build / f"asan_{nome}"], cwd=build, timeout=60, jaula=ctx.work,
            #: Sem RLIMIT_AS (o ASan reserva TB); o teto é o hard_rss_limit_mb.
            limites=runner.SEM_LIMITE_DE_MEMORIA,
            env={"ASAN_OPTIONS":
                 "detect_leaks=1:abort_on_error=0:hard_rss_limit_mb=2048",
                 "UBSAN_OPTIONS": "print_stacktrace=1"},
        )
        corridos += 1
        saida = result.stdout + result.stderr
        for achado in findings_from_memory_output(saida, attributor):
            achados.append(Finding(
                severity=achado.severity,
                title=f"{nome}: {achado.title}",
                fault=achado.fault,
                why=achado.why,
                fix=achado.fix,
                file=achado.file,
                line=achado.line,
                evidence=achado.evidence,
            ))

    if not corridos:
        return True

    #: Dedupe: a mesma fuga aparece em todos os testes que chamam a função.
    vistos: set[tuple] = set()
    limpo = True
    for achado in achados:
        chave = (achado.title.split(": ", 1)[-1], achado.file, achado.fault)
        if chave in vistos:
            continue
        vistos.add(chave)
        ctx.report.add(achado)
        if achado.counts_against_student:
            limpo = False
    return limpo


def _has_libbsd() -> bool:
    return Path("/usr/include/bsd/string.h").exists()


def check_symbols(ctx: Context) -> bool:
    """Que funções o projeto realmente define. Alimenta a fase das funções."""
    if not ctx.subject.produces:
        return True
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return True
    from .cex import defined_symbols

    ctx.functions = defined_symbols(produced)
    esperadas = [p.name for p in ctx.subject.prototypes]
    faltam = [f for f in esperadas if f not in ctx.functions]
    if faltam:
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L(f"{len(faltam)} função(ões) em falta no {ctx.subject.produces}",
                f"{len(faltam)} function(s) missing from {ctx.subject.produces}"),
            why=L("Não estão no arquivo: " + ", ".join(faltam[:10])
                + ("…" if len(faltam) > 10 else ""),
                "Not in the archive: " + ", ".join(faltam[:10])
                + ("…" if len(faltam) > 10 else "")),
            fix=L("Confirma que estão todas no SRCS do Makefile.",
                "Check that they are all in SRCS in the Makefile."),
            subject_ref=ctx.subject.version,
        ))
    return True


def check_program(ctx: Context) -> bool:
    """Fase 8: verificador próprio do projeto, quando existe.

    Alguns projetos produzem um **programa**, não uma biblioteca, e a sua
    correcção não se verifica função a função: o push_swap avalia-se aplicando
    as operações que imprime à pilha inicial e vendo se fica ordenada.

    Essa lógica é específica de cada projeto e não pertence ao núcleo. Por isso,
    se existir `packs/projetos/<id>/verificar.py` com uma função
    `verificar(binario, report)`, é chamada aqui.
    """
    if not ctx.subject.produces:
        return True
    modulo = DEFAULT_PROJECTS / ctx.subject.id / "verificar.py"
    if not modulo.exists():
        return True
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return True

    import importlib.util

    spec = importlib.util.spec_from_file_location(
        f"ft42_verificar_{ctx.subject.id}", modulo
    )
    if spec is None or spec.loader is None:
        return True
    import sys

    carregado = importlib.util.module_from_spec(spec)
    #: Registado antes de correr: um `@dataclass` no verificador procura o
    #: seu módulo em `sys.modules`.
    sys.modules[spec.name] = carregado
    spec.loader.exec_module(carregado)
    verificar = getattr(carregado, "verificar", None)
    if verificar is None:
        return True
    return bool(verificar(produced, ctx.report))


#: O pipeline, em ordem. Uma fase que devolve False pára o resto: não vale a
#: pena testar funções se o projeto não compila.
PIPELINE = (
    ("entregáveis", check_deliverables, True),
    ("ficheiros a mais", check_strays, False),
    ("readme", check_readme, False),
    ("norma", check_norm, False),
    ("build", check_build, True),
    ("funções proibidas", check_forbidden, False),
    ("protótipos", check_prototypes, False),
    ("símbolos", check_symbols, False),
    ("funções", check_functions, False),
    ("memória", check_memory, False),
    ("programa", check_program, False),
    ("limpeza", check_clean, False),
)


#: O nome de cada fase na linha de comandos: `ft42 project --only build,program`.
#: Em inglês e sem acentos, para se escrever sem pensar; o nome do PIPELINE
#: continua a ser o que o relatório mostra.
PHASE_IDS = {
    "entregáveis": "deliverables",
    "ficheiros a mais": "strays",
    "readme": "readme",
    "norma": "norm",
    "build": "build",
    "funções proibidas": "forbidden",
    "protótipos": "prototypes",
    "símbolos": "symbols",
    "funções": "functions",
    "memória": "memory",
    "programa": "program",
    "limpeza": "clean",
}

#: O que cada fase verifica, para o `--list-phases`, em (pt, en): a língua
#: escolhe-se quando se mostra, não quando se importa.
PHASE_HELP = {
    "deliverables": ("os ficheiros obrigatórios estão lá",
                    "required files are there"),
    "strays": ("não se entregam objectos nem ficheiros a mais",
              "no build artefacts or stray files delivered"),
    "readme": ("README.md com a primeira linha que o subject pede",
               "README.md with the first line the subject asks for"),
    "norm": ("norminette em cada ficheiro entregue",
            "norminette on every delivered file"),
    "build": ("o Makefile compila, com as regras pedidas, sem relink",
              "the Makefile builds, with the required rules, without "
              "relinking"),
    "forbidden": ("só as funções externas que o subject permite",
                 "only the external functions the subject allows"),
    "prototypes": ("o header declara os protótipos que o subject pede",
                  "the header declares the prototypes the subject asks for"),
    "symbols": ("os símbolos que o arquivo ou o binário exportam",
               "the symbols the archive or binary exports"),
    "functions": ("cada função contra a referência, caso a caso",
                 "each function against the reference, case by case"),
    "memory": ("fugas e acessos inválidos, com sanitizer ou valgrind",
              "leaks and invalid accesses, with a sanitizer or valgrind"),
    "program": ("o próprio programa, com o verificador do projeto",
               "the program itself, with the project's own verifier"),
    "clean": ("`make clean` e `make fclean` apagam o que devem",
             "`make clean` and `make fclean` remove what they should"),
}


def phase_help(ident: str) -> str:
    from .composeprojeto import PHASE_HELP as DOCKER
    from .pyprojeto import PHASE_HELP as PY

    textos = PHASE_HELP.get(ident) or PY.get(ident) or DOCKER.get(ident)
    return L(*textos) if textos else ""


def phase_id(name: str) -> str:
    return PHASE_IDS.get(name, name)


def audit_script(subject: Subject) -> Path | None:
    """O script de auditoria de um projeto, se houver.

    Só os projetos que se avaliam **dentro** de uma máquina têm um.
    """
    caminho = DEFAULT_PROJECTS / subject.id / "auditoria.sh"
    return caminho if caminho.exists() else None


def evaluate(
    source: Path,
    subject: Subject,
    extra_phases: tuple = (),
    *,
    only: set[str] | None = None,
    skip: set[str] = frozenset(),
    fail_fast: bool = False,
    listener=None,
) -> Report:
    """Corre o pipeline sobre uma cópia isolada do projeto.

    Nunca escreve no original: é o que permite avaliar o projeto de um colega
    e correr dois testes ao mesmo tempo.

    `only` e `skip` escolhem fases pelo id (`PHASE_IDS`). As que bloqueiam
    (entregáveis e build) correm sempre: sem elas não há nada para testar.
    `fail_fast` pára na primeira fase que deixe uma falha. O `listener` recebe
    `("phase", id)` ao começar cada fase, `("phase_end", id, ok, segundos)` ao
    acabar, e o que o relatório emitir pelo meio.
    """
    import time

    report = Report(target=subject.id, listener=listener)

    def avisa(*evento) -> None:
        if listener is not None:
            listener(*evento)


    #  Um projeto de auditoria não se avalia de fora. Em vez de correr um
    #  pipeline que não se aplica e devolver um relatório vazio -- que se leria
    #  como "está tudo bem" -- diz-se o que é preciso fazer.
    if subject.audit_only:
        script = audit_script(subject)
        report.add(Finding(
            severity=Severity.HINT,
            title=L(f"O {subject.name} não se avalia de fora",
                f"{subject.name} is not evaluated from outside"),
            fault=Fault.UNKNOWN,
            why=L("O que se avalia é a configuração de uma máquina virtual, e essa "
                "configuração está dentro da VM, não nesta pasta.",
                "What is evaluated is the setup of a virtual machine, and that "
                "setup is inside the VM, not in this folder."),
            fix=(L(f"Copia o `{script.name}` para a VM e corre lá dentro:\n"
                 f"    sudo bash {script.name}\n"
                 f"O caminho é: {script}",
                f"Copy `{script.name}` to the VM and run it in there:\n"
                f"    sudo bash {script.name}\n"
                f"The path is: {script}"))
                if script else L("Confere a checklist nas notas do subject.",
                    "Go through the checklist in the subject notes."),
            subject_ref=subject.version,
        ))
        falta = [f for f in subject.required_files
                 if not (Path(source) / f).exists()]
        if falta:
            report.add(Finding(
                severity=Severity.BLOCKER,
                title=L("Entregável em falta: " + ", ".join(falta),
                    "Deliverable missing: " + ", ".join(falta)),
                why=L("É o único ficheiro que a moulinette lê desta pasta.",
                    "It is the only file the moulinette reads from this folder."),
                fix=L("O `signature.txt` leva o SHA-1 do disco virtual. Gera-o em "
                    "ÚLTIMO lugar: ligar a VM depois muda o hash, e a assinatura "
                    "deixa de bater. É o erro que mais gente comete.",
                    "`signature.txt` holds the SHA-1 of the virtual disk. Make it "
                    "LAST: starting the VM afterwards changes the hash, and the "
                    "signature stops matching. It is the most common mistake."),
                subject_ref=subject.version,
            ))
        return report

    if subject.linguagem == "docker":
        from . import composeprojeto

        return composeprojeto.avalia(Path(source), subject, report, only=only,
                                     skip=skip, fail_fast=fail_fast,
                                     avisa=avisa)

    if subject.linguagem == "python":
        from . import pyprojeto

        return pyprojeto.avalia(Path(source), subject, report, subject.python,
                                only=only, skip=skip, fail_fast=fail_fast,
                                avisa=avisa)

    with Sandbox(Path(source)) as work:
        harness = (DEFAULT_PROJECTS / subject.id / "harness")
        ctx = Context(subject=subject, source=Path(source), work=work,
                      report=report,
                      harness=harness if harness.is_dir() else None)
        for name, phase, blocking in (*PIPELINE, *extra_phases):
            ident = phase_id(name)
            if not blocking and (ident in skip
                                 or (only is not None and ident not in only)):
                continue
            avisa("phase", ident)
            antes = len(report.student_failures)
            inicio = time.monotonic()
            try:
                ok = phase(ctx)
            except Exception as exc:  # noqa: BLE001
                report.add(Finding(
                    severity=Severity.WARN,
                    title=L(f"A fase «{name}» não correu",
                        f"The «{phase_id(name)}» phase did not run"),
                    fault=Fault.ENVIRONMENT,
                    why=f"{type(exc).__name__}: {exc}",
                    fix=L("Isto é um bug do ft42.",
                        "This is a bug in ft42."),
                ))
                ok = not blocking
            avisa("phase_end", ident, bool(ok), time.monotonic() - inicio)
            if blocking and not ok:
                break
            if fail_fast and len(report.student_failures) > antes:
                break
    return report
