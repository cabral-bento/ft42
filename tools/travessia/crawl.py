"""crawl.py LANG WIDTH OUTDIR — abre todos os ecrãs alcançáveis a partir do início.

Para cada ecrã: desenha a moldura inteira (cabeçalho, corpo, mensagem, barra),
carrega em todas as teclas que fazem sentido e segue para onde levam. Guarda
cada desenho em OUTDIR/frames.txt e os problemas em OUTDIR/problemas.txt.
"""
import os, sys, tempfile, re, traceback, json
lang, width, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "src"))
from pathlib import Path
from ft42 import app
from ft42.ui import nav, keys, screens
from ft42.ui.screen import Palette, display_width

os.makedirs(out, exist_ok=True)
frames = open(f"{out}/frames.txt", "w")
probs = open(f"{out}/problemas.txt", "w")
PT = re.compile(r"(?<![\w/.-])(não|nao|está|também|então|ficheiro|ficheiros|escreve|devolve|ainda|aqui|isto|nível|exercício|exercícios|tentativa|resposta|solução|pista|enunciado|mudança|linhas?|uma|pelo|pela|são|tem|já|até|só|você|podes|carrega|escolhe|volta|início|biblioteca|página|páginas|procura|língua)(?![\w/.-])", re.I)
nproblemas = 0
def problema(onde, msg):
    global nproblemas; nproblemas += 1
    probs.write(f"[{onde}] {msg}\n")

def chave(s):
    t = type(s).__name__
    for a in ("exercise", "concept_id", "concept", "projeto", "name", "query", "about", "primeira"):
        if hasattr(s, a):
            v = getattr(s, a)
            v = getattr(v, "id", None) or getattr(v, "nome", None) or (type(v).__name__ if a == "about" else v)
            return f"{t}:{v}"
    return t

def moldura(ctx, stack, msg=""):
    s = stack.current
    c = ctx.canvas()
    c.header(ctx.status(), [ctx.etiqueta(x) for x in stack.crumbs]); c.blank()
    s.draw(ctx, c)
    if msg: c.blank().text("› " + msg, indent=" ")
    c.blank(); c.keybar(keys.bar(s.extra_keys(), s.paginated(), ctx.etiqueta))
    return c.render()

def inspecciona(onde, texto, codigo=False, medir=True):
    for i, l in enumerate(texto.splitlines() if medir else []):
        w = display_width(l)
        if w > width:
            problema(onde, f"linha {i} com {w} colunas > {width}: {l[:90]!r}")
    if lang != "pt" and not codigo:
        achados = PT.findall(texto)
        if achados:
            problema(onde, f"palavras portuguesas: {sorted(set(a.lower() for a in achados))}")
    if "Traceback" in texto or "{" in texto and re.search(r"\{[a-z_]+\}", texto):
        m = re.search(r"\{[a-z_]+\}", texto)
        if m: problema(onde, f"marcador por preencher: {m.group(0)}")

ACCOES = [keys.Act.NEXT_PAGE, keys.Act.PREV_PAGE, keys.Act.HINT, keys.Act.HINT,
          keys.Act.HINT, keys.Act.SOLUTION, keys.Act.LIBRARY, keys.Act.DECLARE,
          keys.Act.SETTINGS, keys.Act.DEFAULT, keys.Act.SKIP]
# Ecrãs onde escolher um número muda a configuração: desenham-se, não se escolhe.
NAO_ESCOLHER = {"Language", "Aspecto"}

with app.Context(Path(home) / "p.db", palette=Palette(enabled=False), width=width, lang=lang) as ctx:
    vistos = set(); fila = [(screens.Home(), [])]
    contagem = {}
    while fila:
        ecra, caminho = fila.pop(0)
        k = chave(ecra)
        if k in vistos: continue
        vistos.add(k)
        tipo = type(ecra).__name__
        contagem[tipo] = contagem.get(tipo, 0) + 1
        stack = nav.Stack(screens.Home())
        if tipo != "Home": stack.push(ecra)
        onde = " > ".join(caminho + [k])
        def desenha(msg="", etiqueta=""):
            try:
                txt = moldura(ctx, stack, msg)
            except Exception:
                problema(onde, "rebentou a desenhar" + etiqueta + ":\n" + traceback.format_exc()); return None
            frames.write(f"\n===== {onde} {etiqueta}\n{txt}\n")
            inspecciona(onde + etiqueta, txt, codigo=tipo == "Exercise")
            if tipo == "Exercise" and lang != "pt" and not etiqueta:
                e = ecra.exercise
                prosa = "\n".join([e.title, e.statement or "", *e.hints, e.explanation or "",
                                   *[getattr(c, "name", "") or "" for c in getattr(e, "cases", [])]])
                prosa = re.sub(r"```.*?```", "", prosa, flags=re.S)
                prosa = re.sub(r"`[^`]*`", "", prosa)
                linhas = []
                for l in prosa.splitlines():
                    if l.startswith("    ") or l.startswith("\t") or l.lstrip().startswith(("$", ">", "Assignment", "Expected", "Allowed")):
                        continue
                    linhas.append(l)
                achados = PT.findall("\n".join(linhas))
                if achados:
                    problema(onde + " [conteúdo]", f"palavras portuguesas: {sorted(set(a.lower() for a in achados))}")
            return txt
        anterior = desenha()
        if anterior is None: continue
        # Paginar até ao fim e voltar.
        if ecra.paginated():
            for n in range(40):
                passo = ecra.on_key(ctx, keys.Act.NEXT_PAGE)
                t = desenha(passo.message, f" [pág +{n+1}]")
                if t == anterior or t is None: break
                anterior = t
            for n in range(40):
                if ecra.on_key(ctx, keys.Act.PREV_PAGE).outcome is not nav.Outcome.STAY: break
        # Números: abrem o quê? (Página actual depois de voltar ao início.)
        destinos = []
        if tipo not in NAO_ESCOLHER:
            for paginas in range(40):
                for n in range(1, 41):
                    try:
                        p = ecra.on_key(ctx, n)
                    except Exception:
                        problema(onde, f"rebentou com o número {n}:\n" + traceback.format_exc()); continue
                    if not isinstance(p, nav.Step):
                        problema(onde, f"número {n} devolveu {p!r}"); continue
                    if p.screen is not None: destinos.append(p.screen)
                    elif p.message: inspecciona(onde + f" #{n}", p.message, medir=False)
                    if tipo == "ExamSetup" and p.screen is not None:
                        ctx.deadline = None
                if not ecra.paginated(): break
                antes = moldura(ctx, stack)
                ecra.on_key(ctx, keys.Act.NEXT_PAGE)
                if moldura(ctx, stack) == antes: break
        # As outras teclas.
        for a in ACCOES:
            if a is keys.Act.DEFAULT and ecra.wants_text(): continue
            if a is keys.Act.DECLARE and tipo == "Exercise": continue  # muda o progresso
            try:
                p = ecra.on_key(ctx, a)
            except Exception:
                problema(onde, f"rebentou com {a}:\n" + traceback.format_exc()); continue
            if not isinstance(p, nav.Step):
                problema(onde, f"{a} devolveu {p!r}"); continue
            if p.screen is not None: destinos.append(p.screen)
            if ctx.lang != lang:
                ctx.set_lang(lang)
            if p.message:
                inspecciona(onde + f" {a.name}", p.message, medir=False)
            if tipo == "Exercise" and a in (keys.Act.HINT, keys.Act.SOLUTION):
                desenha(p.message, f" [{a.name}]")
        if tipo == "Exercise":
            ecra.revealed = False
        # Ajuda deste ecrã.
        destinos.append(screens.Help(ecra))
        for d in destinos:
            fila.append((d, caminho + [k]))
    resumo = {"lang": lang, "width": width, "ecras": len(vistos), "por_tipo": contagem, "problemas": nproblemas}
    print(json.dumps(resumo))
    json.dump(resumo, open(f"{out}/resumo.json", "w"))
