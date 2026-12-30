# Working on ft42 with an AI assistant

You may use an AI assistant to contribute. This page is written for the
assistant: many of them read `AGENTS.md` by themselves. If yours does not, start
with the prompt at the end.

## Who signs

The person who opens the pull request is its only author, and answers for all of
it. An assistant is a tool, like an editor: it is never a contributor.

- No `Co-authored-by` line for an assistant, and none that says a tool generated
  the change, in commits, in the pull request or in the code.
- The commits carry the name and the email of the person, never of the assistant.
- Do not change the git configuration of the person to get there.
- People who really worked together may name each other as usual.

`python3 tools/autoria.py` checks the commits of your branch, and GitHub runs it
on each pull request. To correct the last commit: `git commit --amend`.

If a reviewer asks how something was done, tell the truth, including the use of
an assistant. The person has to be able to explain every line, as in any 42
evaluation.

## Rules of the project

- Read [CONTRIBUTING.md](CONTRIBUTING.md) first. One issue, one small pull
  request.
- **Correct code never fails.** For each new check, write an unusual right answer
  that passes and a likely wrong one that fails.
- A fix brings a test that fails before it and passes after. Show both results.
- One fact lives in one place. Search for what exists before writing it again.
- Python 3.10 and its standard library only.
- Code, comments, tests and commits in English. What the student reads goes
  through `L(pt, en, fr)`.
- Nothing copied from 42 subjects or real exams, and no subject PDFs.
- The exam exercises imported from 42_examshell are not rewritten: see
  [NOTICE](NOTICE).
- Student code only runs through `core/runner.py` and the sandbox.
- Do not say that something works if you did not run it. Say what you left out.

## The roles

ft42 is made by passing the work through different roles. One assistant can play
them one after the other; what matters is that the reviewer starts again from the
request, and does not trust the author.

| Role | What it does | When it is done |
|---|---|---|
| Planner | Reads the issue and the code around it, lists every place the change touches, and proposes the smallest one | The person agreed with the plan |
| Author | Writes the failing test, then the change | The test fails on the old code and passes on the new |
| Content author | Writes exercises and pages, in three languages that say the same | The reference passes, two typical wrong answers fail, every example was run |
| Tester | Uses ft42 as a student would, in a terminal of 80x24: open, fail, correct, pass | Each "Done when" of the issue was seen working |
| Reviewer | Looks for the reason it will fail, breaks the code on purpose to see if a test notices, and corrects nothing | No serious or medium defect is open |

What the reviewer finds goes back to the author, and the correction goes back to
the reviewer.

## The prompt

Replace the number of the issue and paste it:

```text
You are helping me contribute to ft42 (https://github.com/cabral-bento/ft42).
I am working on issue #NUMBER.

Read AGENTS.md and CONTRIBUTING.md and follow them. Then play these roles, one
after the other, and tell me when you change role:

1. Planner: explain the problem in your own words, list the files it touches and
   propose the smallest change. Stop and wait for my yes.
2. Author: write a test that fails today and show me the failure. Then write the
   change and show me the test passing.
3. Tester: use ft42 as a student would and check each "Done when" of the issue.
4. Reviewer: reread the issue and the whole diff as if someone else had written
   them, and look for a real case that breaks it. Correct code must never fail.
   If you find something, go back to 2.

I am the only author. Do not add Co-authored-by lines, "generated with" lines or
your name anywhere, and do not change my git configuration. Do not commit, push
or open a pull request before I say so.

At the end, explain the change so that I can defend it by myself, and tell me
what you did not test.
```
