# Moving between folders

## The three commands

    pwd     where am I
    ls      what is here
    cd      go somewhere else

They are the first ones you learn and the most used of all.

## pwd — where am I

`pwd` stands for **p**rint **w**orking **d**irectory. It prints the absolute path
of the folder you are in:

    $ pwd
    /home/cabral/Desktop

The "working directory" is a property of your session. Every relative command
starts from it.

## ls — what is here

`ls` lists the contents. With no arguments, it lists the current folder.

The options worth knowing:

| option | what it does |
|---|---|
| `-a` | also shows hidden names (the ones starting with a dot) |
| `-l` | one line per file, with permissions, owner, size and date |
| `-h` | readable sizes (`4.0K` instead of `4096`) — used with `-l` |
| `-t` | sorts newest first |
| `-R` | goes down into subfolders |

They combine: `ls -lah` is the most common form of all.

With an argument, it lists another folder without going there: `ls /usr/bin`.

## cd — changing folder

| command | effect |
|---|---|
| `cd Desktop` | enters the `Desktop` subfolder |
| `cd ..` | goes up one level |
| `cd` | back to your home folder |
| `cd ~` | the same |
| `cd /usr/bin` | goes to an absolute path |
| `cd -` | back to the folder you were in before |

`cd -` is more useful than it looks: it jumps between two places without typing
the paths.

## Silence means success

`cd` prints nothing when it works. That is not missing information — it is the
Unix convention: a command that succeeded stays quiet, and only speaks when
there is a problem.

That is what lets you chain commands without flooding the screen. If you want to
confirm the `cd` worked, run `pwd`.

## When you get lost

Two commands fix any disorientation:

    pwd     to know where you are
    cd      to go back to the start

And if a path does not work, `ls` of the folder above shows you the right names.
Almost always it is a misspelt name or a wrong capital letter.
