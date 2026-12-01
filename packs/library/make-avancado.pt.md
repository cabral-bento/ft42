# O make a sério: ordem, paralelismo e regras especiais

## o que é

As partes do make que resolvem os problemas que aparecem quando um projeto
cresce: pastas de objectos, compilação em paralelo, alvos a meio que ficam
corrompidos, e regras que o make inventa sozinho.

## como se escreve

    $(OBJS): | obj               pré-requisito só de ORDEM
    obj:
    →   mkdir -p obj

    $(OBJS): obj/%.o: src/%.c    regra de padrão ESTÁTICA
    →   $(CC) -c $< -o $@

    .DELETE_ON_ERROR:            apaga o alvo se a receita falhar
    .ONESHELL:                   a receita toda numa shell só
    .NOTPARALLEL:                desliga o -j neste Makefile
    .SECONDARY: $(INTERMEDIOS)   não apagar os ficheiros intermédios
    .SUFFIXES:                   (vazio) desliga as regras de sufixo antigas

    MAKEFLAGS += --no-builtin-rules --no-print-directory
    make -j4                     quatro receitas ao mesmo tempo
    make -n                       mostra o que faria, sem fazer
    make -B                       refaz tudo, ignorando as datas
    make -q alvo                  responde pelo código: está actualizado?

    $*      o que o % casou        $(@D)   a pasta do alvo
    $?      as dependências mais recentes que o alvo
    $(@F)   o nome do alvo sem a pasta

## como funciona

**O make compara datas, e uma pasta muda de data a cada ficheiro criado lá
dentro.** É por isso que `$(OBJS): obj` está errado: cada objecto novo muda a
data da pasta, e a pasta mais recente que um objecto faz o make recompilar esse
objecto. O `|` resolve: `$(OBJS): | obj` diz «a pasta tem de existir, mas não
olhes para a data dela».

**Uma regra de padrão (`%.o: %.c`) aplica-se a qualquer alvo que encaixe; uma
estática (`$(OBJS): obj/%.o: src/%.c`) aplica-se só à lista.** A estática é mais
segura em projetos com várias pastas: evita que o make tente construir
`qualquer/coisa.o` com a regra errada.

**`.DELETE_ON_ERROR` é a regra especial que mais devia ser usada e menos é.**
Sem ela, uma receita que falhe a meio deixa o alvo escrito e incompleto — e o
`make` seguinte vê um ficheiro mais recente que as dependências, acha que está
actualizado, e usa um binário corrompido.

**Cada linha de uma receita é uma shell nova.** O `.ONESHELL` muda isso para
todo o Makefile, e com ele os `cd` e as variáveis de shell sobrevivem entre
linhas. O custo é que o `-e` deixa de valer por linha: um erro no meio não pára
a receita, a não ser com `set -e` no topo.

**O `-j` só funciona se as dependências estiverem **todas** declaradas.** Em
série, uma dependência esquecida funciona por acidente — a ordem do ficheiro
salva. Com `-j4`, duas receitas correm ao mesmo tempo e a que precisava da outra
falha. Um Makefile que só funciona sem `-j` é um Makefile com um bug.

**O make tem regras implícitas e elas atrapalham.** Num projeto com `main.c` e
sem Makefile, `make main` compila. É cómodo e, num projeto a sério, é uma fonte
de surpresas: um alvo com um nome parecido com uma regra implícita é construído
de forma inesperada. `MAKEFLAGS += --no-builtin-rules` desliga-as.

**As variáveis automáticas que ninguém usa e valem a pena:** `$*` é o que o `%`
casou (o *stem*), `$(@D)` é a pasta do alvo — `mkdir -p $(@D)` cria a pasta do
objecto seja em que nível for — e `$?` são só as dependências mais recentes que
o alvo, que é o que um alvo de arquivo quer.

**`make -n` é a ferramenta de depuração.** Mostra os comandos que correria, sem
os correr. Com `$(MAKE)` nas receitas recursivas, o `-n` propaga-se; com `make`
escrito à mão, o sub-make corre a sério e estraga o ensaio.

## exemplos

A pasta de objectos, feita bem:

    OBJDIR = obj
    OBJS = $(addprefix $(OBJDIR)/,$(SRCS:.c=.o))

    $(OBJS): | $(OBJDIR)

    $(OBJDIR):
    →   mkdir -p $(OBJDIR)

Ou, sem regra para a pasta, com a variável automática:

    obj/%.o: src/%.c
    →   mkdir -p $(@D)
    →   $(CC) $(CFLAGS) -c $< -o $@

Uma regra estática, que só serve a lista que conhecemos:

    $(OBJS): obj/%.o: src/%.c
    →   $(CC) $(CFLAGS) -c $< -o $@

Proteger-se de um alvo corrompido:

    .DELETE_ON_ERROR:

Uma linha, no topo, e nunca mais um binário meio escrito.

Ligar excluindo os headers das dependências:

    $(NAME): $(OBJS) $(HEADERS)
    →   $(CC) $(CFLAGS) $(filter %.o,$^) -o $@

Sem o `filter`, o `$^` levaria os `.h` à linha de ligação.

Compilar em paralelo, e garantir que é seguro:

    make -j4
    make -j4 2>&1 | tee registo    # se falhar com -j e não sem, há deps a faltar

Ver o que o make faria:

    make -n
    make -n re        # mostra o fclean e o all, sem apagar nada

Gerar regras com `eval`, para três bibliotecas iguais:

    define REGRA
    $(1)/$(1).a:
    →   $(MAKE) -C $(1)
    endef

    $(foreach l,$(LIBS),$(eval $(call REGRA,$(l))))

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `$(OBJS): obj` | recompila tudo a cada objecto novo | `$(OBJS): \| obj` |
| sem `.DELETE_ON_ERROR` | um alvo corrompido parece actualizado | pôr a linha |
| `cd x` numa linha e o resto noutra | cada linha é uma shell nova | juntar com `&&`, ou `.ONESHELL` |
| `make -j` num Makefile com deps a faltar | falha de forma aleatória | declarar as dependências |
| `$^` numa ligação com headers | passa os `.h` ao linker | `$(filter %.o,$^)` |
| `make` em vez de `$(MAKE)` | o `-n` e o `-j` não propagam | `$(MAKE)` |
| alvos sem `.PHONY` num projeto com ficheiro homónimo | o make acha que está feito | `.PHONY: all clean fclean re` |
| confiar nas regras implícitas | compila de forma inesperada | `--no-builtin-rules` |

## ver também

- **funções de texto do make** — como se constroem as listas
- **condicionais e inclusão** — `-MMD -MP` e a configuração
- **regras de padrão** — o `%` e as variáveis automáticas
- **o Makefile completo** — tudo isto junto, num projeto
- **guiões robustos** — a mesma ideia de falhar cedo, na shell
