"""aplica_fronteira.py FRONTEIRA.JSON — acrescenta os casos aos packs de exame.

Cada caso entra no fim do bloco do seu exercício, com o mesmo `stdin` e
`compare` do primeiro caso. Nas traduções que dão nome aos casos, acrescenta
um nome vazio por cada caso novo — sem isso a tradução ficava com menos nomes
do que casos, e o `localiza` recusava-a.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

from ft42.core.cpack import load_c_pack  # noqa: E402


def _toml(valor) -> str:
    return json.dumps(valor, ensure_ascii=False)


def _bloco(texto: str, eid: str) -> tuple[int, int]:
    inicio = texto.index(f'id = "{eid}"')
    seguinte = texto.find("\n[[exercise]]", inicio)
    return inicio, (len(texto) if seguinte < 0 else seguinte)


def aplica(fronteira: dict) -> int:
    exercicios = {e.id: e for e in load_c_pack()}
    novos = 0
    for ficheiro in sorted((RAIZ / "packs" / "exames").glob("*.toml")):
        texto = ficheiro.read_text()
        mudou = False
        for eid, casos in fronteira.items():
            if f'id = "{eid}"' not in texto:
                continue
            e = exercicios[eid]
            existentes = {tuple(c.args) for c in e.cases}
            base = e.cases[0]
            linhas = []
            for caso in casos:
                if tuple(caso["args"]) in existentes:
                    continue
                existentes.add(tuple(caso["args"]))
                linhas.append("[[exercise.case]]")
                linhas.append(f"args = {_toml(caso['args'])}")
                if base.stdin:
                    linhas.append(f"stdin = {_toml(base.stdin)}")
                if tuple(base.compare) != ("stdout", "status"):
                    linhas.append(f"compare = {_toml(list(base.compare))}")
                novos += 1
            if not linhas:
                continue
            _, fim = _bloco(texto, eid)
            corpo = texto[:fim].rstrip("\n")
            texto = (corpo + "\n" + "\n".join(linhas) + "\n"
                     + texto[fim:])
            _alinha_traducao(eid, sum(1 for l in linhas
                                      if l == "[[exercise.case]]"))
            mudou = True
        if mudou:
            ficheiro.write_text(texto)
    return novos


def _alinha_traducao(eid: str, quantos: int) -> None:
    for ficheiro in (RAIZ / "packs" / "i18n").glob("*/exames/*.toml"):
        texto = ficheiro.read_text()
        if f'id = "{eid}"' not in texto:
            continue
        inicio, fim = _bloco(texto, eid)
        bloco = texto[inicio:fim]
        m = re.search(r"^cases = \[(.*?)\]\s*$", bloco, re.M | re.S)
        if not m:
            continue
        novo = m.group(0).rstrip()
        novo = novo[:-1].rstrip().rstrip(",") + ", " + \
            ", ".join(['""'] * quantos) + "]"
        bloco = bloco[:m.start()] + novo + "\n" + bloco[m.end():].lstrip("\n") \
            if m.end() < len(bloco) else bloco[:m.start()] + novo + "\n"
        ficheiro.write_text(texto[:inicio] + bloco + texto[fim:])


if __name__ == "__main__":
    print(aplica(json.load(open(sys.argv[1]))), "caso(s) novo(s)")
