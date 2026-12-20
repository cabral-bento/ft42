# Python: ambientes virtuais e pacotes

## O problema que isto resolve

Dois projetos teus precisam de versões diferentes da mesma biblioteca. Instalada
no sistema, só uma pode ganhar.

Um **ambiente virtual** é uma pasta com um Python e os seus pacotes, isolada do
sistema e dos outros projetos.

## Criar e usar

    python3 -m venv .venv
    source .venv/bin/activate
    pip install pytest
    deactivate

Depois do `activate`, a tua prompt muda e o `python3` e o `pip` passam a ser os da
pasta. O `deactivate` desfaz.

**Põe o `.venv/` no `.gitignore`.** São milhares de ficheiros que se reconstroem
em segundos a partir da lista de dependências. Entregá-los é como entregar os
`.o`.

## requirements.txt

    pip freeze > requirements.txt
    pip install -r requirements.txt

O primeiro guarda o que tens instalado, com versões exactas. O segundo reconstrói
o ambiente noutra máquina.

É o equivalente do Makefile para dependências: a receita, não o resultado.

## O import e onde o Python procura

    import sys           módulo da biblioteca padrão
    import meumodulo     um ficheiro meumodulo.py
    from pasta import x  uma pasta com __init__.py

O Python procura por esta ordem: a pasta do ficheiro que corre, depois as do
`PYTHONPATH`, depois as do ambiente.

Isto tem uma consequência que morde: **um ficheiro teu chamado `json.py` esconde o
módulo `json` da biblioteca padrão**. O erro que vem daí
(`AttributeError` numa função que existe claramente) não aponta para a causa.

Não dês aos teus ficheiros nomes de módulos conhecidos: `random.py`, `test.py`,
`string.py`, `os.py`.

## A biblioteca padrão já tem muito

| módulo | para |
|---|---|
| `sys` | `argv`, `stdin`, `exit` |
| `os` | ficheiros, pastas, variáveis de ambiente |
| `pathlib` | caminhos, com uma interface melhor que o `os.path` |
| `json` | ler e escrever JSON |
| `re` | expressões regulares |
| `subprocess` | correr outros programas |
| `collections` | `Counter`, `defaultdict`, `deque` |

Antes de instalar um pacote, vale a pena ver se a biblioteca padrão já resolve.
Muitas vezes resolve.

## O `if __name__ == "__main__":`

    def soma(a, b):
        return a + b


    if __name__ == "__main__":
        print(soma(1, 2))

Quando corres o ficheiro, o `__name__` vale `"__main__"` e o bloco executa.
Quando outro ficheiro faz `import`, vale o nome do módulo e o bloco **não**
executa.

É isto que permite um ficheiro ser programa **e** biblioteca. Sem isto, importar
a tua função para a testar corria o programa inteiro.

## Três hábitos

**Um ambiente por projeto.** Nunca `pip install` no Python do sistema: numa
máquina da escola, pode nem ter permissão, e no teu portátil parte coisas.

**O `python3 -m pytest` em vez do `pytest`.** A forma com `-m` usa o Python que
está activo; a outra usa o primeiro `pytest` do `PATH`, que pode ser de outro
ambiente.

**O `.venv` com ponto.** É convenção, e fica escondido no `ls`.
