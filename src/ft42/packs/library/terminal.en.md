# What a terminal is

## The idea

A terminal is a way of giving the computer orders by writing instead of clicking.

Everything you do with the mouse — opening folders, copying files, installing
programs — can also be done by writing. And a lot of what you **cannot** do with
the mouse can only be done this way.

When you open a terminal, you see something like:

    cabral@machine:~$

That is called the **prompt**. It means "I am waiting". You write a command,
press Enter, and the computer does what you asked.

## Why it is worth it

Three concrete reasons, not philosophical ones.

**It repeats.** A command can be saved in a file and run a thousand times. A
sequence of clicks cannot.

**It combines.** You can wire commands into each other and build things nobody
wrote. That is what you will learn with pipes.

**It is what servers have.** A machine serving web pages has no screen.
Everything done on it is done through a terminal.

## The anatomy of a command

    ls -l /home
    │  │   │
    │  │   └── argument: what it works on
    │  └────── option: how it works
    └───────── the command: what to do

Options start with `-` and change the behaviour. Arguments say what it acts on.
Many commands work with neither.

## Things that will save you time

**Tab completes.** Type `dow` and press Tab: it becomes `Downloads/`. Use it
always. Besides being faster, it prevents typos — and a misspelt name in a
command that deletes files is a real problem.

**Arrows walk the history.** Up arrow brings back the previous command. Do not
retype what you already typed.

**Ctrl+C interrupts.** If a command hangs or prints without stopping, Ctrl+C
kills it.

**Ctrl+L clears the screen.** The same as the `clear` command, but faster.

## What it is not

A terminal is not more dangerous than a file manager. It is more **direct**: it
does exactly what you say, without asking "are you sure?". That is the whole
difference, and it is why reading a command before pressing Enter pays off.
