"""The interface words, in the three languages.

The library always had three languages; the interface did not. Whoever chose
English navigated in Portuguese, which makes the choice a half-choice.

The catalog is **data**: a dictionary of keys to the three translations. A
screen asks `ctx.t("menu.titulo")` and does not know which language it is in.
There is a test that requires all three languages on every key, so a new key
with no translation does not pass — it is the only way to keep this from rotting.

What is **not yet** translated are the statements of the exercises, which
live in the packs in Portuguese. The mechanism is here (`campo_traduzido`) and
the packs can bring `statement_en`; until they do, the Portuguese is shown with
a warning, instead of pretending it is translated.
"""

from __future__ import annotations

IDIOMAS = ("pt", "en", "fr")

#: The interface language when none is requested, or one that does not exist is
#: requested. Portuguese remains the content's **source** language (it is what
#: we fall back to when a translation is missing); the default is English.
OMISSAO = "en"

#: key -> (pt, en, fr). The order is that of `IDIOMAS`.
TEXTOS: dict[str, tuple[str, str, str]] = {
    # -- keys --------------------------------------------------------------
    "tecla.voltar": ("voltar", "back", "retour"),
    "tecla.menu": ("menu", "menu", "menu"),
    "tecla.procurar": ("procurar", "search", "chercher"),
    "tecla.ajuda": ("ajuda", "help", "aide"),
    "tecla.sair": ("sair", "quit", "quitter"),
    "tecla.setas": ("escolher", "choose", "choisir"),
    "tecla.abrir": ("abrir", "open", "ouvrir"),
    "tecla.proxima": ("próxima", "next", "suivante"),
    "tecla.anterior": ("anterior", "previous", "précédente"),
    "tecla.gravar": ("gravar", "save", "enregistrer"),
    "tecla.mais_texto": ("mais texto", "more text", "suite"),
    "tecla.texto_acima": ("texto acima", "text above", "plus haut"),
    "tecla.continuar": ("continuar", "continue", "continuer"),
    "tecla.continuar_onde": (
        "continuar onde ficaste", "pick up where you left off",
        "reprendre où tu t'es arrêté",
    ),
    "tecla.treinar": ("treinar", "practise", "s'entraîner"),
    "tecla.treinar_isto": (
        "treinar isto ({feitos} de {total} feitos)",
        "practise this ({feitos} of {total} done)",
        "s'entraîner ({feitos} sur {total} faits)",
    ),
    "tecla.sem_treino": (
        "sem exercícios: ver o tema", "no exercises: see the theme",
        "pas d'exercice : voir le thème",
    ),
    "tecla.ler_sobre": (
        "ler sobre isto", "read about this", "lire à ce sujet",
    ),
    "tecla.filtro": ("filtro", "filter", "filtre"),
    "tecla.lista_completa": (
        "lista completa", "full list", "liste complète",
    ),
    "tecla.biblioteca": ("biblioteca", "library", "bibliothèque"),
    "tecla.saltar": ("saltar", "skip", "passer"),
    "tecla.declarar": ("já sei isto", "I know this", "je sais déjà"),
    "tecla.marcar": (
        "marcar como sabido", "mark as known", "marquer comme connu",
    ),
    "tecla.ver_solucao": (
        "ver a solução", "see the solution", "voir la solution",
    ),
    "tecla.fechar_solucao": (
        "fechar a solução", "close the solution", "fermer la solution",
    ),
    "tecla.mudar_pasta": (
        "mudar de pasta", "change folder", "changer de dossier",
    ),
    "tecla.onde_estas": (
        "ir para onde estás", "go to where you are", "aller où tu en es",
    ),
    "tecla.caminho": (
        "continuar o caminho", "continue the path", "continuer le parcours",
    ),
    "tecla.como_testar": ("como testar", "how to test", "comment tester"),
    "tecla.corrigir": ("corrigir", "grade", "corriger"),
    "tecla.escrever": ("escrever", "write", "écrire"),
    "tecla.comecar": (
        "começar o exame", "start the exam", "commencer l'examen",
    ),
    "tecla.terminar": ("terminar o exame", "end the exam", "terminer l'examen"),
    "tecla.voltar_ao_exame": (
        "voltar ao exame", "back to the exam", "revenir à l'examen",
    ),
    "tecla.pista": ("pista", "hint", "indice"),
    "tecla.ler_pagina": ("ler a página", "read the page", "lire la page"),
    # -- breadcrumbs (the trail in the header) -----------------------------
    "crumb.inicio": ("menu", "menu", "menu"),
    "crumb.definicoes": ("definições", "settings", "réglages"),
    "crumb.pasta": ("pasta", "folder", "dossier"),
    "crumb.lingua": ("língua", "language", "langue"),
    "lingua.paginas": (
        "{feitas}/{total} páginas da biblioteca",
        "{feitas}/{total} library pages",
        "{feitas}/{total} pages de la bibliothèque",
    ),
    "lingua.activa": ("activa", "active", "active"),
    "lingua.nota": (
        "A **biblioteca** está nas três línguas. Os **enunciados** dos "
        "exercícios estão em português e em inglês; em francês, aparecem em "
        "inglês. Podes mudar sempre, em *Definições*, no menu.",
        "The **library** is in all three languages. Exercise **statements** "
        "are in English and Portuguese; in French, they are shown in English. "
        "You can always change it, in *Settings*, on the menu.",
        "La **bibliothèque** est dans les trois langues. Les **énoncés** des "
        "exercices existent en anglais et en portugais ; en français, ils "
        "s'affichent en anglais. Tu peux toujours changer, dans "
        "*Réglages*, au menu.",
    ),
    "lingua.fora": (
        "Esse número não está na lista.",
        "That number is not on the list.",
        "Ce numéro n'est pas dans la liste.",
    ),
    "lingua.escolhida": (
        "Biblioteca em {nome}.", "Library in {nome}.",
        "Bibliothèque en {nome}.",
    ),
    "crumb.aspecto": ("aspecto", "look", "apparence"),
    "crumb.cores": ("cores", "colours", "couleurs"),
    "crumb.logo": ("logótipo", "logo", "logo"),
    "crumb.exames": ("exames", "exams", "examens"),
    "crumb.exame": ("exame", "exam", "examen"),
    "crumb.resultado": ("resultado", "result", "résultat"),
    "crumb.lista": ("lista", "list", "liste"),
    "crumb.progresso": ("progresso", "progress", "progression"),
    "crumb.percurso": ("percurso", "path", "parcours"),
    "crumb.projetos": ("projetos", "projects", "projets"),
    "crumb.biblioteca": ("biblioteca", "library", "bibliothèque"),
    "crumb.ajuda": ("ajuda", "help", "aide"),
    "crumb.procurar": ("procurar", "search", "chercher"),
    "crumb.ecra": ("ecrã", "screen", "écran"),
    # -- home --------------------------------------------------------------
    "menu.titulo": (
        "o que queres fazer", "what do you want to do", "que veux-tu faire",
    ),
    "menu.percurso": ("Percurso", "Path", "Parcours"),
    "menu.shell": ("Shell", "Shell", "Shell"),
    "menu.make": ("Makefile", "Makefile", "Makefile"),
    "menu.c": ("C", "C", "C"),
    "menu.exame": ("Exames", "Exams", "Examens"),
    "menu.python": ("Python", "Python", "Python"),
    "menu.biblioteca": ("Biblioteca", "Library", "Bibliothèque"),
    "menu.projetos": ("Projetos", "Projects", "Projets"),
    "menu.progresso": ("Progresso", "Progress", "Progression"),
    "menu.definicoes": ("Definições", "Settings", "Réglages"),
    "menu.aspecto": ("Aspecto", "Look", "Apparence"),
    "menu.cores": ("Cores", "Colours", "Couleurs"),
    "menu.logo": ("Logótipo", "Logo", "Logo"),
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
    "menu.detalhe.c": (
        "da primeira letra às listas ligadas",
        "from the first letter to linked lists",
        "de la première lettre aux listes chaînées",
    ),
    "menu.detalhe.exame": (
        "rank 02 a 06, no teu editor",
        "ranks 02 to 06, in your editor",
        "rangs 02 à 06, dans ton éditeur",
    ),
    "menu.detalhe.python": (
        "a linguagem e a disciplina de testes",
        "the language and the testing discipline",
        "le langage et la discipline des tests",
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
    "menu.detalhe.definicoes": (
        "língua, aspecto, cores e pasta das respostas",
        "language, look, colours and the folder of your answers",
        "langue, apparence, couleurs et dossier des réponses",
    ),
    "menu.ajuda": (
        "Escreve o **número**. **Nada está trancado**: a ordem é uma sugestão.",
        "Type the **number**. **Nothing is locked**: the order is a suggestion.",
        "Écris le **numéro**. **Rien n'est verrouillé** : l'ordre est indicatif.",
    ),
    "menu.conceitos": (
        "conceitos dominados", "concepts mastered", "concepts maîtrisés",
    ),
    "menu.resolvidos": (
        "exercícios resolvidos", "exercises solved", "exercices résolus",
    ),
    "menu.por_construir": ("por construir", "not built yet", "à construire"),
    # -- themes ------------------------------------------------------------
    "tema.escolhe": (
        "escolhe um tema", "choose a theme", "choisis un thème",
    ),
    "tema.base": ("Para começar", "To start", "Pour commencer"),
    "tema.fundo": ("Mais fundo", "Go deeper", "Plus loin"),
    "tema.feitos": ("feitos", "done", "faits"),
    "tema.um": ("tema {n}", "theme {n}", "thème {n}"),
    "tema.aqui": ("estás aqui", "you are here", "tu es ici"),
    "tema.comeco_feito": (
        "começo feito", "start done", "début fait",
    ),
    "tema.a_meio": ("a meio", "under way", "en cours"),
    "tema.livre": (
        "nada está trancado", "nothing is locked", "rien n'est verrouillé",
    ),
    # -- ranks -------------------------------------------------------------
    "rank.antigo": (
        "C · currículo antigo", "C · old curriculum", "C · ancien cursus",
    ),
    "rank.antigos": (
        "{quantos} destes: C · currículo antigo",
        "{quantos} of these: C · old curriculum",
        "{quantos} de ceux-ci : C · ancien cursus",
    ),
    "rank.mini_serv": (
        "só se verifica a chamada sem argumentos",
        "only the call with no arguments is checked",
        "seul l'appel sans arguments est vérifié",
    ),
    "rank.aviso.01": (
        "Preparação em C. O ft42 não tem exame para o rank 01.\n"
        "Estes exercícios dão-te a base para o exame do rank 02.",
        "C practice. ft42 has no exam for rank 01.\n"
        "These exercises give you the basics for the rank 02 exam.",
        "Préparation en C. ft42 n'a pas d'examen pour le rank 01.\n"
        "Ces exercices te donnent les bases pour l'examen du rank 02.",
    ),
    "rank.aviso.python": (
        "O exame deste rank é em Python, e o ft42 ainda não o tem.\n"
        "O trilho de Python prepara a linguagem, não o formato.",
        "This rank's exam is in Python, and ft42 does not have it yet.\n"
        "The Python track teaches the language, not the exam format.",
        "L'examen de ce rank est en Python, et ft42 ne l'a pas encore.\n"
        "La piste Python prépare au langage, pas au format.",
    ),
    "rank.aviso.estimativa": (
        "Exercícios originais do ft42.\n"
        "O formato é a nossa melhor estimativa, não o oficial.",
        "Original ft42 exercises.\n"
        "The format is our best estimate, not the official one.",
        "Exercices originaux de ft42.\n"
        "Le format est notre meilleure estimation, pas l'officiel.",
    ),
    "rank.aviso.nenhuma": (
        "O ft42 ainda não prepara este exame.\n"
        "Confirma na tua escola em que linguagem é.",
        "ft42 does not prepare you for this exam yet.\n"
        "Check with your campus which language it uses.",
        "ft42 ne prépare pas encore cet examen.\n"
        "Vérifie auprès de ton campus dans quel langage il est.",
    ),
    "rank.treina_python": (
        "Os daqui são C · currículo antigo. Para treinares Python:",
        "The ones here are C · old curriculum. To practise Python:",
        "Ceux d'ici sont C · ancien cursus. Pour t'entraîner en Python :",
    ),
    "rank.so_o_mini_serv": (
        "Há um exercício, `mini_serv`, C · currículo antigo; "
        "só se verifica a chamada sem argumentos:",
        "There is one exercise, `mini_serv`, C · old curriculum; "
        "only the call with no arguments is checked:",
        "Il y a un exercice, `mini_serv`, C · ancien cursus ; "
        "seul l'appel sans arguments est vérifié :",
    ),
    "rank.qual": (
        "que exame vais fazer?", "which exam are you taking?",
        "quel examen vas-tu passer ?",
    ),
    "rank.detalhe.c": (
        "em C · {feitos}/{total} feitos · só treino",
        "in C · {feitos}/{total} done · practice only",
        "en C · {feitos}/{total} faits · entraînement seul",
    ),
    "rank.detalhe.exame": (
        "em C · {feitos}/{total} feitos · treino e exame",
        "in C · {feitos}/{total} done · practice and exam",
        "en C · {feitos}/{total} faits · entraînement et examen",
    ),
    "rank.detalhe.python": (
        "em Python · {feitos}/{total} dos primeiros exercícios",
        "in Python · {feitos}/{total} of the first exercises",
        "en Python · {feitos}/{total} des premiers exercices",
    ),
    "rank.detalhe.exame_python": (
        "em Python · {feitos}/{total} feitos · treino e exame",
        "in Python · {feitos}/{total} done · practice and exam",
        "en Python · {feitos}/{total} faits · entraînement et examen",
    ),
    "rank.detalhe.nenhuma": (
        "o ft42 ainda não prepara este exame",
        "ft42 does not prepare you for it yet",
        "ft42 ne prépare pas encore cet examen",
    ),
    "rank.treinar": ("Treinar", "Practise", "S'entraîner"),
    "rank.treinar_python": (
        "Treinar Python", "Practise Python", "S'entraîner en Python",
    ),
    "rank.exame": ("Fazer exame", "Take the exam", "Passer l'examen"),
    "rank.treinar_este": (
        "Treinar este exercício", "Practise this exercise",
        "S'entraîner sur cet exercice",
    ),
    "rank.outro_exame": (
        "Fazer outro exame", "Take another exam", "Passer un autre examen",
    ),
    "rank.lista": ("Ver a lista", "See the list", "Voir la liste"),
    "rank.lista_antiga": (
        "Ver os exercícios em C", "See the C exercises",
        "Voir les exercices en C",
    ),
    "rank.a_seguir": (
        "a seguir: {titulo}", "next: {titulo}", "ensuite : {titulo}",
    ),
    "rank.tudo_feito": (
        "está tudo resolvido", "everything is solved", "tout est résolu",
    ),
    "rank.sem_relogio": ("sem relógio", "no clock", "sans chrono"),
    "rank.do_exame": (
        "{minutos} minutos · só avanças quando passas",
        "{minutos} minutes · you only move on when you pass",
        "{minutos} minutes · tu n'avances que si tu réussis",
    ),
    "rank.a_decorrer": (
        "tens um a decorrer · faltam {falta}", "one is running · {falta} left",
        "un est en cours · reste {falta}",
    ),
    "rank.da_lista": (
        "os {total} exercícios deste rank", "this rank's {total} exercises",
        "les {total} exercices de ce rank",
    ),
    "rank.da_lista_antiga": (
        "{total}, do currículo antigo", "{total}, from the old curriculum",
        "{total}, de l'ancien cursus",
    ),
    "rank.nada_para_treinar": (
        "Já resolveste tudo o que havia para treinar aqui.",
        "You have solved everything there was to practise here.",
        "Tu as résolu tout ce qu'il y avait à travailler ici.",
    ),
    "rank.sem_treino": (
        "Há um exercício antigo em C, `mini_serv`: escreve "
        "`{k_search}mini_serv` para o veres. **{k_back}** volta aos outros "
        "ranks.",
        "There is one old exercise in C, `mini_serv`: type "
        "`{k_search}mini_serv` to see it. **{k_back}** goes back to the other "
        "ranks.",
        "Il y a un ancien exercice en C, `mini_serv` : écris "
        "`{k_search}mini_serv` pour le voir. **{k_back}** revient aux autres "
        "ranks.",
    ),
    # -- path --------------------------------------------------------------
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
    "percurso.vazio": (
        "O ft42 ainda não tem exercícios nem páginas para este projeto.",
        "ft42 has no exercises or pages for this project yet.",
        "ft42 n'a pas encore d'exercices ni de pages pour ce projet.",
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
    # -- levels ------------------------------------------------------------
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
    # -- messages ----------------------------------------------------------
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
    # -- look --------------------------------------------------------------
    "aspecto.titulo": (
        "escolhe o aspecto", "choose the look", "choisis l'apparence",
    ),
    "aspecto.simples": (
        "sóbrio, funciona em qualquer terminal",
        "plain, works in any terminal",
        "sobre, marche dans n'importe quel terminal",
    ),
    "aspecto.ascii": (
        "só ASCII, para terminais que desenham mal os símbolos",
        "ASCII only, for terminals that draw symbols badly",
        "ASCII seulement, pour les terminaux qui dessinent mal les symboles",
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
    "cores.titulo": (
        "escolhe as cores", "choose the colours", "choisis les couleurs",
    ),
    "cores.nota": (
        "As setas mostram, **enter** grava, **{k_back}** deixa como estava.",
        "The arrows show it, **enter** saves it, **{k_back}** leaves it as it "
        "was.",
        "Les flèches montrent, **entrée** enregistre, **{k_back}** sort sans "
        "rien changer.",
    ),
    "cores.poucas": (
        "Este terminal diz ter 16 cores, e aqui o fundo não se pinta: só mudam "
        "`contrast`, `safe` e `phosphor`.",
        "This terminal says it has 16 colours, and here the background is not "
        "painted: only `contrast`, `safe` and `phosphor` change.",
        "Ce terminal dit avoir 16 couleurs, et ici le fond n'est pas peint : "
        "seuls `contrast`, `safe` et `phosphor` changent.",
    ),
    "cores.sem": (
        "As cores estão desligadas neste terminal: a escolha grava-se, mas "
        "não se vê.",
        "Colours are off in this terminal: the choice is saved, but it does "
        "not show.",
        "Les couleurs sont désactivées dans ce terminal : le choix est "
        "enregistré, mais ne se voit pas.",
    ),
    "logo.titulo": (
        "escolhe o logótipo", "choose the logo", "choisis le logo",
    ),
    "logo.nota": (
        "Aparece no cabeçalho, quando cabe. As setas mostram, **enter** "
        "grava, **{k_back}** deixa como estava.",
        "It goes in the header, when it fits. The arrows show it, **enter** "
        "saves it, **{k_back}** leaves it as it was.",
        "Il va dans l'en-tête, s'il y a la place. Les flèches montrent, "
        "**entrée** enregistre, **{k_back}** sort sans rien changer.",
    ),
    # -- content still only in Portuguese ----------------------------------
    "aviso.so_portugues": (
        "",
        "This exercise's text is still only in Portuguese. The interface and "
        "the library are in English.",
        "L'énoncé de cet exercice n'existe encore qu'en portugais. "
        "L'interface et la bibliothèque sont en français.",
    ),
    #: Without the keys: the bar just below shows the ones that do something.
    "janela.indicador": (
        "linhas {primeira}–{ultima} de {total}",
        "lines {primeira}–{ultima} of {total}",
        "lignes {primeira}–{ultima} sur {total}",
    ),
    "erro.tecla": (
        "Não conheço '{nome}' aqui. **{k_help}** mostra as teclas deste ecrã.",
        "'{nome}' is not a key here. **{k_help}** shows this screen's keys.",
        "'{nome}' n'est pas une touche ici. **{k_help}** montre les touches de "
        "cet écran.",
    ),
    "erro.tecla_antiga": (
        "As teclas mudaram: em vez de '{nome}' é **{agora}** ({faz}).",
        "The keys changed: instead of '{nome}' it is **{agora}** ({faz}).",
        "Les touches ont changé : au lieu de '{nome}', c'est **{agora}** "
        "({faz}).",
    ),
    "erro.pista_agora": (
        "Não há mais texto para cima. A pista é **{k_hint}**.",
        "There is no more text above. The hint is **{k_hint}**.",
        "Il n'y a plus de texte au-dessus. L'indice, c'est **{k_hint}**.",
    ),
    "erro.primeiro_ecra": (
        "Este é o primeiro ecrã: **{k_quit}** sai do ft42.",
        "This is the first screen: **{k_quit}** quits ft42.",
        "C'est le premier écran : **{k_quit}** quitte ft42.",
    ),
    "erro.texto_aqui": (
        "Não conheço '{nome}': aqui escreve-se um número ou uma tecla. "
        "**{k_help}** mostra as teclas.",
        "'{nome}' means nothing here: this screen takes a number or a key. "
        "**{k_help}** shows the keys.",
        "'{nome}' ne veut rien dire ici : cet écran attend un numéro ou une "
        "touche. **{k_help}** montre les touches.",
    ),
    # -- command-line errors --------------------------------------------------
    "erro.comando": (
        "não conheço o comando '{nome}'",
        "unknown command '{nome}'",
        "commande inconnue '{nome}'",
    ),
    "erro.opcao": (
        "não conheço a opção '{nome}'",
        "unknown option '{nome}'",
        "option inconnue '{nome}'",
    ),
    "erro.valor": (
        "'{nome}' não é um dos valores possíveis: {validos}",
        "'{nome}' is not one of the possible values: {validos}",
        "'{nome}' n'est pas une des valeurs possibles : {validos}",
    ),
    "erro.valor_opcao": (
        "'{nome}' não serve para {opcao}: tem de ser um número",
        "'{nome}' does not work for {opcao}: it has to be a number",
        "'{nome}' ne convient pas pour {opcao} : il faut un nombre",
    ),
    "erro.talvez": (
        "querias dizer {sugestao}?",
        "did you mean {sugestao}?",
        "tu voulais dire {sugestao} ?",
    ),
    "erro.ajuda": (
        "`ft42 --help` mostra os comandos; `ft42 <comando> --help`, as opções",
        "`ft42 --help` lists the commands; `ft42 <command> --help`, the options",
        "`ft42 --help` liste les commandes ; `ft42 <commande> --help`, les "
        "options",
    ),
    "erro.argumentos": (
        "argumentos que não percebi: {resto}",
        "arguments I did not understand: {resto}",
        "arguments que je n'ai pas compris : {resto}",
    ),
    "erro.interno": (
        "algo correu mal: {erro}",
        "something went wrong: {erro}",
        "quelque chose s'est mal passé : {erro}",
    ),
    "erro.debug": (
        "corre outra vez com --debug para ver os pormenores",
        "run it again with --debug to see the details",
        "relance avec --debug pour voir les détails",
    ),
    # -- ft42 project -----------------------------------------------------------
    "proj.sem_contratos": (
        "não há contratos de projeto em packs/projetos/",
        "there are no project contracts in packs/projetos/",
        "il n'y a pas de contrats de projet dans packs/projetos/",
    ),
    "proj.pasta_nao_existe": (
        "a pasta {caminho} não existe",
        "the folder {caminho} does not exist",
        "le dossier {caminho} n'existe pas",
    ),
    "proj.nao_e_pasta": (
        "{caminho} é um ficheiro, não uma pasta",
        "{caminho} is a file, not a folder",
        "{caminho} est un fichier, pas un dossier",
    ),
    "proj.dica_pasta": (
        "corre dentro da pasta do projeto, ou dá o caminho: "
        "ft42 project ~/caminho/para/o/libft",
        "run it inside the project folder, or give the path: "
        "ft42 project ~/path/to/libft",
        "lance-le dans le dossier du projet, ou donne le chemin : "
        "ft42 project ~/chemin/vers/libft",
    ),
    "proj.nao_reconheci": (
        "não reconheci nenhum projeto em {caminho}",
        "I did not recognise any project in {caminho}",
        "je n'ai reconnu aucun projet dans {caminho}",
    ),
    "proj.contratos": (
        "contratos disponíveis: {lista}",
        "available contracts: {lista}",
        "contrats disponibles : {lista}",
    ),
    "proj.dica_subject": (
        "escolhe um à mão com --subject <id>",
        "pick one by hand with --subject <id>",
        "choisis-en un à la main avec --subject <id>",
    ),
    "proj.subject_desconhecido": (
        "não há nenhum contrato chamado '{nome}'",
        "there is no contract called '{nome}'",
        "il n'y a pas de contrat appelé '{nome}'",
    ),
    "proj.fase_desconhecida": (
        "não há nenhuma fase chamada '{nome}'",
        "there is no phase called '{nome}'",
        "il n'y a pas de phase appelée '{nome}'",
    ),
    "proj.dica_fases": (
        "vê-as com ft42 project --list-phases",
        "see them with ft42 project --list-phases",
        "vois-les avec ft42 project --list-phases",
    ),
    "proj.sem_auditoria": (
        "o {nome} não tem script de auditoria",
        "{nome} has no audit script",
        "{nome} n'a pas de script d'audit",
    ),
    "proj.so_vm": (
        "só os projetos que se avaliam dentro de uma VM têm",
        "only projects evaluated inside a VM have one",
        "seuls les projets évalués dans une VM en ont un",
    ),
    "proj.contrato": ("contrato {versao}", "contract {versao}",
                      "contrat {versao}"),
    "proj.isolada": (
        "avaliado numa cópia isolada",
        "evaluated on an isolated copy",
        "évalué sur une copie isolée",
    ),
    "proj.na_vm": ("auditoria dentro da VM", "audited inside the VM",
                   "audit dans la VM"),
    "proj.a_correr": ("a correr: {fase}", "running: {fase}",
                      "en cours : {fase}"),
    "proj.nada": ("nada a apontar", "nothing to point out", "rien à signaler"),
    "proj.limpo": (
        "sem falhas no que verifiquei", "no failures in what I checked",
        "aucune faute dans ce que j'ai vérifié",
    ),
    "proj.chumbava": ("chumbava", "would fail", "serait refusé"),
    "proj.inconclusivo": (
        "não consegui avaliar", "I could not evaluate it",
        "je n'ai pas pu l'évaluer",
    ),
    "proj.bloqueiam": ("{n} bloqueiam", "{n} blocking", "{n} bloquants"),
    "proj.falham": ("{n} falham", "{n} failing", "{n} en échec"),
    "proj.avisos": ("{n} avisos", "{n} warnings", "{n} avertissements"),
    "proj.dicas": ("{n} dicas", "{n} hints", "{n} indices"),
    "proj.casos": (
        "{passados}/{total} casos passaram",
        "{passados}/{total} cases passed",
        "{passados}/{total} cas réussis",
    ),
    "proj.escondidos": (
        "{n} achado(s) abaixo de --min escondido(s)",
        "{n} finding(s) below --min hidden",
        "{n} constat(s) sous --min masqué(s)",
    ),
    "proj.nota": ("nota sobre o subject", "note on the subject",
                  "note sur le sujet"),
    "proj.fases": ("fases", "phases", "phases"),
    "proj.bloqueante": (
        "corre sempre: sem ela não há nada para testar",
        "always runs: without it there is nothing to test",
        "tourne toujours : sans elle il n'y a rien à tester",
    ),
    "proj.dica": ("dica", "hint", "indice"),

}


#: The language the code speaks right now. `Context` and `main` set it; the
#: lower modules (the project tester, the checkers, the runners) do not receive
#: a context, so they read it from here through `L`.
ATUAL = OMISSAO


def define(lang: str) -> None:
    """Changes the code's language. An unknown one falls back to the default."""
    global ATUAL
    ATUAL = lang if lang in IDIOMAS else OMISSAO


def L(pt: str, en: str, fr: str | None = None) -> str:
    """A code sentence in the languages it has, chosen by the current one.

    The catalog (`t`) serves the interface, with keys and the three languages.
    The tester's and runners' messages are many, take parameters and only make
    sense next to the code that produces them; writing them right there, in the
    two languages, is what keeps them correct. French, when absent, falls back
    to English — the default language.
    """
    if ATUAL == "pt":
        return pt
    if ATUAL == "fr" and fr:
        return fr
    return en


def plural(n: int, singular: str, plural: str, lang: str | None = None) -> str:
    """The singular or plural form of a word, for a count of `n`.

    Messages used to write `1 attempt(s)`, which reads badly in all three
    languages. The caller passes both forms, because Portuguese and French
    do not pluralise by adding an `s` (`declaração`/`declarações`,
    `nouvelle tentative`/`nouvelles tentatives`):

        f"{n} {plural(n, 'attempt', 'attempts', 'en')}"

    `lang` says which language the forms are in; it defaults to the current
    one. It matters for zero: French keeps the singular (`0 tentative`),
    Portuguese and English take the plural (`0 tentativas`, `0 attempts`).
    Inside an `L(...)` call, pass it explicitly for each language, since all
    three strings are built before `L` chooses one.
    """
    if n == 1 or (n == 0 and (lang or ATUAL) == "fr"):
        return singular
    return plural


class IdiomaError(KeyError):
    """A key that does not exist in the catalog. A programming error."""


def t(chave: str, lang: str = OMISSAO, **params) -> str:
    """A key's text, in the requested language, with the parameters filled in.

    A key that does not exist raises an error instead of returning the key: a
    screen showing `menu.titulo` to the user is worse than a failing test.
    """
    linha = TEXTOS.get(chave)
    if linha is None:
        raise IdiomaError(chave)
    indice = IDIOMAS.index(lang if lang in IDIOMAS else OMISSAO)
    texto = linha[indice] or linha[0]
    if params:
        return texto.format(**params)
    return texto


def talvez(chave: str, lang: str = OMISSAO) -> str:
    """The key's text, or the string itself if it is not a key.

    It serves the key labels while there are screens with hand-written words: a
    label that is in the catalog is translated, one that is not passes through
    as it is. That way the translation enters screen by screen without breaking
    any.
    """
    if chave in TEXTOS:
        return t(chave, lang)
    return chave


def campo_traduzido(dados: dict, campo: str, lang: str) -> tuple[str, bool]:
    """A content field in the requested language, and whether it was translated.

    The packs can bring `statement_en` or `statement_fr` alongside the
    `statement`. Until they do, the Portuguese and a `False` are returned, so
    whoever displays it can say it is not translated yet — instead of hiding it.
    """
    if lang != "pt":
        valor = dados.get(f"{campo}_{lang}")
        if valor:
            return str(valor), True
    return str(dados.get(campo, "")), lang == "pt"
