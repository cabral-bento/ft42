"""The content in other languages, on top of the Portuguese original.

The packs were written in Portuguese and remain the source: that is where
exercises, cases and solutions are added. The translations live apart, in
`packs/i18n/<language>/`, with the same `id` and only the text that is read:

    [[exercise]]
    id = "shell/001"
    title = "Where am I?"
    statement = \"\"\"...\"\"\"
    hints = ["...", "..."]
    explanation = \"\"\"...\"\"\"
    cases = ["prints the current folder"]

On loading, the translation replaces those fields in the exercise; everything
else (the solution, the cases, the level) comes from the original. With `pt`
nothing is applied, and the Portuguese stays exactly as it was.

What has no translation stays in Portuguese, and `em_falta` says what: there is
a test that requires nothing to be missing in English.
"""

from __future__ import annotations

from .idioma import L

import dataclasses
from functools import lru_cache
from pathlib import Path

from . import packsnative
from .toml import tomllib

PASTA = Path(__file__).resolve().parents[1] / "packs" / "i18n"

#: The text fields a translation may bring.
CAMPOS = ("title", "statement", "explanation")

#: Which language to fall back to when the requested one has no translation.
#: French has no statements; English reads better than Portuguese for whoever
#: chose it.
RECUO = {"fr": "en"}


class TraducaoError(ValueError):
    """A translation that does not match the original. A content error."""


@lru_cache(maxsize=None)
def carrega(lang: str, raiz: Path = PASTA) -> dict[str, dict]:
    """All a language's exercise translations, by id."""
    pasta = raiz / lang
    nativo = packsnative.parse_i18n(pasta)
    if nativo is not None:
        return nativo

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
    """The other content texts: concepts, projects, subject notes.

    `packs/i18n/<language>/curriculum.toml` (concept names and descriptions) and
    `textos.toml` (the rest), read as they are.
    """
    juntos: dict = {}
    for nome in ("curriculum.toml", "textos.toml"):
        ficheiro = raiz / lang / nome
        if ficheiro.is_file():
            with open(ficheiro, "rb") as f:
                juntos[nome.removesuffix(".toml")] = tomllib.load(f)
    return juntos


def lingua_do_conteudo(lang: str) -> str | None:
    """The language whose translations apply, or `None` for the original."""
    if lang == "pt":
        return None
    if carrega(lang):
        return lang
    recuo = RECUO.get(lang)
    return recuo if recuo and carrega(recuo) else None


def localiza(exercicio, lang: str):
    """The exercise with the text in the requested language, if there is a translation."""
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
    """What is not translated yet: `id` or `id:field`."""
    traducoes = carrega(lang)
    falta: list[str] = []
    for e in exercicios:
        t = traducoes.get(e.id)
        if t is None:
            falta.append(e.id)
            continue
        if t.get("original"):
            # The original text is already in this language (the exams imported
            # from 42_examshell): there is nothing to translate.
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
#  Translations that go stale
# ---------------------------------------------------------------------------

#: Beside each language, the fingerprint of the original each translation
#: started from. When the Portuguese changes, the fingerprint stops matching and
#: `test_traducao` says which one — before, a translation went stale with nobody
#: knowing.
CARIMBOS = "carimbos.json"


def impressao(exercicio) -> str:
    """A short fingerprint of the original text being translated."""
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
    """Records the current original of each translation. Returns how many changed."""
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
    """The translations whose original changed since they were made."""
    registados = carimbos(lang, raiz)
    return [e.id for e in exercicios
            if e.id in registados and registados[e.id] != impressao(e)]
