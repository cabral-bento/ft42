"""Settings: the language, the look, and the folder of the answers.

And what is said on the menu about that folder: the question to who used ft42
before `work/` existed, asked once, and the one for when it is gone. What is
done is in `trabalho.py`; here it is only asked and told.
"""

from __future__ import annotations

from pathlib import Path

from .. import trabalho
from ..core.idioma import L
from . import keys, nav
from .keys import LETRAS, Act
from .screen import Canvas, torna_visivel
from .screens import (
    Aspecto, Language, _curto, _escreve_o_caminho, _nao_usei)


class Definicoes(nav.Base):
    """What is chosen once and stays. Enter goes back, as in the others."""

    crumb = "crumb.definicoes"

    def draw(self, ctx, canvas: Canvas) -> None:
        from ..core.library import LANG_NAMES
        from .tema import rotulo

        canvas.label(ctx.t("menu.definicoes"))
        ponto = ctx.palette.green("•")
        canvas.options([
            (ponto, "1", ctx.t("menu.lingua"),
             LANG_NAMES.get(ctx.lang, ctx.lang), False),
            (ponto, "2", ctx.t("menu.aspecto"), rotulo(ctx.tema.nome), False),
            (ponto, "3", L("Pasta", "Folder", "Dossier"),
             L("onde ficam as tuas respostas", "where your answers are kept",
               "où sont tes réponses"), False),
        ])
        canvas.blank().text(L("As tuas respostas estão em:",
                              "Your answers are in:",
                              "Tes réponses sont dans :"), indent="  ")
        _escreve_o_caminho(ctx, canvas, ctx.pasta)

    def on_key(self, ctx, action):
        ecras = (Language, Aspecto, EscolhePasta)
        if isinstance(action, int):
            if 1 <= action <= len(ecras):
                return nav.push(ecras[action - 1]())
            return nav.stay(ctx.t("lingua.fora"))
        return nav.POP if action is Act.DEFAULT else nav.STAY


class EscolhePasta(nav.Base):
    """The folder in use, and the others it can be. Nothing changes without a
    yes: the number only asks."""

    crumb = "crumb.pasta"

    def _opcoes(self, ctx) -> list[tuple[Path, str]]:
        clone, casa = trabalho.do_clone(), trabalho.da_home()
        opcoes = [(casa, L("na tua home", "in your home", "dans ton home"))]
        if clone is not None:
            opcoes.insert(0, (clone, L("na pasta do ft42", "in ft42's folder",
                                       "dans le dossier de ft42")))
        if ctx.pasta not in (clone, casa):
            opcoes.append((ctx.pasta, L("noutro sítio", "somewhere else",
                                        "ailleurs")))
        return opcoes

    def draw(self, ctx, canvas: Canvas) -> None:
        agora = trabalho.onde(ctx.dir)
        canvas.label(L("a pasta das tuas respostas",
                       "the folder of your answers",
                       "le dossier de tes réponses"))
        _escreve_o_caminho(ctx, canvas, agora.pasta)
        canvas.blank()
        if agora.manda in ("dir", "env"):
            quem = "--dir" if agora.manda == "dir" else "FT42_WORK"
            canvas.text(L(
                f"Quem a escolheu foi `{quem}`; sem ele, podes mudá-la aqui.",
                f"`{quem}` chose it; without it, you can change it here.",
                f"C'est `{quem}` qui l'a choisi ; sans lui, tu peux le changer "
                "ici."), indent="  ")
            return
        if agora.falta:
            canvas.text(ctx.palette.amber(L(
                "Não está lá. Se é de um disco, liga-o; ou escolhe outra.",
                "It is not there. If it is on a disk, plug it in; or choose "
                "another one.",
                "Il n'est pas là. S'il est sur un disque, branche-le ; ou "
                "choisis-en un autre.")), indent="  ").blank()
        canvas.options([
            (ctx.palette.green("•") if pasta == agora.pasta
             else ctx.palette.grey("·"), str(n), nome,
             L("é a que usas", "the one you use", "celui que tu utilises")
             if pasta == agora.pasta else _curto(pasta), False)
            for n, (pasta, nome) in enumerate(self._opcoes(ctx), 1)])
        canvas.blank().text(L(
            "Mudar copia as respostas e confere-as uma a uma. A pasta antiga "
            "nunca se apaga.",
            "Changing copies your answers and checks them one by one. The old "
            "folder is never deleted.",
            "Changer copie tes réponses et les vérifie une à une. L'ancien "
            "dossier n'est jamais supprimé."), indent="  ")
        if trabalho.do_clone() is not None:
            canvas.blank().text(L(
                "Se apagares a pasta do ft42, o que estiver dentro dela vai "
                "junto.",
                "If you delete ft42's folder, what is inside it goes too.",
                "Si tu supprimes le dossier de ft42, ce qu'il contient part "
                "avec."), indent="  ")

    def on_key(self, ctx, action):
        if action is Act.DEFAULT:
            return nav.POP
        agora, opcoes = trabalho.onde(ctx.dir), self._opcoes(ctx)
        if not isinstance(action, int) or agora.manda in ("dir", "env"):
            return nav.STAY
        if not 1 <= action <= len(opcoes):
            return nav.stay(ctx.t("lingua.fora"))
        destino = opcoes[action - 1][0]
        if agora.falta:
            return _recomeca(destino) if destino != agora.pasta \
                else _pergunta_se_recomeca(agora.pasta, destino)
        if destino == agora.pasta:
            return nav.stay(L("Já é essa.", "It is that one already.",
                              "C'est déjà celui-là."))
        if ctx.prova is not None:
            return nav.stay(_ha_exame())
        return _pergunta_se_muda(agora.pasta, destino)


def ao_abrir(ctx) -> nav.Step:
    """What the menu has to ask about the folder, if anything."""
    agora = trabalho.onde(ctx.dir)
    if agora.falta:
        return _pergunta_se_recomeca(agora.pasta, trabalho.outra())
    destino = trabalho.por_perguntar() if ctx.dir is None else None
    if destino is None:
        return nav.STAY
    return _pergunta_se_muda(agora.pasta, destino)


def _sitio() -> str:
    """How to get to the screen of the folder, from the menu."""
    return L("*Definições*", "*Settings*", "*Réglages*")


def _pergunta_se_muda(de: Path, para: Path) -> nav.Step:
    sim = LETRAS[Act.CONFIRM]
    return nav.pergunta(L(
        f"As tuas respostas estão em `{_curto(de)}`. Passá-las para "
        f"`{_curto(para)}`? **{sim}** copia e confere, e a antiga não se "
        f"apaga. Outra tecla deixa como está; muda-se em {_sitio()}.",
        f"Your answers are in `{_curto(de)}`. Move them to `{_curto(para)}`? "
        f"**{sim}** copies and checks them, and the old folder is not "
        f"deleted. Any other key leaves it as it is; {_sitio()} changes it.",
        f"Tes réponses sont dans `{_curto(de)}`. Les passer dans "
        f"`{_curto(para)}` ? **{sim}** les copie et les vérifie, sans "
        "supprimer l'ancien dossier. Une autre touche ne change rien ; "
        f"{_sitio()} permet de le faire."),
        "tecla.mudar_pasta", lambda ctx: _muda(ctx, de, para))


def _pergunta_se_recomeca(de: Path, para: Path) -> nav.Step:
    sim = LETRAS[Act.CONFIRM]
    ha = trabalho.tem_respostas(para)
    como = L("onde já há respostas", "which has answers already",
             "où il y a déjà des réponses") if ha \
        else L("vazia", "empty", "vide")
    return nav.pergunta(L(
        f"Não encontro a pasta das tuas respostas, `{_curto(de)}`. Se é de um "
        f"disco, liga-o e abre o ft42 outra vez. **{sim}** passa a usar "
        f"`{_curto(para)}`, {como}. Outra tecla não muda nada.",
        f"I cannot find the folder of your answers, `{_curto(de)}`. If it is "
        f"on a disk, plug it in and open ft42 again. **{sim}** starts using "
        f"`{_curto(para)}`, {como}. Any other key changes nothing.",
        f"Je ne trouve pas le dossier de tes réponses, `{_curto(de)}`. S'il "
        f"est sur un disque, branche-le et rouvre ft42. **{sim}** passe à "
        f"`{_curto(para)}`, {como}. Une autre touche ne change rien."),
        "tecla.mudar_pasta", lambda _ctx: _recomeca(para))


def _recomeca(para: Path) -> nav.Step:
    try:
        trabalho.recomeca(para)
    except OSError as erro:
        return nav.stay(_nao_usei(erro))
    return nav.stay(L(f"As respostas ficam agora em `{_curto(para)}`.",
                      f"Your answers are now kept in `{_curto(para)}`.",
                      f"Tes réponses sont maintenant dans `{_curto(para)}`."))


def _ha_exame() -> str:
    return L("Com um exame a decorrer, a pasta não muda. Acaba-o primeiro.",
             "The folder does not change while an exam is running. Finish it "
             "first.",
             "Le dossier ne change pas pendant un examen. Termine-le d'abord.")


def _muda(ctx, de: Path, para: Path) -> nav.Step:
    if trabalho.onde(ctx.dir).pasta != de:
        return nav.STAY  # another ft42 changed it since the question
    print("  " + ctx.palette.grey(L("a copiar…", "copying…",
                                    "copie en cours…")), flush=True)
    try:
        feito = trabalho.muda(ctx, para)
    except trabalho.ExameADecorrer:
        return nav.stay(_ha_exame())
    except OSError as erro:
        return nav.stay(L(
            f"{_nao_usei(erro)} Não mudei nada: as respostas continuam em "
            f"`{_curto(de)}`.",
            f"{_nao_usei(erro)} Nothing changed: your answers are still in "
            f"`{_curto(de)}`.",
            f"{_nao_usei(erro)} Rien n'a changé : tes réponses sont toujours "
            f"dans `{_curto(de)}`."))
    n = feito.ficheiros
    ditos = [L(
        f"Copiei e conferi {n} ficheiros. Usas agora `{_curto(para)}`; "
        f"`{_curto(de)}` ficou como estava. Fecha no editor os ficheiros que "
        "abriste de lá.",
        f"Copied and checked {n} files. You now use `{_curto(para)}`; "
        f"`{_curto(de)}` stays as it was. Close in your editor the files you "
        "opened from there.",
        f"{n} fichiers copiés et vérifiés. Tu utilises maintenant "
        f"`{_curto(para)}` ; `{_curto(de)}` reste tel quel. Ferme dans ton "
        "éditeur les fichiers ouverts de là-bas.")]
    #: ft42's own notes are not answers.
    lado = [p for p in feito.ao_lado if not p.name.startswith(".")]
    if lado:
        ditos.append(L(
            "Havia lá outras versões, que ficaram ao lado: ",
            "There were other versions there, kept beside them: ",
            "Il y avait d'autres versions, gardées à côté : ")
            + _nomes(lado, para))
    if feito.saltados:
        ditos.append(L("Não são ficheiros, e não os copiei: ",
                       "Not files, so not copied: ",
                       "Pas des fichiers, donc pas copiés : ")
                     + _nomes(feito.saltados, de))
    return nav.stay("\n\n".join(ditos))


def _nomes(caminhos: list[Path], pasta: Path) -> str:
    nomes = ", ".join(f"`{torna_visivel(str(p.relative_to(pasta)))}`"
                      for p in caminhos[:3])
    mais = len(caminhos) - 3
    return nomes + (L(f", e mais {mais}", f", and {mais} more",
                      f", et {mais} de plus") if mais > 0 else "") + "."
