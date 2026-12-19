# Como funciona — notas de design

As decisões por trás do ft42: porque existe, o que o distingue, e as regras
que o motor impõe — cada uma nascida de um bug medido. O [README](../README.md)
é a vista rápida; esta página é o porquê.

## Porque não partimos da francinette nem do examshell

O ft42 inspirou-se em duas ferramentas, **sem copiar o código** de nenhuma:

- **francinette** — motor de 1174 linhas de Python, abandonada pelo autor, só
  testada em macOS. Deu as boas ideias: cópia que respeita o `.gitignore`,
  deteção automática do projeto, deteção de bónus pelo Makefile.
- **42_examshell** — 76 exercícios de exame dos ranks 02 a 06. Deu o modelo de
  prática e os argumentos de teste.

Medimos as duas sobre código real e ambas quebram a confiança, em sentidos
opostos.

**O examshell dava PASS a código que não compila.** O motor mata o tester por
timeout aos 10 s, o que deixa os binários `out1`/`out2` para trás. Na execução
seguinte o `gcc` falha e não escreve o `out2`; o binário obsoleto sobrevive, é
executado, e todos os diffs passam. Reproduzido com um `ft_strlen.c` que tem
`int i` sem ponto e vírgula: `PASSED 🎉`, exit code 0. Causa raiz: 56 dos 76
testers nunca verificavam o código de saída do compilador.

**A francinette dava FAIL a código correcto.** Reportou `Failed tests: strlcat`
sobre um `ft_strlcat` que comparámos com o `strlcat` do libbsd em 65 combinações
— zero divergências. O que ela viu foi um `15 byte(s) leaked` do
AddressSanitizer em `war-machine/tests/.../ft_strlcat/main.c:34`, que é um
`malloc(15)` no `main.c` **do próprio harness**, sem um único `free`. A fuga era
do teste e foi atribuída ao aluno.

Um falso PASS faz entregar com confiança errada. Um falso FAIL faz perder horas
a caçar um bug que não existe.

## Os quatro requisitos, e onde estão

| requisito | onde está |
|---|---|
| **corretude funcional** | oráculo em todos os trilhos, e harness por função nos projetos |
| **memory safety** | fase `memória` nos projetos e passagem com sanitizer nos 70 exames, com a culpa atribuída |
| **Norma 42** | fase `norma`, com o `norminette` e o âmbito limitado ao que entregas |
| **benchmark** | push_swap: 5 amostras por tamanho e a **nota** que tirarias |

A fase de memória foi a última a ser ligada, e a sua ausência era o maior buraco
da ferramenta: as flags do sanitizer existiam em `runner.SANITIZE`, o módulo que
atribui a culpa existia e estava testado — e **nada chamava nenhum dos dois**. O
pipeline só dizia ao aluno para correr o sanitizer ele próprio.

## O conceito central: atribuição

Cada veredito diz **de quem é a culpa**:

```python
Fault.STUDENT      # o teu código
Fault.HARNESS      # o código de teste
Fault.EXERCISE     # o enunciado ou a solução de referência
Fault.ENVIRONMENT  # runtime, libc, toolchain
Fault.UNKNOWN      # indeterminado — e na dúvida não se culpa ninguém
```

`core/attribution.py` lê a stack trace do ASan ou do valgrind, filtra os frames
de runtime e encontra o primeiro frame atribuível de dentro para fora. Se existir
um frame do aluno, a culpa é dele, mesmo que o `main()` seja do harness. Se só
existirem frames do harness, **não conta contra a pessoa**.

Os testes deste módulo usam a saída literal do LeakSanitizer que capturámos.

### Uma fuga segue a posse, não o acesso

A regra "culpar o frame mais interno" está certa para um **erro** — quem
desreferenciou o ponteiro inválido foi quem o fez. Para uma **fuga** está ao
contrário: uma função como o `ft_strdup` existe **para** alocar, e o que ela faz
é entregar a posse ao chamador.

    malloc ← ft_strdup(aluno) ← teste(harness)

Esta pilha é a mesma em dois casos diferentes: o teste não libertou o que
recebeu, ou o `ft_strdup` perdeu memória lá dentro. **A pilha não os
distingue.**

O que resolve a ambiguidade é uma premissa **verificada**: se o harness liberta
sempre o que recebe, o primeiro caso não existe. Há um teste que corre o harness
inteiro contra um libft real e falha se aparecer uma fuga — e é esse teste que
torna o `trust_harness=True` do pipeline legítimo. Sem ele, volta-se a seguir a
posse e na dúvida não se culpa ninguém.

Isto apanhou um bug meu: o `teste_ft_lstmap.c` passava `NULL` como `del` ao
`ft_lstclear`. O subject não define esse caso, e uma implementação correcta pode
fazer `if (!lst || !del) return;` — que não liberta nada. O harness leakava, e o
sanitizer reportava a fuga no `ft_lstnew` do aluno: o falso-FAIL da francinette,
reproduzido por mim.

### O bug nº1, que era invisível

`malloc(strlen(s))` sem o `+1` dá a **saída certa** — o `'\0'` escrito no byte a
mais quase sempre pertence a outra coisa do mesmo programa — e não rebenta.
Passava os 17 casos do `ft_strdup` sem uma queixa. Na moulinette, esse byte
pertence a outra coisa.

A passagem com sanitizer apanha-o. **O que ela não apanha**, e vale dizer: os
`main.c` dos exames vieram do examshell e usam buffers folgados (o do `ft_strcpy`
aloca 100 bytes para strings curtas), e um off-by-one que caia dentro desse
buffer não é um acesso inválido. Apertá-los tornaria o ft42 mais estrito que o
exame — a direcção do falso-FAIL — e por isso não se faz.

## A escada: de quem não sabe nada a quem sabe muito

`packs/curriculum.toml` tem **87 conceitos** em seis níveis, do "o que é um
terminal" ao "servir muitos clientes ao mesmo tempo". Cada conceito declara
pré-requisitos; cada exercício declara o que exige e o que ensina.

Isto também apanha erros de conteúdo. Três conceitos de Python estavam na escada
**sem nada que os ensinasse** — declaráveis, mas nunca conquistáveis. Um teste
percorre os quatro trilhos a partir de "abri o terminal" e falha se algum
exercício estiver trancado quando chega a sua vez.

Um conceito fica dominado quando passas um item que o ensina, **ou** quando o
declaras — para quem já sabe não ter de repetir o básico. Daí saem de graça:

- quem chega do zero vê **um** passo seguinte: "o que é um terminal";
- quem declara o nível salta direito ao que lhe interessa;
- "como chego a servir HTTP?" responde com a escada em ordem de estudo: 29
  passos do zero, 5 para quem domina o intermédio;
- um exercício acima do teu nível diz o que exige e por onde começar — **e abre-se
  igual**.

### Nada está trancado

**Qualquer exercício abre-se a qualquer momento, desde o primeiro arranque.** A
escada é uma sugestão e serve para responder «o que faço agora?»; nunca para
responder «não podes».

Houve uma versão com um ecrã de trancado à frente do exercício. Tinha uma saída
(`f`, fazer mesmo assim) e continuava errado: um ecrã à frente é uma porta, e
quem entrava para fazer uma coisa concreta não conseguia. O aviso passou para
**dentro** do exercício, ao lado do enunciado:

```
  ↑ aviso  isto costuma vir depois de: ponteiros, malloc, strings. b abre a
           página do conceito, j diz que já sabes — e ninguém te impede de o
           fazer agora.
```

A marca nas listagens é `↑` («vem acima de onde estás»), não um cadeado: um
cadeado desenhava uma parede onde não há nenhuma.

O `j` — e, fora da aplicação, `ft42 declarar makefile` ou `ft42 declarar
--nivel 2` — declara o que já sabes: tira o aviso, acerta a escada e muda o que
o `enter` propõe a seguir. As declarações ficam guardadas, arrastam os
pré-requisitos (quem diz saber ponteiros sabe variáveis) e desfazem-se com
`--esquecer`.

Não é batota: o que se declara não conta como conquistado nos números, e um
exercício feito fora de ordem é avaliado exactamente da mesma forma.

**A biblioteca é sempre livre.** As 228 páginas estão abertas desde o primeiro
arranque — ler nunca depende de progresso.

### A primeira pergunta é a língua

Quem abre a ferramenta pela primeira vez escolhe a língua antes de tudo:

```
 ESCOLHE A LÍNGUA · CHOOSE YOUR LANGUAGE · CHOISIS TA LANGUE
  • 1  português  46/46 páginas da biblioteca · activa
  · 2  English    46/46 páginas da biblioteca
  · 3  français   46/46 páginas da biblioteca
```

Uma vez só: depois de escolher, o ecrã **troca-se** pelo menu em vez de ficar
debaixo dele (senão o `i` voltaria aqui para sempre). Muda-se quando se quiser,
pela opção *Língua* do menu ou pelo `l` da biblioteca.

Honestidade: a **biblioteca** está nas três línguas; os **enunciados** dos
exercícios estão em português. O ecrã diz isso.

### O início é um menu, não um exercício

A primeira versão abria com «a seguir» e **um** exercício. Esse exercício é
sempre o primeiro destrancado do nível mais baixo — shell — e por isso quem
abria a ferramenta via shell e mais nada. Agora o início pergunta **o que queres
fazer** e lista tudo; o caminho guiado continua a existir, como **uma** das
opções: o `enter` leva ao exercício seguinte sem se decidir nada. O menu não se
reorganiza com o progresso — só as contagens mudam — porque um menu que muda de
forma obriga a reaprender a navegação a cada passo.

## Os testers de projeto, por dentro

`ft42 project` corre doze fases sobre uma **cópia isolada**: entregáveis,
ficheiros a mais, norma, build, funções proibidas, protótipos, símbolos, funções,
**memória**, programa e limpeza.

A ideia que torna isto possível é **o subject como dados**. Cada projeto declara
num `subject.toml` os ficheiros obrigatórios, as funções permitidas, os
protótipos e as regras do Makefile — e o relatório é o diff entre o contrato e a
realidade. É daí que saem as dicas do que falta. O contrato tem uma `version`,
porque os subjects mudam.

Os cinco contratos de C cobrem as **cinco formas diferentes** que os projetos do
Common Core têm, e cada forma precisou de uma peça nova:

| Projeto | A forma | O que exigiu |
|---|---|---|
| **libft** | biblioteca | harness com **as 43 funções** (34 obrigatórias + 9 de bónus), cada uma no seu processo: um `ft_strdup` que rebenta não leva consigo os testes das outras |
| **ft_printf** | biblioteca variádica | 70 casos comparados com o `printf` real — output **e** valor devolvido |
| **push_swap** | programa | não há saída certa: avalia-se **aplicando as operações** à pilha e vendo se fica ordenada |
| **get_next_line** | sem Makefile | `produces` opcional; compila-se com cinco valores de `-D BUFFER_SIZE`, de 1 a 1 000 000 |
| **Born2beroot** | configuração de uma VM | não se avalia de fora: gera um script de 38 verificações para correr **dentro** da máquina |

### Codexion — threads, com o log como oráculo

O Codexion (o philosophers com dongles, cooldown e escalonador `fifo`/`edf`)
usa o motor de C — entregáveis, norma, build, funções permitidas — e um
`verificar.py` que corre 12 simulações (e 7 invocações inválidas) e lê o log
de cada uma: o formato, dois dongles antes de compilar, vizinhos nunca a
compilar juntos, o cooldown, o burnout anunciado até 10 ms depois, o fim quando
todos compilaram, os argumentos inválidos recusados, as variáveis globais (pelo
`nm`) e as fugas (pelo valgrind). Os tempos dependem da máquina, por isso as
tolerâncias são largas e um burnout num caso viável só é falha se se repetir.

### Inception — lido de fora, auditado dentro da VM

O Inception tem um motor próprio (`core/composeprojeto.py`, `linguagem =
"docker"`) que lê o repositório sem Docker: **credenciais no git** (o que um
`git add .` levaria — o subject chumba por isso), `FROM` só Alpine/Debian com
versão e nunca `latest`, passwords nos Dockerfiles, `tail -f`/`sleep
infinity`/`while true`/`bash` como processo principal, o compose (build,
imagem com o nome do serviço, `restart`, rede, volumes com nome em
`/home/<login>/data`, só o nginx na 443), TLS só 1.2/1.3, o administrador sem
«admin», e o README com as quatro comparações. O que só se vê com a stack a
correr fica para o `auditoria.sh`, dentro da VM.

### Os projetos de Python — 17 contratos

Os módulos de Python (Growing Code ao FuncMage) e os projetos grandes
(A-Maze-ing, Fly-in, call me maybe, Pacman, RAG) têm um motor próprio,
`core/pyprojeto.py`, com `linguagem = "python"` no contrato. As fases:
entregáveis (e onde está o ficheiro, se estiver na pasta errada), lixo
(`__pycache__`, venvs), sintaxe, **funções e módulos autorizados lidos da AST**,
anotações e docstrings, `flake8` e `mypy` (com as flags do `make lint`),
Makefile, README e `.gitignore`, e **os exemplos do subject**.

Os contratos saíram dos subjects com o `tools/ler_subject.py` (factos, nunca o
texto) e o `tools/contrato_py.py`. A regra é não acusar código certo:

- um exemplo só compara a saída palavra por palavra (`exato = true`) depois de
  confirmado à mão que é determinista — o Growing Code todo é;
- quando só parte da saída está no subject (o que as funções do The Codex
  devolvem), verifica-se essa parte (`contem`) e a frase à volta é tua;
- um traceback pedido pelo subject (`ft_alembic_4`, `ft_kaboom_1`) não é falha;
- um `ModuleNotFoundError` de pandas ou pydantic é do **ambiente**, não teu;
- os erros do mypy que o subject provoca de propósito são avisos.

Cada contrato tem uma solução de referência nos testes que tem de passar sem
uma única falha. A lógica específica de um projeto não vive no núcleo: se existir
`packs/projetos/<id>/verificar.py`, o pipeline chama-a.

## Regras que o motor impõe, cada uma de um bug medido

- O binário de destino é apagado **antes** de compilar, e o exit code do
  compilador é sempre verificado → o falso PASS não volta.
- `-Wall -Wextra -Werror -std=gnu17`. O `gnu17` é deliberado: o subject oficial
  declara callbacks como `int (*cmp)()`, e do C23 em diante `()` passou a
  significar `(void)`, o que deixou exercícios sem compilar nem na referência.
- Comparação **sempre em processos separados**: o `write()` não tem buffer e o
  `printf` tem, por isso no mesmo processo os blocos saem trocados.
- Timeout mata o **grupo** de processos, não o subshell.
- As bibliotecas vão no **fim** da linha de ligação. Não é cosmético: o linker lê
  da esquerda para a direita, e uma biblioteca antes das fontes é descartada.
- **Não se compara com comportamento indefinido.** O `strncmp` compara-se pelo
  **sinal**, porque a norma C só define "menor, igual ou maior que zero"; e as
  `is*`/`toupper`/`tolower` comparam-se com a **definição do subject**, porque a
  libc com valores negativos é UB.
- O que o **git segue** é o que a moulinette vê: um `.o` ignorado pelo
  `.gitignore` não é entregue.

## Layout do terminal

**Tudo cabe de 40 a 120 colunas.** Uma linha que transborda não é só feia: o
terminal dobra-a sozinho e desalinha tudo o que vem depois, o que num ecrã de
exercício faz o diagnóstico parecer outro. Um teste desenha as 228 páginas da
biblioteca, a lista dos exercícios e o changelog inteiro em quatro larguras, e
falha se **uma** linha de prosa transbordar. As linhas de **código** ficam de
fora de propósito: dobrá-las ou cortá-las estraga-as, e algumas são saída
literal de programas que encurtar tornaria falsa.
