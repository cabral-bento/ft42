"""Verificador do Codexion (subject 1.5).

O Codexion é uma corrida por recursos com threads: não há uma saída certa,
porque a ordem das linhas depende do escalonador do sistema. O oráculo é o
**log**: lido linha a linha, reconstrói-se o que cada coder fez, e verifica-se
o que o subject exige de qualquer execução correcta:

- o formato de cada linha, e nenhuma linha misturada com outra;
- antes de cada `is compiling`, dois `has taken a dongle` do mesmo coder;
- dois vizinhos nunca a compilar ao mesmo tempo (partilham um dongle);
- o cooldown: depois de um coder largar os dongles, o vizinho não compila
  antes de passar o `dongle_cooldown`;
- o burnout anunciado até 10 ms depois de acontecer, e nunca antes;
- a simulação acaba quando todos compilaram o número pedido de vezes;
- com parâmetros folgados e `edf`, ninguém chega a burnout;
- argumentos inválidos são recusados sem começar a simulação;
- sem variáveis globais, e sem fugas de memória.

Tempos medidos num sistema com carga não são exactos. Por isso cada
tolerância é **larga** de propósito: uma implementação sem mutex sobrepõe-se
o tempo todo de uma compilação (200 ms), e não os 3 ms que um processo
desescalonado entre largar o dongle e escrever a linha pode explicar. O que
fica entre o certo e o errado é aviso, não falha: acusar código certo é o
pior defeito que esta ferramenta pode ter.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))

from ft42.core import jail, runner  # noqa: E402
from ft42.core.ferramentas import comando  # noqa: E402
from ft42.core.idioma import L  # noqa: E402
from ft42.core.verdict import Finding, Severity  # noqa: E402

LINHA = re.compile(r"^(\d+) (\d+) (has taken a dongle|is compiling|"
                   r"is debugging|is refactoring|burned out)$")

#: Folga para o que depende do escalonador do sistema (ms).
FOLGA = 20

#: O subject: o burnout é anunciado até 10 ms depois de acontecer.
ATRASO_BURNOUT = 10

#: A folga do burnout é menor do que a das outras: entre os 10 e os 20 ms é
#: aviso, depois disso é falha. Um monitor certo verifica de milissegundo em
#: milissegundo e fica muito longe disto.
FOLGA_BURNOUT = 10

#: How often a run is made before a timing fault is the student's: a busy
#: machine does not repeat itself, a program that is always late does.
CORRIDAS = 3

#: Valgrind keeps a shadow of the memory it watches, so the normal limit is
#: tight for it. Measured: the reference runs in 1 GiB.
MEMORIA_VALGRIND = 2 * 1024 ** 3
PRAZO_VALGRIND = 120


@dataclass
class Evento:
    t: int
    coder: int
    acao: str


@dataclass
class Corrida:
    args: list[str]
    eventos: list[Evento] = field(default_factory=list)
    mas: list[str] = field(default_factory=list)
    """Linhas que não são do formato do subject."""
    terminou: bool = True
    codigo: int | None = 0
    stderr: str = ""
    soluco: float = 0
    """The longest the machine kept ft42 itself waiting during the run (ms)."""

    @property
    def n(self) -> int:
        return int(self.args[0])

    @property
    def burnouts(self) -> list[Evento]:
        return [e for e in self.eventos if e.acao == "burned out"]

    def compilacoes(self, coder: int) -> list[tuple[int, int | None]]:
        """(início, fim) de cada compilação do coder; o fim é o `is
        debugging` seguinte, `None` se a simulação acabou a meio."""
        lista: list[tuple[int, int | None]] = []
        for e in self.eventos:
            if e.coder != coder:
                continue
            if e.acao == "is compiling":
                lista.append((e.t, None))
            elif e.acao == "is debugging" and lista and lista[-1][1] is None:
                lista[-1] = (lista[-1][0], e.t)
        return lista


class _Soluco:
    """Measures the machine while a program runs.

    A thread sleeps 1 ms at a time and keeps the longest it overslept: when
    ft42 is left waiting, so is the student's program.
    """

    def __init__(self) -> None:
        self.pior = 0.0
        self._fim = threading.Event()
        self._thread = threading.Thread(target=self._mede, daemon=True)

    def _mede(self) -> None:
        while not self._fim.is_set():
            antes = time.monotonic()
            time.sleep(0.001)
            self.pior = max(self.pior, (time.monotonic() - antes) * 1000 - 1)

    def __enter__(self) -> "_Soluco":
        self._thread.start()
        return self

    def __exit__(self, *_exc) -> None:
        self._fim.set()
        self._thread.join()


def correr(binario: Path, args: list[str], timeout: float = 20) -> Corrida:
    script = binario.parent / f".ft42-{binario.name}.sh"
    script.write_text(f'exec "{binario}" "$@"\n')
    argv, env = jail.build_command(script, binario.parent, tuple(args))
    with _Soluco() as maquina:
        r = runner.run(argv, cwd=binario.parent, timeout=timeout, env=env,
                       limpo=True)
    corrida = Corrida(args=args, terminou=not r.timed_out,
                      codigo=getattr(r, "returncode", None),
                      stderr=r.stderr, soluco=maquina.pior)
    for linha in r.stdout.splitlines():
        m = LINHA.match(linha)
        if m:
            corrida.eventos.append(Evento(int(m[1]), int(m[2]), m[3]))
        elif linha.strip():
            corrida.mas.append(linha)
    return corrida


def _cmd(args: list[str]) -> str:
    return "./codexion " + " ".join(args)


def _excerto(corrida: Corrida, perto: int | None = None, n: int = 14) -> str:
    linhas = [f"{e.t} {e.coder} {e.acao}" for e in corrida.eventos]
    if perto is None or len(linhas) <= n:
        return "\n".join(linhas[:n])
    i = next((k for k, e in enumerate(corrida.eventos) if e.t >= perto), 0)
    i = max(0, i - n // 2)
    return "\n".join(linhas[i:i + n])


# ---------------------------------------------------------------------------
#  O que vale para qualquer corrida
# ---------------------------------------------------------------------------


def _formato(c: Corrida) -> list[Finding]:
    if not c.mas:
        return []
    return [Finding(
        severity=Severity.FAIL,
        title=L(f"`{_cmd(c.args)}`: {len(c.mas)} linha(s) fora do formato",
                f"`{_cmd(c.args)}`: {len(c.mas)} line(s) not in the format"),
        why=L("Cada mudança de estado é `timestamp_in_ms X acção`, uma por "
              "linha, e nunca misturada com outra — o subject pede um mutex "
              "à volta da escrita.",
              "Every state change is `timestamp_in_ms X action`, one per "
              "line, never mixed with another — the subject asks for a "
              "mutex around the output."),
        fix=L("Protege o printf com um mutex e não escrevas mais nada no "
              "stdout.",
              "Guard the printf with a mutex and write nothing else to "
              "stdout."),
        evidence="\n".join(c.mas[:6]),
    )]


def _coders_validos(c: Corrida) -> list[Finding]:
    fora = sorted({e.coder for e in c.eventos if not 1 <= e.coder <= c.n})
    if not fora:
        return []
    return [Finding(
        severity=Severity.FAIL,
        title=L(f"`{_cmd(c.args)}`: coders que não existem: {fora}",
                f"`{_cmd(c.args)}`: coders that do not exist: {fora}"),
        why=L(f"Os coders são numerados de 1 a {c.n}.",
              f"Coders are numbered from 1 to {c.n}."),
        fix=L("Numera a partir de 1, não de 0.", "Number from 1, not 0."),
        evidence=_excerto(c),
    )]


def _dois_dongles(c: Corrida) -> list[Finding]:
    """Cada `is compiling` vem depois de dois `has taken a dongle`."""
    na_mao: dict[int, int] = {}
    for e in c.eventos:
        if e.acao == "has taken a dongle":
            na_mao[e.coder] = na_mao.get(e.coder, 0) + 1
        elif e.acao == "is compiling":
            if na_mao.get(e.coder, 0) < 2:
                return [Finding(
                    severity=Severity.FAIL,
                    title=L(f"`{_cmd(c.args)}`: o coder {e.coder} compila "
                            "sem ter dois dongles",
                            f"`{_cmd(c.args)}`: coder {e.coder} compiles "
                            "without holding two dongles"),
                    why=L("Compilar precisa de dois dongles, e cada um "
                          "aparece no log como `has taken a dongle` antes.",
                          "Compiling needs two dongles, each logged as "
                          "`has taken a dongle` beforehand."),
                    fix=L("Escreve a linha de cada dongle que tiras.",
                          "Log each dongle you take."),
                    evidence=_excerto(c, e.t),
                )]
            na_mao[e.coder] = 0
    return []


def _vizinhos(c: Corrida, cooldown: int) -> list[Finding]:
    """Vizinhos nunca compilam juntos, e respeitam o cooldown."""
    return _vizinhos_ms(c, cooldown)[0]


def _vizinhos_ms(c: Corrida, cooldown: int) -> tuple[list[Finding], float]:
    """`_vizinhos`, and by how many ms the rule was broken."""
    if c.n < 2:
        return [], 0
    achados: list[Finding] = []
    pares = {tuple(sorted((i, i % c.n + 1))) for i in range(1, c.n + 1)}
    for a, b in sorted(pares):
        if a == b:
            continue
        for x, y in ((a, b), (b, a)):
            comp_x = [(s, f) for s, f in c.compilacoes(x) if f is not None]
            comp_y = c.compilacoes(y)
            for sx, fx in comp_x:
                #: Sobreposição: y começa a compilar antes de x acabar.
                for sy, _ in comp_y:
                    if sx <= sy < fx - FOLGA:
                        achados.append(Finding(
                            severity=Severity.FAIL,
                            title=L(f"`{_cmd(c.args)}`: os coders {x} e {y} "
                                    "compilam ao mesmo tempo",
                                    f"`{_cmd(c.args)}`: coders {x} and {y} "
                                    "compile at the same time"),
                            why=L(f"São vizinhos: partilham um dongle. O "
                                  f"{x} compila de {sx} a {fx} ms, e o {y} "
                                  f"começa aos {sy} ms.",
                                  f"They are neighbours: they share a "
                                  f"dongle. {x} compiles from {sx} to {fx} "
                                  f"ms, and {y} starts at {sy} ms."),
                            fix=L("Cada dongle tem o seu mutex, e quem o "
                                  "tem fica com ele até acabar de compilar.",
                                  "Each dongle has its own mutex, held "
                                  "until compiling is done."),
                            evidence=_excerto(c, sx),
                        ))
                        return achados, fx - sy
                #: Cooldown: a primeira compilação de y depois de x largar.
                depois = [sy for sy, _ in comp_y if sy >= fx - FOLGA]
                if cooldown and depois:
                    sy = depois[0]
                    if sy - fx < cooldown - FOLGA:
                        achados.append(Finding(
                            severity=Severity.FAIL,
                            title=L(f"`{_cmd(c.args)}`: o cooldown de "
                                    f"{cooldown} ms não é respeitado",
                                    f"`{_cmd(c.args)}`: the {cooldown} ms "
                                    "cooldown is not respected"),
                            why=L(f"O coder {x} larga os dongles aos {fx} "
                                  f"ms e o vizinho {y} compila aos {sy} ms "
                                  f"— {sy - fx} ms depois.",
                                  f"Coder {x} releases the dongles at {fx} "
                                  f"ms and neighbour {y} compiles at {sy} "
                                  f"ms — {sy - fx} ms later."),
                            fix=L("Guarda no dongle quando fica livre "
                                  "(`agora + dongle_cooldown`) e não o dês "
                                  "antes disso.",
                                  "Store on the dongle when it becomes free "
                                  "(`now + dongle_cooldown`) and do not "
                                  "grant it before then."),
                            evidence=_excerto(c, fx),
                        ))
                        return achados, cooldown - (sy - fx)
    return achados, 0


def _burnout_a_tempo(c: Corrida, burnout: int) -> list[Finding]:
    return _burnout_ms(c, burnout)[0]


def _burnout_ms(c: Corrida, burnout: int) -> tuple[list[Finding], float]:
    """`_burnout_a_tempo`, and how far from its time the burnout was."""
    achados: list[Finding] = []
    mortes = c.burnouts
    if not mortes:
        return achados, 0
    morte = mortes[0]
    inicios = [s for s, _ in c.compilacoes(morte.coder) if s <= morte.t]
    desde = inicios[-1] if inicios else 0
    devido = desde + burnout
    atraso = morte.t - devido
    if atraso < -2:
        achados.append(Finding(
            severity=Severity.FAIL,
            title=L(f"`{_cmd(c.args)}`: o coder {morte.coder} chega a "
                    f"burnout cedo de mais ({morte.t} ms)",
                    f"`{_cmd(c.args)}`: coder {morte.coder} burns out too "
                    f"early ({morte.t} ms)"),
            why=L(f"Começou a última compilação aos {desde} ms; o burnout é "
                  f"aos {devido} ms, não antes.",
                  f"It started its last compile at {desde} ms; burnout is at "
                  f"{devido} ms, not before."),
            fix=L("O prazo conta do **início** da última compilação (ou do "
                  "início da simulação).",
                  "The deadline counts from the **start** of the last "
                  "compile (or of the simulation)."),
            evidence=_excerto(c, morte.t),
        ))
    elif atraso > ATRASO_BURNOUT:
        achados.append(Finding(
            severity=(Severity.FAIL if atraso > ATRASO_BURNOUT + FOLGA_BURNOUT
                      else Severity.WARN),
            title=L(f"`{_cmd(c.args)}`: o burnout é anunciado {atraso} ms "
                    "depois de acontecer",
                    f"`{_cmd(c.args)}`: the burnout is logged {atraso} ms "
                    "after it happens"),
            why=L(f"O subject pede no máximo {ATRASO_BURNOUT} ms. O coder "
                  f"{morte.coder} devia ter chegado a burnout aos {devido} ms "
                  f"e a linha diz {morte.t}.",
                  f"The subject allows at most {ATRASO_BURNOUT} ms. Coder "
                  f"{morte.coder} should have burned out at {devido} ms and "
                  f"the line says {morte.t}."),
            fix=L("O monitor verifica em ciclos curtos (≤ 1 ms), e os "
                  "coders dormem aos bocados, não um `usleep` inteiro.",
                  "The monitor checks in short cycles (≤ 1 ms), and coders "
                  "sleep in small slices, not one whole `usleep`."),
            evidence=_excerto(c, morte.t),
        ))
    depois = [e for e in c.eventos if e.t > morte.t + ATRASO_BURNOUT
              and e is not morte]
    if len(mortes) > 1 or depois:
        achados.append(Finding(
            severity=Severity.WARN,
            title=L(f"`{_cmd(c.args)}`: a simulação continua depois do "
                    "burnout",
                    f"`{_cmd(c.args)}`: the simulation goes on after the "
                    "burnout"),
            why=L("Um burnout pára a simulação; o que vem depois no log "
                  "confunde quem avalia.",
                  "A burnout stops the simulation; what comes after it in "
                  "the log confuses the evaluator."),
            fix=L("Depois de anunciar o burnout, não escrevas mais linhas.",
                  "After logging the burnout, write no more lines."),
            evidence=_excerto(c, morte.t),
        ))
    return achados, abs(atraso)


def _sem_tempos(c: Corrida) -> list[Finding]:
    """What no busy machine explains: one run is enough."""
    return _formato(c) + _coders_validos(c) + _dois_dongles(c)


def _geral(c: Corrida, burnout: int, cooldown: int) -> list[Finding]:
    """Everything that is asked of any run, in a single one."""
    return (_sem_tempos(c) + _vizinhos(c, cooldown)
            + _burnout_a_tempo(c, burnout))


#: What depends on measured times, by kind: the findings, and how many ms the
#: machine would have had to steal for a right program to look like that (0 when
#: the fault is not a number of ms: somebody burns out, or nobody does).
Tempos = dict[str, tuple[list[Finding], float]]


def _mediu(c: Corrida, ms: float) -> bool:
    """Whether a fault of `ms` in this run cannot be the machine's.

    The machine was as quiet as the subject's 10 ms ask, or the fault is far
    bigger than what it can explain. One late line may be several waits in a
    row: the thread's, and that of whoever held the mutex it needed.
    """
    return 3 * c.soluco < max(ms, 3 * ATRASO_BURNOUT)


def _tempos(c: Corrida, fixos: list[Finding]) -> Tempos:
    """Neighbours and the burnout's time, in any scenario.

    Without a mutex two neighbours share most of a compile, and only some of
    the runs show it. That much is no late line: one run is enough, and it
    goes to `fixos`.
    """
    juntos, ms = _vizinhos_ms(c, int(c.args[6]))
    if juntos and ms >= int(c.args[2]) / 2 and _mediu(c, ms) \
            and "cooldown" not in juntos[0].title:
        fixos += juntos
        juntos = []
    return {"vizinhos": (juntos, ms),
            "atraso": _burnout_ms(c, int(c.args[1]))}


def _cenario(binario: Path, args: list[str], report,
             ve: Callable[[Corrida], tuple[list[Finding], Tempos]],
             rotulo: str = "") -> bool:
    """Runs one scenario and reports it.

    `ve` returns what one run is enough to say, and what depends on measured
    times. A timing failure is the student's only when the same kind comes
    back in every one of `CORRIDAS` runs, and at least one of them could be
    measured (`_mediu`).
    """
    achados: list[Finding] = []
    primeiros: Tempos = {}
    repetidos: set[str] = set()
    medidos: set[str] = set()
    solucos: list[float] = []
    while len(solucos) < CORRIDAS:
        c = correr(binario, args)
        solucos.append(c.soluco)
        fixos, tempos = ve(c) if c.terminou else ([_nao_termina(c)], {})
        #: The same fault of another run is not another fault.
        ja = {re.sub(r"\d+", "#", a.title) for a in achados}
        achados += [a for a in fixos if re.sub(r"\d+", "#", a.title) not in ja]
        falham = {tipo for tipo, (lista, _) in tempos.items()
                  if any(a.severity >= Severity.FAIL for a in lista)}
        medidos |= {tipo for tipo in falham if _mediu(c, tempos[tipo][1])}
        if len(solucos) == 1:
            primeiros, repetidos = tempos, falham
        else:
            repetidos &= falham
        if not repetidos or not c.terminou:
            break

    por_medir = False
    for tipo, (lista, _) in primeiros.items():
        for a in lista:
            if a.severity < Severity.FAIL or tipo in repetidos & medidos:
                achados.append(a)
            elif tipo in repetidos:
                por_medir = True
            else:
                n = len(solucos)
                achados.append(replace(
                    a, severity=Severity.WARN,
                    title=a.title + L(
                        f" (não em todas as {n} corridas: pode ser carga da "
                        "máquina)",
                        f" (not in all {n} runs: it may be machine load)",
                        f" (pas dans les {n} exécutions : c'est peut-être la "
                        "charge de la machine)")))
    for a in achados:
        report.add(a)
    falhou = any(a.severity >= Severity.FAIL for a in achados)
    if por_medir:
        report.leave_out(
            "program", L(f"os tempos de `{_cmd(args)}`",
                         f"the timings of `{_cmd(args)}`",
                         f"les temps de `{_cmd(args)}`"),
            L("a máquina está demasiado ocupada para os medir: parou-me "
              f"{min(solucos):.0f} ms ou mais em cada "
              "corrida",
              "the machine is too busy to measure them: it kept me waiting "
              f"{min(solucos):.0f} ms or more in every run",
              "la machine est trop occupée pour les mesurer : elle m'a fait "
              f"attendre {min(solucos):.0f} ms ou plus à "
              "chaque exécution"),
            L("fecha o que estiver a gastar processador e avalia outra vez",
              "close whatever is using the processor and evaluate again",
              "ferme ce qui occupe le processeur et relance l'évaluation"))
    if falhou or not por_medir:
        _caso(report, _cmd(args) + rotulo, not falhou, achados)
    return not falhou


def _nao_termina(c: Corrida) -> Finding:
    return Finding(
        severity=Severity.FAIL,
        title=L(f"`{_cmd(c.args)}` não termina",
                f"`{_cmd(c.args)}` does not finish"),
        why=L("A simulação pára num burnout ou quando todos compilaram o "
              "número pedido de vezes. Esta não parou em 20 segundos.",
              "The simulation stops at a burnout or when everyone has "
              "compiled the required number of times. This one did not "
              "stop in 20 seconds."),
        fix=L("Confere que os threads vêem o fim da simulação (e que o "
              "`pthread_join` não espera por um coder bloqueado num dongle).",
              "Check that threads see the end of the simulation (and that "
              "`pthread_join` does not wait on a coder stuck on a dongle)."),
        evidence=_excerto(c),
    )


# ---------------------------------------------------------------------------
#  Os cenários
# ---------------------------------------------------------------------------

#: Parâmetros com folga larga: o ciclo de um coder é compilar + depurar +
#: refactorar, e o prazo dá para esperar pelos dois vizinhos e sobra. Numa
#: implementação certa com `edf`, ninguém chega a burnout — medido: 0 em 15
#: corridas de cada, na referência dos testes.
SEM_BURNOUT = (
    ["4", "1000", "200", "100", "100", "4", "0", "edf"],
    ["5", "1200", "200", "100", "100", "4", "0", "edf"],
    ["5", "1500", "200", "100", "100", "3", "50", "edf"],
    ["2", "2000", "100", "100", "100", "3", "0", "fifo"],
    ["3", "1500", "200", "100", "100", "3", "0", "fifo"],
)

#: Burnout inevitável: um coder sozinho tem um dongle só e nunca compila;
#: com prazo menor do que a espera pelos vizinhos, alguém fica sem tempo.
COM_BURNOUT = (
    (["1", "800", "200", "200", "200", "3", "0", "fifo"], 1),
    (["4", "310", "200", "100", "100", "5", "0", "fifo"], None),
    (["3", "250", "200", "100", "100", "5", "0", "edf"], None),
    #: Prazos desencontrados de propósito: um monitor que verifica de 40 em
    #: 40 ms acerta por sorte num prazo múltiplo de 10; em vários, não.
    (["2", "130", "200", "100", "100", "5", "0", "fifo"], None),
    (["5", "395", "200", "100", "100", "5", "0", "edf"], None),
    (["3", "517", "300", "100", "100", "5", "0", "fifo"], None),
)

#: O cooldown só se vê com ele ligado e com tempo para o medir.
COOLDOWN = ["2", "3000", "100", "50", "50", "4", "150", "fifo"]

INVALIDOS = (
    (["4", "800", "200", "200", "200", "3", "0"], "7 argumentos",
     "7 arguments"),
    (["4", "800", "200", "200", "200", "3", "0", "edf", "x"],
     "9 argumentos", "9 arguments"),
    (["-4", "800", "200", "200", "200", "3", "0", "edf"], "negativo",
     "negative"),
    (["4", "abc", "200", "200", "200", "3", "0", "edf"], "não é número",
     "not a number"),
    (["4", "800", "2.5", "200", "200", "3", "0", "edf"], "não inteiro",
     "not an integer"),
    (["4", "800", "200", "200", "200", "3", "0", "rr"],
     "escalonador desconhecido", "unknown scheduler"),
    (["4", "800", "200", "200", "200", "3", "0", "EDF"],
     "escalonador em maiúsculas", "scheduler in capitals"),
)


def _sem_burnout(binario: Path, report) -> bool:
    ok = True
    for args in SEM_BURNOUT:
        def ve(c: Corrida, args: list[str] = args):
            fixos = _sem_tempos(c)
            tempos = _tempos(c, fixos)
            pedidas = int(args[5])
            poucas = {k: len(c.compilacoes(k)) for k in range(1, c.n + 1)
                      if len(c.compilacoes(k)) < pedidas}
            if c.burnouts:
                tempos["burnout"] = ([_burnout_a_mais(c)], 0)
            elif poucas:
                fixos.append(_poucas_compilacoes(c, pedidas, poucas))
            return fixos, tempos

        ok = _cenario(binario, args, report, ve) and ok
    return ok


def _burnout_a_mais(c: Corrida) -> Finding:
    args, m = c.args, c.burnouts[0]
    return Finding(
        severity=Severity.FAIL,
        title=L(f"`{_cmd(args)}`: o coder {m.coder} chega a burnout "
                f"aos {m.t} ms",
                f"`{_cmd(args)}`: coder {m.coder} burns out at "
                f"{m.t} ms"),
        why=L("Com estes tempos há folga para todos: o ciclo é "
              f"{int(args[2]) + int(args[3]) + int(args[4])} ms e o "
              f"prazo {args[1]} ms. "
              + ("Com `edf`, o subject exige que ninguém fique sem "
                 "dongles." if args[7] == "edf" else
                 "Mesmo com `fifo`, a folga é larga."),
              "These timings leave room for everyone: the cycle is "
              f"{int(args[2]) + int(args[3]) + int(args[4])} ms and "
              f"the deadline {args[1]} ms. "
              + ("With `edf`, the subject requires that nobody is "
                 "starved of dongles." if args[7] == "edf" else
                 "Even with `fifo`, the margin is wide.")),
        fix=L("Confere a fila de cada dongle: com `edf` serve primeiro "
              "quem tem o prazo mais cedo (`last_compile_start + "
              "time_to_burnout`).",
              "Check each dongle's queue: with `edf` it serves first "
              "whoever has the earliest deadline (`last_compile_start "
              "+ time_to_burnout`)."),
        evidence=_excerto(c, m.t),
    )


def _poucas_compilacoes(c: Corrida, pedidas: int,
                        poucas: dict[int, int]) -> Finding:
    args = c.args
    return Finding(
        severity=Severity.FAIL,
        title=L(f"`{_cmd(args)}` acaba antes de todos compilarem "
                f"{pedidas} vezes",
                f"`{_cmd(args)}` ends before everyone compiled "
                f"{pedidas} times"),
        why=L("Compilações por coder: " + ", ".join(
            f"{k}: {v}" for k, v in poucas.items()),
              "Compiles per coder: " + ", ".join(
            f"{k}: {v}" for k, v in poucas.items())),
        fix=L("A simulação só pára quando **todos** chegaram a "
              "`number_of_compiles_required`.",
              "The simulation stops only when **every** coder "
              "reached `number_of_compiles_required`."),
        evidence=_excerto(c),
    )


def _com_burnout(binario: Path, report) -> bool:
    ok = True
    for args, quem in COM_BURNOUT:
        def ve(c: Corrida, args: list[str] = args, quem: int | None = quem):
            fixos = _sem_tempos(c)
            tempos = _tempos(c, fixos)
            if not c.burnouts and quem == 1:
                fixos.append(_ninguem_chega(c, quem))
            elif not c.burnouts:
                tempos["ninguem"] = ([_ninguem_chega(c, quem)], 0)
            if quem == 1 and any(e.acao == "is compiling" for e in c.eventos):
                fixos.append(_sozinho_compila(c))
            return fixos, tempos

        ok = _cenario(binario, args, report, ve) and ok
    return ok


def _ninguem_chega(c: Corrida, quem: int | None) -> Finding:
    args = c.args
    return Finding(
        severity=Severity.FAIL,
        title=L(f"`{_cmd(args)}`: ninguém chega a burnout",
                f"`{_cmd(args)}`: nobody burns out"),
        why=(L("Um coder sozinho tem um dongle só: nunca compila, e "
               f"chega a burnout aos {args[1]} ms.",
               "A single coder has only one dongle: it never "
               f"compiles, and burns out at {args[1]} ms.")
             if quem == 1 else
             L(f"Com {args[1]} ms de prazo e {args[2]} ms a compilar, "
               "quem espera pelos vizinhos fica sem tempo.",
               f"With a {args[1]} ms deadline and {args[2]} ms of "
               "compiling, whoever waits for its neighbours runs "
               "out of time.")),
        fix=L("Um thread monitor separado verifica os prazos e pára "
              "a simulação.",
              "A separate monitor thread checks the deadlines and "
              "stops the simulation."),
        evidence=_excerto(c),
    )


def _sozinho_compila(c: Corrida) -> Finding:
    args = c.args
    return Finding(
        severity=Severity.FAIL,
        title=L(f"`{_cmd(args)}`: um coder sozinho compila",
                f"`{_cmd(args)}`: a lone coder compiles"),
        why=L("Com um coder há um dongle só na mesa, e compilar "
              "precisa de dois.",
              "With one coder there is a single dongle on the "
              "table, and compiling needs two."),
        fix=L("Não uses o mesmo dongle como esquerdo e direito.",
              "Do not use the same dongle as left and right."),
        evidence=_excerto(c),
    )


def _cooldown(binario: Path, report) -> bool:
    def ve(c: Corrida):
        fixos: list[Finding] = []
        return fixos, {"vizinhos": _tempos(c, fixos)["vizinhos"]}

    return _cenario(binario, COOLDOWN, report, ve, " (cooldown)")


def _invalidos(binario: Path, report) -> bool:
    ok = True
    for args, pt, en in INVALIDOS:
        c = correr(binario, args, timeout=5)
        achados: list[Finding] = []
        if not c.terminou or c.eventos:
            achados.append(Finding(
                severity=Severity.FAIL,
                title=L(f"`{_cmd(args)}` ({pt}) começa a simulação",
                        f"`{_cmd(args)}` ({en}) starts the simulation"),
                why=L("O subject: todos os argumentos são obrigatórios, e "
                      "entradas inválidas são recusadas — negativos, não "
                      "inteiros, e um escalonador que não seja `fifo` ou "
                      "`edf`.",
                      "The subject: every argument is mandatory, and invalid "
                      "inputs are rejected — negatives, non-integers, and a "
                      "scheduler other than `fifo` or `edf`."),
                fix=L("Valida tudo antes de criar threads; escreve o erro no "
                      "stderr e sai.",
                      "Validate everything before creating threads; write "
                      "the error to stderr and exit."),
                evidence=_excerto(c, n=6),
            ))
        for a in achados:
            report.add(a)
        ok = ok and not achados
        _caso(report, f"{_cmd(args)} ({L(pt, en)})", not achados, achados)
    return ok


def _caso(report, nome: str, passou: bool, achados: list[Finding]) -> None:
    case = getattr(report, "case", None)
    if case is None:
        return
    pior = max(achados, key=lambda f: f.severity, default=None)
    case(nome, passou, "" if pior is None else pior.title, pior)


# ---------------------------------------------------------------------------
#  Estáticos: globais, README, memória
# ---------------------------------------------------------------------------

#: Símbolos de dados que o compilador e a libc põem em qualquer binário.
_DO_SISTEMA = {"data_start", "completed", "environ", "program_invocation_name",
               "program_invocation_short_name", "optarg", "optind", "opterr",
               "optopt", "stdin", "stdout", "stderr"}


def globais(binario: Path) -> list[str]:
    """As variáveis globais do aluno: dados escrevíveis no binário.

    `B`/`D` (e `b`/`d`, os `static` de ficheiro) que não são do sistema. Os
    `static` dentro de funções saem como `nome.0` e não contam aqui; as
    constantes vão para `R` e o subject não as proíbe.
    """
    try:
        saida = subprocess.run(["nm", str(binario)], capture_output=True,
                               text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    nomes = []
    for linha in saida.splitlines():
        partes = linha.split()
        if len(partes) != 3 or partes[1] not in "BDbdGgSs":
            continue
        nome = partes[2]
        if (nome.startswith("_") or "@" in nome or "." in nome
                or nome in _DO_SISTEMA):
            continue
        nomes.append(nome)
    return sorted(set(nomes))


def _globais(binario: Path, report) -> bool:
    nomes = globais(binario)
    if not nomes:
        return True
    report.add(Finding(
        severity=Severity.FAIL,
        title=L("Variáveis globais: " + ", ".join(nomes[:8]),
                "Global variables: " + ", ".join(nomes[:8])),
        why=L("O subject: «Global variables are forbidden!»",
              "The subject: «Global variables are forbidden!»"),
        fix=L("Passa o estado numa struct, por ponteiro, a cada thread.",
              "Pass the state in a struct, by pointer, to each thread."),
        evidence="nm codexion",
    ))
    return False


SECCOES_README = (
    ("blocking cases handled", "Blocking cases handled"),
    ("thread synchronization mechanisms", "Thread synchronization mechanisms"),
)


def _readme(pasta: Path, report) -> None:
    readme = pasta / "README.md"
    if not readme.is_file():
        return  # a fase `readme` já o acusa
    texto = readme.read_text(errors="replace").lower()
    faltam = [nome for chave, nome in SECCOES_README if chave not in texto]
    if faltam:
        report.add(Finding(
            severity=Severity.WARN,
            title=L("O README não tem: " + ", ".join(faltam),
                    "The README lacks: " + ", ".join(faltam)),
            why=L("Além das secções de sempre, o subject do Codexion pede "
                  "estas duas: os casos de bloqueio tratados (deadlock, "
                  "condições de Coffman, starvation, cooldown, burnout, "
                  "logs) e os mecanismos de sincronização usados.",
                  "Besides the usual sections, the Codexion subject asks for "
                  "these two: the blocking cases handled (deadlock, Coffman "
                  "conditions, starvation, cooldown, burnout, logs) and the "
                  "synchronization mechanisms used."),
            fix=L("Acrescenta-as, em inglês.", "Add them, in English."),
            file="README.md",
        ))


def _memoria(binario: Path, report) -> bool:
    """Fugas com o valgrind numa corrida curta, se houver valgrind.

    O valgrind torna os threads muito mais lentos: os tempos daqui não se
    avaliam, só a memória. Por isso o prazo é enorme.
    """
    if not jail.chega_a("valgrind"):
        _fugas_por_ver(
            report, L("o `valgrind` não está instalado",
                      "`valgrind` is not installed",
                      "`valgrind` n'est pas installé")
            if shutil.which("valgrind") is None else
            L("o `valgrind` que tens está fora das pastas do sistema, e a "
              "caixa onde corre o teu programa não o vê",
              "your `valgrind` is outside the system's folders, and the box "
              "your program runs in does not see it",
              "ton `valgrind` est hors des dossiers du système, et la boîte "
              "où tourne ton programme ne le voit pas"),
            comando(["valgrind"]))
        return True
    args = ["3", "60000", "30", "30", "30", "2", "0", "fifo"]
    r = runner.run(
        #: Not the options of a `.valgrindrc` in the folder handed in.
        ["valgrind", "--command-line-only=yes", "--leak-check=full",
         "--errors-for-leak-kinds=definite", "--error-exitcode=42",
         str(binario), *args],
        cwd=binario.parent, timeout=PRAZO_VALGRIND, jaula=binario.parent,
        limites=runner.Limites(memoria=MEMORIA_VALGRIND))
    #: Only a report that reached its end says anything about leaks.
    if (r.timed_out or r.excedeu or r.encheu
            or not re.search(r"^==\d+== ERROR SUMMARY:", r.stderr, re.M)):
        ultima = next((x for x in reversed(r.stderr.splitlines())
                       if x.strip()), "")
        _fugas_por_ver(
            report, L("o `valgrind` não chegou ao fim: ",
                      "`valgrind` did not get to the end: ",
                      "`valgrind` n'est pas allé au bout : ")
            + (r.diagnosis or ultima[:200]
               or L(f"saiu com {r.status}", f"exited with {r.status}",
                    f"sorti avec {r.status}")),
            "valgrind --leak-check=full ./codexion " + " ".join(args))
        return True
    report.saw("memory")
    perdidos = re.search(r"definitely lost: ([\d,]+) bytes", r.stderr)
    if perdidos and perdidos[1] != "0":
        report.add(Finding(
            severity=Severity.FAIL,
            title=L(f"Fuga de memória: {perdidos[1]} bytes perdidos",
                    f"Memory leak: {perdidos[1]} bytes lost"),
            why=L("O subject: «All memory must be properly allocated and "
                  "freed».",
                  "The subject: «All memory must be properly allocated and "
                  "freed»."),
            fix=L("Corre `valgrind --leak-check=full ./codexion "
                  + " ".join(args) + "` e segue a pilha de cada bloco.",
                  "Run `valgrind --leak-check=full ./codexion "
                  + " ".join(args) + "` and follow each block's stack."),
            evidence="\n".join(r.stderr.splitlines()[-20:]),
        ))
        return False
    return True


def _fugas_por_ver(report, porque: str, arranjo: str) -> None:
    """Says that leaks were not checked, and why, in place of the general
    note of the `memory` phase."""
    report.saw("memory")
    report.leave_out("memory", L("fugas de memória", "memory leaks",
                                 "fuites de mémoire"), porque, arranjo)


def _makefile(pasta: Path, report) -> None:
    makefile = pasta / "Makefile"
    if not makefile.is_file():
        return
    texto = makefile.read_text(errors="replace")
    if "-pthread" not in texto and "-lpthread" not in texto:
        report.add(Finding(
            severity=Severity.WARN,
            title=L("O Makefile não passa `-pthread`",
                    "The Makefile does not pass `-pthread`"),
            why=L("O subject: «Your code must compile with -Wall -Wextra "
                  "-Werror -pthread».",
                  "The subject: «Your code must compile with -Wall -Wextra "
                  "-Werror -pthread»."),
            fix=L("Acrescenta `-pthread` ao CFLAGS e à ligação.",
                  "Add `-pthread` to CFLAGS and to the link."),
            file="Makefile",
        ))


def verificar(binario: Path, report) -> bool:
    """Corre tudo e acrescenta os achados ao relatório."""
    ok = _globais(binario, report)
    _makefile(binario.parent, report)
    _readme(binario.parent, report)
    ok = _invalidos(binario, report) and ok
    ok = _sem_burnout(binario, report) and ok
    ok = _com_burnout(binario, report) and ok
    ok = _cooldown(binario, report) and ok
    ok = _memoria(binario, report) and ok
    return ok
