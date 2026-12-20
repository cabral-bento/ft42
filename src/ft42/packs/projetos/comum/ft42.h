/*  Infraestrutura dos testes de função do libft.
 *
 *  Cada função tem um ficheiro `teste_<nome>.c` com um `void testar(void)` que
 *  chama as macros daqui. O ft42 compila um deles de cada vez contra o
 *  `libft.a` do aluno e corre o resultado.
 *
 *  Um teste imprime uma linha por caso falhado e nada quando passa. O código de
 *  saída é o número de casos falhados, limitado a 120.
 *
 *  Porque é que cada função corre no seu processo: um `ft_strdup` que rebenta
 *  não pode levar consigo os testes das outras 42 funções. É o mesmo princípio
 *  da atribuição — um problema num sítio não deve esconder o estado dos outros.
 */

#ifndef FT42_H
# define FT42_H

# include <limits.h>
# include <stdio.h>
# include <stdlib.h>
# include <string.h>
# include <unistd.h>

extern int  ft42_falhas;
extern int  ft42_casos;

void        testar(void);

/*  Marca um caso falhado, dizendo o que se esperava e o que veio. */
# define FALHOU(descricao, esperado, obtido)                                  \
    do {                                                                      \
        ft42_falhas++;                                                        \
        printf("  %s\n    esperado: %s\n    obtido:   %s\n",                  \
               (descricao), (esperado), (obtido));                            \
    } while (0)

# define CONTA()  do { ft42_casos++; } while (0)

/*  Compara dois inteiros. */
# define IGUAL_INT(descricao, esperado, obtido)                               \
    do {                                                                      \
        long long _e = (long long)(esperado);                                 \
        long long _o = (long long)(obtido);                                   \
        CONTA();                                                              \
        if (_e != _o) {                                                       \
            char _be[64], _bo[64];                                            \
            snprintf(_be, sizeof _be, "%lld", _e);                            \
            snprintf(_bo, sizeof _bo, "%lld", _o);                            \
            FALHOU((descricao), _be, _bo);                                    \
        }                                                                     \
    } while (0)

/*  Compara o SINAL de dois inteiros, não o valor.
 *
 *  É o que o subject manda para o `ft_strncmp` e o `ft_memcmp`: a norma C diz
 *  apenas "menor, igual ou maior que zero", e o valor exacto varia entre
 *  implementações. Exigir o valor exacto reprova código correcto -- e é um erro
 *  que vários testers da comunidade cometem.
 */
# define MESMO_SINAL(descricao, esperado, obtido)                             \
    do {                                                                      \
        int _e = (esperado);                                                   \
        int _o = (obtido);                                                     \
        CONTA();                                                              \
        if ((_e > 0) != (_o > 0) || (_e < 0) != (_o < 0)) {                    \
            char _be[64], _bo[64];                                            \
            snprintf(_be, sizeof _be, "%s zero (%d)",                         \
                     _e > 0 ? "maior que" : (_e < 0 ? "menor que" : "igual a"),\
                     _e);                                                     \
            snprintf(_bo, sizeof _bo, "%s zero (%d)",                         \
                     _o > 0 ? "maior que" : (_o < 0 ? "menor que" : "igual a"),\
                     _o);                                                     \
            FALHOU((descricao), _be, _bo);                                    \
        }                                                                     \
    } while (0)

/*  Compara duas strings, tolerando NULL dos dois lados. */
# define IGUAL_STR(descricao, esperado, obtido)                               \
    do {                                                                      \
        const char *_e = (esperado);                                          \
        const char *_o = (obtido);                                            \
        CONTA();                                                              \
        if ((_e == NULL) != (_o == NULL)                                      \
            || (_e && _o && strcmp(_e, _o) != 0))                             \
            FALHOU((descricao), _e ? _e : "NULL", _o ? _o : "NULL");          \
    } while (0)

/*  Compara `n` bytes de memória, mostrando o primeiro que difere. */
# define IGUAL_MEM(descricao, esperado, obtido, n)                            \
    do {                                                                      \
        const unsigned char *_e = (const unsigned char *)(esperado);          \
        const unsigned char *_o = (const unsigned char *)(obtido);            \
        size_t _n = (n);                                                      \
        size_t _i = 0;                                                        \
        CONTA();                                                              \
        while (_i < _n && _e[_i] == _o[_i])                                   \
            _i++;                                                             \
        if (_i < _n) {                                                        \
            char _be[80], _bo[80];                                           \
            snprintf(_be, sizeof _be, "byte %zu = %u", _i, _e[_i]);           \
            snprintf(_bo, sizeof _bo, "byte %zu = %u", _i, _o[_i]);           \
            FALHOU((descricao), _be, _bo);                                    \
        }                                                                     \
    } while (0)

/*  Compara dois ponteiros: ambos NULL, ou o mesmo endereço. */
# define IGUAL_PTR(descricao, esperado, obtido)                               \
    do {                                                                      \
        const void *_e = (esperado);                                          \
        const void *_o = (obtido);                                            \
        CONTA();                                                              \
        if (_e != _o) {                                                       \
            char _be[48], _bo[48];                                            \
            snprintf(_be, sizeof _be, "%s", _e ? "um endereço" : "NULL");     \
            snprintf(_bo, sizeof _bo, "%s", _o ? "um endereço" : "NULL");     \
            FALHOU((descricao), _be, _bo);                                    \
        }                                                                     \
    } while (0)

/*  Verifica uma condição qualquer. */
# define VERDADE(descricao, condicao)                                         \
    do {                                                                      \
        CONTA();                                                              \
        if (!(condicao))                                                      \
            FALHOU((descricao), "verdadeiro", "falso");                       \
    } while (0)

/*  Compara um array de strings terminado em NULL, como o ft_split devolve. */
# define IGUAL_SPLIT(descricao, esperado, obtido)                             \
    do {                                                                      \
        char **_e = (char **)(esperado);                                      \
        char **_o = (char **)(obtido);                                        \
        size_t _i = 0;                                                        \
        CONTA();                                                              \
        if (_o == NULL)                                                       \
            FALHOU((descricao), "um array", "NULL");                          \
        else {                                                                \
            while (_e[_i] && _o[_i] && strcmp(_e[_i], _o[_i]) == 0)           \
                _i++;                                                         \
            if (_e[_i] || _o[_i]) {                                           \
                char _be[128], _bo[128];                                      \
                snprintf(_be, sizeof _be, "[%zu] = %s", _i,                   \
                         _e[_i] ? _e[_i] : "NULL (fim)");                     \
                snprintf(_bo, sizeof _bo, "[%zu] = %s", _i,                   \
                         _o[_i] ? _o[_i] : "NULL (fim)");                     \
                FALHOU((descricao), _be, _bo);                                \
            }                                                                 \
        }                                                                     \
    } while (0)

/*  Captura o que uma expressão escreve num descritor, para as `*_fd`. */
# define CAPTURAR(destino, tamanho, expressao)                                \
    do {                                                                      \
        int _tubo[2];                                                         \
        ssize_t _lidos;                                                       \
        memset((destino), 0, (tamanho));                                      \
        if (pipe(_tubo) == -1)                                                \
            break;                                                            \
        expressao;                                                            \
        close(_tubo[1]);                                                      \
        _lidos = read(_tubo[0], (destino), (tamanho) - 1);                    \
        if (_lidos < 0)                                                       \
            _lidos = 0;                                                       \
        ((char *)(destino))[_lidos] = '\0';                                   \
        close(_tubo[0]);                                                      \
    } while (0)

#endif

/*  Captura o que uma chamada escreve no stdout, guardando o valor devolvido.
 *
 *  O `fflush(stdout)` antes e depois não é decoração: o `printf` acumula num
 *  buffer e o `write` não, por isso sem o flush os blocos saem trocados e a
 *  comparação dá falso-negativo. Medimos isso a comparar um `ft_printf` com o
 *  `printf` real, e é a razão de esta macro existir.
 */
# define CAPTURA_STDOUT(destino, tamanho, retorno, chamada)                   \
    do {                                                                      \
        int     _guardado;                                                    \
        int     _t[2];                                                        \
        ssize_t _lidos;                                                       \
        memset((destino), 0, (tamanho));                                      \
        _guardado = dup(1);                                                   \
        if (pipe(_t) == -1)                                                   \
            break;                                                            \
        fflush(stdout);                                                       \
        dup2(_t[1], 1);                                                       \
        close(_t[1]);                                                         \
        (retorno) = (chamada);                                                \
        fflush(stdout);                                                       \
        dup2(_guardado, 1);                                                   \
        close(_guardado);                                                     \
        _lidos = read(_t[0], (destino), (tamanho) - 1);                       \
        if (_lidos < 0)                                                       \
            _lidos = 0;                                                       \
        ((char *)(destino))[_lidos] = '\0';                                   \
        close(_t[0]);                                                         \
    } while (0)
