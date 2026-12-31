"""Cardápio, mesas e pedidos (SQLite)."""
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BANCO = Path(os.environ.get("TORRA_BANCO") or RAIZ / "dados" / "torra.db")
MESAS = 8
MAX_POR_ITEM = 9
MAX_ABERTOS = 5  # pedidos da mesma mesa esperando ao mesmo tempo

# chave, nome, preço em reais, descrição
CARDAPIO = [
    ("espresso", "Espresso", 7, "Curto e doce, 30 ml."),
    ("coado", "Coado da casa", 10, "Passado na hora no V60, 200 ml."),
    ("cappuccino", "Cappuccino", 14, "Espresso, leite vaporizado e cacau."),
    ("gelado", "Gelado com leite", 16, "Espresso duplo, leite e gelo."),
    ("tonica", "Espresso tônica", 17, "Água tônica, gelo, limão e espresso."),
    ("paoqueijo", "Pão de queijo", 12, "Quatro unidades, saem do forno a cada hora."),
    ("bolo", "Bolo de cenoura", 14, "Fatia alta com calda de chocolate."),
    ("cookie", "Cookie de chocolate", 11, "Dois, com chocolate 70%."),
]
ITENS = {k: {"k": k, "nome": n, "preco": p, "desc": d} for k, n, p, d in CARDAPIO}

# ingredientes (as duas telas) e modo de fazer (só a cozinha), por unidade; receitas de exemplo
RECEITAS = {
    "espresso": ("9 g de café em moagem fina e 30 ml de água.", "Extraia em 25 a 30 segundos e sirva na hora."),
    "coado": ("12 g de café em moagem média e 200 ml de água a 93 °C.", "Escalde o filtro, molhe o pó por 30 segundos e despeje em círculos até 3 min."),
    "cappuccino": ("1 espresso, 120 ml de leite e cacau em pó.", "Vaporize o leite a 60 °C, despeje sobre o espresso e finalize com cacau."),
    "gelado": ("2 espressos, 150 ml de leite frio e gelo.", "Encha o copo de gelo, ponha o leite e despeje o espresso devagar."),
    "tonica": ("1 espresso, 150 ml de água tônica, gelo e limão.", "Gelo e tônica primeiro. Despeje o espresso devagar e ponha o limão."),
    "paoqueijo": ("Polvilho, queijo meia cura, leite, ovos e óleo.", "Asse a 200 °C por 25 min, até dourar. Sirva quatro."),
    "bolo": ("Cenoura, farinha, ovos, óleo, açúcar e chocolate.", "Corte uma fatia alta e cubra com a calda morna."),
    "cookie": ("Farinha, manteiga, açúcar mascavo, ovo e chocolate 70%.", "Asse a 180 °C por 12 min, com o centro macio. Sirva dois."),
}

# minutos da primeira unidade, minutos a mais por unidade e onde é feito; tempos de exemplo
# no forno tudo assa junto; o que é feito à mão sai um item por vez
PREPARO = {
    "espresso": (2, 1, "mao"), "coado": (4, 1, "mao"), "cappuccino": (4, 2, "mao"), "gelado": (3, 1, "mao"),
    "tonica": (3, 1, "mao"), "paoqueijo": (25, 0, "forno"), "bolo": (2, 1, "mao"), "cookie": (12, 0, "forno"),
}
FOLGA_MIN = 2  # montar a bandeja e levar
EXEMPLO_MIN = 6  # de quanto em quanto tempo os pedidos de exemplo voltam ao começo

# como é feito, na linguagem do cliente
COMO = {
    "espresso": "Extraído em 25 a 30 segundos, na hora do pedido.",
    "coado": "Passado na hora no V60, com a água despejada em círculos.",
    "cappuccino": "Leite vaporizado a 60 °C sobre o espresso, com cacau por cima.",
    "gelado": "Espresso despejado devagar sobre o leite frio e o gelo.",
    "tonica": "Gelo e tônica primeiro, o espresso por cima e o limão no fim.",
    "paoqueijo": "Assado por 25 min, até dourar. Vêm quatro.",
    "bolo": "Fatia alta, coberta com a calda ainda morna.",
    "cookie": "Assado por 12 min, com o centro macio. Vêm dois.",
}

# aba do cardápio, o que a receita não leva (só o que dá para garantir por ela) e o que combina
GUIA = {
    "espresso": ("quente", ["leite", "gluten"], ["paoqueijo", "cookie"]),
    "coado": ("quente", ["leite", "gluten"], ["bolo", "paoqueijo"]),
    "cappuccino": ("quente", ["gluten"], ["cookie", "bolo"]),
    "gelado": ("gelado", ["gluten"], ["cookie", "paoqueijo"]),
    "tonica": ("gelado", ["leite", "gluten"], ["bolo", "paoqueijo"]),
    "paoqueijo": ("comer", ["gluten"], ["coado", "espresso"]),
    "bolo": ("comer", [], ["coado", "cappuccino"]),
    "cookie": ("comer", [], ["cappuccino", "gelado"]),
}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS mesas(n INTEGER PRIMARY KEY, token TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS pedidos(id INTEGER PRIMARY KEY, mesa INTEGER NOT NULL REFERENCES mesas(n), ref TEXT NOT NULL UNIQUE,
  criado REAL NOT NULL, pronto REAL, fechado REAL, urgente REAL NOT NULL DEFAULT 0, envio REAL);
CREATE TABLE IF NOT EXISTS itens(pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE, k TEXT NOT NULL,
  qtd INTEGER NOT NULL, preco INTEGER NOT NULL, feito INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(pedido_id, k));
CREATE TABLE IF NOT EXISTS config(chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
"""


class Recusado(Exception):
    pass


@contextmanager
def banco():
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(BANCO, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        with con:
            yield con
    finally:
        con.close()


def iniciar():
    with banco() as c:
        c.executescript(ESQUEMA)
        tem = {r["name"] for r in c.execute("PRAGMA table_info(pedidos)")}
        for nome, tipo in (("urgente", "REAL NOT NULL DEFAULT 0"), ("envio", "REAL")):  # banco de uma versão anterior
            if nome not in tem:
                c.execute(f"ALTER TABLE pedidos ADD COLUMN {nome} {tipo}")
        novo = not c.execute("SELECT 1 FROM mesas").fetchone()
        for n in range(1, MESAS + 1):
            c.execute("INSERT OR IGNORE INTO mesas VALUES(?,?)", (n, secrets.token_urlsafe(9)))
        c.execute("INSERT OR IGNORE INTO config VALUES('chave',?)", (secrets.token_urlsafe(18),))
    if novo:
        exemplo()


def chave() -> str:
    with banco() as c:
        return c.execute("SELECT valor FROM config WHERE chave='chave'").fetchone()["valor"]


def exemplo():
    """Recomeça a demonstração: uma mesa quase na hora de enviar, uma no meio e uma que acabou de pedir."""
    with banco() as c:
        c.execute("DELETE FROM pedidos")
        for mesa, minutos, itens in ((2, 5.5, {"espresso": 2, "bolo": 1}), (7, 3, {"cappuccino": 2, "cookie": 1, "paoqueijo": 1}),
                                     (1, 1, {"gelado": 1, "tonica": 1})):
            _gravar(c, mesa, itens, "exemplo-" + secrets.token_hex(8), time.time() - minutos * 60)
        c.execute("INSERT OR REPLACE INTO config VALUES('exemplo',?)", (str(time.time()),))


def _renovar_exemplo(c):
    """Traz os pedidos de exemplo de volta ao começo, para a demonstração não ficar toda atrasada. Não toca nos outros."""
    r = c.execute("SELECT valor FROM config WHERE chave='exemplo'").fetchone()
    passou = time.time() - float(r["valor"]) if r else 0
    if passou > EXEMPLO_MIN * 60:
        c.execute("""UPDATE pedidos SET criado=criado+:s, envio=envio+:s, urgente=CASE WHEN urgente>0 THEN urgente+:s ELSE 0 END
                     WHERE ref LIKE 'exemplo-%' AND pronto IS NULL""", {"s": passou})
        c.execute("UPDATE config SET valor=? WHERE chave='exemplo'", (str(time.time()),))


def tempo(k: str, qtd: int) -> int:
    """Segundos para preparar esta quantidade do item."""
    primeira, outras, _ = PREPARO[k]
    return (primeira + outras * (qtd - 1)) * 60


def _soma(itens) -> tuple[int, int]:
    """Segundos de trabalho à mão (somados) e de forno (o mais demorado) de uma lista de (item, quantidade)."""
    mao = sum(tempo(k, q) for k, q in itens if PREPARO[k][2] == "mao")
    return mao, max((tempo(k, q) for k, q in itens if PREPARO[k][2] == "forno"), default=0)


def _planejar(p, itens: list[dict]) -> float:
    """Hora de enviar a mesa. Dá a cada item a hora de começar, para tudo ficar pronto junto, e ordena por ela."""
    sozinho = max(_soma([(i["k"], i["qtd"]) for i in itens])) + FOLGA_MIN * 60
    envio = p["envio"] or p["criado"] + sozinho
    if p["urgente"]:
        envio = min(envio, p["urgente"] + sozinho)
    pronto = livre = envio - FOLGA_MIN * 60
    # de trás para a frente: a bebida quente é a última, para chegar quente; a comida é a primeira
    for i in sorted(itens, key=lambda i: ("quente", "gelado", "comer").index(GUIA[i["k"]][0])):
        i["tempo"] = tempo(i["k"], i["qtd"])
        if PREPARO[i["k"]][2] == "forno":
            i["comecar"] = pronto - i["tempo"]
        else:
            livre -= i["tempo"]
            i["comecar"] = livre
    itens.sort(key=lambda i: i["comecar"])
    return envio


def _gravar(c, mesa, itens, ref, criado) -> int:
    na_frente, _ = _soma([(r["k"], r["qtd"]) for r in c.execute(
        "SELECT k, qtd FROM itens JOIN pedidos ON pedidos.id=pedido_id WHERE pronto IS NULL AND NOT feito")])
    mao, forno = _soma(itens.items())
    pid = c.execute("INSERT INTO pedidos(mesa,ref,criado,envio) VALUES(?,?,?,?)",
                    (mesa, ref, criado, criado + max(na_frente + mao, forno) + FOLGA_MIN * 60)).lastrowid
    c.executemany("INSERT INTO itens(pedido_id,k,qtd,preco) VALUES(?,?,?,?)",
                  [(pid, k, q, ITENS[k]["preco"]) for k, q in itens.items()])
    return pid


def mesa_do_token(token: str) -> int | None:
    with banco() as c:
        r = c.execute("SELECT n FROM mesas WHERE token=?", (token,)).fetchone()
        return r["n"] if r else None


def pedir(mesa: int, itens: dict[str, int], ref: str) -> int:
    if not itens or any(k not in ITENS or not 1 <= q <= MAX_POR_ITEM for k, q in itens.items()):
        raise Recusado("Confira os itens do pedido.")
    with banco() as c:
        c.execute("BEGIN IMMEDIATE")
        ja = c.execute("SELECT id, mesa FROM pedidos WHERE ref=?", (ref,)).fetchone()
        if ja:  # o celular repetiu o envio porque a resposta não chegou
            if ja["mesa"] != mesa:
                raise Recusado("Confira os itens do pedido.")
            return ja["id"]
        if c.execute("SELECT count(*) n FROM pedidos WHERE mesa=? AND pronto IS NULL", (mesa,)).fetchone()["n"] >= MAX_ABERTOS:
            raise Recusado("Sua mesa já tem vários pedidos na cozinha. Espere um ficar pronto.")
        return _gravar(c, mesa, itens, ref, time.time())


def _com_itens(c, pedidos) -> list[dict]:
    saida = []
    for p in pedidos:
        its = [dict(i) for i in c.execute("SELECT k,qtd,preco,feito FROM itens WHERE pedido_id=? ORDER BY rowid", (p["id"],))]
        saida.append({"id": p["id"], "mesa": p["mesa"], "criado": p["criado"], "pronto": p["pronto"], "itens": its})
    return saida


FILA = "SELECT * FROM pedidos WHERE pronto IS NULL ORDER BY urgente>0 DESC, criado, id"


def na_cozinha() -> list[dict]:
    """Urgentes primeiro; depois, por ordem de chegada."""
    with banco() as c:
        _renovar_exemplo(c)
        linhas = c.execute(FILA).fetchall()
        ps = _com_itens(c, linhas)
    for p, linha in zip(ps, linhas):
        p["urgente"] = bool(linha["urgente"])
        p["envio"] = _planejar(linha, p["itens"])
    return ps


def da_mesa(mesa: int) -> list[dict]:
    with banco() as c:
        linhas = c.execute("SELECT * FROM pedidos WHERE mesa=? AND fechado IS NULL ORDER BY criado, id", (mesa,)).fetchall()
        ps = _com_itens(c, linhas)
        fila = [r["id"] for r in c.execute(FILA)]
        for p, linha in zip(ps, linhas):
            p["na_frente"] = 0 if p["pronto"] else fila.index(p["id"])
            p["envio"] = None if p["pronto"] else _planejar(linha, [dict(i) for i in p["itens"]])  # cópia: o plano de cada item é da cozinha
        return ps


def mais_pedidos(quantos: int = 3) -> list[str]:
    """Os itens que mais saíram; empate ou falta de pedidos segue a ordem do cardápio."""
    with banco() as c:
        n = {r["k"]: r["n"] for r in c.execute("SELECT k, sum(qtd) n FROM itens GROUP BY k")}
    return sorted(ITENS, key=lambda k: -n.get(k, 0))[:quantos]


def marcar_item(pid: int, k: str, feito: bool) -> bool:
    with banco() as c:
        return bool(c.execute("""UPDATE itens SET feito=? WHERE pedido_id=? AND k=?
                                 AND pedido_id IN (SELECT id FROM pedidos WHERE pronto IS NULL)""", (int(feito), pid, k)).rowcount)


def marcar_urgente(pid: int, sim: bool) -> bool:
    with banco() as c:
        return bool(c.execute("UPDATE pedidos SET urgente=? WHERE id=? AND pronto IS NULL", (time.time() if sim else 0, pid)).rowcount)


def marcar_pronto(pid: int, sim: bool) -> bool:
    with banco() as c:
        return bool(c.execute("UPDATE pedidos SET pronto=? WHERE id=? AND fechado IS NULL",
                              (time.time() if sim else None, pid)).rowcount)


def mesas() -> list[dict]:
    with banco() as c:
        return [dict(r) for r in c.execute("""SELECT m.n, m.token,
          (SELECT coalesce(sum(i.qtd*i.preco),0) FROM itens i JOIN pedidos p ON p.id=i.pedido_id WHERE p.mesa=m.n AND p.fechado IS NULL) total,
          (SELECT count(*) FROM pedidos p WHERE p.mesa=m.n AND p.pronto IS NULL) abertos FROM mesas m ORDER BY m.n""")]


def fechar_conta(mesa: int) -> bool:
    """Falso se ainda há pedido na cozinha."""
    with banco() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM pedidos WHERE mesa=? AND pronto IS NULL", (mesa,)).fetchone():
            return False
        c.execute("UPDATE pedidos SET fechado=? WHERE mesa=? AND fechado IS NULL", (time.time(), mesa))
        return True
