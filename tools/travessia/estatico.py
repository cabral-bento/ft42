"""estatico.py — strings com português que não passam pelo L() nem pela tabela do idioma."""
import ast, re, sys, pathlib
PT = re.compile(r"[ãõçáéíóúâêôà]|\b(nao|não|caso|passo|esperado|obtido|ficheiro|ficheiros|faltam?|criou|refez|apagou|diferente|tentativa|resposta|erro|linha|linhas|correu|compila|devia|deveria|exercicio|enunciado|nada|sem|com|para|uma|um|de|do|da|que|por|mas|se|ou)\b", re.I)
raiz = pathlib.Path(__file__).resolve().parents[2] / "src" / "ft42"
for f in sorted(raiz.rglob("*.py")):
    if f.name in ("idioma.py",): continue
    arv = ast.parse(f.read_text())
    pais = {}
    for n in ast.walk(arv):
        for c in ast.iter_child_nodes(n): pais[c] = n
    def dentro_de_L(n):
        while n in pais:
            p = pais[n]
            if isinstance(p, ast.Call):
                nome = getattr(p.func, "id", None) or getattr(p.func, "attr", None)
                if nome in ("L", "talvez", "t", "texto"): return True
                if nome in ("compile", "sub", "match", "search", "findall", "split", "startswith", "endswith", "replace", "partition", "get", "getattr", "hasattr", "join", "Path", "mkdtemp", "write_text", "run", "environ", "add_argument", "add_parser", "debug"): return True
            if isinstance(p, (ast.Compare, ast.Subscript, ast.Dict)) and not isinstance(p, ast.Dict): return True
            if isinstance(p, (ast.FunctionDef, ast.ClassDef, ast.Module)): return False
            n = p
        return False
    for n in ast.walk(arv):
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant): continue
        if isinstance(n, (ast.Constant, ast.JoinedStr)):
            if isinstance(n, ast.Constant) and not isinstance(n.value, str): continue
            if isinstance(pais.get(n), ast.JoinedStr): continue
            if isinstance(pais.get(n), ast.Expr): continue  # docstring
            txt = n.value if isinstance(n, ast.Constant) else "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
            if len(txt.strip()) < 4 or " " not in txt.strip(): continue
            if not PT.search(txt): continue
            if dentro_de_L(n): continue
            print(f"{f.relative_to(raiz.parent)}:{n.lineno}: {txt[:100]!r}")
