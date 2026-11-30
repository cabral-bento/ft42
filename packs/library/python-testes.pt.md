# Python: testes automáticos

## Um teste é uma frase que se pode executar

    def test_dobro():
        assert dobro(2) == 4

É isto. Uma função cujo nome começa por `test_`, e um `assert`.

    python3 -m pytest

O `pytest` descobre os ficheiros `test_*.py`, corre as funções `test_*`, e diz o
que passou e o que falhou.

## O que o pytest mostra quando falha

    def test_dobro():
>       assert dobro(2) == 4
E       assert 5 == 4
E        +  where 5 = dobro(2)

Isto é a razão de se usar o `assert` simples em vez de um `assertEqual`: o
`pytest` reescreve a expressão e mostra **os valores**, não só que falhou.

Em C, para teres isto, escreves tu as macros. Aqui vem de graça.

## A estrutura

    projeto/
    ├── calculadora.py
    └── test_calculadora.py

E no teste:

    from calculadora import somar


    def test_soma_positivos():
        assert somar(2, 3) == 5


    def test_soma_negativos():
        assert somar(-1, -1) == -2

O `import` é o que obriga o teu módulo a ter o
`if __name__ == "__main__":` — sem ele, importar a função corria o programa.

## Testar o caso difícil primeiro

    def test_lista_vazia():
        assert mediana([]) is None


    def test_um_elemento():
        assert mediana([7]) == 7

Os casos interessantes são as pontas: vazio, um só, negativos, o maior possível.
O caso do meio quase sempre funciona por acidente.

É a mesma disciplina do `INT_MIN` no `ft_atoi`: o teste que apanha o bug é o do
limite, não o do meio.

## Testar que levanta uma excepção

    import pytest


    def test_divisao_por_zero():
        with pytest.raises(ZeroDivisionError):
            dividir(1, 0)

O teste passa se a excepção acontecer, e falha se **não** acontecer. É como se
verifica que o código recusa o que deve recusar.

## Casos em tabela

    @pytest.mark.parametrize("entrada,esperado", [
        (0, 0),
        (1, 2),
        (-5, -10),
    ])
    def test_dobro(entrada, esperado):
        assert dobro(entrada) == esperado

Três testes a partir de uma função. Cada linha aparece em separado no relatório,
por isso sabes **qual** falhou — e não é a mesma coisa que um ciclo dentro de um
teste, que para no primeiro erro.

## Preparar e limpar

    @pytest.fixture
    def ficheiro(tmp_path):
        caminho = tmp_path / "dados.txt"
        caminho.write_text("ola\n")
        return caminho


    def test_le(ficheiro):
        assert ler(ficheiro) == "ola\n"

Uma *fixture* é a preparação de que um teste precisa. O `tmp_path` é uma que o
`pytest` traz: uma pasta temporária, nova para cada teste e apagada depois.

Nunca escrevas na pasta do projeto num teste. Um teste que deixa lixo falha na
segunda vez que corre, e o diagnóstico é confuso.

## Os comandos que vais usar

| comando | faz |
|---|---|
| `python3 -m pytest` | corre tudo |
| `-v` | um nome por linha |
| `-x` | pára no primeiro erro |
| `-k nome` | só os testes cujo nome corresponde |
| `--lf` | só os que falharam na última vez |

O `--lf` com o `-x` é o ciclo de trabalho: corrige um, corre outra vez, segue para
o seguinte.
