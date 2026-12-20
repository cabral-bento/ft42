# make pour de vrai : ordre, parallélisme et règles spéciales

## ce que c'est

Les parties de make qui résolvent les problèmes qui apparaissent quand un projet
grandit : dossiers d'objets, compilation en parallèle, cibles à moitié écrites,
et règles que make invente tout seul.

## comment on l'écrit

    $(OBJS): | obj               pré-requisito só de ORDEM
    obj:
    →   mkdir -p obj

    $(OBJS): obj/%.o: src/%.c    regra de padrão ESTÁTICA
    →   $(CC) -c $< -o $@

    .DELETE_ON_ERROR:            apaga o alvo se a receita falhar
    .ONESHELL:                   a receita toda numa shell só
    .NOTPARALLEL:                desliga o -j neste Makefile
    .SECONDARY: $(INTERMEDIOS)   não apagar os ficheiros intermédios
    .SUFFIXES:                   (vazio) desliga as regras de sufixo antigas

    MAKEFLAGS += --no-builtin-rules --no-print-directory
    make -j4                     quatro receitas ao mesmo tempo
    make -n                       mostra o que faria, sem fazer
    make -B                       refaz tudo, ignorando as datas
    make -q alvo                  responde pelo código: está actualizado?

    $*      o que o % casou        $(@D)   a pasta do alvo
    $?      as dependências mais recentes que o alvo
    $(@F)   o nome do alvo sem a pasta

## comment ça marche

**make compare des dates, et la date d'un dossier change chaque fois qu'un
fichier y est créé.** C'est pourquoi `$(OBJS): obj` est faux : chaque nouvel
objet change la date du dossier, et un dossier plus récent qu'un objet fait
recompiler cet objet. Le `|` règle ça : `$(OBJS): | obj` dit « le dossier doit
exister, mais ne regarde pas sa date ».

**Une règle de motif (`%.o: %.c`) s'applique à toute cible qui correspond ; une
règle statique (`$(OBJS): obj/%.o: src/%.c`) ne s'applique qu'à la liste.** La
statique est plus sûre dans un projet à plusieurs dossiers : elle empêche make
d'essayer de construire `n/importe.o` avec la mauvaise règle.

**`.DELETE_ON_ERROR` est la règle spéciale qui mériterait le plus d'être
utilisée et qui l'est le moins.** Sans elle, une recette qui échoue à mi-chemin
laisse la cible écrite et incomplète — et le `make` suivant voit un fichier plus
récent que ses dépendances, décide que tout est à jour, et utilise un binaire
corrompu.

**Chaque ligne d'une recette est un nouveau shell.** Le `.ONESHELL` change ça
pour tout le Makefile, et avec lui les `cd` et les variables de shell survivent
d'une ligne à l'autre. Le prix : la vérification d'erreur par ligne disparaît —
une erreur au milieu n'arrête pas la recette, sauf avec un `set -e` en tête.

**Le `-j` ne marche que si **toutes** les dépendances sont déclarées.** En
série, une dépendance oubliée marche par accident — l'ordre du fichier sauve la
mise. Avec `-j4`, deux recettes tournent en même temps et celle qui avait besoin
de l'autre échoue. Un Makefile qui ne marche que sans `-j` est un Makefile avec
un bug.

**make a des règles implicites et elles gênent.** Dans un projet avec `main.c`
et sans Makefile, `make main` compile. C'est pratique et, dans un vrai projet,
une source de surprises : une cible au nom proche d'une règle implicite se
construit de façon inattendue. `MAKEFLAGS += --no-builtin-rules` les éteint.

**Les variables automatiques que personne n'utilise et qui valent la peine :**
`$*` est ce que le `%` a attrapé (le *stem*), `$(@D)` est le dossier de la cible
— `mkdir -p $(@D)` crée le dossier de l'objet à n'importe quelle profondeur — et
`$?` ne contient que les dépendances plus récentes que la cible, ce qui est ce
qu'une cible d'archive veut.

**Le `make -n` est l'outil de débogage.** Il montre les commandes qu'il
lancerait, sans les lancer. Avec `$(MAKE)` dans les recettes récursives, le `-n`
se propage ; avec un `make` écrit à la main, le sous-make tourne pour de vrai et
gâche l'essai.

## exemples

Le dossier d'objets, bien fait :

    OBJDIR = obj
    OBJS = $(addprefix $(OBJDIR)/,$(SRCS:.c=.o))

    $(OBJS): | $(OBJDIR)

    $(OBJDIR):
    →   mkdir -p $(OBJDIR)

Ou, sans règle pour le dossier, avec la variable automatique :

    obj/%.o: src/%.c
    →   mkdir -p $(@D)
    →   $(CC) $(CFLAGS) -c $< -o $@

Une règle statique, qui ne sert que la liste qu'on connaît :

    $(OBJS): obj/%.o: src/%.c
    →   $(CC) $(CFLAGS) -c $< -o $@

Se protéger d'une cible corrompue :

    .DELETE_ON_ERROR:

Une ligne, en haut, et plus jamais de binaire à moitié écrit.

Lier en excluant les en-têtes des dépendances :

    $(NAME): $(OBJS) $(HEADERS)
    →   $(CC) $(CFLAGS) $(filter %.o,$^) -o $@

Sans le `filter`, le `$^` passerait les `.h` au linker.

Compiler en parallèle, et s'assurer que c'est sûr :

    make -j4
    make -j4 2>&1 | tee registo    # se falhar com -j e não sem, há deps a faltar

Voir ce que make ferait :

    make -n
    make -n re        # mostra o fclean e o all, sem apagar nada

Générer des règles avec `eval`, pour trois bibliothèques identiques :

    define REGRA
    $(1)/$(1).a:
    →   $(MAKE) -C $(1)
    endef

    $(foreach l,$(LIBS),$(eval $(call REGRA,$(l))))

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `$(OBJS): obj` | recompile tout à chaque nouvel objet | `$(OBJS): \| obj` |
| pas de `.DELETE_ON_ERROR` | une cible corrompue paraît à jour | ajouter la ligne |
| `cd x` sur une ligne et le reste sur une autre | chaque ligne est un nouveau shell | joindre avec `&&`, ou `.ONESHELL` |
| `make -j` sur un Makefile aux deps manquantes | échoue au hasard | déclarer les dépendances |
| `$^` dans une liaison avec en-têtes | passe les `.h` au linker | `$(filter %.o,$^)` |
| `make` au lieu de `$(MAKE)` | le `-n` et le `-j` ne se propagent pas | `$(MAKE)` |
| des cibles sans `.PHONY` à côté d'un fichier homonyme | make croit que c'est fait | `.PHONY: all clean fclean re` |
| faire confiance aux règles implicites | construit de façon inattendue | `--no-builtin-rules` |

## voir aussi

- **les fonctions de texte de make** — comment on construit les listes
- **conditionnelles et inclusion** — le `-MMD -MP` et la configuration
- **les règles de motif** — le `%` et les variables automatiques
- **le Makefile complet** — tout ça ensemble, dans un projet
- **les scripts robustes** — la même idée d'échouer tôt, dans le shell
