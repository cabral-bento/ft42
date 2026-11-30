# What a compiler does

## From text to program

You write text in a `.c` file. The processor does not understand text: it
understands binary instructions. The compiler is the translator.

    cc main.c -o program
    ./program

## The four stages

A compilation goes through four stages, and it is worth knowing why that matters
when something fails.

**1. Preprocessing.** It resolves the lines starting with `#`: it replaces each
`#include` with the file's contents, expands the `#define`s, decides the
`#ifdef`s. The result is one giant `.c` file with nothing but C code.

    cc -E main.c        shows the result of this stage

**2. Compilation.** It translates the C into assembly.

**3. Assembly.** It translates the assembly into machine code, into an object
file `.o`. That still does not run: it has holes where functions from other files
should be.

    cc -c main.c        stops here, and gives you main.o

**4. Linking.** It joins the `.o` files and the libraries, fills the holes, and
produces the executable.

## Why knowing this helps

Because the error messages are different at each stage, and they tell you where
to look.

| message | stage | typical cause |
|---|---|---|
| `No such file or directory` on an include | 1 | wrong path, missing `-I` |
| `expected ';' before` | 2 | a syntax error of yours |
| `implicit declaration of function` | 2 | a missing `#include` or prototype |
| `undefined reference to` | 4 | the function is in no `.o` and no library |

`undefined reference` is the one that confuses most, because the code compiles
and only fails at the end. It means: "I know this function exists (I saw the
prototype), but I cannot find its body".

## The 42 flags

    cc -Wall -Wextra -Werror main.c -o program

| flag | does |
|---|---|
| `-Wall` | turns on the common warnings |
| `-Wextra` | turns on a few more |
| `-Werror` | turns any warning into an error |

They are required in every project. The moulinette compiles with them, and a
project that only compiles without them has failed.

`-Werror` looks hostile and is the best of the three: a compiler warning is
almost always a bug warning you ahead of time.

## Others you will use

| flag | what it is for |
|---|---|
| `-o name` | what the result is called |
| `-c` | stops at stage 3, produces a `.o` |
| `-I folder` | where to look for headers |
| `-g` | keeps information for the debugger |
| `-fsanitize=address` | detects memory errors at runtime |

`cc` and `gcc` are practically the same on most Linux systems; `cc` is the
generic name and it is what the subjects use.
