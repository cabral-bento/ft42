# Security findings — attacks against ft42 itself

A log of vulnerabilities found by **attacking** ft42, not by using it. Each
finding has: the threat model (who the attacker is), what was demonstrated, where
it lives in the code, the proof of concept I ran, and an idea for a fix.

Date: 2026-12-14. Test machine: `bwrap` present, so the default mode is
**JAILED**.

**Status (2026-12-19):** V1, V2, V3 and V5 **fixed** and V4 **mitigated** — see
the notes on each and the summary at the end. V4 is mitigated, not closed,
because without `bwrap` no blocklist is a boundary; real isolation is `bwrap`.

## Threat models

- **TM1 — a local answer to an exercise.** The attacker is the person using ft42.
  They read and spend their own resources: low impact, except where it takes the
  tool down (a DoS of oneself) or escapes the working folder.
- **TM2 — evaluating a project that is not mine.** `ft42 project` runs over
  third-party repositories (the `Adm/` folder holds the Libft of three
  classmates). The attacker is whoever **wrote the repository**; the victim is
  whoever evaluates it. It is the model with the most to lose: the code, the
  Makefile and the project files are hostile. **Most of the findings below are
  severe only in this model.**
- **TM3 — imported content.** An exercise pack from another source, or imported
  progress. Attacker = the content's author; victim = whoever runs it.

The `bwrap` jail (`jail.build_command`, `jail.envolve`) is solid for the code
that runs **inside** it: read-only system, `--unshare-all`, the copy is the only
writable folder, no network. The findings are in the phases that run **outside**
the jail (compiling, norm, reading files, showing output) and in the absence of
resource limits.

---

## V1 — Reading the evaluator's files when testing a hostile project (TM2) — HIGH

The compile, norm and source-reading phases run **outside** the jail, over the
copy of the project. Two paths give a hostile repository the ability to read the
evaluator's private files (`~/.ssh/id_rsa`, `~/.bash_history`, ...), with the
content appearing in the finding shown on screen.

### V1a — `#include` of an absolute path into the compiler error

`runner.compile_c` (`core/runner.py:311`) runs `cc` **without a jail**. The log
(`stdout+stderr`) is embedded in the evidence of a BLOCKER finding
(`core/cex.py:249`, `core/project.py:782`). A `.c` with
`#include "/private/path"` makes `cc` echo a line of the file in the error.

```
Answer:   #include "/.../bait_secret.txt"
Finding:  BLOCKER "Your code does not compile"
evidence:   1 | FICTITIOUS-SECRET-private-key-ABC123-secret-line
```

### V1b — a preserved symlink, followed by the phases outside the jail

`Sandbox.create` copies with `symlinks=True` (`core/sandbox.py:93`). A symlink
with a source name (`stolen.h -> /home/.../id_rsa`) is copied as a symlink, and
`read_text()` in the header/norm/prototype phases (`core/project.py:880`, etc.)
follows it out of the copy.

```
copied as a symlink: True -> /.../bait_secret.txt
ft42 would read: 'FICTITIOUS-SECRET-private-key-ABC123-secret-line'
```

**Possible fix:** compile and run the norm **inside** the jail (or, at a minimum,
`cc` with `jaula=`); refuse `#include` with a leading `/` or `..` before
compiling; in the copy, do not follow symlinks that leave the tree (resolve each
symlink and drop/neutralize the ones pointing outside, instead of
`symlinks=True`).

**FIXED (2026-12-19).**
- V1a: `runner.compile_c` gained `jaula=`, and every `compile_c` in the C and
  project engines now passes the working folder. `cc` no longer sees `/home`; an
  `#include "/home/.../id_rsa"` fails with "no such file", echoing nothing. (The
  world-readable paths under `/etc` stay readable inside the jail, but they are
  not the user's secret.)
- V1b: `Sandbox.create` drops the symlinks whose resolution leaves the source
  tree (keeping the internal ones), instead of preserving them with
  `symlinks=True`.
- Tests: `test_compilador_jaulado_nao_le_ficheiros_de_fora` and
  `test_sandbox_descarta_symlink_para_fora` in `tests/test_seguranca.py`.

---

## V2 — No resource limits: DoS by memory, disk and CPU (TM1, TM2) — HIGH

`runner.run` (`core/runner.py:162`) launches the process without `setrlimit`. The
8 MiB cap (`LIMITE_SAIDA`) covers **only** stdout/stderr; it does not cover
memory or file writes. `bwrap` does not limit memory either.

Measured (the child reads its own limits, inside and outside the jail):

```
RLIMIT_AS  -1 -1     (memory: unlimited)
RLIMIT_DATA -1 -1
RLIMIT_FSIZE -1 -1   (file size: unlimited)
RLIMIT_CPU -1 -1
```

Demonstrated:

- **Disk:** `dd of=fill bs=1M count=300` wrote 300 MB in 0.1 s, unstopped. It
  fills the disk (the copy/scratch) until it bursts.
- **Memory:** allocating and touching 400 MiB passed in 0.2 s, unkilled — well
  before the 10 s timeout. A `malloc` in a loop exhausts the machine's RAM.

**This is almost certainly why the session crashed twice** while measuring
output: the problem was not only stdout (already capped), it is memory, which
stayed open.

**Possible fix:** `preexec_fn` with `setrlimit(RLIMIT_AS, ...)`, `RLIMIT_FSIZE`,
`RLIMIT_CPU` and `RLIMIT_NPROC` in `runner.run`; or, with bwrap, run under a
cgroup with `memory.max`.

**FIXED (2026-12-19).** `runner.run` applies, via `preexec_fn`, a `setrlimit`
of `RLIMIT_AS` (1 GiB) and `RLIMIT_FSIZE` (256 MiB) — inherited by the program
inside `bwrap`. The profiles are in `runner.Limites`/`PADRAO`. A necessary
exception: an AddressSanitizer binary reserves tens of TB of address space and
would die under `RLIMIT_AS`; those run with `SEM_LIMITE_DE_MEMORIA` (no AS cap)
and the memory ceiling becomes `hard_rss_limit_mb` in `ASAN_OPTIONS`. Verified:
allocating 1.5 GiB gives `MemoryError`; `dd` is cut at 256 MiB; `sanitizer_works`
and the memory phase still work. Tests: `test_memoria_tem_teto`,
`test_ficheiro_tem_teto`, `test_asan_corre_sem_teto_de_memoria`.

**The number of processes (2026-12-25).** This page used to say that the timeout
and bwrap's PID namespace were enough. They were not: a fork bomb had the 60 000
processes of the person's own limit to spend until the deadline. In the box an
answer now has 1024 processes and threads, all told (`jail._teto_processos`).

`RLIMIT_NPROC` counts by user. Since Linux 5.14 it does so separately in each
user namespace, and so it is set *inside* the box, where it counts the box only.
ft42 probes that first: where the count is of everything the person has open, a
right answer would fail on a busy machine, and the cap is not set. `ft42 doctor`
says so, and why; a probe that failed because the machine was full is made
again. **Without `bwrap` there is no cap for the same reason:** a fork bomb is
only stopped by the deadline (and its most common form by its text). Only a
cgroup would do better.

**What an answer leaves running (2026-12-25).** Without `bwrap`, `sleep 9 &`
outlived the verdict, or held it past the deadline; with `ft42-jail` the answer
could even run twice; and closing the terminal left it running, in the box too.
Now a guard stands between ft42 and the answer (`core/guarda.py`, and the same
steps in `ft42-jail`): what the answer leaves behind falls to it, `setsid` or
not. It has 0.3 s to end by itself, because bash does not wait for a
`>(tr a-z A-Z)` and what that writes is part of the answer; then it is killed,
by process and by group, until the kernel says there is none left or a second
went by. The box ends with what it runs, so there it is a shell around the
answer that gives those 0.3 s (`core/caixa.sh`, or `cena.py` with a scene): to
the answer, `$PPID` is that shell, and killing it with `kill -9` ends the box;
`pgrep -f bash` finds it too, because its command line has the answer's in it.
The deadline is counted with the 0.3 s in it, so an answer that ends that much
late still counts, but for an exercise with a scene. The guard costs 4 to 84 ms an exercise when it is Python (12
to 56 % of a short one), and at most 3 % in `ft42-jail`. If ft42 ends, whatever
the reason, the kernel tells the guard, and all of it is killed at once.

If the guard itself is killed (a machine out of memory, or a `kill -9` by hand),
the answer is «not evaluated»: it is not run again, and it is no attempt. In the
box, all of it dies, but for an exercise with a scene (`cena.py`), whose box goes
on to its own deadline: AppArmor takes `--die-with-parent` from a program that is
the box's process 1. Without the box **only the process of the answer dies**:
what it had started (the program that `make` runs) goes on until it ends by
itself, because the kernel ties a process to the end of its parent only, and
that is not passed on to its children. Not covered without the box: a program
that changes user (`sudo`); whatever keeps ahead of the guard for that whole second, such as
processes that each start a session of their own faster than they are killed;
and, before Linux 6.12, an answer that sets out to stop its guard. An
`ft42-jail` of another version is not used to watch, and `ft42 doctor` says it.
Tests: `test_fim_da_resposta.py`.

`RLIMIT_CPU` is not set: the wall-clock timeout is enough.

**The sum of the files (2026-12-23).** `RLIMIT_FSIZE` caps each file, not all of
them: 1.3 GB in 100 MB files went through. Now, in total:

- inside the box, `/tmp` holds 256 MB and `/dev/shm` 64 MB. bwrap's own root and
  `/dev`, also `tmpfs` and until now writable, are remounted read-only. A `bwrap`
  without `--size` runs as before, without these caps;
- the working folder is watched while the answer runs, and past 1 GB its process
  group is stopped (`runner._Vigia`). It looks ten times a second, so a fast
  writer passes the limit by what it writes in between;
- the copy of a project holds 512 MB, and only regular files.

This is defence in depth, not an exact quota. What it does not cover: memory
summed over several processes (each has its own `RLIMIT_AS`; only a cgroup would
add them up), `memfd_create`, files deleted while still open, and, without
`bwrap`, anything written outside the working folder. Tests: `test_espaco.py`.

---

## V3 — Escape-sequence injection into the terminal (TM2, TM3) — MEDIUM

The program's output is embedded **raw** in the evidence of the C engine
(`core/cex.py:547`, `f"--- obtido:\n{got.stdout}"`) and the shell engine
(`core/shellex.py:426,440`), and printed without cleaning control characters
(`ui/screens.py:922` via `canvas.raw`, and `project_cli.py:289-291`). A program
that writes `\x1b]0;...\x07` (changes the title), `\x1b[2J` (clears the screen)
or worse sequences injects them into the terminal of whoever views the diff.

```
shellex: raw ESC in evidence: True | OSC title: True
```

The **Python engine is safe**: it uses `repr()` in the diff (`core/pyex.py:400`),
which escapes control characters. The C and shell ones did not.

**Possible fix:** pass all evidence and all student output through a filter that
replaces control characters with `repr`/visible text before printing — ideally in
`canvas` and in `project_cli._detalhe`, in one place.

**FIXED (2026-12-19).** There is a `torna_visivel()` in `ui/screen.py` that
replaces every control character (C0, DEL and 8-bit C1) with its escaped form
(`\x1b`, `\r`, `\x9b`, ...), leaving the tab and the newline. It is applied to the
evidence and the title in the two places that write findings to the terminal:
`ui/relatorio.desenha` (the interactive screen) and
`project_cli._detalhe`/`_achados` (the command line), plus the location. `cc` and
the norm do not write to the terminal by another path. The Python engine was
already safe, by using `repr()` in diffs. Tests:
`test_torna_visivel_escapa_o_controlo_mantem_o_resto` and
`test_evidencia_hostil_nao_chega_crua_ao_terminal`.

---

## V4 — The REDIRECTED mode blocklist is trivial to bypass (TM1 without bwrap) — MEDIUM

Without `bwrap`, the only defence is `jail.screen` (`core/jail.py:78`), a pattern
that looks for `rm|mv|dd|...` followed by an absolute path or `~`. It is
documented as "not a boundary" — but it is weaker than the docs suggest, and the
redirected `HOME` only protects `~`, not absolute paths.

7 of 9 payloads got through:

```
PASS     echo x > /home/cabral/.bashrc           (redirection, no command from the list)
PASS     > /home/cabral/.ssh/authorized_keys     (truncate, no command)
PASS     cat /dev/null > /home/cabral/.profile
PASS     find / -maxdepth 2 -name '*.txt' -delete
PASS     R=rm; $R -rf /home/cabral/x              (command in a variable)
PASS     python3 -c "...os.remove('/home/cabral/x')"
PASS     rm -rf /tmp/other-session                (/tmp was excluded from the pattern)
REFUSED  busybox rm -rf /home/cabral/x
REFUSED  rm -rf /home/cabral/x
```

Writing by **redirection** (`>`), which involves no command from the list, is not
caught at all, and for an **absolute** path the `HOME` redirection does not help.
A pattern blocklist does not close this.

**Possible fix:** instead of refusing patterns, do not offer execution without
`bwrap` for exercises that write (or warn that isolation is off, as `doctor`
already does, and not let `screen` give the impression that it protects). In the
long run, an allowlist or a no-bwrap namespace (`unshare`/`firejail`) instead of
the pattern.

**◐ MITIGATED (2026-12-19).** The two holes a blocklist *can* close without
refusing valid answers are closed, and with no false positive (the 50 shell
solutions and the 212 make ones still pass the filter):
- writing by redirection (`>`/`>>`) to an absolute path, `~` or `$HOME` — the
  `_REDIRECAO` pattern catches `echo x > /home/.../.bashrc`,
  `> /home/.../.ssh/authorized_keys` and `cat /dev/null > /home/.../.profile`,
  leaving `> /dev/null`, `2>/dev/null`, `>&2`, `>/dev/stdout` and relative paths;
- `find` over an outside path with `-delete` or `-exec rm/shred/...`
  (`_FIND_DESTRUTIVO`), leaving `find . -delete` and `find . -exec cat`.

**Not closed, and owned as such:** indirection via a variable
(`R=rm; $R -rf /`) and via an interpreter (`python3 -c "os.remove('/home/...')"`)
still escapes — there is no way to catch it by patterns without refusing
legitimate answers. The module's docstring says so in words. Real isolation is
`bwrap`; this net is against accidents and the direct attack, not a boundary. New
tests in `tests/test_jail.py` (redirection, find and /tmp, from both sides).

---

## V5 — Deleting other sessions' `/tmp` in REDIRECTED mode (TM1 without bwrap) — LOW

The `_DANGEROUS` pattern excluded `/tmp/` on purpose (`core/jail.py:60`), so
`rm -rf /tmp/...` got through. Elsewhere, other ft42 sessions' scratch lives in
`/tmp`. In REDIRECTED mode, an answer could delete it. Low: only without bwrap,
and `/tmp` usually has the sticky bit.

**FIXED (2026-12-19).** `/tmp/` was removed from the `_DANGEROUS` exclusion
list, so `rm -rf /tmp/...` and `dd of=/tmp/...` are now refused; `_REDIRECAO` also
catches `> /tmp/...`. No false positive: in REDIRECTED `TMPDIR` points at the
sandbox, so an exercise never needs to write to absolute `/tmp`. Still excluded:
`/dev/null`, `/proc/` and `/sys/`.

---

## V6 — The `.git/config` of the evaluated project runs programs (TM2) — HIGH

ft42 asked git which files are ignored and tracked, outside the box, in the
evaluated folder itself. `core.fsmonitor` in its `.git/config` names a program
that git runs on a mere `git ls-files`; `git status` also ran `filter.*.clean`
and `filter.*.process`, and the configuration of a submodule. Demonstrated with a
bait that makes a file, with and without `bwrap`.

**FIXED (2026-12-24).** `core/repositorio.py` is the only place that calls git.
Git never opens the folder's `.git`: it gets a new one with our configuration,
and a copy of two files that are data, the `index` and `info/exclude` (with a
sparse index it also reads the names in their `objects`). Only
`ls-files` is asked for, which reads names and not contents. With `bwrap` it also
runs in the box, with the folder read-only and no network. A `.git` that leads to
another repository is followed, as git does: nothing there runs, and only names
come out. Names outside the folder (an `index` written by hand can have
`../../x.env`) are left out, and no file of the project is opened through a link
that leads out of it (`repositorio.dentro`). Tests: `test_repositorio.py`, and
`test_nada_corre_programas_fora_da_caixa` for any new `subprocess`.

Known: a FIFO called `.gitignore` holds git until the 30 s deadline, each time it
is asked, and then nothing counts as ignored. `git status` hangs there too.

Residual: git still parses an `index` and `.gitignore` written by someone else; a
flaw in git itself is only held by the box.

---

## Summary

| # | Vulnerability | Model | Severity | Demonstrated | Status |
|---|---|---|---|---|---|
| V1a | File read via `#include` in the `cc` error | TM2 | High | yes | fixed |
| V1b | File read via a symlink followed outside the jail | TM2 | High | yes | fixed |
| V2 | No `setrlimit`: DoS by memory/disk/CPU | TM1, TM2 | High | yes | fixed |
| V3 | Escape injection into the terminal (C and shell) | TM2, TM3 | Medium | yes | fixed |
| V4 | REDIRECTED mode blocklist bypassable | TM1 (no bwrap) | Medium | yes | ◐ mitigated |
| V5 | Deleting the shared `/tmp` in REDIRECTED | TM1 (no bwrap) | Low | — | fixed |
| V6 | The project's `.git/config` runs programs | TM2 | High | yes | fixed |

The proofs of concept were left in `/tmp/.../scratchpad/` (fictitious bait files,
never real secrets). No attack touched `~/Desktop/ps` or any real data.
