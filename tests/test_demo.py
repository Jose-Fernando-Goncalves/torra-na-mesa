"""A demonstração sem servidor (demo/) precisa dar as mesmas respostas que o servidor."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import dados, main
from demo import gerar

DEMO = Path(gerar.__file__).parent
AGORA = 1_800_000_000

# método, caminho ({5} vira o código da mesa 5), corpo e quantos segundos passam antes
ROTEIRO = [
    ("GET", "cozinha", None, 0),
    ("POST", "mesa/{5}/pedidos", {"ref": "ref-00000001", "itens": {"cappuccino": 2, "bolo": 1, "cookie": 3}}, 20),
    ("POST", "mesa/{5}/pedidos", {"ref": "ref-00000001", "itens": {"cappuccino": 2, "bolo": 1, "cookie": 3}}, 0),
    ("POST", "mesa/{6}/pedidos", {"ref": "ref-00000001", "itens": {"bolo": 1}}, 0),
    ("POST", "mesa/{6}/pedidos", {"ref": "ref-00000002", "itens": {"bolo": 10}}, 0),
    ("GET", "mesa/{5}", None, 0),
    ("POST", "cozinha/4/item/cookie", None, 5),
    ("POST", "cozinha/4/urgente", None, 5),
    ("POST", "mesa/{6}/pedidos", {"ref": "ref-00000003", "itens": {"paoqueijo": 2, "coado": 1, "tonica": 1}}, 5),
    ("GET", "cozinha", None, 0),
    ("GET", "mesa/{5}", None, 0),
    ("GET", "mesa/{6}", None, 0),
    ("POST", "mesas/5/fechar", None, 0),
    ("POST", "cozinha/4/pronto", None, 60),
    ("POST", "cozinha/4/urgente", None, 0),
    ("GET", "mesas", None, 0),
    ("POST", "mesas/5/fechar", None, 0),
    ("POST", "cozinha/4/pronto?sim=false", None, 0),
    ("POST", "cozinha/1/item/bolo?feito=false", None, 0),
    ("GET", "cozinha", None, 400),
    ("GET", "mesa/{2}", None, 0),
    ("GET", "mesa/errada", None, 0),
]

NODE = """
const fs = require('fs'); let t = %d; Date.now = () => t * 1000;
globalThis.localStorage = { v: {}, getItem(k) { return this.v[k] ?? null; }, setItem(k, x) { this.v[k] = x; } };
for (const f of ['dados.js', 'demo.js']) (0, eval)(fs.readFileSync(f, 'utf8'));
(async () => { const saida = [];
  for (const [m, c, corpo, s] of JSON.parse(fs.readFileSync(0, 'utf8'))) { t += s; try { saida.push(await api(c.replace(/\\{(\\d)\\}/, 'mesa-$1'), m, corpo ?? undefined)); } catch (e) { saida.push({ erro: e.message }); } }
  process.stdout.write(JSON.stringify(saida)); })();
"""


def limpa(x):
    """Tira o que é próprio de cada lado: código da mesa, QR code e a chave da cozinha."""
    if isinstance(x, dict):
        return {k: limpa(v) for k, v in x.items() if k not in ("qr", "caminho", "cozinha_qr")}
    return [limpa(v) for v in x] if isinstance(x, list) else round(x, 3) if isinstance(x, float) else x


def test_dados_da_demo_em_dia():
    assert gerar.ARQUIVO.read_text(encoding="utf8") == gerar.texto(), "rode: python -m demo.gerar"


@pytest.mark.skipif(not shutil.which("node"), reason="precisa do Node")
def test_demo_responde_como_o_servidor(monkeypatch):
    r = subprocess.run(["node", "-e", NODE % AGORA], input=json.dumps(ROTEIRO), capture_output=True, text=True, encoding="utf8", cwd=DEMO, timeout=30)
    assert r.returncode == 0, r.stderr
    t = [float(AGORA)]
    monkeypatch.setattr(dados.time, "time", lambda: t[0])
    if dados.BANCO.exists():
        dados.BANCO.unlink()
    with TestClient(main.app) as c:
        codigos = {f"{{{m['n']}}}": m["token"] for m in dados.mesas()}
        for (metodo, caminho, corpo, passa), demo in zip(ROTEIRO, json.loads(r.stdout), strict=True):
            t[0] += passa
            for a, b in codigos.items():
                caminho = caminho.replace(a, b)
            resp = c.request(metodo, "/api/" + caminho, json=corpo)
            real = resp.json() if resp.is_success else {"erro": resp.json()["detail"]}
            assert limpa(demo) == limpa(real), caminho
