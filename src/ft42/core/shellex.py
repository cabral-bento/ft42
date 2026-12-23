"""Shell exercises, evaluated by oracle.

The student's answer and the reference solution run in **two identical,
freshly-created folders**, and what came out of each side is compared. No
expected result is written by hand.

That matters for three reasons:

1. With 50 exercises, hand-written outputs go stale and become silently wrong.
   examshell's testers had exactly that problem: the `ft_strlen` one passed
   arguments copied from `search_and_replace`.
2. Many shell exercises do not have a single right answer. `ls | wc -l` and
   `ls -1 | wc -l` solve the same problem. Comparing with the oracle accepts any
   answer that produces the correct effect.
3. Some exercises have their effect on the filesystem, not on the screen.
   Comparing the two resulting trees handles them with no special code.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import jail, runner
from .idioma import L
from .verdict import Fault, Finding, Report, Severity, comparacao

#: What is compared between the student's side and the reference's side.
#: `modes` are each file's permissions (`-rwxr-xr-x`). They are not part of
#: `tree` on purpose: script exercises accept `bash x.sh` without a `chmod`,
#: and would start requiring it. It is asked where the statement is about that.
COMPARABLE = ("stdout", "stderr", "status", "tree", "modes", "settings")
"""`settings` goes with `tree`: in a file of `[section]` blocks, the order of the
sections and of the keys says nothing."""

#: Runs what passed once more, without the exercise's files, to notice a result
#: that did not come from them. One right answer refused by this turns it off.
COUNTERPROOF = True

#: What a snapshot looks at. An answer can leave anything in the folder; past
#: this it is already far from any reference.
MAX_ENTRIES = 20_000
MAX_BYTES = 64 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class Case:
    """A test scenario for an exercise."""

    setup: str = ""
    """Shell that prepares the folder before the answer runs. The same on both sides."""
    args: tuple[str, ...] = ()
    stdin: str = ""
    compare: tuple[str, ...] = ("stdout", "status")
    name: str = ""
    timeout: float = 10.0

    def __post_init__(self) -> None:
        unknown = [c for c in self.compare if c not in COMPARABLE]
        if unknown:
            raise ValueError(L(f"não sei comparar {unknown}; use {COMPARABLE}",
                f"I do not know how to compare {unknown}; use {COMPARABLE}"))
        if "settings" in self.compare and "tree" not in self.compare:
            raise ValueError(L("`settings` só vale junto com `tree`",
                               "`settings` only works together with `tree`",
                               "`settings` ne marche qu'avec `tree`"))


@dataclass(frozen=True, slots=True)
class ShellExercise:
    """A shell exercise: statement, reference solution and scenarios."""

    id: str
    title: str
    level: int
    statement: str
    solution: str
    """The reference answer. It is the oracle, never shown before 3 failures."""
    explanation: str = ""
    cases: tuple[Case, ...] = ()
    teaches: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()
    reveal_after: int = 3

    def __post_init__(self) -> None:
        if not self.cases:
            raise ValueError(L(f"{self.id}: um exercício precisa de pelo menos um caso",
                f"{self.id}: an exercise needs at least one case"))
        if not self.solution.strip():
            raise ValueError(L(f"{self.id}: falta a solução de referência",
                f"{self.id}: the reference solution is missing"))


# ---------------------------------------------------------------------------
#  Execution
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _Side:
    """One side of the comparison, already run."""

    result: runner.Result
    tree: dict[str, str]
    modes: dict[str, int] = field(default_factory=dict)
    start_tree: dict[str, str] = field(default_factory=dict)
    """The folder after the setup, before the answer."""
    start_modes: dict[str, int] = field(default_factory=dict)

    @property
    def effect(self) -> tuple[dict[str, str], list[str]]:
        """What the answer did to the folder: what it wrote and what it deleted."""
        return ({p: v for p, v in self.tree.items()
                 if self.start_tree.get(p) != v},
                sorted(set(self.start_tree) - set(self.tree)))


def entries(root: Path) -> Iterator[tuple[str, os.DirEntry]]:
    """Every file and folder under `root`: the name to show, and the entry.

    Nothing is opened and nothing recurses: an answer can leave a FIFO, where
    opening waits forever, or a thousand folders inside each other.
    """
    pending, left = [(str(root), "")], MAX_ENTRIES
    while pending:
        folder, shown = pending.pop()
        try:
            with os.scandir(folder) as found:
                children = sorted((e for e, _ in zip(found, range(left))),
                                  key=lambda e: e.name)
        except OSError:
            continue
        left -= len(children)
        for entry in children:
            #: A name that is not UTF-8 cannot be printed as it comes.
            name = shown + os.fsencode(entry.name).decode("utf-8", "replace")
            yield name, entry
            if entry.is_dir(follow_symlinks=False):
                pending.append((entry.path, name + "/"))


def read_regular(path: str, most: int) -> bytes | str:
    """The bytes of a regular file, or what it is when it is not one.

    Only a regular file with up to `most` bytes is opened. A link is followed,
    as always: one to `/dev/zero` would never end.
    """
    try:
        found = os.stat(path)
        if stat.S_ISDIR(found.st_mode):
            return L("<pasta>", "<folder>", "<dossier>")
        if stat.S_ISFIFO(found.st_mode):
            return "<FIFO>"
        if stat.S_ISSOCK(found.st_mode):
            return "<socket>"
        if not stat.S_ISREG(found.st_mode):
            return L("<dispositivo>", "<device>", "<périphérique>")
        if found.st_size > most:
            return L(f"<binário {found.st_size} bytes>",
                     f"<binary {found.st_size} bytes>",
                     f"<binaire {found.st_size} octets>")
        with open(os.open(path, os.O_RDONLY | os.O_NONBLOCK), "rb") as file:
            return file.read(most + 1) or b""
    except OSError:
        return L("<ilegível>", "<unreadable>", "<illisible>")


def wipe(root: Path) -> None:
    """Deletes a folder where an answer ran, whatever it left there.

    `rmtree` gives up on folders without permissions, and on very deep ones:
    the next run found the leftovers. Those are brought up to the top first.
    """
    if os.path.islink(root):    # put there by the answer: it leads elsewhere
        os.unlink(root)
        return
    try:
        shutil.rmtree(root, ignore_errors=True)
    except RecursionError:
        pass
    if not os.path.lexists(root):
        return
    try:
        base = _open_folder(str(root))
    except OSError:
        return
    tops = ["."]
    while tops:
        _unlock(tops.pop(), base, base, 0, tops)
    os.close(base)
    shutil.rmtree(root, ignore_errors=True)


def _open_folder(name: str, parent: int | None = None) -> int:
    """Opens a folder after giving its owner all the permissions.

    Never through a link: without `bwrap` a process of the answer may still be
    alive, and swap a folder for a link to one that is not ours to change.
    """
    only_this = os.O_DIRECTORY | os.O_NOFOLLOW
    if hasattr(os, "O_PATH"):
        seen = os.open(name, os.O_PATH | only_this, dir_fd=parent)
        try:
            os.chmod(f"/proc/self/fd/{seen}", 0o700)
        finally:
            os.close(seen)
    else:       # macOS
        os.chmod(name, 0o700, dir_fd=parent, follow_symlinks=False)
    return os.open(name, os.O_RDONLY | only_this, dir_fd=parent)


def _unlock(name: str, parent: int, base: int, depth: int,
            tops: list[str]) -> None:
    """Unlocks a folder and those inside; the ones too deep move up to `base`."""
    try:
        folder = _open_folder(name, parent)
    except OSError:
        return
    try:
        with os.scandir(folder) as found:
            inside = [e.name for e in found if e.is_dir(follow_symlinks=False)]
        for child in inside:
            if depth < 8:
                _unlock(child, folder, base, depth + 1, tops)
                continue
            top = f".ft42-{os.urandom(8).hex()}"
            try:
                os.close(_open_folder(child, folder))
                os.rename(child, top, src_dir_fd=folder, dst_dir_fd=base)
            except OSError:
                continue
            tops.append(top)
    except OSError:
        pass
    finally:
        os.close(folder)


def _snapshot(root: Path) -> tuple[dict[str, str], dict[str, int]]:
    """The folder as path -> content, and as path -> permissions.

    Folders have the value `"<pasta>"`, so creating an empty folder counts.
    Binaries appear by size, so as not to fill the diff.
    """
    tree: dict[str, str] = {}
    modes: dict[str, int] = {}
    left = MAX_BYTES
    for name, entry in entries(root):
        try:
            modes[name] = entry.stat(follow_symlinks=False).st_mode
        except OSError:
            pass
        content = read_regular(entry.path, left)
        if isinstance(content, bytes):
            left = max(left - len(content), 0)
            try:
                content = content.decode("utf-8")
            except UnicodeDecodeError:
                content = L(f"<binário {len(content)} bytes>",
                            f"<binary {len(content)} bytes>",
                            f"<binaire {len(content)} octets>")
        tree[name] = content
    return tree, modes


#: The same for everybody, or the verdict on the permissions would depend on
#: whose machine it is. Set in the child: in this process it is shared.
UMASK = 0o022
_WITH_UMASK = ("/bin/sh", "-c", f'umask {UMASK:03o}; exec "$@"', "sh")


def _run_side(answer: str, case: Case, workdir: Path) -> _Side:
    """Prepares the folder, runs the answer, and snapshots the result."""
    workdir.chmod(0o777 & ~UMASK)
    if case.setup.strip():
        prep = runner.run(
            [*_WITH_UMASK, "bash", "-c", case.setup],
            cwd=workdir,
            timeout=case.timeout,
        )
        if not prep.ok:
            raise RuntimeError(
                L(f"o setup do caso falhou (status {prep.status}): {prep.stderr.strip()}",
                    f"the case setup failed (status {prep.status}): {prep.stderr.strip()}")
            )

    start_tree, start_modes = _snapshot(workdir)

    # The script lives outside the working folder, or it would show in the compared tree.
    script = workdir.parent / "resposta.sh"
    script.write_text(answer if answer.endswith("\n") else answer + "\n")

    command, env = jail.build_command(script, workdir, case.args)
    result = runner.run(
        [*_WITH_UMASK, *command],
        cwd=workdir,
        stdin=case.stdin or None,
        timeout=case.timeout,
        env=env, limpo=True,
    )
    tree, modes = _snapshot(workdir)
    return _Side(result, tree, modes, start_tree, start_modes)


def _conselho_do_codigo(codigo: int, stderr: str) -> str:
    """What the exit code means, and the first line of stderr.

    The report only said «check the command name», and the stderr — which says
    exactly what went wrong — was hidden in the evidence, which the screen does
    not show.
    """
    if codigo == 127:
        texto = L("127 quer dizer «comando não encontrado»: o nome está mal "
                  "escrito, ou o programa não existe aqui.",
                  "127 means \"command not found\": the name is misspelt, or "
                  "the program does not exist here.",
                  "127 veut dire « commande introuvable » : le nom est mal "
                  "écrit, ou le programme n'existe pas ici.")
    elif codigo == 126:
        texto = L("126 quer dizer que o ficheiro existe mas não se pode "
                  "executar: falta o `chmod +x`?",
                  "126 means the file exists but cannot be executed: is "
                  "`chmod +x` missing?",
                  "126 veut dire que le fichier existe mais ne peut pas être "
                  "exécuté : il manque `chmod +x` ?")
    else:
        texto = L("Confirma o nome do comando e as opções que lhe deste.",
                  "Check the command name and the options you gave it.",
                  "Vérifie le nom de la commande et ses options.")
    primeira = next((l.strip() for l in stderr.splitlines() if l.strip()), "")
    if primeira:
        #: The temporary script's path is of no interest to anyone.
        primeira = re.sub(r"^\S*resposta\.sh: (line|linha) \d+: ", "",
                          primeira)
        texto += " " + L("O erro foi: ", "The error was: ",
                         "L'erreur était : ") + f"`{primeira[:120]}`"
    return texto


def _is_script(path: str, content: str) -> bool:
    return path.endswith(".sh") or content.startswith("#!")


def _has_commands(script: str) -> bool:
    return any(line.strip() and not line.lstrip().startswith("#")
               for line in script.splitlines())


def _settings(text: str) -> dict[str, dict[str, list[str]]] | None:
    """What a file of `[section]` blocks says, without the order of its lines.

    `None` when it is not one. The lines of one same key keep their order:
    there it can matter (the `ExecStart=` of a systemd unit).
    """
    sections: dict[str, dict[str, list[str]]] = {}
    keys: dict[str, list[str]] | None = None
    for line in filter(None, map(str.strip, text.splitlines())):
        if re.fullmatch(r"\[[^\[\]]+\]", line):
            keys = sections.setdefault(line, {})
        elif keys is not None:
            keys.setdefault(line.partition("=")[0].strip(), []).append(line)
        elif line[0] not in "#;":
            return None
    return sections or None


def _same_content(expected: str, got: str, settings: bool) -> bool:
    if expected == got or not settings:
        return expected == got
    says = _settings(expected)
    return says is not None and says == _settings(got)


def _scripts_only_seen(reference: _Side, student: _Side) -> list[str]:
    """The scripts the answer wrote, whose text is not the reference's.

    Of those only the existence is compared: `echo $#` and `echo "$#"` do the
    same. What they do is seen in the output, when the answer runs them. A
    text that was already there was copied or moved, not written: it counts.
    """
    given = set(reference.start_tree.values())
    return [path for path, text in sorted(reference.tree.items())
            if path not in reference.start_tree and _is_script(path, text)
            and text not in given
            and student.tree.get(path) != text]


def _tree_diff(reference: _Side, student: _Side,
               settings: bool = False) -> list[str]:
    """Differences between the two folders, in human language."""
    expected, got = reference.tree, student.tree
    problems: list[str] = []
    for path in sorted(set(expected) - set(got)):
        problems.append(L(f"falta: {path}",
            f"missing: {path}", f"il manque : {path}"))
    for path in sorted(set(got) - set(expected)):
        problems.append(L(f"a mais: {path}", f"extra: {path}",
                          f"en trop : {path}"))
    scripts = set(_scripts_only_seen(reference, student))
    for path in sorted(set(expected) & set(got)):
        want, has = expected[path], got[path]
        if path in scripts and not re.fullmatch(r"<[^\n]*>", has):
            if _has_commands(want) and not _has_commands(has):
                problems.append(L(f"{path} não tem nenhum comando",
                                  f"{path} has no command in it",
                                  f"{path} ne contient aucune commande"))
        elif not _same_content(want, has, settings):
            onde = L(f"conteúdo diferente em {path}: ",
                     f"different content in {path}: ",
                     f"contenu différent dans {path} : ")
            problems.append(onde + (
                L(f"esperado {want!r}, obtido {has!r}",
                  f"expected {want!r}, got {has!r}",
                  f"attendu {want!r}, obtenu {has!r}")
                if len(want) + len(has) < 400
                else first_difference(want, has)))
    return problems


def _wrong_modes(reference: _Side, student: _Side) -> list[str]:
    """The permissions that are not what they should be, in human language.

    «Give it execute permission» accepts `chmod +x`, `u+x` and `755`: there, or
    where the reference left things alone, only the owner's count. Where it set
    the others too (`2770`), all of them do.
    """
    problems: list[str] = []
    for path, want in sorted(reference.modes.items()):
        inherited = 0
        has = student.modes.get(path)
        start = reference.start_modes.get(path)
        if start is None:
            start = (0o777 if stat.S_ISDIR(want) else 0o666) & ~UMASK
            #: Born inside a setgid folder, it is setgid without anyone asking:
            #: whoever creates it first and opens the parent later is as right.
            if stat.S_ISDIR(want):
                inherited = (want & stat.S_ISGID
                             & reference.modes.get(path.rpartition("/")[0], 0))
                start |= inherited
        changed = (want ^ start) & 0o7777
        only_execute = not (changed & ~0o111 or start & changed)
        all_count = changed & 0o7077 and not only_execute
        counts = (~0 if all_count else ~0o077) & ~inherited
        if has is None or (want ^ has) & counts:
            has_text = (L("(não existe)", "(does not exist)", "(inexistant)")
                        if has is None else _mode(has))
            problems.append(L(
                f"{path}: esperado {_mode(want)}, obtido {has_text}",
                f"{path}: expected {_mode(want)}, got {has_text}",
                f"{path} : attendu {_mode(want)}, obtenu {has_text}"))
    return problems


def _mode(mode: int) -> str:
    """Both ways of writing it: `drwxrws--- (2770)`."""
    return f"{stat.filemode(mode)} ({mode & 0o7777:o})"


def first_difference(expected: str, got: str) -> str:
    """Where the two texts diverge, with the invisibles made visible.

    With long strings, "expected X, got Y" does not say where the difference is —
    and the difference is usually an extra space or newline.
    """
    limit = min(len(expected), len(got))
    index = 0
    while index < limit and expected[index] == got[index]:
        index += 1

    def visible(text: str, position: int) -> str:
        if position >= len(text):
            return L("fim do texto",
                "end of text")
        char = text[position]
        return {
            " ": L("um espaço",
                "a space"), "\t": L("um tab",
                "a tab"), "\n": L("uma mudança de linha",
                "a newline"),
        }.get(char, repr(char))

    if index == limit and len(expected) == len(got):
        return ""
    return (
        L(f"primeira diferença no caractere {index + 1}: "
        f"esperava {visible(expected, index)}, veio {visible(got, index)}",
            f"first difference at character {index + 1}: "
            f"expected {visible(expected, index)}, got {visible(got, index)}")
    )


def _say_only_seen(report: Report, scripts: list[str]) -> None:
    """Notes down the scripts whose text nobody read: a pass is not about it."""
    for path in scripts:
        report.leave_out(
            "script",
            L(f"o que está escrito em `{path}`",
              f"what is written in `{path}`",
              f"ce qui est écrit dans `{path}`"),
            L("só vi que o ficheiro existe",
              "I only saw that the file exists",
              "j'ai seulement vu que le fichier existe"),
            L("Corre-o tu com outros argumentos e vê se faz o que o "
              "enunciado pede.",
              "Run it yourself with other arguments and see whether it does "
              "what the statement asks.",
              "Lance-le avec d'autres arguments et regarde s'il fait ce que "
              "demande l'énoncé."),
        )


class ShellRunner:
    """Evaluates a student's answer to a shell exercise."""

    def __init__(self, exercise: ShellExercise) -> None:
        self.exercise = exercise

    def check(self, answer: str) -> Report:
        report = Report(target=self.exercise.id)
        if not answer.strip():
            report.add(
                Finding(
                    severity=Severity.BLOCKER,
                    title=L("Resposta vazia", "Empty answer", "Réponse vide"),
                    why=L("Não escreveste nada.",
                        "You did not write anything."),
                    fix=L("Escreve o comando que resolve o enunciado.",
                        "Write the command that solves the statement."),
                )
            )
            return report

        # Without kernel isolation, what is obviously destructive is refused
        # before running. With `bwrap`, it is not needed: the answer reaches nothing.
        if not jail.available().is_real:
            refusal = jail.screen(answer)
            if refusal is not None:
                report.add(
                    Finding(
                        severity=Severity.BLOCKER,
                        title=L("Resposta recusada por segurança",
                            "Answer refused for safety"),
                        fault=Fault.ENVIRONMENT,
                        why=refusal.reason,
                        fix=refusal.fix,
                    )
                )
                return report

        report.total_cases = len(self.exercise.cases)
        for index, case in enumerate(self.exercise.cases, start=1):
            label = case.name or L(f"caso {index}",
                f"case {index}")
            finding = self._check_case(answer, case, label, report)
            if finding is None:
                report.passed_cases += 1
            else:
                report.add(finding)
                break  # stop at the first error: more errors do not help learning
        return report

    def _check_case(self, answer: str, case: Case, label: str,
                    report: Report) -> Finding | None:
        root = Path(tempfile.mkdtemp(prefix="ft42-shell-"))
        try:
            # The two sides run SEQUENTIALLY on the same absolute path, not in
            # parallel on different paths. The first version used `ref/` and
            # `usr/` side by side, and then any exercise whose output contained
            # the path — `pwd`, the very first of all — failed always, because
            # "ref" and "usr" differ. Caught while validating the pack.
            workdir = root / "trabalho"

            workdir.mkdir(parents=True)
            try:
                reference = _run_side(self.exercise.solution, case, workdir)
            except RuntimeError as exc:
                # The exercise is badly made. Not the fault of whoever is solving it.
                return Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{label}: o exercício está mal configurado",
                        f"{label}: the exercise is misconfigured"),
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix=L("Isto é um bug do ft42. A tua resposta não foi avaliada.",
                        "This is a bug in ft42. Your answer was not evaluated."),
                )

            # Only crashing counts as a broken exercise. A non-zero exit code
            # is perfectly normal and is often the exercise's very goal:
            # `cat missing-file` exits with 1, and `grep` with no match does
            # too. The first version treated any status != 0 as an exercise bug
            # and invalidated three valid exercises; the tests caught it.
            if reference.result.crashed or reference.result.timed_out \
                    or reference.result.excedeu:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{label}: a solução de referência rebentou",
                        f"{label}: the reference solution crashed"),
                    fault=Fault.EXERCISE,
                    why=reference.result.diagnosis,
                    fix=L("Isto é um bug do ft42. A tua resposta não foi avaliada.",
                        "This is a bug in ft42. Your answer was not evaluated."),
                    evidence=reference.result.stderr.strip(),
                )

            # Deletes and recreates the same folder, so the student starts from
            # exactly the same state and on the same path.
            wipe(workdir)
            workdir.mkdir(parents=True)
            try:
                student = _run_side(answer, case, workdir)
            except RuntimeError as exc:
                return Finding(
                    severity=Severity.BLOCKER,
                    title=L(f"{label}: o exercício está mal configurado",
                        f"{label}: the exercise is misconfigured"),
                    fault=Fault.EXERCISE,
                    why=str(exc),
                    fix=L("Isto é um bug do ft42.",
                        "This is a bug in ft42."),
                )

            finding = self._compare(case, label, reference, student)
            if finding is not None and student.result.encheu:
                porque, procura = runner.sobre_o_espaco()
                finding = replace(
                    finding, why=porque, fix=procura,
                    title=L(f"{label}: o teu comando passou o limite de "
                            "espaço",
                            f"{label}: your command went over the space limit",
                            f"{label} : ta commande a dépassé la limite "
                            "d'espace"),
                    evidence=student.result.stderr[-600:])
            elif finding is not None and student.result.queixa_se_do_espaco:
                #: It went on after that: what failed is still what failed.
                finding = replace(finding, why=(
                    f"{finding.why} {runner.sobre_o_espaco()[0]}").strip())
            if finding is None and COUNTERPROOF \
                    and len(self.exercise.cases) == 1:
                finding = self._counterproof(answer, case, label, workdir,
                                             reference, student)
            if finding is None and "tree" in case.compare:
                _say_only_seen(report, _scripts_only_seen(reference, student))
            return finding
        finally:
            wipe(root)

    def _counterproof(
        self, answer: str, case: Case, label: str, workdir: Path,
        reference: _Side, student: _Side,
    ) -> Finding | None:
        """Runs what passed once more, in a folder without the exercise's files.

        One case with one result is also solved by `echo` and that result. An
        answer that reads the files notices when they are not there: it writes
        something else, leaves something else in the folder, or an error. Only
        where nothing at all changed, and the reference did change, did the
        result not come from the files.
        """
        if not case.setup.strip() or not (student.result.stdout
                                          or any(student.effect)):
            return None
        without = replace(case, setup="", timeout=min(case.timeout, 3.0))

        def run(text: str) -> _Side:
            wipe(workdir)
            workdir.mkdir(parents=True)
            return _run_side(text, without, workdir)

        bare = run(answer)
        if bare.result != student.result or bare.effect != student.effect:
            return None
        ours = run(self.exercise.solution)
        if all(getattr(ours.result, channel)
               == getattr(reference.result, channel)
               for channel in ("stdout", "stderr", "status")
               if channel in case.compare) and (
                "tree" not in case.compare
                or ours.effect == reference.effect):
            return None     # the files make no difference in this exercise
        return Finding(
            severity=Severity.FAIL,
            title=L(f"{label}: com outros dados, a tua resposta deu o mesmo",
                    f"{label}: with other data, your answer gave the same",
                    f"{label} : avec d'autres données, ta réponse a donné la "
                    "même chose"),
            why=L("O resultado está certo para estes ficheiros. Mas corri a "
                  "tua resposta outra vez, numa pasta sem eles, e o resultado "
                  "não mudou.",
                  "The result is right for these files. But I ran your answer "
                  "again, in a folder without them, and the result did not "
                  "change.",
                  "Le résultat est bon pour ces fichiers. Mais j'ai relancé ta "
                  "réponse dans un dossier sans eux, et le résultat n'a pas "
                  "changé."),
            fix=L("Usa um comando que leia os ficheiros, para o resultado "
                  "mudar quando eles mudam.",
                  "Use a command that reads the files, so that the result "
                  "changes when they change.",
                  "Utilise une commande qui lit les fichiers, pour que le "
                  "résultat change quand ils changent."),
        )

    def _compare(
        self, case: Case, label: str, reference: _Side, student: _Side
    ) -> Finding | None:
        # Before comparing outputs: did the answer burst?
        if student.result.timed_out:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu comando não terminou",
                    f"{label}: your command did not finish"),
                why=student.result.diagnosis,
                fix=L("Verifica se ficaste à espera de entrada, ou se há um ciclo sem fim.",
                    "Check whether it was waiting for input, or whether there is an endless loop."),
            )
        if student.result.crashed:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu comando foi interrompido",
                    f"{label}: your command was interrupted"),
                why=student.result.diagnosis,
                fix=L("Vê o comando com calma; algo o matou a meio.",
                    "Look at the command calmly; something killed it halfway."),
            )

        #: Before the exit code: ft42 stopped it, and «expected 0, got 125»
        #: spoke of a code the command never gave.
        if student.result.excedeu:
            canal = "stdout" if len(student.result.stdout) \
                >= len(student.result.stderr) else "stderr"
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: o teu comando não para de escrever",
                    f"{label}: your command never stops writing",
                    f"{label} : ta commande n'arrête pas d'écrire"),
                why=student.result.diagnosis,
                fix=L("Procura um ciclo sem fim, ou um comando que repete até "
                    "alguém o parar (`yes`).",
                    "Look for an endless loop, or a command that repeats until "
                    "someone stops it (`yes`).",
                    "Cherche une boucle sans fin, ou une commande qui se "
                    "répète jusqu'à ce qu'on l'arrête (`yes`)."),
                evidence=comparacao(getattr(reference.result, canal),
                                    getattr(student.result, canal)),
            )

        if "status" in case.compare and student.result.status != reference.result.status:
            # A different status with equal stdout is almost always a wrong command.
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: código de saída errado",
                    f"{label}: wrong exit code"),
                why=(
                    L(f"Esperava {reference.result.status}, veio {student.result.status}."
                    " Um código diferente de zero significa que o comando falhou.",
                        f"Expected {reference.result.status}, got {student.result.status}."
                        " A non-zero code means the command failed.")
                ),
                fix=_conselho_do_codigo(student.result.status,
                                        student.result.stderr),
                evidence=student.result.stderr.strip(),
            )

        if "stdout" in case.compare and student.result.stdout != reference.result.stdout:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: saída diferente do esperado",
                    f"{label}: output differs from what was expected"),
                why=first_difference(reference.result.stdout, student.result.stdout),
                fix=L("Compara as duas saídas linha a linha.",
                    "Compare the two outputs line by line."),
                evidence=comparacao(reference.result.stdout,
                                    student.result.stdout),
            )

        if "stderr" in case.compare and student.result.stderr != reference.result.stderr:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"{label}: mensagens de erro diferentes",
                    f"{label}: different error messages"),
                why=first_difference(reference.result.stderr, student.result.stderr),
                fix=L("O enunciado pede uma mensagem de erro específica.",
                    "The statement asks for a specific error message."),
                evidence=comparacao(reference.result.stderr,
                                    student.result.stderr),
            )

        if "tree" in case.compare:
            problems = _tree_diff(reference, student,
                                  "settings" in case.compare)
            if problems:
                return Finding(
                    severity=Severity.FAIL,
                    title=L(f"{label}: os ficheiros não ficaram como deviam",
                        f"{label}: the files did not end up as they should"),
                    why="; ".join(problems[:4]),
                    fix=L("O exercício avalia o efeito no disco, não o que escreves no ecrã.",
                        "The exercise checks the effect on disk, not what you print on screen."),
                    evidence="\n".join(problems[:20]),
                )

        if "modes" in case.compare:
            diferentes = _wrong_modes(reference, student)
            if diferentes:
                return Finding(
                    severity=Severity.FAIL,
                    title=L(f"{label}: as permissões não ficaram como deviam",
                            f"{label}: the permissions are not what they "
                            "should be",
                            f"{label} : les permissions ne sont pas celles "
                            "attendues"),
                    why="; ".join(diferentes[:4]),
                    fix=L("Confirma com `ls -l` depois de mudar as permissões.",
                          "Check with `ls -l` after changing the permissions.",
                          "Vérifie avec `ls -l` après avoir changé les "
                          "permissions."),
                )
        return None


# ---------------------------------------------------------------------------
#  Revealing the solution
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Guidance:
    """What to show the person after a failed attempt."""

    attempts_left: int
    hint: str = ""
    solution: str = ""
    explanation: str = ""

    @property
    def reveals_solution(self) -> bool:
        return bool(self.solution)


def all_guidance(exercise: ShellExercise) -> Guidance:
    """The solution, and the hints that no failure before it had shown.

    One per failure, and the last failure is the one that gives the solution:
    without this, the third hint of three was never seen.
    """
    shown = max(exercise.reveal_after - 1, 0)
    return Guidance(
        attempts_left=0,
        hint="\n\n".join(exercise.hints[shown:]),
        solution=exercise.solution,
        explanation=exercise.explanation,
    )


def guidance_for(
    exercise: ShellExercise,
    progress,
) -> Guidance:
    """A hint now, the solution only after the attempts are used up.

    The hints grow more concrete as the attempts are spent, so the first
    failure does not hand over everything at once. The ones that did not get
    their turn come with the solution.
    """
    failed = progress.failed_attempts(exercise.id)
    if progress.may_reveal_solution(exercise.id, exercise.reveal_after):
        progress.mark_revealed(exercise.id)
        return all_guidance(exercise)

    left = progress.attempts_until_reveal(exercise.id, exercise.reveal_after)
    hint = ""
    if exercise.hints:
        index = min(max(failed - 1, 0), len(exercise.hints) - 1)
        hint = exercise.hints[index]
    return Guidance(attempts_left=left, hint=hint)
