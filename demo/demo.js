/* Demonstração sem servidor: refaz no navegador as regras de app/dados.py, com os pedidos guardados só aqui.
   Entra depois de base.js (demo/montar.sh) e troca as funções api e aoVivo. Os dados vêm de demo/dados.js. */
(raiz => {
  const { ITENS, RECEITAS, COMO, GUIA, PREPARO, QR, MESAS, MAX_POR_ITEM, MAX_ABERTOS, FOLGA_MIN, EXEMPLO_MIN } = raiz.DEMO;
  const CHAVE = 'torra-demo', ORDEM = ['quente', 'gelado', 'comer'], agora = () => Date.now() / 1000, CASA = 'Este pedido já saiu da cozinha.';
  let memoria = null; // usada quando o navegador não deixa guardar
  const falha = t => { throw new Error(t); };

  const tempo = (k, q) => (PREPARO[k][0] + PREPARO[k][1] * (q - 1)) * 60;
  function soma(itens) {
    let mao = 0, forno = 0;
    for (const { k, qtd } of itens) if (PREPARO[k][2] === 'mao') mao += tempo(k, qtd); else forno = Math.max(forno, tempo(k, qtd));
    return [mao, forno];
  }
  function planejar(p) {
    const itens = p.itens.map(i => ({ ...i, tempo: tempo(i.k, i.qtd) })), sozinho = Math.max(...soma(itens)) + FOLGA_MIN * 60;
    const envio = p.urgente ? Math.min(p.envio, p.urgente + sozinho) : p.envio, pronto = envio - FOLGA_MIN * 60;
    let livre = pronto;
    itens.sort((a, b) => ORDEM.indexOf(GUIA[a.k][0]) - ORDEM.indexOf(GUIA[b.k][0]));
    for (const i of itens) i.comecar = PREPARO[i.k][2] === 'forno' ? pronto - i.tempo : (livre -= i.tempo);
    return { envio, itens: itens.sort((a, b) => a.comecar - b.comecar) };
  }
  const fila = e => e.pedidos.filter(p => !p.pronto).sort((a, b) => !!b.urgente - !!a.urgente || a.criado - b.criado || a.id - b.id);
  function gravar(e, mesa, itens, ref, criado) {
    const [antes] = soma(fila(e).flatMap(p => p.itens.filter(i => !i.feito))), lista = Object.entries(itens).map(([k, qtd]) => ({ k, qtd, preco: ITENS[k].preco, feito: 0 })), [mao, forno] = soma(lista);
    e.pedidos.push({ id: ++e.ultimo, mesa, ref, criado, envio: criado + Math.max(antes + mao, forno) + FOLGA_MIN * 60, pronto: null, fechado: null, urgente: 0, itens: lista });
    return e.ultimo;
  }
  function exemplo() {
    const e = { pedidos: [], ultimo: 0, exemplo: agora() };
    [[2, 5.5, { espresso: 2, bolo: 1 }], [7, 3, { cappuccino: 2, cookie: 1, paoqueijo: 1 }], [1, 1, { gelado: 1, tonica: 1 }]].forEach(([m, min, its], i) => gravar(e, m, its, 'exemplo-' + i, agora() - min * 60));
    return e;
  }
  function guardar(e) { memoria = e; try { localStorage.setItem(CHAVE, JSON.stringify(e)); } catch { } }
  function ler() {
    let e = memoria;
    try { e = JSON.parse(localStorage.getItem(CHAVE)) || e; } catch { }
    const passou = e ? agora() - e.exemplo : 0;
    if (!e || passou > 7200) guardar(e = exemplo()); // visita nova, ou de outro dia
    else if (passou > EXEMPLO_MIN * 60) {
      for (const p of e.pedidos) if (p.ref.startsWith('exemplo-') && !p.pronto) { p.criado += passou; p.envio += passou; if (p.urgente) p.urgente += passou; }
      e.exemplo = agora(); guardar(e);
    }
    return e;
  }

  const mesaDe = t => { const n = +(/^mesa-(\d)$/.exec(t) || [])[1]; return n >= 1 && n <= MESAS ? n : falha('Mesa não encontrada. Leia o QR code de novo.'); };
  const doCliente = i => ({ k: i.k, qtd: i.qtd, preco: i.preco, feito: i.feito });
  function mais(e) { const n = {}; for (const p of e.pedidos) for (const i of p.itens) n[i.k] = (n[i.k] || 0) + i.qtd; return Object.keys(ITENS).sort((a, b) => (n[b] || 0) - (n[a] || 0)).slice(0, 3); }

  const ROTAS = [
    ['GET', /^mesa\/([^/]+)$/, (e, t) => {
      const mesa = mesaDe(t), ids = fila(e).map(p => p.id);
      return {
        mesa, agora: agora(), max: MAX_POR_ITEM, mais: mais(e), cardapio: Object.values(ITENS).map(i => ({ ...i, leva: RECEITAS[i.k][0], como: COMO[i.k], cat: GUIA[i.k][0], sem: GUIA[i.k][1], combina: GUIA[i.k][2] })),
        pedidos: e.pedidos.filter(p => p.mesa === mesa && !p.fechado).map(p => ({ id: p.id, mesa, criado: p.criado, pronto: p.pronto, itens: p.itens.map(doCliente), na_frente: p.pronto ? 0 : ids.indexOf(p.id), envio: p.pronto ? null : planejar(p).envio })),
      };
    }],
    ['POST', /^mesa\/([^/]+)\/pedidos$/, (e, t, _, corpo) => {
      const mesa = mesaDe(t), its = Object.entries(corpo.itens);
      if (!its.length || its.some(([k, q]) => !ITENS[k] || !Number.isInteger(q) || q < 1 || q > MAX_POR_ITEM)) falha('Confira os itens do pedido.');
      const ja = e.pedidos.find(p => p.ref === corpo.ref); if (ja) return ja.mesa === mesa ? { id: ja.id } : falha('Confira os itens do pedido.');
      if (e.pedidos.filter(p => p.mesa === mesa && !p.pronto).length >= MAX_ABERTOS) falha('Sua mesa já tem vários pedidos na cozinha. Espere um ficar pronto.');
      return { id: gravar(e, mesa, corpo.itens, corpo.ref, agora()) };
    }],
    ['GET', /^cozinha$/, e => ({ agora: agora(), cardapio: Object.values(ITENS).map(i => ({ ...i, leva: RECEITAS[i.k][0], faz: RECEITAS[i.k][1] })), pedidos: fila(e).map(p => ({ id: p.id, mesa: p.mesa, criado: p.criado, pronto: null, urgente: !!p.urgente, ...planejar(p) })) })],
    ['POST', /^cozinha\/(\d+)\/item\/(\w+)$/, (e, id, q, _, k) => { const i = fila(e).find(p => p.id === +id)?.itens.find(i => i.k === k) || falha(CASA); i.feito = q.get('feito') === 'false' ? 0 : 1; }],
    ['POST', /^cozinha\/(\d+)\/urgente$/, (e, id, q) => { const p = fila(e).find(p => p.id === +id) || falha(CASA); p.urgente = q.get('sim') === 'false' ? 0 : agora(); }],
    ['POST', /^cozinha\/(\d+)\/pronto$/, (e, id, q) => { const p = e.pedidos.find(p => p.id === +id && !p.fechado) || falha('Este pedido já foi fechado.'); p.pronto = q.get('sim') === 'false' ? null : agora(); }],
    ['GET', /^mesas$/, e => ({
      na_rede: false, cozinha_qr: '', mesas: QR.map((qr, i) => {
        const ps = e.pedidos.filter(p => p.mesa === i + 1 && !p.fechado);
        return { n: i + 1, qr, caminho: `/m/mesa-${i + 1}`, abertos: ps.filter(p => !p.pronto).length, total: ps.flatMap(p => p.itens).reduce((s, x) => s + x.qtd * x.preco, 0) };
      }),
    })],
    ['POST', /^mesas\/(\d+)\/fechar$/, (e, n) => { const ps = e.pedidos.filter(p => p.mesa === +n && !p.fechado); if (ps.some(p => !p.pronto)) falha(`A mesa ${n} ainda tem pedido na cozinha.`); ps.forEach(p => { p.fechado = agora(); }); }],
    ['POST', /^exemplo$/, e => { Object.assign(e, exemplo()); }],
  ];

  let mudou = () => { };
  raiz.api = async (caminho, metodo = 'GET', corpo) => {
    const [rota, busca] = caminho.split('?');
    for (const [m, r, faz] of ROTAS) {
      const a = m === metodo && r.exec(rota); if (!a) continue;
      const e = ler(), saida = faz(e, a[1], new URLSearchParams(busca), corpo, a[2]);
      if (metodo === 'POST') { guardar(e); setTimeout(mudou); }
      return saida || { ok: true };
    }
    falha('Não deu certo. Tente de novo.');
  };
  /* as outras telas abertas neste navegador recebem o evento storage na hora */
  raiz.aoVivo = cb => { mudou = cb; addEventListener('storage', e => { if (e.key === CHAVE) cb(); }); setInterval(cb, 15000); document.addEventListener('visibilitychange', () => { if (!document.hidden) cb(); }); cb(); };

  if (raiz.document) document.addEventListener('DOMContentLoaded', () => { const a = document.querySelector('#av'); if (a) a.textContent = 'Clique em uma placa para pedir por ela. Nesta demonstração, cada navegador tem a própria cafeteria: o pedido feito em outro aparelho não aparece aqui.'; });
})(globalThis);
