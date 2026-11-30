# Python: virtual environments and packages

## The problem this solves

Two of your projects need different versions of the same library. Installed
system-wide, only one can win.

A **virtual environment** is a folder with a Python and its packages, isolated
from the system and from your other projects.

## Creating and using one

    python3 -m venv .venv
    source .venv/bin/activate
    pip install pytest
    deactivate

After the `activate`, your prompt changes and `python3` and `pip` become the
folder's. The `deactivate` undoes it.

**Put `.venv/` in `.gitignore`.** They are thousands of files that rebuild in
seconds from the dependency list. Delivering them is like delivering the `.o`
files.

## requirements.txt

    pip freeze > requirements.txt
    pip install -r requirements.txt

The first saves what you have installed, with exact versions. The second rebuilds
the environment on another machine.

It is the Makefile's equivalent for dependencies: the recipe, not the result.

## The import and where Python looks

    import sys           a standard-library module
    import mymodule      a file mymodule.py
    from folder import x a folder with an __init__.py

Python looks in this order: the folder of the file being run, then those in
`PYTHONPATH`, then the environment's.

That has a consequence that bites: **a file of yours called `json.py` hides the
standard library's `json` module**. The error that follows (an `AttributeError` on
a function that clearly exists) does not point at the cause.

Do not give your files the names of well-known modules: `random.py`, `test.py`,
`string.py`, `os.py`.

## The standard library already has a lot

| module | for |
|---|---|
| `sys` | `argv`, `stdin`, `exit` |
| `os` | files, folders, environment variables |
| `pathlib` | paths, with a better interface than `os.path` |
| `json` | reading and writing JSON |
| `re` | regular expressions |
| `subprocess` | running other programs |
| `collections` | `Counter`, `defaultdict`, `deque` |

Before installing a package, it is worth checking whether the standard library
already solves it. Often it does.

## The `if __name__ == "__main__":`

    def add(a, b):
        return a + b


    if __name__ == "__main__":
        print(add(1, 2))

When you run the file, `__name__` is `"__main__"` and the block executes. When
another file imports it, it is the module's name and the block does **not**
execute.

This is what lets one file be a program **and** a library. Without it, importing
your function to test it would run the whole program.

## Three habits

**One environment per project.** Never `pip install` into the system Python: on a
school machine you may not even have permission, and on your laptop it breaks
things.

**`python3 -m pytest` instead of `pytest`.** The `-m` form uses the Python that is
active; the other uses the first `pytest` on the `PATH`, which may belong to
another environment.

**`.venv` with a dot.** It is the convention, and it stays hidden in `ls`.
