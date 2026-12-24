"""The files a program created: read without being trapped, and compared.

A case with `creates` names them. The program ran in a box and what it left is
read from outside it, so nothing of it is trusted: a link would lead to a file
of the person's, a FIFO would wait forever, and `/dev/zero` never ends.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import NamedTuple

from .corretor import primeira_diferenca
from .gravar import TETO
from .idioma import L
from .verdict import Finding, Severity, comparacao


class Criado(NamedTuple):
    """One of the files, or why there is none."""

    dados: bytes = b""
    """Up to `TETO` bytes and one more: whoever passes it is not equal to a
    reference that does not."""
    falta: str = ""
    modo: int = 0
    """Its permissions, as `chmod` takes them."""

    @property
    def grande(self) -> bool:
        return len(self.dados) > TETO


def le(pasta: Path, nome: str) -> Criado:
    """The file `nome` of the folder where the program ran.

    No link is followed, not even one of a folder on the way.
    """
    aberta = -1
    try:
        aberta = os.open(pasta, os.O_RDONLY | os.O_DIRECTORY)
        *pelo_caminho, ultimo = nome.split("/")
        for parte in pelo_caminho:
            dentro = os.open(parte, os.O_RDONLY | os.O_DIRECTORY
                             | os.O_NOFOLLOW, dir_fd=aberta)
            os.close(aberta)
            aberta = dentro
        #: Before opening, because opening a device can already do something;
        #: and after, because it can be swapped in between.
        if (falta := _nao_e_ficheiro(os.stat(ultimo, dir_fd=aberta,
                                             follow_symlinks=False))):
            return Criado(falta=falta)
        with open(os.open(ultimo, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                          dir_fd=aberta), "rb") as ficheiro:
            info = os.fstat(ficheiro.fileno())
            if (falta := _nao_e_ficheiro(info)):
                return Criado(falta=falta)
            return Criado(ficheiro.read(TETO + 1) or b"",
                          modo=stat.S_IMODE(info.st_mode))
    except PermissionError:
        return Criado(falta=L(
            "Está lá, mas as permissões dele não deixam lê-lo.",
            "It is there, but its permissions do not allow reading it.",
            "Il est là, mais ses permissions ne permettent pas de le lire."))
    except OSError:
        return Criado(falta=L(
            "Quando o programa acabou, não estava lá nenhum ficheiro com este "
            "nome.",
            "When the program ended, there was no file with this name.",
            "À la fin du programme, aucun fichier ne portait ce nom."))
    finally:
        if aberta >= 0:
            os.close(aberta)


def _nao_e_ficheiro(info: os.stat_result) -> str:
    """Why this is not a regular file, or empty."""
    if stat.S_ISREG(info.st_mode):
        return ""
    que = (L("uma ligação", "a link", "un lien")
           if stat.S_ISLNK(info.st_mode) else
           L("uma pasta", "a folder", "un dossier")
           if stat.S_ISDIR(info.st_mode) else
           L("um FIFO", "a FIFO", "un FIFO")
           if stat.S_ISFIFO(info.st_mode) else
           L("outra coisa", "something else", "autre chose"))
    return L(f"Com este nome está {que}, e não um ficheiro normal.",
             f"There is {que} with this name, and not a regular file.",
             f"Sous ce nom se trouve {que}, et non un fichier normal.")


def le_todos(pasta: Path, nomes: tuple[str, ...]) -> dict[str, Criado]:
    return {nome: le(pasta, nome) for nome in nomes}


def referencia_sem_ficheiro(criados: dict[str, Criado]) -> str:
    """What is wrong with what the reference left, or empty: with nothing to
    compare with, the exercise is broken."""
    for nome, criado in criados.items():
        if criado.falta:
            return f"`{nome}`: {criado.falta}"
        if criado.grande:
            return L(f"`{nome}`: tem mais de 1 MB",
                     f"`{nome}`: it is over 1 MB",
                     f"`{nome}` : il dépasse 1 Mo")
    return ""


def compara(esperados: dict[str, Criado], obtidos: dict[str, Criado],
            texto: bool = False,
            permissoes: bool = False) -> Finding | None:
    """The first file that is not the reference's, without the case's name.

    With `texto`, one newline more or less at the end does not count, nor does
    `\\r\\n` in the place of `\\n`: Python reads both the same, and the
    statement does not choose. With `permissoes`, those count too: both sides
    ran with the same `umask`.
    """
    for nome, esperado in esperados.items():
        obtido = obtidos[nome]
        if obtido.falta:
            return Finding(
                severity=Severity.FAIL,
                title=L(f"o teu programa não criou o ficheiro `{nome}`",
                        f"your program did not create the file `{nome}`",
                        f"ton programme n'a pas créé le fichier `{nome}`"),
                why=obtido.falta,
                fix=L("Confirma o nome, e que o programa o cria e lá escreve "
                      "antes de acabar. Escrever só no ecrã não chega.",
                      "Check the name, and that the program creates it and "
                      "writes in it before it ends. Writing on the screen "
                      "only is not enough.",
                      "Vérifie le nom, et que le programme le crée et y écrit "
                      "avant de finir. Écrire seulement à l'écran ne suffit "
                      "pas."),
            )
        quer, veio = esperado.dados, obtido.dados
        if texto:
            quer, veio = _como_texto(quer), _como_texto(veio)
        if quer != veio and not (texto and (quer + b"\n" == veio
                                            or veio + b"\n" == quer)):
            #: Two different bytes never look the same.
            de, para = (d.decode("utf-8", "backslashreplace")
                        for d in (quer, veio))
            return Finding(
                severity=Severity.FAIL,
                title=L(f"o ficheiro `{nome}` não tem o conteúdo esperado",
                        f"the file `{nome}` does not have the expected "
                        "contents",
                        f"le fichier `{nome}` n'a pas le contenu attendu"),
                why=primeira_diferenca(de, para),
                fix=L("Corre o teu programa à mão e vê o que fica no "
                      f"ficheiro: `cat -e {nome}`.",
                      "Run your program by hand and look at what is left in "
                      f"the file: `cat -e {nome}`.",
                      "Lance ton programme à la main et regarde ce qui reste "
                      f"dans le fichier : `cat -e {nome}`."),
                evidence=comparacao(de, para),
            )
        if permissoes and esperado.modo != obtido.modo:
            return _outras_permissoes(nome, esperado.modo, obtido.modo)
    return None


def _outras_permissoes(nome: str, quer: int, veio: int) -> Finding:
    return Finding(
        severity=Severity.FAIL,
        title=L(f"o ficheiro `{nome}` não tem as permissões pedidas",
                f"the file `{nome}` does not have the permissions asked for",
                f"le fichier `{nome}` n'a pas les permissions demandées"),
        why=L(f"O conteúdo está certo. Esperava `{quer:04o}`, veio "
              f"`{veio:04o}`.",
              f"The contents are right. Expected `{quer:04o}`, got "
              f"`{veio:04o}`.",
              f"Le contenu est juste. `{quer:04o}` attendu, `{veio:04o}` "
              "obtenu."),
        fix=L("Quem cria o ficheiro escolhe-as: em C, no terceiro argumento "
              "do `open`. Escreve o número com o `0` à frente.",
              "Whoever creates the file chooses them: in C, in the third "
              "argument of `open`. Write the number with the `0` in front.",
              "Celui qui crée le fichier les choisit : en C, dans le "
              "troisième argument de `open`. Écris le nombre avec le `0` "
              "devant."))


def _como_texto(dados: bytes) -> bytes:
    return dados.replace(b"\r\n", b"\n")
