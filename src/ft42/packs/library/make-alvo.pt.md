# Makefile: um alvo e a sua receita

## A forma

    alvo: dependencias
    <TAB>receita

Um Makefile é uma lista de alvos. Cada um diz **o que produzir**, **de que é
feito**, e **como se faz**.

    programa: main.c
    →   cc -Wall -Wextra -Werror main.c -o programa

(o `→` é um tab)

## O tab não é negociável

Toda a receita começa por um **tab**, nunca por espaços. Se usares espaços:

    Makefile:2: *** missing separator.  Stop.

A mensagem não diz nada sobre tabs, e é por isso que este erro custa tanto a
quem começa. É a regra mais antiga e mais surpreendente do make, e vem de 1976 —
o autor reconheceu mais tarde que foi um erro de desenho, mas na altura já havia
utilizadores demais para a mudar.

A definição de variáveis, pelo contrário, **não** leva tab. Tabs são só para
receitas.

## O primeiro alvo é o que corre por omissão

`make` sem argumentos corre o **primeiro alvo do ficheiro**. Não há nada de
especial num nome.

É por isso que praticamente todos os Makefiles começam com `all`: não porque
`all` seja mágico, mas porque está em primeiro lugar. Se puseres `clean` à
frente, `make` sozinho passa a limpar.

Regra prática: põe sempre o alvo que constrói o projeto em primeiro lugar.

## Um alvo pode não ter receita

    all: programa

Perfeitamente válido: o trabalho deste alvo é só juntar dependências. O make
constrói o `programa` e considera o `all` feito.

## Um alvo pode não ter dependências

    clean:
    →   rm -f *.o

Também válido. Mas tem uma consequência: um alvo sem dependências só é
construído **se o ficheiro com o seu nome não existir**. É o que torna o
`.PHONY` necessário.

## Várias linhas de receita

    $(NAME): $(OBJS)
    →   @echo A compilar $@
    →   @$(CC) $^ -o $@

Cada linha corre numa **shell separada**. Isso tem uma consequência importante:

    →   cd outra_pasta
    →   pwd                 continua na pasta original

Para encadear, junta com `&&` na mesma linha.

## @ e -

Um `@` no início da linha esconde o comando (corre, mas não aparece). Um `-` diz
ao make para continuar mesmo que o comando falhe.

    →   @echo a compilar
    →   -rm -f ficheiro_que_talvez_nao_exista

Usa o `@` com juízo: um Makefile que silencia tudo deixa-te sem saber com que
flags compilou quando algo corre mal.
