"""Gera demo/dados.js a partir de app/dados.py. Rode `python -m demo.gerar` quando mudar o cardápio, os tempos ou o endereço."""
import json
from pathlib import Path

from app import dados, main

SITE = "https://torra-na-mesa.vercel.app"
ARQUIVO = Path(__file__).with_name("dados.js")
NOMES = ("ITENS", "RECEITAS", "COMO", "GUIA", "PREPARO", "MESAS", "MAX_POR_ITEM", "MAX_ABERTOS", "FOLGA_MIN", "EXEMPLO_MIN")


def texto() -> str:
    d = {n: getattr(dados, n) for n in NOMES}
    d["QR"] = [main._qr(f"{SITE}/m/mesa-{n}") for n in range(1, dados.MESAS + 1)]
    return "/* gerado por demo/gerar.py */\nglobalThis.DEMO = " + json.dumps(d, ensure_ascii=False) + ";\n"


if __name__ == "__main__":
    ARQUIVO.write_text(texto(), encoding="utf8", newline="\n")
