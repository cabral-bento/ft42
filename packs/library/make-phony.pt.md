# Makefile: .PHONY e alvos que não são ficheiros

## O problema

O make trata os alvos como ficheiros. Se existir um ficheiro chamado `clean` e o
alvo `clean` não tiver dependências, o make conclui que está actualizado:

    $ make clean
    make: 'clean' is up to date.

E a receita **não corre**. A pessoa fica a olhar para o ecrã sem entender nada.

Isto parece absurdo até acontecer: um ficheiro `clean` esquecido, uma pasta
chamada `all`, um `test` que ficou de um rascunho.

## A solução

    .PHONY: all clean fclean re

`.PHONY` é um alvo especial. Diz ao make: estes nomes não são ficheiros, por isso
nunca compares datas — corre sempre a receita.

## Quais declarar

Todos os que **não produzem** um ficheiro com o seu nome. Na 42 são sempre estes:

    .PHONY: all clean fclean re bonus

E quais **não** declarar: `$(NAME)`, `main.o`, `programa`. Esses são ficheiros a
sério, e é justamente das suas datas que o make precisa para evitar trabalho.

Declarar um ficheiro como `.PHONY` força-o a ser reconstruído sempre — ou seja,
causa relink de propósito.

## O relink que vem daqui

Um alvo phony **nunca está actualizado**. Logo, se um ficheiro depender de um
alvo phony, esse ficheiro também é sempre refeito:

    $(NAME): $(OBJS) all        ← nunca faças isto

Regra: **nunca ponhas um alvo phony como dependência de um ficheiro.**

## Quando precisas mesmo de um phony como dependência

Acontece com subprojetos: queres chamar o make da subpasta sempre (para ele
decidir se há trabalho), mas não queres religar sempre.

A solução é a dependência **só de ordem**, com `|`:

    $(LIBFT): | libft_build

    libft_build:
    →   @$(MAKE) -C libft

    .PHONY: libft_build

O `|` diz: constrói isto antes, mas **não compares a sua data** para decidir se
refaço o alvo. O make corre o `libft_build`, e a decisão de religar continua a
depender só da data real do `.a`.

A mesma técnica serve para pastas:

    obj/%.o: %.c | obj

Sem o `|`, a data da pasta — que muda sempre que algo é escrito lá dentro —
provocava recompilações.

É uma das partes menos conhecidas do make e uma das mais úteis.

## Onde o pôr

Por convenção, no fim do Makefile, numa linha só. A posição não importa ao make.
