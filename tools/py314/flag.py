"""Compat: converte código de país (BR, JP, US) em bandeira emoji.

O plugin xtra/anilist.py chama ``flag.flag(country)``, mas o pacote `flag`
instalado no ambiente não expõe essa função. Este módulo fica em
tools/py314/ (já no PYTHONPATH do run-kanna.sh) e resolve a chamada sem
dependência externa.
"""


def flag(country: str) -> str:
    code = (country or "").strip().upper()
    if len(code) != 2 or not code.isalpha():
        return "🏳️"
    return "".join(chr(0x1F1E6 + ord(char) - ord("A")) for char in code)


flagize = flag
