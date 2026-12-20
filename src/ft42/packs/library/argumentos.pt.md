# argc e argv

## A assinatura

    int main(int argc, char **argv)

| nome | é |
|---|---|
| `argc` | quantos argumentos, **incluindo** o nome do programa |
| `argv` | o array dos argumentos, como strings |

## O que chega lá dentro

Para `./programa ola mundo`:

    argc = 3

    argv[0] = "./programa"
    argv[1] = "ola"
    argv[2] = "mundo"
    argv[3] = NULL

Duas coisas a reter:

**`argv[0]` é o nome do programa.** Os argumentos a sério começam em `argv[1]`,
e é por isso que `argc` é sempre pelo menos 1.

**`argv[argc]` é NULL.** O array acaba sempre num ponteiro nulo, o que permite
percorrê-lo sem saber o `argc`:

    i = 0;
    while (argv[i])
    {
        write(1, argv[i], strlen(argv[i]));
        i++;
    }

## Validar primeiro

    if (argc != 2)
    {
        write(2, "uso: ./programa <ficheiro>\n", 27);
        return (1);
    }

Um programa que assume que recebeu o que esperava falha de forma confusa. Verifica
o `argc` **antes** de tocar em `argv[1]`.

Repara em duas coisas: a mensagem vai para o descritor `2`, que é o stderr, e o
programa sai com `1`. É a convenção, e é o que permite a quem chama o programa
distinguir sucesso de falha.

## Tudo chega como texto

    ./programa 42

`argv[1]` é a string `"42"`, não o número 42. Para ter o número, converte-se:

    int n = atoi(argv[1]);

É por isso que o `ft_atoi` existe tão cedo no curso: sem ele, um programa não
pode receber números.

## A shell parte os argumentos

    ./programa ola mundo            dois argumentos
    ./programa "ola mundo"          um argumento

Quem decide onde um argumento acaba é a **shell**, não o teu programa. Ele recebe
a lista já separada.

É por isso que um ficheiro com espaços no nome precisa de aspas na linha de
comandos — senão o programa recebe dois argumentos e não encontra nenhum dos
dois.

## char **argv

Os dois asteriscos querem dizer "ponteiro para ponteiro para char": um array de
strings.

    char **argv
      │
      ├── argv[0] ──→ ['.']['/']['p']...['\0']
      ├── argv[1] ──→ ['o']['l']['a']['\0']
      └── argv[2] ──→ NULL

Escreve-se também `char *argv[]`. As duas formas são equivalentes numa
assinatura de função.

Esta é a mesma estrutura que o `ft_split` devolve, e perceber o `argv` é a melhor
preparação para o escrever.
