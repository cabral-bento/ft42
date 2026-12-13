"""Tabela única de teclas.

As mesmas teclas significam a mesma coisa em todos os ecrãs. Isso parece óbvio e
é exactamente o que o CLI antigo não fazia: dentro de um exercício usava-se
`:pista`, no menu usavam-se números, e eram duas gramáticas para a mesma
ferramenta.

A regra é mecânica: uma tecla só pode ter um significado, e um ecrã não pode
reatribuir uma tecla global. Um teste verifica as duas coisas, por isso um
conflito falha a suite em vez de confundir alguém no meio de um exercício.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..core.idioma import L
from enum import Enum


class Act(Enum):
    """O que uma tecla faz. Nomes, não funções, para a tabela ser dados."""

    DEFAULT = "default"
    BACK = "back"
    HOME = "home"
    SEARCH = "search"
    HELP = "help"
    QUIT = "quit"
    NEXT_PAGE = "next_page"
    PREV_PAGE = "prev_page"
    PICK = "pick"
    HINT = "hint"
    SOLUTION = "solution"
    LIBRARY = "library"
    SKIP = "skip"
    SETTINGS = "settings"
    DECLARE = "declare"
    """Declarar que já se sabe um conceito.

    Já não destranca nada — nada está trancado. Acerta a escada, tira o aviso
    do exercício e muda o que o `enter` propõe a seguir.
    """


@dataclass(frozen=True, slots=True)
class Key:
    key: str
    act: Act
    label: str
    """O que aparece na barra. Vazio esconde a tecla da barra sem a desligar."""

    @property
    def shown(self) -> bool:
        return bool(self.label)


#: Teclas que funcionam em qualquer ecrã. A ordem é a da barra.
#: As etiquetas são **chaves do catálogo**, não palavras. A barra de teclas
#: aparece em todos os ecrãs; deixá-la em português fazia da escolha da língua
#: uma meia-escolha. Quem desenha traduz na altura de desenhar.
GLOBAL: tuple[Key, ...] = (
    Key("", Act.DEFAULT, ""),          # Enter sozinho: a acção óbvia do ecrã
    Key("v", Act.BACK, "tecla.voltar"),
    Key("i", Act.HOME, "tecla.inicio"),
    Key("/", Act.SEARCH, "tecla.procurar"),
    Key("?", Act.HELP, "tecla.ajuda"),
    Key("q", Act.QUIT, "tecla.sair"),
)

#: Teclas de paginação, acrescentadas só quando há mais de uma página.
PAGING: tuple[Key, ...] = (
    Key("n", Act.NEXT_PAGE, "tecla.proxima"),
    Key("a", Act.PREV_PAGE, "tecla.anterior"),
)

GLOBAL_KEYS = frozenset(k.key for k in GLOBAL if k.key)
RESERVED = GLOBAL_KEYS | frozenset(k.key for k in PAGING)


class KeyConflict(ValueError):
    """Duas acções a disputar a mesma tecla. Erro de programação, não de uso."""


def resolve(key: str, extra: tuple[Key, ...] = ()) -> Act | int | None:
    """Traduz o que a pessoa escreveu numa acção.

    Devolve um `Act`, ou um inteiro quando é uma escolha da lista, ou `None`
    quando não se reconhece. Aceita a tecla com ou sem espaços e em qualquer
    caixa, porque exigir precisão de digitação é uma forma gratuita de frustrar.
    """
    token = key.strip().lower()
    if token == "":
        return Act.DEFAULT
    if token.isdigit():
        return int(token)
    for candidate in (*extra, *GLOBAL, *PAGING):
        if candidate.key and candidate.key == token:
            return candidate.act
    return None


def bar(
    extra: tuple[Key, ...] = (),
    paging: bool = False,
    traduz=None,
) -> list[tuple[str, str]]:
    """O que a barra mostra neste ecrã: primeiro o específico, depois o global.

    `traduz` é uma função etiqueta -> texto. Sem ela, as etiquetas saem como
    estão — que é o que os testes de teclas querem, e o que mantém este módulo
    sem saber nada de línguas.
    """
    if traduz is None:
        def traduz(etiqueta: str) -> str:
            return etiqueta

    entries: list[tuple[str, str]] = []
    for candidate in extra:
        if candidate.shown:
            entries.append((candidate.key or "enter", traduz(candidate.label)))
    if paging:
        entries += [(k.key, traduz(k.label)) for k in PAGING]
    for candidate in GLOBAL:
        if candidate.shown:
            entries.append((candidate.key, traduz(candidate.label)))
    return entries


def check(extra: tuple[Key, ...]) -> None:
    """Levanta se as teclas de um ecrã colidirem entre si ou com as globais."""
    seen: set[str] = set()
    for candidate in extra:
        if not candidate.key:
            continue
        if candidate.key in seen:
            raise KeyConflict(
                f"a tecla {candidate.key!r} está atribuída duas vezes no mesmo ecrã"
            )
        if candidate.key in RESERVED:
            raise KeyConflict(
                f"a tecla {candidate.key!r} é global ({candidate.act.value}) "
                "e não pode ser reatribuída por um ecrã"
            )
        seen.add(candidate.key)


#: Quantas linhas da ajuda são válidas em qualquer ecrã. A frase que as conta
#: deriva daqui, em vez de ter o número escrito à mão.
GLOBAL_ROWS = 6


def describe(extra: tuple[Key, ...] = (), paging: bool = False) -> list[tuple[str, str]]:
    """Ajuda contextual: só as teclas válidas aqui, com o Enter explicado."""
    rows: list[tuple[str, str]] = []
    for candidate in extra:
        rows.append((candidate.key or "enter", candidate.label or candidate.act.value))
    if paging:
        rows += [(k.key, k.label) for k in PAGING]
    #: Um ecrã que dá um nome ao enter (`continuar`, `escrever`) já o explicou;
    #: a linha genérica aparecia a seguir e dizia a mesma coisa duas vezes.
    ja_explicado = any(k == "enter" for k, _ in rows)
    rows += [
        *([] if ja_explicado else [("enter", L(
            "a acção principal deste ecrã", "this screen's main action",
            "l'action principale de cet écran"))]),
        ("v", L("voltar um nível", "go back one level",
                "revenir d'un niveau")),
        ("i", L("voltar ao início", "back to the home screen",
                "retour à l'accueil")),
        ("/", L("procurar exercícios, conceitos e páginas",
                "search exercises, concepts and pages",
                "chercher exercices, concepts et pages")),
        ("?", L("esta ajuda", "this help", "cette aide")),
        ("q", L("sair do ft42", "quit ft42", "quitter ft42")),
        ("1-9", L("escolher da lista", "pick from the list",
                  "choisir dans la liste")),
    ]
    return rows
