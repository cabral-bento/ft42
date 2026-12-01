# ft42 — Plano de execução

Estado em 2026-11-30: **225 testes a passar**. Motor completo, 50 exercícios de
shell, CLI funcional. Falta a navegação a sério, três packs de conteúdo, a
biblioteca e os testers de projeto.

Este documento tem três partes: **o desenho da navegação** (a prioridade que
definiste), **as fases de execução passo a passo**, e **o registo de riscos** —
tudo o que pode correr mal e como evitar cada coisa.

---

## Parte 1 — Navegação

### O problema com o que existe hoje

O CLI actual funciona mas não se navega. Problemas concretos, medidos a usá-lo:

| Problema | Consequência |
|---|---|
| `ft42 list` imprime 50 linhas de uma vez | não cabe no ecrã, perde-se o início |
| O menu tem 5 opções e nenhuma hierarquia | quando houver 5 packs e a biblioteca, não escala |
| Dentro de um exercício usam-se `:pista`; no menu usam-se números | duas gramáticas diferentes para a mesma ferramenta |
| Não há "voltar" | sair de um exercício termina a sessão inteira |
| Não há procura | para achar o exercício de pipes é preciso ler os 50 |
| Nada diz onde estás | depois de três ecrãs, perde-se o fio |

### O modelo: pilha + barra fixa

Duas regras que resolvem tudo o resto:

1. **A pessoa nunca tem de decorar nada.** As teclas válidas estão sempre
   visíveis no fundo do ecrã.
2. **A pessoa nunca fica sem saída.** `v` (voltar) funciona em qualquer ecrã,
   porque a navegação é uma pilha; `i` vai ao início de qualquer profundidade.

```
┌──────────────────────────────────────────────────────────────────────┐
│ ft42                                        nível 2 · 23/50 · 00:14  │
│ início › shell › nível 1 › 022 Remover repetidos                     │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  O ficheiro `votos.txt` tem nomes repetidos, por ordem aleatória.    │
│                                                                      │
│  Imprime cada nome uma só vez, por ordem alfabética.                 │
│                                                                      │
│  > sort votos.txt | uniq_                                            │
│                                                                      │
├──────────────────────────────────────────────────────────────────────┤
│ enter submeter   p pista   b biblioteca   v voltar   ? ajuda   q sair│
└──────────────────────────────────────────────────────────────────────┘
```

A linha de cima diz **quem sou e como vou**. A segunda diz **onde estou**. A de
baixo diz **o que posso fazer aqui**. O meio é o conteúdo. Isto não muda nunca,
em nenhum ecrã.

### Teclas: as mesmas em todo o sítio

| Tecla | Em qualquer ecrã |
|---|---|
| `enter` | a acção óbvia deste ecrã (continuar, submeter, abrir) |
| `v` | voltar um nível |
| `i` | início |
| `/` | procurar em tudo |
| `?` | ajuda do ecrã onde estás |
| `q` | sair (pergunta se estiveres a meio de um exercício) |
| `1`-`9` | escolher da lista visível |
| `n` / `a` | página seguinte / anterior |

Sete teclas. Nada mais. Um exercício acrescenta `p` (pista), `s` (solução) e
`b` (biblioteca), e esses três aparecem na barra só nesse ecrã.

### Os ecrãs

```
início
├── continuar            ← enter: vai direto ao próximo exercício
├── trilhos
│   ├── shell            50 exercícios
│   ├── makefile         50 exercícios      (fase 2)
│   ├── exames           rank 02–06         (fase 4)
│   └── projetos         libft, printf, …   (fase 5)
├── biblioteca           navegável por conceito   (fase 3)
├── progresso            escada + onde tropeças
└── ajustes              língua, nível declarado, isolamento
```

Dentro de um trilho: lista paginada de 12, com filtros (`todos`, `por fazer`,
`falhados`, `por nível`). Dentro de um exercício: o enunciado e a resposta.

### A decisão que mais importa para a facilidade

**`enter` no início resolve o caso comum sem uma única decisão.** Quem abre o
ft42 para praticar carrega `enter` e está a trabalhar. Os menus existem para
quem quer escolher, não para obrigar a escolher.

### O que é preciso construir

| # | Peça | O que faz |
|---|---|---|
| 1.1 | `ui/screen.py` | cabeçalho, migalhas, barra de teclas, moldura, largura |
| 1.2 | `ui/keys.py` | tabela única de teclas; uma tecla só pode ter um significado |
| 1.3 | `ui/nav.py` | pilha de navegação: `push`, `pop`, `home` |
| 1.4 | `ui/paginate.py` | listas de qualquer tamanho em páginas |
| 1.5 | `ui/search.py` | índice único de exercícios, conceitos e páginas |
| 1.6 | `ui/screens/*.py` | um ficheiro por ecrã, todos com a mesma assinatura |
| 1.7 | reescrever `cli.py` | passa a ser só o arrancador e o encaminhamento |
| 1.8 | testes de navegação | invariantes: sem becos, teclas consistentes, larguras |

---

## Parte 2 — Fases de execução

Cada fase termina com algo utilizável. Não há fase que deixe o projeto pior do
que estava.

### ✅ Fase 1 — Navegação (concluída 2026-11-30)

**Porquê primeiro:** três packs e uma biblioteca em cima da navegação actual
tornam-na inutilizável, e reescrevê-la depois obriga a refazer os ecrãs todos.

**Passos:**

1. `ui/screen.py` com medição de largura real (não `len()` — emoji e acentos
   ocupam mais de uma coluna).
2. `ui/keys.py` com a tabela, e um teste que falha se duas acções no mesmo ecrã
   partilharem uma tecla.
3. `ui/nav.py` com a pilha, e um teste que, partindo de cada ecrã, chega ao
   início só com `v`.
4. `ui/paginate.py`, e a lista de 50 passa a 12 por página.
5. `ui/search.py` sobre os 50 exercícios e 79 conceitos; `/pipe` encontra.
6. Os ecrãs, um a um, do início para as folhas.
7. `cli.py` reduzido a arrancador.
8. Testes a 40, 80 e 200 colunas, com e sem cor.

**Pronto quando:** alguém que nunca viu a ferramenta chega a um exercício, falha,
pede pista, vai à biblioteca, volta e resolve — sem instruções e sem decorar
teclas.

**Feito.** `ui/screen.py` (largura real, cores, moldura, ênfase), `ui/keys.py`
(tabela única com teste de colisão), `ui/nav.py` (pilha), `ui/paginate.py`,
`ui/search.py` (sem acentos e por prefixo de palavra), `ui/screens.py` (9 ecrãs)
e `app.py` (laço único). O `cli.py` desceu de 491 linhas de tudo-misturado a 200
de arranque e encaminhamento. **291 testes.**

Quatro bugs apanhados pelos próprios testes e pela travessia:
- a listagem passava uma coluna (subtraía 4 em vez de 5 do molde da linha);
- a barra de teclas partia em duas metades e a 40 colunas ainda passava — passou
  a empacotar em quantas linhas forem precisas, porque uma tecla cortada fora é
  uma tecla que a pessoa tem de decorar;
- a procura não encontrava prefixos de palavra: `redirec` não achava
  "redirecionar", e quem não sabe a forma exacta é exactamente quem precisa;
- **o exercício tinha dois modos invisíveis**: era preciso carregar enter e só
  depois escrever. Numa travessia, `ls` — resposta válida ao exercício 002 — foi
  lido como tecla desconhecida. Agora o que se escreve **é** a resposta; só um
  caractere único conta como tecla, e nenhum comando de shell tem uma letra só.

### ✅ Fase 2 — Pack de Makefile (concluída 2026-11-30)

**Passos:**

1. `core/makeex.py`: mesma avaliação por oráculo, mas o que se compara é o efeito
   de correr `make` — ficheiros gerados, ordem de compilação, recompilação
   selectiva, `clean`/`fclean`/`re`, e se faz *relink*.
2. Os 50, em quatro ficheiros temáticos:
   - 001–012 nível 1: primeiro alvo, dependências, `all`, variáveis
   - 013–026 nível 2: `.o` a partir de `.c`, `clean`, `fclean`, `re`, `.PHONY`
   - 027–042 nível 3: regras automáticas, `$@`/`$<`/`$^`, wildcards, subpastas
   - 043–050 nível 3: bibliotecas estáticas, recursão, flags, erros comuns
3. Teste: cada solução de referência passa; cada resposta errada típica falha.
4. Ligar os conceitos `makefile`, `makefile-variaveis` e `biblioteca-estatica`
   que já existem no currículo.

**Pronto quando:** fazer os 50 domina os três conceitos de Makefile e um
Makefile de libft escrito do zero passa à primeira.

**Feito.** `core/makeex.py` compara o **transcrito** de uma sequência de
comandos — para cada passo, o código de saída e que ficheiros nasceram, mudaram
ou desapareceram. Comparar o output do `make` não serviria: as linhas de
compilação dependem das flags e duas soluções correctas imprimem coisas
diferentes. O transcrito cobre de uma vez o relink, a recompilação selectiva e
o `clean`/`fclean`/`re`.

50 exercícios em 4 ficheiros (12 nível 1, 14 nível 2, 24 nível 3), 11 conceitos
novos na escada, e os ecrãs generalizados para servir qualquer trilho sem saber
qual é. **366 testes.**

Três achados ao construir:
- o exercício 004 **não testava a sua própria lição**: um alvo sem dependências
  também não faz relink, e o problema real é nunca recompilar quando a fonte
  muda. O caso passou a tocar na fonte e a exigir a recompilação;
- a cadeia de conceitos estava invertida — `makefile` vinha antes das variáveis,
  o que deixava o exercício 032 a exigir o conceito que ele próprio ensina. A
  ordem passou a seguir a de ensino: variáveis → automáticas → padrão → projeto;
- a indentação com espaços ganhou veredito próprio, porque a mensagem do make
  (`missing separator`) não diz nada sobre tabs.

### ✅ Fase 3 — Biblioteca (concluída 2026-11-30) (português feito 2026-11-30; en e fr pendentes)

A maior peça, e a única que é escrita de conteúdo em vez de engenharia.

**Passos:**

1. `core/library.py`: páginas em markdown, uma por conceito, resolvidas por
   língua com recuo para português quando a tradução falta.
2. Estrutura: `packs/library/<conceito>.<lingua>.md`.
3. Escrever as páginas **puxadas pelos exercícios**: só nasce a página que um
   exercício já referencia. Nunca se escreve teoria que ninguém usa.
4. Ecrã de biblioteca navegável pela escada de conceitos, com `b` a saltar do
   exercício para a página certa.
5. Teste de paridade: se existe `x.pt.md`, os títulos de secção têm de bater com
   `x.en.md` e `x.fr.md` — senão as traduções divergem em silêncio.
6. Tradução em duas vagas: primeiro os 79 conceitos em português, depois en e fr.

**Pronto quando:** qualquer exercício falhado tem uma página que o explica, e a
pessoa não precisa de abrir o navegador.

**Primeira vaga feita.** `core/library.py`, `ui/screens.py` com `LibraryIndex` e
`LibraryPage`, a tecla `b` a saltar do exercício para a página certa, e os
comandos `ft42 ler <conceito>` e `ft42 lingua <pt|en|fr>`.

**37 páginas em português, ~15 000 palavras.** A cobertura é exacta: os 100
exercícios referenciam 26 conceitos e, com os pré-requisitos, 37 — e são
exactamente esses que têm página. Dois testes prendem as duas pontas: nenhuma
página puxada falta, e nenhuma página existe sem um exercício que a puxe. É o
que impede a biblioteca de crescer sem fim.

O português é a língua de recuo: uma tradução em falta mostra a página
portuguesa com um aviso, em vez de um ecrã vazio.

**Falta:** as traduções para inglês e francês (74 páginas). O mecanismo está
pronto e testado — `coverage()` já reporta `en` e `fr` a zero, e o teste de
paridade apanha uma secção perdida numa tradução.

**Decisão de ordem:** a segunda vaga passa para depois das fases 4, 5 e 7. A
razão é que essas fases acrescentam exercícios que puxam conceitos novos, logo
páginas novas — traduzir antes seria traduzir duas vezes. Traduz-se uma vez,
quando o conjunto de páginas estiver estável.

### ✅ Fase 4 — Exames (concluída 2026-11-30, incluindo o modo cronometrado)

**Passos:**

1. Importar os 76 exercícios do fork já corrigido em `~/Documents/42_examshell`.
2. Converter os `tester.sh` para o formato de casos do ft42, aproveitando o
   trabalho da Fase 1 do examshell (compilação verificada, sinais, timeout).
3. Acrescentar o modo cronometrado, como no exame real.
4. Marcar os exercícios extra como opcionais, com um filtro na lista.

**Feito.** `core/cex.py` (oráculo de C), `core/cpack.py`, e
`tools/importar_exames.py`, que se guarda para reimportar quando o upstream
acrescentar exercícios.

**70 exercícios, 439 casos de teste.** O que se importou foram os **argumentos**
— centenas de casos pensados por quem escreveu os exercícios, e a única coisa
difícil de recriar. O `tester.sh` original foi descartado, porque era
precisamente a parte errada: não verificava a compilação, descartava o stderr e
não distinguia um crash de um output vazio. Cinco exercícios ficaram de fora por
não terem solução de referência (`scanf`, `tsp`, `vbc`, `argo`, `mini_serv`
parcialmente) — sem referência não há oráculo.

Acrescentou-se a verificação de **funções proibidas** por `nm -u`, que o
examshell nunca fazia, e seis páginas novas de biblioteca sobre ponteiros e
memória, que os exames passaram a puxar (43 páginas no total).

Quatro achados, dois deles estruturais:

- **os exames estavam trancados para sempre.** Exigiam conceitos de C que
  nenhum trilho ensinava, e o trilho de Makefile exigia `compilar` sem ninguém o
  ensinar — os testes de cada pack mascaravam-no porque declaravam o conceito
  antes de começar. Agora os exames **ensinam** o C que exercitam, e há um teste
  que percorre os três trilhos partindo só de "abri o terminal";
- **a linha vazia não pode submeter um ficheiro de código.** A Norma da 42 exige
  uma linha em branco depois das declarações, e a primeira versão submetia três
  linhas de uma função de oito. O terminador passou a ser um `.` sozinho;
- `Allowed functions:` **vazio** num subject significa "nenhuma função externa",
  o caso mais estrito. Tratá-lo como "sem verificação" deixava passar um
  `return (strlen(s));` dentro do `ft_strlen`;
- o compilador substitui `printf("x\n")` por `puts` e `printf("%c")` por
  `putchar`, e a verificação acusava o aluno de usar algo que nunca escreveu —
  em 10 dos 70. O conjunto permitido passou a ser a união da lista do subject
  com o que a própria referência usa.

**Modo cronometrado feito.** `ft42 exame --minutos 180 --rank 02` arranca uma
sessão com relógio no cabeçalho; quando o tempo acaba a sessão termina, como no
exame real, e o progresso fica guardado. Praticar sem relógio treina a parte
errada: saber resolver um exercício em vinte minutos é diferente de saber
resolvê-lo.

**O passo 4 não se aplica.** Marcar os exercícios extra como opcionais pressupõe
que acrescentámos exercícios além dos do examshell — e não acrescentámos. O
filtro `f` do trilho já separa por fazer, falhados e feitos.

### ✅ Fase 5 — Testers de projeto (concluída 2026-11-30) (pipeline e libft feitos 2026-11-30)

Ordem pelo teu percurso, não por dificuldade:

1. **push_swap** — já tens um tester bom; é integrar.
2. **libft** — corpus próprio, função a função, com a atribuição a proteger-te.
3. **ft_printf** — processos separados, que já está resolvido no motor.
4. **get_next_line** — onde mais gente vaza memória.
5. **Born2beroot** — auditoria por checklist dentro da VM.
6. Rank 02 e seguintes, à medida que chegares lá.

**Pipeline e contrato do libft feitos.** `core/project.py` com seis fases —
entregáveis, ficheiros a mais, norma, build, funções proibidas, protótipos e
limpeza — e `packs/projetos/libft/subject.toml` com os 34 protótipos
obrigatórios e os 9 de bónus. Comando: `ft42 projeto [pasta]`.

A ideia que torna isto possível é **o subject como dados**: o relatório é o diff
entre o contrato e a realidade, e é daí que saem as dicas. O contrato tem uma
`version`, porque os subjects mudam e o relatório tem de dizer contra que versão
avaliou.

**Corre sobre o teu Libft real e apanha cinco coisas**, incluindo o bug que
motivou esta fase: `unsigned int ft_lstsize` quando o subject pede `int`. O
norminette apanha o desalinhamento mas não o tipo, e a moulinette rejeita.
Também apanha uma cópia de entrega antiga dentro do projeto e 31 ficheiros de
código em pastas escondidas — que a moulinette clonaria.

Testado nos três libfts de colegas em `Adm/`, sem lhes tocar.

Cinco bugs meus apanhados por correr contra código real:

- num `.a`, o `nm -u` lista o que falta em **cada membro**, e um membro pode
  precisar de algo que outro membro do mesmo arquivo define. Sem subtrair o que
  o arquivo define, o relatório acusava o aluno de usar 11 funções proibidas que
  eram as dele próprias;
- a expressão regular dos protótipos usava `DOTALL` e engoliu o header inteiro
  como se fosse um protótipo só;
- os protótipos de bónus eram ignorados sem regra `bonus` — e era assim que o
  `ft_lstsize` passava sem ser visto. Agora verificam-se quando estão
  **declarados**;
- o norminette imprime só o nome base, por isso dois `libft.h` em pastas
  diferentes apareciam como o mesmo e os erros somavam-se: dizia 41 erros num
  ficheiro que tem 1;
- a verificação de ficheiros proibidos olhava para a cópia, e a sandbox descarta
  `.o` e `.a` por desenho. Passou a olhar para o original.

**Corpus funcional feito para 15 funções.** `packs/projetos/libft/harness/` com
`ft42.h` (macros de comparação) e um `teste_<nome>.c` por função. Cada função
corre no **seu processo**: um `ft_strdup` que rebenta não pode levar consigo os
testes das outras 42.

Duas decisões que valem a pena registar:

- **`MESMO_SINAL` e não `IGUAL_INT` para o `ft_strncmp` e o `ft_memcmp`.** A
  norma C diz apenas "menor, igual ou maior que zero", e o valor exacto varia
  entre implementações. Exigir o valor exacto reprova código correcto — e é um
  erro que vários testers da comunidade cometem;
- **referências próprias para as funções BSD.** O `strnstr` não existe no glibc,
  e o libbsd não está em todas as máquinas. Cada teste traz a sua referência,
  escrita da descrição do subject — há um teste que falha se algum voltar a
  depender do `<bsd/string.h>`.

Validado contra o Libft real: **as 15 passam**. E validado ao contrário, com os
três erros clássicos escritos de propósito — `strlcpy` a devolver o copiado em
vez do comprimento da origem, `strncmp` a comparar como `char` com sinal, e
`memmove` a ignorar a sobreposição. Os três são apanhados com o caso, o
esperado e o obtido.

Um bug meu apanhado aqui, e é irónico: o `compile_c` punha a biblioteca **antes**
das fontes, e o linker descartava-a — exactamente o erro que a página
`biblioteca-estatica.pt.md` explica. `undefined reference to ft_strlen` com o
`libft.a` na linha de comandos.

**As 34 funções obrigatórias do libft têm teste**, e as 34 passam contra o
Libft real. Contratos escritos para **libft, ft_printf e push_swap**.

Mais um par de lições sobre o que **não** se compara:

- as funções `is*`, o `toupper` e o `tolower` da libc com valores **negativos**
  são comportamento indefinido — o glibc indexa uma tabela e devolve qualquer
  coisa. Comparar com isso reprovava código correcto em 127 de 384 casos. A
  referência tem de ser a definição do subject, e há um teste que falha se algum
  destes voltar a incluir `<ctype.h>`;
- a verificação de ficheiros proibidos passou a contar só o que o **git segue**.
  Um `.o` em disco mas ignorado pelo `.gitignore` não é entregue, e acusá-lo é um
  falso positivo — aconteceu com o ft_printf e o push_swap;
- a detecção de cópias do projeto exige agora mais do que um ficheiro para a
  correspondência valer: com um contrato que só pede `Makefile`, o push_swap dava
  seis falsos positivos pelas subpastas de testes.

Resultado nos três projetos reais: o **ft_printf de `entregavel/` passa sem
bloqueios**, o libft tem cinco achados genuínos, e o push_swap tem erros de norma
nos seus próprios ficheiros de teste — que estão no repositório e a moulinette
veria.

**Bónus do libft e get_next_line feitos.** As 43 funções do libft têm teste — 34
obrigatórias e 9 de bónus — e as 43 passam contra o Libft real. As de bónus são
opcionais: a sua ausência não gera dica.

O `produces` do contrato passou a ser **opcional**, para o get_next_line, que não
leva Makefile: a moulinette junta as fontes a um `main` dela e compila com
`-D BUFFER_SIZE=n`. O contrato declara as fontes e cinco valores de
`BUFFER_SIZE`, de 1 a 1 000 000 — é ali que os bugs se escondem, e há um teste
que prova que um `[BUFFER_SIZE - 2]` passa com 42 e falha com 1.

Mais dois bugs meus:

- **`cc -c a.c b.c -o algo` é inválido** — não se pode dar `-o` com `-c` e vários
  ficheiros, e a primeira versão reportava "não compila" em código correcto.
  Passou a compilar um objecto por fonte;
- o teste do `ft_lstmap` exigia que um `f` que devolve NULL fosse um erro. **O
  subject não diz que é**, e um conteúdo NULL é válido — o próprio `ft_lstnew` o
  aceita. Reprovava código correcto, e é a terceira vez que a mesma lição
  aparece: não se compara com comportamento que a norma não define. O caminho que
  o subject realmente implica — o `malloc` a falhar a meio — exigiria interpor o
  `malloc`, e isso está documentado no teste como limitação.

**Testes funcionais do ft_printf feitos.** 70 casos que comparam o output **e** o
valor devolvido com o `printf` real, cobrindo as nove conversões obrigatórias,
`INT_MIN`, `UINT_MAX`, `%s` com NULL e `%p`.

A infraestrutura do harness (`ft42.h`, `main.c`) passou para
`packs/projetos/comum/`, partilhada por todos os projetos — antes estava
duplicada, e há um teste que falha se algum projeto a voltar a duplicar.

A macro `CAPTURA_STDOUT` existe por causa da primeira armadilha que medimos neste
projeto: o `printf` acumula num buffer e o `write` não, por isso sem `fflush`
entre os dois lados os blocos saem trocados e a comparação dá falso-negativo.

O teu ft_printf de `entregavel/` **passa os 70 casos**. E validado ao contrário:
um `ft_print_char` que devolve 0 em vez de 1 perde o contador em 6 casos, e um
`ft_print_nbr` que nega o `INT_MIN` imprime `-18446744071562067968`.

Duas notas de implementação:

- o harness compila com `-Wno-format-overflow`, porque o compilador recusa
  `printf("%s", NULL)` — é comportamento indefinido pela norma, mas a moulinette
  testa-o e o glibc imprime `(null)`. A flag vale **só para o harness**; o código
  do aluno continua a ser compilado com `-Wall -Wextra -Werror` inteiros;
- um ficheiro de teste cujo nome não seja uma função do subject (como
  `teste_ft_printf_ptr.c`) agrupa casos e corre sempre, em vez de gerar a dica
  "não está no teu projeto".

**Verificador do push_swap feito.** Um projeto que produz um **programa** não se
verifica função a função: o push_swap avalia-se **aplicando as operações que
imprime** à pilha inicial e vendo se fica ordenada, com a pilha B vazia. É o
único oráculo possível, porque não há uma saída certa — há muitas sequências
válidas para a mesma entrada.

Essa lógica é específica de cada projeto e não pertence ao núcleo, por isso há
agora um mecanismo de extensão: se existir `packs/projetos/<id>/verificar.py` com
uma função `verificar(binario, report)`, o pipeline chama-a. É opcional, e um
projeto sem ela não é afectado.

São 23 casos: entradas válidas de 1 a 500 números, entradas inválidas (não-número,
duplicado, fora do `int`, só o sinal, vazio), e o caso sem argumentos. Verifica o
`Error` **no stderr** e o stdout vazio, que é onde muita gente se engana.

O teu push_swap **passa os 23**. Validado ao contrário com um programa que imprime
`sa sa` sempre: 23 achados.

**Born2beroot feito, e é a forma mais diferente de todas:** não há código para
compilar. O que se avalia é a **configuração de uma máquina virtual**, e essa
configuração não está na pasta — está dentro da VM.

Por isso o contrato declara `audit_only`, e em vez de correr um pipeline que não
se aplica (o que devolveria um relatório vazio, que se leria como "está tudo
bem"), o ft42 diz o que é preciso fazer e gera um script de auditoria para
correres **dentro** da VM: `ft42 projeto --auditoria`.

O script verifica 38 coisas — distribuição, sem ambiente gráfico, LVM, SSH na
4242, root sem SSH, UFW, as onze regras da política de senhas, os grupos `sudo` e
`user42`, as sete regras do sudo, e os dez campos do `monitoring.sh` — e tem uma
secção **«o que este script não consegue verificar»**, porque uma auditoria que
não distingue "está certo" de "não sei" mente.

Dois detalhes que valeram a pena:

- o contrato ganhou `detect_files`: ficheiros que **identificam** o projeto sem
  serem obrigatórios. Sem isso, uma pasta à qual falta precisamente o
  `signature.txt` dava "não reconheci nenhum projeto" em vez de "falta o
  signature.txt", que é a coisa útil a dizer;
- a procura do `monitoring.sh` era um `find /`, que apanhava qualquer
  `monitoring.sh` em `/tmp` e levava segundos numa VM. Agora procura primeiro no
  crontab, que é onde ele tem de estar agendado: 0,17 s.

Há um teste que corre o script nesta máquina — que **não** é uma VM do
Born2beroot — e exige que chegue ao fim e diga o que falta, em vez de rebentar a
meio. Um script de auditoria que rebenta é pior que nenhum.

**A Fase 5 está completa:** cinco contratos, as cinco formas diferentes que os
projetos do Common Core têm.

### 🔶 Fase 6 — Python  *(motor feito; faltam os nomes dos projetos)*

**O motor não dependia da tua resposta, e está feito.** O que falta é só a
camada que precisa de saber *quais* são os projetos.

Isto veio de uma coisa que descobri ao medir: os três conceitos de Python
estavam na escada **sem nada que os ensinasse**. Declaráveis, mas nunca
conquistáveis — becos sem saída, a mesma classe de bug estrutural que os exames
tinham. Fechá-los não precisa de saber os projetos: precisa de ensinar a
linguagem.

**`core/pyex.py`**, o oráculo, com três diferenças em relação ao de C que vêm da
linguagem:

- **não há compilação, mas há sintaxe.** Verifica-se com `ast.parse` antes de
  correr, para distinguir "não é Python válido" de "corre e dá o resultado
  errado" — e sem correr o ficheiro, que com um `input()` bloquearia;
- **os `import` proibidos verificam-se com o `ast`, não com expressões
  regulares.** Um `grep` por `import json` apanha a palavra num comentário e
  numa string, e **não** apanha `from json import loads` nem
  `__import__("json")`. Há um teste com os dez casos, incluindo os três que um
  `grep` erraria;
- **o stderr compara-se por vazio ou não vazio**, não pelo texto: as mensagens
  de erro são escolha de quem escreve, e exigir a frase exacta transformava o
  exercício num jogo de adivinhar. Mas *haver* ou *não haver* mensagem é parte
  do contrato.

**Dez exercícios** que ensinam os três conceitos, 39 casos, e **nove páginas de
biblioteca** (3 conceitos × 3 línguas), porque a invariante «só nasce a página que
um exercício referencia» obriga a isso — e o `doctor` apanhou-o.

São 180 exercícios e quatro trilhos.

Três bugs meus, todos apanhados a **percorrer o trilho na aplicação real** e
nenhum pelos testes que tinha escrito:

1. **o `python/007` exigia o conceito que ele próprio ensina** — trancado para
   sempre. Exactamente o bug dos exames, repetido num pack novo. Agora há um
   teste que verifica, exercício a exercício, que nada exige o que nada antes
   dele ensinou;
2. **o `level` era um `int` e não um `Level`.** Os ecrãs fazem
   `exercise.level.value`, e isto rebentava ao abrir o exercício. Os testes não o
   apanhavam porque `Level.BASE <= 4` é verdadeiro para um `int`;
3. **faltava o `reveal_after`.** O primeiro exercício submetido rebentou com
   `AttributeError` dentro do `guidance_for`. Agora há um teste que **compara os
   campos** do `PyExercise` com os do `CExercise` e falha se o trilho novo não
   cumprir o mesmo contrato.

E um quarto, que vinha de trás e só apareceu agora: **a decisão de "a resposta é
um ficheiro inteiro" era uma lista de prefixos de trilho** (`exame/`, `make/`).
O Python não entrou na lista, e cada linha da resposta era submetida como se
fosse um programa completo. Passou a decidir-se por **ter um `filename`**, que é
o invariante real — e o `MakeExercise` ganhou `filename = "Makefile"`, que é
simplesmente verdade. O próximo trilho não precisa de ser acrescentado a lista
nenhuma.

**Dois arranjos de navegação** que vieram à superfície por causa disto, e que
valem para toda a ferramenta:

- **as linhas de lista e de changelog não dobravam.** O `canvas.raw` escreve o
  que lhe dão, e assim que as descrições cresceram transbordaram em qualquer
  largura. Há agora um `canvas.entry(etiqueta, texto)` que reflui o texto no
  espaço que sobra e alinha a continuação por baixo da primeira linha. E uma
  palavra **indivisível** maior que esse espaço é cortada, porque o `reflow`
  deixava-a passar e uma linha que transborda quebra o alinhamento de tudo o que
  vem depois — com `020-search_and_replace` numa lista a 40 colunas era
  exactamente o que acontecia;
- **o cadeado aparecia duas vezes** na mesma linha da listagem, e o do fim nem
  ficava alinhado numa coluna.

Há um teste que desenha a lista dos 180 exercícios e o changelog inteiro a 40,
60, 80 e 120 colunas e falha se **uma** linha transbordar.

**Oito testes falharam ao acrescentar o trilho**, e o que falhou diz mais do que
o trilho em si:

- **dois testes abriam o menu por número.** Entrou um quarto trilho, a numeração
  deslocou-se, e os dois passaram a abrir a coisa errada — sem que o número
  deixasse de existir, que é a pior forma de um teste falhar. Agora derivam a
  posição de `len(TRACK_SPECS)`;
- **três fixavam contagens** (43 páginas, 170 exercícios). Passaram a derivar-se
  do conteúdo, para verificarem a invariante em vez de um número;
- **a fixture que calcula "o que os exercícios puxam" não carregava o pack
  novo**, e as três páginas de Python pareciam órfãs;
- **e uma falha genuína:** o `struct` entrou nos conceitos puxados e não tem
  página. A causa era uma declaração minha errada — o `python-base` dizia
  depender de `struct`, e **Python não tem structs**. A ponte conceptual para as
  suas estruturas de dados são o `array` (→ lista) e a `string`. Estava ali por
  inércia, e foi a invariante «tudo o que é puxado tem página» que o apanhou.

A lição não é sobre Python: **sete dos oito testes falharam por fixarem um
número ou uma posição em vez de verificarem uma invariante.** Todos passaram a
derivar-se do conteúdo, e um trilho novo deixa de obrigar a editá-los.

### Os projetos estavam escondidos

A percorrer o menu no fim, encontrei isto: a entrada **Projetos** dizia «por
construir». Os cinco contratos estavam prontos e a funcionar — e só eram
alcançáveis por quem já soubesse que o comando `ft42 projeto` existe.

Numa ferramenta cuja primeira prioridade declarada é a navegação, uma parte que
só existe se já souberes que existe não conta. Os projetos passaram a ser uma
entrada real do menu, com um ecrã que mostra os cinco contratos, **a forma de
cada um** (biblioteca, programa, sem Makefile, auditoria numa VM) e os dois
comandos que se usam.

A lista `PLANNED` ficou vazia, e o teste que a verificava passou a injectar uma
entrada: o que se verifica é o mecanismo de anunciar o que falta, não o conteúdo
de hoje.

### E a ajuda estava a mentir

No mesmo percurso: o ecrã de ajuda dizia que uma resposta de várias linhas se
submete **com uma linha vazia**. Não é verdade desde que mudei o terminador para
um `.` sozinho — precisamente porque a Norma da 42 exige uma linha vazia depois
das declarações, e com a linha vazia a submeter iam três linhas de uma função de
oito.

A ajuda continuou a dizer a tecla errada durante todo esse tempo, e **uma ajuda
que diz a tecla errada é pior que nenhuma**: manda a pessoa procurar o problema
no seu código.

Mais duas coisas no mesmo ecrã:

- o **`enter` aparecia duas vezes** — uma com o nome que o ecrã lhe dá
  (`continuar`, `escrever`) e outra na linha genérica a seguir;
- **«as seis últimas funcionam em qualquer ecrã»** era um número escrito à mão. É
  derivado da tabela de teclas, porque uma mudança na tabela tornava a frase
  falsa sem nada falhar.

### Nada transborda, em nenhuma largura

A percorrer a ferramenta toda a 40, 60, 80 e 120 colunas encontrei **42 linhas**
que passavam da margem. Uma linha que transborda não é só feia: o terminal
dobra-a sozinho e **desalinha tudo o que vem depois**, o que num ecrã de
exercício faz o diagnóstico parecer outro.

Cinco causas, e cada uma precisou de uma peça:

| onde | o que era | o que é |
|---|---|---|
| barras de nível | `ljust(18)` e 12 células fixos, 41 colunas | `canvas.meter()`, que encolhe o rótulo e a barra |
| linha de estado da biblioteca | três segmentos com espaços fixos | `canvas.segments()`, que desce o que não couber |
| lista do `doctor` | `{tool:<12}` e a razão ao lado | `canvas.entry()`, que dobra com recuo pendente |
| títulos de secção e de página | o `reflow` deixa-os intactos de propósito | dobram-se depois de se saber que são títulos |
| listas numeradas e com pontos | passavam intactas | dobram com **recuo pendente**, para um item de três linhas não parecer três itens |

E as **tabelas**, que são metade do valor das páginas:

- **quando cabem**, ficam agora alinhadas em colunas e **sem os pipes** — eram
  markdown em bruto a aparecer no ecrã;
- **quando não cabem**, cada linha passa a ser o primeiro campo e, por baixo e
  recuada, a explicação. Uma tabela não se reflui como prosa (as colunas perdem o
  sentido), mas nada se perde do conteúdo;
- um cabeçalho de células vazias (`| | |`) deixou de imprimir uma linha em branco
  a fingir de título.

O **itálico** passou a ser renderizado: as páginas usam-no para os termos
técnicos (`*globbing*`, `*double free*`) e os asteriscos apareciam em bruto. E a
ênfase é renderizada **antes** de medir a tabela — media-se o texto com os `*` e
cada linha com um termo em itálico ficava dois caracteres desalinhada.

**O código fica de fora, de propósito.** Dobrá-lo ou cortá-lo estraga-o, e
algumas linhas são saída literal de programas (`make: *** No rule to make
target…`) que encurtar tornaria falsa. Dez linhas de código gratuitamente longas
— comentários empurrados para a direita — foram encurtadas nas três línguas; as
85 que ficam são código e saída a sério.

Há um teste que desenha **as 138 páginas em quatro larguras** e falha se uma
linha de prosa transbordar.

**O que falta, e só isto:** os contratos dos projetos de Python. Precisa que me
digas quais são. O resto da toolchain (`pytest` está instalado; `ruff` e `mypy`
não estão nesta máquina) liga-se da mesma forma que o `norminette`.

### ✅ Fase 7 — Acabamento (concluída 2026-11-30)

1. `ft42 --versao` e registo de alterações.
2. Instalador de uma linha, com o alias.
3. Modo `--ci` não interativo, para automação.
4. Verificação de integridade: `ft42 doctor --conteudo` valida os packs todos.

---

## Parte 3 — Riscos: tudo o que pode correr mal

Aqui está o que pediste: as possibilidades, e como se evita cada uma. Os riscos
marcados **medido** já aconteceram nesta máquina.

### Navegação e interface

| # | Risco | Como se evita |
|---|---|---|
| N1 | Beco sem saída: um ecrã de onde não se volta | Pilha de navegação, e um teste que de cada ecrã chega ao início só com `v` |
| N2 | A mesma tecla com dois significados em ecrãs diferentes | Tabela única em `ui/keys.py`, com teste de colisão |
| N3 | Terminal estreito ou redimensionado parte a moldura | Medir a largura a cada desenho; mínimo 40 colunas; testes a 40/80/200 |
| N4 | **medido** Acentos e emoji desalinham as colunas | Medir largura de exibição, não `len()`; alternativa ASCII quando o terminal não suporta |
| N5 | Sem cor (pipe, `NO_COLOR`, terminal pobre) fica ilegível | Já resolvido e testado; nunca usar cor como única diferença |
| N6 | 50 itens não cabem no ecrã | Paginação de 12 + procura `/` |
| N7 | Ctrl+C a meio perde a tentativa | A tentativa é registada antes de mostrar o veredito; SQLite com WAL |
| N8 | Quem escreve sem acentos não encontra nada na procura | Normalizar acentos na indexação e na consulta |
| N9 | A pessoa não sabe o que fazer quando chega | `enter` no início vai direto ao próximo exercício, sem decisões |

### Segurança

| # | Risco | Como se evita |
|---|---|---|
| S1 | **medido e corrigido** Uma resposta apagava ficheiros fora da sandbox | `bwrap` com o sistema só de leitura e só a pasta de trabalho escrevível; canário em teste |
| S2 | **medido e corrigido** `$HOME` apontava para a pasta pessoal real; `rm -rf ~` destruía trabalho | `HOME` e `TMPDIR` passam a apontar para a sandbox nos dois modos |
| S3 | Máquina sem `bwrap` fica desprotegida | Modo degradado que recusa padrões destrutivos, **e diz que não é uma fronteira de segurança**; o `doctor` avisa e manda instalar |
| S4 | O filtro de padrões recusa respostas válidas | 13 respostas normais e as 50 soluções de referência testadas contra o filtro |
| S5 | Fork bomb trava a máquina | Padrão recusado; `--unshare-all` dá namespace de pids próprio; timeout mata o grupo |
| S6 | Resposta enche o disco | Timeout curto; a sandbox é apagada sempre; considerar quota na Fase 7 |
| S7 | Resposta vai à internet | `--unshare-all` corta a rede |
| S8 | Alguém publica o repositório com o progresso dentro | Progresso vive em `~/.ft42/`, nunca no repositório |

### Conteúdo

| # | Risco | Como se evita |
|---|---|---|
| C1 | **medido no examshell** Exercício impossível porque falta um ficheiro que o enunciado promete | Teste: a solução de referência passa sempre; se o setup estiver incompleto, falha aqui e não com o aluno |
| C2 | **medido no examshell** A referência deixa de compilar com um compilador novo | `-std=gnu17` fixo; os testes correm a referência em todos os exercícios |
| C3 | **medido no examshell** Enunciados copiados do exercício errado | Cada exercício tem casos próprios, e respostas erradas típicas testadas |
| C4 | Dificuldade fora de ordem | Teste de monotonia por nível, já activo |
| C5 | Explicação fina que não ensina nada | Mínimo de 80 caracteres em teste; mas a qualidade real só se vê a usar — por isso a tua utilização é parte do plano |
| C6 | Traduções divergem (pt actualizado, en e fr não) | Teste de paridade de secções entre as três línguas |
| C7 | Conteúdo desalinha do motor depois de uma mudança | Validação de esquema ao carregar, com o id do exercício na mensagem |
| C8 | A biblioteca cresce sem fim e nunca fica pronta | Só nasce página que um exercício referencia |
| C9 | Exercício depende de uma ferramenta que a máquina não tem | `doctor` verifica; o exercício declara o que precisa e é saltado com explicação |

### Motor

| # | Risco | Como se evita |
|---|---|---|
| M1 | **medido e corrigido** Falso PASS por binário obsoleto | O destino é apagado antes de compilar; teste de regressão |
| M2 | **medido e corrigido** Falso FAIL por fuga do próprio harness | `core/attribution.py` com a saída real do LeakSanitizer em teste |
| M3 | **medido e corrigido** Comparar saída com buffers diferentes dá falso negativo | Sempre em processos separados |
| M4 | **medido e corrigido** Caminho absoluto na saída difere entre os dois lados | Os dois correm sequencialmente no mesmo caminho |
| M5 | **medido e corrigido** Saída não-zero da referência tratada como exercício quebrado | Só crash ou timeout contam; `grep` sem correspondência é normal |
| M6 | Locale ou versão de ferramenta muda o resultado | Ambiente fixo (`LC_ALL=C`); `doctor` mostra versões |
| M7 | Timeout curto numa máquina lenta | Configurável por exercício e por variável; medir antes de fixar |
| M8 | Processo pendurado sobrevive ao timeout | Mata o grupo, não o filho; teste com neto a escrever num ficheiro |
| M9 | Base de dados de progresso corrompida | SQLite com WAL; nunca escrever a meio de uma transacção |
| M10 | Versão de Python diferente | Declarar 3.11+; `tomllib` exige isso; `doctor` verifica |

### Projeto

| # | Risco | Como se evita |
|---|---|---|
| P1 | Escopo infinito e nunca se termina | Sete fases, cada uma utilizável sozinha; nenhuma precisa da seguinte |
| P2 | Manutenção sozinho torna-se insustentável | Conteúdo como dados, não código; 225 testes como rede |
| P3 | Fases 3 e 5 são longas e desmotivam | Ambas entregam por partes: cada página e cada tester vale por si |
| P4 | Projetos de Python desconhecidos travam a Fase 6 | Isolada no fim; nada depende dela |
| P5 | Updates do examshell original entram em conflito com o fork | Decidir a política antes da Fase 4: ou se segue o upstream, ou se assume o fork |
| P6 | Perder trabalho por não commitar | ✅ **fechado.** O fork do examshell está em `9b2f537` com a árvore limpa, e o ft42 tem 16 commits |

---

## Melhorias depois do plano

Com o plano percorrido, auditei a ferramenta contra os **quatro requisitos que
foram declarados no início** — corretude funcional, memory safety, Norma 42 e
benchmark. Dois estavam ligados; dois não.

### Memory safety não era verificado em sítio nenhum

Era o maior buraco. As flags do sanitizer existiam em `runner.SANITIZE`, o módulo
que atribui a culpa existia com 271 linhas e testes a passar, e **nada chamava
nenhum dos dois**. `Severity.LEAK` só era produzida dentro do módulo que ninguém
usava. O pipeline limitava-se a dizer ao aluno para correr o sanitizer ele
próprio.

Há agora uma fase `memória` que recompila o harness com
`-fsanitize=address,undefined`, **recompilando as fontes do aluno** (o `.a` já
feito não é instrumentável), e passa a saída pelo `Attributor`.

### Uma fuga segue a posse, não o acesso

Ao correr a fase pela primeira vez contra o Libft real, apanhei duas coisas.

**A primeira era minha:** o `teste_ft_lstmap.c` passava `NULL` como `del` ao
`ft_lstclear`. O subject não define esse caso, e a implementação do repositório
faz `if (!lst || !del) return;` — que não liberta nada. O harness leakava, e o
sanitizer reportava a fuga no `ft_lstnew` do aluno: **o falso-FAIL da francinette,
reproduzido por mim**, com a mesma forma e pelo mesmo motivo.

**A segunda era a regra de atribuição.** "Culpar o frame mais interno" está certa
para um **erro** — quem desreferenciou o ponteiro foi quem o fez. Para uma
**fuga** está ao contrário: o `ft_strdup` existe *para* alocar, e o que faz é
entregar a posse ao chamador.

    malloc ← ft_strdup(aluno) ← teste(harness)

Esta pilha é a mesma em dois casos: o teste não libertou o que recebeu, ou o
`ft_strdup` perdeu memória lá dentro. **A pilha não os distingue.**

Segui a posse — e a fase deixou de apanhar uma sabotagem real (um `malloc(32)`
perdido dentro do `ft_strdup` passou a sair como culpa do harness). Trocar um
falso-positivo por um falso-negativo não é resolver.

**A resolução é uma premissa verificada.** Se o harness liberta sempre o que
recebe, o primeiro caso não existe e o que sobra é o aluno. Isso não é uma
suposição: o harness é nosso, e há agora um teste que o corre inteiro contra o
Libft real e falha se aparecer **uma** fuga. É esse teste que torna o
`trust_harness=True` legítimo — e com `False`, para um harness de outra pessoa,
volta-se a seguir a posse e na dúvida não se culpa ninguém.

Validado nas duas direções: o Libft do repositório dá **zero** achados de
memória e 43/43 funções; um `ft_strdup` que perde 32 bytes lá dentro é apanhado
e atribuído ao aluno.

### E os 70 exames também não verificavam memória

O mesmo buraco, noutro sítio. Há agora uma passagem com sanitizer que corre
**depois** de todos os casos passarem — não vale sanitizar código que já se sabe
que dá a saída errada.

E apanha o que importa: **`malloc(strlen(s))` sem o `+1`**, o bug nº1 do libft e
dos exames. Dá a saída certa (o `'\0'` escrito no byte a mais quase sempre
pertence a outra coisa do mesmo programa) e não rebenta — passava os 17 casos do
`ft_strdup` sem uma única queixa. Na moulinette, esse byte pertence a outra
coisa.

E ao verificar que as 70 referências continuavam a passar — **duas falharam**, o
que é a verificação que importa, porque uma referência que falha o seu próprio
teste reprovaria quem acerta:

- o `main.c` do `ft_split` lê além do array que recebe;
- o `sandbox` rebenta **de propósito**, porque o exercício é detectar que uma
  função rebenta.

Ambos no `main.c` do exercício, e ambos atribuídos ao aluno, porque a
classificação era por **diretório** e a resposta e o `main.c` vivem na mesma
pasta. Duas correções:

1. o `Attributor` ganhou `harness_files` — **o nome vence o diretório**, que é a
   única forma de separar dois ficheiros que a compilação põe lado a lado;
2. a passagem passou a ser **diferencial**: corre-se o sanitizer também sobre a
   referência e subtrai-se o que ela produz. Um achado que a referência também
   tem é da natureza do exercício, não do código do aluno. É o mesmo princípio
   do resto do ft42 — nunca uma expectativa escrita à mão, sempre a diferença
   contra uma referência no mesmo ambiente.

Depois disto: **0 de 70 referências falham**, e o `malloc` sem o `+1` continua a
ser apanhado.

### E depois foi preciso pagar a conta do tempo

A passagem com sanitizer quadruplicou a suíte: **200s para 800s**. Compilava e
corria tudo duas vezes sob ASan, por cada exercício.

Duas medidas, nenhuma delas a enfraquecer a deteção:

- **a referência só corre se o aluno tiver achados.** Se não houver nada para
  subtrair, não há nada a subtrair — e o caso comum é código limpo. Isto sozinho
  tirou metade do custo;
- **as fontes do aluno compilam-se uma vez**, na fase de memória dos projetos. A
  primeira versão recompilava-as por cada um dos 43 testes do libft, e a
  avaliação levava **67 segundos em vez de 15**. Numa ferramenta que se corre
  antes de cada entrega, isso é tempo que se paga muitas vezes.

Há um teste que mede a avaliação do libft e falha se passar de 45 segundos — o
que se prende é a ordem de grandeza, não o número.

### Código morto, e o que ele esconde

Procurei funções públicas definidas e nunca referenciadas: **seis**. Quatro eram
mesmo mortas e saíram:

- **`level_of`** era um alias de uma linha para o `level_reached` que a
  substituiu. Era a função que eu tinha documentado como **errada** — exigia um
  nível completo — e deixar o nome antigo apontado para o novo é uma armadilha:
  o nome sugere "o nível em que estás" e alguém ia chamá-lo;
- **`missing_tools`** e **`consecutive_struggle`** eram ajudantes que o código
  que os devia usar faz à mão ou de outra forma.

E duas guardavam conhecimento real, por isso ganharam testes em vez de saírem. **A
`compile_cpp` nunca tinha funcionado:**

    cc1plus: error: command-line option '-std=gnu17' is valid for C/ObjC
             but not for C++ [-Werror]

Delegava no `compile_c`, que começa sempre pelas `CFLAGS`. O comentário dizia "as
CXXFLAGS já trazem um `-std`; o último ganha" — e não há último, porque o
`-std=gnu17` é **rejeitado antes** de o outro contar. Era código morto e errado ao
mesmo tempo, que é o que acontece a código que ninguém corre. Os módulos CPP da 42
exigem `-std=c++98`, e isso é conhecimento que vale guardar — agora guardado e
provado a compilar e a correr.

A **`relinks`** fica, com a sua lógica extraída: o pipeline tinha a sua própria
cópia das duas strings do make (`Nothing to be done`, `is up to date`), e duas
cópias de uma coisa assim significam corrigir uma e esquecer a outra. Há agora um
`says_nothing_to_do`, e um `relinks_from` para quem já correu o `make` e não deve
pagar uma terceira compilação.

### E a própria ferramenta introduziu um falso-FAIL

O pior tipo de bug, neste projeto. A fase de memória compila
`ft_strlen.asan.o` dentro de `.ft42-asan/`, e o `check_clean` contava-o: dizia ao
aluno que o `make clean` dele **não tinha apagado tudo**, quando o que ficou era
nosso. Com a fase ligada, todos os projetos passaram a ser acusados disso.

Apanhado por um teste que já existia — `test_um_projeto_que_compila_passa_a_fase_de_build`
— e que foi escrito precisamente para prender isto. As pastas que começam por
`.ft42-` deixaram de contar como código do aluno, em todas as fases que procuram
ficheiros.

### E uma fase que rebenta tem de falhar alto

A extracção do `says_nothing_to_do` deixou uma variável órfã, e o `NameError`
**degradou a fase de build em silêncio**: o pipeline apanha excepções e
reporta-as como aviso de ambiente — o que está certo para quem usa a ferramenta,
porque um bug meu não deve contar contra o aluno, mas esconde-o de mim.

Só foi apanhado porque outro teste procurava um achado que deixou de aparecer.
Há agora uma invariante explícita: **nenhuma fase reporta "não correu"**, nem no
fixture nem nos três projetos reais do repositório.

### O relatório sabia a linha e não a dizia

Os achados têm `file` e `line`, e o `Finding.location` que os formata **nunca era
chamado**. O relatório dizia `Norma: libft.h` quando tinha `libft.h:63` na mão.
Saber a linha é a diferença entre corrigir e procurar.

### E as mensagens tinham de servir o erro que aconteceu

A primeira versão usava o texto da fuga para tudo. Dizia **"garante um `free` em
todos os caminhos de saída"** a quem tinha um buffer overflow — uma instrução que
não resolve nada e manda procurar no sítio errado.

Cada tipo de erro passou a ter a sua explicação, e são os que aparecem de facto a
avaliar código da 42: `heap-buffer-overflow` ("quase sempre é um byte: o `+ 1` do
terminador que falta"), `heap-use-after-free` ("põe o ponteiro a NULL depois de
libertar"), `double-free`, `SEGV`, `signed-integer-overflow`. Repetir o nome do
erro não explica nada a quem não o conhece.

E o género concorda: saía **"Este fuga vem do código de teste"**. Um texto que não
se lê bem perde a confiança de quem o lê, que é precisamente o que este módulo
existe para ganhar.

Uma limitação honesta que encontrei a tentar provar isto: os `main.c` dos
exercícios vieram do examshell e usam buffers folgados — o do `ft_strcpy` aloca
100 bytes para strings curtas. **Um off-by-one que caia dentro desse buffer não é
um acesso inválido e o sanitizer não tem nada para apontar.** Apertar os buffers
tornaria o ft42 mais estrito que o exame, o que é a direcção do falso-FAIL, e por
isso não se faz. O que a passagem apanha é o que é mesmo inválido: fora do bloco
alocado, depois do `free`, e o comportamento indefinido que o UBSan vê.

### O doctor mentia sobre memória

Verificava o `valgrind` com a legenda "detectar fugas de memória", e a ferramenta
não usa valgrind — usa o ASan, que **não é um binário no PATH**: é uma capacidade
do compilador mais a `libasan`. Num sistema sem ela, o `-fsanitize=address`
compila e falha a ligar.

O doctor passou a **sondá-la**: compila um programa de três linhas e corre-o.
Custa 0,09 s e é a única forma honesta de responder. E a fase de memória, quando
o sanitizer não funciona, **diz que não correu** em vez de passar em silêncio —
um teste que não corre tem de o dizer, senão lê-se como "não há fugas".

### Benchmark era um aviso binário

O push_swap é o único projeto do Common Core em que **o desempenho é a nota**, e
o verificador dizia só "acima do limite habitual de 700" — o que não diz a nota.

Agora corre **cinco amostras por tamanho**, com sementes fixas (uma falha que não
se repete não se corrige), e reporta a **pior**, porque uma só amostra diz da
sorte daquela permutação e não do algoritmo. O relatório dá os pontos da faixa, o
alvo da faixa seguinte e quantas operações faltam.

O push_swap do repositório tira **nota máxima nas duas faixas**: pior de cinco
amostras, 637 operações a 100 números (limite 700) e 5302 a 500 (limite 5500).
Validado ao contrário com um push_swap correcto mas ineficiente: 3060 e 67212
operações, 0/5 nos dois.

---

## Liberdade: a escada orientava e aprisionava

O teste de uso disse-o em duas perguntas tuas. A primeira — «porque é que só me
aparece shell» — era o ecrã inicial. A segunda — «a pessoa deve ter a opção de
escolher o que quer aprender, LIBERDADE» — era o desenho.

### «Só me aparece shell»

O «a seguir» escolhia **um** exercício, globalmente, e no nível 0 é sempre shell.
O trilho de Makefile estava aberto **desde o primeiro arranque** — o `make/001`
só exige saber o que é um terminal — e nada no ecrã o dizia.

O início mostra agora os outros trilhos que já estão ao alcance, com o id de cada
um. E o `python/001` deixou de ser oferecido no nível 0: exigia só o terminal, por
isso aparecia a seguir aos três primeiros exercícios de shell, **marcado «nível 4,
avançado»**. Isso é incoerente, e contradiz o curso — o Python só começa no
milestone 2. Passou a exigir `funcao` e `string`.

### O cadeado era uma parede

O ecrã de trancado tinha **uma** saída: «faz o que eu te deixo». E o motor sempre
soube declarar conceitos — o `Learner.declare` existia e estava testado — mas não
havia forma de o chamar, e **nada guardava a declaração**: perdia-se ao sair.

Construí a progressão e esqueci-me da liberdade. O cadeado fica, porque a
informação é útil — «isto exige coisas que ainda não viste» poupa tempo antes de
se bater com a cabeça. O que faltava era a porta:

| onde | tecla / comando | faz |
|---|---|---|
| item trancado | `f` | faz este exercício mesmo assim |
| item trancado | `j` | declara o que falta e destranca o que dele depende |
| linha de comandos | `ft42 declarar makefile` | 3 → 79 exercícios ao alcance |
| linha de comandos | `ft42 declarar --nivel 2` | 79 → 147 |
| linha de comandos | `ft42 declarar --esquecer --tudo` | desfaz |

As declarações são guardadas numa tabela nova do progresso, arrastam os
pré-requisitos (quem diz saber ponteiros sabe variáveis, e obrigá-lo a declarar
as duas coisas é burocracia) e **não contam como conquistado** nos números — o
texto diz isso em voz alta, porque uma ferramenta que parece deixar fazer batota
perde a confiança de quem a usa.

**A biblioteca já era livre**, e isso estava certo: as 138 páginas abertas desde o
primeiro arranque, em qualquer das três línguas.

### E um bug de renderização que isto revelou

A mensagem «para desfazer: `ft42 declarar --esquecer <conceito>`, ou
`--esquecer --tudo`» mostrava os backticks do segundo par. A ênfase é renderizada
**depois** de refluir — os códigos ANSI contam zero colunas e enganariam a medição
— por isso um `` `código com espaços` `` cortado pela dobra deixava de casar.

Os espaços dentro de um par de backticks passaram a ser espaços que o `textwrap`
não corta. Vale para as 138 páginas e para todas as mensagens da ferramenta.

---

## O início era do shell; passou a ser das escolhas

> «a pagina inicial nao tem que ser do shell mas das opcoes do que a pessoa
> quer fazer»

O ecrã inicial abria com **um** exercício, debaixo do rótulo «a seguir». Esse
exercício é o primeiro destrancado do nível mais baixo, e o nível mais baixo é
shell — por isso a ferramenta apresentava-se como um curso de shell. A correção
anterior juntou-lhe um bloco «também podes começar» por baixo, e isso tratou o
sintoma: o início continuava a decidir, com as escolhas em letra pequena.

O início é agora a pergunta, e a lista inteira:

| nº | opção | o que é |
|---|---|---|
| 1–4 | os quatro trilhos | shell, Makefile, exames, Python — com as contagens |
| 5 | exame cronometrado | escolhe o rank e o relógio arranca |
| 6 | biblioteca | ler sobre um conceito, sempre livre |
| 7 | projetos | avaliar o que vais entregar |
| 8 | progresso | o que já fizeste, e onde tropeças |

O `enter` continua a levar ao exercício seguinte, como **uma** das opções, para
quem não quer escolher nada. O menu não se reorganiza com o progresso — só as
contagens mudam — porque um menu que muda de forma obriga a reaprender a
navegação a cada passo, e a navegação é a prioridade número um.

As linhas derivam de `TRACK_SPECS` e do conteúdo instalado, e os testes
perguntam ao menu qual é o número de cada opção em vez de o escreverem à mão:
quando entrou o quarto trilho, um número fixo num teste passou a abrir outra
coisa.

### Dois ecrãs que só existiam para quem já sabia que existiam

O **modo de exame cronometrado** estava pronto desde a 0.6.0 e só se chegava lá
pelo comando `ft42 exame`. Tem agora uma opção no menu, que lista os ranks com
quantos exercícios tem cada um e quantos estão ao alcance. E, ao contrário do
comando — que recusava um rank todo trancado —, avisa e deixa passar: o cadeado
é um aviso, não uma parede, e o `f` de cada exercício faz o resto.

O ecrã dos **projetos** devolvia `None` em vez de um passo de navegação, e o
laço faz `step.message` logo a seguir: escrever um número ali rebentava a
ferramenta com um `AttributeError`. Um teste varre agora todos os ecrãs e exige
um `nav.Step` de cada um.

### E a língua da biblioteca só se mudava de fora

O índice da biblioteca **escrevia** a língua activa no topo e não tinha tecla
para a mudar: a única forma era sair e correr `ft42 lingua fr`. Agora `l` roda
entre as três, reconstrói o índice de procura (que é construído por língua) e
guarda a escolha, como o comando.

### E a mensagem de confirmação não dobrava

A linha que confirma o que aconteceu («Esse número não está na lista», «Tudo
trancado neste rank») era escrita com `raw`, que não dobra: uma mensagem
comprida transbordava num terminal estreito e desalinhava tudo o que vinha
depois. Passou a ser refluída e com a ênfase renderizada, como o resto.

---

## Nada está trancado, e a primeira pergunta é a língua

> «quando entro para fazer qualquer outra coisa não consigo, nada tem que
> estar bloqueado pra começo de conversa»
>
> «a inicial tem que ser a da escolha dos idiomas»

### A porta que ficou de pé

A versão anterior tirou a parede do ecrã de trancado e deixou-lhe uma saída
(`f`, fazer mesmo assim). Continuava errado: **um ecrã à frente do exercício é
uma porta.** Quem escolhia o `make/030` da lista, ou corria
`ft42 shell make/030`, não ia para o exercício — ia para um ecrã que explicava
porque é que não devia ir.

Agora não há ecrã nenhum à frente. A classe `Locked` desapareceu, e com ela a
tecla `f`: não é preciso pedir licença. O aviso mudou de sítio, não de
conteúdo — passou para dentro do exercício, ao lado do enunciado:

```
  ↑ aviso  isto costuma vir depois de: pedir ajuda ao sistema, caminhos,
           navegar entre pastas, e mais 7. b abre a página do conceito, j diz
           que já sabes — e ninguém te impede de o fazer agora.
```

O que mudou por arrasto:

| antes | agora |
|---|---|
| `🔒` nas listagens | `↑` — «vem acima de onde estás», com legenda no trilho |
| a lista empurrava o ecrã de trancado | entra no exercício, sempre |
| `ft42 shell make/030` abria a parede | abre o exercício |
| `ft42 exame --rank 02` recusava com código 1 | avisa e arranca |
| `next_exercise` dava `None` sem nada destrancado | recua para o primeiro por resolver |

A última linha era uma mentira pequena com efeito grande: o menu oferecia o
trilho de Exames com `0/70`, e o `enter` respondia «já resolveste tudo o que
está destrancado aqui». Um menu que oferece um caminho tem de o abrir.

O `j` sobreviveu, com outro trabalho: já não destranca nada — nada está
trancado — mas tira o aviso, acerta a escada e muda o que o `enter` propõe a
seguir. Continua a não contar como conquistado.

### A língua é a primeira pergunta

A biblioteca está em três línguas e a escolha vivia num comando
(`ft42 lingua fr`) que quem chega não conhece — e, desde a versão anterior,
também numa tecla dentro da biblioteca, que também não conhece. Quem abria a
ferramenta lia tudo na língua que alguém decidiu por ele.

O primeiro ecrã passou a ser a escolha, com o rótulo nas três línguas, porque
quem precisa deste ecrã é precisamente quem pode não ler a primeira. Uma vez
só: depois de escolher, o ecrã **troca-se** pelo menu (`nav.replace`, novo) em
vez de ficar debaixo dele — senão o `i` (início) voltava à escolha da língua
para sempre.

E diz a verdade sobre o que há: a biblioteca está nas três línguas, os
enunciados dos exercícios estão em português.

### E um bug de renderização, outra vez na dobra

O enunciado do `make/030` mostrava os asteriscos do negrito. A ênfase é
renderizada **depois** de refluir (os códigos ANSI contam zero colunas e
enganariam a medição) e é renderizada linha a linha: um `**assim**` partido
pela dobra ficava com a abertura numa linha e o fecho na outra, e nenhuma das
duas casava.

A dobra passou a fechar e a reabrir o par que corta. Só quando o parágrafo tem
o delimitador em número **par**, para um asterisco solto numa frase («2 * 3»)
não abrir um par que nunca existiu; e nunca em linhas de código, onde
`char **argv` não é ênfase nenhuma.

---

## Acertar segue para o seguinte

> «e fazendo os exercícios quando a mesma estiver correcta o programa passa
> automaticamente para o próximo exercício»

Uma resposta certa mostrava `✔ correcto` e ficava ali. Para continuar era
preciso `v` para voltar à lista e escolher o número seguinte — vinte exercícios
de seguida eram vinte desvios pelo mesmo caminho.

Agora a resposta certa **troca** o ecrã pelo exercício seguinte, com a
confirmação e a explicação por cima:

```
 › ✔ correcto — Onde estou? resolvido, 2/2 casos. pwd significa print
 working directory.

 A seguir: 002 O que está aqui dentro?.
```

Quatro decisões dentro disto:

**A explicação vem na mensagem**, e não é um extra. Até aqui, o texto que ensina
o conceito só aparecia a quem falhasse três vezes: quem acertava à primeira
nunca o lia. É a parte deste trabalho que ensina mais, e estava escondida atrás
do erro.

**É um `replace`, não um `push`.** Resolver trinta exercícios de seguida não
deve deixar trinta ecrãs na pilha — e o `v` tem de voltar à lista, não ao
exercício que acabou de ser resolvido.

**O seguinte fica no mesmo trilho**, e nos exames no mesmo **rank**: uma sessão
cronometrada do rank 02 não pode atirar a pessoa para o 05 a meio.

**O avanço procura para a frente e depois dá a volta.** Quem salta o 003 e
resolve o 004 não deve ser mandado para trás a cada acerto; mas também não deve
ficar sem o 003 quando o trilho chegar ao fim.

E o tempo só aparece quando diz alguma coisa: «resolvido em 0s» é ruído, e quem
levou três minutos num exercício quer saber.

---

## O que fazer agora

**Uma coisa, e só uma:** dizer-me quais são os projetos de Python a partir do
milestone 2.

Tudo o resto está feito. O motor de Python está construído e testado — o oráculo,
o trilho de dez exercícios, as nove páginas de biblioteca — porque nada disso
dependia da resposta. O que depende é o **contrato de cada projeto**: a lista de
ficheiros obrigatórios, os imports proibidos, o comando que corre os testes. Essa
parte não dá para escrever sem saber quais são os projetos, da mesma forma que o
contrato do libft não daria para escrever sem saber que funções o subject pede.

Quando disseres os nomes, cada contrato é um `subject.toml` como os outros cinco.

### O que ficou feito

| Fase | Estado |
|---|---|
| 1 Navegação | ✅ |
| 2 Makefile, 50 exercícios | ✅ |
| 3 Biblioteca, 138 páginas em pt/en/fr | ✅ |
| 4 Exames, 70 exercícios e modo cronometrado | ✅ |
| 5 Cinco contratos de projeto | ✅ |
| 6 Python | 🔶 motor feito; faltam os nomes dos projetos |
| 7 Acabamento | ✅ |

180 exercícios em quatro trilhos (592 casos), 87 conceitos na escada, 138 páginas
de biblioteca em três línguas, 5 contratos de projeto, e 508 funções de teste —
783 casos contando os parametrizados.
