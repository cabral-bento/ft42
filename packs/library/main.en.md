# The main function and your first program

## The entry point

    int main(void)
    {
        return (0);
    }

Every C program starts at `main`. The system calls it, and when it ends the
program ends.

It is not a name chosen by convention: the *linker* literally looks for the
symbol `main`. Without it, you get `undefined reference to main`.

## What the return means

The number `main` returns is the program's **exit code**. `0` means success;
anything else means failure.

    $ ./program
    $ echo $?
    0

This is what makes `make && ./program` work: `&&` only runs the second if the
first returned zero.

By convention, programs use different codes for different problems — `1` for
wrong usage, `2` for a missing file, for example. Whoever calls the program can
tell the cases apart.

## The two forms

    int main(void)                      no arguments
    int main(int argc, char **argv)      with command-line arguments

The second is the subject of the page on `argc` and `argv`.

Writing `int main()` with empty parentheses works, but `void` is explicit and it
is what the 42 Norm expects.

## The first program that prints

With the standard library:

    #include <stdio.h>

    int main(void)
    {
        printf("hi\n");
        return (0);
    }

In 42 projects, `printf` is often not allowed. You use `write`:

    #include <unistd.h>

    int main(void)
    {
        write(1, "hi\n", 3);
        return (0);
    }

The `1` is the stdout descriptor, and the `3` is the number of bytes — counting
the `\n`.

## The \n is not decoration

Without it, the output sits on the same line as the prompt:

    $ ./program
    hi$

Always print the newline at the end. It is what every terminal program does, and
it is what the tests expect.

## Compiling and running

    cc -Wall -Wextra -Werror main.c -o program
    ./program

The `./` is required, because the shell does not look for programs in the current
folder.
