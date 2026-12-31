"""Testes unitários: cada função sozinha, sem passar pelas rotas (essas estão em test_pedidos.py)."""
import pytest

from app import dados, main

AGORA = 1_800_000_000.0


@pytest.fixture
def relogio(monkeypatch):
    """Relógio parado, que só anda quando o teste manda."""
    r = {"t": AGORA}
    monkeypatch.setattr(dados.time, "time", lambda: r["t"])
    return r


@pytest.fixture
def vazio(relogio):
    """Banco novo, com as mesas e sem nenhum pedido."""
    if dados.BANCO.exists():
        dados.BANCO.unlink()
    dados.iniciar()
    with dados.banco() as c:
        c.execute("DELETE FROM pedidos")
    return relogio


def linha(envio=None, urgente=0):
    return {"criado": AGORA, "envio": envio, "urgente": urgente}


def itens(**qtds):
    return [{"k": k, "qtd": q} for k, q in qtds.items()]


def planejar(p, its):
    """Envio e começo de cada item, em minutos depois do pedido."""
    envio = dados._planejar(p, its)
    return (envio - AGORA) / 60, {i["k"]: (i["comecar"] - AGORA) / 60 for i in its}


# --- cardápio ---

@pytest.mark.parametrize("k", dados.ITENS)
def test_item_do_cardapio_esta_completo(k):
    assert dados.ITENS[k]["preco"] > 0
    assert all(dados.RECEITAS[k]) and dados.COMO[k]
    categoria, sem, combina = dados.GUIA[k]
    assert categoria in ("quente", "gelado", "comer") and set(sem) <= {"leite", "gluten"}
    assert combina and k not in combina and set(combina) <= set(dados.ITENS)
    primeira, outras, lugar = dados.PREPARO[k]
    assert primeira > 0 and outras >= 0 and lugar in ("mao", "forno")
    assert (main.STATIC / "img" / f"menu-{k}.webp").is_file()


# --- tempo de preparo ---

@pytest.mark.parametrize("k, qtd, minutos", [("espresso", 1, 2), ("espresso", 3, 4), ("cappuccino", 2, 6), ("cookie", 1, 12), ("cookie", 9, 12)])
def test_tempo(k, qtd, minutos):
    assert dados.tempo(k, qtd) == minutos * 60


@pytest.mark.parametrize("lista, mao, forno", [
    ([], 0, 0),
    ([("espresso", 1), ("bolo", 1)], 4, 0),  # à mão: um depois do outro
    ([("cookie", 1), ("paoqueijo", 1)], 0, 25),  # forno: junto, vale o mais demorado
    ([("coado", 1), ("cookie", 1)], 4, 12),
])
def test_soma(lista, mao, forno):
    assert dados._soma(lista) == (mao * 60, forno * 60)


# --- hora de enviar e de começar ---

def test_plano_de_um_item():
    assert planejar(linha(), itens(espresso=1)) == (4, {"espresso": 0})


def test_plano_deixa_a_bebida_quente_por_ultimo():
    its = itens(espresso=1, bolo=1, gelado=1)
    assert planejar(linha(), its) == (9, {"bolo": 0, "gelado": 2, "espresso": 5})
    assert [i["k"] for i in its] == ["bolo", "gelado", "espresso"]


def test_plano_termina_tudo_junto():
    its = itens(paoqueijo=1, cookie=1, coado=1)
    envio, comecar = planejar(linha(), its)
    assert envio == 27
    assert {k: comecar[k] + dados.tempo(k, 1) / 60 for k in comecar} == {"paoqueijo": 25, "cookie": 25, "coado": 25}


def test_plano_respeita_o_envio_guardado():
    assert planejar(linha(envio=AGORA + 20 * 60), itens(espresso=1)) == (20, {"espresso": 16})


def test_urgente_adianta_mas_nunca_atrasa():
    um_minuto_depois = AGORA + 60
    assert planejar(linha(AGORA + 20 * 60, um_minuto_depois), itens(espresso=1))[0] == 5
    assert planejar(linha(AGORA + 3 * 60, um_minuto_depois), itens(espresso=1))[0] == 3


# --- pedidos ---

def test_pedir_guarda_preco_e_hora(vazio):
    dados.pedir(3, {"bolo": 2}, "ref-1")
    p, = dados.na_cozinha()
    assert (p["mesa"], p["criado"], p["envio"]) == (3, AGORA, AGORA + 5 * 60)
    assert (p["itens"][0]["qtd"], p["itens"][0]["preco"]) == (2, 14)


@pytest.mark.parametrize("pedido", [{}, {"pizza": 1}, {"bolo": 0}, {"bolo": dados.MAX_POR_ITEM + 1}, {"bolo": 1, "pizza": 1}])
def test_pedir_recusa(vazio, pedido):
    with pytest.raises(dados.Recusado):
        dados.pedir(1, pedido, "ref-1")
    assert dados.na_cozinha() == []


def test_pedir_repetido_devolve_o_mesmo(vazio):
    a = dados.pedir(1, {"bolo": 1}, "ref-1")
    assert dados.pedir(1, {"bolo": 1}, "ref-1") == a and len(dados.na_cozinha()) == 1
    with pytest.raises(dados.Recusado):
        dados.pedir(2, {"bolo": 1}, "ref-1")


def test_limite_vale_por_mesa(vazio):
    for i in range(dados.MAX_ABERTOS):
        dados.pedir(1, {"bolo": 1}, f"ref-{i}")
    with pytest.raises(dados.Recusado):
        dados.pedir(1, {"bolo": 1}, "ref-a-mais")
    dados.pedir(2, {"bolo": 1}, "ref-outra-mesa")


def test_fila_por_chegada_e_urgencia(vazio):
    a = dados.pedir(1, {"bolo": 1}, "ref-1")
    vazio["t"] += 60
    b = dados.pedir(2, {"bolo": 1}, "ref-2")
    assert [p["id"] for p in dados.na_cozinha()] == [a, b]
    assert dados.marcar_urgente(b, True)
    assert [p["id"] for p in dados.na_cozinha()] == [b, a]
    assert dados.da_mesa(1)[0]["na_frente"] == 1
    assert not dados.marcar_urgente(999, True)


def test_marcar_item(vazio):
    pid = dados.pedir(1, {"bolo": 1, "coado": 1}, "ref-1")
    feitos = lambda: {i["k"]: bool(i["feito"]) for i in dados.na_cozinha()[0]["itens"]}
    assert dados.marcar_item(pid, "bolo", True) and feitos() == {"bolo": True, "coado": False}
    assert dados.marcar_item(pid, "bolo", False) and feitos() == {"bolo": False, "coado": False}
    assert not dados.marcar_item(pid, "cookie", True)


def test_pronto_sai_da_fila_e_pode_voltar(vazio):
    pid = dados.pedir(1, {"bolo": 1}, "ref-1")
    assert dados.marcar_pronto(pid, True) and dados.na_cozinha() == []
    assert dados.da_mesa(1)[0]["pronto"] == AGORA
    assert dados.marcar_pronto(pid, False) and len(dados.na_cozinha()) == 1


def test_fechar_conta(vazio):
    pid = dados.pedir(1, {"bolo": 2}, "ref-1")
    total = lambda: next(m["total"] for m in dados.mesas() if m["n"] == 1)
    assert total() == 28 and not dados.fechar_conta(1)
    dados.marcar_pronto(pid, True)
    assert dados.fechar_conta(1) and total() == 0 and dados.da_mesa(1) == []


def test_mais_pedidos(vazio):
    assert dados.mais_pedidos() == list(dados.ITENS)[:3]
    dados.pedir(1, {"cookie": 5, "bolo": 2}, "ref-1")
    assert dados.mais_pedidos(2) == ["cookie", "bolo"]


# --- exemplo e mesas ---

def test_exemplo_volta_ao_comeco_depois_do_prazo(vazio):
    dados.exemplo()
    antes = [p["envio"] for p in dados.na_cozinha()]
    vazio["t"] += dados.EXEMPLO_MIN * 60
    assert [p["envio"] for p in dados.na_cozinha()] == antes
    vazio["t"] += 1
    assert [p["envio"] for p in dados.na_cozinha()] == [e + dados.EXEMPLO_MIN * 60 + 1 for e in antes]


def test_mesas_tem_codigos_diferentes(vazio):
    ms = dados.mesas()
    assert [m["n"] for m in ms] == list(range(1, dados.MESAS + 1)) and len({m["token"] for m in ms}) == dados.MESAS
    assert all(dados.mesa_do_token(m["token"]) == m["n"] for m in ms)
    assert dados.mesa_do_token("errado") is None


@pytest.mark.parametrize("valor, host", [("127.0.0.1:8030", "127.0.0.1"), ("localhost", "localhost"), ("[::1]:8030", "::1"), ("", "")])
def test_host(valor, host):
    assert main._host(valor) == host
