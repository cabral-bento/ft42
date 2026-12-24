"""The suite in parts, for CI, and the check that no test was lost on the way.

    python3 tests/partes.py corre --sitio 3.10 --parte 2 --partes 5 --registo r.json
    python3 tests/partes.py confere --sitio 3.10 --partes 5 r1.json r2.json ...
    python3 tests/partes.py saltos --sitio native r.json

Nothing here is active in a plain `pytest`, which runs everything. What comes
after `--` goes to pytest as it is. Without `--parte`, `corre` runs all it
finds and only writes down what happened.

`confere` does not trust the parts: it asks a pytest without this plugin which
tests there are. It is red if one is missing or ran twice, if a part is
missing, did not finish or failed, and if a test skipped itself for a reason
that is not in `saltos_ci.py`.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

TESTES = Path(__file__).resolve().parent
RAIZ = TESTES.parent
sys.path.insert(0, str(TESTES))

from saltos_ci import SALTOS, permitido  # noqa: E402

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
        onde, _, razao = longrepr
        self.dados["saltos"].append(
            {"nome": nome, "ficheiro": Path(onde).name,
             "razao": razao.removeprefix("Skipped: ")})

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
    #: `-rs` alone would take the failures out of the summary CI reads.
    return int(pytest.main(["-rsfE", *a.resto],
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


def _diz(queixas: list[str]) -> int:
    for q in queixas:
        #: As annotations: anyone can read those, and the log needs an account.
        print("::error::" + q.replace("%", "%25").replace("\n", "%0A"))
    return bool(queixas)


def main() -> int:
    argv = sys.argv[1:]
    resto = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("que", choices=("corre", "confere", "saltos"))
    p.add_argument("registos", nargs="*", type=Path)
    p.add_argument("--sitio", required=True)
    p.add_argument("--parte")
    p.add_argument("--partes", type=int, default=5)
    p.add_argument("--registo", type=Path)
    #: Intermixed, or 3.10 does not take the files after the options.
    a = p.parse_intermixed_args(argv[:argv.index("--")] if "--" in argv else argv)
    a.resto = resto
    if a.que == "corre":
        validas = [SOS, *(str(i + 1) for i in range(a.partes))]
        if a.registo is None or a.parte not in (None, *validas):
            p.error("corre: --registo, and --parte one of "
                    + ", ".join(validas))
        return corre(a)
    registos = [json.loads(f.read_text()) for f in a.registos]
    if a.que == "saltos":
        if not registos:
            p.error("saltos: no records")
        return _diz([f"{a.sitio}: it did not finish" for r in registos
                     if not r["acabou"]]
                    + queixas_dos_saltos(registos, a.sitio))
    ha = existem(*a.resto)
    q = queixas_das_partes(ha, registos, a.sitio, a.partes)
    print(f"{len(ha)} tests in {a.sitio}, "
          f"{sum(len(r['correram']) for r in registos)} ran, "
          f"in {len(registos)} parts")
    return _diz(q + queixas_dos_saltos(registos, a.sitio))


if __name__ == "__main__":
    raise SystemExit(main())
