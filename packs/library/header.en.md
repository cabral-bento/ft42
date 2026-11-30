# Header files and include guards

## What they are for

A `.h` holds the **declarations** that several `.c` files need to share: function
prototypes, `typedef`s, `struct`s, macros.

    /* libft.h */
    #ifndef LIBFT_H
    # define LIBFT_H

    # include <stddef.h>

    size_t  ft_strlen(const char *s);
    char    *ft_strdup(const char *s);

    #endif

## The #include is a literal copy

The preprocessor replaces the line `#include "libft.h"` with the **entire
contents** of the file. It is not a clever import: it is copy and paste.

    #include "libft.h"      looks next to the .c, and in the -I folders
    #include <stdio.h>      looks in the system folders

The quotes are for your files; the angle brackets for the system's.

## The include guard

    #ifndef LIBFT_H
    # define LIBFT_H
    ...
    #endif

It reads: "if `LIBFT_H` is not yet defined, define it and include this".

**Why it is necessary:** if two files include the same header, the contents appear
twice. A repeated prototype is harmless, but a repeated `struct` or `typedef` is a
compile error:

    error: redefinition of 'struct s_list'

The guard guarantees the contents go in only once, however many times it is
included.

The macro's name is by convention the file's in capitals with `_H`. It has to be
**unique** in the project: two guards with the same name make the second header be
silently ignored, and the error that follows (`undefined reference`) does not point
at the cause.

## The space after the hash

    #ifndef LIBFT_H
    # define LIBFT_H
    # include <stddef.h>
    #endif

The 42 Norm requires the directives inside a conditional block to be indented with
one space after the `#`. The `#ifndef` and the `#endif` stay in column zero.

It is not cosmetic for the norminette: it is a checked rule.

## What goes in the .h and what does not

**Goes in:** prototypes, `typedef`s, `struct`s, macros, the system `#include`s the
header itself needs.

**Does not:** function definitions, nor global variables. If a function's body is
in a `.h` included by two `.c` files, the *linker* sees the function twice and
gives `multiple definition of`.

## The header as a Makefile dependency

make does not read your code: it knows nothing about the `#include`s. If you do
not declare the header in the dependencies, you change a signature and end up with
objects compiled against the old version.

    %.o: %.c libft.h
            $(CC) $(CFLAGS) -c $< -o $@

The automatic solution is `-MMD`, which makes the compiler generate the real
dependency list.
