"""Rotas: celular do cliente (/m/<código da mesa>), cozinha e página da casa."""
import os
import secrets
import socket
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

import segno
from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import dados

STATIC = Path(__file__).resolve().parent.parent / "static"
LOCAIS = ("127.0.0.1", "::1", "localhost", "testserver")
MAX_LIGADOS = 300


def ip_da_rede() -> str | None:
    """Endereço deste computador no Wi-Fi. O connect de UDP só consulta a rota, não envia nada."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


NA_REDE = os.environ.get("TORRA_REDE") == "sim"
IP = ip_da_rede() if NA_REDE else None


@asynccontextmanager
async def vida(_):
    dados.iniciar()
    yield


app = FastAPI(title="Torra na mesa", lifespan=vida, docs_url=None, redoc_url=None, openapi_url=None)
ligados: set[WebSocket] = set()


async def avisar():
    """Diz às telas abertas que algo mudou; cada uma busca o que pode ver."""
    for ws in list(ligados):
        try:
            await ws.send_text("mudou")
        except Exception:
            ligados.discard(ws)


def _host(valor: str) -> str:
    return urlparse("//" + valor).hostname or ""


@app.middleware("http")
async def so_daqui(req: Request, seguir):
    host = req.headers.get("host", "")
    if _host(host) not in (*LOCAIS, IP):
        return JSONResponse({"detail": "Endereço não permitido."}, 403)
    origem = req.headers.get("origin")
    if req.method != "GET" and origem and urlparse(origem).netloc != host:
        return JSONResponse({"detail": "Origem não permitida."}, 403)
    resp = await seguir(req)
    resp.headers["Cache-Control"] = "no-cache"
    return resp


def da_casa(req: Request) -> bool:
    """Neste computador entra direto; outro aparelho precisa da chave da cozinha."""
    return (req.client and req.client.host in (*LOCAIS, "testclient")) or secrets.compare_digest(
        req.cookies.get("chave", "").encode(), dados.chave().encode())


def equipe(req: Request):
    if not da_casa(req):
        raise HTTPException(403, "Só a equipe abre esta parte.")


def cliente(token: str) -> int:
    n = dados.mesa_do_token(token)
    if n is None:
        raise HTTPException(404, "Mesa não encontrada. Leia o QR code de novo.")
    return n


@app.get("/")
def inicio(req: Request):
    if not da_casa(req):
        return HTMLResponse("<meta charset=utf-8><meta name=viewport content='width=device-width'><p style='font:20px sans-serif;padding:30px'>Leia o QR code da sua mesa para pedir.</p>", 403)
    return FileResponse(STATIC / "casa.html")


@app.get("/cozinha")
def cozinha(req: Request, chave: str = ""):
    if chave and secrets.compare_digest(chave.encode(), dados.chave().encode()):
        r = RedirectResponse("/cozinha")
        r.set_cookie("chave", chave, httponly=True, samesite="strict", max_age=60 * 60 * 24 * 90)
        return r
    equipe(req)
    return FileResponse(STATIC / "cozinha.html")


@app.get("/m/{token}")
def mesa(token: str):
    cliente(token)
    return FileResponse(STATIC / "cliente.html")


class Pedido(BaseModel):
    ref: str = Field(min_length=8, max_length=64)
    itens: dict[str, int] = Field(min_length=1, max_length=len(dados.CARDAPIO))


@app.get("/api/mesa/{token}")
def ver_mesa(token: str):
    n = cliente(token)
    cardapio = [{**i, "leva": dados.RECEITAS[k][0], "como": dados.COMO[k], **dict(zip(("cat", "sem", "combina"), dados.GUIA[k]))} for k, i in dados.ITENS.items()]
    return {"mesa": n, "agora": time.time(), "cardapio": cardapio, "mais": dados.mais_pedidos(), "pedidos": dados.da_mesa(n), "max": dados.MAX_POR_ITEM}


@app.post("/api/mesa/{token}/pedidos")
async def pedir(token: str, p: Pedido):
    n = cliente(token)
    try:
        ident = dados.pedir(n, p.itens, p.ref)
    except dados.Recusado as e:
        raise HTTPException(409, str(e))
    await avisar()
    return {"id": ident}


@app.get("/api/cozinha", dependencies=[Depends(equipe)])
def ver_cozinha():
    cardapio = [{**i, "leva": dados.RECEITAS[k][0], "faz": dados.RECEITAS[k][1]} for k, i in dados.ITENS.items()]
    return {"agora": time.time(), "cardapio": cardapio, "pedidos": dados.na_cozinha()}


@app.post("/api/cozinha/{pid}/item/{k}", dependencies=[Depends(equipe)])
async def item(pid: int, k: str, feito: bool = True):
    if not dados.marcar_item(pid, k, feito):
        raise HTTPException(404, "Este pedido já saiu da cozinha.")
    await avisar()
    return {"ok": True}


@app.post("/api/cozinha/{pid}/pronto", dependencies=[Depends(equipe)])
async def pronto(pid: int, sim: bool = True):
    if not dados.marcar_pronto(pid, sim):
        raise HTTPException(404, "Este pedido já foi fechado.")
    await avisar()
    return {"ok": True}


@app.post("/api/cozinha/{pid}/urgente", dependencies=[Depends(equipe)])
async def urgente(pid: int, sim: bool = True):
    if not dados.marcar_urgente(pid, sim):
        raise HTTPException(404, "Este pedido já saiu da cozinha.")
    await avisar()
    return {"ok": True}


def _base(req: Request) -> str:
    return f"http://{IP}:{req.url.port or 80}" if IP else str(req.base_url).rstrip("/")


def _qr(texto: str) -> str:
    return segno.make(texto, micro=False).svg_inline(border=2, dark="#2b1b15", light="#ecd6bb", omitsize=True)


@app.get("/api/mesas", dependencies=[Depends(equipe)])
def ver_mesas(req: Request):
    base = _base(req)
    ms = [{"n": m["n"], "total": m["total"], "abertos": m["abertos"], "caminho": "/m/" + m["token"], "qr": _qr(f"{base}/m/{m['token']}")}
          for m in dados.mesas()]
    return {"mesas": ms, "na_rede": bool(IP), "cozinha_qr": _qr(f"{base}/cozinha?chave={dados.chave()}")}


@app.post("/api/mesas/{n}/fechar", dependencies=[Depends(equipe)])
async def fechar(n: int):
    if not dados.fechar_conta(n):
        raise HTTPException(409, f"A mesa {n} ainda tem pedido na cozinha.")
    await avisar()
    return {"ok": True}


@app.post("/api/exemplo", dependencies=[Depends(equipe)])
async def exemplo():
    dados.exemplo()
    await avisar()
    return {"ok": True}


@app.websocket("/ws")
async def ws(sock: WebSocket):
    host = sock.headers.get("host", "")
    origem = sock.headers.get("origin")
    if _host(host) not in (*LOCAIS, IP) or (origem and urlparse(origem).netloc != host) or len(ligados) >= MAX_LIGADOS:
        await sock.close()
        return
    await sock.accept()
    ligados.add(sock)
    try:
        while True:
            await sock.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        ligados.discard(sock)


app.mount("/static", StaticFiles(directory=STATIC), name="static")
