#!/usr/bin/env python3
"""No AI assistant signs a commit: the person who sends it is its author.

    python3 tools/autoria.py                 # this branch, against origin/main
    python3 tools/autoria.py BASE..HEAD      # these commits

It looks at the addresses and phrases that the tools write by themselves, never
at a first name: there are people called Claude.
"""

from __future__ import annotations

import re
import subprocess
import sys

#: Who signs: `Name <address>`, of an author, a committer or a trailer.
ASSISTENTE = re.compile(
    r"@anthropic\.com>|@openai\.com>|@cursor\.com>|@aider\.chat>|@devin\.ai>"
    r"|\bcopilot(-swe-agent)?(\[bot\])? <|\+copilot@users\.noreply"
    r"|(claude|codex|cursor|devin|gemini|jules)[\w-]*\[bot\]", re.I)
ASSINA = re.compile(
    r"^\s*(co-authored-by|signed-off-by|assisted-by|generated-by)\s*:", re.I)
#: The line some tools leave at the end of a message.
GERADO = re.compile(
    r"^\W*(generated|created|made|written) (with|by) \W*"
    r"(claude|codex|chatgpt|(github )?copilot|cursor|gemini|devin|aider)\b", re.I)


def creditos(pessoas: list[str], mensagem: str) -> list[str]:
    """What gives credit to an assistant in one commit."""
    linhas = mensagem.splitlines()
    return ([p for p in pessoas if ASSISTENTE.search(p)]
            + [linha.strip() for linha in linhas
               if GERADO.search(linha)
               or ASSINA.search(linha) and ASSISTENTE.search(linha)])


def main(args: list[str]) -> int:
    intervalo = args[0] if args else "origin/main..HEAD"
    feito = subprocess.run(
        ["git", "log", "-z", "--format=%h%n%an <%ae>%n%cn <%ce>%n%B", intervalo, "--"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if feito.returncode:
        print(feito.stderr.strip(), file=sys.stderr)
        return 2
    maus = 0
    for registo in filter(None, feito.stdout.split("\0")):
        commit, autor, quem_gravou, mensagem = registo.split("\n", 3)
        for credito in dict.fromkeys(creditos([autor, quem_gravou], mensagem)):
            maus += 1
            print(f"{commit}: {credito}")
    if maus:
        print("An assistant is not a contributor: take these out. See AGENTS.md.")
    return 1 if maus else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
