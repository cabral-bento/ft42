# Patterns and shell expansion

## The shell is what expands

    ls *.txt

The shell looks at the folder, finds `a.txt` and `b.txt`, and actually runs
`ls a.txt b.txt`. **`ls` never sees the asterisk.**

This is called *globbing*, and understanding who does the work explains
everything else.

## The patterns

| pattern | matches |
|---|---|
| `*` | any sequence, including empty |
| `?` | exactly one character |
| `[abc]` | one of `a`, `b` or `c` |
| `[0-9]` | one digit |
| `[a-z]` | one lowercase letter |
| `[!abc]` | any one **except** those |

They combine: `log[0-9].txt` matches `log1.txt` but not `log10.txt` or
`logA.txt`.

## What `*` does not do

**It does not cross slashes.** `*.c` will not find `src/a.c`. For that you need
`*/*.c` or `find`.

**It does not see hidden names.** `*` does not match names starting with a dot.
That is deliberate: otherwise `rm *` would delete your settings.

## When nothing matches

    $ ls *.xyz
    ls: cannot access '*.xyz': No such file or directory

The shell found nothing, so it left `*.xyz` literal and `ls` complained about a
file with that name. It is not an error from `ls` — it is an expansion that had
nothing to expand.

## That is why find needs quotes

    find . -name '*.txt'       correct
    find . -name *.txt         risky

In the second case the shell expands `*.txt` **before** `find` receives it, and
`find` ends up with a list of names instead of a pattern. Sometimes it works by
accident; almost always it does not.

The rule: when you want the program to receive the asterisk, quote it.

## Braces — expansion without looking at the disk

    echo {a,b,c}.txt        a.txt b.txt c.txt
    echo file{1..5}         file1 file2 ... file5
    mkdir -p project/{src,include,obj}

Braces differ from `*`: they **do not check whether the files exist**. They
generate text. That is why they are for creating things, while `*` is only for
finding them.

## Check before you delete

Before an `rm` with a pattern, run the same pattern with `ls`:

    ls *.tmp        look at what came out
    rm *.tmp        only then

It costs two seconds and avoids the kind of mistake that cannot be undone.
