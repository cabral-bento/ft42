"""O conteúdo noutras línguas, por cima do original em português.

Os packs foram escritos em português e continuam a ser a fonte: é lá que se
acrescentam exercícios, casos e soluções. As traduções vivem à parte, em
`packs/i18n/<língua>/`, com o mesmo `id` e só o texto que se lê:

    [[exercise]]
    id = "shell/001"
    title = "Where am I?"
    statement = \"\"\"...\"\"\"
    hints = ["...", "..."]
    explanation = \"\"\"...\"\"\"
    cases = ["prints the current folder"]

Ao carregar, a tradução substitui esses campos no exercício; tudo o resto (a
solução, os casos, o nível) vem do original. Com `pt` não se aplica nada, e o
português fica exactamente como estava.

O que não tem tradução fica em português, e `em_falta` diz o quê: há um teste
que exige que não falte nada em inglês.
"""

from __future__ import annotations

from .idioma import L

import dataclasses
import tomllib
from functools import lru_cache
from pathlib import Path

PASTA = Path(__file__).resolve().parents[3] / "packs" / "i18n"

#: Os campos de texto que uma tradução pode trazer.
CAMPOS = ("title", "statement", "explanation")

#: Para que língua se recua quando a pedida não tem tradução. O francês não
#: tem enunciados; o inglês lê-se melhor do que o português para quem o
#: escolheu.
RECUO = {"fr": "en"}


class TraducaoError(ValueError):
    """Uma tradução que não bate com o original. Erro de conteúdo."""


@lru_cache(maxsize=None)
def carrega(lang: str, raiz: Path = PASTA) -> dict[str, dict]:
    """Todas as traduções de exercícios de uma língua, por id."""
    pasta = raiz / lang
    if not pasta.is_dir():
        return {}
    traducoes: dict[str, dict] = {}
    for ficheiro in sorted(pasta.rglob("*.toml")):
        if ficheiro.name in ("curriculum.toml", "textos.toml"):
            continue
        with open(ficheiro, "rb") as f:
            dados = tomllib.load(f)
        for entrada in dados.get("exercise", []):
            ident = entrada.get("id")
            if not ident:
                raise TraducaoError(L(f"{ficheiro.name}: entrada sem id",
                    f"{ficheiro.name}: entry with no id"))
            if ident in traducoes:
                raise TraducaoError(f"{ficheiro.name}: {ident} duas vezes")
            traducoes[ident] = entrada
    return traducoes


@lru_cache(maxsize=None)
def textos(lang: str, raiz: Path = PASTA) -> dict:
    """Os outros textos de conteúdo: conceitos, projetos, notas dos subjects.

    `packs/i18n/<língua>/curriculum.toml` (nomes e descrições dos conceitos) e
    `textos.toml` (o resto), lidos como estão.
    """
    juntos: dict = {}
    for nome in ("curriculum.toml", "textos.toml"):
        ficheiro = raiz / lang / nome
        if ficheiro.is_file():
            with open(ficheiro, "rb") as f:
                juntos[nome.removesuffix(".toml")] = tomllib.load(f)
    return juntos


def lingua_do_conteudo(lang: str) -> str | None:
    """A língua cujas traduções se aplicam, ou `None` para o original."""
    if lang == "pt":
        return None
    if carrega(lang):
        return lang
    recuo = RECUO.get(lang)
    return recuo if recuo and carrega(recuo) else None


def localiza(exercicio, lang: str):
    """O exercício com o texto na língua pedida, se houver tradução."""
    alvo = lingua_do_conteudo(lang)
    if alvo is None:
        return exercicio
    traducao = carrega(alvo).get(exercicio.id)
    if not traducao:
        return exercicio
    mudancas = {c: traducao[c] for c in CAMPOS if traducao.get(c)}
    if traducao.get("hints"):
        mudancas["hints"] = tuple(traducao["hints"])
    nomes = traducao.get("cases")
    casos = getattr(exercicio, "cases", ())
    if nomes and casos:
        if len(nomes) != len(casos):
            raise TraducaoError(
                L(f"{exercicio.id}: a tradução tem {len(nomes)} nome(s) de "
                f"caso, o original tem {len(casos)}",
                    f"{exercicio.id}: the translation has {len(nomes)} case "
                    f"name(s), the original has {len(casos)}"))
        mudancas["cases"] = tuple(
            dataclasses.replace(caso, name=nome) if nome else caso
            for caso, nome in zip(casos, nomes))
    return dataclasses.replace(exercicio, **mudancas)


def em_falta(exercicios, lang: str) -> list[str]:
    """O que ainda não está traduzido: `id` ou `id:campo`."""
    traducoes = carrega(lang)
    falta: list[str] = []
    for e in exercicios:
        t = traducoes.get(e.id)
        if t is None:
            falta.append(e.id)
            continue
        if t.get("original"):
            # O texto original já está nesta língua (os exames importados do
            # 42_examshell): não há nada a traduzir.
            continue
        for campo in CAMPOS:
            if getattr(e, campo, "") and not t.get(campo):
                falta.append(f"{e.id}:{campo}")
        if getattr(e, "hints", ()) and len(t.get("hints", ())) != len(e.hints):
            falta.append(f"{e.id}:hints")
        nomes = [c.name for c in getattr(e, "cases", ())]
        if any(nomes) and len(t.get("cases", ())) != len(nomes):
            falta.append(f"{e.id}:cases")
    return falta


# ---------------------------------------------------------------------------
#  Traduções que envelhecem
# ---------------------------------------------------------------------------

#: Ao lado de cada língua, a impressão digital do original de que cada
#: tradução partiu. Quando o português muda, a impressão deixa de bater e o
#: `test_traducao` diz qual — antes, a tradução ficava velha sem ninguém saber.
CARIMBOS = "carimbos.json"


def impressao(exercicio) -> str:
    """Uma impressão curta do texto original que se traduz."""
    import hashlib

    partes = [getattr(exercicio, c, "") or "" for c in CAMPOS]
    partes += list(getattr(exercicio, "hints", ()) or ())
    partes += [c.name for c in getattr(exercicio, "cases", ()) if c.name]
    return hashlib.sha1("\x1f".join(partes).encode()).hexdigest()[:12]


def carimbos(lang: str, raiz: Path = PASTA) -> dict[str, str]:
    ficheiro = raiz / lang / CARIMBOS
    if not ficheiro.exists():
        return {}
    import json

    return json.loads(ficheiro.read_text(encoding="utf-8"))


def carimba(exercicios, lang: str, raiz: Path = PASTA) -> int:
    """Regista o original actual de cada tradução. Devolve quantos mudaram."""
    import json

    traducoes = carrega(lang, raiz)
    antes = carimbos(lang, raiz)
    novos = {e.id: impressao(e) for e in exercicios
             if e.id in traducoes and not traducoes[e.id].get("original")}
    (raiz / lang / CARIMBOS).write_text(
        json.dumps(dict(sorted(novos.items())), indent=0) + "\n",
        encoding="utf-8")
    return sum(1 for k, v in novos.items() if antes.get(k) != v)


def desactualizadas(exercicios, lang: str, raiz: Path = PASTA) -> list[str]:
    """As traduções cujo original mudou desde que foram feitas."""
    registados = carimbos(lang, raiz)
    return [e.id for e in exercicios
            if e.id in registados and registados[e.id] != impressao(e)]
