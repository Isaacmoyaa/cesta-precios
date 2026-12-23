/* Cesta al mínimo: web estática que lee data/catalog.json (generado cada día por GitHub Actions). El cálculo está en motor.js. */
{
const M = Motor, {norm, parsePromo, calc, line, dead} = Motor;
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const eur = v => (v ?? 0).toLocaleString('es-ES', {style: 'currency', currency: 'EUR'});
const UNIT = {kg: 'kg', l: 'L', ud: 'ud'};

let C = null, KEY = new Map(), STORE = {};
/* list: {clave: cantidad}. La clave es "g:leche-entera" (genérico, sin marca), "t:coca cola" (texto libre) o "mercadona:4240" (un producto concreto) */
let st = {stores: [], fav: [], list: {}, lock: {}, names: {}, no: {}, done: {}, opt: null, maxSave: false};
try { const s = JSON.parse(localStorage.getItem('cesta-web-v1')); if (s) st = {...st, ...s}; } catch (e) {}
const save = () => { try { localStorage.setItem('cesta-web-v1', JSON.stringify(st)); } catch (e) {} };
let editing = false, openCmp = null, openIt = null, pickG = null;

/* ---------- estadísticas (GoatCounter, sin cookies) ---------- */
const CFG = window.CESTA_CONFIG || {};
const GC = String(CFG.goatcounter || '').trim().toLowerCase();
const gcQueue = [];
if (/^[a-z0-9-]+$/.test(GC)) {
  const sc = document.createElement('script');
  sc.async = true; sc.src = 'https://gc.zgo.at/count.js';
  sc.dataset.goatcounter = `https://${GC}.goatcounter.com/count`;
  sc.dataset.goatcounterSettings = JSON.stringify({no_onload: true});
  sc.onload = () => gcQueue.splice(0).forEach(f => f());
  document.head.appendChild(sc);
}
function track(path, title, event = true) {
  if (!GC) return;
  const send = () => { try { window.goatcounter.count({path, title: title || path, event}); } catch (e) {} };
  window.goatcounter?.count ? send() : gcQueue.push(send);
}
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
const trackStores = debounce(() => sel().length && track('supers/' + sel().slice().sort().join('+'), 'Súpers elegidos'), 2000);
const trackSearch = debounce(q => q && track('buscar/' + q.slice(0, 40), 'Búsqueda'), 1500);
let lastCalc = 0;
function trackCalc(n, saving) {
  if (n < 3 || Date.now() - lastCalc < 60000) return;
  lastCalc = Date.now();
  const b = saving < 1 ? '0-1' : saving < 5 ? '1-5' : saving < 10 ? '5-10' : saving < 20 ? '10-20' : '20+';
  track('lista/calculada', 'Lista calculada');
  track('ahorro/' + b + 'eur', 'Ahorro mostrado');
}

/* ---------- datos ---------- */
const TODAY = new Intl.DateTimeFormat('en-CA', {timeZone: 'Europe/Madrid'}).format(new Date());
const day = d => new Date(d + 'T12:00:00').toLocaleDateString('es-ES', {day: 'numeric', month: 'short'}).replace('.', '');
const P = i => { const r = C.p[i]; return {i, store: r[0], id: r[1], name: r[2], brand: r[3], price: r[4], ppu: r[5], ref: r[6], size: r[7], unit: r[8], promo: r[9], prev: r[10], img: r[11], fl: r[13] || 0, until: r[14] || '', key: r[0] + ':' + r[1]}; };
const fsize = p => { if (!p.size) return ''; const [v, u] = p.unit === 'kg' && p.size < 1 ? [p.size * 1000, 'g'] : p.unit === 'l' && p.size < 1 ? [p.size * 100, 'cl'] : [p.size, UNIT[p.unit] || p.unit]; return v.toLocaleString('es-ES', {maximumFractionDigits: 2}) + ' ' + u; };
const flag = p => p.fl ? `<span class="fl">Folleto · hasta ${day(p.until)}</span>` : '';
const byKey = k => KEY.has(k) ? P(KEY.get(k)) : null;
const sel = () => st.stores.filter(s => STORE[s]?.available);
const plabel = p => p.t === 'lot' ? `${p.n} por ${eur(p.pr)}` : p.t === 'nxm' ? `${p.n}x${p.m}` : p.t === 'seg' ? `2ª ud −${Math.round(p.d * 100)}%` : `−${Math.round(p.d * 100)}%`;
const same = i => (C.same[i] || []).filter(j => !dead(j));
const alt = i => (C.alt[i] || []).filter(j => !dead(j));
function cands(i, maxSave, locked) {
  const S = new Set(sel());
  return [i, ...same(i), ...(maxSave && !locked ? alt(i) : [])].filter(j => S.has(C.p[j][0]));
}
/* colores por cadena (no son sus logos: los logos oficiales se ponen en config.js con permiso) */
const STYLE = {mercadona: ['#0b7a3e', '#fff'], dia: ['#d7001f', '#fff'], bonpreu: ['#c8102e', '#fff'], alcampo: ['#e2001a', '#fff'],
  carrefour: ['#1e4fa1', '#fff'], lidl: ['#0050aa', '#ffe500'], plusfresc: ['#c2500a', '#fff'], condis: ['#d0102b', '#fff'], consum: ['#b85900', '#fff'],
  caprabo: ['#0b74b0', '#fff'], aldi: ['#0a2a66', '#fff'], bonarea: ['#7a4a12', '#fff'], ametller: ['#0f766e', '#fff'], lasirena: ['#4338a0', '#fff']};
function storeChip(id) {
  const [c, t] = STYLE[id] || ['#555', '#fff'], logo = (CFG.logos || {})[id], name = {bonpreu: 'Bonpreu', ametller: 'Ametller'}[id] || STORE[id]?.name || id;
  return `<span class="sb" style="--c:${c};--t:${t}">${logo ? `<img src="${esc(logo)}" alt="${esc(name)}">` : esc(name)}</span>`;
}
function offerOf(p) {
  const pr = parsePromo(p.promo);
  if (pr) return {label: plabel(pr), pct: pr.t === 'lot' ? Math.max(0, Math.round((1 - pr.pr / (pr.n * p.price)) * 100)) : pr.t === 'nxm' ? Math.round((1 - pr.m / pr.n) * 100) : pr.t === 'seg' ? Math.round(pr.d * 50) : Math.round(pr.d * 100)};
  if (p.prev && p.prev > p.price) { const pct = Math.round((1 - p.price / p.prev) * 100); return {label: pct >= 1 ? `−${pct}%` : 'Rebajado', pct}; }
  if (p.promo) return {label: /acumul|tarjeta|club/i.test(p.promo) ? 'Con tarjeta' : 'Oferta', pct: 0};
  return p.fl ? {label: 'Folleto', pct: 0} : null;
}
/* sin foto (folletos): un dibujo según el tipo de producto */
const ICONS = [[/\b(vino|cava|corpinnat|lambrusco|vermut|sangria)/, '🍷'], [/cerveza/, '🍺'], [/\b(whisky|ginebra|ron|vodka|licor|crema de whisky|anis)/, '🥃'], [/\b(cafe|capsulas)/, '☕'], [/\bleche|batido/, '🥛'],
  [/\b(yogur|flan|natillas|postre|mousse de choc)/, '🍮'], [/\bqueso|mascarpone/, '🧀'], [/mantequilla|margarina/, '🧈'], [/\b(jamon|paleta|chorizo|longaniza|fuet|lomo de cebo|embutid|loncheado|mortadela|salchich)/, '🥓'],
  [/\b(gamb|langostin|marisc|cigala|carabiner|buey de mar|bogavante)/, '🦐'], [/\b(calamar|pulpo|sepia|chipiron)/, '🐙'], [/\b(mejill|ostra|almeja|vieira|navaja)/, '🦪'], [/\b(salmon|bacalao|merluza|rape|rodaballo|lubina|dorada|atun|bonito|anchoa|surimi|gula|pescado|lenguado|sardina)/, '🐟'],
  [/\b(pollo|pavo|pato|capon|pularda)/, '🍗'], [/\b(ternera|vacuno|vaca|cerdo|cordero|cabrito|solomillo|entrecot|carne|hamburguesa|costilla|cochinillo|conejo|carpaccio)/, '🥩'], [/\b(foie|pate)/, '🥫'], [/turron|chocolate|bombon|cacao/, '🍫'], [/\b(helado|sorbete)/, '🍨'],
  [/\b(tronco|pastel|tarta|panettone|roscon)/, '🍰'], [/\b(galleta|barquillo|melindro|marquesa|polvoron|mantecado|neula)/, '🍪'], [/napolitana|croissant|bolleria/, '🥐'], [/\b(pan|panecillo|tosta|hojaldre|masa)/, '🥖'], [/pizza/, '🍕'], [/\b(patatas fritas|snack|nachos)/, '🍟'],
  [/\b(nuez|nueces|almendra|pistacho|cacahuete|pipas|anacardo|fruto)/, '🥜'], [/aceituna/, '🟢'], [/aceite/, '🏺'], [/arroz/, '🍚'], [/\b(pasta|macarron|tortellini|canelon|penne|rigatoni|tagliatelle|espagueti|fideo)/, '🍝'], [/\b(caldo|sopa|crema)/, '🍲'], [/huevo/, '🥚'],
  [/naranja|mandarina/, '🍊'], [/pina/, '🍍'], [/mango/, '🥭'], [/aguacate/, '🥑'], [/uva/, '🍇'], [/manzana/, '🍎'], [/platano|banana/, '🍌'], [/fresa|freson|arandano|frambuesa/, '🍓'], [/tomate/, '🍅'], [/cebolla/, '🧅'], [/patata/, '🥔'], [/\b(lechuga|ensalada|menestra|guisante|esparrago|verdura|alcachofa|escarola|cardo|judia)/, '🥬'], [/seta|champinon/, '🍄'],
  [/\bagua/, '💧'], [/refresco|tonica|cola|zumo|nectar|bebida/, '🥤'], [/panal/, '👶'], [/papel|servilleta/, '🧻'], [/detergente|suavizante|limpiador|lavavajillas|lejia/, '🧼'], [/champu|gel|desodorante|jabon|colonia|perfume/, '🧴'], [/cepillo|dentifric/, '🦷'], [/pila/, '🔋'], [/mayonesa|salsa|ketchup/, '🥫']];
const icon = p => { const n = norm(p.name); for (const [r, e] of ICONS) if (r.test(n)) return e; return ''; };
function img(p, cls = 'img') {
  const o = offerOf(p), burst = o ? `<b class="burst">${esc(o.label)}</b>` : '';
  const ic = icon(p), ph = ic ? `<span class="ic" aria-hidden="true">${ic}</span>` : `<svg viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" fill="#efeae0"/><path d="M10 16h20l-2 14H12z" fill="#c9bfae"/><path d="M15 16a5 5 0 0 1 10 0" stroke="#a89c86" stroke-width="2" fill="none"/></svg>`;
  return `<span class="${cls}">${burst}${p.img ? `<img src="${esc(p.img)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.outerHTML=this.parentNode.dataset.ph">` : ph}</span>`.replace(`class="${cls}"`, `class="${cls}" data-ph='${ph}'`);
}
const ppu = p => p.ppu ? `${eur(p.ppu)}/${UNIT[p.ref] || p.ref}` : '';

/* ---------- vistas ---------- */
function renderStatus() {
  const ups = Object.values(C.meta.stores).map(x => x.updated).sort().pop();
  $('load').hidden = true;
  $('status').textContent = C.meta.demo ? 'Datos de ejemplo: precios inventados para probar la web.' :
    C.p.length ? `${C.p.length.toLocaleString('es-ES')} productos. Precios actualizados el ${ups ? new Date(ups).toLocaleDateString('es-ES', {day: 'numeric', month: 'long'}) : ''}.` : 'Aún no hay precios: se cargan tras la primera actualización diaria.';
}
const count = id => { const m = C.meta.stores[id], f = v => v.toLocaleString('es-ES'); return m.n ? f(m.n) + ' productos' : `Solo ofertas (${f(m.offers || 0)})`; };
function renderStores() {
  const on = C.stores.filter(s => s.available), off = C.stores.filter(s => !s.available), n = sel().length;
  $('stores').innerHTML = on.map(s => `<label class="st" style="--c:${color(s.id)}"><input type="checkbox" data-store="${esc(s.id)}" ${st.stores.includes(s.id) ? 'checked' : ''}><span><strong>${esc(s.name)}</strong><small>${count(s.id)}</small></span></label>`).join('');
  $('soon').textContent = off.length ? `Más adelante: ${join(off.map(s => s.name))}.` : '';
  $('go-lista').toggleAttribute('hidden', !n); $('go-lista').textContent = `Siguiente: ${entries().length ? 'ver' : 'hacer'} mi lista`;
}
function cheapestNow(i) { // el más barato de ese producto exacto entre mis súpers
  let b = null; for (const j of cands(i, false)) { const p = P(j); if (!b || p.price < b.price) b = p; } return b;
}
const gone = k => k.includes(':f-') ? 'La oferta del folleto ha terminado' : 'Ya no está a la venta';
function renderShelf() {
  $('shelf').innerHTML = st.fav.length ? st.fav.map(k => {
    const p = byKey(k); if (!p) return `<div class="prod"><strong>${esc(st.names[k] || 'Producto retirado')}</strong><small class="mute">${gone(k)}</small><button class="btn" data-unfav="${esc(k)}">Quitar</button></div>`;
    const q = st.list[k] || 0, c = cheapestNow(p.i);
    return `<div class="prod${q ? ' in' : ''}"><button class="prod-b" data-tap="${esc(k)}" aria-label="Añadir ${esc(p.name)} a la lista">${img(p)}<strong>${esc(p.name)}</strong>${storeChip(p.store)}<span class="pr">${c ? eur(c.price) + (c.store !== p.store ? ' en ' + esc(STORE[c.store].name) : '') : 'No está en tus súpers'}</span>${flag(p)}</button>${q ? `<span class="badge">${q}</span>` : ''}${editing ? `<button class="btn" data-unfav="${esc(k)}">Quitar</button>` : ''}</div>`;
  }).join('') : '<p class="empty">Tu armario está vacío. Ve a <a href="#buscar">Buscar</a> y guarda tus productos de siempre con ☆.</p>';
  $('editbtn').textContent = editing ? 'Listo' : 'Editar'; $('editbtn').setAttribute('aria-pressed', editing);
}
function resultRow(p, compact) {
  const fav = st.fav.includes(p.key), pr = p.promo ? `<span class="tag">${esc(p.promo)}</span>` : '';
  return `<div class="r">${img(p)}<div><div class="n">${esc(p.name)}</div>${p.prev && p.prev > p.price ? `<div class="was">Antes ${eur(p.prev)}</div>` : ''}<div class="m">${storeChip(p.store)} ${esc(fsize(p))}${pr}${flag(p)}</div></div><div class="p"><b>${eur(p.price)}</b><small>${esc(ppu(p))}</small></div></div>` +
    (compact ? '' : `<div class="ra"><button data-fav="${esc(p.key)}" aria-pressed="${fav}">${fav ? '★ En el armario' : '☆ Al armario'}</button><button data-add="${esc(p.key)}">+ Lista</button><button data-cmp="${p.i}" aria-expanded="${openCmp === p.i}">Comparar</button></div>`);
}
function renderResults() {
  if (!C) return;
  const words = norm($('q').value.trim()).split(/\s+/).filter(Boolean), out = $('results');
  if (!words.length) { out.innerHTML = '<li class="empty">Escribe un producto para ver sus precios en tus supermercados.</li>'; return; }
  const S = new Set($('allstores').checked ? C.stores.map(s => s.id) : sel()), res = [];
  for (let i = 0; i < C.p.length && res.length < 60; i++) if (S.has(C.p[i][0]) && !dead(i) && words.every(w => M.text(i).includes(w))) res.push(i);
  res.sort((a, b) => (C.p[a][5] ?? C.p[a][4]) - (C.p[b][5] ?? C.p[b][4]));
  const gen = M.suggest($('q').value, 2).map(({g}) => { const o = M.options(g, g.d || 1, sel())[0], k = 'g:' + g.i;
    return `<li class="gc"><span class="em" aria-hidden="true">${esc(g.e)}</span><div><b>${esc(g.n)}</b><small>Cualquier marca${o ? ` · ${esc(M.amount(g, g.d || 1))} por ${eur(o.cost)} en ${esc(STORE[o.s].name)}` : ''}</small></div><button class="btn" data-addg="${esc(k)}">+ Lista${st.list[k] ? ' ✓' : ''}</button></li>`; }).join('');
  out.innerHTML = gen + (res.length ? res.slice(0, 40).map(i => {
    const p = P(i); let h = `<li>${resultRow(p)}`;
    if (openCmp === i) {
      const ss = same(i).map(P), as = alt(i).map(P);
      const mn = Math.min(p.price, ...ss.map(x => x.price), ...as.map(x => x.price));
      h += `<div class="cmp">${ss.length ? '<h3>El mismo producto en otras cadenas</h3>' + ss.map(x => resultRow(x, 1).replace(eur(x.price), x.price === mn ? `<span class="cheap">${eur(x.price)}</span>` : eur(x.price))).join('') : ''}${as.length ? '<h3>Alternativas parecidas</h3>' + as.map(x => resultRow(x, 1)).join('') : ''}${!ss.length && !as.length ? '<p class="mute">Aún no hemos encontrado equivalentes.</p>' : ''}</div>`;
    }
    return h + '</li>';
  }).join('') : '<li class="empty">Sin resultados en tus súpers. Prueba con otras palabras o marca la casilla de arriba.</li>');
}
function renderOffers() {
  const S = sel().length ? sel() : C.stores.filter(s => s.available).map(s => s.id);
  const f = st.offStore && S.includes(st.offStore) ? [st.offStore] : S, words = norm($('oq').value.trim()).split(/\s+/).filter(Boolean);
  $('ofs').innerHTML = [`<button data-ofs="" aria-pressed="${f.length === S.length}">Todos</button>`, ...S.map(id => `<button data-ofs="${esc(id)}" aria-pressed="${f.length === 1 && f[0] === id}" style="--c:${(STYLE[id] || ['#555'])[0]}">${esc(STORE[id].name)}</button>`)].join('');
  const F = new Set(f), list = [];
  for (let i = 0; i < C.p.length; i++) {
    if (!F.has(C.p[i][0]) || dead(i) || (words.length && !words.every(w => M.text(i).includes(w)))) continue;
    const p = P(i), o = offerOf(p); if (o) list.push([o.pct, p]);
  }
  list.sort((a, b) => b[0] - a[0] || a[1].price - b[1].price);
  const fl = (C.meta.flyers || []).filter(x => F.has(x.store) && x.to >= TODAY);
  $('flyers').innerHTML = fl.map(x => `<a class="flyer" style="--c:${(STYLE[x.store] || ['#555'])[0]}" href="${esc(x.url)}" target="_blank" rel="noopener"><strong>${esc(STORE[x.store].name)} · ${esc(x.title)}</strong><span>${x.n} ofertas hasta el ${day(x.to)} · ${esc(x.area)}</span>${x.note ? `<span class="fn">${esc(x.note)}</span>` : ''}<em>Ver el folleto original</em></a>`).join('');
  $('offers').innerHTML = list.length ? list.slice(0, 60).map(([, p]) => {
    const fav = st.fav.includes(p.key), q = st.list[p.key] || 0;
    return `<div class="prod deal${q ? ' in' : ''}">${img(p)}<strong>${esc(p.name)}</strong>${storeChip(p.store)}<span class="pr"><b>${eur(p.price)}</b>${p.prev && p.prev > p.price ? ` <s>${eur(p.prev)}</s>` : ''}</span>${p.promo && !parsePromo(p.promo) && !/rebajado/i.test(p.promo) ? `<small class="mute">${esc(p.promo)}</small>` : ''}<small class="mute">${esc([fsize(p), p.size !== 1 ? ppu(p) : ''].filter(Boolean).join(' · '))}</small>${flag(p)}<div class="ra"><button data-fav="${esc(p.key)}" aria-pressed="${fav}" aria-label="${fav ? 'Quitar del armario' : 'Guardar en el armario'}">${fav ? '★' : '☆'}</button><button data-add="${esc(p.key)}">+ Lista${q ? ' (' + q + ')' : ''}</button></div></div>`;
  }).join('') : '<p class="empty">Hoy no hay ofertas ni bajadas de precio en estos súpers. Aquí verás las promociones (3x2, 2ª unidad…) y los productos que han bajado de precio respecto a días anteriores. Se actualiza cada mañana.</p>';
  $('offn').textContent = list.length ? `${list.length.toLocaleString('es-ES')} productos en oferta` : '';
}
/* ---------- lista ---------- */
const isGen = k => /^[gt]:/.test(k);
const entries = () => Object.entries(st.list).filter(([, q]) => q > 0);
const nameOf = k => (isGen(k) ? M.generic(k)?.n : byKey(k)?.name) || st.names[k] || 'Producto retirado';
const join = a => a.length > 1 ? a.slice(0, -1).join(', ') + ' y ' + a[a.length - 1] : a[0] || '';
const nst = n => n + (n > 1 ? ' súpers' : ' súper');
const npr = n => n + (n > 1 ? ' productos' : ' producto');
const sname = s => esc(STORE[s].name);
const color = s => (STYLE[s] || ['#555'])[0];
const G_QUICK = ['leche-entera', 'huevos', 'barra-de-pan', 'arroz', 'macarrones', 'aceite-de-oliva-virgen-extra', 'tomate-frito', 'atun-en-aceite', 'yogur-natural', 'platanos', 'tomates', 'patatas', 'pechuga-de-pollo', 'jamon-cocido', 'cafe-molido', 'papel-higienico'];
const EXAMPLE = '2 leche entera, huevos, barra de pan, arroz, macarrones, aceite de oliva virgen extra, tomate frito, atún en aceite, yogur natural, queso rallado, jamón cocido, pechuga de pollo, plátanos, tomates, patatas, cebollas, café molido, agua mineral, papel higiénico, detergente';
/* el genérico de un producto; si está en varios (huevos, huevos camperos), el más concreto */
const genOf = i => M.all().filter(g => g.at.has(i)).sort((a, b) => a.p.length - b.p.length)[0];
/* un producto de la lista con lo más barato de cada súper */
function entry([k, n], stores = sel()) {
  const g = isGen(k) ? M.generic(k) : null; let opts = [];
  if (g) opts = M.options(g, n, stores, st.no[k]);
  else if (KEY.has(k)) {
    const i = KEY.get(k), any = st.maxSave && !st.lock[k] ? genOf(i) : null;
    if (any) opts = M.options(any, n * any.z[any.at.get(i)] / any.q, stores);   // Máximo ahorro: cualquier marca, la misma cantidad
    const best = {}; for (const j of any ? [] : cands(i, st.maxSave, st.lock[k])) { const l = {...line(j, n), k: n}, b = best[l.s]; if (!b || l.cost < b.cost - 1e-9) best[l.s] = l; }
    if (!any) opts = Object.values(best).sort((a, b) => a.cost - b.cost);
  }
  return {k, n, g, opts, by: Object.fromEntries(opts.map(o => [o.s, o]))};
}
const amountOf = x => x.g ? M.amount(x.g, x.n) : x.n + (x.n > 1 ? ' uds' : ' ud');
/* que "250 g" no se parta en dos líneas */
const nb = t => t.replace(/(\d|×) (?=[\d×a-zA-Z])/g, '$1\u00a0');
const emojiOf = x => x.g.e || icon({name: x.g.n}) || '🛒';
/* lo que te llevas: "2 × 1 L" */
function pack(o) {
  if (o.w) return M.size(o.got, o.u);
  const one = !o.u ? fsize(P(o.i)) : o.u === 'env' ? '' : M.size(o.z, o.u);
  return o.k > 1 ? (one && one !== '1 ud' ? `${o.k} × ${one}` : o.k + ' uds') : one;
}
/* "0,96 €/L" */
const each = o => o.w ? `${eur(o.price)}/kg` : !o.u ? ppu(P(o.i)) : o.u === 'env' || (o.u === 'ud' && o.got <= 1) ? '' : `${eur(o.cost / o.got)}/${{kg: 'kg', l: 'L', ud: 'ud', lv: 'lavado'}[o.u]}`;
/* para comprar: el formato que hay que coger, si el nombre no lo dice ya */
function format(o) {
  if (o.w) return M.size(o.got, o.u) + ' al peso';
  const p = P(o.i), z = !o.u ? fsize(p) : o.u === 'env' ? '' : M.size(o.z, o.u), said = /\d\s?(g|gr|kg|l|ml|cl|uds?|unidades|rollos|dosis|lavados)\b/i.test(p.name);
  return o.k > 1 ? `${o.k} × ${z && !said ? z : 'ud'}`.replace(/^(\d+) × ud$/, '$1 uds') : said ? '' : z === '1 ud' ? '' : z;
}
function promoHint(o) {
  const p = o.promo; if (!p || o.w || p.t === 'pct') return '';
  const g = p.t === 'seg' ? 2 : p.n, r = o.k % g; if (!r) return '';
  const ex = g - r, dc = calc(o.price, p, o.k + ex) - o.cost; if (dc > ex * o.price * .75) return '';
  return `Si te llevas ${ex} más (${dc < .005 ? 'gratis' : '+' + eur(dc)}) completas la oferta ${plabel(p)}`;
}
/* parecidos para corregir de un toque: "leche" -> entera, semidesnatada, sin lactosa… */
const word1 = s => M.norm(s).split(/[^a-z]+/).filter(w => w.length > 2 && w !== 'para')[0] || '';
const fam = w => w.length > 4 ? w.replace(/(es|s)$/, '') : w;
function relatives(g) {
  const w = fam(word1(g.s?.find(x => !/\s/.test(x)) || g.n)), all = M.all().filter(x => x.i !== g.i && x.p.length && M.norm(x.n).split(/[^a-z]+/).some(y => fam(y) === w));
  const far = x => (x.g !== g.g ? 2 : 0) + (fam(word1(x.n)) !== w ? 1 : 0);
  return all.sort((a, b) => far(a) - far(b)).slice(0, 8);
}
/* el ahorro de cada producto, bien a la vista */
function pill(x) {
  const s = M.saving(x.opts); if (!s) return '';
  if (s.v < .1) return `<span class="sv eq">${s.v < .005 ? 'Cuesta igual' : 'Casi igual'}</span>`;
  return `<span class="sv">Ahorras${s.many ? ' hasta' : ''}<b>${eur(s.v)}</b>${s.per ? 'por ' + s.per : ''}</span>`;
}
/* lo que cuesta de más en cada súper */
function diff(o, j, best) {
  if (!j) return '<span class="cd ok">Más barato</span>';
  if (M.bigger(o, best)) return '<span class="cd">Trae más</span>';
  return o.cost - best.cost < .005 ? '<span class="cd ok">Igual</span>' : `<span class="cd up">+${eur(o.cost - best.cost)}</span>`;
}
/* una línea por súper, del más barato al más caro */
function prices(x) {
  const {k, opts} = x, best = opts[0], big = opts.some(o => M.bigger(o, best)), max = opts.length > 5 ? 4 : 5, rest = opts.slice(max);
  return `<ul class="cmpt" data-exp="${esc(k)}">${opts.slice(0, max).map((o, j) => `<li class="${o.cost - best.cost < .005 ? 'best' : ''}">${storeChip(o.s)}<small>${esc(nb(pack(o)))}${big && (!j || M.bigger(o, best)) ? `<br>${esc(each(o))}` : ''}</small><b>${eur(o.cost)}</b>${opts.length > 1 ? diff(o, j, best) : ''}</li>`).join('')}${rest.length ? `<li class="rest">y ${nst(rest.length)} más, desde ${eur(rest[0].cost)}</li>` : ''}</ul>`;
}
/* abierto: el producto de cada súper, con su foto, y cómo cambiarlo */
function detail(x) {
  const {k, g, opts} = x;
  let h = opts.map((o, j) => { const p = P(o.i), hi = promoHint(o);
    return `<div class="opt${o.cost - opts[0].cost < .005 ? ' best' : ''}">${img(p)}<div class="ot">${storeChip(o.s)}<strong>${esc(p.name)}</strong><small>${esc([nb(pack(o)), each(o)].filter(Boolean).join(' · '))}</small>${flag(p)}${p.promo && !parsePromo(p.promo) ? `<small>${esc(p.promo)}</small>` : ''}${hi ? `<small class="hint">${esc(hi)}</small>` : ''}${g ? `<button class="linkbtn" data-no="${esc(p.key)}" data-k="${esc(k)}">No es este</button>` : ''}</div><div class="op"><b>${eur(o.cost)}</b>${o.full - o.cost > .004 ? `<s>${eur(o.full)}</s>` : ''}${opts.length > 1 ? diff(o, j, opts[0]) : ''}</div></div>`; }).join('');
  if (st.no[k]?.length) h += `<p class="small"><button class="linkbtn" data-yes="${esc(k)}">Recuperar ${st.no[k].length > 1 ? `los ${st.no[k].length} productos descartados` : 'el producto descartado'}</button></p>`;
  const alt = g ? [...(g.base && g.base.i ? [[g.base, 'Cualquier marca: ' + g.base.n]] : []), ...(g.i ? relatives(g) : []).map(r => [r, r.n])] : [];
  if (!g && KEY.has(k)) { const r = genOf(KEY.get(k)); if (r) alt.push([r, 'Cualquier marca: ' + r.n]); }
  if (alt.length) h += `<p class="small mute">${g && !g.base ? '¿Querías otra cosa? Cámbialo por:' : 'Comparar con:'}</p><div class="chips sib">${alt.map(([r, t]) => `<button class="chip" data-swap="${esc(k)}" data-to="g:${esc(r.i)}">${esc(r.e)} ${esc(t)}</button>`).join('')}</div>`;
  if (!g && st.maxSave) h += `<label class="lock"><input type="checkbox" data-lock="${esc(k)}" ${st.lock[k] ? 'checked' : ''}> Solo esta marca, no me la cambies</label>`;
  return `<div class="det">${h}</div>`;
}
const TRASH = '<svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true"><path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
function itemCard(x) {
  const {k, n, g, opts} = x, A = sel(), p = g ? null : byKey(k), name = nameOf(k), open = openIt === k, low = g ? M.step(g, n, -1) <= 0 : n <= 1;
  let body;
  if (opts.length) {
    const no = A.filter(s => !x.by[s]).map(sname);
    body = (open ? detail(x) : prices(x)) + (opts.length === 1 && A.length > 1 ? `<p class="no">Solo tenemos su precio en ${sname(opts[0].s)}.</p>` : open && no.length ? `<p class="no">Sin precio en ${join(no)}.</p>` : '');
  } else {
    const there = g || p ? [...new Set((g ? g.p : [KEY.get(k), ...same(KEY.get(k))]).filter(i => !dead(i)).map(i => C.p[i][0]))].filter(s => !A.includes(s)) : [];
    body = `<p class="no">${!g && !p ? gone(k) : !A.length ? 'Elige tus súpers para ver sus precios' : there.length ? `No lo encontramos en tus súpers. Sí está en ${join(there.map(sname))}` : 'No lo encontramos. Prueba con otra palabra'}.</p>${open ? detail(x) : ''}`;
  }
  const more = g || opts.length ? `<button class="more" data-exp="${esc(k)}" aria-expanded="${open}">${open ? 'Cerrar' : opts.length ? 'Ver productos' : 'Cambiar'}<i class="chev" aria-hidden="true"></i></button>` : '';
  return `<li class="${open ? 'open' : ''}"><div class="ph"><span class="em" aria-hidden="true">${g ? emojiOf(x) : p ? img(p) : '🛒'}</span><strong>${esc(name)}</strong>${pill(x)}</div>${body}<div class="pf"><span class="qty"><button data-dec="${esc(k)}" aria-label="${low ? 'Quitar' : 'Menos'} ${esc(name)}">${low ? TRASH : '−'}</button><span>${esc(amountOf(x))}</span><button data-inc="${esc(k)}" aria-label="Más ${esc(name)}">+</button></span>${more}</div></li>`;
}
/* dónde empieza lo último que se está escribiendo (la coma de "1,5 l" no separa) */
const sugCut = t => Math.max(t.lastIndexOf('\n'), t.search(/,(?!\d)(?:[^,]|,(?=\d))*$/));
function renderSug() {
  const text = $('add').value, last = text.slice(sugCut(text) + 1), empty = !entries().length && !$('pick').open;   // con las secciones abiertas, sobran
  const chip = (g, n) => `<button type="button" class="chip" data-sug="g:${esc(g.i)}" data-n="${n}">${esc(g.e)} ${esc(g.n)}${n !== (g.d || 1) ? ' · ' + esc(M.amount(g, n)) : ''}</button>`;
  if (last.trim()) $('sug').innerHTML = M.suggest(last, 6).map(x => chip(x.g, x.n)).join('');
  else $('sug').innerHTML = empty ? '<small>O toca lo que te haga falta:</small>' + G_QUICK.map(id => M.generic('g:' + id)).filter(g => g?.p.length).map(g => chip(g, g.d || 1)).join('') : '';
}
/* las secciones, separadas por líneas: en el móvil los productos salen debajo de la que se toca; en el ordenador, al lado */
const WIDE = matchMedia('(min-width:860px)');
function renderPick() {
  const all = M.all().filter(g => g.p.length), gs = (C.grupos || []).map((n, i) => ({i, e: n.split(' ')[0], n: n.replace(/^\S+ /, ''), its: all.filter(g => g.g === i)})).filter(s => s.its.length), rows = Math.ceil(gs.length / 2);
  if (WIDE.matches && !gs.some(s => s.i === pickG)) pickG = gs[0]?.i;   // al lado siempre hay una abierta
  const has = g => !!st.list['g:' + g.i];
  $('aisles').style.setProperty('--n', rows);
  $('aisles').innerHTML = gs.map((s, j) => { const on = s.i === pickG, got = s.its.filter(has).length;
    return `<button type="button" class="aisle" data-pg="${s.i}" aria-expanded="${on}" style="--r:${j % rows + 1};--k:${Math.floor(j / rows) + 1}"><span class="em" aria-hidden="true">${esc(s.e)}</span><b>${esc(s.n)}</b>${got ? `<small aria-label="${got} en la lista">${got}</small>` : ''}<i class="chev" aria-hidden="true"></i></button>${on ? `<div class="aitems" role="group" aria-label="${esc(s.n)}"><h3>${esc(s.n)}</h3><div class="chips">${s.its.map(g => `<button type="button" class="chip" data-tog="g:${esc(g.i)}" aria-pressed="${has(g)}">${esc(g.e)} ${esc(g.n)}</button>`).join('')}</div></div>` : ''}`; }).join('');
}
/* que lo que se acaba de tocar no salte de sitio al repintar */
function hold(sel, fn) {
  const top = () => document.querySelector(sel)?.getBoundingClientRect().top, a = top(), focus = document.activeElement?.matches(sel); fn(); const b = top();
  if (focus) document.querySelector(sel)?.focus({preventScroll: true});
  if (a != null && b != null && Math.abs(b - a) > 1) window.scrollBy({top: b - a, behavior: 'instant'});
}
function renderList() {
  const xs = entries().map(e => entry(e)), A = sel(), many = xs.length > 0, part = A.filter(s => !C.meta.stores[s]?.n);
  $('lh').innerHTML = many ? `Mi lista <small>${npr(xs.length)}</small>` : '¿Qué necesitas comprar?';
  $('cmpin').innerHTML = !A.length ? 'Todavía no has elegido súpers. <a href="#supers">Elegir mis súpers</a>' : A.length < 2 ? `Solo miramos ${sname(A[0])}. <a href="#supers">Añade otro súper</a> para ver cuánto ahorras.` : many ? `Comparamos ${nst(A.length)}. <a href="#supers">Cambiar</a>${part.length ? `<br>De ${join(part.map(sname))} solo tenemos sus ofertas.` : ''}` : '';
  $('items').innerHTML = many ? xs.map(itemCard).join('') : '<li class="empty"><button class="btn" id="demo">Probar con una lista de ejemplo</button></li>';
  const spec = xs.some(x => !x.g);
  $('sw').hidden = !spec; $('maxsave').checked = st.maxSave; $('sw').classList.toggle('on', st.maxSave);
  $('swtxt').textContent = st.maxSave ? 'Activo: comparamos tus productos de marca con los de cualquier marca.' : 'Compara tus productos de marca con los de cualquier otra marca.';
  $('lact').hidden = !many;
  renderSug(); if ($('pick').open) renderPick();
  return xs;
}

/* ---------- dónde comprar ---------- */
/* las maneras de hacer la compra: repartida en 2 o 3 súpers o toda en uno. La primera es la que recomendamos */
function waysOf(xs, A) {
  const plan = M.plan(xs, A, 1, 3); if (!plan.list.length) return {plan, ways: []};
  const ways = plan.list.map((c, i) => ({...c, id: c.stores.join('+'), rec: i === plan.rec}));
  for (const s of plan.single) if (s.has && !ways.some(w => w.id === s.s)) ways.push({n: 1, id: s.s, stores: [s.s], tot: s.tot, miss: s.miss, save: 0, asg: xs.filter(x => x.by[s.s]).map(x => ({k: x.k, s: s.s, o: x.by[s.s]}))});
  ways.sort((a, b) => !!b.rec - !!a.rec || a.miss.length - b.miss.length || a.tot - b.tot);
  return {plan, ways, one: plan.list[0].n === 1 ? plan.list[0] : null};
}
function renderBuy(xs) {
  const t = $('buy'), bar = $('lbar'), A = sel(); bar.hidden = true;
  if (!xs.length) { t.innerHTML = '<p class="empty">Primero escribe tu lista y aquí te diremos qué comprar en cada súper para pagar menos.</p><a class="btn dark" href="#lista">Hacer mi lista</a>'; return; }
  if (!A.length) { t.innerHTML = '<p class="empty">Elige los súpers que te pillan bien y te diremos dónde comprar cada cosa.</p><a class="btn dark" href="#supers">Elegir mis súpers</a>'; return; }
  const {plan, ways, one} = waysOf(xs, A), by = new Map(xs.map(x => [x.k, x])), names = ks => join(ks.map(k => esc(nameOf(k))));
  if (!ways.length) { t.innerHTML = `<div class="warn">No tenemos precio de estos productos en ${join(A.map(sname))}. <a href="#supers">Añade otro súper</a></div>`; return; }
  const rec = ways[0], cur = ways.find(w => w.id === st.opt) || rec, all = one && !one.miss.length, ref = one?.stores[0];
  /* el resumen: cuánto ahorras y frente a qué */
  const next = cur.n === 1 && !cur.miss.length ? ways.filter(w => w.n === 1 && !w.miss.length && w.tot > cur.tot + .004)[0] : null, gain = cur.n > 1 ? cur.save : next ? next.tot - cur.tot : 0;
  let h = `<div class="hero">${gain > .004 ? `<p>Ahorras</p><strong>${eur(gain)}</strong><p>${cur.n > 1 && all ? `Pagas <b>${eur(cur.tot)}</b> en vez de ${eur(one.tot)}, que es lo que cuesta todo en ${sname(ref)}` : cur.n > 1 ? `frente a comprarlo en ${sname(ref)}. En total pagas <b>${eur(cur.tot)}</b>` : `Todo en ${sname(cur.stores[0])} te cuesta <b>${eur(cur.tot)}</b>. En ${sname(next.stores[0])}, ${eur(next.tot)}`}</p>`
    : `<p>${cur.n > 1 ? 'En ' + nst(cur.n) + ' pagas' : `Todo en ${sname(cur.stores[0])}`}</p><strong>${eur(cur.tot)}</strong>${A.length < 2 ? '<p>Añade otro súper y te diremos cuánto puedes ahorrar. <a href="#supers">Añadir súper</a></p>' : ''}`}</div>`;
  /* elegir cómo comprar */
  if (ways.length > 1) {
    const row = w => { const d = w.tot - rec.tot;
      return `<button class="way" data-way="${esc(w.id)}" aria-pressed="${w === cur}"><i aria-hidden="true"></i><span class="wn${w.n > 1 ? ' var' : ''}"><b>${w.n > 1 ? 'En ' + nst(w.n) : 'Todo en'}</b> <span>${w.stores.map(storeChip).join(' ')}</span></span><span class="wp"><b>${eur(w.tot)}</b><small class="${w.rec ? 'ok' : !w.miss.length && d > .004 ? 'up' : ''}">${w.miss.length ? `le ${w.miss.length > 1 ? 'faltan' : 'falta'} ${w.miss.length}` : w.rec ? 'Recomendado' : d > .004 ? '+' + eur(d) : d < -.004 ? eur(-d) + ' menos' : 'Igual'}</small></span></button>`; };
    const top = ways.slice(0, 4), more = ways.slice(4); if (more.includes(cur)) top.push(...more.splice(more.indexOf(cur), 1));
    h += `<h2>Elige cómo comprar</h2><div class="ways">${top.map(row).join('')}${more.length ? `<details><summary>Ver ${more.length > 1 ? `las otras ${more.length} opciones` : 'otra opción'}</summary>${more.map(row).join('')}</details>` : ''}</div>`;
  }
  if (cur.miss.length) h += `<div class="warn">No está en ${cur.n > 1 ? 'estos súpers' : sname(cur.stores[0])}: ${names(cur.miss)}.</div>`;
  if (plan.none.length) h += `<div class="warn">Sin precio en tus súpers: ${names(plan.none)}.</div>`;
  /* qué coger en cada súper; en el segundo, cuánto costaría cada cosa en el súper de referencia */
  const order = k => { const g = by.get(k).g; return g ? g.g ?? 90 : 91; };
  const groups = cur.stores.map(s => { const it = cur.asg.filter(a => a.s === s).map(a => ({...a, was: cur.n > 1 && ref && s !== ref ? by.get(a.k).by[ref] : null})).sort((a, b) => order(a.k) - order(b.k));
    return {s, it, sub: it.reduce((t, x) => t + x.o.cost, 0), less: it.reduce((t, x) => t + (x.was ? x.was.cost - x.o.cost : 0), 0)}; }).filter(g => g.it.length).sort((a, b) => b.sub - a.sub);
  h += `<h2>${cur.n > 1 ? 'Qué comprar en cada súper' : 'Tu compra'}</h2><div class="shops">` + groups.map(g => `<section class="shop" style="--c:${color(g.s)}"><header>${storeChip(g.s)}<small>${npr(g.it.length)}</small><b>${eur(g.sub)}</b></header>${g.less > .004 ? `<p class="less">Aquí ahorras <b>${eur(g.less)}</b> frente a ${sname(ref)}</p>` : ''}${g.it.map(({k, o, was}) => {
    const p = P(o.i), hi = promoHint(o), done = !!st.done[k], d = was ? was.cost - o.cost : 0;
    return `<label class="ln${done ? ' done' : ''}"><input type="checkbox" data-done="${esc(k)}" ${done ? 'checked' : ''}><span><b>${esc(nameOf(k))}</b><small>${esc(nb([p.name, format(o)].filter(Boolean).join(' · ')))}${o.promo && !hi ? `<span class="tag">${plabel(o.promo)}</span>` : ''}</small>${hi ? `<small class="hint">${esc(hi)}</small>` : ''}${was ? `<small class="was2">En ${sname(ref)}: ${eur(was.cost)}${was.got && Math.abs(was.got / o.got - 1) > .1 ? ` (${esc(nb(pack(was)))})` : ''}</small>` : ''}</span><span class="p">${o.full - o.cost > .004 ? `<s>${eur(o.full)}</s>` : ''}${eur(o.cost)}${d > .004 ? `<em>−${eur(d)}</em>` : d < -.004 ? `<em class="neg">+${eur(-d)}</em>` : ''}</span></label>`; }).join('')}</section>`).join('') + '</div>';
  t.innerHTML = h;
  const g2 = rec.n > 1 ? rec.save : 0;
  bar.innerHTML = `<span><b>${g2 > .004 ? `Ahorras ${eur(g2)}` : `Tu compra: ${eur(rec.tot)}`}</b><small>${rec.n > 1 ? `Pagas ${eur(rec.tot)} en ${nst(rec.n)}` : A.length > 1 ? `Lo mejor: todo en ${sname(rec.stores[0])}` : `en ${sname(rec.stores[0])}`}</small></span><strong>Dónde comprar</strong>`; bar.hidden = false;
  const worst = plan.single.filter(x => !x.miss.length).pop(); trackCalc(xs.length, worst ? Math.max(0, worst.tot - cur.tot) : 0);
}
function render() { if (!C) return; renderStatus(); renderStores(); renderShelf(); renderBuy(renderList()); if ($('v-buscar')?.hidden === false) renderResults(); if ($('v-ofertas')?.hidden === false) renderOffers(); save(); }

/* ---------- eventos ---------- */
let tt, undoFn = null;
function toast(m, undo) {
  const e = $('toast'); undoFn = undo || null;
  e.innerHTML = esc(m) + (undo ? ' <button id="undo">Deshacer</button>' : ''); e.classList.add('on'); clearTimeout(tt); tt = setTimeout(() => e.classList.remove('on'), undo ? 5000 : 1800);
}
const keepName = k => { const n = isGen(k) ? M.generic(k)?.n : byKey(k)?.name; if (n) st.names[k] = n; };
/* lo nuevo, arriba */
const addList = (k, n = 1) => { const q = Math.round(((st.list[k] || 0) + n) * 1e6) / 1e6; if (st.list[k]) st.list[k] = q; else st.list = {[k]: q, ...st.list}; delete st.done[k]; keepName(k); };
function dropItem(k) {
  const old = {...st.list}, no = st.no[k]; delete st.list[k]; delete st.done[k]; delete st.no[k]; if (openIt === k) openIt = null;
  toast(`${nameOf(k)} fuera de la lista`, () => { st.list = old; if (no) st.no[k] = no; });
}
/* cambia un producto por otro sin moverlo de sitio */
function swapItem(k, to) {
  const x = entry([k, st.list[k]]), g = M.generic(to), i = KEY.get(k);
  const got = x.g ? x.g.u === g.u ? x.g.q * x.n : 0 : i != null && g.at.has(i) ? g.z[g.at.get(i)] * x.n : 0;   // la misma cantidad, si se puede comparar
  const n = got ? Math.max(1, Math.round(got / g.q)) : g.d || 1, out = {};
  for (const [a, q] of Object.entries(st.list)) if (a === k) out[to] = (st.list[to] && to !== k ? st.list[to] : 0) + n; else if (a !== to) out[a] = q;
  st.list = out; delete st.no[k]; delete st.done[k]; keepName(to); openIt = to;
}
function addText(text, extra) {
  const r = [...M.parse(text), ...(extra ? [extra] : [])], wide = r.find(x => x.wide), its = r.filter(x => x.k), bad = its.filter(x => x.unknown);
  if (!r.length) return;
  its.slice().reverse().forEach(x => addList(x.k, x.n));
  $('add').value = ''; grow();
  if (its.length) track('lista/anadir', 'Añadir a la lista');
  if (wide) { const gi = C.grupos.findIndex(x => x.startsWith(wide.wide)); if (gi >= 0) { pickG = gi; $('pick').open = true; } }
  render();
  toast(bad.length ? `No encontramos «${nameOf(bad[0].k)}», pero queda apuntado` : wide ? `Elige en «${C.grupos[pickG]?.replace(/^\S+ /, '')}» lo que necesitas` : its.length === 1 ? `${nameOf(its[0].k)}: ${amountOf(entry([its[0].k, st.list[its[0].k]], []))}` : `${its.length} productos añadidos`);
  if (wide) setTimeout(() => (WIDE.matches ? $('pick') : document.querySelector('.aisle[aria-expanded=true]'))?.scrollIntoView({behavior: 'smooth', block: 'start'}), 60);
}
const grow = () => { const t = $('add'); t.style.height = ''; if (t.value) t.style.height = Math.max(50, Math.min(t.scrollHeight + 4, 220)) + 'px'; };
$('addform')?.addEventListener('submit', e => { e.preventDefault(); if (C) addText($('add').value); });
$('add')?.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (C) addText($('add').value); } });
$('add')?.addEventListener('beforeinput', e => { if (/^insert(LineBreak|Paragraph)$/.test(e.inputType)) { e.preventDefault(); if (C) addText($('add').value); } });
$('add')?.addEventListener('input', () => { grow(); if (C) renderSug(); });
WIDE.addEventListener?.('change', () => { if (C && $('pick').open) renderPick(); });
$('pick')?.addEventListener('toggle', () => { if (!C) return; renderSug(); if (!$('pick').open) return; renderPick(); if ($('pick').getBoundingClientRect().top < 60) $('pick').scrollIntoView({block: 'start'}); });
document.addEventListener('click', e => {
  if (!e.target.closest('#menu')) $('menu').open = false; else if (e.target.closest('a,.mbox button')) $('menu').open = false;
  const b = e.target.closest('button,[data-exp]'); if (!b || !C && !b.dataset.openFb) return; const d = b.dataset;
  if (d.openFb) { openFeedback(); return; }
  if (d.tap) { addList(d.tap); toast(`${byKey(d.tap)?.name} · ${st.list[d.tap]} en la lista`); }
  else if (d.fav) { const i = st.fav.indexOf(d.fav); if (i < 0) { st.fav.push(d.fav); keepName(d.fav); toast('Guardado en tu armario'); track('armario/guardar', 'Guardar en armario'); } else st.fav.splice(i, 1); }
  else if (d.add) { addList(d.add); toast('Añadido a la lista'); track('lista/anadir', 'Añadir a la lista'); }
  else if (d.cmp) { openCmp = openCmp === +d.cmp ? null : +d.cmp; renderResults(); return; }
  else if (d.unfav) st.fav = st.fav.filter(x => x !== d.unfav);
  else if (d.sug) { const t = $('add').value, c = sugCut(t); addText(c > 0 ? t.slice(0, c) : '', {k: d.sug, n: +d.n}); return; }
  else if (d.addg) { addList(d.addg, M.generic(d.addg)?.d || 1); toast(`${nameOf(d.addg)} en la lista`); track('lista/anadir', 'Añadir a la lista'); }
  else if (d.pg) { hold(`[data-pg="${d.pg}"]`, () => { pickG = pickG === +d.pg && !WIDE.matches ? null : +d.pg; renderPick(); }); return; }
  else if (d.tog) { hold(`[data-tog="${d.tog}"]`, () => { if (st.list[d.tog]) dropItem(d.tog); else { addList(d.tog, M.generic(d.tog).d || 1); toast(`${nameOf(d.tog)} en la lista`); track('lista/anadir', 'Añadir a la lista'); } render(); }); return; }
  else if (d.exp) openIt = openIt === d.exp ? null : d.exp;
  else if (d.inc) { const g = isGen(d.inc) && M.generic(d.inc); st.list[d.inc] = g ? M.step(g, st.list[d.inc], 1) : (st.list[d.inc] || 0) + 1; }
  else if (d.dec) { const g = isGen(d.dec) && M.generic(d.dec), n = g ? M.step(g, st.list[d.dec], -1) : st.list[d.dec] - 1; if (n > 0) st.list[d.dec] = n; else dropItem(d.dec); }
  else if (d.no) { (st.no[d.k] ||= []).push(d.no); toast('Vale, buscamos el siguiente más barato'); track('lista/no-es-este', 'No es este'); }
  else if (d.yes) delete st.no[d.yes];
  else if (d.swap) swapItem(d.swap, d.to);
  else if (d.way) { st.opt = d.way; track(`comprar/${d.way.split('+').length}-supers`, 'Elegir cómo comprar'); }
  else if (d.ofs != null) { st.offStore = d.ofs; track('ofertas/filtro', 'Filtro de ofertas'); }
  else if (b.id === 'undo') { undoFn?.(); undoFn = null; $('toast').classList.remove('on'); }
  else if (b.id === 'demo') { track('lista/ejemplo', 'Lista de ejemplo'); addText(EXAMPLE); return; }
  else if (b.id === 'lbar') { location.hash = 'comprar'; return; }
  else if (b.id === 'editbtn') editing = !editing;
  else if (b.id === 'clear') { const old = st.list, no = st.no; st.list = {}; st.no = {}; st.done = {}; openIt = null; toast('Lista vacía', () => { st.list = old; st.no = no; }); }
  else return;
  render();
});
document.addEventListener('change', e => {
  const t = e.target;
  if (t.dataset.store) { trackStores(); $('news').hidden = true; st.stores = t.checked ? [...new Set([...st.stores, t.dataset.store])] : st.stores.filter(s => s !== t.dataset.store); st.opt = null; }
  else if (t.dataset.done) { const k = t.dataset.done; if (t.checked) st.done[k] = 1; else delete st.done[k]; t.closest('.ln').classList.toggle('done', t.checked); save(); return; }
  else if (t.dataset.lock) { st.lock[t.dataset.lock] = t.checked; }
  else if (t.id === 'maxsave') { st.maxSave = t.checked; track('maximo-ahorro/' + (t.checked ? 'on' : 'off'), 'Máximo ahorro'); }
  else if (t.id === 'allstores') { renderResults(); return; }
  else return;
  render();
});
$('oq')?.addEventListener('input', debounce(() => renderOffers(), 150));
let qt; $('q')?.addEventListener('input', () => { clearTimeout(qt); qt = setTimeout(() => { openCmp = null; renderResults(); }, 150); trackSearch(norm($('q').value.trim())); });

const VIEWS = ['supers', 'lista', 'comprar', 'ofertas', 'buscar', 'armario'];
function route() {
  let v = location.hash.slice(1); if (!VIEWS.includes(v)) v = C && !sel().length ? 'supers' : 'lista';
  document.body.dataset.v = v;
  for (const k of VIEWS) { const sec = $('v-' + k), a = $('t-' + k); if (sec) sec.hidden = k !== v; if (a) k === v ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'); }
  if (v === 'ofertas') renderOffers();
  if (v === 'buscar') { renderResults(); setTimeout(() => $('q').focus(), 50); }
  track('/' + v, document.title + ' · ' + v, false);
  window.scrollTo(0, 0);
}
window.addEventListener('hashchange', route);

/* ---------- opinión ---------- */
function openFeedback() { const d = $('fb'); if (d.showModal) d.showModal(); else d.setAttribute('open', ''); track('opinion/abrir', 'Abrir opinión'); }
$('fbform')?.addEventListener('submit', e => {
  if (e.submitter && e.submitter.value !== 'send') return;
  const r = (new FormData(e.target).get('r')) || '', text = $('fbtext').value.trim(), mail = $('fbmail').value.trim();
  if (!r && !text) { e.preventDefault(); toast('Elige una puntuación o escribe algo'); return; }
  if (r) track('opinion/' + r + '-estrellas', 'Valoración');
  const body = {valoracion: r, mensaje: text, email: mail, supers: sel().join(', '), productos_lista: Object.keys(st.list).length, fecha: new Date().toISOString()};
  if (CFG.feedbackEndpoint) {
    fetch(CFG.feedbackEndpoint, {method: 'POST', headers: {'Content-Type': 'application/json', Accept: 'application/json'}, body: JSON.stringify(body)})
      .then(x => toast(x.ok ? '¡Gracias por tu opinión!' : 'No se ha podido enviar. Inténtalo más tarde.'))
      .catch(() => toast('No se ha podido enviar. Inténtalo más tarde.'));
  } else if (text && CFG.owner?.email) {
    location.href = `mailto:${encodeURIComponent(CFG.owner.email)}?subject=${encodeURIComponent('Opinión sobre Cesta al mínimo (' + (r || '-') + '/5)')}&body=${encodeURIComponent(text)}`;
  } else toast('¡Gracias por tu opinión!');
  $('fbtext').value = ''; e.target.reset();
});
try { if (matchMedia('(display-mode: standalone)').matches && !sessionStorage.getItem('gc-app')) { sessionStorage.setItem('gc-app', '1'); track('app/instalada', 'Abierta como app'); } } catch (e) {}

/* Los productos de Condis se guardaban por su nombre; ahora, por su número */
function migrate() {
  st.names ||= {}; st.no ||= {}; st.done ||= {}; if (typeof st.opt !== 'string') st.opt = null; delete st.pen;
  const old = [...new Set([...st.fav, ...Object.keys(st.list)])].filter(k => k.startsWith('condis:') && !KEY.has(k));
  if (old.length) {
    const by = new Map(); C.p.forEach((r, i) => { if (r[0] === 'condis') by.set(norm(r[2]), 'condis:' + r[1]); });
    for (const k of old) { const n = by.get(norm(k.slice(7))); if (!n) continue; st.fav = [...new Set(st.fav.map(x => x === k ? n : x))]; if (st.list[k]) { st.list[n] = (st.list[n] || 0) + st.list[k]; delete st.list[k]; } }
  }
  [...st.fav, ...Object.keys(st.list)].forEach(keepName);
  const on = C.stores.filter(s => s.available).map(s => s.id), fresh = st.known && sel().length ? on.filter(s => !st.known.includes(s)) : [];
  if (!st.known && st.stores.length) fresh.push(...on.filter(s => ['consum', 'caprabo', 'bonpreu'].includes(s) && !st.stores.includes(s)));
  st.known = on;
  if (fresh.length) { $('news').innerHTML = `<b>Novedad:</b> ya puedes comparar también ${fresh.map(s => esc(STORE[s].name)).join(', ').replace(/, ([^,]*)$/, ' y $1')}. <a href="#supers">Añadir a mis súpers</a>`; $('news').hidden = false; }
}

fetch('data/catalog.json', {cache: 'no-cache'}).then(r => r.ok ? r.json() : Promise.reject(r.status)).then(data => {
  C = data; M.init(C, TODAY); STORE = Object.fromEntries(C.stores.map(s => [s.id, s]));
  C.p.forEach((r, i) => { if (!dead(i)) KEY.set(r[0] + ':' + r[1], i); });
  migrate();
  st.stores = st.stores.filter(s => STORE[s]);
  render(); route();
}).catch(err => { $('load').textContent = 'No se han podido cargar los precios. Inténtalo de nuevo más tarde.'; $('load').hidden = false; console.error(err); });

if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js', {updateViaCache: 'none'}).then(r => r.update()).catch(() => {});
}
