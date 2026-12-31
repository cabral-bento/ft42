# Using ft42 well

ft42 is yours to practise with as much as you like. This page says what you can
expect from it and what is good to know. You do not have to accept anything to
use it.

## What it is for

- Practising C, shell, Makefile and Python, rehearsing exams, and checking your
  projects before you hand them in.
- **A pass here does not guarantee your grade at 42.** The grader is a different
  one, and the format of our exams is approximate.
- ft42 is an individual, independent project. It is not an official 42 tool.

## Play fair

- Do not use ft42 during a real exam.
- Do not hand in as yours what you did not do. If you cannot explain it, it is
  not yours yet.
- Seeing the solution is for learning: read it, close it, and write it again on
  your own.
- Your school's rules always count for more than this page. When in doubt, ask
  there.

## Your data

- ft42 sends nothing outside your computer. It has no account and no telemetry.
- Your progress is in `~/.ft42`. Your answers are in the `work` folder inside
  ft42's own folder, or in `~/ft42-rendu`: to see which, open `ft42` and choose
  `10` (Settings).
- If your answers are inside ft42's folder, deleting that folder deletes them
  too. The [README](README.md#where-your-answers-are) says how to keep them.
- `ft42 progress --export p.json` saves a copy of your progress, and
  `ft42 progress --import p.json` merges it in on another machine. Your answers
  are not in that file: copy their folder.
- `ft42 reset <exercise>` erases the history of one exercise. To erase
  everything, delete `~/.ft42` and the folder of your answers; if you ever
  changed that folder, the old one is still there too. There is no way back.

## Other people's code

- Grading a classmate's project means **running their code** on your computer.
- With `bubblewrap` installed, that code runs in a box: no network, and it only
  writes in the working folder. Without it there is some protection, but
  whoever wants to get out, gets out.
- Before you grade someone else's code, run `ft42 doctor`, which tells you
  whether the box is working. If it is not, only run code you trust.

## Copying, changing and sharing

- ft42 is free software, under the Apache 2.0 licence: you can use it, change it
  and share it, under the conditions in the [LICENSE](LICENSE) file.
- **Exception:** the 70 exam exercises of ranks 02 to 06 came from 42_examshell,
  with an authorisation that is for ft42 only. To use them anywhere else, you
  need the authorisation of their authors. It is all in the [NOTICE](NOTICE).

## When something goes wrong

- ft42 makes mistakes. If it fails an answer you believe is right, it may be our
  error: tell us.
- **Errors:** open an [issue on GitHub](https://github.com/cabral-bento/ft42/issues)
  with the name of the exercise, your answer, what ft42 said and the output of
  `ft42 doctor`. The page is public: take out names, passwords and personal
  paths.
- **Security problems:** do not open an issue. Use the private channel in
  [SECURITY.md](SECURITY.md).
