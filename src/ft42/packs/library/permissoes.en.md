# File permissions

## Reading what `ls -l` shows

    -rwxr-xr-x  1 cabral cabral  8976 Nov 30 10:00 program
    │└┬┘└┬┘└┬┘
    │ │  │  └── others: r-x  read and execute
    │ │  └───── group:  r-x  read and execute
    │ └──────── owner:  rwx  read, write and execute
    └────────── type:   -    regular file (d would be a folder)

Three permissions — read (`r`), write (`w`), execute (`x`) — for three groups:
the owner, the group, and everyone else.

## chmod — changing permissions

There are two notations and both are worth knowing.

**Symbolic**, for one-off changes:

    chmod +x script.sh      adds execute for everyone
    chmod u+x script.sh     only for the owner
    chmod -w file           removes write
    chmod g+rw file         gives read and write to the group

**Octal**, to set everything at once:

    chmod 755 program
    chmod 644 data.txt

Each digit is the sum of: 4 for read, 2 for write, 1 for execute.

| digit | permissions |
|---|---|
| 7 | rwx (4+2+1) |
| 6 | rw- (4+2) |
| 5 | r-x (4+1) |
| 4 | r-- |
| 0 | --- |

`755` means owner 7 (rwx), group 5 (r-x), others 5 (r-x).

**Two combinations cover nearly everything:** `755` for programs and folders,
`644` for data files.

## What `x` means on a folder

On a file, `x` is "can be executed". On a folder, `x` is "can be entered".

A folder with `r` but no `x` lets you list the names and not reach what is
inside. A folder with `x` but no `r` lets you go in if you know the name, but not
list it. This is used in earnest on servers.

## Why a script needs +x

A text file is not executable by default, even if it has a shebang. Writing the
script is one step; giving it permission is another:

    chmod +x run.sh
    ./run.sh

Without the `chmod`, you get `Permission denied`.

An alternative without permissions: `bash run.sh` — here the executable is
`bash`, and your script is just an argument it reads.

## The `./` is required

    ./run.sh      works
    run.sh        command not found

The shell only looks for programs in the folders listed in the `PATH` variable,
and the current folder is **not** there — on purpose, for safety: otherwise a
file called `ls` in any folder would start running instead of the real `ls`.

The `./` says explicitly "this file, right here".
