# Ficheiros de cabeçalho e guardas de inclusão

## Para que servem

Um `.h` guarda as **declarações** que vários `.c` precisam de partilhar:
protótipos de funções, `typedef`, `struct`, macros.

    /* libft.h */
    #ifndef LIBFT_H
    # define LIBFT_H

    # include <stddef.h>

    size_t  ft_strlen(const char *s);
    char    *ft_strdup(const char *s);

    #endif

## O #include é uma cópia literal

O pré-processador substitui a linha `#include "libft.h"` pelo **conteúdo
inteiro** do ficheiro. Não é um import inteligente: é copiar e colar.

    #include "libft.h"      procura ao lado do .c, e nas pastas do -I
    #include <stdio.h>      procura nas pastas do sistema

As aspas são para os teus ficheiros; os angulares para os do sistema.

## A guarda de inclusão

    #ifndef LIBFT_H
    # define LIBFT_H
    ...
    #endif

Lê-se: "se `LIBFT_H` ainda não está definido, define-o e inclui isto".

**Porque é necessária:** se dois ficheiros incluírem o mesmo header, o conteúdo
aparece duas vezes. Um protótipo repetido é inofensivo, mas uma `struct` ou um
`typedef` repetido é erro de compilação:

    error: redefinition of 'struct s_list'

A guarda garante que o conteúdo entra uma vez só, por mais vezes que seja
incluído.

O nome da macro é por convenção o do ficheiro em maiúsculas com `_H`. Tem de ser
**único** no projeto: duas guardas com o mesmo nome fazem o segundo header ser
silenciosamente ignorado, e o erro que daí vem (`undefined reference`) não aponta
para a causa.

## O espaço depois do cardinal

    #ifndef LIBFT_H
    # define LIBFT_H
    # include <stddef.h>
    #endif

A Norma da 42 exige que as directivas dentro de um bloco condicional sejam
indentadas com um espaço depois do `#`. O `#ifndef` e o `#endif` ficam na coluna
zero.

Não é cosmético para o norminette: é uma regra verificada.

## O que vai no .h e o que não vai

**Vai:** protótipos, `typedef`, `struct`, macros, `#include` do sistema que o
próprio header precisa.

**Não vai:** definições de funções, nem variáveis globais. Se o corpo de uma
função estiver num `.h` incluído por dois `.c`, o *linker* vê a função duas
vezes e dá `multiple definition of`.

## O header como dependência do Makefile

O make não lê o teu código: não sabe dos `#include`. Se não declarares o header
nas dependências, mudas uma assinatura e ficas com objectos compilados contra a
versão antiga.

    %.o: %.c libft.h
            $(CC) $(CFLAGS) -c $< -o $@

A solução automática é o `-MMD`, que faz o compilador gerar a lista de
dependências real.
