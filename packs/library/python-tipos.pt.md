# Python: tipos, números e verdade

## o que é

Em Python tudo é um objecto e cada objecto tem um tipo. Tu não declaras o tipo
— ele vem do valor — mas ele existe, e é ele que decide o que cada operação faz.

## como se escreve

    42          int      inteiro, sem limite de tamanho
    3.14        float    vírgula flutuante de 64 bits
    "ola"       str      texto, imutável
    True False  bool     é um int por baixo: True == 1
    None        NoneType "não há valor"

    int("42")     42        texto -> inteiro
    float("3.5")  3.5       texto -> real
    str(42)       "42"      qualquer coisa -> texto
    int(3.9)      3         corta, não arredonda

## como funciona

**O tipo vem do valor, não da declaração.** `x = 42` faz de `x` um `int`;
`x = "42"` faz dele um `str`. A mesma variável pode mudar de tipo, e isso não é
um erro — é a linguagem.

**O que não se mistura dá erro, e isso é bom.** `"2" + 2` levanta `TypeError`
em vez de inventar um resultado. Em C não há aviso nenhum quando se somam
coisas incompatíveis; aqui o programa pára e diz-te onde.

**Há duas divisões.** O `/` dá sempre um `float`, mesmo quando divide exacto:
`4 / 2` é `2.0`. O `//` dá a divisão inteira, arredondada **para baixo**:
`7 // 2` é `3` e `-7 // 2` é `-4`, não `-3`. Em C, `-7 / 2` é `-3`: a linguagem
corta para zero e o Python arredonda para baixo. É a diferença que mais apanha
quem vem do C.

**O `%` segue a mesma regra** e por isso o resto em Python tem o sinal do
divisor: `-7 % 2` é `1`. Em C é `-1`.

**Os inteiros não transbordam.** `2 ** 1000` é um número exacto com 302 dígitos.
Não há `long long`, não há limite, não há comportamento indefinido — só
memória.

**Os reais são binários e por isso mentem um pouco.** `0.1 + 0.2` dá
`0.30000000000000004`, exactamente como em C: `0.1` não existe em binário, da
mesma forma que `1/3` não existe em decimal. Compara-se com uma margem, nunca
com `==`.

**A verdade não é só `True`.** Num `if`, estes valores são falsos: `False`,
`None`, `0`, `0.0`, `""`, `[]`, `{}`, `()`. Tudo o resto é verdadeiro. É por
isso que `if lista:` significa «se a lista não está vazia».

**`==` compara valores, `is` compara identidade.** `is` responde «é o mesmo
objecto?». Usa-se com `None` (`if x is None`) e praticamente com mais nada.

## exemplos

    >>> 7 / 2
    3.5
    >>> 7 // 2
    3
    >>> 7 % 2
    1
    >>> -7 // 2
    -4
    >>> 2 ** 10
    1024
    >>> divmod(7, 2)
    (3, 1)

Formatar um real com duas casas, que é o que quase sempre se quer imprimir:

    >>> preco = 2 / 3
    >>> f"{preco:.2f}"
    '0.67'

Converter com segurança o que vem de fora:

    texto = input()
    if texto.strip().lstrip("-").isdigit():
        numero = int(texto)
    else:
        print("não é um inteiro")

Os caracteres são números, como em C:

    >>> ord("A")
    65
    >>> chr(97)
    'a'

E as bases:

    >>> bin(10), hex(255), oct(8)
    ('0b1010', '0xff', '0o10')
    >>> int("ff", 16)
    255

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `"2" + 2` | `TypeError` | `int("2") + 2` |
| `media = soma / 2` e esperar um inteiro | dá `2.0`, com o `.0` à vista | `soma // 2`, ou formatar |
| `int("3.5")` | `ValueError` | `int(float("3.5"))` |
| `if 0.1 + 0.2 == 0.3:` | nunca entra | `abs(a - b) < 1e-9` |
| `if x == None:` | funciona, mas é lento e frágil | `if x is None:` |
| `-7 % 2` esperando `-1` | dá `1` | é a regra do Python, não um erro |
| `5 / 0` | `ZeroDivisionError` | testar o divisor antes |

## ver também

- **Python: sintaxe e estruturas de dados** — onde isto encaixa
- **Python: texto e formatação** — f-strings e os métodos de `str`
- **tipos em C** — a mesma ideia, com a declaração à vista
- **inteiros e transbordo** — porque em C isto dói e aqui não
