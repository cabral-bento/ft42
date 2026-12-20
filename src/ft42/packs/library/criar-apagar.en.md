# Creating, copying, moving and deleting

## The five commands

    mkdir   create a folder
    touch   create an empty file
    cp      copy
    mv      move or rename
    rm      delete

## mkdir — creating folders

    mkdir coursework

Two options worth knowing:

`mkdir -p a/b/c` creates the whole chain. Without `-p` it fails if `a` does not
exist, because you cannot create `b` inside a folder that does not exist.

`-p` also **does not complain** if the folder already exists, which makes it safe
in scripts: `mkdir -p obj` can run a thousand times without an error.

## touch — creating files

    touch diary.txt

Creates the file if it does not exist. If it does exist, it **deletes nothing** —
it only updates the modification date, as if you had "touched" it. Running
`touch` on a file with content is safe.

To create a file that already has text, use redirection: `echo hi > f.txt`.

## cp and mv — the order is always the same

    cp source destination
    mv source destination

**From where** first, **to where** after. In every command of this kind.

`cp` leaves the original; `mv` does not.

For folders, `cp` needs `-r` (*recursive*): `cp -r folder copy`. `mv` does not,
because moving a folder is just changing one entry.

Renaming and moving are the same operation:

    mv a.txt b.txt          renames
    mv a.txt folder/        moves
    mv a.txt folder/b.txt   both

It makes sense once you see that a file's name is just an entry in a folder.

## rm — there is no recycle bin

    rm junk.txt
    rm -r folder

**What `rm` deletes is gone.** There is no Ctrl+Z, there is no trash folder. It
is the most important difference between the terminal and a graphical file
manager.

Three habits that will save you:

**Use Tab to complete names.** A misspelt name in an `rm` is a real problem.

**Before deleting with a pattern, list first.** Run `ls *.txt` and look at what
came out. Only then swap the `ls` for `rm`.

**Be suspicious of spaces.** `rm -r / home` is not `rm -r /home`. The first one
tries to delete the root of the system.

`rm -i` asks before each file. It is slow and, while you are learning, it is
worth it.

## Overwriting without warning

`cp` and `mv` write over the destination **without asking**. If `copy.txt`
already existed with your work in it, it is gone.

Both accept `-i`, which asks first. And `cp -n` never overwrites.
