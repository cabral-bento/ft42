# Connecting commands with pipes

## The shell's most important idea

    ls | wc -l

The vertical bar connects one command's output to the next one's input. Both run
at the same time and no file is created.

This is what makes the shell powerful: each command does one simple thing, and
pipes combine them. Instead of one giant program that does everything, you chain
small ones that do little.

## How to read a pipeline

    grep ERROR log.txt | cut -d' ' -f1 | sort | uniq -c | sort -rn | head -3

You read it left to right, like an assembly line:

1. `grep ERROR` — keep only the lines that matter
2. `cut -d' ' -f1` — extract the first field
3. `sort` — bring the equal ones together
4. `uniq -c` — count each group
5. `sort -rn` — sort by the count, biggest first
6. `head -3` — keep the first three

## How to build a pipeline

**In pieces.** Run the first command and look at the result. Add the second and
look again. Only then the third.

Writing six commands at once and then trying to work out what is wrong is much
harder than it looks, and it is the most common mistake beginners make.

## The commands that combine well

| command | does |
|---|---|
| `grep` | filters lines |
| `sort` | sorts |
| `uniq` | removes **adjacent** duplicates |
| `wc -l` | counts lines |
| `head` / `tail` | the first / last ones |
| `cut` | extracts columns by separator |
| `tr` | swaps or deletes characters |
| `sed` | substitutes text |
| `awk` | works with fields |

## The recipe you will always use

    sort f | uniq -c | sort -rn

"what appears most often". The `sort` brings the equal ones together because
`uniq` only sees adjacent duplicates; `uniq -c` counts; `sort -rn` sorts by the
count.

The `-n` is essential: without it the sort is alphabetical and `9` comes after
`10`.

## Only stdout travels

A pipe connects **stdout** to stdin. stderr still goes to the screen.

That is deliberate and useful: error messages do not contaminate the data you are
processing. If you want them to travel too:

    command 2>&1 | grep something

## Programs adapt

`ls` prints in columns when it is talking to a terminal and one name per line
when it is talking to a pipe. It is not magic: programs can tell whether their
output is a terminal, and many change format.

That is why `ls | wc -l` gives the right number of files.
