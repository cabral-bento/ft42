# argc and argv

## The signature

    int main(int argc, char **argv)

| name | is |
|---|---|
| `argc` | how many arguments, **including** the program's name |
| `argv` | the array of arguments, as strings |

## What arrives inside

For `./program hi world`:

    argc = 3

    argv[0] = "./program"
    argv[1] = "hi"
    argv[2] = "world"
    argv[3] = NULL

Two things to remember:

**`argv[0]` is the program's name.** The real arguments start at `argv[1]`, and
that is why `argc` is always at least 1.

**`argv[argc]` is NULL.** The array always ends in a null pointer, which lets you
walk it without knowing `argc`:

    i = 0;
    while (argv[i])
    {
        write(1, argv[i], strlen(argv[i]));
        i++;
    }

## Validate first

    if (argc != 2)
    {
        write(2, "usage: ./program <file>\n", 24);
        return (1);
    }

A program that assumes it got what it expected fails in confusing ways. Check
`argc` **before** touching `argv[1]`.

Notice two things: the message goes to descriptor `2`, which is stderr, and the
program exits with `1`. That is the convention, and it is what lets whoever calls
the program tell success from failure.

## Everything arrives as text

    ./program 42

`argv[1]` is the string `"42"`, not the number 42. To get the number, you convert
it:

    int n = atoi(argv[1]);

That is why `ft_atoi` exists so early in the course: without it, a program cannot
receive numbers.

## The shell splits the arguments

    ./program hi world            two arguments
    ./program "hi world"          one argument

What decides where an argument ends is the **shell**, not your program. It
receives the list already separated.

That is why a file with spaces in its name needs quotes on the command line —
otherwise the program gets two arguments and finds neither.

## char **argv

The two asterisks mean "pointer to pointer to char": an array of strings.

    char **argv
      │
      ├── argv[0] ──→ ['.']['/']['p']...['\0']
      ├── argv[1] ──→ ['h']['i']['\0']
      └── argv[2] ──→ NULL

It is also written `char *argv[]`. The two forms are equivalent in a function
signature.

This is the same structure `ft_split` returns, and understanding `argv` is the
best preparation for writing it.
