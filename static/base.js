const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)];
const calmo = matchMedia('(prefers-reduced-motion:reduce)').matches;
const foto = k => `<img src="/static/img/menu-${k}.webp" alt="" draggable="false">`, R = v => 'R$ ' + v.toLocaleString('pt-BR');
async function api(caminho, metodo = 'GET', corpo) {
  let r;
  try { r = await fetch('/api/' + caminho, { method: metodo, headers: corpo ? { 'Content-Type': 'application/json' } : {}, body: corpo && JSON.stringify(corpo) }); }
  catch { throw new Error('Sem ligação com a cafeteria. Confira o Wi-Fi e tente de novo.'); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Não deu certo. Tente de novo.');
  return d;
}
let sumir;
function avisar(t, desfazer) {
  const a = $('#aviso'), b = $('button', a); $('span', a).textContent = t; b.hidden = !desfazer;
  b.onclick = async () => { a.classList.remove('on'); try { await desfazer(); } catch (e) { avisar(e.message); } };
  a.classList.add('on'); clearTimeout(sumir); sumir = setTimeout(() => a.classList.remove('on'), desfazer ? 8000 : 4500);
}
/* chama cb a cada mudança; se a ligação cair, tenta de novo e confere de tempos em tempos */
function aoVivo(cb) {
  let espera = 800;
  (function liga() {
    const w = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws');
    w.onopen = () => { espera = 800; cb(); }; w.onmessage = cb;
    w.onclose = () => { setTimeout(liga, espera); espera = Math.min(espera * 2, 10000); };
  })();
  setInterval(cb, 15000); document.addEventListener('visibilitychange', () => { if (!document.hidden) cb(); });
}
