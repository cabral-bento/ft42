# Python: automatic tests

## A test is a sentence you can run

    def test_double():
        assert double(2) == 4

That is it. A function whose name starts with `test_`, and an `assert`.

    python3 -m pytest

`pytest` discovers the `test_*.py` files, runs the `test_*` functions, and says
what passed and what failed.

## What pytest shows when it fails

    def test_double():
>       assert double(2) == 4
E       assert 5 == 4
E        +  where 5 = double(2)

This is the reason for using a plain `assert` instead of an `assertEqual`:
`pytest` rewrites the expression and shows **the values**, not just that it
failed.

In C, to get this, you write the macros yourself. Here it comes for free.

## The structure

    project/
    ├── calculator.py
    └── test_calculator.py

And in the test:

    from calculator import add


    def test_add_positives():
        assert add(2, 3) == 5


    def test_add_negatives():
        assert add(-1, -1) == -2

The `import` is what forces your module to have the
`if __name__ == "__main__":` — without it, importing the function would run the
program.

## Test the hard case first

    def test_empty_list():
        assert median([]) is None


    def test_one_element():
        assert median([7]) == 7

The interesting cases are the edges: empty, just one, negatives, the largest
possible. The middle case nearly always works by accident.

It is the same discipline as `INT_MIN` in `ft_atoi`: the test that catches the bug
is the edge one, not the middle one.

## Testing that it raises

    import pytest


    def test_division_by_zero():
        with pytest.raises(ZeroDivisionError):
            divide(1, 0)

The test passes if the exception happens, and fails if it does **not**. It is how
you check that code refuses what it should refuse.

## Cases in a table

    @pytest.mark.parametrize("input,expected", [
        (0, 0),
        (1, 2),
        (-5, -10),
    ])
    def test_double(input, expected):
        assert double(input) == expected

Three tests from one function. Each row appears separately in the report, so you
know **which** one failed — and it is not the same as a loop inside one test,
which stops at the first error.

## Setting up and cleaning up

    @pytest.fixture
    def thefile(tmp_path):
        path = tmp_path / "data.txt"
        path.write_text("hi\n")
        return path


    def test_read(thefile):
        assert read(thefile) == "hi\n"

A *fixture* is the setup a test needs. `tmp_path` is one `pytest` brings along: a
temporary folder, new for each test and deleted afterwards.

Never write into the project's folder in a test. A test that leaves rubbish fails
the second time it runs, and the diagnosis is confusing.

## The commands you will use

| command | does |
|---|---|
| `python3 -m pytest` | runs everything |
| `-v` | one name per line |
| `-x` | stops at the first error |
| `-k name` | only the tests whose name matches |
| `--lf` | only the ones that failed last time |

`--lf` with `-x` is the working loop: fix one, run again, move on to the next.
