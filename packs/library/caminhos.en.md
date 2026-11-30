# Paths, folders and files

## The tree

The system's files are organised in a tree. The root is called `/` — a single
slash.

    /
    ├── home
    │   └── cabral          ← your home folder
    │       ├── Desktop
    │       └── Downloads
    ├── usr
    │   └── bin             ← where the programs live
    └── tmp                 ← temporary files

There are no drive letters like on Windows. Everything hangs off `/`, including
external disks and USB sticks.

## Absolute path and relative path

An **absolute path** starts at `/` and says exactly where something is:

    /home/cabral/Desktop/notes.txt

It works from anywhere, like a complete postal address.

A **relative path** does not start with `/` and is counted from where you are:

    Desktop/notes.txt

If you are in `/home/cabral`, both point at the same file. If you are somewhere
else, the second points at something else or at nothing.

## The three shortcuts you will always use

| shortcut | means |
|---|---|
| `.` | the folder I am in |
| `..` | the folder above |
| `~` | my home folder |

They are not writing tricks: `.` and `..` are real entries in every folder, and
you can see them with `ls -a`.

They combine: `../../Downloads` goes up two levels and into `Downloads`. And
`~/Desktop` is your home folder plus `Desktop`, from wherever you are.

## Names: what Unix does differently

**Capitals count.** `Notes.txt` and `notes.txt` are two different files. This
catches people coming from Windows, and it catches them most in code: `#include
"Libft.h"` will not find `libft.h`.

**The extension is not required and means nothing to the system.** A file called
`program` can be executable and one called `photo.png` can be text. The extension
is a convention for humans and for programs, not a rule.

**Names with spaces are trouble.** `my file.txt` has to be written
`"my file.txt"` or `my\ file.txt`, otherwise the command sees two arguments.
That is why almost everyone avoids spaces in the names of working files.

**A leading dot hides.** `.bashrc` does not show up in a normal `ls`. It is where
programs keep their settings.
