"""mutantes.py OUTDIR PREFIXO — que alterações pequenas à referência passam despercebidas.

Para cada exercício, aplica cada operador à primeira ocorrência possível (fora
de comentários) e submete o mutante. Um mutante que passa é um buraco no teste,
ou uma alteração equivalente. Um exercício onde TODOS os mutantes passam tem um
teste que quase não testa.
"""
import os, sys, tempfile, re, json, traceback
from multiprocessing import Pool
out, prefixo = sys.argv[1], sys.argv[2]
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "src"))
from pathlib import Path

OPERADORES = [
    ("<= -> <", r"<=", "<"), ("< -> <=", r"(?<![<\-])<(?![<=])", "<="),
    (">= -> >", r">=", ">"), ("== -> !=", r"==", "!="), ("!= -> ==", r"!=", "=="),
    ("+ 1 -> ", r" \+ 1\b", ""), ("- 1 -> ", r" - 1\b", ""),
    ("+ -> -", r"(?<=\w) \+ (?=\w)", " - "), ("&& -> ||", r"&&", "||"),
    ("'0' -> '1'", r"'0'", "'1'"), ("10 -> 9", r"\b10\b", "9"),
    ("return 0/1", r"return \(?1\)?;", "return (0);"),
    ("True -> False", r"\bTrue\b", "False"), ("and -> or", r"\band\b", "or"),
    ("sort -> nada", r"\bsorted\(", "list("),
]

def sem_comentarios(linha):
    return not re.match(r"\s*(/\*|\*|//|#(?!include|define|if|endif|ifndef))", linha)

def mutantes(sol):
    linhas = sol.split("\n")
    for nome, padrao, troca in OPERADORES:
        for i, l in enumerate(linhas):
            if not sem_comentarios(l) or l.strip().startswith(("#include", "printf(\"", "write(1, \"")):
                continue
            # não mexer dentro de strings
            codigo = re.sub(r'"(?:\\.|[^"\\])*"', lambda m: "\x01" * len(m.group(0)), l)
            m = re.search(padrao, codigo)
            if m:
                nova = l[:m.start()] + troca + l[m.end():]
                yield nome, i + 1, "\n".join(linhas[:i] + [nova] + linhas[i + 1:])
                break

def init():
    global ctx
    from ft42 import app
    from ft42.ui.screen import Palette
    ctx = app.Context(Path(os.environ["HOME"]) / f"p{os.getpid()}.db", palette=Palette(enabled=False), width=80, lang="en")

def um(eid):
    from ft42.core import varios
    e = ctx.by_id[eid]
    ref = varios.referencia(e)
    r = {"id": eid, "mutantes": 0, "vivos": [], "erro": ""}
    for nome, linha, codigo in mutantes(e.solution):
        try:
            rep = ctx.runner_for(e).check(
                {**ref, e.filename: codigo} if isinstance(ref, dict) else codigo)
        except Exception:
            r["erro"] = traceback.format_exc()[-300:]; continue
        if rep.resolvido:
            r["vivos"].append(f"{nome} @{linha}")
        r["mutantes"] += 1
    return r

if __name__ == "__main__":
    os.makedirs(out, exist_ok=True)
    init()
    ids = [e.id for e in ctx.exercises if e.id.startswith(prefixo)]
    res = []
    with Pool(8, initializer=init) as pool:
        for r in pool.imap(um, ids, chunksize=2):
            res.append(r)
    json.dump(res, open(f"{out}/mutantes.json", "w"), indent=1)
    todos = [r["id"] for r in res if r["mutantes"] and len(r["vivos"]) == r["mutantes"]]
    alguns = [r for r in res if r["vivos"] and r["id"] not in todos]
    print(json.dumps({"exercicios": len(res), "mutantes": sum(r["mutantes"] for r in res),
                      "vivos": sum(len(r["vivos"]) for r in res),
                      "todos_vivos": todos, "com_vivos": len(alguns)}))
