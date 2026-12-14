"""Verificador do push_swap (subject 1.2, o das quatro estratégias).

A correcção do push_swap não se verifica função a função: verifica-se
**aplicando as operações que ele imprime** à pilha inicial e vendo se fica
ordenada, com a pilha B vazia.

É o único oráculo possível, porque não há uma saída certa — há muitas sequências
de operações válidas para a mesma entrada, e o que importa é o efeito.

O subject actual pede mais do que ordenar:

- quatro estratégias escolhidas por flag (`--simple`, `--medium`, `--complex`,
  `--adaptive`), e todas têm de ordenar qualquer entrada válida;
- a **desordem** medida antes de mexer, e o modo `--adaptive` a escolher o
  regime por ela (< 0.2, < 0.5, o resto);
- o modo `--bench`, no stderr: desordem em % com duas casas, estratégia e
  classe, total, e a contagem de cada uma das onze operações;
- as faixas de desempenho para 100 e 500 números;
- o `checker` como bónus.

O que o subject deixa em aberto (flags depois dos números, uma string com
vários números, o código de saída num erro) não se acusa: um falso positivo
contra código correcto é o pior defeito que esta ferramenta pode ter.
"""

from __future__ import annotations

import dataclasses
import itertools
import math
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))

from ft42.core import jail, runner  # noqa: E402
from ft42.core.verdict import Fault, Finding, Severity  # noqa: E402
from ft42.core.idioma import L  # noqa: E402

#: As onze operações, na ordem em que o subject as lista.
ORDEM = ("sa", "sb", "ss", "pa", "pb", "ra", "rb", "rr", "rra", "rrb", "rrr")
OPERACOES = set(ORDEM)

#: As quatro estratégias, e a classe que o subject exige a cada uma.
ESTRATEGIAS = {
    "--simple": "O(n²)",
    "--medium": "O(n√n)",
    "--complex": "O(n log n)",
    "--adaptive": None,
}

#: As faixas da secção «Performance Benchmark», por tamanho: o limite (estrito)
#: de cada faixa, da melhor para a pior.
FAIXAS = {
    100: ((700, "excelente"), (1500, "bom"), (2000, "passa")),
    500: ((5500, "excelente"), (8000, "bom"), (12000, "passa")),
}

#: Quantas amostras aleatórias por tamanho. Uma só amostra não diz nada sobre o
#: teu algoritmo: diz sobre a sorte daquela permutação. O que conta é a **pior**
#: das amostras, porque é essa que a avaliação pode calhar.
AMOSTRAS = 5

#: Limiares do modo adaptativo, do subject: desordem < 0.2 pede O(n²),
#: < 0.5 pede O(n√n), o resto O(n log n).
REGIMES = ((0.2, "O(n²)"), (0.5, "O(n√n)"), (math.inf, "O(n log n)"))


# ---------------------------------------------------------------------------
#  O modelo: pilhas, operações, desordem
# ---------------------------------------------------------------------------


def nota(tamanho: int, operacoes: int) -> tuple[str, int | None]:
    """A faixa que este número de operações alcança, e o limite da de cima.

    Devolve `(faixa, limite da faixa seguinte)`. Abaixo de «passa» a faixa é
    «chumba»; com «excelente» o segundo valor é `None`.
    """
    faixas = FAIXAS.get(tamanho)
    if not faixas:
        return "", None
    anterior: int | None = None
    for limite, nome in faixas:
        if operacoes < limite:
            return nome, anterior
        anterior = limite
    return "chumba", faixas[-1][0]


def aplicar(a: list[int], b: list[int], op: str) -> None:
    """Aplica uma operação. O topo de cada pilha é o índice 0."""
    if op in ("sa", "ss") and len(a) >= 2:
        a[0], a[1] = a[1], a[0]
    if op in ("sb", "ss") and len(b) >= 2:
        b[0], b[1] = b[1], b[0]
    if op == "pa" and b:
        a.insert(0, b.pop(0))
    if op == "pb" and a:
        b.insert(0, a.pop(0))
    if op in ("ra", "rr") and len(a) >= 2:
        a.append(a.pop(0))
    if op in ("rb", "rr") and len(b) >= 2:
        b.append(b.pop(0))
    if op in ("rra", "rrr") and len(a) >= 2:
        a.insert(0, a.pop())
    if op in ("rrb", "rrr") and len(b) >= 2:
        b.insert(0, b.pop())


def replay(valores: list[int], operacoes: list[str]) -> tuple[bool, str]:
    """Aplica as operações e diz se a pilha A ficou ordenada e a B vazia."""
    a = list(valores)
    b: list[int] = []
    for linha in operacoes:
        if linha not in OPERACOES:
            return False, L(f"operação desconhecida: {linha!r}",
                f"unknown operation: {linha!r}")
        aplicar(a, b, linha)
    if b:
        return False, L(f"a pilha B não ficou vazia: {len(b)} elemento(s)",
            f"stack B is not empty: {len(b)} element(s)")
    if a != sorted(valores):
        return False, L("a pilha A não ficou ordenada",
            "stack A is not sorted")
    return True, ""


def desordem(valores: list[int]) -> float:
    """A métrica do subject: pares fora de ordem sobre o total de pares."""
    pares = len(valores) * (len(valores) - 1) // 2
    if not pares:
        return 0.0
    erros = sum(1 for i, j in itertools.combinations(range(len(valores)), 2)
                if valores[i] > valores[j])
    return erros / pares


def regime(d: float) -> str:
    """A classe que o subject exige ao modo adaptativo para esta desordem."""
    return next(classe for limite, classe in REGIMES if d < limite)


def com_desordem(n: int, minimo: float, maximo: float,
                 rng: random.Random) -> list[int]:
    """Uma permutação de `n` números com a desordem em `[minimo, maximo]`.

    Parte da lista ordenada (desordem 0) ou da invertida (desordem 1) e troca
    pares ao acaso até entrar no intervalo. Com sementes fixas, sai sempre a
    mesma.
    """
    valores = list(range(n))
    if minimo > 0.5:
        valores.reverse()
    for _ in range(100 * n):
        d = desordem(valores)
        if minimo <= d <= maximo:
            return [v * 7 - 300 for v in valores]
        i, j = sorted(rng.sample(range(n), 2))
        a_subir = minimo > 0.5
        #  Só aceita trocas que aproximam do alvo: a que sobe a desordem
        #  (de 0 para cima) ou a que a desce (de 1 para baixo).
        if (valores[i] < valores[j]) != a_subir:
            valores[i], valores[j] = valores[j], valores[i]
    raise RuntimeError(L(f"não consegui desordem em [{minimo}, {maximo}]",
        f"could not get a disorder in [{minimo}, {maximo}]"))


# ---------------------------------------------------------------------------
#  O modo --bench
# ---------------------------------------------------------------------------


class Bench:
    """O que se conseguiu ler do stderr de uma corrida com `--bench`.

    Uma classe simples e não um `@dataclass`: o ft42 carrega este ficheiro
    sem o registar em `sys.modules`, e o `dataclasses` precisa dele lá.
    """

    def __init__(self) -> None:
        self.desordem: float | None = None
        """Em percentagem, como o programa a escreveu."""
        self.duas_casas = False
        self.classes: set[str] = set()
        self.total: int | None = None
        self.contagens: dict[str, int] = {}


def _classe(dentro: str) -> str | None:
    """Classifica o que está dentro de um `O(...)`. Aceita as grafias comuns:
    `n^2`, `n²`, `n*n`; `n√n`, `n sqrt n`, `n^1.5`; `n log n`, `nlog(n)`."""
    c = dentro.replace(" ", "").replace("*", "").lower()
    if "log" in c:
        return "O(n log n)"
    if "sqrt" in c or "√" in c or "1.5" in c or "3/2" in c:
        return "O(n√n)"
    if c in ("n^2", "n²", "n2", "nn", "n^(2)"):
        return "O(n²)"
    return None


def ler_bench(texto: str) -> Bench:
    """Lê o stderr de `--bench` sem impor um formato.

    O subject diz **o que** mostrar, não como. Procura-se cada peça pelo que a
    identifica: um número seguido de `%`, um `O(...)`, a palavra `total`, e o
    nome de cada operação seguido do seu número.
    """
    bench = Bench()
    m = re.search(r"(\d+(?:[.,](\d+))?)\s*%", texto)
    if m:
        bench.desordem = float(m.group(1).replace(",", "."))
        bench.duas_casas = m.group(2) is not None and len(m.group(2)) == 2
    for dentro in re.findall(r"[oO]\s*\(((?:[^()]|\([^()]*\))*)\)", texto):
        classe = _classe(dentro)
        if classe:
            bench.classes.add(classe)
    m = re.search(r"total[^\d\n]*(\d+)", texto, re.IGNORECASE)
    if m:
        bench.total = int(m.group(1))
    for op in ORDEM:
        #  `(?<![a-z])` e `(?![a-z])`: o `ra` não pode casar dentro de `rra`.
        m = re.search(rf"(?<![a-z]){op}(?![a-z])[^\d\n]{{0,4}}(\d+)", texto,
                      re.IGNORECASE)
        if m:
            bench.contagens[op] = int(m.group(1))
    return bench


# ---------------------------------------------------------------------------
#  Correr
# ---------------------------------------------------------------------------


def correr(binario: Path, args: list[str],
           stdin: str | None = None) -> runner.Result:
    """Corre o binário isolado, com os argumentos passados tal e qual.

    Passam como argumentos do script e não dentro do seu texto: um `""` ou um
    `$` no argumento chegam ao programa como são.
    """
    script = binario.parent / f".ft42-{binario.name}.sh"
    script.write_text(f'exec "{binario}" "$@"\n')
    argv, env = jail.build_command(script, binario.parent, tuple(args))
    return runner.run(argv, cwd=binario.parent, stdin=stdin, timeout=20,
                      env=env, limpo=True)


def formato_valido(stdout: str) -> str:
    """Vazio se a saída for só operações, uma por linha. Senão, o porquê.

    O subject: «Operations must be separated by a \\n and nothing else.»
    """
    if not stdout:
        return ""
    if not stdout.endswith("\n"):
        return L("a última operação não acaba em `\\n`",
            "the last operation does not end in `\n`")
    for numero, linha in enumerate(stdout[:-1].split("\n"), 1):
        if linha not in OPERACOES:
            return L(f"a linha {numero} é {linha!r}, que não é uma operação",
                f"line {numero} is {linha!r}, which is not an operation")
    return ""


class Agregador:
    """Junta achados repetidos num só, com a contagem.

    Uma estratégia partida falha em quase todos os casos; vinte achados iguais
    escondem o resto do relatório. Fica o primeiro, com quantos houve.
    """

    def __init__(self, report=None) -> None:
        self.primeiro: dict[str, Finding] = {}
        self.vezes: dict[str, int] = {}
        self.report = report
        self.agora: list[Finding] = []

    def add(self, chave: str, achado: Finding) -> None:
        self.primeiro.setdefault(chave, achado)
        self.vezes[chave] = self.vezes.get(chave, 0) + 1
        self.agora.append(achado)

    def caso(self, nome: str, detalhe: str = "") -> None:
        """Fecha um caso: avisa o relatório se passou, e com que achado não.

        É o que o `ft42 project --verbose` mostra a sair, um caso por linha.
        Passa quem não deixou nenhuma falha desde o caso anterior; os avisos
        não chumbam um caso, mas vão com ele.
        """
        pior = max(self.agora, key=lambda f: f.severity, default=None)
        self.agora = []
        case = getattr(self.report, "case", None)
        if case is None:
            return
        passou = pior is None or pior.severity < Severity.FAIL
        case(nome, passou, detalhe if pior is None else pior.title, pior)

    def despejar(self, report) -> None:
        for chave, achado in self.primeiro.items():
            mais = self.vezes[chave] - 1
            if mais:
                achado = dataclasses.replace(
                    achado, title=L(f"{achado.title} (e mais {mais} caso(s))",
                        f"{achado.title} (and {mais} more case(s))"))
            report.add(achado)

    def __bool__(self) -> bool:
        return bool(self.primeiro)


def _faixa(nome: str) -> str:
    """O nome de uma faixa de desempenho, na língua actual."""
    return {
        "excelente": L("excelente", "excellent"),
        "bom": L("bom", "good"),
        "passa": L("passa", "pass"),
        "chumba": L("chumba", "fail"),
    }.get(nome, nome)


def _mostra(args: list[str], quantos: int = 12) -> str:
    texto = " ".join(args[:quantos])
    return texto + (" …" if len(args) > quantos else "")


# ---------------------------------------------------------------------------
#  As partes do verificador
# ---------------------------------------------------------------------------


def _casos_de_correcao() -> list[list[int]]:
    """Casos pequenos à mão e todas as permutações de 3 e de 4."""
    casos: list[list[int]] = [
        [0],
        [2, 1],
        [1, 2],
        [5, 4, 3, 2, 1],
        [1, 5, 2, 4, 3],
        [2, 1, 3, 6, 5, 8],
        [-1, 1, 0],
        [2147483647, -2147483648, 0],
        list(range(10, 0, -1)),
    ]
    casos += [list(p) for p in itertools.permutations((1, 2, 3))]
    casos += [list(p) for p in itertools.permutations((-5, 0, 7, 42))]
    rng = random.Random(42)
    casos += [rng.sample(range(-50, 50), 5) for _ in range(10)]
    return casos


def _ordena(binario: Path, flags: list[str], valores: list[int],
            falhas: Agregador, rotulo: str) -> list[str] | None:
    """Corre um caso válido e verifica-o. Devolve as operações, ou None."""
    ops = _ordena_um(binario, flags, valores, falhas, rotulo)
    falhas.caso(L(f"{rotulo}{len(valores)} número(s)",
        f"{rotulo}{len(valores)} number(s)"),
                L(f"{len(ops)} operações",
                    f"{len(ops)} operations") if ops is not None else "")
    return ops


def _ordena_um(binario: Path, flags: list[str], valores: list[int],
               falhas: Agregador, rotulo: str) -> list[str] | None:
    args = [str(v) for v in valores]
    resultado = correr(binario, flags + args)
    nome = L(f"{rotulo}{len(valores)} número(s)",
        f"{rotulo}{len(valores)} number(s)")
    prova = L("argumentos: ", "arguments: ") + _mostra(flags + args)

    if resultado.crashed or resultado.timed_out:
        falhas.add(f"{rotulo}rebentou", Finding(
            severity=Severity.FAIL,
            title=L(f"{nome}: o programa não terminou bem",
                f"{nome}: the program did not end cleanly"),
            why=resultado.diagnosis,
            fix=L("Corre com `-fsanitize=address -g` para ter a linha.",
                "Run it with `-fsanitize=address -g` to get the line."),
            evidence=prova,
        ))
        return None
    if resultado.status != 0:
        falhas.add(f"{rotulo}status", Finding(
            severity=Severity.FAIL,
            title=L(f"{nome}: saiu com {resultado.status} numa entrada válida",
                f"{nome}: exited with {resultado.status} on a valid input"),
            why=L("Uma entrada válida não é um erro.",
                "A valid input is not an error."),
            fix=L("Se escreveu `Error`, a validação está a recusar uma entrada "
                "boa.",
                "If it wrote `Error`, the validation is rejecting a good input.") if "Error" in resultado.stderr else
                L("Uma entrada válida acaba com código zero.",
                    "A valid input ends with exit code zero."),
            evidence=prova + "\nstderr: " + resultado.stderr.strip()[:200],
        ))
        return None
    porque = formato_valido(resultado.stdout)
    if porque:
        falhas.add(f"{rotulo}formato", Finding(
            severity=Severity.FAIL,
            title=L(f"{nome}: a saída não é só operações",
                f"{nome}: the output is not only operations"),
            why=porque,
            fix=L("O subject pede as operações separadas por `\\n` e mais nada: "
                "sem espaços, sem linhas vazias, sem texto de depuração "
                "(esse vai para o stderr, e só com `--bench`).",
                "The subject asks for the operations separated by `\n` and "
                "nothing else: no spaces, no empty lines, no debug text (that "
                "goes to stderr, and only with `--bench`)."),
            evidence=prova + "\nstdout: " + repr(resultado.stdout[:120]),
        ))
        return None
    operacoes = resultado.stdout.split("\n")[:-1]
    certo, porque = replay(valores, operacoes)
    if not certo:
        falhas.add(L(f"{rotulo}ordena",
            f"{rotulo}sorts"), Finding(
            severity=Severity.FAIL,
            title=L(f"{nome}: as operações não ordenam a pilha",
                f"{nome}: the operations do not sort the stack"),
            why=porque,
            fix=L("Aplica as tuas operações à mão numa entrada pequena e vê "
                "onde divergem.",
                "Apply your operations by hand on a small input and see where "
                "they diverge."),
            evidence=(L(f"{prova}\noperações: {' '.join(operacoes[:20])}"
                      + (" …" if len(operacoes) > 20 else ""),
                f"{prova}\noperations: {' '.join(operacoes[:20])}"
                + (" …" if len(operacoes) > 20 else ""))),
        ))
        return None
    if valores == sorted(valores) and operacoes:
        falhas.add(f"{rotulo}ordenada", Finding(
            severity=Severity.FAIL,
            title=L(f"{nome}: imprimiu operações para uma entrada já ordenada",
                f"{nome}: printed operations for an input already sorted"),
            why=L(f"{len(operacoes)} operação(ões) onde não era preciso nenhuma.",
                f"{len(operacoes)} operation(s) where none was needed."),
            fix=L("Verifica se está ordenada antes de começar a ordenar, em "
                "todas as estratégias.",
                "Check whether it is sorted before you start sorting, in every "
                "strategy."),
            evidence=prova,
        ))
    if resultado.stderr.strip() and "--bench" not in flags:
        falhas.add("stderr", Finding(
            severity=Severity.WARN,
            title=L(f"{nome}: escreveu no stderr sem `--bench`",
                f"{nome}: wrote to stderr without `--bench`"),
            why=f"stderr: {resultado.stderr.strip()[:80]!r}",
            fix=L("O subject: a saída do benchmark «only appear when the flag "
                "is present». Tira o texto de depuração.",
                "The subject: the benchmark output must «only appear when the "
                "flag is present». Remove the debug text."),
            evidence=prova,
        ))
    return operacoes


def _correcao(binario: Path, report) -> bool:
    """Sem flags: todos os casos pequenos e as permutações têm de ordenar."""
    falhas = Agregador(report)
    for valores in _casos_de_correcao():
        _ordena(binario, [], valores, falhas, "")
    falhas.despejar(report)
    return not any(f.severity >= Severity.FAIL
                   for f in falhas.primeiro.values())


def _estrategias(binario: Path, report) -> tuple[bool, dict]:
    """Cada flag tem de ordenar qualquer entrada, de qualquer tamanho.

    O subject: «Any selector flag should work regardless of input size or
    disorder.» Devolve também as operações das amostras aleatórias, por
    tamanho, para a medida de crescimento.
    """
    falhas = Agregador(report)
    medidas: dict[str, dict[int, list[int]]] = {}
    rng = random.Random(7)
    casos: list[list[int]] = [
        [2, 1],
        [3, 2, 1],
        [1, 5, 2, 4, 3],
        list(range(20, 0, -1)),
        list(range(100)),                       # já ordenada
        com_desordem(100, 0.03, 0.08, rng),     # quase ordenada
    ]
    aleatorias = [rng.sample(range(-5000, 5000), n)
                  for n in (100, 100, 500, 500, 1000, 1000)]
    for flag in ESTRATEGIAS:
        for valores in casos + aleatorias:
            ops = _ordena(binario, [flag], valores, falhas, f"{flag}: ")
            if ops is not None \
                    and valores != sorted(valores) \
                    and any(valores is a for a in aleatorias):
                medidas.setdefault(flag, {}).setdefault(
                    len(valores), []).append(len(ops))
    falhas.despejar(report)
    ok = not any(f.severity >= Severity.FAIL for f in falhas.primeiro.values())
    return ok, medidas


#: Quanto as operações podem crescer de 100 para 1000 números, por classe: a
#: razão teórica (100, ~31.6, 15). Os termos de ordem inferior só a baixam,
#: por isso passar dela é sinal; a margem de 1.3 cobre o ruído de duas
#: amostras. De 100 para 500 não chegava: um chunk sort com chunks de largura
#: fixa — O(n²) — dava ×15 contra os ×16.8 permitidos a O(n√n).
CRESCIMENTO = {
    "O(n²)": 100.0,
    "O(n√n)": 10 ** 1.5,
    "O(n log n)": 10 * math.log(1000) / math.log(100),
}
MARGEM = 1.3


def _crescimento(medidas: dict, report) -> None:
    """Um indício, não uma prova: a classe declarada é a cota superior."""
    for flag, classe in ESTRATEGIAS.items():
        if classe is None or flag not in medidas:
            continue
        por_n = medidas[flag]
        if 100 not in por_n or 1000 not in por_n:
            continue
        pequeno, grande = max(por_n[100]), max(por_n[1000])
        if not pequeno:
            continue
        razao = grande / pequeno
        if razao > CRESCIMENTO[classe] * MARGEM:
            report.add(Finding(
                severity=Severity.WARN,
                title=L(f"{flag}: as operações crescem mais depressa do que "
                      f"{classe}",
                    f"{flag}: the operations grow faster than {classe}"),
                why=L(f"De 100 para 1000 números passou de {pequeno} para "
                    f"{grande} operações: ×{razao:.1f}. Para {classe}, "
                    f"esperava-se no máximo ×{CRESCIMENTO[classe]:.1f}.",
                    f"From 100 to 1000 numbers it went from {pequeno} to {grande} "
                    f"operations: ×{razao:.1f}. For {classe}, at most "
                    f"×{CRESCIMENTO[classe]:.1f} was expected."),
                fix=L("O subject: a classe declarada tem de valer no modelo de "
                    "operações do Push_swap. Um chunk sort com um número fixo "
                    "de chunks, por exemplo, é O(n²), não O(n√n): o número de "
                    "chunks tem de crescer com √n.",
                    "The subject: the declared class must hold in the Push_swap "
                    "operation model. A chunk sort with a fixed number of chunks, "
                    "for example, is O(n²), not O(n√n): the number of chunks has "
                    "to grow with √n."),
            ))


def _desempenho(binario: Path, report) -> bool:
    """As faixas da secção «Performance Benchmark», no modo por omissão."""
    ok = True
    contagens: dict[int, list[int]] = {}
    falhas = Agregador(report)
    #: Sementes fixas, para o resultado ser reproduzível — uma falha que não se
    #: repete não se corrige.
    for semente in range(AMOSTRAS):
        rng = random.Random(1000 + semente)
        for valores in (rng.sample(range(-1000, 1000), 100),
                        rng.sample(range(-100000, 100000), 500)):
            ops = _ordena(binario, [], valores, falhas, "")
            if ops is None:
                ok = False
                continue
            contagens.setdefault(len(valores), []).append(len(ops))
    falhas.despejar(report)

    for tamanho in sorted(contagens):
        medidas = sorted(contagens[tamanho])
        pior = medidas[-1]
        faixa, alvo = nota(tamanho, pior)
        limites = " · ".join(f"< {lim} {_faixa(nome)}"
                             for lim, nome in FAIXAS[tamanho])
        resumo = (L(f"{len(medidas)} amostras: melhor {medidas[0]}, mediana "
                  f"{medidas[len(medidas) // 2]}, pior {pior}.\n"
                  f"Faixas do subject: {limites}.",
            f"{len(medidas)} samples: best {medidas[0]}, median "
            f"{medidas[len(medidas) // 2]}, worst {pior}.\n"
            f"Subject bands: {limites}."))
        if faixa == "excelente":
            report.add(Finding(
                severity=Severity.HINT,
                title=L(f"{tamanho} números: {pior} operações — excelente",
                    f"{tamanho} numbers: {pior} operations — excellent"),
                fault=Fault.UNKNOWN,
                why=resumo,
            ))
            continue
        falta = L(f"Precisas de {pior - alvo + 1} operações a menos para a " \
                f"faixa de cima (< {alvo}). ",
            f"You need {pior - alvo + 1} fewer operations for the band "
            f"above (< {alvo}). ") if alvo else ""
        if faixa == "chumba":
            ok = False
            report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{tamanho} números: {pior} operações — acima do mínimo",
                    f"{tamanho} numbers: {pior} operations — above the minimum"),
                why=resumo,
                fix=L(falta + "Abaixo de «passa» o projeto não é validado.",
                    falta + "Above «pass» the project is not validated."),
            ))
            continue
        report.add(Finding(
            severity=Severity.WARN,
            title=L(f"{tamanho} números: {pior} operações — {faixa}",
                f"{tamanho} numbers: {pior} operations — "
                f"{_faixa(faixa)}"),
            why=resumo,
            fix=L(falta + "Valida, mas o bónus só é avaliado com a parte "
                "obrigatória perfeita, e o subject diz que isso inclui "
                "«validating all benchmarks without exception».",
                falta + "It validates, but the bonus is only graded with a "
                "perfect mandatory part, and the subject says that includes "
                "«validating all benchmarks without exception»."),
        ))
    return ok


def _bench(binario: Path, report) -> bool:
    """O `--bench`: tudo no stderr, e cada número tem de bater certo."""
    falhas = Agregador(report)
    rng = random.Random(99)
    valores = rng.sample(range(-500, 500), 100)
    esperada = desordem(valores) * 100
    args = [str(v) for v in valores]

    def ver(flags: list[str], classe_exigida: str | None,
            alternativa: str | None = None) -> None:
        rotulo = " ".join(flags)
        resultado = correr(binario, flags + args)
        prova = L("argumentos: ", "arguments: ") + f"{rotulo} {_mostra(args, 6)}\nstderr:\n" \
                + resultado.stderr.strip()[:400]
        if not resultado.ok:
            falhas.add(f"{rotulo}falhou", Finding(
                severity=Severity.FAIL,
                title=L(f"`{rotulo}` não correu numa entrada válida",
                    f"`{rotulo}` did not run on a valid input"),
                why=resultado.diagnosis if resultado.signal_name else
                    L(f"saiu com {resultado.status}",
                        f"exited with {resultado.status}"),
                fix=L("O `--bench` junta-se a qualquer estratégia.",
                    "`--bench` combines with any strategy."),
                evidence=prova,
            ))
            return
        operacoes = resultado.stdout.split("\n")[:-1] \
            if not formato_valido(resultado.stdout) else []
        if formato_valido(resultado.stdout) or not replay(valores,
                                                          operacoes)[0]:
            falhas.add(f"{rotulo}stdout", Finding(
                severity=Severity.FAIL,
                title=L(f"`{rotulo}`: o stdout deixou de ser a lista de "
                      "operações que ordena",
                    f"`{rotulo}`: stdout is no longer the list of operations that sorts"),
                why=formato_valido(resultado.stdout)
                    or L("as operações não ordenam",
                        "the operations do not sort"),
                fix=L("O subject: com `--bench`, as operações continuam no "
                    "stdout e o benchmark vai **só** para o stderr.",
                    "The subject: with `--bench`, the operations stay on stdout "
                    "and the benchmark goes **only** to stderr."),
                evidence=prova,
            ))
            return
        if not resultado.stderr.strip():
            falhas.add("vazio", Finding(
                severity=Severity.FAIL,
                title=L(f"`{rotulo}`: o stderr está vazio",
                    f"`{rotulo}`: stderr is empty"),
                why=L("O `--bench` tem de mostrar a desordem, a estratégia, o "
                    "total e a contagem de cada operação, no stderr.",
                    "`--bench` must show the disorder, the strategy, the total "
                    "and the count of each operation, on stderr."),
                fix=L("Escreve o benchmark com `write(2, …)`.",
                    "Write the benchmark with `write(2, …)`."),
                evidence=prova,
            ))
            return
        bench = ler_bench(resultado.stderr)

        if bench.desordem is None:
            falhas.add("desordem?", Finding(
                severity=Severity.WARN,
                title=L("`--bench`: não encontrei a desordem em percentagem",
                    "`--bench`: I did not find the disorder as a percentage"),
                why=L("O subject pede «the computed disorder (% with two "
                    "decimals)».",
                    "The subject asks for «the computed disorder (% with two "
                    "decimals)»."),
                fix=L(f"Para esta entrada seria {esperada:.2f}%.",
                    f"For this input it would be {esperada:.2f}%."),
                evidence=prova,
            ))
        elif abs(bench.desordem - esperada) > 0.01 + 1e-9:
            falhas.add("desordem", Finding(
                severity=Severity.FAIL,
                title=L(f"`--bench`: desordem {bench.desordem}% — devia ser "
                      f"{esperada:.2f}%",
                    f"`--bench`: disorder {bench.desordem}% — should be "
                    f"{esperada:.2f}%"),
                why=L("A desordem é a fracção de pares (i, j), com i acima de "
                    "j, em que a[i] > a[j]. Tem de se medir antes de qualquer "
                    "operação.",
                    "The disorder is the fraction of pairs (i, j), with i above j, "
                    "where a[i] > a[j]. It must be measured before any operation."),
                fix=L("Confere se a medes antes de ordenar, se contas os pares "
                    "com o topo da pilha como o primeiro argumento, e se a "
                    "divisão é feita em vírgula flutuante.",
                    "Check that you measure it before sorting, that you count pairs "
                    "with the top of the stack as the first element, and that the "
                    "division is done in floating point."),
                evidence=prova,
            ))
        elif not bench.duas_casas:
            falhas.add("casas", Finding(
                severity=Severity.WARN,
                title=L("`--bench`: a desordem não tem duas casas decimais",
                    "`--bench`: the disorder does not have two decimals"),
                why=L(f"Mostrou {bench.desordem}%; o subject pede «% with two "
                    "decimals».",
                    f"It showed {bench.desordem}%; the subject asks for «% with two "
                    "decimals»."),
                fix=L(f"Neste caso: {esperada:.2f}%.",
                    f"In this case: {esperada:.2f}%."),
                evidence=prova,
            ))

        aceites = {c for c in (classe_exigida, alternativa) if c}
        if not bench.classes:
            falhas.add("classe?", Finding(
                severity=Severity.WARN,
                title=L("`--bench`: não encontrei a classe de complexidade",
                    "`--bench`: I did not find the complexity class"),
                why=L("O subject pede «the name of the strategy used and its "
                    "theoretical complexity class».",
                    "The subject asks for «the name of the strategy used and its "
                    "theoretical complexity class»."),
                fix=L("Escreve-a como `O(n^2)`, `O(n√n)` ou `O(n log n)`.",
                    "Write it as `O(n^2)`, `O(n√n)` or `O(n log n)`."),
                evidence=prova,
            ))
        elif aceites and not (bench.classes & aceites):
            falhas.add(f"{rotulo}classe", Finding(
                severity=Severity.WARN,
                title=L(f"`{rotulo}`: o bench diz "
                      f"{', '.join(sorted(bench.classes))}, esperava "
                      f"{' ou '.join(sorted(aceites))}",
                    f"`{rotulo}`: the bench says "
                    f"{', '.join(sorted(bench.classes))}, expected "
                    f"{' or '.join(sorted(aceites))}"),
                why=L("A classe mostrada é a da estratégia que correu.",
                    "The class shown is the one of the strategy that ran.")
                    if classe_exigida in ESTRATEGIAS.values() else
                    L("Com a desordem desta entrada, o modo adaptativo tem de "
                    "usar um método desta classe.",
                        "With this input's disorder, adaptive mode must use a "
                        "method of this class."),
                fix=L("Confere a ligação entre a flag (ou a desordem) e o "
                    "algoritmo que corre de facto.",
                    "Check the link between the flag (or the disorder) and the "
                    "algorithm that actually runs."),
                evidence=prova,
            ))

        if bench.total is None:
            falhas.add("total?", Finding(
                severity=Severity.WARN,
                title=L("`--bench`: não encontrei o total de operações",
                    "`--bench`: I did not find the total number of operations"),
                why=L("O subject pede «the total number of operations».",
                    "The subject asks for «the total number of operations»."),
                fix=L("Uma linha com a palavra `total` e o número.",
                    "A line with the word `total` and the number."),
                evidence=prova,
            ))
        elif bench.total != len(operacoes):
            falhas.add("total", Finding(
                severity=Severity.FAIL,
                title=L(f"`{rotulo}`: o bench diz {bench.total} operações, o "
                      f"stdout tem {len(operacoes)}",
                    f"`{rotulo}`: the bench says {bench.total} operations, "
                    f"stdout has {len(operacoes)}"),
                why=L("O total tem de ser o das operações que imprimiste.",
                    "The total must be the one of the operations you printed."),
                fix=L("Conta as operações no mesmo sítio onde as escreves, "
                    "depois de qualquer optimização da lista.",
                    "Count the operations in the same place you write them, after "
                    "any optimisation of the list."),
                evidence=prova,
            ))

        faltam = [op for op in ORDEM if op not in bench.contagens]
        if faltam:
            falhas.add("ops?", Finding(
                severity=Severity.WARN,
                title=L("`--bench`: falta a contagem de " + ", ".join(faltam),
                    "`--bench`: missing the count of " + ", ".join(faltam)),
                why=L("O subject pede a contagem de cada uma das onze "
                    "operações, mesmo as que ficam a zero.",
                    "The subject asks for the count of each of the eleven "
                    "operations, even the ones that stay at zero."),
                fix=L("Escreve cada uma como `nome: número`.",
                    "Write each one as `name: number`."),
                evidence=prova,
            ))
        erradas = [L(f"{op}: disse {bench.contagens[op]}, são "
                   f"{operacoes.count(op)}",
            f"{op}: said {bench.contagens[op]}, there are "
            f"{operacoes.count(op)}")
                   for op in ORDEM if op in bench.contagens
                   and bench.contagens[op] != operacoes.count(op)]
        if erradas:
            falhas.add(f"{rotulo}ops", Finding(
                severity=Severity.FAIL,
                title=L(f"`{rotulo}`: a contagem por operação não bate com o "
                      "stdout",
                    f"`{rotulo}`: the per-operation count does not match stdout"),
                why="\n".join(erradas),
                fix=L("Conta cada operação quando a imprimes.",
                    "Count each operation when you print it."),
                evidence=prova,
            ))

    def ver_caso(flags: list[str], *classes) -> None:
        ver(flags, *classes)
        falhas.caso("bench: " + " ".join(flags),
                    L("desordem", "disorder") + f" {esperada:.2f}%")

    for flag, classe in ESTRATEGIAS.items():
        if classe:
            ver_caso([flag, "--bench"], classe)
    #  Por omissão é o adaptativo. A classe pode ser a do regime em que caiu.
    ver_caso(["--bench"], regime(esperada / 100), "O(n log n)")

    #  O modo adaptativo, nos três regimes de desordem.
    rng = random.Random(2024)
    for minimo, maximo in ((0.05, 0.15), (0.28, 0.42), (0.6, 0.85)):
        valores = com_desordem(100, minimo, maximo, rng)
        esperada = desordem(valores) * 100
        args = [str(v) for v in valores]
        ver_caso(["--adaptive", "--bench"], regime(esperada / 100))

    falhas.despejar(report)
    return not any(f.severity >= Severity.FAIL
                   for f in falhas.primeiro.values())


def _erros(binario: Path, report) -> bool:
    """Entrada inválida: `Error` e `\\n` no stderr, stdout vazio."""
    ok = True
    falhas = Agregador(report)
    invalidas = [
        (["abc"], L("não é número",
            "not a number")),
        (["1", "abc"], L("um argumento não numérico",
            "a non-numeric argument")),
        (["1", "1"], L("duplicado", "duplicate")),
        (["3", "2", "1", "3"], L("duplicado mais à frente",
            "duplicate further along")),
        (["2147483648"], L("acima do INT_MAX",
            "above INT_MAX")),
        (["-2147483649"], L("abaixo do INT_MIN",
            "below INT_MIN")),
        (["99999999999999999999"], L("muito acima do long",
            "far above long")),
        (["+"], L("só o sinal",
            "only the sign")),
        (["-"], L("só o sinal negativo",
            "only the minus sign")),
        (["1x"], L("número com letra no fim",
            "number with a letter at the end")),
        (["1", "2-"], L("sinal no fim", "sign at the end")),
        ([""], L("argumento vazio", "empty argument")),
        (["--simple", "3", "2", "3"], L("duplicado com --simple (do subject)",
            "duplicate with --simple (from the subject)")),
        (["--adaptive", "0", "one", "2", "3"],
         L("não-número com --adaptive (do subject)",
             "non-number with --adaptive (from the subject)")),
        (["--bench", "1", "x"], L("não-número com --bench",
            "non-number with --bench")),
        (["--qualquer", "1", "2"], L("flag que não existe",
            "a flag that does not exist")),
    ]
    for args, nome in invalidas:
        ok = _um_erro(binario, args, nome, falhas) and ok
        falhas.caso(L("erro: ", "error: ") + nome, "Error")
    falhas.despejar(report)

    for args, nome in (([], L("sem argumentos",
        "no arguments")),):
        resultado = correr(binario, args)
        if resultado.stdout or resultado.stderr.strip() or not resultado.ok:
            report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{nome}: escreveu algo ou não saiu bem",
                    f"{nome}: wrote something or did not exit cleanly"),
                why=L(f"stdout: {resultado.stdout.strip()[:40]!r}, "
                    f"stderr: {resultado.stderr.strip()[:40]!r}, "
                    f"código {resultado.status}",
                    f"stdout: {resultado.stdout.strip()[:40]!r}, "
                    f"stderr: {resultado.stderr.strip()[:40]!r}, "
                    f"code {resultado.status}"),
                fix=L("Sem argumentos, o programa não escreve nada e devolve "
                    "o prompt.",
                    "With no arguments, the program writes nothing and gives the "
                    "prompt back."),
            ))
            ok = False
        caso = getattr(report, "case", None)
        if caso is not None:
            caso(nome, ok, L("(nada)",
                "(nothing)"))
    return ok


def _um_erro(binario: Path, args: list[str], nome: str,
             falhas: Agregador) -> bool:
    """Uma entrada inválida. Devolve se correu como o subject pede."""
    ok = True
    resultado = correr(binario, args)
    prova = L("argumentos: ", "arguments: ") + " ".join(f'"{a}"' for a in args)
    if resultado.crashed or resultado.timed_out:
        falhas.add("rebentou", Finding(
            severity=Severity.FAIL,
            title=L(f"entrada inválida ({nome}): rebentou",
                f"invalid input ({nome}): crashed"),
            why=resultado.diagnosis,
            fix=L("Valida a entrada antes de a usar.",
                "Validate the input before using it."),
            evidence=prova,
        ))
        return False
    if "Error\n" not in resultado.stderr:
        falhas.add("sem-error", Finding(
            severity=Severity.FAIL,
            title=L(f"entrada inválida ({nome}): sem `Error` no stderr",
                f"invalid input ({nome}): no `Error` on stderr"),
            why=f"stdout: {resultado.stdout.strip()[:60]!r}, "
                f"stderr: {resultado.stderr.strip()[:60]!r}",
            fix=L("O subject pede `Error` seguido de `\\n`, **no stderr**.",
                "The subject asks for `Error` followed by `\n`, **on stderr**."),
            evidence=prova,
        ))
        ok = False
    if resultado.stdout.strip():
        falhas.add("stdout", Finding(
            severity=Severity.FAIL,
            title=L(f"entrada inválida ({nome}): escreveu no stdout",
                f"invalid input ({nome}): wrote to stdout"),
            why=L("Imprimiu: ", "It printed: ") + f"{resultado.stdout.strip()[:60]!r}",
            fix=L("Numa entrada inválida não há operações: valida tudo "
                "antes de ordenar.",
                "An invalid input has no operations: validate everything before "
                "sorting."),
            evidence=prova,
        ))
        ok = False
    if resultado.status == 0:
        falhas.add("zero", Finding(
            severity=Severity.WARN,
            title=L(f"entrada inválida ({nome}): saiu com zero",
                f"invalid input ({nome}): exited with zero"),
            why=L("O subject não fixa o código de saída de um erro, mas um "
                "zero diz a quem te chama que correu bem.",
                "The subject does not fix the exit code of an error, but a zero "
                "tells whoever called you that it went well."),
            fix=L("`exit(1)` depois do `Error`.",
                "`exit(1)` after the `Error`."),
            evidence=prova,
        ))
    return ok


def _readme(pasta: Path, report) -> None:
    """O que o subject pede ao README além da primeira linha (essa é do
    núcleo): as três secções, a explicação dos algoritmos, os dois logins."""
    readme = pasta / "README.md"
    if not readme.is_file():
        return
    texto = readme.read_text(errors="replace")
    titulos = " ".join(re.findall(r"^#+\s*(.+)$", texto, re.MULTILINE)).lower()
    faltam = [s for s in ("Description", "Instructions", "Resources")
              if s.lower() not in titulos]
    if faltam:
        report.add(Finding(
            severity=Severity.WARN,
            title=L("README.md sem a(s) secção(ões) " + ", ".join(faltam),
                "README.md without the section(s) " + ", ".join(faltam)),
            why=L("O subject exige «Description», «Instructions» e «Resources» "
                "(com o uso de IA descrito).",
                "The subject requires «Description», «Instructions» and "
                "«Resources» (with the use of AI described)."),
            fix=L("Acrescenta um título `## …` para cada uma.",
                "Add a `## …` heading for each one."),
        ))
    minusculas = texto.lower()
    if not ("disorder" in minusculas or "desordem" in minusculas) \
            or "threshold" not in minusculas and "limiar" not in minusculas:
        report.add(Finding(
            severity=Severity.WARN,
            title=L("README.md: não encontrei a justificação dos limiares do "
                  "adaptativo",
                "README.md: I did not find the reasoning for the adaptive "
                "thresholds"),
            why=L("O subject pede, no repositório, a razão dos limiares, as "
                "técnicas de cada regime e um argumento de complexidade.",
                "The subject asks, in the repository, for the reason for the "
                "thresholds, the techniques of each regime and a complexity "
                "argument."),
            fix=L("Uma secção sobre a desordem, os limiares (0.2 e 0.5) e o "
                "custo de cada regime em operações.",
                "A section on the disorder, the thresholds (0.2 and 0.5) and the "
                "cost of each regime in operations."),
        ))
    primeira = next((l for l in texto.splitlines() if l.strip()), "")
    m = re.search(r"\bby\b(.+)", primeira)
    if m:
        logins = [x for x in re.split(r"[,\s]+|\band\b",
                                      m.group(1).strip(" *_.")) if x]
        if len(logins) < 2:
            report.add(Finding(
                severity=Severity.WARN,
                title=L("README.md: a primeira linha tem um só login",
                    "README.md: the first line has only one login"),
                why=L("O push_swap é feito por exactamente dois alunos, e o "
                    "subject pede os dois logins no repositório.",
                    "Push_swap is done by exactly two students, and the subject asks "
                    "for both logins in the repository."),
                fix="*This project has been created as part of the 42 "
                    "curriculum by login1, login2.*",
            ))
    if "ai" not in re.findall(r"\b[a-z]+\b", minusculas) \
            and "ia" not in re.findall(r"\b[a-z]+\b", minusculas):
        report.add(Finding(
            severity=Severity.WARN,
            title=L("README.md: não diz como a IA foi usada",
                "README.md: does not say how AI was used"),
            why=L("O subject pede, em «Resources», para que tarefas e em que "
                "partes do projeto se usou IA.",
                "The subject asks, in «Resources», for which tasks and in which "
                "parts of the project AI was used."),
            fix=L("Uma frase basta, mesmo que seja «não foi usada».",
                "One sentence is enough, even if it is «it was not used»."),
        ))


def _checker(checker: Path, push_swap: Path, report) -> bool:
    """O bónus: o `checker` lê operações do stdin e diz OK ou KO.

    O oráculo é o mesmo `replay`: para qualquer sequência, a resposta certa é
    a que a simulação dá.
    """
    falhas = Agregador(report)

    def caso(args: list[str], entrada: str, esperado: str, nome: str) -> None:
        um_caso(args, entrada, esperado, nome)
        falhas.caso(f"checker: {nome}", esperado or L("(nada)",
            "(nothing)"))

    def um_caso(args: list[str], entrada: str, esperado: str,
                nome: str) -> None:
        resultado = correr(checker, args, stdin=entrada)
        prova = (L("argumentos: ", "arguments: ") + f"{_mostra(args, 8)}\nstdin: "
                 f"{entrada[:80]!r}\nstdout: {resultado.stdout[:40]!r}  "
                 f"stderr: {resultado.stderr[:40]!r}")
        if resultado.crashed or resultado.timed_out:
            falhas.add("rebentou", Finding(
                severity=Severity.FAIL,
                title=L(f"checker ({nome}): não terminou bem",
                    f"checker ({nome}): did not end cleanly"),
                why=resultado.diagnosis,
                fix=L("Um stdin que acaba sem mais nada é o fim das "
                    "instruções: o `read` devolve 0.",
                    "A stdin that ends with nothing more is the end of the "
                    "instructions: `read` returns 0."),
                evidence=prova,
            ))
            return
        if esperado == "Error":
            if "Error\n" not in resultado.stderr or resultado.stdout.strip():
                falhas.add(f"erro-{nome}", Finding(
                    severity=Severity.FAIL,
                    title=L(f"checker ({nome}): devia ser `Error` no stderr",
                        f"checker ({nome}): should be `Error` on stderr"),
                    why=L("Nem OK nem KO: argumentos inválidos ou uma "
                        "instrução que não existe são erro.",
                        "Neither OK nor KO: invalid arguments or an instruction that "
                        "does not exist are an error."),
                    fix=L("Valida os argumentos antes de ler o stdin, e cada "
                        "linha tem de ser exactamente uma das onze "
                        "operações.",
                        "Validate the arguments before reading stdin, and each line "
                        "must be exactly one of the eleven operations."),
                    evidence=prova,
                ))
            return
        if esperado == "":
            if resultado.stdout or resultado.stderr.strip():
                falhas.add("vazio", Finding(
                    severity=Severity.FAIL,
                    title=L(f"checker ({nome}): devia não mostrar nada",
                        f"checker ({nome}): should show nothing"),
                    why=L("O subject: «If no argument is given, it stops and "
                        "displays nothing.»",
                        "The subject: «If no argument is given, it stops and displays "
                        "nothing.»"),
                    fix=L("Sem argumentos, sai antes de ler o stdin.",
                        "With no arguments, exit before reading stdin."),
                    evidence=prova,
                ))
            return
        if resultado.stdout != esperado + "\n":
            falhas.add(f"okko-{esperado}", Finding(
                severity=Severity.FAIL,
                title=L(f"checker ({nome}): esperava {esperado}",
                    f"checker ({nome}): expected {esperado}"),
                why=L("A resposta certa vem de aplicar as operações à pilha.",
                    "The right answer comes from applying the operations to the stack."),
                fix=L("`OK` só com A ordenada **e** B vazia; `KO` em todos os "
                    "outros casos. Seguidos de `\\n`, no stdout.",
                    "`OK` only with A sorted **and** B empty; `KO` in every other "
                    "case. Followed by `\n`, on stdout."),
                evidence=prova,
            ))

    #  Os exemplos do subject.
    caso(["3", "2", "1", "0"], "rra\npb\nsa\nrra\npa\n", "OK", L("exemplo OK", "OK example"))
    caso(["3", "2", "1", "0"], "sa\nrra\npb\n", "KO", L("exemplo KO", "KO example"))
    caso(["3", "2", "one", "0"], "", "Error", L("não-número",
        "non-number"))
    caso(["", "1"], "", "Error", L("argumento vazio", "empty argument"))
    caso([], "", "", L("sem argumentos",
        "no arguments"))

    #  Erros que o subject enumera.
    caso(["1", "1"], "", "Error", L("duplicado", "duplicate"))
    caso(["2147483648"], "", "Error", L("acima do INT_MAX",
        "above INT_MAX"))
    caso(["2", "1"], "xx\n", "Error", L("instrução que não existe",
        "an instruction that does not exist"))
    caso(["2", "1"], "sa \n", "Error", L("instrução com espaço",
        "an instruction with a space"))
    caso(["2", "1"], "SA\n", "Error", L("instrução em maiúsculas",
        "an instruction in capitals"))

    #  Casos de fronteira com resposta certa.
    caso(["1", "2", "3"], "", "OK", L("já ordenada, sem instruções",
        "already sorted, no instructions"))
    caso(["2", "1"], "", "KO", L("desordenada, sem instruções",
        "unsorted, no instructions"))
    caso(["1", "2", "3"], "pb\n", "KO", L("B não vazia",
        "B not empty"))
    caso(["1", "2"], "pb\npa\n", "OK", "pb pa")

    #  Sequências ao acaso: a resposta é a que a simulação der.
    rng = random.Random(5)
    for _ in range(15):
        valores = rng.sample(range(-20, 20), rng.randint(2, 6))
        ops = [rng.choice(ORDEM) for _ in range(rng.randint(0, 10))]
        certo, _ = replay(valores, ops)
        caso([str(v) for v in valores], "".join(o + "\n" for o in ops),
             "OK" if certo else "KO", L("sequência aleatória",
                 "random sequence"))

    #  O par push_swap → checker, como na avaliação.
    valores = random.Random(11).sample(range(-1000, 1000), 100)
    args = [str(v) for v in valores]
    saida = correr(push_swap, args).stdout
    if not formato_valido(saida) and replay(valores, saida.split())[0]:
        caso(args, saida, "OK", L("saída do push_swap, 100 números",
            "push_swap output, 100 numbers"))
        linhas = saida.split("\n")[:-1]
        if linhas:
            cortada = "".join(o + "\n" for o in linhas[:-1])
            caso(args, cortada, "OK" if replay(valores, linhas[:-1])[0]
                 else "KO", L("saída do push_swap sem a última",
                     "push_swap output without the last one"))

    falhas.despejar(report)
    return not falhas


# ---------------------------------------------------------------------------
#  Ponto de entrada
# ---------------------------------------------------------------------------


def verificar(binario: Path, report) -> bool:
    """Corre tudo e acrescenta os achados ao relatório."""
    ok = _correcao(binario, report)
    certo, medidas = _estrategias(binario, report)
    ok = certo and ok
    _crescimento(medidas, report)
    ok = _desempenho(binario, report) and ok
    ok = _bench(binario, report) and ok
    ok = _erros(binario, report) and ok
    _readme(binario.parent, report)

    checker = binario.parent / "checker"
    if checker.is_file() and checker.stat().st_mode & 0o111:
        if _checker(checker, binario, report):
            report.add(Finding(
                severity=Severity.HINT,
                title=L("bónus: o checker respondeu certo em todos os casos",
                    "bonus: the checker answered right in every case"),
                fault=Fault.UNKNOWN,
                why=L("Exemplos do subject, erros, fronteiras, 15 sequências "
                    "ao acaso contra a simulação, e o par push_swap → "
                    "checker.",
                    "Subject examples, errors, edge cases, 15 random sequences "
                    "against the simulation, and the push_swap → checker pair."),
            ))
        else:
            ok = False
    return ok
