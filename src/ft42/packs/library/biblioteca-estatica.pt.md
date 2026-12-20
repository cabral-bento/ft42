# Bibliotecas estáticas

## O que é um .a

Um ficheiro `.a` é um **arquivo de objectos**: um contentor que junta vários `.o`
num ficheiro só.

É o que o libft produz. Não é um programa — não corre — é um conjunto de funções
prontas a serem ligadas a programas.

## Criar

    ar rcs libteste.a a.o b.o

O `ar` é o arquivador. As três letras:

| letra | faz |
|---|---|
| `r` | insere ou substitui os membros |
| `c` | cria o arquivo sem avisar que não existia |
| `s` | escreve o índice de símbolos |

O `s` é o que o linker precisa para encontrar as funções sem percorrer tudo.
Antigamente era preciso correr `ranlib` depois do `ar` para o gerar; o `s` faz
isso, e é por isso que já não se vê `ranlib`.

Repara que **não é o `cc` que arquiva**. O `cc` compila e liga; o `ar` arquiva.

## No Makefile

    NAME = libft.a

    $(NAME): $(OBJS)
    →   ar rcs $(NAME) $(OBJS)

É a única linha que distingue o Makefile de uma biblioteca do de um executável.

## Usar

Duas formas.

**Pelo caminho do ficheiro:**

    cc main.o libft.a -o programa

**Com -L e -l:**

    cc main.o -L. -lft -o programa

O `-L.` diz "procura bibliotecas na pasta actual" e o `-lft` diz "usa
`libft.a`". O `-l` acrescenta o `lib` e o `.a` sozinho — é por isso que as
bibliotecas se chamam todas `libalgo.a`.

## A ordem importa, e isto surpreende todos

    cc main.o libft.a -o prog      funciona
    cc libft.a main.o -o prog      undefined reference

O linker lê a linha **da esquerda para a direita**. Quando encontra uma
biblioteca, retira dela apenas os símbolos que ainda estão em falta. Se a
biblioteca vier primeiro, nada está em falta ainda, ela é descartada, e as
funções que estão lá dentro aparecem como inexistentes.

**Regra: primeiro os teus objectos, depois as bibliotecas.**

## Inspeccionar

    ar -t libft.a           que objectos tem dentro
    nm libft.a              que símbolos define e precisa
    nm -u libft.a           só os que PRECISA (undefined)

O `nm -u` é a ferramenta para verificar se usaste alguma função proibida: lista
tudo o que a tua biblioteca espera que alguém lhe dê. Se aparecer `printf` num
projeto onde ele não é permitido, é aí que se vê.

Vale a pena correr antes de entregar.

## Estática e dinâmica

Uma biblioteca **estática** (`.a`) é copiada para dentro do executável na
ligação. O programa fica maior e independente.

Uma **dinâmica** (`.so`) é carregada em execução. O executável fica pequeno mas
precisa do `.so` presente na máquina.

A 42 usa estáticas, e é a escolha certa para o curso: não há dependências de
instalação, e o executável corre em qualquer máquina compatível.
