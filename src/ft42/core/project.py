"""Project testers: discovery, contract and pipeline.

A 42 project is not an exercise: it is a folder with a Makefile, several files,
and a subject that says what has to be there. Evaluating it is running a
pipeline, and that is what this module does.

The idea that makes all this possible is **the subject as data**. Each project
has a `subject.toml` that declares the required files, the allowed external
functions, the expected prototypes and the Makefile rules. The report is the
diff between reality and that contract — and that is where the hints of what is
missing come from.

The pipeline is a real evaluation's, with ordered fail-fast: there is no point
testing functions if the project does not compile.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import norma, repositorio, runner, verifica
from .compilado import memoria_por_ver, sem_sanitizer
from .ferramentas import comando
from .idioma import L, plural
from .norma import como_instalar, linha_do_erro, nao_instalado
from .sandbox import Sandbox
from .attribution import Attributor, findings_from_memory_output
from .toml import tomllib
from .verdict import MISSING, NOT_ASKED, Fault, Finding, Report, Severity

DEFAULT_PROJECTS = Path(__file__).resolve().parents[1] / "packs" / "projetos"


class SubjectError(ValueError):
    """An error in a project's contract, not in the student's code."""


# ---------------------------------------------------------------------------
#  The contract
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Prototype:
    """A prototype the subject requires, as it declares it."""

    name: str
    declaration: str
    """The exact line from the subject, e.g. `unsigned int ft_lstsize(t_list *lst);`"""


@dataclass(frozen=True, slots=True)
class Subject:
    """A project's contract, read from a `subject.toml`."""

    id: str
    name: str
    version: str
    """Which version of the subject this contract describes. The subjects change."""
    produces: str = ""
    """What `make` has to produce: `libft.a`, `push_swap`, …

    **Empty** when the project has no Makefile. get_next_line is like that: the
    moulinette compiles the sources with its own `main` and a `-D BUFFER_SIZE`,
    and the build and clean phases do not apply.
    """

    sources: tuple[str, ...] = ()
    """Sources to compile when there is no Makefile."""

    defines: tuple[str, ...] = ()
    """Values to pass with `-D`, one build each. E.g. `BUFFER_SIZE=1`."""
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
    """The subject requires a `README.md` at the root.

    It entered in the recent versions (libft 19.3, ft_printf 12.1, push_swap
    1.2) and is **checked apart** from the required files on purpose: a missing
    README is no reason to stop compiling, and treating it as a deliverable
    stopped the engine from recognizing the project to tell it what is missing.
    """
    """Files that **identify** the project without being required.

    It serves to recognize a project that is missing precisely the deliverable.
    Born2beroot delivers only `signature.txt`: without this, a folder without it
    would give "I recognised no project" instead of "signature.txt is missing",
    which is the useful thing to say.
    """

    audit_only: bool = False
    """The project is not evaluated from outside.

    Born2beroot is like that: there is no code to compile, what is evaluated is
    a virtual machine's setup — and that setup is inside the VM, not in this
    folder. ft42 generates an audit script to run in there.
    """

    norm: bool = True
    linguagem: str = "c"
    """`python` changes the whole pipeline: see `pyprojeto`."""
    python: object = None
    """The Python contract (`pyprojeto.ContratoPy`), when the language is it."""
    notes: str = ""
    notes_en: str = ""
    """The notes in English; French falls back to them."""

    @property
    def notas(self) -> str:
        """The notes in the current language (Portuguese is the original)."""
        return L(self.notes, self.notes_en or self.notes)

    @property
    def bonus_sources(self) -> tuple[str, ...]:
        """The names `sources` have in the bonus part."""
        return tuple(f.removesuffix(".c") + "_bonus.c" for f in self.sources)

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
        #: Each exercise's files are the deliverables — and also what
        #: recognizes the project, even when one is missing.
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
#  Discovery
# ---------------------------------------------------------------------------


#: Files that say how a project is built and nothing about which one it is.
_DE_TODOS = {"Makefile", "pyproject.toml"}


def _so_letras(nome: str) -> str:
    return re.sub(r"[^a-z0-9]", "", nome.lower())


def _nome_do_makefile(text: str) -> str:
    """What the Makefile says it builds, when `NAME` is written out."""
    for valor in re.findall(r"^[ \t]*(?:export[ \t]+)?NAME[ \t]*[:?]*="
                            r"[ \t]*([^#\n]*)", text, re.MULTILINE):
        valor = valor.strip()
        if valor and "$" not in valor:
            return Path(valor).name
    return ""


def _read(path: Path, most: int = 4 * 1024 * 1024) -> str:
    """The text of a delivered file, or empty when it is not a regular one.

    Only the beginning: a file with a hole (`truncate -s 50G`) does not fit in
    memory, and no Makefile or README is this big.
    """
    if not path.is_file():
        return ""
    with open(path, errors="replace") as file:
        return file.read(most)


def _nomes_python(path: Path) -> set[str]:
    """The names a Python project gives itself: `pyproject.toml` and the `.py`
    at the root."""
    nomes = {_so_letras(p.stem) for p in path.glob("*.py")}
    try:
        nome = tomllib.loads(_read(path / "pyproject.toml")) \
            .get("project", {}).get("name", "")
        nomes.add(_so_letras(str(nome)))
    except (OSError, ValueError, AttributeError):
        pass
    return nomes - {""}


def _reconhecidos(path: Path, subjects: dict[str, Subject]) -> list[Subject]:
    """The projects with a clue of their own in this folder, the best ones.

    More than one means a tie: nothing here tells them apart.
    """
    makefile = path / "Makefile"
    text = _read(makefile)
    nome = _nome_do_makefile(text)
    if nome:
        por_nome = [s for s in subjects.values()
                    if s.produces and Path(s.produces).stem == Path(nome).stem]
        if por_nome:
            return por_nome
    nomes = _nomes_python(path)
    notas: list[tuple[tuple, Subject]] = []
    for subject in subjects.values():
        if subject.produces:
            if nome:
                continue  # its Makefile says it builds something else
            chamado = re.search(rf"(?<![\w/.-]){re.escape(subject.produces)}"
                                r"(?![\w.-])", text) is not None
        else:
            chamado = subject.linguagem == "python" and bool(
                nomes & {_so_letras(subject.id), _so_letras(subject.name)})
        ficheiros = {*subject.required_files, *subject.detect_files}
        presentes = sum(1 for f in ficheiros - _DE_TODOS
                        if (path / f).exists())
        if chamado or presentes:
            completo = all((path / f).exists()
                           for f in subject.required_files)
            notas.append(((chamado, presentes, completo), subject))
    melhor = max((nota for nota, _ in notas), default=None)
    return [s for nota, s in notas if nota == melhor]


def detect(path: Path, subjects: dict[str, Subject]) -> Subject | None:
    """Which project is in this folder, or `None` when that is not certain.

    By what the project itself says — the `NAME` of its Makefile, the files
    only that subject asks for — and not by the folder's name: your libft may be
    in `milestone00/Libft` and a classmate's in `Adm/ppoco`. A Makefile alone
    says nothing: every Python project has one, and they were all evaluated as
    push_swap. In doubt, `candidates` says between which.
    """
    achados = _reconhecidos(Path(path), subjects)
    return achados[0] if len(achados) == 1 else None


def candidates(path: Path, subjects: dict[str, Subject]) -> list[Subject]:
    """The projects this folder may be, when `detect` cannot tell."""
    path = Path(path)
    achados = _reconhecidos(path, subjects)
    makefile = path / "Makefile"
    if not makefile.is_file():
        return achados
    def tem(tipo: str) -> bool:
        return any(path.glob(tipo)) or any(path.glob(f"*/{tipo}"))

    if achados:
        #: Fly-in asks for no file by name: nothing in the folder rules it out.
        return achados + [s for s in subjects.values()
                          if tem("*.py") and s.linguagem == "python"
                          and not s.required_files]
    talvez = []
    if not _nome_do_makefile(_read(makefile)) \
            and (tem("*.c") or not tem("*.py")):
        talvez = [s for s in subjects.values() if s.produces]
    if tem("*.py"):
        talvez += [s for s in subjects.values()
                   if s.python is not None and s.python.makefile]
    return talvez


# ---------------------------------------------------------------------------
#  Pipeline
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Context:
    """What the phases share."""

    subject: Subject
    source: Path
    work: Path
    report: Report
    bonus: bool = False
    functions: list[str] = field(default_factory=list)
    """Functions the project actually defines."""
    harness: Path | None = None
    """Folder with this project's function tests."""


def check_deliverables(ctx: Context) -> bool:
    """Phase 1: are the required files there? And the forbidden ones, out?"""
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

    # Look at the ORIGINAL, not the copy: the sandbox discards `.o` and `.a` by
    # design — it is what stops a forgotten artefact from making the test pass —
    # and so the copy would never have them.
    #
    # And it only counts the files git **tracks**. A `.o` ignored by .gitignore
    # is not delivered, and accusing it is a false positive: it happened with
    # ft_printf and push_swap, where the objects were on disk from a compilation
    # and duly ignored.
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


def check_readme(ctx: Context) -> bool | None:
    """Phase: the `README.md` that recent subjects require at the root.

    It does not block. Two checks, and the second is the one no one does: the
    first line has to be in italics and say the project is part of the 42
    curriculum. The subject writes it in full, and the evaluation looks.
    """
    if not ctx.subject.readme:
        return NOT_ASKED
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
              _read(readme).splitlines() if linha.strip()]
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


def check_norm(ctx: Context) -> bool | None:
    """Phase 2: norminette. Failing the Norm is zero on the moulinette."""
    if not ctx.subject.norm:
        return NOT_ASKED
    what = L("a Norma", "the Norm", "la Norme")
    if not runner.tool_available("norminette"):
        ctx.report.leave_out("norm", what, nao_instalado("norminette"),
                             como_instalar("norminette"))
        return None

    sources = delivered_sources(ctx.work, ctx.subject.required_files)
    if not sources:
        ctx.report.leave_out("norm", what, L(
            "não encontrei nenhum .c nem .h", "I found no .c or .h",
            "je n'ai trouvé aucun .c ni .h"))
        return None
    # RELATIVE paths, on purpose: norminette prints the name as it receives it,
    # and with absolute paths two `libft.h` in different folders appeared as the
    # same file — the report said 41 errors in a file that has 1. Caught by
    # running against a libft with an old submission copy inside it.
    relative = [str(s.relative_to(ctx.work)) for s in sources]
    result, bad = norma.corre(relative, ctx.work, 240)
    if not bad and not result.ok:
        ctx.report.leave_out("norm", what, L(
            "a norminette não chegou ao fim", "norminette did not finish",
            "la norminette n'est pas allée au bout"),
            f"norminette {relative[0]}")
        return None

    for name, errors in bad.items():
        #: The line of the first error, which norminette gives and the report
        #: threw away. "Norm: libft.h" when it had "libft.h:63" in hand —
        #: knowing the line is the difference between fixing and searching.
        primeira = linha_do_erro(errors[0]) if errors else None
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L(f"Norma: {name}", f"Norm: {name}"),
            #: The line is not repeated here: the report already prints it after
            #: the title, as `file:line`, which is the form you paste into an editor.
            why=L(f"{len(errors)} erro(s) de norma.",
                f"{len(errors)} norm error(s)."),
            fix=L("Corre `norminette` nesse ficheiro e corrige de cima para baixo.",
                "Run `norminette` on that file and fix it from top to bottom."),
            file=name,
            line=primeira,
            evidence="\n".join(errors[:12]),
            error="\n".join(errors), names=(name,),
        ))
    return not bad


def tracked_files(root: Path) -> list[Path] | None:
    """Files git tracks, relative to the root. `None` outside a repo.

    It is this list the moulinette sees: what is on disk but ignored is not
    delivered.
    """
    nomes = repositorio.lista(root)
    return [Path(repositorio.mostravel(n)) for n in nomes] if nomes else None


def project_copies(root: Path, required: tuple[str, ...]) -> list[Path]:
    """Subfolders that are themselves copies of the project.

    They have a Makefile and the required files. An old submission kept in
    `pronto/entrega_2/` is the typical case.
    """
    # With a contract that requires only the Makefile, any subfolder with a
    # Makefile would count as a copy — and push_swap, which has Makefiles in
    # test subfolders, gave six false positives. So more than one file is
    # required for the match to count.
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
    """The files the project delivers, for the Norm and for the report.

    Excludes the folders starting with a dot. In a real libft we found a
    `.lixo/` with old drafts, and sweeping everything gave 119 files instead of
    the project's 44 — the Norm started talking about code no one delivers.

    It also excludes the **copies of the project** in subfolders. norminette
    prints only the file's base name, so two `libft.h` in different folders
    appeared as the same and the report summed the errors of both: it said 41
    errors in a file that has 1.

    This is not just cosmetic: the moulinette clones the whole repository, so
    extra files are a serious problem. But it is a **different** problem from
    "your code does not pass the Norm", and the report says the two things
    separately.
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
    """Sources in folders the project should not deliver.

    Two different things, and both appear in the report separately: drafts in
    hidden folders, and **copies of the project itself** in subfolders. The
    second is more treacherous: an old submission in `pronto/entrega_2/` has its
    own `libft.h` that also fails the Norm, and the moulinette clones everything.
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


def _check_rules(ctx: Context) -> set[str]:
    """The Makefile's rules, and what is wrong or missing in them."""
    rules, phony, certo = make_targets(ctx.work, corre=True)

    missing = [r for r in ctx.subject.make_rules if r not in rules]
    if missing and not certo:
        ctx.report.leave_out(
            "build", L("as regras ", "the rules ", "les règles ")
            + ", ".join(missing), L(
                "não as vejo escritas, e o `make` não me leu o Makefile",
                "I do not see them written, and `make` did not read me the "
                "Makefile",
                "je ne les vois pas écrites, et `make` ne m'a pas lu le "
                "Makefile"), "make -n " + " ".join(missing))
    elif missing:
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

    falta_phony = [p for p in ctx.subject.phony if p in rules and p not in phony]
    if falta_phony and certo:
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("Alvos sem .PHONY: " + ", ".join(falta_phony),
                "Targets without .PHONY: " + ", ".join(falta_phony)),
            why=L("Se existir um ficheiro com o nome do alvo, a receita não corre.",
                "If a file with the target's name exists, the recipe does not run."),
            fix=".PHONY: " + " ".join(sorted(ctx.subject.phony)),
        ))
    return rules


def check_build(ctx: Context) -> bool | None:
    """Phase 3: it compiles, does not relink, and the rules exist."""
    #: Without them nothing after this can be seen, and it is not a failure.
    falta = verifica.falta(
        ("make", "cc", "nm") if ctx.subject.produces else ("cc", "nm"),
        com_cena=False)
    if falta is not None:
        ctx.report.leave_out(
            "build", L("a compilação do teu projeto", "building your project",
                       "la compilation de ton projet"), falta.title, falta.fix)
        return None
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

    rules = _check_rules(ctx)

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

    #: `clean` and `fclean` are run by their own phase.
    por_correr = [r for r in ctx.subject.make_rules
                  if r in rules and r not in (target, "clean", "fclean")]
    if por_correr:
        ctx.report.leave_out(
            "build", " · ".join(f"`make {r}`" for r in por_correr), L(
                f"a regra existe, mas só corri `make {target}`",
                f"the rule exists, but I only ran `make {target}`",
                f"la règle existe, mais je n'ai lancé que `make {target}`"))
    return True


def check_build_without_make(ctx: Context) -> bool:
    """Compiles the sources by hand, once per `-D` value.

    It is what the moulinette does in a project without a Makefile: it joins
    your sources to a `main` of its own and compiles with the subject's flags
    and defines. get_next_line is tested with several `BUFFER_SIZE` precisely
    because the buffer size is where the bugs hide.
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

    # One object per source. `cc -c a.c b.c -o algo` is invalid: you cannot give
    # `-o` with `-c` and several files at the same time, and the first version
    # of this reported "does not compile" on perfectly correct code.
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
    outros = [f.name for f in sorted(ctx.work.glob("*.c"))
              if f.name not in (*ctx.subject.sources,
                                *ctx.subject.bonus_sources)]
    if outros:
        ctx.report.leave_out("build", ", ".join(outros[:4]), L(
            "não faz parte do que o contrato manda compilar",
            "it is not in what the contract has compiled",
            "ne fait pas partie de ce que le contrat fait compiler"))
    return True


#: What makes `make` execute something while it only reads a Makefile.
_EXECUTA_AO_LER = re.compile(
    r"\$[({]\s*(?:shell|eval|call|guile|file)\b|!=|MAKEFLAGS"
    r"|EXTRA_PREREQS|\.ft42-probe"
    r"|^\s*[-s]?(?:include|load)\b", re.MULTILINE)
_SONDA = ".ft42-probe"


def _alvos_escritos(text: str) -> tuple[set[str], set[str]]:
    """The targets seen in the text, and those of `.PHONY`."""
    alvos: set[str] = set()
    phony: set[str] = set()
    for line in text.replace("\\\n", " ").splitlines():
        regra = re.match(r"([^\s#:=][^#:=]*?)\s*::?(?![:=])([^#]*)", line)
        if regra is None:
            continue
        nomes = regra.group(1).split()
        if ".PHONY" in nomes:
            phony |= set(regra.group(2).split())
        alvos |= set(nomes)
    return alvos, phony


def make_targets(work: Path, *, corre: bool) -> tuple[set[str], set[str], bool]:
    """A Makefile's targets, those of `.PHONY`, and whether that is all of them.

    Reading the text missed the targets of `clean fclean:`, those in a variable
    and those of an included file. So `make` is the one who reads it: with `-p`
    it prints every rule it knows, and the target asked for has an empty recipe.

    Reading a Makefile may execute what is in it: `$(shell ...)`, or the rule
    that makes an included file. With `corre`, this Makefile is run by the
    evaluation anyway. Without it, `make` only reads one that has nothing of
    that, from its input, so that not even a rule for `Makefile` is run.
    """
    text = _read(work / "Makefile")
    alvos, phony = _alvos_escritos(text)
    if not corre and _EXECUTA_AO_LER.search(text):
        return alvos, phony, False
    regra = f"{_SONDA}: ;\n"
    result = runner.run(
        ["make", "-pq", *(("-f", "Makefile") if corre else ()), "-f", "-",
         _SONDA], cwd=work, stdin=regra if corre else f"{text}\n{regra}",
        timeout=60, env={"LC_ALL": "C"}, jaula=work)
    _, marca, files = result.stdout.partition("\n# Files\n")
    if result.status not in (0, 1) or not marca or f"\n{_SONDA}:" not in files:
        return alvos, phony, False
    for bloco in files.split("\n\n"):
        linhas = bloco.strip("\n").splitlines()
        if not linhas or linhas[0] == "# Not a target:":
            continue
        regra_lida = next((re.match(r"([^\s#:=][^:=]*?)::?(?!=)(.*)", linha)
                           for linha in linhas if not linha.startswith("#")),
                          None)
        if regra_lida is None:
            continue
        alvo, precisa = regra_lida.group(1), regra_lida.group(2).split()
        if alvo == ".PHONY":
            phony |= set(precisa)
        #: A name that is only in `.PHONY` also comes out as a target, and has
        #: no rule: no prerequisites and no recipe.
        elif precisa or any(" to execute" in linha for linha in linhas):
            alvos.add(alvo)
    return alvos, phony, True


#: What the compiler may put in place of an allowed function.
TROCAS_DO_COMPILADOR = {
    "printf": {"puts", "putchar"},
    "fprintf": {"fputs", "fputc", "fwrite"},
    "dprintf": set(),
}


def funcoes_a_mais(subject: Subject, extra: list[str], permitted: set[str],
                   objeto: str) -> Finding:
    """`extra` are the forbidden functions that `objeto` calls."""
    return Finding(
        severity=Severity.BLOCKER,
        title=L("Funções não permitidas: " + ", ".join(extra),
            "Functions not allowed: " + ", ".join(extra)),
        why=L("O subject permite apenas: "
              + (", ".join(sorted(permitted)) or "nenhuma"),
              "The subject allows only: "
              + (", ".join(sorted(permitted)) or "none")),
        fix=L(f"Verifica com `nm -u {objeto}`.",
              f"Check with `nm -u {objeto}`."),
        subject_ref=subject.version,
    )


def check_forbidden(ctx: Context) -> bool | None:
    """Phase 4: external functions against the subject's list, via `nm -u`."""
    if ctx.subject.allowed is None:
        return None
    if not ctx.subject.produces:
        ctx.report.leave_out(
            "forbidden", L("as funções proibidas", "the forbidden functions",
                           "les fonctions interdites"),
            L("o subject permite ", "the subject allows ",
              "le sujet autorise ") + ", ".join(ctx.subject.allowed),
            "nm -u *.o")
        return None
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return None

    from .cex import external_symbols

    permitted = {f.strip() for f in ctx.subject.allowed if f.strip()}
    #: The compiler swaps calls for equivalent ones: a `printf("x\n")` comes
    #: out `puts`, an `fprintf(stderr, "Error\n")` comes out `fwrite`. Accusing
    #: that would be accusing correct code.
    for pedida, trocas in TROCAS_DO_COMPILADOR.items():
        if pedida in permitted:
            permitted |= trocas
    used = external_symbols(produced)
    extra = [
        s for s in used
        if s not in permitted
        and not s.startswith(("__", "_GLOBAL"))
        and s not in {"memcpy", "memset"}  # the compiler may generate them
    ]
    if extra:
        ctx.report.add(funcoes_a_mais(
            ctx.subject, extra, permitted, ctx.subject.produces))
        return False
    return True


def check_prototypes(ctx: Context) -> bool | None:
    """Phase 5: the signatures in the header are the ones the subject requires.

    This phase exists because of a real case, and its story switched sides when
    the subject was read seriously: this repository's `libft.h` declares
    `unsigned int ft_lstsize(t_list *lst);`, this contract said `int`, and the
    engine accused a wrong prototype. The subject **19.3 asks for `unsigned
    int`** — the one who was wrong was the contract, not the student.

    The phase is still needed (a swapped return type passes norminette and is
    rejected by the moulinette), and it gained a lesson: a contract written from
    memory accuses innocent people. The facts come from the subject, through
    `tools/ler_subject.py`, with the version recorded in `version`.

    The compiler compares them, not the text: `char const *s` and
    `const char *s` are the same type, written in two ways.
    """
    if not ctx.subject.prototypes or not ctx.subject.header:
        return NOT_ASKED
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

    text = _read(header)
    declared = header_prototypes(text)
    lidos, queixa = compiled_prototypes(
        ctx, (*ctx.subject.prototypes, *ctx.subject.bonus_prototypes))
    if not lidos and not re.search(r'^\s*#\s*include\s*"', text, re.M):
        #: The header does not compile by itself. Its text still says which
        #: functions are not there, if no other file of the project can.
        lidos = {p.name: _FALTA for p in ctx.subject.prototypes
                 if p.name not in declared}

    wanted = list(ctx.subject.prototypes)
    # The bonus ones are checked when they are **declared**, even without a
    # `bonus` rule. If the header declares them, they have to be right — and
    # that was how a swapped return type passed unnoticed.
    wanted += [
        p for p in ctx.subject.bonus_prototypes
        if ctx.bonus or p.name in declared or lidos.get(p.name) == _DIFERE
    ]

    ok = True
    por_ver: list[str] = []
    for proto in wanted:
        lido = lidos.get(proto.name, "")
        if lido == _FALTA and proto.name in declared:
            lido = ""  # the text has it, inside an `#ifdef`
        if not lido:
            por_ver.append(proto.name)
        elif lido == _FALTA:
            ctx.report.add(Finding(
                severity=Severity.BLOCKER,
                title=L(f"Protótipo em falta: {proto.name}",
                    f"Prototype missing: {proto.name}"),
                why=L(f"O subject exige `{proto.declaration}`.",
                      f"The subject requires `{proto.declaration}`."),
                fix=L(f"Acrescenta-o ao {ctx.subject.header}.",
                      f"Add it to {ctx.subject.header}."),
                file=ctx.subject.header, subject_ref=ctx.subject.version,
                error="prototype", names=(proto.name,),
            ))
            ok = False
        elif lido == _DIFERE:
            teu = " ".join(declared.get(proto.name, "").split())
            ctx.report.add(Finding(
                severity=Severity.BLOCKER,
                title=L(f"Protótipo diferente do subject: {proto.name}",
                    f"Prototype differs from the subject: {proto.name}"),
                why=L(f"O subject pede `{proto.declaration}`",
                      f"The subject asks for `{proto.declaration}`",
                      f"Le sujet demande `{proto.declaration}`")
                + (L(f"\ne o teu header tem `{teu};`",
                     f"\nand your header has `{teu};`",
                     f"\net ton header a `{teu};`") if teu else ""),
                fix=L("Para o compilador são tipos diferentes: copia o do "
                      "subject para o header e para o .c.",
                      "To the compiler these are different types: copy the "
                      "subject's into the header and the .c.",
                      "Pour le compilateur ce sont des types différents : "
                      "copie celui du sujet dans le header et le .c."),
                file=ctx.subject.header,
                subject_ref=ctx.subject.version,
            ))
            ok = False
    if por_ver:
        mais = len(por_ver) - 4
        ctx.report.leave_out(
            "prototypes", L("os tipos de ", "the types of ", "les types de ")
            + ", ".join(por_ver[:4])
            + (L(f" e mais {mais}", f" and {mais} more", f" et {mais} autres")
               if mais > 0 else ""),
            L(f"o compilador não leu o {ctx.subject.header} sozinho",
              f"the compiler could not read {ctx.subject.header} by itself",
              f"le compilateur n'a pas lu {ctx.subject.header} tout seul")
            + (f" ({queixa})" if queixa else ""))
        if len(por_ver) == len(wanted):
            return None
    return ok


#: What the compiler says of a prototype, when it is not the subject's.
_FALTA, _DIFERE, _IGUAL = "missing", "differs", "same"


def compiled_prototypes(ctx: Context,
                        protos: tuple[Prototype, ...]) -> tuple[dict, str]:
    """What the compiler says of each prototype of the header, by name, and its
    complaint when it could not say.

    One file with the header and, for each function, two lines: one that only
    compiles if the header declares it, and the subject's prototype, that C lets
    you repeat as long as the type is the same. Each error is told apart by its
    line. Nothing is run.
    """
    linhas = ["#include <stddef.h>", "#include <stdarg.h>",
              "#include <stdlib.h>", "#include <unistd.h>",
              f'#include "{ctx.subject.header}"']
    inicio = len(linhas) + 1
    for proto in protos:
        linhas += [f"extern __typeof__({proto.name}) {proto.name};",
                   proto.declaration.strip().rstrip(";") + ";"]
    pastas = sorted({p.parent for p in delivered_sources(ctx.work)
                     if p.suffix == ".h"} | {ctx.work})
    result = runner.run(
        ["cc", "-x", "c", "-std=gnu17", "-w", "-fsyntax-only",
         "-fmax-errors=0", *(f"-I{p}" for p in pastas), "-"],
        cwd=ctx.work, stdin="\n".join(linhas) + "\n", timeout=60,
        env={"LC_ALL": "C"}, jaula=ctx.work)
    erros = re.findall(r"^([^\n:]+):(\d+):(?:\d+:)? (?:fatal )?error: (.*)",
                       result.stderr, re.MULTILINE)
    alheios = [(f, m) for f, n, m in erros
               if f != "<stdin>" or int(n) < inicio]
    if alheios or (not result.ok and not erros):
        return {}, (f"{Path(alheios[0][0]).name}: {alheios[0][1]}"
                    if alheios else result.stderr.strip()[:120])
    por_linha = {int(n) - inicio: m for _, n, m in erros}
    vistos = {}
    for i, proto in enumerate(protos):
        existe, tipo = por_linha.get(2 * i), por_linha.get(2 * i + 1)
        if existe is not None:
            vistos[proto.name] = _FALTA if "undeclared" in existe else ""
        elif tipo is not None:
            #: Any other error is about the subject's line, such as a `t_list`
            #: the header does not have.
            vistos[proto.name] = (_DIFERE if "conflicting types" in tipo
                                  else "")
        else:
            vistos[proto.name] = _IGUAL
    return vistos, next((m for m in por_linha.values()
                         if "undeclared" not in m), "")


def header_prototypes(text: str) -> dict[str, str]:
    """The prototypes declared in a header, by function name.

    The first version used a regular expression with `DOTALL`, and `.` started
    matching newlines — the result was swallowing the whole header as if it were
    a single prototype. Caught by running against a real libft.

    Now: it strips comments and preprocessor lines, joins the continuations, and
    splits on `;`. Each piece with parentheses is a prototype.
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
        # The name is the identifier immediately before the first parenthesis.
        match = re.search(r"([A-Za-z_]\w*)\s*\(", chunk)
        if match is None:
            continue
        found[match.group(1)] = chunk
    return found


#: The folders ft42 creates inside the copy: the compiled harness and the
#: sanitizer objects. **They are not the student's**, and counting them made
#: their `make clean` look wrong — a false FAIL the tool itself introduced.
_NOSSAS = ".ft42-"


def nossos(path: Path) -> bool:
    """Whether this path is in an ft42 work folder."""
    return any(parte.startswith(_NOSSAS) for parte in path.parts)


def objetos_do_aluno(root: Path) -> list[Path]:
    """The `.o` the project left, not counting ours."""
    return [p for p in root.rglob("*.o") if not nossos(p.relative_to(root))]


def check_clean(ctx: Context) -> bool | None:
    """Phase 6: `clean` and `fclean` do what they say."""
    if not ctx.subject.produces:
        return NOT_ASKED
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


def _nao_compila(ctx: Context, nome: str, log: str) -> Finding:
    vistos = set(re.findall(r"\w+", log))
    return Finding(
        severity=Severity.FAIL,
        title=L(f"{nome}: o teste não compila contra o teu "
                f"{ctx.subject.produces}",
                f"{nome}: the test does not compile against your "
                f"{ctx.subject.produces}"),
        why=L("Normalmente é o protótipo no header a não bater com o "
            "que o subject pede, ou a função não estar no arquivo.",
            "Usually the prototype in the header does not match what the "
            "subject asks for, or the function is not in the archive."),
        fix=L(f"Confirma a assinatura de {nome} no {ctx.subject.header}.",
            f"Check the signature of {nome} in {ctx.subject.header}."),
        evidence=log[-900:],
        #: `ft_printf_ptr` stops because `ft_printf` is not there.
        names=tuple(p.name for p in ctx.subject.prototypes
                        if p.name not in ctx.functions and p.name in vistos),
    )


def check_functions(ctx: Context) -> bool | None:
    """Phase 7: each function compared with its reference.

    Each function runs in **its own process**. An `ft_strdup` that crashes
    cannot take the other 42's tests with it — it is the same principle as
    attribution: a problem in one place must not hide the state of the others.

    The tests live in `packs/projetos/<project>/harness/teste_<name>.c` and are
    compiled against the student's `libft.a`.
    """
    testes = _testes(ctx)
    if not testes and _verificador(ctx.subject) is not None:
        return NOT_ASKED  # the program phase is the one that looks at it
    produced = ctx.work / ctx.subject.produces
    if not testes or not produced.is_file():
        ctx.report.leave_out(
            "functions", L("o que o teu código faz", "what your code does",
                           "ce que fait ton code"),
            L("vi que compila, mas ainda não tenho testes que o corram",
              "I saw that it compiles, but I have no tests that run it yet",
              "j'ai vu qu'il compile, mais je n'ai pas encore de tests qui "
              "l'exécutent"),
            L("experimenta-o com um `main` teu", "try it with a `main` of "
              "yours", "essaie-le avec un `main` à toi"))
        return None
    harness = ctx.harness
    if not ctx.functions:
        #: Without the symbols phase (`--only functions`), a bonus that was not
        #: done looked like a test that does not compile.
        from .cex import defined_symbols

        ctx.functions = defined_symbols(produced)

    #: The bonus ones are optional: if they are not in the project, nothing is
    #: flagged. Only the required ones generate the hint of what is missing.
    opcionais = {p.name for p in ctx.subject.bonus_prototypes}
    #: Function names the subject requires. A test file whose name is not here
    #: groups cases (`teste_ft_printf_ptr.c`) and always runs.
    exigidas = {p.name for p in ctx.subject.prototypes} | opcionais

    build = ctx.work / ".ft42-harness"
    build.mkdir(exist_ok=True)
    # The infrastructure is shared by every project; the `teste_*.c` are each
    # one's own. Before it was duplicated per project.
    for pasta in (DEFAULT_PROJECTS / "comum", harness):
        for extra in ("ft42.h", "main.c"):
            origem = pasta / extra
            if origem.exists():
                (build / extra).write_text(origem.read_text())

    extra_libs = ["-lbsd"] if _has_libbsd() else []
    falhadas: list[str] = []
    contados = 0
    for teste in testes:
        nome = teste.stem.removeprefix("teste_")
        if ctx.functions and nome in exigidas and nome not in ctx.functions:
            if nome not in opcionais:
                #: It counts as a case, and did not pass.
                contados += 1
                falhadas.append(nome)
                ctx.report.add(Finding(
                    severity=Severity.HINT,
                    title=L(f"{nome} não está no teu projeto",
                        f"{nome} is not in your project"),
                    why=L("O subject exige esta função.",
                        "The subject requires this function."),
                    fix=L(f"Cria o {nome}.c e acrescenta-o ao SRCS do Makefile.",
                        f"Create {nome}.c and add it to SRCS in the Makefile."),
                    subject_ref=ctx.subject.version, names=(nome,),
                ))
            continue

        contados += 1
        alvo = build / nome
        copia = build / teste.name
        copia.write_text(teste.read_text())
        compiled = runner.compile_c(
            [copia, build / "main.c"],
            alvo,
            cwd=build,
            include_dirs=[build, ctx.work],
            # The harness tests cases the compiler refuses to warn about, like
            # `%s` with NULL: it is undefined behaviour by the standard, but the
            # moulinette tests it and glibc prints `(null)`. These two flags
            # apply **only to the harness**; the student's code is still
            # compiled with the full `-Wall -Wextra -Werror`.
            extra_flags=["-Wno-format-overflow", "-Wno-format-truncation"],
            libs=[str(produced), *extra_libs],
            jaula=ctx.work,
        )
        if not compiled.ok:
            ctx.report.add(_nao_compila(ctx, nome, compiled.log))
            falhadas.append(nome)
            continue

        result = runner.run([alvo], cwd=build, timeout=30, jaula=ctx.work)
        if result.encheu:
            porque, procura = runner.sobre_o_espaco()
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{nome}: passou o limite de espaço",
                    f"{nome}: went over the space limit",
                    f"{nome} : limite d'espace dépassée"),
                why=porque, fix=procura,
            ))
            falhadas.append(nome)
        elif result.crashed:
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

    ctx.report.total_cases += contados
    ctx.report.passed_cases += contados - len(falhadas)

    nomes = [t.stem.removeprefix("teste_") for t in testes]
    sem_teste = [p.name for p in ctx.subject.prototypes
                 if not any(n.startswith(p.name) for n in nomes)]
    if sem_teste:
        ctx.report.leave_out("functions", ", ".join(sem_teste), L(
            "não tenho testes para estas funções",
            "I have no tests for these functions",
            "je n'ai pas de tests pour ces fonctions"))
    if ctx.bonus and not opcionais:
        ctx.report.leave_out(
            "functions", L("o bónus", "the bonus", "le bonus"), L(
                "compilei-o, mas não o testei", "I built it, but did not test "
                "it", "je l'ai compilé, mais pas testé"))
    return not falhadas


def _testes(ctx: Context) -> list[Path]:
    """This project's function tests, if it has them."""
    if ctx.harness is None or not ctx.subject.produces:
        return []
    return sorted(ctx.harness.glob("teste_*.c"))


def _verificador(subject: Subject) -> Path | None:
    """The project's own verifier, if it has one."""
    modulo = DEFAULT_PROJECTS / subject.id / "verificar.py"
    return modulo if modulo.exists() else None


def check_memory(ctx: Context) -> bool | None:
    """Phase 8: memory safety, with the fault attributed.

    It was the tool's biggest hole: the sanitizer flags existed in
    `runner.SANITIZE`, the module that attributes the fault existed and was
    tested, and **nothing called either of the two**. Memory safety is one of
    this project's four declared requirements, and the pipeline only told the
    student to run the sanitizer themselves.

    The harness is recompiled with `-fsanitize=address,undefined`, run, and the
    output goes through the `Attributor`. **It is here that attribution makes
    sense:** the harness's `main.c` may have its own leak, and blaming the
    student for it is exactly the francinette false FAIL that motivated this
    whole project.

    A harness leak comes out as `Fault.HARNESS` and **does not count against the
    person** (`Report.exit_code == 2`, not 1).
    """
    memoria, a_mao = memoria_por_ver()
    testes = _testes(ctx)
    if not testes:
        ctx.report.leave_out("memory", memoria, "", a_mao)
        return None
    harness = ctx.harness

    #: Without `libasan` the `-fsanitize=address` fails to link, and this phase
    #: silently did nothing. A test that does not run has to say so: otherwise
    #: it reads as "there are no leaks".
    if not runner.sanitizer_works():
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("A verificação de memória não correu",
                "The memory check did not run",
                "La vérification de la mémoire n'a pas tourné"),
            fault=Fault.ENVIRONMENT,
            why=L("O `-fsanitize=address` não produz um binário que corra nesta "
                "máquina: falta a biblioteca de runtime do sanitizer.",
                "`-fsanitize=address` does not produce a binary that runs on this "
                "machine: the sanitizer runtime library is missing."),
            fix=L(f"`{comando(['sanitizer'])}` (ou o pacote equivalente do teu "
                "sistema). Até lá, **este relatório não diz nada sobre fugas** "
                "— o silêncio aqui não é um passe.",
                f"`{comando(['sanitizer'])}` (or your system's equivalent "
                "package). Until then, **this report says nothing about leaks** "
                "— silence here is not a pass."),
        ))
        ctx.report.leave_out("memory", memoria, sem_sanitizer(), a_mao)
        return None

    build = ctx.work / ".ft42-asan"
    build.mkdir(exist_ok=True)
    for pasta in (DEFAULT_PROJECTS / "comum", harness):
        for extra in ("ft42.h", "main.c"):
            origem = pasta / extra
            if origem.exists():
                (build / extra).write_text(origem.read_text())

    #: The student's `.a` was compiled **without** a sanitizer, and ASan can
    #: only instrument what it sees. To catch the leaks in the student's code
    #: their sources must be recompiled with the sanitizer, instead of linking
    #: the already-built archive.
    fontes = [
        f for f in sorted(ctx.work.glob("*.c"))
        if not f.name.startswith(("main", "test"))
    ]
    so_a_raiz = L(
        "só sei ver a memória com os .c todos na raiz",
        "I can only check memory with every .c at the root",
        "je ne sais vérifier la mémoire qu'avec tous les .c à la racine")
    if not fontes:
        ctx.report.leave_out("memory", memoria, so_a_raiz, a_mao)
        return None

    attributor = Attributor(
        student_roots=[ctx.work],
        harness_roots=[build, DEFAULT_PROJECTS],
        student_files=[f.name for f in fontes],
        #: The harness is ours and there is a test that proves it leak-free
        #: against a real libft. It is that premise that makes a leak
        #: attributable: without it, `malloc ← ft_strdup ← teste` is not
        #: distinguishable from "the test did not free", and no one could be blamed.
        trust_harness=True,
    )

    #: The student's sources are compiled **once**. The first version
    #: recompiled them for each of the 43 tests, and the libft evaluation took
    #: 67 seconds instead of 25 — in a tool run before every submission, that is
    #: time paid many times over.
    objetos: list[Path] = []
    for fonte in fontes:
        objeto = build / (fonte.stem + ".asan.o")
        compilado = runner.compile_c(
            [fonte], objeto, cwd=build, include_dirs=[build, ctx.work],
            extra_flags=["-c"], sanitize=True, timeout=120.0, jaula=ctx.work,
        )
        if not compilado.ok:
            #: Not compiling with the sanitizer is not a finding against the
            #: student: the functions phase already compiled without it and reported anything there was.
            ctx.report.leave_out("memory", memoria, L(
                f"{fonte.name} não compila com o sanitizer",
                f"{fonte.name} does not compile with the sanitizer",
                f"{fonte.name} ne compile pas avec le sanitizer"), a_mao)
            return None
        objetos.append(objeto)

    extra_libs = ["-lbsd"] if _has_libbsd() else []
    achados: list[Finding] = []
    corridos = 0
    por_ver: list[str] = []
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
            #: Not compiling with the sanitizer is not a finding against the
            #: student: the functions phase already compiled without it and reported anything there was.
            por_ver.append(nome)
            continue

        #: `detect_leaks=1` is the default on Linux, but it is worth declaring;
        #: `abort_on_error=0` lets the program finish so **all** the leaks are
        #: seen and not just the first.
        result = runner.run(
            [build / f"asan_{nome}"], cwd=build, timeout=60, jaula=ctx.work,
            #: No RLIMIT_AS (ASan reserves TB); the cap is hard_rss_limit_mb.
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

    if por_ver:
        ctx.report.leave_out(
            "memory", memoria if not corridos else
            f"{memoria}: " + ", ".join(por_ver[:6]), so_a_raiz, a_mao)
    if not corridos:
        return None

    #: Dedupe: the same leak appears in every test that calls the function.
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


def check_symbols(ctx: Context) -> bool | None:
    """Which functions the project actually defines. It feeds the functions phase."""
    if not ctx.subject.produces:
        return NOT_ASKED
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return None
    from .cex import defined_symbols

    ctx.functions = defined_symbols(produced)
    esperadas = [p.name for p in ctx.subject.prototypes]
    faltam = [f for f in esperadas if f not in ctx.functions]
    if faltam:
        n, total = len(faltam), len(esperadas)
        nomes, mais = ", ".join(faltam[:10]), n - 10
        if mais > 0:
            nomes += L(f" e mais {mais}. Lista toda: `ft42 project -v`",
                       f" and {mais} more. Full list: `ft42 project -v`",
                       f" et {mais} de plus. Liste entière : `ft42 project -v`")
        header = ctx.subject.header
        ctx.report.add(Finding(
            severity=Severity.BLOCKER,
            title=L(f"{plural(n, 'Falta', 'Faltam', 'pt')} {n} das {total} "
                    "funções",
                    f"{n} of the {total} functions "
                    f"{plural(n, 'is', 'are', 'en')} missing",
                    f"Il manque {n} des {total} fonctions") if total > 1
            else L(f"Falta a função {faltam[0]}",
                   f"The {faltam[0]} function is missing",
                   f"Il manque la fonction {faltam[0]}"),
            why=L(f"No {ctx.subject.produces} não há: ",
                  f"Not in {ctx.subject.produces}: ",
                  f"Absent de {ctx.subject.produces} : ") + nomes,
            fix=L("Cria o que falta e junta-o ao SRCS do Makefile",
                  "Create what is missing and add it to SRCS in the Makefile",
                  "Crée ce qui manque et ajoute-le à SRCS dans le Makefile")
            + (L(f", com o protótipo no {header}.",
                 f", with the prototype in {header}.",
                 f", avec le prototype dans {header}.") if header else "."),
            subject_ref=ctx.subject.version,
            error=MISSING, names=tuple(faltam),
        ))
    return True


def check_program(ctx: Context) -> bool | None:
    """Phase 8: the project's own verifier, when it exists.

    Some projects produce a **program**, not a library, and their correctness is
    not checked function by function: push_swap is evaluated by applying the
    operations it prints to the initial stack and seeing if it ends up sorted.

    That logic is specific to each project and does not belong in the core. So,
    if `packs/projetos/<id>/verificar.py` exists with a `verificar(binario,
    report)` function, it is called here. A project that produces nothing gives
    it its folder. It returns whether what it saw is right, or `None` if it did
    not see what matters.
    """
    modulo = _verificador(ctx.subject)
    if modulo is None:
        return NOT_ASKED  # what is missing is said by the functions phase
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return None

    import importlib.util

    spec = importlib.util.spec_from_file_location(
        f"ft42_verificar_{ctx.subject.id}", modulo
    )
    if spec is None or spec.loader is None:
        return True
    import sys

    carregado = importlib.util.module_from_spec(spec)
    #: Registered before running: a `@dataclass` in the verifier looks for its
    #: module in `sys.modules`.
    sys.modules[spec.name] = carregado
    spec.loader.exec_module(carregado)
    antes = ctx.report.total_cases
    ok = carregado.verificar(produced, ctx.report)
    #: Without a single case, it saw nothing of what the program does.
    return ok if ctx.report.total_cases > antes or not ok else None


#: The pipeline, in order. A phase that returns False stops the rest: there is
#: no point testing functions if the project does not compile.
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


#: The phases that look at what the project does, and not only at its form.
PROOF = frozenset({"functions", "program"})


#: Each phase's name on the command line: `ft42 project --only build,program`.
#: In English and without accents, to type without thinking; the PIPELINE name
#: is still what the report shows.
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

#: What each phase checks, for `--list-phases`, in (pt, en): the language is
#: chosen when shown, not when imported.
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
    """A project's audit script, if there is one.

    Only the projects evaluated **inside** a machine have one.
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
    """Runs the pipeline over an isolated copy of the project.

    It never writes to the original: it is what lets you evaluate a classmate's
    project and run two tests at the same time.

    `only` and `skip` choose phases by id (`PHASE_IDS`). The blocking ones
    (deliverables and build) always run: without them there is nothing to test.
    `fail_fast` stops at the first phase that leaves a failure. The `listener`
    receives `("phase", id)` at the start of each phase, `("phase_end", id, ok,
    seconds)` at the end, and whatever the report emits in between. `ok` is
    `None` or `NOT_ASKED` in a phase that checked nothing.
    """
    report = Report(target=subject.id, listener=listener)

    def avisa(*evento) -> None:
        if listener is not None:
            listener(*evento)


    #  An audit project is not evaluated from outside. Instead of running a
    #  pipeline that does not apply and returning an empty report -- which would
    #  read as "all is well" -- what needs doing is said.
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
        report.inconclusive = True
        report.leave_out(
            "audit", L("a máquina virtual, que é o projeto todo",
                       "the virtual machine, which is the whole project",
                       "la machine virtuelle, qui est tout le projet"), "",
            f"sudo bash {script.name}" if script else "")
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

    caixa = Sandbox(Path(source))
    with caixa as work:
        caixa.explica(report)
        harness = (DEFAULT_PROJECTS / subject.id / "harness")
        ctx = Context(subject=subject, source=Path(source), work=work,
                      report=report,
                      harness=harness if harness.is_dir() else None)
        run_phases((*PIPELINE, *extra_phases), PHASE_IDS, ctx, report,
                   proof=PROOF, only=only, skip=skip, fail_fast=fail_fast,
                   avisa=avisa)
    return report


def run_phases(pipeline, ids: dict[str, str], ctx, report: Report, *,
               proof: frozenset[str], only=None, skip=frozenset(),
               fail_fast: bool = False, avisa=None) -> None:
    """Runs a pipeline's phases, and records what stayed unchecked.

    A phase returns whether what it saw is right, `None` if it could not see it
    and `NOT_ASKED` if the contract asks nothing of it. What it could not see
    goes into `report.unchecked`, with the phase's own words or, when it gives
    none, with its line of `--list-phases`: nothing is left out in silence.

    `proof` has the phases that look at what the project does. If none of them
    saw anything, the evaluation is inconclusive, however clean the rest is.
    """
    import time

    vistas: dict[str, object] = {}
    fora: list[str] = []
    paradas: list[str] = []
    parou = ""
    escolhidas: set[str] = set()
    for name, phase, blocking in pipeline:
        ident = ids.get(name, name)
        if not blocking and (ident in skip
                             or (only is not None and ident not in only)):
            fora.append(ident)
            continue
        if parou:
            paradas.append(ident)
            continue
        if not blocking or (only is not None and ident in only):
            escolhidas.add(ident)
        if avisa is not None:
            avisa("phase", ident)
        antes = len(report.student_failures)
        ditas = len(report.unchecked)
        inicio = time.monotonic()
        try:
            ok = phase(ctx)
        except runner.SemResultado as exc:
            report.leave_out(ident, phase_help(ident) or name, str(exc))
            ok = None
        except Exception as exc:  # noqa: BLE001
            report.add(Finding(
                severity=Severity.WARN,
                title=L(f"A fase «{name}» não correu",
                    f"The «{ident}» phase did not run"),
                fault=Fault.ENVIRONMENT,
                why=f"{type(exc).__name__}: {exc}",
                fix=L("Isto é um bug do ft42.",
                    "This is a bug in ft42."),
            ))
            ok = None
        falhou = len(report.student_failures) > antes
        if falhou and not blocking:
            ok = False
        elif ok is None and not falhou and len(report.unchecked) == ditas:
            report.leave_out(ident, phase_help(ident) or name)
        vistas[ident] = ok
        if avisa is not None:
            avisa("phase_end", ident, False if falhou else ok,
                  time.monotonic() - inicio)
        if (blocking and not ok) or (fail_fast and falhou):
            parou = ident

    if paradas:
        report.leave_out("", ", ".join(paradas), L(
            f"parei em «{parou}»", f"I stopped at «{parou}»",
            f"je me suis arrêté à «{parou}»"))
    if fora:
        report.leave_out("", ", ".join(fora), L(
            "fases que não pediste", "phases you did not ask for",
            "phases que tu n'as pas demandées"))

    respostas = [vistas.get(i) for i in proof
                 if i not in fora and vistas.get(i) is not NOT_ASKED]
    if not respostas:
        #: What it does was left out on purpose: the rest has to have run.
        respostas = [vistas[i] for i in escolhidas
                     if vistas[i] is not NOT_ASKED]
    report.inconclusive = (all(r is None for r in respostas)
                           or bool(report.not_student_fault))
