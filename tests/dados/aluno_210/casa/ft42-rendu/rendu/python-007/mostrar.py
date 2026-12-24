import sys

try:
    with open(sys.argv[1]) as f:
        print(f.read(), end="")
except OSError:
    print("erro: nao existe", file=sys.stderr)
    sys.exit(1)

