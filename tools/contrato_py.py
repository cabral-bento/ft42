"""Faz o contrato de um projeto de Python a partir do que o `ler_subject.py` leu.

    python3 tools/ler_subject.py en.subject.pdf > lido.toml
    python3 tools/contrato_py.py lido.toml [--id ID] [--mypy-aviso] > subject.toml

O leitor tira factos; isto decide o que deles se pode **impor** sem acusar
código certo:

- só ficam os exemplos que correm um ficheiro do exercício (`python3 x.py`);
  `cat`, `pip`, `source`, `poetry` são instruções, não testes;
- os «ficheiros» que são frases partidas do PDF (`ex3/ as a package with…`)
  saem;
- a pasta que falta é `exN/`;
- todos os exemplos ficam `exato = false` — correr sem rebentar. A comparação
  exacta liga-se à mão, caso a caso, depois de confirmar no subject que a
  saída não depende do acaso; o que ficar só a correr diz porquê em
  `tools/so_corre.tsv`;
- as docstrings não se pedem (os módulos não as exigem), as anotações sim.

O resultado é um ponto de partida para rever, não um contrato acabado.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path


def _texto(valor: str) -> str:
    return json.dumps(valor, ensure_ascii=False)


def _lista(valores) -> str:
    return "[" + ", ".join(_texto(v) for v in valores) + "]"


def contrato(dados: dict, ident: str | None, mypy_aviso: bool) -> str:
    bloco = dados["subject"]
    linhas = [
        f"#  Contrato do {bloco['name']} {bloco['version']}, gerado pelo",
        "#  `tools/contrato_py.py` a partir do subject. Os exemplos só têm de",
        "#  correr sem rebentar até alguém confirmar a saída e marcar",
        "#  `exato = true`.",
        "",
        "[subject]",
        f"id = {_texto(ident or bloco['id'])}",
        f"name = {_texto(bloco['name'])}",
        f"version = {_texto(bloco['version'])}",
        'linguagem = "python"',
        "docstrings = false",
    ]
    if mypy_aviso:
        linhas.append("#  O subject provoca erros do mypy de propósito.")
        linhas.append("mypy_aviso = true")
    for e in dados.get("exercicio", ()):
        ficheiros = [f for f in e.get("ficheiros", ())
                     if " " not in f and "." in f]
        if not ficheiros:
            continue
        pasta = e.get("pasta") or f"ex{e['numero']}/"
        linhas += ["", "[[exercicio]]", f"numero = {e['numero']}",
                   f"nome = {_texto(e.get('nome', ''))}",
                   f"pasta = {_texto(pasta)}",
                   f"ficheiros = {_lista(ficheiros)}"]
        autorizadas = [a for a in e.get("autorizadas", ())
                       if len(a.split()) <= 3]
        if autorizadas:
            linhas.append(f"autorizadas = {_lista(autorizadas)}")
        vistos = set()
        for caso in e.get("caso", ()):
            comando = caso.get("comando") or []
            if len(comando) < 2 or comando[0] not in ("python3", "python") \
                    or comando[1] not in ficheiros:
                continue
            chave = tuple(comando[1:])
            if chave in vistos:
                continue
            vistos.add(chave)
            linhas += ["", "[[exercicio.caso]]",
                       f"comando = {_lista(['python3', *comando[1:]])}",
                       "saida = '''\n" + caso.get("saida", "").strip("\n")
                       + "\n'''",
                       "exato = false"]
    return "\n".join(linhas) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("lido", type=Path)
    parser.add_argument("--id")
    parser.add_argument("--mypy-aviso", action="store_true")
    args = parser.parse_args()
    with open(args.lido, "rb") as f:
        dados = tomllib.load(f)
    sys.stdout.write(contrato(dados, args.id, args.mypy_aviso))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
