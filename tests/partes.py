"""The suite in parts, for CI, and the check that no test was lost on the way.

    python3 tests/partes.py corre --sitio 3.10 --parte 2 --partes 5 --registo r.json
    python3 tests/partes.py confere --sitio 3.10 --partes 5 r1.json r2.json ...
    python3 tests/partes.py saltos --sitio native r.json
    python3 tests/partes.py compara a1.json a2.json ...

Nothing here is active in a plain `pytest`, which runs everything. What comes
after `--` goes to pytest as it is. Without `--parte`, `corre` runs all it
finds and only writes down what happened.

`confere` does not trust the parts: it asks a pytest without this plugin which
tests there are. It is red if one is missing or ran twice, if a part is
missing, did not finish or failed, and if a test skipped itself for a reason
that is not in `saltos_ci.py`.

`confere` and `saltos` also publish, as annotations, the list of what ran: the
log and the records need an account, and annotations do not. `compara` reads
them back, as the API gives them, and says what differs from the tests here.
"""

from __future__ import annotations

import argparse
import base64
import json
import lzma
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

TESTES = Path(__file__).resolve().parent
RAIZ = TESTES.parent
sys.path.insert(0, str(TESTES))

from saltos_ci import SALTOS, nativos, permitido, so_cada_um  # noqa: E402

#: These measure time, or take the machine for themselves: they are a part of
#: their own. Each expression has to find something, or a test that changed
#: its name would go back to the others without anyone noticing.
SOZINHOS = (
    r"/test_codexion_inception\.py::\w*codexion",
    r"::test_a_fase_de_memoria_nao_recompila",
    r"::test_doctor_ci_valida",
)
SOS = "sozinhos"


def sozinho(nome: str) -> bool:
    return any(re.search(p, nome) for p in SOZINHOS)


def reparte(nomes: list[str], partes: int) -> dict[str, set[str]]:
    """Which tests each part runs. By name, and not by the order they are
    found in, so that two machines always divide in the same way."""
    resto = sorted(n for n in nomes if not sozinho(n))
    return {SOS: {n for n in nomes if sozinho(n)},
            **{str(i + 1): set(resto[i::partes]) for i in range(partes)}}


# ---------------------------------------------------------------------------
#  Running one part
# ---------------------------------------------------------------------------


class Parte:
    """The pytest plugin: picks the tests, and writes down what happened."""

    def __init__(self, sitio: str, parte: str | None, partes: int,
                 registo: Path) -> None:
        self.parte, self.partes, self.registo = parte, partes, registo
        self.dados = {"sitio": sitio, "parte": parte, "acabou": False,
                      "codigo": None, "todos": [], "escolhidos": [],
                      "correram": [], "saltos": []}

    def _escreve(self) -> None:
        self.registo.write_text(json.dumps(self.dados, ensure_ascii=False))

    def _salto(self, nome: str, longrepr) -> None:
        #: The file of the test, and not the one where the skip is raised, which
        #: may be a helper: it is the test that has to run somewhere else.
        self.dados["saltos"].append(
            {"nome": nome, "ficheiro": Path(nome.split("::")[0]).name,
             "razao": longrepr[2].removeprefix("Skipped: ")})

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, config, items) -> None:
        self.dados["todos"] = [i.nodeid for i in items]
        if self.parte is not None:
            meus = reparte(self.dados["todos"], self.partes)[self.parte]
            fora = [i for i in items if i.nodeid not in meus]
            items[:] = [i for i in items if i.nodeid in meus]
            config.hook.pytest_deselected(items=fora)
        self.dados["escolhidos"] = [i.nodeid for i in items]
        #: Already on disk, as not finished: a part cut in the middle shows.
        self._escreve()

    def pytest_collectreport(self, report) -> None:
        if report.skipped:
            self._salto(report.nodeid, report.longrepr)

    def pytest_runtest_logreport(self, report) -> None:
        if report.skipped:
            if isinstance(report.longrepr, tuple):
                self._salto(report.nodeid, report.longrepr)
            else:   # an xfail: a failure somebody decided not to see
                self.dados["saltos"].append(
                    {"nome": report.nodeid, "razao": "xfail",
                     "ficheiro": Path(report.nodeid.split("::")[0]).name})
        if report.when == "teardown":
            self.dados["correram"].append(report.nodeid)

    def pytest_sessionfinish(self, exitstatus) -> None:
        self.dados["codigo"] = int(exitstatus)
        #: 0 and 1 got to the end; 2 to 5 are a stop, an error, or no tests.
        self.dados["acabou"] = int(exitstatus) in (0, 1)
        self._escreve()


def corre(a: argparse.Namespace) -> int:
    #: As `python3 -m pytest` does, or a test could find another path.
    sys.path[0:0] = [str(Path.cwd())]
    #: ci.yml and release.yml build the binaries, and run the same tests.
    resto = a.resto or (nativos() if a.sitio == "native" else [])
    #: `-rs` alone would take the failures out of the summary CI reads.
    return int(pytest.main(["-rsfE", *resto],
                           plugins=[Parte(a.sitio, a.parte, a.partes,
                                          a.registo)]))


# ---------------------------------------------------------------------------
#  Checking them all
# ---------------------------------------------------------------------------


def existem(*args: str) -> list[str]:
    """The tests there are, said by a pytest that knows nothing of parts."""
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-o", "addopts=", "-q",
         "--collect-only", *args],
        cwd=RAIZ, capture_output=True, text=True)
    nomes = [x for x in r.stdout.splitlines() if "::" in x]
    dito = re.search(r"^(\d+) tests? collected", r.stdout, re.M)
    if r.returncode or not dito or int(dito[1]) != len(nomes):
        raise SystemExit(f"--collect-only failed:\n{r.stdout[-2000:]}"
                         f"{r.stderr[-2000:]}")
    return nomes


def _alguns(nomes) -> str:
    nomes = sorted(nomes)
    return f"{len(nomes)}: " + ", ".join(nomes[:5]) + (
        ", ..." if len(nomes) > 5 else "")


def queixas_das_partes(ha: list[str], registos: list[dict], sitio: str,
                       partes: int) -> list[str]:
    q = []
    esperadas = [SOS, *(str(i + 1) for i in range(partes))]
    vieram = Counter(r["parte"] for r in registos)
    for p in esperadas:
        if vieram[p] != 1:
            q.append(f"part {p}: {vieram[p]} records, and it had to be 1")
    q += [f"part {p}: nobody asked for it" for p in vieram
          if p not in esperadas]
    for r in registos:
        nome = f"part {r['parte']}"
        if r["sitio"] != sitio:
            q.append(f"{nome}: it is from {r['sitio']}, not {sitio}")
        if not r["acabou"]:
            q.append(f"{nome}: it did not finish")
        elif r["codigo"]:
            q.append(f"{nome}: tests failed")
        if set(r["todos"]) != set(ha):
            q.append(f"{nome}: it found other tests, "
                     + _alguns(set(r["todos"]) ^ set(ha)))
    correram = Counter(n for r in registos for n in r["correram"])
    if falta := set(ha) - correram.keys():
        q.append(f"ran nowhere, {_alguns(falta)}")
    if repetidos := [n for n, v in correram.items() if v > 1]:
        q.append(f"ran more than once, {_alguns(repetidos)}")
    if a_mais := correram.keys() - set(ha):
        q.append(f"ran and do not exist, {_alguns(a_mais)}")
    q += [f"no test matches {p!r}, in SOZINHOS" for p in SOZINHOS
          if not any(re.search(p, n) for n in ha)]
    return q


def queixas_dos_saltos(registos: list[dict], sitio: str) -> list[str]:
    """And prints them all, with the reason why each one is accepted."""
    vistos = Counter((s["ficheiro"], s["razao"])
                     for r in registos for s in r["saltos"])
    q = []
    print(f"{sum(vistos.values())} skips in {sitio}:")
    for (ficheiro, razao), n in sorted(vistos.items()):
        s = permitido(sitio, ficheiro, razao)
        print(f"  {n:4} {ficheiro}: {razao}\n       "
              + (f"accepted: {s.porque}" if s else "NEW"))
        if s is None:
            q.append(f"new skip, {n} times: {ficheiro}: {razao}")
    for s in SALTOS:
        if sitio in s.sitios and (s.ficheiro, s.razao) not in vistos:
            print(f"     0 {s.ficheiro}: {s.razao}\n"
                  "       accepted, and did not happen: it may leave the list")
    return q


# ---------------------------------------------------------------------------
#  The list of what ran, where anyone can read it
# ---------------------------------------------------------------------------

#: GitHub cuts an annotation at 4096 letters and keeps ten of a kind per step:
#: ten notices, and then ten warnings.
LETRAS, AVISOS = 3900, 20
MARCA = "ran"


def funcoes(nomes) -> Counter:
    """How many times each function. Without what is in brackets, which
    another version of pytest writes in another way. So one case swapped for
    another, in the same function, does not show: only their number does."""
    return Counter(n.split("[")[0] for n in nomes)


def avisos(registos: list[dict], sitio: str) -> list[str]:
    por_ficheiro: dict[str, dict[str, int]] = {}
    for nome, n in sorted(funcoes(
            x for r in registos for x in r["correram"]).items()):
        ficheiro, _, funcao = nome.partition("::")
        por_ficheiro.setdefault(ficheiro, {})[funcao] = n
    saltos = [[s["nome"].split("[")[0], s["razao"]]
              for r in registos for s in r["saltos"]]
    texto = json.dumps([por_ficheiro, sorted(saltos)], ensure_ascii=False,
                       separators=(",", ":"))
    b = base64.b64encode(lzma.compress(texto.encode(), preset=9)).decode()
    bocados = [b[i:i + LETRAS] for i in range(0, len(b), LETRAS)]
    return [f"{MARCA} {sitio} {i}/{len(bocados)} {x}"
            for i, x in enumerate(bocados, 1)]


def le_avisos(mensagens) -> dict[str, tuple[Counter, Counter]]:
    """For each place, what ran and what skipped itself, with the reason."""
    bocados: dict[str, dict[int, str]] = {}
    quantos: dict[str, int] = {}
    for m in mensagens:
        if x := re.fullmatch(MARCA + r" (\S+) (\d+)/(\d+) (\S+)", m):
            bocados.setdefault(x[1], {})[int(x[2])] = x[4]
            quantos[x[1]] = int(x[3])
    listas = {}
    for sitio, b in bocados.items():
        if sorted(b) != list(range(1, quantos[sitio] + 1)):
            raise SystemExit(f"{sitio}: {len(b)} of {quantos[sitio]} pieces")
        por_ficheiro, saltos = json.loads(lzma.decompress(
            base64.b64decode("".join(b[i] for i in sorted(b)))))
        listas[sitio] = (
            Counter({f"{f}::{t}": n for f, ts in por_ficheiro.items()
                     for t, n in ts.items()}),
            Counter((n, razao) for n, razao in saltos))
    return listas


def publica(registos: list[dict], sitio: str) -> list[str]:
    a = avisos(registos, sitio)
    if len(a) > AVISOS:
        return [f"the list of what ran takes {len(a)} annotations, and only "
                f"{AVISOS} fit in a step: publish it in two"]
    for i, x in enumerate(a):
        print(("::notice::" if i < 10 else "::warning::") + x)
    return []


def compara(ha: list[str], listas: dict) -> tuple[list[str], Counter]:
    """What differs from the tests here, and what skipped itself in every
    place that had it. `native` runs a few files: it only takes skips away."""
    aqui, q = funcoes(ha), []
    suites = sorted(s for s in listas if s != "native")
    if len(suites) < 3 or "native" not in listas:
        q.append(f"lists only from: {', '.join(sorted(listas)) or 'nowhere'}")
    for s in suites:
        la = listas[s][0]
        q += [f"{s}: {n}: {aqui[n]} here, {la[n]} there"
              for n in sorted(aqui.keys() | la.keys()) if aqui[n] != la[n]]
    #: How many of each function really ran, where most of them did.
    feitos: Counter = Counter()
    for correram, saltos in listas.values():
        saltou: Counter = Counter()
        for (nome, _), n in saltos.items():
            saltou[nome] += n
        feitos |= correram - saltou
    nunca = Counter()
    for _, saltos in (listas[s] for s in suites):
        for (nome, razao), n in saltos.items():
            if "::" in nome:
                falta = min(n, aqui[nome] - feitos[nome])
            else:   # a whole file, which has no tests to count
                falta = 0 if any(v > 0 and f.startswith(nome + "::")
                                 for f, v in feitos.items()) else n
            if falta > 0:
                nunca[nome, razao] = max(nunca[nome, razao], falta)
    fora = {n.split("::")[0].split("/")[-1] for n, _ in nunca}
    q += [f"{f}: skips itself everywhere, and saltos_ci.so_cada_um() does "
          "not have it" for f in sorted(fora - set(so_cada_um()))]
    return q, nunca


def _diz(queixas: list[str]) -> int:
    for q in queixas:
        #: As annotations: anyone can read those, and the log needs an account.
        print("::error::" + q.replace("%", "%25").replace("\n", "%0A"))
    return bool(queixas)


def main() -> int:
    argv = sys.argv[1:]
    resto = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("que", choices=("corre", "confere", "saltos", "compara"))
    p.add_argument("registos", nargs="*", type=Path)
    p.add_argument("--sitio")
    p.add_argument("--parte")
    p.add_argument("--partes", type=int, default=5)
    p.add_argument("--registo", type=Path)
    #: Intermixed, or 3.10 does not take the files after the options.
    a = p.parse_intermixed_args(argv[:argv.index("--")] if "--" in argv else argv)
    a.resto = resto
    if a.sitio is None and a.que != "compara":
        p.error(f"{a.que}: --sitio")
    if a.que == "corre":
        validas = [SOS, *(str(i + 1) for i in range(a.partes))]
        if a.registo is None or a.parte not in (None, *validas):
            p.error("corre: --registo, and --parte one of "
                    + ", ".join(validas))
        return corre(a)
    registos = [json.loads(f.read_text()) for f in a.registos]
    if a.que == "compara":
        q, nunca = compara(existem(*a.resto), le_avisos(
            x["message"] for r in registos for x in r))
        print(json.dumps({"difere": q, "nunca": [
            [nome, razao, n] for (nome, razao), n in sorted(nunca.items())]},
            ensure_ascii=False))
        return bool(q)
    if a.que == "saltos":
        if not registos:
            p.error("saltos: no records")
        return _diz([f"{a.sitio}: it did not finish" for r in registos
                     if not r["acabou"]]
                    + queixas_dos_saltos(registos, a.sitio)
                    + publica(registos, a.sitio))
    ha = existem(*a.resto)
    q = queixas_das_partes(ha, registos, a.sitio, a.partes)
    print(f"{len(ha)} tests in {a.sitio}, "
          f"{sum(len(r['correram']) for r in registos)} ran, "
          f"in {len(registos)} parts")
    return _diz(q + queixas_dos_saltos(registos, a.sitio)
                + publica(registos, a.sitio))


if __name__ == "__main__":
    raise SystemExit(main())
