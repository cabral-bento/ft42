"""fronteira.py MUTJSON... — para cada mutante vivo, um caso que o mata.

Lê o `mutantes.json` que o `mutantes.py` grava e, para cada alteração que os
testes deixaram passar, procura uma entrada de fronteira (letras nos extremos,
dígitos, números nos limites, contagens de argumentos) onde o mutante e a
referência diferem. Grava `fronteira.json`: {id: [{"args": [...]}, ...]}.

Compila a referência e o mutante uma vez e corre os binários directamente;
só o caso encontrado passa pelo corretor a sério, para confirmar que a
referência passa e o mutante não.
"""
import dataclasses
import itertools
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["HOME"] = tempfile.mkdtemp()

from mutantes import mutantes  # noqa: E402

PALAVRAS = ["z", "Z", "a", "A", "9", "0", "azAZ09", "`a{z@A[Z/0:9", " ", "",
            "zZ zZ", "  a  ", "a\tb", "hello world", "Zz Aa 09", "~ !", "abc",
            "aaa", "ab ab", "a b c", "AbC"]
NUMEROS = ["0", "1", "-1", "2", "9", "10", "11", "99", "100", "-10",
           "2147483647", "-2147483648", "255", "256", "16", "15", "3", "5", "7"]


def candidatos():
    simples = PALAVRAS + NUMEROS
    yield ()
    for a in simples:
        yield (a,)
    for a, b in itertools.product(simples, repeat=2):
        yield (a, b)
    for trio in [("a", "b", "c"), ("1", "2", "3"), ("z", "a", "Z"),
                 ("10", "-1", "0"), ("abc", "a", "z"), ("9", "0", "10"),
                 ("hello", "l", "L"), ("a", "b", "c", "d")]:
        yield trio
    for n in ("0", "1", "2", "3", "5", "9", "10", "-1", "100"):
        for m in ("0", "1", "2", "-1", "3", "9", "10"):
            for k in ("0", "1", "2"):
                yield (n, m, k)


def init():
    global ctx
    from ft42 import app
    from ft42.ui.screen import Palette
    ctx = app.Context(Path(os.environ["HOME"]) / f"p{os.getpid()}.db",
                      palette=Palette(enabled=False), width=80, lang="en")


def _compila(e, codigo, pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, conteudo in (e.given or {}).items():
        (pasta / nome).write_text(conteudo)
    for nome, texto in _com(e, codigo).items():
        (pasta / nome).write_text(texto)
    fontes = [str(f) for f in pasta.glob("*.c")]
    r = subprocess.run(["cc", "-w", "-o", str(pasta / "a.out"), *fontes,
                        "-lm"], capture_output=True)
    return pasta / "a.out" if r.returncode == 0 else None


def _com(e, codigo):
    """A resposta com este ficheiro principal, e os outros da referência."""
    from ft42.core import varios
    return {**varios.ficheiros(e, varios.referencia(e)), e.filename: codigo}


def _corre(binario, args, stdin, pasta):
    try:
        r = subprocess.run([str(binario), *args], input=stdin.encode(),
                           capture_output=True, timeout=2, cwd=pasta,
                           start_new_session=True)
    except subprocess.TimeoutExpired:
        return None
    return r.stdout, r.returncode


def um(eid, vivos):
    from ft42.core import corretor, varios
    from ft42.correcao import por_avaliar
    from ft42.core.cex import CCase
    e = ctx.by_id[eid]
    base = e.cases[0]
    raiz = Path(tempfile.mkdtemp())
    ref = _compila(e, e.solution, raiz / "ref")
    if ref is None:
        return [], []
    saidas = {}
    achados, mortos = [], []
    for k, (nome, linha, codigo) in enumerate(mutantes(e.solution)):
        if f"{nome} @{linha}" not in vivos:
            continue
        mut = _compila(e, codigo, raiz / f"m{k}")
        if mut is None:
            continue
        for args in [tuple(c.args) for c in achados] + list(candidatos()):
            if args not in saidas:
                saidas[args] = _corre(ref, args, base.stdin, raiz)
            esperado = saidas[args]
            if esperado is None or esperado[1] < 0:
                continue
            if _corre(mut, args, base.stdin, raiz) == esperado:
                continue
            caso = CCase(args=args, stdin=base.stdin, compare=base.compare)
            so = dataclasses.replace(e, cases=(caso,))
            certo, errado = (
                corretor.corrige(ctx.runner_for(so), r, e.id)
                for r in (varios.referencia(e), _com(e, codigo)))
            if certo.resolvido and not errado.resolvido \
                    and not por_avaliar(errado):
                if caso not in achados:
                    achados.append(caso)
                mortos.append(nome)
                break
    return [{"args": list(c.args)} for c in achados], mortos


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor

    if sys.argv[1] == "--um":
        #: Um exercício por processo: um mutante que derrube o processo já
        #: não pára a síntese inteira (um Pool perdia a tarefa e ficava preso).
        init()
        casos, mortos = um(sys.argv[2], json.loads(sys.argv[3]))
        print(json.dumps([sys.argv[2], casos, mortos]))
        sys.exit(0)

    vivos = {}
    for f in sys.argv[1:]:
        for r in json.load(open(f)):
            if r["vivos"]:
                vivos[r["id"]] = r["vivos"]

    def corre(item):
        eid, v = item
        try:
            r = subprocess.run([sys.executable, __file__, "--um", eid,
                                json.dumps(v)], capture_output=True, text=True,
                               timeout=600)
            return json.loads(r.stdout.strip().splitlines()[-1])
        except Exception as exc:  # noqa: BLE001
            return [eid, [], [], str(exc)[:200]]

    res = {}
    with ThreadPoolExecutor(8) as pool:
        for eid, casos, mortos, *erro in pool.map(corre, vivos.items()):
            print(eid, len(vivos[eid]), "vivos ->", len(mortos), "mortos",
                  casos, *erro, flush=True)
            if casos:
                res[eid] = casos
    json.dump(res, open("fronteira.json", "w"), indent=1)
