# Ponteiros para ponteiros

## Dois asteriscos, dois níveis

    char **tabela;

Lê-se: ponteiro para ponteiro para `char`. Na prática: **um array de strings**.

    char **argv
      │
      ├── argv[0] ──→ ['.']['/']['p']...['\0']
      ├── argv[1] ──→ ['o']['l']['a']['\0']
      └── argv[2] ──→ NULL

`argv[1]` é um `char *` — uma string. `argv[1][0]` é um `char` — a primeira
letra.

## Onde aparece

**`argv` do `main`.** A primeira vez que o encontras.

**O retorno do `ft_split`.** Devolve um array de strings, terminado em NULL.

**Alterar um ponteiro dentro de uma função.** Para mudar o valor de um `int`,
passa-se `int *`. Para mudar o valor de um `char *`, passa-se `char **`:

    void libertar(char **p)
    {
        free(*p);
        *p = NULL;          ← o ponteiro do chamador passa a NULL
    }

    libertar(&s);

É por isso que o `ft_lstadd_front` recebe `t_list **lst`: tem de poder mudar o
ponteiro da cabeça da lista.

## O terminador NULL

Um array de strings não sabe o seu tamanho, tal como uma string não sabe o seu
comprimento. A convenção é a mesma: **acaba num NULL**.

    i = 0;
    while (tabela[i])
    {
        usar(tabela[i]);
        i++;
    }

É por isso que o `ft_split` tem de pôr NULL no fim, e é por isso que o `argv`
tem `argv[argc] == NULL`.

## Alocar um array de strings

    char **criar(int n)
    {
        char    **out;
        int     i;

        out = malloc(sizeof(char *) * (n + 1));     ← +1 para o NULL
        if (!out)
            return (NULL);
        i = 0;
        while (i < n)
        {
            out[i] = malloc(10);
            if (!out[i])
                return (libertar_tudo(out, i));     ← limpar o que já foi feito
            i++;
        }
        out[n] = NULL;
        return (out);
    }

Três coisas que se erram sempre:

**O `+ 1` no array de ponteiros**, para caber o NULL.

**O `sizeof(char *)` e não `sizeof(char)`.** São 8 bytes contra 1, e usar o
errado reserva oito vezes menos espaço do que precisas.

**Limpar quando falha a meio.** Se a terceira alocação falhar, as duas primeiras
já estão feitas. Devolver NULL sem as libertar é uma fuga de memória — e é
exactamente o que os testes de `malloc` a falhar procuram.

## Libertar

    void libertar(char **tabela)
    {
        int i;

        i = 0;
        while (tabela[i])
        {
            free(tabela[i]);        ← primeiro cada string
            i++;
        }
        free(tabela);               ← depois o array
    }

**A ordem importa.** Se libertares o `tabela` primeiro, perdes os endereços das
strings e já não as podes libertar: fuga garantida.

## Três asteriscos

Existem, e quase sempre significam que a estrutura de dados está errada. Se
chegares a `char ***`, vale a pena parar e pensar numa `struct`.
