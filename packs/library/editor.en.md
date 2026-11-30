# Writing in a text editor

## Pick one, and know how to leave the others

You will need to edit files in the terminal. There are several editors and it
does not much matter which you pick — what matters is knowing how to **get out**
of the one you fell into by accident.

## nano — the simple one

    nano file.txt

You type as in a normal editor. The keys appear at the bottom of the screen,
where `^` means Ctrl:

| key | does |
|---|---|
| Ctrl+O | save |
| Ctrl+X | quit |
| Ctrl+W | search |
| Ctrl+K | cut the line |

It is the editor to recommend if you have never used one. No modes, no
surprises.

## vim — the one you will run into

    vim file.txt

vim has **modes**, and that is what confuses everyone the first time. When it
opens you are in command mode: the letters you type are orders, not text.

The minimum to survive:

| key | does |
|---|---|
| `i` | enter insert mode (there you type text) |
| Esc | back to command mode |
| `:w` | save |
| `:q` | quit |
| `:wq` | save and quit |
| `:q!` | quit **without** saving |

**If you are stuck in vim:** press Esc, then type `:q!` and Enter. It leaves
without saving anything.

This is not a running joke by accident — vim is the default editor on many
systems, and `git commit` with no message opens it.

## Why Esc is the most important key

In insert mode, Esc goes back to commands. In command mode, Esc does no harm at
all. Therefore: **when you do not know where you are, press Esc**.

## You do not need to master a terminal editor

For writing code, use whatever graphical editor you prefer — VS Code, anything.
What you need nano or vim for is quick edits: fixing a line in a Makefile,
writing a commit message, changing a setting on a remote machine with no
graphical environment.

Learn nano properly and the minimum of vim. That is enough.
