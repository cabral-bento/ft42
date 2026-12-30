"""avalia.py LANG OUTDIR [FILTRO] — submete a cada exercício a solução e respostas erradas.

A solução tem de passar; cada resposta errada tem de falhar com um relatório que
se desenha sem rebentar, na língua pedida, e que diga alguma coisa (título e
porquê). Tudo o que se desenha fica em OUTDIR/relatorios.txt.
"""
import os, sys, tempfile, re, json, traceback
from multiprocessing import Pool
lang, out = sys.argv[1], sys.argv[2]
filtro = sys.argv[3] if len(sys.argv) > 3 else ""
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "src"))
from pathlib import Path

ERRADAS = {
    "shell": ["echo errado", "comando_que_nao_existe_ft42", "ls /nao/existe/mesmo"],
    "make": ["all:\n\t@echo nada\n", "all\n\techo sem dois pontos\n", ""],
    "exame": ["int x;\n", "int main(void) { return 0 }\n", None],  # None: solução sem a última função
    "python": ["print('x')\n", "def f(:\n", "raise ValueError('boom')\n"],
}
PT = re.compile(r"(?<![\w/.-])(não|nao|está|também|então|ficheiro|ficheiros|escreve|devolve|ainda|aqui|isto|nível|exercício|tentativa|resposta|solução|pista|enunciado|esperado|obtido|nada|saída|erro|falhou|compila|compilou|caso|casos|deveria|devia|faltou|falta)(?![\w/.-])", re.I)

def init():
    global ctx, relatorio, Canvas, Palette, corretor, idioma, varios
    from ft42 import app
    from ft42.ui import relatorio
    from ft42.ui.screen import Canvas, Palette
    from ft42.core import corretor, idioma, varios
    ctx = app.Context(Path(os.environ["HOME"]) / f"p{os.getpid()}.db", palette=Palette(enabled=False), width=80, lang=lang)

def desenha(rep, largura):
    c = Canvas(Palette(enabled=False), width=largura)
    relatorio.desenha(ctx, c, rep)
    return c.render()

def um(eid):
    e = ctx.by_id[eid]
    trilho = eid.split("/")[0]
    r = {"id": eid, "problemas": [], "textos": []}
    try:
        rep = corretor.corrige(ctx.runner_for(e), varios.referencia(e), eid)
        if not rep.resolvido:
            r["problemas"].append("A SOLUÇÃO NÃO PASSA:\n" + desenha(rep, 100))
        else:
            r["textos"].append(("solução", desenha(rep, 80)))
    except Exception:
        r["problemas"].append("rebentou com a solução:\n" + traceback.format_exc())
    erradas = list(ERRADAS[trilho])
    if trilho == "exame":
        sol = e.solution.rstrip()
        k = sol.rfind("\n}")
        corte = sol[: sol.rfind("\n", 0, sol.rfind("\n{", 0, k) if "\n{" in sol else k)] if k > 0 else ""
        erradas[2] = corte + "\n"
    for resp in erradas:
        try:
            rep = corretor.corrige(ctx.runner_for(e), resp, eid)
        except Exception:
            r["problemas"].append(f"rebentou com {resp!r}:\n" + traceback.format_exc()); continue
        if rep.resolvido:
            r["problemas"].append(f"resposta errada PASSOU: {resp!r}"); continue
        f = rep.sorted_findings()
        if not f:
            r["problemas"].append(f"falhou sem nenhum achado: {resp!r}"); continue
        for larg in (80, 40):
            try:
                txt = desenha(rep, larg)
            except Exception:
                r["problemas"].append(f"rebentou a desenhar {resp!r}:\n" + traceback.format_exc()); continue
            if larg == 80: r["textos"].append((resp, txt))
        x = f[0]
        if not x.title.strip(): r["problemas"].append(f"achado sem título: {resp!r}")
        if lang != "pt":
            prosa = re.sub(r"`[^`]*`", "", " ".join([x.title, x.why or "", x.fix or ""]))
            ach = PT.findall(prosa)
            if ach: r["problemas"].append(f"português no relatório ({resp!r}): {sorted(set(a.lower() for a in ach))} :: {x.title} | {x.why} | {x.fix}")
    return r

if __name__ == "__main__":
    os.makedirs(out, exist_ok=True)
    init()
    ids = [e.id for e in ctx.exercises if e.id.startswith(filtro)]
    with Pool(8, initializer=init) as pool, open(f"{out}/relatorios.txt", "w") as rel, open(f"{out}/problemas.txt", "w") as pr:
        n = 0
        for r in pool.imap(um, ids, chunksize=4):
            for resp, txt in r["textos"]:
                rel.write(f"\n===== {r['id']} <- {resp!r}\n{txt}\n")
            for p in r["problemas"]:
                n += 1; pr.write(f"[{r['id']}] {p}\n")
    print(json.dumps({"lang": lang, "exercicios": len(ids), "problemas": n}))
