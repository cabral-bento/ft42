# Characters and the ASCII table

## what it is

In C a character **is** a number. `'A'` is 65, `'0'` is 48, and the ASCII table
is the map between the two. Understanding that solves half the rank 02 exam
exercises.

## how you write it

    char    c = 'A';          65
    int     n = c + 1;        66, que é 'B'
    write(1, &c, 1);          escreve um caractere

    '0'  48      '9'  57      os dígitos, seguidos
    'A'  65      'Z'  90      as maiúsculas, seguidas
    'a'  97      'z'  122     as minúsculas, seguidas
    ' '  32      '\t' 9       '\n' 10      o espaço e os brancos

    c - '0'                   de caractere para dígito: '7' -> 7
    n + '0'                   de dígito para caractere: 7 -> '7'
    c - 'a' + 'A'             de minúscula para maiúscula
    c + 32                    o mesmo, pela distância fixa

## how it works

**The three ranges are contiguous.** `'0'` to `'9'`, `'A'` to `'Z'` and `'a'` to
`'z'` are blocks of consecutive codes. That is what makes
`c >= '0' && c <= '9'` work as a digit test, and `c - '0'` give the value.

**The distance between upper and lower case is 32 — a power of two.** `'a'` is
`'A'` with bit 5 set, which explains why `c | 32` lowercases and `c & ~32`
uppercases. It is a trick with history, and today you write `c + 32`, which
reads.

**`char` is signed (on most systems).** A `char` holding a value above 127 is
negative, and that is why the libc functions take an `int` and not a `char`:
`isdigit(c)` with a negative `char` is **undefined** behaviour.

**`'\0'` is the number 0 and is the end of a string.** `'0'` (48) and `'\0'`
(0) are different things, and confusing them is C's most classic mistake.

**A character in single quotes is an `int` in C.** `sizeof('A')` is 4, not 1 —
unlike C++, where it is 1. It never matters in practice, and it explains odd
warnings.

**The first 32 codes are invisible.** They are control: `\0`, `\t` (9), `\n`
(10), `\r` (13), and the `ESC` (27) that starts the terminal's colour
sequences. 127 is `DEL`.

## examples

Testing a digit and converting, with no libc function at all:

    int	e_digito(char c)
    {
    	return (c >= '0' && c <= '9');
    }

    int	valor(char c)
    {
    	return (c - '0');
    }

Turning a string into a number — `atoi` by hand:

    int	ft_atoi(char *s)
    {
    	int	n;

    	n = 0;
    	while (*s >= '0' && *s <= '9')
    	{
    		n = n * 10 + (*s - '0');
    		s++;
    	}
    	return (n);
    }

Printing a number without `printf`, the most common exam exercise:

    void	ft_putnbr(int n)
    {
    	char	c;

    	if (n >= 10)
    		ft_putnbr(n / 10);
    	c = n % 10 + '0';
    	write(1, &c, 1);
    }

Upper and lower case, both ways:

    if (c >= 'a' && c <= 'z')
    	c = c - 'a' + 'A';       /* ou c - 32 */

Counting letters, digits and the rest:

    while (*s)
    {
    	if ((*s >= 'a' && *s <= 'z') || (*s >= 'A' && *s <= 'Z'))
    		letras++;
    	else if (*s >= '0' && *s <= '9')
    		digitos++;
    	else
    		outros++;
    	s++;
    }

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `if (c == 0)` for a zero digit | compares with `'\0'` | `if (c == '0')` |
| `n = c` for a digit's value | you get 55 instead of 7 | `n = c - '0'` |
| `write(1, c, 1)` | passes the value as an address: crash | `write(1, &c, 1)` |
| `isdigit(c)` with a negative `char` | undefined behaviour | cast to `unsigned char` |
| `c + 32` without checking it is a letter | ruins digits and punctuation | test the range first |
| `'0' + 10` expecting `'10'` | you get the `:` character | print digit by digit |
| `char` to hold `read`'s return | cannot tell `0` from an error | `int` |

## see also

- **strings in C and the null terminator** — the `'\0'` and what it means
- **writing to the screen with write** — the only output allowed in exams
- **types and variables in C** — why `char` is signed
- **number bases and conversion** — the same problem, in other bases
- **loops (while, for)** — what walks the string
