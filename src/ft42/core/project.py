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

from . import runner
from .idioma import L
from .sandbox import Sandbox
from .attribution import Attributor, findings_from_memory_output
from .toml import tomllib
from .verdict import Fault, Finding, Report, Severity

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

    @property
    def normalized(self) -> str:
        """Without extra spaces, to compare with what is in the header."""
        return normalize_prototype(self.declaration)


def normalize_prototype(text: str) -> str:
    """Reduces a prototype to its comparable form.

    Removes redundant spaces and the trailing `;`, joins the `*` to the type,
    and drops the parameter names — which are not part of the signature. So
    `char *ft_strdup(const char *s)` and `char   *ft_strdup(const char *str)`
    compare as equal, but `unsigned int ft_lstsize(t_list *)` and
    `int ft_lstsize(t_list *)` do not.
    """
    text = text.strip().rstrip(";").strip()
    text = re.sub(r"\s+", " ", text)
    head, _, rest = text.partition("(")
    args, _, _ = rest.rpartition(")")

    # The function's name: the last word of the head, without asterisks.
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
        # Drops the parameter's name: the last word, if it is a simple
        # identifier and not part of the type.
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


def detect(path: Path, subjects: dict[str, Subject]) -> Subject | None:
    """Which project is in this folder.

    By the presence of the required files, not by the folder's name: your libft
    may be in `milestone00/Libft` and a classmate's in `Adm/ppoco`. It picks
    the contract with the most matches, so a project that includes another
    (ft_printf has a `libft/`) is not confused.
    """
    path = Path(path)
    best: Subject | None = None
    best_score = 0.0
    for subject in subjects.values():
        if not subject.required_files:
            continue
        present = sum(1 for f in subject.required_files if (path / f).exists())
        if present != len(subject.required_files):
            # The deliverable itself may be missing. In that case the project
            # is recognized by another sign, so what is missing can be said.
            pistas = sum(1 for f in subject.detect_files if (path / f).exists())
            if not pistas:
                continue
            present = pistas
        else:
            #: Two projects with the same deliverables (call me maybe and RAG
            #: are both `src/` + `pyproject.toml`): the tie goes to whoever has
            #: more of its own clues.
            proprias = [f for f in subject.detect_files
                        if f not in subject.required_files]
            achadas = sum(1 for f in proprias if (path / f).exists())
            present += 0.1 * achadas
            #: And Codexion and push_swap only require a Makefile: whoever has
            #: its own clues and none is present loses the tie.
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


def check_readme(ctx: Context) -> bool:
    """Phase: the `README.md` that recent subjects require at the root.

    It does not block. Two checks, and the second is the one no one does: the
    first line has to be in italics and say the project is part of the 42
    curriculum. The subject writes it in full, and the evaluation looks.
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
    """Phase 2: norminette. Failing the Norm is zero on the moulinette."""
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
    # RELATIVE paths, on purpose: norminette prints the name as it receives it,
    # and with absolute paths two `libft.h` in different folders appeared as the
    # same file — the report said 41 errors in a file that has 1. Caught by
    # running against a libft with an old submission copy inside it.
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
        #: The line of the first error, which norminette gives and the report
        #: threw away. "Norm: libft.h" when it had "libft.h:63" in hand —
        #: knowing the line is the difference between fixing and searching.
        primeira = _linha_do_erro(errors[0]) if errors else None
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
        ))
    return not bad


def _linha_do_erro(erro: str) -> int | None:
    """The line number norminette puts in an error message.

    The form is `Error: NOME  (line:  63, col:  25): descrição`.
    """
    achado = re.search(r"line:\s*(\d+)", erro)
    return int(achado.group(1)) if achado else None


def tracked_files(root: Path) -> list[Path] | None:
    """Files git tracks, relative to the root. `None` outside a repo.

    It is this list the moulinette sees: what is on disk but ignored is not
    delivered.
    """
    result = runner.run(["git", "-C", str(root), "ls-files", "-z"], timeout=60)
    if not result.ok or not result.stdout:
        return None
    return [Path(name) for name in result.stdout.split("\0") if name]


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


def check_build(ctx: Context) -> bool:
    """Phase 3: it compiles, does not relink, and the rules exist."""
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
    return True


def _expanded_targets(text: str) -> set[str]:
    """Targets written as `$(NAME):`, resolving the variable."""
    variables = dict(
        re.findall(r"^\s*([A-Za-z_]\w*)\s*[:?+]?=\s*(.*)$", text, re.MULTILINE)
    )
    found: set[str] = set()
    for name in re.findall(r"^\$\((\w+)\)\s*:", text, re.MULTILINE):
        value = variables.get(name, "").strip()
        if value:
            found.add(value)
    return found


#: What the compiler may put in place of an allowed function.
TROCAS_DO_COMPILADOR = {
    "printf": {"puts", "putchar"},
    "fprintf": {"fputs", "fputc", "fwrite"},
    "dprintf": set(),
}


def check_forbidden(ctx: Context) -> bool:
    """Phase 4: external functions against the subject's list, via `nm -u`."""
    if ctx.subject.allowed is None or not ctx.subject.produces:
        return True
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return True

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
    # The bonus ones are checked when they are **declared**, even without a
    # `bonus` rule. If the header declares them, they have to be right — and
    # that was how a swapped return type passed unnoticed.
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


def check_clean(ctx: Context) -> bool:
    """Phase 6: `clean` and `fclean` do what they say."""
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
    """Phase 7: each function compared with its reference.

    Each function runs in **its own process**. An `ft_strdup` that crashes
    cannot take the other 42's tests with it — it is the same principle as
    attribution: a problem in one place must not hide the state of the others.

    The tests live in `packs/projetos/<project>/harness/teste_<name>.c` and are
    compiled against the student's `libft.a`.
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
    harness = ctx.harness
    if harness is None or not harness.is_dir() or not ctx.subject.produces:
        return True
    produced = ctx.work / ctx.subject.produces
    if not produced.exists():
        return True
    testes = sorted(harness.glob("teste_*.c"))
    if not testes:
        return True

    #: Without `libasan` the `-fsanitize=address` fails to link, and this phase
    #: silently did nothing. A test that does not run has to say so: otherwise
    #: it reads as "there are no leaks".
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

    #: The student's `.a` was compiled **without** a sanitizer, and ASan can
    #: only instrument what it sees. To catch the leaks in the student's code
    #: their sources must be recompiled with the sanitizer, instead of linking
    #: the already-built archive.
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
            #: Not compiling with the sanitizer is not a finding against the
            #: student: the functions phase already compiled without it and reported anything there was.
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

    if not corridos:
        return True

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


def check_symbols(ctx: Context) -> bool:
    """Which functions the project actually defines. It feeds the functions phase."""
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
    """Phase 8: the project's own verifier, when it exists.

    Some projects produce a **program**, not a library, and their correctness is
    not checked function by function: push_swap is evaluated by applying the
    operations it prints to the initial stack and seeing if it ends up sorted.

    That logic is specific to each project and does not belong in the core. So,
    if `packs/projetos/<id>/verificar.py` exists with a `verificar(binario,
    report)` function, it is called here.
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
    #: Registered before running: a `@dataclass` in the verifier looks for its
    #: module in `sys.modules`.
    sys.modules[spec.name] = carregado
    spec.loader.exec_module(carregado)
    verificar = getattr(carregado, "verificar", None)
    if verificar is None:
        return True
    return bool(verificar(produced, ctx.report))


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
    seconds)` at the end, and whatever the report emits in between.
    """
    import time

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
