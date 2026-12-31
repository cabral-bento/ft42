"""`ft42 project`: evaluate the project in a folder, with the options that tune it.

It used to be called `ft42 projeto` and had one option. Now it has the ones a
serious tester asks for: see the tests run one by one (`--verbose`), only the
verdict (`--quiet`), choose phases (`--only`, `--skip`), stop at the first
failure (`--fail-fast`), force the contract (`--subject`), filter by severity
(`--min`), and a machine output (`--json`).

The report is always the same object; the options only change what is shown and
when. The engine (`core/project.py`) knows nothing about terminals: it notifies
a listener, and it is here that what to do with each notification is decided.
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

from .core.idioma import L, plural
from .core.verdict import NOT_ASKED, Outcome, agrupa
from .ui.screen import display_width, reflow, torna_visivel, truncate

#: The severities by name, for `--min`.
NIVEIS = {"hint": 10, "warn": 20, "leak": 30, "fail": 40, "blocker": 50}


def add_parser(subparsers) -> argparse.ArgumentParser:
    p = subparsers.add_parser(
        "project",
        help=L("avalia um projeto (por omissão, a pasta actual)",
                               "evaluate a project (the current folder by default)"),
        description="Evaluate the project in a folder, on an isolated copy. "
                    "Nothing in the original is touched.",
    )
    p.add_argument("path", nargs="?", default=".",
                   help=L("a pasta do projeto (por omissão, a actual)",
                               "the project folder (default: the current one)"))
    mostrar = p.add_argument_group("what to show")
    modo = mostrar.add_mutually_exclusive_group()
    modo.add_argument(
        "-v", "--verbose", "--live", dest="verbose", action="store_true",
        help=L("mostra cada fase e cada teste à medida que corre, com a "
               "dica e os detalhes de cada erro",
               "show every phase and every test as it runs, with the hint "
               "and the details of each error"))
    modo.add_argument("-q", "--quiet", action="store_true",
                      help=L("só a linha do veredito (e o código de saída)",
                               "only the verdict line (and the exit code)"))
    modo.add_argument("--json", action="store_true",
                      help=L("o relatório inteiro em JSON, para scripts e CI",
                          "the whole report as JSON, for scripts and CI"))
    mostrar.add_argument(
        "--failures", action="store_true",
        help=L("com --verbose, mostra só os testes que falham",
                               "with --verbose, show only the tests that fail"))
    mostrar.add_argument(
        "--min", choices=tuple(NIVEIS), default="hint", metavar="LEVEL",
        help=L("esconde achados abaixo deste nível: ",
               "hide findings below this level: ") + ", ".join(NIVEIS))
    mostrar.add_argument(
        "--evidence", type=int, default=6, metavar="N",
        help=L("linhas de prova por achado (6 por omissão, 0 esconde)",
                               "lines of raw evidence per finding (default 6, 0 hides it)"))
    mostrar.add_argument("--no-hints", action="store_true",
                         help=L("esconde a dica do que fazer em cada achado",
                          "hide the hint of what to do about each finding"))
    mostrar.add_argument("--brief", action="store_true",
                         help=L("só os títulos: sem porquê, dica nem prova",
                               "titles only: no why, hint or evidence"))
    mostrar.add_argument("--no-notes", action="store_true",
                         help=L("esconde a nota sobre o subject no fim",
                               "hide the note on the subject at the end"))

    correr = p.add_argument_group("what to run")
    correr.add_argument("--only", metavar="PHASES", default="",
                        help=L("corre só estas fases (separadas por vírgulas)",
                               "run only these phases (comma separated)"))
    correr.add_argument("--skip", metavar="PHASES", default="",
                        help=L("salta estas fases (separadas por vírgulas)",
                               "skip these phases (comma separated)"))
    correr.add_argument("--fail-fast", action="store_true",
                        help=L("pára na primeira fase que deixar uma falha",
                               "stop at the first phase that leaves a failure"))
    correr.add_argument("--subject", metavar="ID",
                        help=L("usa este contrato em vez de o detectar",
                               "use this contract instead of detecting it"))
    correr.add_argument("--list-phases", action="store_true",
                        help=L("lista as fases e o que cada uma verifica",
                               "list the phases and what each one checks"))
    correr.add_argument(
        "--audit", "--auditoria", dest="audit", action="store_true",
        help=L("mostra o script de auditoria de um projeto que se avalia "
               "dentro de uma VM (Born2beroot)",
               "print the audit script of a project audited inside a VM "
               "(Born2beroot)"))
    return p


def _sugere(nome: str, opcoes) -> str:
    perto = difflib.get_close_matches(nome, list(opcoes), n=1, cutoff=0.5)
    return perto[0] if perto else ""


def _erro(ctx, linhas: list[str]) -> int:
    """A short message and a hint. No traceback."""
    palette = ctx.palette
    primeira, *dicas = linhas
    print(palette.red(" " + primeira), file=sys.stderr)
    for dica in dicas:
        print(palette.grey("   " + dica), file=sys.stderr)
    return 2


def _fases(texto: str) -> set[str]:
    return {f.strip() for f in texto.split(",") if f.strip()}


def cmd_project(ctx, args) -> int:
    from .core.project import (
        PHASE_HELP, PIPELINE, audit_script, candidates, detect, evaluate,
        load_subjects, phase_help, phase_id,
    )

    t = ctx.t
    palette = ctx.palette

    from .core import composeprojeto, pyprojeto

    if args.list_phases:
        bloqueantes = {phase_id(n) for n, _, b in PIPELINE if b}
        largura = max(len(i) for i in (*PHASE_HELP, *pyprojeto.PHASE_HELP,
                                        *composeprojeto.PHASE_HELP)) + 1
        ecra = ctx.canvas().width
        print(" " + palette.bold(t("proj.fases")))
        #: The Python ones have their own phases; the common ones appear once.
        ids = [phase_id(n) for n, _, _ in PIPELINE]
        for motor in (pyprojeto, composeprojeto):
            ids += [motor.PHASE_IDS[n] for n, _, _ in motor.PIPELINE
                    if motor.PHASE_IDS[n] not in ids]
        for ident in ids:
            marca = "*" if ident in bloqueantes else " "
            texto = reflow(phase_help(ident), ecra - largura - 4,
                           "") or [""]
            print(f"  {palette.cyan((ident + marca).ljust(largura))}  "
                  f"{texto[0]}")
            for resto in texto[1:]:
                print(" " * (largura + 4) + resto)
        print(palette.grey(f"  * {t('proj.bloqueante')}"))
        return 0

    conhecidas = (set(PHASE_HELP) | set(pyprojeto.PHASE_HELP)
                  | set(composeprojeto.PHASE_HELP))
    for fase in _fases(args.only) | _fases(args.skip):
        if fase not in conhecidas:
            sugestao = _sugere(fase, conhecidas)
            return _erro(ctx, [
                t("proj.fase_desconhecida", nome=fase),
                *([t("erro.talvez", sugestao=sugestao)] if sugestao else []),
                t("proj.dica_fases"),
            ])

    path = Path(args.path).expanduser()
    if not path.exists():
        return _erro(ctx, [t("proj.pasta_nao_existe", caminho=path),
                           t("proj.dica_pasta")])
    if not path.is_dir():
        return _erro(ctx, [t("proj.nao_e_pasta", caminho=path),
                           t("proj.dica_pasta")])
    path = path.resolve()

    subjects = load_subjects()
    if not subjects:
        return _erro(ctx, [t("proj.sem_contratos")])
    lista = ", ".join(sorted(subjects))

    if args.subject:
        subject = subjects.get(args.subject.lower())
        if subject is None:
            sugestao = _sugere(args.subject.lower(), subjects)
            return _erro(ctx, [
                t("proj.subject_desconhecido", nome=args.subject),
                *([t("erro.talvez", sugestao=sugestao)] if sugestao else []),
                t("proj.contratos", lista=lista),
            ])
    else:
        subject = detect(path, subjects)
        duvida = [] if subject is not None else candidates(path, subjects)
        if duvida:
            ids = " · ".join(s.id for s in duvida)
            return _erro(ctx, [
                L("não sei que projeto é este, e não vou adivinhar",
                  "I cannot tell which project this is, and I will not guess",
                  "je ne sais pas quel projet c'est, et je ne vais pas "
                  "deviner"),
                L(f"pode ser: {ids}", f"it may be: {ids}",
                  f"ce peut être : {ids}"),
                t("proj.dica_subject")])
        if subject is None:
            return _erro(ctx, [t("proj.nao_reconheci", caminho=path),
                               t("proj.contratos", lista=lista),
                               t("proj.dica_subject")])

    if args.audit:
        script = audit_script(subject)
        if script is None:
            return _erro(ctx, [t("proj.sem_auditoria", nome=subject.name),
                               t("proj.so_vm")])
        print(script)
        return 0

    only = _fases(args.only) or None
    skip = _fases(args.skip)

    if args.json:
        report = evaluate(path, subject, only=only, skip=skip,
                          fail_fast=args.fail_fast)
        print(json.dumps(_como_json(report, subject, path), indent=2,
                         ensure_ascii=False))
        return report.exit_code

    if not args.quiet:
        _cabecalho(ctx, subject, path)

    if args.verbose:
        ao_vivo = AoVivo(ctx, args)
        report = evaluate(path, subject, only=only, skip=skip,
                          fail_fast=args.fail_fast, listener=ao_vivo)
    elif args.quiet or not sys.stdout.isatty():
        report = evaluate(path, subject, only=only, skip=skip,
                          fail_fast=args.fail_fast)
    else:
        progresso = Progresso(ctx)
        try:
            report = evaluate(path, subject, only=only, skip=skip,
                              fail_fast=args.fail_fast, listener=progresso)
        finally:
            progresso.apaga()

    if not args.quiet and not args.verbose:
        _achados(ctx, report, args)
    _veredito(ctx, report, args)
    if not args.quiet and not args.no_notes and subject.notas.strip():
        canvas = ctx.canvas()
        canvas.blank().label(t("proj.nota"))
        canvas.text(subject.notas, indent="  ")
        canvas.blank()
        canvas.show(clear=False)
    return report.exit_code


# ---------------------------------------------------------------------------
#  Drawing
# ---------------------------------------------------------------------------


def _marca(palette, severidade: int) -> tuple[str, object]:
    return {
        50: ("✘", palette.red),
        40: ("✘", palette.red),
        30: ("✘", palette.red),
        20: ("⚠", palette.amber),
        10: ("·", palette.cyan),
    }[severidade]


def _cabecalho(ctx, subject, path: Path) -> None:
    t = ctx.t
    canvas = ctx.canvas()
    canvas.title(f"{subject.name}  —  {path.name}")
    canvas.raw(" " + ctx.palette.grey(
        t("proj.contrato", versao=subject.version) + " · "
        + (t("proj.na_vm") if subject.audit_only else t("proj.isolada"))))
    canvas.blank()
    canvas.show(clear=False)


def _detalhe(ctx, finding, args, recuo: str) -> list[str]:
    """A finding's lower lines: where, why, hint, evidence."""
    palette = ctx.palette
    largura = ctx.canvas().width
    linhas: list[str] = []
    if args.brief:
        return linhas
    onde = torna_visivel(finding.location)
    if onde and onde not in torna_visivel(finding.title):
        linhas.append(recuo + palette.cyan(onde))
    if finding.why:
        for parte in finding.why.splitlines():
            linhas += reflow(parte, largura, recuo) or [""]
    if finding.fix and not args.no_hints:
        #  The hint carries an arrow, and the following lines align after it.
        for i, linha in enumerate(reflow(finding.fix, largura - 2, recuo)):
            texto = palette.grey(linha[len(recuo):])
            linhas.append(recuo + (palette.cyan("→ ") if i == 0 else "  ")
                          + texto)
    if finding.evidence and args.evidence > 0:
        #: The evidence carries logs and output from someone else's code: the
        #: escape sequences are neutralized before going to the terminal (V3).
        for linha in torna_visivel(finding.evidence).splitlines()[:args.evidence]:
            linhas.append(palette.grey(
                recuo + "│ " + truncate(linha, largura - len(recuo) - 3)))
    return linhas


def _o_mesmo(outros: list[str], ditos: tuple[str, ...]) -> str:
    """What else the same error hit: how many, and the first ones by name. Two
    examples of one function have the same name, and it is already in the title."""
    n = len(outros)
    nomes = [nome for nome in dict.fromkeys(outros) if nome not in ditos]
    if not nomes:
        return L(f"O mesmo em mais {n}.", f"The same in {n} more.",
                 f"Pareil pour {n} {plural(n, 'autre', 'autres', 'fr')}.")
    mais = len(nomes) - 6
    quais = ", ".join(torna_visivel(nome) for nome in nomes[:6])
    if mais > 0:
        quais += L(f" e mais {mais}", f" and {mais} more", f" et {mais} de plus")
    return L(f"O mesmo em mais {n}: ", f"The same in {n} more: ",
             f"Pareil pour {n} {plural(n, 'autre', 'autres', 'fr')} : ") + quais


def _achados(ctx, report, args) -> None:
    palette = ctx.palette
    minimo = NIVEIS[args.min]
    canvas = ctx.canvas()
    visiveis = [f for f in report.sorted_findings()
                if int(f.severity) >= minimo]
    if not report.findings and report.outcome is not Outcome.CLEAN:
        return  # not a tick: the verdict says what was not seen
    if not report.findings:
        canvas.raw("  " + palette.green(palette.bold(
            "✔ " + ctx.t("proj.nada"))))
    for finding, outros in agrupa(visiveis):
        mark, cor = _marca(palette, int(finding.severity))
        titulo = torna_visivel(finding.title)
        canvas.raw("  " + cor(palette.bold(f"{mark} {titulo}")))
        if outros:
            for linha in reflow(_o_mesmo(outros, finding.names), canvas.width, "    "):
                canvas.raw(linha)
        for linha in _detalhe(ctx, finding, args, "    "):
            canvas.raw(linha)
        if not args.brief:
            canvas.blank()
    escondidos = len(report.findings) - len(visiveis)
    if escondidos:
        canvas.raw("  " + palette.grey(ctx.t("proj.escondidos", n=escondidos)))
        canvas.blank()
    canvas.show(clear=False)


def _veredito(ctx, report, args) -> None:
    t = ctx.t
    palette = ctx.palette
    severidades = [int(f.severity) for f in report.findings]
    contas = [
        t("proj.bloqueiam", n=n) if n else "" for n in
        [sum(1 for s in severidades if s >= 50)]
    ] + [
        t("proj.falham", n=sum(1 for s in severidades if 30 <= s < 50)),
        t("proj.avisos", n=severidades.count(20)),
        t("proj.dicas", n=severidades.count(10)),
    ]
    contas = [c for c in contas if c and not c.startswith("0 ")]
    if report.only_ran:
        contas.append(L(f"{report.only_ran} correram sem comparar a saída",
                        f"{report.only_ran} ran, output not compared",
                        f"{report.only_ran} lancés, sortie non comparée"))
    if report.total_cases:
        contas.append(t("proj.casos", passados=report.passed_cases,
                        total=report.total_cases))
    por_ver = report.sorted_unchecked()
    if args.quiet and por_ver:
        contas.append(L(f"{len(por_ver)} por verificar",
                        f"{len(por_ver)} not checked",
                        f"{len(por_ver)} non vérifiés"))
    chave, cor = {
        Outcome.FAILS: ("proj.chumbava", palette.red),
        Outcome.CLEAN: ("proj.limpo", palette.green),
        Outcome.UNKNOWN: ("proj.inconclusivo", palette.amber),
    }[report.outcome]
    veredito = cor(palette.bold(t(chave)))
    linha = " " + veredito
    if contas:
        linha += palette.grey("   " + " · ".join(contas))
    if args.quiet:
        print(linha)
        return
    canvas = ctx.canvas()
    canvas.rule()
    canvas.raw(linha)
    if por_ver:
        canvas.raw(" " + palette.amber(L("ficou por verificar:",
                                         "not checked:",
                                         "reste à vérifier :")))
    for falta in por_ver:
        texto = torna_visivel(falta.what)
        if falta.why and not args.brief:
            texto += " — " + torna_visivel(falta.why)
        if falta.fix and not args.no_hints and not args.brief:
            texto += " → " + torna_visivel(falta.fix)
        for i, linha in enumerate(reflow(texto, canvas.width - 1, "   ")):
            canvas.raw(palette.grey((" · " if i == 0 else "   ") + linha[3:]))
    canvas.show(clear=False)


def _como_json(report, subject, path: Path) -> dict:
    return {
        "subject": subject.id,
        "version": subject.version,
        "path": str(path),
        "outcome": report.outcome.value,
        "ok": report.outcome is Outcome.CLEAN,
        "exit_code": report.exit_code,
        "cases": {"passed": report.passed_cases, "total": report.total_cases,
                  "only_ran": report.only_ran},
        "unchecked": [
            {"phase": u.phase, "what": u.what, "why": u.why, "fix": u.fix}
            for u in report.sorted_unchecked()
        ],
        "findings": [
            {
                "severity": f.severity.name.lower(),
                "title": f.title,
                "fault": f.fault.name.lower(),
                "why": f.why,
                "fix": f.fix,
                "file": f.file,
                "line": f.line,
                "evidence": f.evidence,
            }
            for f in report.sorted_findings()
        ],
    }


class Progresso:
    """Without `--verbose`, in a terminal: one line saying which phase is
    running, rewritten in place, and erased at the end. A project takes seconds
    to evaluate, and a frozen screen looks like a hung program."""

    def __init__(self, ctx) -> None:
        self.ctx = ctx
        self.casos = 0

    def __call__(self, evento: str, *dados) -> None:
        if evento == "phase":
            self.fase = dados[0]
            self.casos = 0
        elif evento == "case":
            self.casos += 1
        else:
            return
        texto = self.ctx.t("proj.a_correr", fase=self.fase)
        if self.casos:
            texto += f" · {self.casos}"
        sys.stdout.write("\r\x1b[2K  " + self.ctx.palette.grey(texto))
        sys.stdout.flush()

    def apaga(self) -> None:
        sys.stdout.write("\r\x1b[2K")
        sys.stdout.flush()


class AoVivo:
    """`--verbose`: every phase and every test, at the moment they happen.

    A test that passes is one line. One that fails carries below it the why, the
    hint of what to do and the first lines of the evidence. The findings that do
    not come from a test (the Norm, the build, performance) appear when the
    phase finds them.

    A project's checker merges the repeated cases into a single finding, with the
    count; that finding arrives at the end of the phase and would say again what
    the cases already said. So it remembers the findings already emitted in a case.
    """

    def __init__(self, ctx, args) -> None:
        self.ctx = ctx
        self.args = args
        self.minimo = NIVEIS[args.min]
        self.ja_ditos: set[str] = set()
        self.casos_na_fase = 0
        self.falhas_na_fase = 0
        self.fase = ""
        self.aberta = False

    def _escreve(self, linha: str = "") -> None:
        print(linha, flush=True)

    def __call__(self, evento: str, *dados) -> None:
        palette = self.ctx.palette
        if evento == "phase":
            #  The phase title is only emitted when the phase has something to
            #  say; a quiet phase stays on a single line, at the end.
            self.fase = dados[0]
            self.aberta = False
            self.casos_na_fase = self.falhas_na_fase = 0
            return
        if evento == "phase_end":
            ident, ok, segundos = dados
            resumo = f"{segundos:.1f}s"
            if self.falhas_na_fase or ok is False:
                marca = palette.red("✘")
            elif ok is NOT_ASKED:
                marca = palette.grey("·")
                resumo = L("o subject não o pede", "the subject does not ask "
                           "for it", "le sujet ne le demande pas")
            elif ok is None:
                marca = palette.amber("–")
                resumo = L("não verifiquei", "not checked", "pas vérifié")
            else:
                marca = palette.green("✔")
            if self.casos_na_fase:
                passaram = self.casos_na_fase - self.falhas_na_fase
                resumo = self.ctx.t("proj.casos", passados=passaram,
                                    total=self.casos_na_fase) + " · " + resumo
            if self.aberta:
                self._escreve(f"   {marca} " + palette.grey(resumo))
                self._escreve()
            else:
                self._escreve(f" {marca} {ident}  " + palette.grey(resumo))
            return
        if not self.aberta:
            self.aberta = True
            self._escreve(" " + palette.bold(palette.cyan("▸ " + self.fase)))
        if evento == "case":
            nome, passou, detalhe, achado = dados
            self.casos_na_fase += 1
            if not passou:
                self.falhas_na_fase += 1
            if passou and self.args.failures:
                return
            largura = self.ctx.canvas().width
            if passou:
                linha = f"   {palette.green('✔')} {nome}"
                if detalhe:
                    espaco = largura - display_width(f"   ✔ {nome}") - 3
                    if espaco > 6:
                        linha += "  " + palette.grey(truncate(detalhe, espaco))
                self._escreve(linha)
                if achado is not None:
                    #  Passed, but with a warning: goes below.
                    self.ja_ditos.add(achado.title)
                    self._escreve("     " + palette.amber("⚠ " + achado.title))
                return
            self._escreve(f"   {palette.red('✘')} "
                          + palette.bold(truncate(nome, largura - 6)))
            if achado is not None:
                self.ja_ditos.add(achado.title)
                if achado.title != nome:
                    self._escreve("     " + palette.red(achado.title))
                for linha in _detalhe(self.ctx, achado, self.args, "     "):
                    self._escreve(linha)
        elif evento == "finding":
            achado = dados[0]
            titulo = achado.title.split(" (e mais ")[0]
            if titulo in self.ja_ditos or int(achado.severity) < self.minimo:
                return
            mark, cor = _marca(palette, int(achado.severity))
            self._escreve("   " + cor(palette.bold(f"{mark} {achado.title}")))
            for linha in _detalhe(self.ctx, achado, self.args, "     "):
                self._escreve(linha)

