import pytest
from fastapi.testclient import TestClient

from app import dados, main


@pytest.fixture
def api():
    if dados.BANCO.exists():
        dados.BANCO.unlink()
    with TestClient(main.app) as c:
        yield c


def tok(n=5):
    return next(m["token"] for m in dados.mesas() if m["n"] == n)


def pede(api, itens, ref="ref-00000001", n=5):
    return api.post(f"/api/mesa/{tok(n)}/pedidos", json={"ref": ref, "itens": itens})


def coz(api):
    return api.get("/api/cozinha").json()["pedidos"]


def test_do_celular_a_cozinha_e_de_volta(api):
    assert [p["mesa"] for p in coz(api)] == [2, 7, 1]
    pid = pede(api, {"cappuccino": 2, "bolo": 1}).json()["id"]
    p = coz(api)[-1]
    assert p["mesa"] == 5 and {i["k"]: i["qtd"] for i in p["itens"]} == {"cappuccino": 2, "bolo": 1}
    v = api.get(f"/api/mesa/{tok()}").json()
    assert v["mesa"] == 5 and v["pedidos"][0]["na_frente"] == 3 and not v["pedidos"][0]["pronto"]
    api.post(f"/api/cozinha/{pid}/pronto")
    assert api.get(f"/api/mesa/{tok()}").json()["pedidos"][0]["pronto"] and len(coz(api)) == 3
    api.post(f"/api/cozinha/{pid}/pronto?sim=false")
    assert len(coz(api)) == 4


def test_repetir_o_envio_nao_duplica(api):
    a, b = pede(api, {"bolo": 1}), pede(api, {"bolo": 1})
    assert a.json() == b.json() and len(coz(api)) == 4
    assert pede(api, {"bolo": 1}, n=6).status_code == 409


@pytest.mark.parametrize("itens", [{}, {"pizza": 1}, {"bolo": 0}, {"bolo": -1}, {"bolo": 10}, {"bolo": "x"}])
def test_pedido_invalido(api, itens):
    assert pede(api, itens).status_code in (409, 422)
    assert len(coz(api)) == 3


def test_limite_de_pedidos_abertos(api):
    assert [pede(api, {"bolo": 1}, f"ref-0000000{i}").status_code for i in range(6)] == [200] * 5 + [409]


def test_modo_de_fazer_so_na_cozinha(api):
    assert all(i["leva"] and i["faz"] for i in api.get("/api/cozinha").json()["cardapio"])
    cliente = api.get(f"/api/mesa/{tok()}").json()["cardapio"]
    assert all(i["leva"] and i["como"] and "faz" not in i for i in cliente)


def test_mesa_errada(api):
    assert api.get("/m/errado").status_code == 404
    assert api.post("/api/mesa/errado/pedidos", json={"ref": "x" * 8, "itens": {"bolo": 1}}).status_code == 404


def test_item_feito(api):
    p = coz(api)[0]
    assert api.post(f"/api/cozinha/{p['id']}/item/espresso").status_code == 200
    assert {i["k"]: i["feito"] for i in coz(api)[0]["itens"]} == {"espresso": 1, "bolo": 0}
    api.post(f"/api/cozinha/{p['id']}/pronto")
    assert api.post(f"/api/cozinha/{p['id']}/item/espresso").status_code == 404


def test_conta(api):
    m = {x["n"]: x for x in api.get("/api/mesas").json()["mesas"]}
    assert m[2]["total"] == 28 and "<svg" in m[2]["qr"]
    assert api.post("/api/mesas/2/fechar").status_code == 409
    pid = coz(api)[0]["id"]
    api.post(f"/api/cozinha/{pid}/pronto")
    assert api.post("/api/mesas/2/fechar").status_code == 200
    assert api.get(f"/api/mesa/{tok(2)}").json()["pedidos"] == []
    assert api.post(f"/api/cozinha/{pid}/pronto?sim=false").status_code == 404


def test_celular_do_cliente_nao_abre_a_cozinha(api):
    fora = TestClient(main.app, client=("192.168.0.50", 5000), follow_redirects=False)
    pid = coz(api)[0]["id"]
    for metodo, rota in (("get", "/"), ("get", "/cozinha"), ("get", "/api/cozinha"), ("get", "/api/mesas"),
                         ("post", f"/api/cozinha/{pid}/pronto"), ("post", "/api/mesas/2/fechar"), ("post", "/api/exemplo")):
        assert getattr(fora, metodo)(rota).status_code == 403, rota
    assert fora.get(f"/m/{tok()}").status_code == 200
    assert fora.get("/cozinha?chave=errada").status_code == 403
    assert fora.get("/cozinha?chave=" + dados.chave()).status_code == 307
    assert fora.get("/api/cozinha").status_code == 200  # com a chave guardada


def test_origem_e_endereco(api):
    assert api.post("/api/exemplo", headers={"origin": "https://outro.example"}).status_code == 403
    assert api.get("/api/cozinha", headers={"host": "outro.example"}).status_code == 403


def test_aviso_ao_vivo(api):
    with api.websocket_connect("/ws") as w:
        pede(api, {"bolo": 1})
        assert w.receive_text() == "mudou"


def test_guia_do_cardapio(api):
    v = api.get(f"/api/mesa/{tok()}").json()
    ks = {i["k"] for i in v["cardapio"]}
    assert all(i["cat"] in ("quente", "gelado", "comer") and set(i["combina"]) <= ks - {i["k"]} for i in v["cardapio"])
    for i in v["cardapio"]:  # o filtro não pode contradizer a receita
        assert not ("leite" in i["sem"] and any(p in i["leva"].lower() for p in ("leite", "queijo", "manteiga")))
        assert not ("gluten" in i["sem"] and "farinha" in i["leva"].lower())


def test_mais_pedidos_segue_os_pedidos(api):
    pede(api, {"tonica": 9})
    assert api.get(f"/api/mesa/{tok()}").json()["mais"][0] == "tonica"


def test_urgente_passa_na_frente(api):
    a, b = coz(api)[0]["id"], coz(api)[-1]["id"]
    assert api.post(f"/api/cozinha/{b}/urgente").status_code == 200
    assert [p["mesa"] for p in coz(api)] == [1, 2, 7] and coz(api)[0]["urgente"]
    na_frente = {n: api.get(f"/api/mesa/{tok(n)}").json()["pedidos"][0] for n in (1, 2)}
    assert na_frente[1]["na_frente"] == 0 and na_frente[2]["na_frente"] == 1 and "urgente" not in na_frente[1]
    api.post(f"/api/cozinha/{b}/urgente?sim=false")
    assert [p["mesa"] for p in coz(api)] == [2, 7, 1]
    api.post(f"/api/cozinha/{a}/pronto")
    assert api.post(f"/api/cozinha/{a}/urgente").status_code == 404
    fora = TestClient(main.app, client=("192.168.0.50", 5000))
    assert fora.post(f"/api/cozinha/{b}/urgente").status_code == 403


def minutos(p):
    """Envio e começo de cada item, em minutos depois do pedido."""
    return round((p["envio"] - p["criado"]) / 60, 3), {i["k"]: round((i["comecar"] - p["criado"]) / 60, 3) for i in p["itens"]}


def test_hora_de_enviar(api):
    for p in coz(api):
        api.post(f"/api/cozinha/{p['id']}/pronto")
    pede(api, {"cappuccino": 2, "bolo": 1, "cookie": 3})
    p = coz(api)[0]
    # forno 12 min é o mais demorado; bolo 2 e cappuccinos 4+2 cabem antes; 2 min para levar
    assert minutos(p) == (14, {"cookie": 0, "bolo": 4, "cappuccino": 6})
    assert [i["k"] for i in p["itens"]] == ["cookie", "bolo", "cappuccino"]
    # a mesa seguinte espera os 8 min de trabalho à mão da primeira
    pede(api, {"espresso": 1}, "ref-00000002", n=6)
    assert minutos(coz(api)[1]) == (12, {"espresso": 8})
    # o que já está feito não segura a fila
    api.post(f"/api/cozinha/{p['id']}/item/cappuccino")
    pede(api, {"espresso": 1}, "ref-00000003", n=8)
    assert minutos(coz(api)[2])[0] == 2 + 2 + 2 + 2


def test_urgente_adianta_o_envio(api):
    p = coz(api)[-1]
    api.post(f"/api/cozinha/{p['id']}/urgente")
    u = coz(api)[0]
    assert u["id"] == p["id"] and u["envio"] < p["envio"]
    api.post(f"/api/cozinha/{p['id']}/urgente?sim=false")
    assert coz(api)[-1]["envio"] == p["envio"]


def test_cliente_ve_a_previsao(api):
    pid = pede(api, {"cappuccino": 1}).json()["id"]
    ver = lambda: api.get(f"/api/mesa/{tok()}").json()["pedidos"][0]
    v = ver()
    assert v["envio"] == next(p["envio"] for p in coz(api) if p["id"] == pid) and set(v["itens"][0]) == {"k", "qtd", "preco", "feito"}
    api.post(f"/api/cozinha/{pid}/urgente")
    assert ver()["envio"] < v["envio"]
    api.post(f"/api/cozinha/{pid}/pronto")
    assert ver()["envio"] is None


def test_exemplo_nao_envelhece(api, monkeypatch):
    meu = pede(api, {"bolo": 1}).json()["id"]
    antes = {p["id"]: p for p in coz(api)}
    agora = dados.time.time()
    assert all(p["envio"] > agora for p in antes.values())  # ninguém começa atrasado
    monkeypatch.setattr(dados.time, "time", lambda: agora + 3600)
    depois = {p["id"]: p for p in coz(api)}
    assert depois[meu]["envio"] == antes[meu]["envio"]  # pedido de verdade não muda
    assert all(round(p["envio"] - antes[i]["envio"]) == 3600 for i, p in depois.items() if i != meu)


def test_banco_antigo_ganha_a_urgencia(api):
    with dados.banco() as c:
        c.execute("ALTER TABLE pedidos DROP COLUMN urgente")
        c.execute("ALTER TABLE pedidos DROP COLUMN envio")
    dados.iniciar()
    assert not any(p["urgente"] for p in coz(api)) and all(p["envio"] > p["criado"] for p in coz(api))
