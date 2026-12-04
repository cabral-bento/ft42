"""As palavras da interface, nas três línguas.

A biblioteca sempre teve três línguas; a interface não. Quem escolhia inglês
navegava em português, o que faz da escolha uma meia-escolha.

O catálogo é **dados**: um dicionário de chaves para as três traduções. Um ecrã
pede `ctx.t("menu.titulo")` e não sabe em que língua está. Há um teste que
exige as três línguas em todas as chaves, por isso uma chave nova sem tradução
não passa — é a única forma de isto não apodrecer.

O que **ainda** não está traduzido são os enunciados dos 788 exercícios, que
vivem nos packs em português. O mecanismo está aqui (`campo_traduzido`) e os
packs podem trazer `statement_en`; enquanto não trouxerem, mostra-se o
português com um aviso, em vez de se finged que está traduzido.
"""

from __future__ import annotations

IDIOMAS = ("pt", "en", "fr")

#: chave -> (pt, en, fr). A ordem é a de `IDIOMAS`.
TEXTOS: dict[str, tuple[str, str, str]] = {
    # -- teclas ------------------------------------------------------------
    "tecla.voltar": ("voltar", "back", "retour"),
    "tecla.inicio": ("início", "home", "accueil"),
    "tecla.procurar": ("procurar", "search", "chercher"),
    "tecla.ajuda": ("ajuda", "help", "aide"),
    "tecla.sair": ("sair", "quit", "quitter"),
    "tecla.proxima": ("próxima", "next", "suivante"),
    "tecla.anterior": ("anterior", "previous", "précédente"),
    "tecla.continuar": ("continuar", "continue", "continuer"),
    "tecla.continuar_onde": (
        "continuar onde ficaste", "pick up where you left off",
        "reprendre où tu t'es arrêté",
    ),
    "tecla.filtro": ("filtro", "filter", "filtre"),
    "tecla.dica": ("dica", "hint", "indice"),
    "tecla.solucao": ("solução", "solution", "solution"),
    "tecla.biblioteca": ("biblioteca", "library", "bibliothèque"),
    "tecla.saltar": ("saltar", "skip", "passer"),
    "tecla.declarar": ("já sei isto", "I know this", "je sais déjà"),
    "tecla.lingua": ("língua", "language", "langue"),
    "tecla.aspecto": ("aspecto", "look", "apparence"),
    "tecla.onde_estas": (
        "ir para onde estás", "go to where you are", "aller où tu en es",
    ),
    "tecla.caminho": (
        "continuar o caminho", "continue the path", "continuer le parcours",
    ),
    "tecla.como_testar": ("como testar", "how to test", "comment tester"),
    "tecla.escrever": ("escrever", "write", "écrire"),
    "tecla.pista": ("pista", "hint", "indice"),
    "tecla.ler_pagina": ("ler a página", "read the page", "lire la page"),
    # -- caminhos (o rasto no cabeçalho) -----------------------------------
    "crumb.inicio": ("início", "home", "accueil"),
    "crumb.lingua": ("língua", "language", "langue"),
    "crumb.aspecto": ("aspecto", "look", "apparence"),
    "crumb.cronometro": (
        "exame cronometrado", "timed exam", "examen chronométré",
    ),
    "crumb.progresso": ("progresso", "progress", "progression"),
    "crumb.percurso": ("percurso", "path", "parcours"),
    "crumb.projetos": ("projetos", "projects", "projets"),
    "crumb.biblioteca": ("biblioteca", "library", "bibliothèque"),
    "crumb.ajuda": ("ajuda", "help", "aide"),
    "crumb.procurar": ("procurar", "search", "chercher"),
    "crumb.ecra": ("ecrã", "screen", "écran"),
    # -- início ------------------------------------------------------------
    "menu.titulo": (
        "o que queres fazer", "what do you want to do", "que veux-tu faire",
    ),
    "menu.percurso": ("Percurso", "Path", "Parcours"),
    "menu.shell": ("Shell", "Shell", "Shell"),
    "menu.make": ("Makefile", "Makefile", "Makefile"),
    "menu.exame": ("Exames", "Exams", "Examens"),
    "menu.python": ("Python", "Python", "Python"),
    "menu.cronometro": (
        "Exame cronometrado", "Timed exam", "Examen chronométré",
    ),
    "menu.biblioteca": ("Biblioteca", "Library", "Bibliothèque"),
    "menu.projetos": ("Projetos", "Projects", "Projets"),
    "menu.progresso": ("Progresso", "Progress", "Progression"),
    "menu.aspecto": ("Aspecto", "Look", "Apparence"),
    "menu.lingua": ("Língua", "Language", "Langue"),
    "menu.detalhe.shell": (
        "o terminal, de pwd a scripts", "the terminal, from pwd to scripts",
        "le terminal, de pwd aux scripts",
    ),
    "menu.detalhe.make": (
        "de um alvo ao Makefile do libft",
        "from one target to libft's Makefile",
        "d'une cible au Makefile du libft",
    ),
    "menu.detalhe.exame": (
        "rank 02 a 06, importados e corrigidos",
        "ranks 02 to 06, imported and fixed",
        "rangs 02 à 06, importés et corrigés",
    ),
    "menu.detalhe.python": (
        "a linguagem e a disciplina de testes",
        "the language and the testing discipline",
        "le langage et la discipline des tests",
    ),
    "menu.detalhe.cronometro": (
        "{minutos} minutos com relógio, como o real",
        "{minutos} minutes on the clock, like the real one",
        "{minutos} minutes au chronomètre, comme le vrai",
    ),
    "menu.detalhe.biblioteca": (
        "{feitas}/{total} páginas · ler sobre um conceito",
        "{feitas}/{total} pages · read about a concept",
        "{feitas}/{total} pages · lire sur un concept",
    ),
    "menu.detalhe.projetos": (
        "{quantos} contratos · avaliar o que vais entregar",
        "{quantos} contracts · grade what you are about to submit",
        "{quantos} contrats · évaluer ce que tu vas rendre",
    ),
    "menu.detalhe.progresso": (
        "o que já fizeste, e onde tropeças mais",
        "what you have done, and where you trip most",
        "ce que tu as fait, et où tu trébuches le plus",
    ),
    "menu.detalhe.aspecto": (
        "{tema} · muda o que se desenha", "{tema} · changes what is drawn",
        "{tema} · change ce qui est dessiné",
    ),
    "menu.detalhe.lingua": (
        "tudo em {nome} · muda quando quiseres",
        "everything in {nome} · change whenever you like",
        "tout en {nome} · change quand tu veux",
    ),
    "menu.ajuda": (
        "Escreve o **número**. **Nada está trancado**: a ordem é uma "
        "sugestão, e qualquer exercício abre-se a qualquer momento.",
        "Type the **number**. **Nothing is locked**: the order is a "
        "suggestion, and any exercise opens at any time.",
        "Écris le **numéro**. **Rien n'est verrouillé** : l'ordre est une "
        "suggestion, et n'importe quel exercice s'ouvre à tout moment.",
    ),
    "menu.conceitos": (
        "conceitos dominados", "concepts mastered", "concepts maîtrisés",
    ),
    "menu.resolvidos": (
        "exercícios resolvidos", "exercises solved", "exercices résolus",
    ),
    "menu.por_construir": ("por construir", "not built yet", "à construire"),
    # -- percurso ----------------------------------------------------------
    "percurso.intro": (
        "**{quantos} projetos**, do libft ao Agent Smith. Entra por onde "
        "estás; nada aqui tranca nada.",
        "**{quantos} projects**, from libft to Agent Smith. Start where you "
        "are; nothing here locks anything.",
        "**{quantos} projets**, du libft à Agent Smith. Commence où tu en es ; "
        "rien ici ne verrouille rien.",
    ),
    "percurso.milestone": ("milestone", "milestone", "milestone"),
    "percurso.exercicios": ("exercícios", "exercises", "exercices"),
    "percurso.avaliavel": ("avaliável", "gradeable", "évaluable"),
    "percurso.legenda.feito": (
        "*✔ caminho feito*", "*✔ path done*", "*✔ parcours fini*",
    ),
    "percurso.legenda.comecado": (
        "*… começado*", "*… started*", "*… commencé*",
    ),
    "percurso.legenda.avaliavel": (
        "*avaliável = o motor sabe corrigir*",
        "*gradeable = the engine knows how to grade it*",
        "*évaluable = le moteur sait le corriger*",
    ),
    "percurso.pressupoe": (
        "o que isto pressupõe que saibas", "what this assumes you know",
        "ce que cela suppose que tu sais",
    ),
    "percurso.pagina": ("página", "page", "page"),
    "percurso.sem_material": (
        "sem material ainda", "no material yet", "pas encore de matériel",
    ),
    "percurso.caminho": ("caminho", "path", "parcours"),
    "percurso.manual": (
        "**{quantas}** páginas de manual", "**{quantas}** manual pages",
        "**{quantas}** pages de manuel",
    ),
    "percurso.produz": ("produz", "produces", "produit"),
    "percurso.versao": ("versão", "version", "version"),
    "percurso.ajuda": (
        "O **número** abre a página do conceito; **enter** continua nos "
        "exercícios de onde ficaste.",
        "The **number** opens the concept's page; **enter** continues the "
        "exercises where you left off.",
        "Le **numéro** ouvre la page du concept ; **enter** reprend les "
        "exercices où tu t'es arrêté.",
    ),
    "percurso.subject_exercicios": (
        "O subject tem **{quantos} exercícios** próprios; os daqui são o "
        "treino para eles.",
        "The subject has **{quantos} exercises** of its own; these are the "
        "training for them.",
        "Le sujet a **{quantos} exercices** à lui ; ceux d'ici en sont "
        "l'entraînement.",
    ),
    # -- níveis ------------------------------------------------------------
    "nivel.0": ("começar do zero", "starting from zero", "partir de zéro"),
    "nivel.1": ("iniciante", "beginner", "débutant"),
    "nivel.2": ("base", "basics", "bases"),
    "nivel.3": ("intermédio", "intermediate", "intermédiaire"),
    "nivel.4": ("avançado", "advanced", "avancé"),
    "nivel.5": ("perito", "expert", "expert"),
    "estado.nivel": (
        "nível {nivel} {rotulo} · {resolvidos}/{total} exercícios",
        "level {nivel} {rotulo} · {resolvidos}/{total} exercises",
        "niveau {nivel} {rotulo} · {resolvidos}/{total} exercices",
    ),
    # -- mensagens ---------------------------------------------------------
    "msg.numero_fora": (
        "Esse número não está na lista.", "That number is not on the list.",
        "Ce numéro n'est pas dans la liste.",
    ),
    "msg.numero_pagina": (
        "Esse número não está nesta página.",
        "That number is not on this page.",
        "Ce numéro n'est pas sur cette page.",
    ),
    "msg.tudo_feito": (
        "Fizeste o caminho todo deste projeto. Falta o projeto em si.",
        "You have done this project's whole path. The project itself is left.",
        "Tu as fait tout le parcours de ce projet. Reste le projet lui-même.",
    ),
    "msg.sem_material": (
        "Ainda não há material para **{nome}**. Está no mapa para não ser "
        "esquecido.",
        "There is no material for **{nome}** yet. It is on the map so it is "
        "not forgotten.",
        "Il n'y a pas encore de matériel pour **{nome}**. C'est sur la carte "
        "pour ne pas l'oublier.",
    ),
    "msg.indice_vazio": (
        "O índice dos projetos está vazio.", "The project index is empty.",
        "L'index des projets est vide.",
    ),
    # -- aspecto -----------------------------------------------------------
    "aspecto.titulo": (
        "escolhe o aspecto", "choose the look", "choisis l'apparence",
    ),
    "aspecto.simples": (
        "sóbrio, funciona em qualquer terminal",
        "plain, works in any terminal",
        "sobre, marche dans n'importe quel terminal",
    ),
    "aspecto.nerd": (
        "traços pesados, logótipo e ícones por trilho",
        "heavy lines, a logo and per-track icons",
        "traits épais, logo et icônes par piste",
    ),
    "aspecto.nota": (
        "A fonte é do teu terminal — isto escolhe **o que se desenha** com "
        "ela. Nada aqui usa glifos de Nerd Font: sem a fonte certa, "
        "apareceriam caixas vazias.",
        "The font belongs to your terminal — this chooses **what is drawn** "
        "with it. Nothing here uses Nerd Font glyphs: without the right font, "
        "you would get empty boxes.",
        "La police est celle de ton terminal — ceci choisit **ce qu'on dessine** "
        "avec elle. Rien ici n'utilise de glyphes Nerd Font : sans la bonne "
        "police, on verrait des carrés vides.",
    ),
    # -- conteúdo ainda só em português ------------------------------------
    "aviso.so_portugues": (
        "",
        "This exercise's text is still only in Portuguese. The interface and "
        "the library are in English.",
        "L'énoncé de cet exercice n'existe encore qu'en portugais. "
        "L'interface et la bibliothèque sont en français.",
    ),
}


class IdiomaError(KeyError):
    """Chave que não existe no catálogo. É um erro de programação."""


def t(chave: str, lang: str = "pt", **params) -> str:
    """O texto de uma chave, na língua pedida, com os parâmetros postos.

    Uma chave que não exista levanta erro em vez de devolver a chave: um ecrã
    a mostrar `menu.titulo` ao utilizador é pior do que um teste a falhar.
    """
    linha = TEXTOS.get(chave)
    if linha is None:
        raise IdiomaError(chave)
    indice = IDIOMAS.index(lang) if lang in IDIOMAS else 0
    texto = linha[indice] or linha[0]
    if params:
        return texto.format(**params)
    return texto


def talvez(chave: str, lang: str = "pt") -> str:
    """O texto da chave, ou a própria string se não for uma chave.

    Serve as etiquetas das teclas enquanto há ecrãs com palavras escritas à
    mão: uma etiqueta que esteja no catálogo é traduzida, uma que não esteja
    passa como está. Assim a tradução entra ecrã a ecrã sem partir nenhum.
    """
    if chave in TEXTOS:
        return t(chave, lang)
    return chave


def campo_traduzido(dados: dict, campo: str, lang: str) -> tuple[str, bool]:
    """Um campo de conteúdo na língua pedida, e se foi traduzido.

    Os packs podem trazer `statement_en` ou `statement_fr` ao lado do
    `statement`. Enquanto não trouxerem, devolve-se o português e um `False`,
    para quem mostra poder dizer que ainda não está traduzido — em vez de o
    esconder.
    """
    if lang != "pt":
        valor = dados.get(f"{campo}_{lang}")
        if valor:
            return str(valor), True
    return str(dados.get(campo, "")), lang == "pt"
