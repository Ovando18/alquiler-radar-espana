"""Gera um código de acesso aleatório e imprime a linha para colar nos secrets do Streamlit.

Uso:  python tools/gerar_codigo.py "Nome da pessoa" 2027-03-31
O código NÃO é salvo em lugar nenhum: copie a linha impressa para Settings -> Secrets.
"""

import secrets
import sys
from datetime import date

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sem 0/O e 1/I para evitar confusão


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit('Uso: python tools/gerar_codigo.py "Nome da pessoa" AAAA-MM-DD')
    name, expires = sys.argv[1], sys.argv[2]
    date.fromisoformat(expires)  # valida a data
    code = "-".join("".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3))
    safe_name = name.replace('"', "'")
    print(f'{code} = {{ validade = "{expires}", nome = "{safe_name}" }}')


if __name__ == "__main__":
    main()
