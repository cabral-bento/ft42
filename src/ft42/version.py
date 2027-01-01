"""ft42 version.

A single source of truth: `ft42 --versao`, `doctor` and the README read from here.
"""

VERSION = "2.3.0"

#: What changed, from newest to oldest. Each line is a phase of the plan in
#: docs/ROADMAP.md. The strings themselves are the Portuguese changelog shown to
#: the user (CHANGELOG_EN below is the English one), so they are product content.
CHANGELOG = (
    ("2.3.0", "ecrãs novos e mais simples: uma linha diz onde estás, e as "
              "seguintes o que aconteceu e o que carregar; todas as listas "
              "são iguais, e o número no ecrã é o lugar na lista; nos "
              "comandos o número continua a ser o do exercício, e ao saíres "
              "de um vês o comando que volta a ele, como ft42 shell 025; o "
              "nível deixou de aparecer no topo e a tecla k saiu; com um "
              "exame a decorrer, enter volta a ele a partir das listas, e os "
              "treinos não dão pista nem biblioteca; uma pergunta só é "
              "confirmada com y; se não escolheste um editor, abre o nano "
              "antes do vim; copiar a saída de um exemplo já não passa em "
              "cerca de 170 exercícios (105 de C, 34 de Python, 32 de shell e "
              "Makefile), e 20 de Python passaram a ler os dados: o que "
              "resolveste continua resolvido, mas o mesmo ficheiro pode "
              "falhar se o refizeres; respostas certas que falhavam já "
              "passam: guiões de shell que acabam num teste falso, espaços no "
              "fim da linha, make/149 e três de C (ft_strlcpy, fprime, "
              "ft_popen); em C, passar diz também o que não se conseguiu "
              "provar sobre a memória; nos projetos, o get_next_line passa a "
              "correr com vários BUFFER_SIZE e diz a linha que falha, e o "
              "mesmo erro aparece uma só vez; em Python sobes um nível de "
              "cada vez; Ctrl-C só para a correção, e um engano nas teclas "
              "não conta como tentativa; abrir o ft42 é mais rápido; podes "
              "voltar à 2.2.0 sem perder o progresso"),
    ("2.2.0", "8 exercícios novos, quatro de C e quatro de Python; cada "
              "trilho abre por temas e o C tem linha própria no menu; quando a "
              "resposta acaba, nada dela fica a correr, e fechar o terminal "
              "também para tudo; com o bubblewrap, os processos que uma "
              "resposta cria têm um limite; uma resposta certa com > >(...) em "
              "bash já não chumba; se falta uma ferramenta (make, cc, "
              "sed...), vês «Resposta não avaliada» e o que instalar, e não "
              "conta como tentativa; o instalador e o doctor dizem o que falta "
              "no teu sistema, com e sem sudo; podes voltar à 2.1.0 sem perder "
              "o progresso; quem vem da 2.1.0 mantém tudo o que resolveu, mas "
              "os totais de 21 projetos mudam (Libft de 172 para 162) e um "
              "projeto completo pode mostrar exercícios novos por fazer; o "
              "reset pergunta antes de apagar (num script, responde y) e, se o "
              "número existe em vários trilhos, pede o nome completo, como "
              "shell/005; o exercício copia_ficheiro confirma também o que "
              "acontece sem dados.txt e as permissões 0644; um algarismo em "
              "expoente, como ², já não faz o ft42 parar com um erro; várias "
              "mensagens escrevem singular ou plural em vez de «(s)»; a versão "
              "traz as somas de controlo e as licenças do que vai nos binários"),
    ("2.1.0", "exame do rank 03 em Python; os exercícios de Python que pedem "
              "uma função correm-na e veem o que ela devolve, e muitos de "
              "shell são corrigidos pelo que o guião faz; vários exercícios "
              "já não aceitam uma saída copiada, e 13 de Python passaram a "
              "ler entrada; o que não se conseguiu avaliar já não conta como "
              "falha, nem o mesmo ficheiro corrigido outra vez; colar uma "
              "resposta de várias linhas funciona; segurança: ft42 project já "
              "não usa a configuração do git do projeto que avalia, que podia "
              "correr um programa no teu computador"),
    ("2.0.1", "59 exercícios deixam de aceitar uma resposta errada que antes "
              "passava (28 de Makefile e shell, 16 de C, 15 de Python); em 11 "
              "do rank 01 de C, a memória que ficou por libertar passa a "
              "contar como erro; onde a verificação é nova, o enunciado di-lo"),
    ("2.0.0", "os comandos e as flags passam a ter so nome ingles -- os "
              "aliases bilingues sairam (ft42 rendu, percurso, --versao, ... "
              "deixam de funcionar), mas o conteudo e a ajuda continuam nas "
              "tres linguas; o exame cronometrado deixa de se escrever "
              "dentro da app e passa a correr como o drill, numa pasta e no "
              "teu editor com o grademe a corrigir; o ft42-packs passa a ter "
              "binarios para macOS e Windows, alem do Linux; e as variaveis "
              "do ft42 (ASAN_OPTIONS) voltam a chegar a jaula, por isso os "
              "exames deixam de chumbar, as vezes, referencias certas e os "
              "projetos recuperam o teto de memoria"),
    ("1.20.0", "nucleo nativo em Rust, opcional: o ft42-jail corre cada "
               "resposta com limites, timeout e um filtro seccomp ligado por "
               "omissao, e o ft42-packs le todo o conteudo; sem os binarios "
               "tudo corre em Python como antes. A jaula comeca com o ambiente "
               "vazio, e o doctor so diz que estas protegido quando o bwrap "
               "consegue mesmo isolar. O shell/126 deixa de chumbar respostas "
               "certas, e o README foi reorganizado"),
    ("1.19.0", "seguranca no modo sem bwrap (V4 e V5): a rede de "
               "seguranca passa a apanhar a escrita por redireccao para fora "
               "da pasta (echo x > /home/.../.bashrc), o find ... -delete e o "
               "/tmp partilhado; a indireccao por variaveis ou interpretadores "
               "continua a escapar, e a docstring diz isso -- a fronteira a "
               "serio e o bwrap"),
    ("1.18.0", "correcao de seguranca (V3): o output de um programa "
               "(ou de um projeto de outra pessoa) deixa de poder injectar "
               "sequencias de escape no terminal de quem avalia -- cada "
               "caractere de controlo e mostrado escapado, como o motor de "
               "Python ja fazia"),
    ("1.17.0", "correcoes de seguranca (V1 e V2 dos ataques ao proprio "
               "ft42): o compilador corre dentro da jaula e nao le a /home "
               "ao avaliar um projeto de outra pessoa, a copia descarta "
               "symlinks que saem da arvore, e cada processo tem teto de "
               "memoria e de tamanho de ficheiro"),
    ("1.16.0", "50 exercicios novos sobre codigo que se defende (13 de "
               "shell, 12 de Makefile, 13 de exame em C, 12 de Python); o "
               "make e os binarios dos projetos correm na jaula; saida "
               "limitada, ambiente limpo, o comportamento indefinido "
               "passa a ser visto, e cada caso de Python corre numa pasta "
               "limpa, com os argumentos sem passar pela shell"),
    ("1.15.0", "testers do Codexion (12 simulacoes lidas pelo log, globais, "
               "fugas) e do Inception (credenciais no git, Dockerfiles, "
               "compose, TLS, e um script de auditoria para a VM)"),
    ("1.14.0", "testers para os projetos de Python, lidos dos subjects: os "
               "modulos do Growing Code ao FuncMage e os projetos grandes, "
               "com autorizadas pela AST, flake8, mypy, Makefile e os "
               "exemplos do subject"),
    ("1.13.0", "o rendu ganha --watch, --exam com relogio, --review e --weak, "
               "e ficheiros de partida; comandos com nome ingles; progresso "
               "entre maquinas; aspecto ascii; casos de fronteira nos "
               "exames dos ranks 01 e 02; e navegar com as setas"),
    ("1.12.0", "tudo em ingles por omissao, com o portugues intacto; `ft42 "
               "rendu` pratica os exames como no examshell, numa pasta e no "
               "teu editor; e os exames dos ranks 03 a 05 passaram a ter "
               "testes a serio"),
    ("1.11.0", "o trilho de Makefile esta completo: 200 exercicios, do "
               "primeiro alvo ao Makefile que se entrega"),
    ("1.10.0", "70 exercicios de Makefile: as funcoes de texto e as "
               "condicionais, com as dependencias automaticas explicadas "
               "peca por peca -- 120 de 200"),
    ("1.9.0", "o trilho de shell esta completo: 200 exercicios, do `pwd` a um "
              "doctor de projeto com codigo de saida"),
    ("1.8.0", "60 exercicios de shell: sed e awk, e encontrar/arquivar/"
              "comparar ficheiros -- 140 de 200"),
    ("1.7.0", "30 exercicios de filtros de texto no trilho de shell (80 de "
              "200), e a suite passou a verificar a referencia de TODOS os "
              "exercicios em vez dos primeiros dez"),
    ("1.6.0", "acertar segue para o exercicio seguinte, com a explicacao do "
              "que acabaste de resolver -- que antes so aparecia a quem "
              "falhasse tres vezes"),
    ("1.5.0", "o trilho de Python esta completo: 200 exercicios em 12 "
              "conceitos, do print a asyncio, com 36 paginas de biblioteca "
              "em formato de man"),
    ("1.4.0", "conteudo: o trilho de Python passou de 10 para 115 exercicios "
              "em quatro conceitos novos, e a biblioteca ganhou 12 paginas em "
              "formato de man simplificado"),
    ("1.3.0", "nada está trancado: qualquer exercício abre-se a qualquer "
              "momento e o aviso vai dentro dele; e a primeira pergunta de "
              "quem chega é a língua"),
    ("1.2.0", "o início é um menu de escolhas e não o exercício seguinte: "
              "trilhos, exame cronometrado, biblioteca, projetos e progresso "
              "num número cada; e a língua muda-se de dentro da biblioteca"),
    ("1.1.0", "liberdade: um item trancado faz-se mesmo assim (`f`), declara-se "
              "o que já se sabe (`j`, ou `ft42 declarar`), e o início mostra "
              "todos os trilhos abertos"),
    ("1.0.0", "memory safety ligado de facto (ASan com a culpa atribuída pela "
              "posse) e o benchmark do push_swap a dar a nota, não um aviso"),
    ("0.9.0", "trilho de Python: oráculo com análise estática por AST, 10 "
              "exercícios e 9 páginas — 180 exercícios em quatro trilhos"),
    ("0.8.0", "biblioteca completa nas três línguas: 129 páginas, e o `ler` "
              "passou a tolerar plurais, acentos e nomes parciais"),
    ("0.7.0", "cinco contratos de projeto, as cinco formas que os projetos do "
              "Common Core têm; bónus do libft e get_next_line"),
    ("0.6.0", "modo de exame cronometrado, e testes funcionais de ft_printf "
              "(70 casos) e push_swap (23 casos)"),
    ("0.5.0", "testers de projeto: pipeline de 7 fases, contrato do libft e "
              "harness de 15 funções"),
    ("0.4.0", "70 exercícios de exame importados do 42_examshell e corrigidos"),
    ("0.3.0", "biblioteca com 43 páginas em português, navegável por conceito"),
    ("0.2.0", "50 exercícios de Makefile, avaliados pelo efeito de correr make"),
    ("0.1.0", "navegação com pilha, barra de teclas, paginação e procura"),
    ("0.0.1", "motor: atribuição de culpa, sandbox, escada de conceitos, "
              "50 exercícios de shell"),
)

#: The English changelog, by version. Portuguese stays in `CHANGELOG`, which is
#: the original; French falls back to English.
CHANGELOG_EN = {
    "2.3.0": "new and simpler screens: one line says where you are, the next "
             "ones what happened and what to press; all the lists look the "
             "same, and the number on the screen is the place in the list; in "
             "the commands the number is still the one of the exercise, and "
             "when you leave one you see the command that goes back to it, "
             "like ft42 shell 025; the level is no longer on top and the k "
             "key is gone; with an exam running, enter goes back to it from "
             "the lists, and practice gives no hint and no library; a "
             "question is only confirmed with y; if you chose no editor, nano "
             "opens before vim; copying the output of an example no longer "
             "passes in about 170 exercises (105 of C, 34 of Python, 32 of "
             "shell and Makefile), and 20 of Python now read their data: what "
             "you solved stays solved, but the same file may fail if you do "
             "it again; right answers that failed now pass: shell scripts "
             "that end in a false test, spaces at the end of a line, make/149 "
             "and three of C (ft_strlcpy, fprime, ft_popen); in C, a pass "
             "also says what could not be proved about the memory; in the "
             "projects, get_next_line now runs with several BUFFER_SIZE and "
             "says the line that fails, and the same error is shown once; in "
             "Python you go up one level at a time; Ctrl-C only stops the "
             "grading, and a slip on the keys does not count as an attempt; "
             "ft42 opens faster; you can go back to 2.2.0 without losing your "
             "progress",
    "2.2.0": "8 new exercises, four in C and four in Python; each track opens "
             "on its themes and C has its own line in the menu; when the "
             "answer ends, nothing of it keeps running, and closing the "
             "terminal also stops everything; with bubblewrap, the processes "
             "an answer creates have a limit; a right answer with > >(...) in "
             "bash no longer fails; if a tool is missing (make, "
             "cc, sed...), you see \"Answer not evaluated\" and what to "
             "install, and it does not count as an attempt; the installer and doctor "
             "say what is missing on your system, with and without sudo; you "
             "can go back to 2.1.0 without losing your progress; coming from 2.1.0 you "
             "keep all you solved, but the totals of 21 projects change (Libft "
             "from 172 to 162) and a complete project may show new exercises to "
             "do; reset asks before it erases (in a script, answer y) and, if "
             "the number exists in several tracks, asks for the full name, like "
             "shell/005; the exercise copia_ficheiro also checks what happens "
             "without dados.txt and the 0644 permissions; a superscript "
             "digit, like ², no longer stops ft42 with an error; several "
             "messages write singular or plural instead of \"(s)\"; the release "
             "has the checksums and the licences of what goes in the binaries",
    "2.1.0": "the rank 03 exam in Python; the Python exercises that ask for a "
             "function call it and look at what it returns, and many shell "
             "ones are graded by what the script does; several exercises no "
             "longer accept a copied output, and 13 Python ones now read "
             "input; what could not be graded no longer counts as a failure, "
             "nor does the same file graded again; pasting an answer of "
             "several lines works; security: ft42 project no longer uses the "
             "git configuration of the project it evaluates, which could run "
             "a program on your computer",
    "2.0.1": "59 exercises no longer accept a wrong answer that used to pass "
             "(28 Makefile and shell, 16 C, 15 Python); in 11 of the rank 01 "
             "C exercises, memory you never free now counts as an error; "
             "where the check is new, the statement says so",
    "2.0.0": "commands and flags now have English names only -- the bilingual "
             "aliases are gone (ft42 rendu, percurso, --versao, ... no longer "
             "work), but the content and help stay in all three languages; "
             "the timed exam is no longer typed inside the app and runs like "
             "the drill, in a folder and in your editor with grademe grading "
             "it; ft42-packs now ships binaries for macOS and Windows as well "
             "as Linux; and ft42's own variables (ASAN_OPTIONS) reach the "
             "jail again, so exams no longer fail correct references at "
             "random and projects get their memory cap back",
    "1.20.0": "an optional native core in Rust: ft42-jail runs each answer "
               "with limits, a timeout and a seccomp filter on by default, and "
               "ft42-packs reads all the content; without the binaries "
               "everything runs in Python as before. The jail starts from an "
               "empty environment, and doctor only says you are protected when "
               "bwrap can really isolate. shell/126 no longer fails correct "
               "answers, and the README was reorganized",
    "1.19.0": "security in the no-bwrap mode (V4 and V5): the safety "
               "net now catches redirection writes outside the folder "
               "(echo x > /home/.../.bashrc), find ... -delete and the shared "
               "/tmp; indirection via variables or interpreters still escapes, "
               "and the docstring says so -- the real boundary is bwrap",
    "1.18.0": "security fix (V3): a program's output (or someone "
               "else's project) can no longer inject escape sequences into "
               "the evaluator's terminal -- every control character is shown "
               "escaped, as the Python engine already did",
    "1.17.0": "security fixes (V1 and V2 from the attacks on ft42 "
               "itself): the compiler runs inside the jail and no longer "
               "reads /home when evaluating someone else's project, the copy "
               "drops symlinks that leave the tree, and every process has a "
               "memory and file-size cap",
    "1.16.0": "50 new exercises on code that defends itself (13 shell, "
               "12 Makefile, 13 C exam, 12 Python); projects' make and "
               "binaries run inside the jail; capped output, a clean "
               "environment, undefined behaviour is now seen, and each "
               "Python case runs in a clean folder, with its arguments "
               "kept away from the shell",
    "1.15.0": "testers for Codexion (12 simulations read through the log, "
              "globals, leaks) and Inception (credentials in git, "
              "Dockerfiles, compose, TLS, and an audit script for the VM)",
    "1.14.0": "testers for the Python projects, read from the subjects: the "
              "modules from Growing Code to FuncMage and the big projects, "
              "with authorized functions from the AST, flake8, mypy, the "
              "Makefile and the subject's examples",
    "1.13.0": "rendu gains --watch, --exam with a clock, --review and --weak, "
              "and starter files; English command names; progress across "
              "machines; an ascii look; boundary cases in the rank 01 and "
              "02 exams; and arrow-key navigation",
    "1.12.0": "everything in English by default, with Portuguese intact; "
              "`ft42 rendu` practises the exams like the examshell, in a "
              "folder and in your editor; and the rank 03 to 05 exams now "
              "have real tests",
    "1.11.0": "the Makefile track is complete: 200 exercises, from the first "
              "target to the Makefile you hand in",
    "1.10.0": "70 Makefile exercises: text functions and conditionals, with "
              "automatic dependencies explained piece by piece -- 120 of 200",
    "1.9.0": "the shell track is complete: 200 exercises, from `pwd` to a "
             "project doctor with an exit code",
    "1.8.0": "60 shell exercises: sed and awk, and finding/archiving/comparing "
             "files -- 140 of 200",
    "1.7.0": "30 text-filter exercises in the shell track (80 of 200), and the "
             "suite now checks the reference of EVERY exercise instead of the "
             "first ten",
    "1.6.0": "getting it right moves on to the next exercise, with the "
             "explanation of what you just solved -- which used to show only "
             "to those who failed three times",
    "1.5.0": "the Python track is complete: 200 exercises in 12 concepts, "
             "from print to asyncio, with 36 library pages in man format",
    "1.4.0": "content: the Python track went from 10 to 115 exercises in four "
             "new concepts, and the library gained 12 pages in simplified man "
             "format",
    "1.3.0": "nothing is locked: any exercise opens at any time and the "
             "warning goes inside it; and the first question for a newcomer "
             "is the language",
    "1.2.0": "the home screen is a menu of choices and not the next exercise: "
             "tracks, timed exam, library, projects and progress, one number "
             "each; and the language changes from inside the library",
    "1.1.0": "freedom: a locked item can be done anyway (`f`), you declare "
             "what you already know (`j`, or `ft42 declarar`), and the home "
             "screen shows every open track",
    "1.0.0": "memory safety really switched on (ASan with blame assigned by "
             "ownership) and the push_swap benchmark giving the grade, not a "
             "warning",
    "0.9.0": "Python track: an oracle with static analysis by AST, 10 "
             "exercises and 9 pages — 180 exercises in four tracks",
    "0.8.0": "the library complete in three languages: 129 pages, and `ler` "
             "now tolerates plurals, accents and partial names",
    "0.7.0": "five project contracts, the five shapes Common Core projects "
             "take; libft and get_next_line bonus",
    "0.6.0": "timed exam mode, and functional tests for ft_printf (70 cases) "
             "and push_swap (23 cases)",
    "0.5.0": "project testers: a 7-phase pipeline, the libft contract and a "
             "15-function harness",
    "0.4.0": "70 exam exercises imported from 42_examshell and corrected",
    "0.3.0": "a library with 43 pages in Portuguese, browsable by concept",
    "0.2.0": "50 Makefile exercises, graded by the effect of running make",
    "0.1.0": "navigation with a stack, a key bar, pagination and search",
    "0.0.1": "engine: blame assignment, sandbox, concept ladder, 50 shell "
             "exercises",
}
