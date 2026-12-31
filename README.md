# Torra na mesa

O cliente lê o QR code da mesa, pede pelo celular, e o pedido cai na tela da cozinha na hora. Quando a cozinha toca em **Pronto**, o celular avisa.

FastAPI, SQLite, WebSocket e HTML/CSS/JS sem framework.

**Demonstração:** https://torra-na-mesa.vercel.app

## Abrir

Dois cliques em `iniciar.bat`. Ele prepara o ambiente na primeira vez e abre http://127.0.0.1:8030.

O `iniciar.bat` atende também os celulares do mesmo Wi-Fi. Se o Windows perguntar, permita só em redes privadas. Os QR codes usam o endereço deste computador na rede; se ele mudar, imprima as placas de novo.

## Telas

- `/`: demonstração, placas das mesas para imprimir e fechamento de conta.
- `/m/<código>`: celular do cliente. Cardápio com busca, categorias com foto, filtros, mais pedidos e sugestões (`GUIA` em `app/dados.py`). Cada mesa tem um código que não dá para adivinhar.
- `/cozinha`: um item por vez, com preço, ingredientes e modo de fazer (receitas de exemplo em `app/dados.py`). Neste computador abre direto; em outro aparelho, só com o QR code da cozinha.

## Regras

- O preço vem do servidor, nunca do celular.
- Se a internet falhar no envio e o celular repetir, o pedido não duplica.
- Cada mesa pode ter até 5 pedidos esperando.
- A conta só fecha quando não há pedido na cozinha.
- Não recebe pagamento: o cliente paga no caixa.

## Testes

```
pip install -r requirements-dev.txt
python -m pytest
```

`tests/test_unidades.py` testa cada função sozinha (preparo, fila, conta); `tests/test_pedidos.py` testa pelas rotas, do pedido à cozinha. No GitHub, eles rodam a cada envio (`.github/workflows/testes.yml`).

## Hora de enviar

Cada item tem um tempo de preparo em `PREPARO` (`app/dados.py`): minutos da primeira unidade, minutos a mais por unidade e se vai ao forno. O forno assa tudo junto; o resto sai um por vez, depois do que já está na fila. A hora de enviar soma isso e mais `FOLGA_MIN`. Os tempos são de exemplo: troque pelos da casa. Mesa marcada como urgente passa na frente e ganha uma hora de envio mais cedo. O cliente vê essa hora no cardápio, arredondada para cima de 5 em 5 minutos.

## Demonstração na Vercel

A Vercel não guarda o arquivo do SQLite, então a demonstração roda sem servidor: as mesmas telas, com as regras refeitas no navegador (`demo/demo.js`) e os pedidos guardados só nele. `tests/test_demo.py` compara as respostas dela com as do servidor. Ao mudar o cardápio ou os tempos, rode `python -m demo.gerar`.
