/* largura e altura de cada peça na mesma escala (vem de 3d/web.py) */
const MD = {"espresso": [1.786, 1.086], "coado": [1.532, 1.385], "cappuccino": [2.234, 1.384], "gelado": [1.072, 2.176], "tonica": [1.326, 1.841], "paoqueijo": [2.581, 1.678], "bolo": [2.714, 1.934], "cookie": [2.488, 1.157]};
/* uma peça na frente e até duas atrás, menores; o conjunto inteiro cabe na área */
function pecas(k, q, alto, larg) {
  const v = Math.min(3, q), [w, h] = MD[k] || [2, 1.5];
  const T = .66, sai = w < 1.4 ? .6 : .42, vao = [0, 1, .5 + sai + T / 2, 2 * sai + T][v], u = Math.min(larg / (w * vao), alto / h), F = w * u, meio = v === 2 ? (1 - vao) / 2 : 0;
  const peca = (x, t, sobe, tras) => foto(k).replace('<img', `<img class="${tras ? 'tras' : ''}" style="width:${F * t}px;bottom:${sobe}px;left:calc(50% + ${(x + meio - t / 2) * F}px)"`);
  return `<span class="pc">${v > 2 ? peca(-sai, T, h * u * .16, 1) : ''}${v > 1 ? peca(sai, T, h * u * .16, 1) : ''}${peca(0, 1, 0)}</span>`;
}
/* deixa o item aberto à vista na tira; scrollIntoView rolaria também a página que embute esta tela */
function mostraAberto(t) {
  const b = t.querySelector('[aria-current]').getBoundingClientRect(), r = t.getBoundingClientRect(), f = 16;
  if (b.left < r.left + f) t.scrollLeft -= r.left + f - b.left; else if (b.right > r.right - f) t.scrollLeft += b.right - r.right + f;
  if (b.top < r.top + f) t.scrollTop -= r.top + f - b.top; else if (b.bottom > r.bottom - f) t.scrollTop += b.bottom - r.bottom + f;
}
