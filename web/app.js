/* Cesta al mínimo: web estática que lee data/catalog.json (generado cada día por GitHub Actions). El cálculo está en motor.js. */
{
const M = Motor, {norm, parsePromo, calc, line, dead} = Motor;
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const eur = v => (v ?? 0).toLocaleString('es-ES', {style: 'currency', currency: 'EUR'});
const UNIT = {kg: 'kg', l: 'L', ud: 'ud'};

let C = null, KEY = new Map(), STORE = {}, SEARCH = [];
/* list: {clave: cantidad}. La clave es "g:leche-entera" (genérico, sin marca), "t:coca cola" (texto libre) o "mercadona:4240" (un producto concreto) */
let st = {stores: [], fav: [], list: {}, lock: {}, names: {}, no: {}, done: {}, opt: null, pen: 1, maxSave: false};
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
  const [c, t] = STYLE[id] || ['#555', '#fff'], logo = (CFG.logos || {})[id], name = STORE[id]?.name || id;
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
  [/\b(nuez|nueces|almendra|pistacho|cacahuete|pipas|anacardo|fruto)/, '🥜'], [/aceituna/, '🫒'], [/aceite/, '🫒'], [/arroz/, '🍚'], [/\b(pasta|macarron|tortellini|canelon|penne|rigatoni|tagliatelle|espagueti|fideo)/, '🍝'], [/\b(caldo|sopa|crema)/, '🍲'], [/huevo/, '🥚'],
  [/naranja|mandarina/, '🍊'], [/pina/, '🍍'], [/mango/, '🥭'], [/aguacate/, '🥑'], [/uva/, '🍇'], [/manzana/, '🍎'], [/platano|banana/, '🍌'], [/fresa|freson|arandano|frambuesa/, '🍓'], [/tomate/, '🍅'], [/cebolla/, '🧅'], [/patata/, '🥔'], [/\b(lechuga|ensalada|menestra|guisante|esparrago|verdura|alcachofa|escarola|cardo|judia)/, '🥬'], [/seta|champinon/, '🍄'],
  [/\bagua/, '💧'], [/refresco|tonica|cola|zumo|nectar|bebida/, '🥤'], [/panal/, '👶'], [/papel|servilleta/, '🧻'], [/detergente|suavizante|limpiador|lavavajillas|lejia/, '🧼'], [/champu|gel|desodorante|jabon|colonia|perfume/, '🧴'], [/cepillo|dentifric/, '🪥'], [/pila/, '🔋'], [/mayonesa|salsa|ketchup/, '🥫']];
const icon = p => { const n = norm(p.name); for (const [r, e] of ICONS) if (r.test(n)) return e; return ''; };
function img(p, cls = 'img') {
  const o = offerOf(p), burst = o ? `<b class="burst">${esc(o.label)}</b>` : '';
  const ic = icon(p), ph = ic ? `<span class="ic" aria-hidden="true">${ic}</span>` : `<svg viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" fill="#efeae0"/><path d="M10 16h20l-2 14H12z" fill="#c9bfae"/><path d="M15 16a5 5 0 0 1 10 0" stroke="#a89c86" stroke-width="2" fill="none"/></svg>`;
  return `<span class="${cls}">${burst}${p.img ? `<img src="${esc(p.img)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.outerHTML=this.parentNode.dataset.ph">` : ph}</span>`.replace(`class="${cls}"`, `class="${cls}" data-ph='${ph}'`);
}
const ppu = p => p.ppu ? `${eur(p.ppu)}/${UNIT[p.ref] || p.ref}` : '';

/* ---------- vistas ---------- */
function renderStatus() {
  const s = $('status');
  if (!C) return;
  const ups = Object.values(C.meta.stores).map(x => x.updated).sort().pop();
  s.className = 'status' + (C.meta.demo ? ' demo' : '');
  s.textContent = C.meta.demo ? 'Datos de ejemplo: precios inventados para probar la web' :
    C.p.length ? `${C.p.length.toLocaleString('es-ES')} productos · actualizado ${ups ? new Date(ups).toLocaleDateString('es-ES', {day: 'numeric', month: 'long'}) : ''}` : 'Aún no hay precios: se cargan tras la primera actualización diaria';
}
const count = id => { const m = C.meta.stores[id], f = v => v.toLocaleString('es-ES'); return [m.n ? f(m.n) + ' productos' : '', m.offers ? f(m.offers) + ' ofertas del folleto' : ''].filter(Boolean).join(' + '); };
function renderStores() {
  $('stores').innerHTML = [...C.stores].sort((a, b) => b.available - a.available).map(s => `<label class="st${s.available ? '' : ' off'}"><input type="checkbox" data-store="${esc(s.id)}" ${st.stores.includes(s.id) ? 'checked' : ''} ${s.available ? '' : 'disabled'}><span class="dot" style="--c:${(STYLE[s.id] || ['#555'])[0]}"></span><span><strong>${esc(s.name)}</strong><small>${s.available ? count(s.id) : 'Próximamente'}</small></span></label>`).join('');
  $('go-lista').toggleAttribute('hidden', !sel().length);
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
  for (let i = 0; i < SEARCH.length && res.length < 60; i++) if (S.has(C.p[i][0]) && !dead(i) && words.every(w => SEARCH[i].includes(w))) res.push(i);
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
    if (!F.has(C.p[i][0]) || dead(i) || (words.length && !words.every(w => SEARCH[i].includes(w)))) continue;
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
const G_QUICK = ['leche-entera', 'huevos', 'barra-de-pan', 'arroz', 'macarrones', 'aceite-de-oliva-virgen-extra', 'tomate-frito', 'atun-en-aceite', 'yogur-natural', 'platanos', 'tomates', 'patatas', 'pechuga-de-pollo', 'jamon-cocido', 'queso-en-lonchas', 'cafe-molido', 'agua-mineral', 'papel-higienico', 'detergente-para-lavadora', 'cebollas', 'carne-picada', 'manzanas', 'galletas-maria', 'lechuga', 'cerveza', 'gel-de-ducha', 'lentejas-secas', 'azucar', 'merluza', 'zanahorias'];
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
const emojiOf = x => x.g ? x.g.e || icon({name: x.g.n}) || '🛒' : '';
/* "2 × 1 L · 0,96 €/L" */
function packs(o) {
  const p = P(o.i); if (!o.u) return [`${o.k} × ${fsize(p) || '1 ud'}`, ppu(p)].filter(Boolean).join(' · ');
  if (o.w) return `${M.size(o.got, o.u)} al peso · ${eur(p.price)}/kg`;
  const one = o.u === 'env' ? '' : M.size(o.z, o.u), per = o.u === 'env' || (o.u === 'ud' && o.got <= 1) ? '' : `${eur(o.cost / o.got)}/${{kg: 'kg', l: 'L', ud: 'ud', lv: 'lavado'}[o.u]}`;
  return [o.k > 1 ? `${o.k} × ${one || 'ud'}` : one, per].filter(Boolean).join(' · ');
}
/* para el reparto: el formato que hay que coger, si el nombre no lo dice ya */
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
function detail(x) {
  const {k, g, opts} = x, A = sel(), no = A.filter(s => !x.by[s]), min = opts[0]?.cost;
  let h = opts.map((o, j) => { const p = P(o.i), hi = promoHint(o);
    return `<div class="opt${j ? '' : ' best'}">${img(p)}<div class="ot"><div>${storeChip(o.s)}${j ? '' : ' <em>Más barato</em>'}</div><strong>${esc(p.name)}</strong><small>${esc(packs(o))}</small>${flag(p)}${hi ? `<small class="hint">${esc(hi)}</small>` : ''}${g ? `<button class="linkbtn" data-no="${esc(p.key)}" data-k="${esc(k)}">No es este</button>` : ''}</div><div class="op"><b>${eur(o.cost)}</b>${o.full - o.cost > .004 ? `<s>${eur(o.full)}</s>` : ''}${j && o.cost - min > .004 ? `<small>+${eur(o.cost - min)}</small>` : ''}</div></div>`; }).join('');
  const nm = f => join(no.filter(s => f === !!C.meta.stores[s]?.n).map(s => esc(STORE[s].name))), a1 = nm(true), a2 = nm(false);
  if (no.length) h += `<p class="mute small">${a1 ? `No lo encontramos en ${a1}. ` : ''}${a2 ? `No está entre las ofertas de ${a2}, que es lo único que vemos de momento.` : ''}</p>`;
  if (st.no[k]?.length) h += `<p class="small"><button class="linkbtn" data-yes="${esc(k)}">Recuperar ${st.no[k].length > 1 ? `los ${st.no[k].length} productos descartados` : 'el producto descartado'}</button></p>`;
  const alt = g ? [...(g.base && g.base.i ? [[g.base, 'Cualquier marca: ' + g.base.n]] : []), ...(g.i ? relatives(g) : []).map(r => [r, r.n])] : [];
  if (!g && KEY.has(k)) { const r = genOf(KEY.get(k)); if (r) alt.push([r, 'Cualquier marca: ' + r.n]); }
  if (alt.length) h += `<div class="chips sib"><small class="mute">${g && !g.base ? '¿Querías otra cosa?' : 'Comparar'}</small>${alt.map(([r, t]) => `<button class="chip" data-swap="${esc(k)}" data-to="g:${esc(r.i)}">${esc(r.e)} ${esc(t)}</button>`).join('')}</div>`;
  if (!g && st.maxSave) h += `<label class="lock"><input type="checkbox" data-lock="${esc(k)}" ${st.lock[k] ? 'checked' : ''}> Solo esta marca, no me la cambies</label>`;
  return `<div class="det">${h}</div>`;
}
function itemRow(x) {
  const {k, n, g, opts} = x, p = g ? null : byKey(k), name = nameOf(k), open = openIt === k, best = opts[0], rest = opts.slice(1);
  let line2;
  if (best) line2 = `<span class="bp"><b>${eur(best.cost)}</b>${storeChip(best.s)}</span>${rest.length ? `<span class="rest">${rest.slice(0, 2).map(o => `${esc(STORE[o.s].name)} ${eur(o.cost)}`).join(' · ')}${rest.length > 2 ? ` · y ${rest.length - 2} más` : ''}</span>` : ''}`;
  else if (!g && !p) line2 = `<span class="rest solo">${gone(k)}</span>`;
  else {
    const there = !sel().length ? [] : [...new Set((g ? g.p : [KEY.get(k), ...same(KEY.get(k))]).filter(i => !dead(i)).map(i => C.p[i][0]))].filter(s => !sel().includes(s));
    line2 = `<span class="rest solo">${!sel().length ? 'Elige arriba tus súpers' : there.length ? `No está en tus súpers. Sí en ${there.map(s => esc(STORE[s].name)).join(', ')}` : 'Sin precio. Prueba con otra palabra'}</span>`;
  }
  const low = x.g ? M.step(g, n, -1) <= 0 : n <= 1;
  return `<li class="${open ? 'open' : ''}"><span class="em" aria-hidden="true">${g ? emojiOf(x) : p ? img(p) : '🛒'}</span><button class="nm" data-exp="${esc(k)}" aria-expanded="${open}">${esc(name)}<i class="chev" aria-hidden="true"></i></button>${line2}
<span class="qty"><button data-dec="${esc(k)}" aria-label="${low ? 'Quitar' : 'Menos'} ${esc(name)}">${low ? '×' : '−'}</button><span>${esc(amountOf(x))}</span><button data-inc="${esc(k)}" aria-label="Más ${esc(name)}">+</button></span>${open ? detail(x) : ''}</li>`;
}
/* dónde empieza lo último que se está escribiendo (la coma de "1,5 l" no separa) */
const sugCut = t => Math.max(t.lastIndexOf('\n'), t.search(/,(?!\d)(?:[^,]|,(?=\d))*$/));
function renderSug() {
  const text = $('add').value, last = text.slice(sugCut(text) + 1);
  const chip = (g, n) => `<button type="button" class="chip" data-sug="g:${esc(g.i)}" data-n="${n}">${esc(g.e)} ${esc(g.n)}${n !== (g.d || 1) ? ' · ' + esc(M.amount(g, n)) : ''}</button>`;
  $('sug').classList.toggle('scroll', !last.trim());
  if (last.trim()) { $('sug').innerHTML = M.suggest(last, 6).map(x => chip(x.g, x.n)).join(''); return; }
  $('sug').innerHTML = G_QUICK.filter(id => !st.list['g:' + id]).slice(0, 14).map(id => M.generic('g:' + id)).filter(Boolean).map(g => chip(g, g.d || 1)).join('');
}
function renderPick() {
  const gs = C.grupos || []; pickG ??= 0;
  $('pgroups').innerHTML = gs.map((n, i) => `<button type="button" class="chip" data-pg="${i}" aria-pressed="${i === pickG}">${esc(n)}</button>`).join('');
  $('pitems').innerHTML = M.all().filter(g => g.g === pickG && g.p.length).map(g => `<button type="button" class="chip" data-tog="g:${esc(g.i)}" aria-pressed="${!!st.list['g:' + g.i]}">${esc(g.e)} ${esc(g.n)}</button>`).join('');
}
function renderList() {
  const xs = entries().map(e => entry(e)), A = sel();
  $('lsub').hidden = !!xs.length; $('lsel').innerHTML = A.length ? A.map(storeChip).join('') : '<em>elige tus súpers</em>'; if (!A.length) $('where').open = true;
  $('lstores').innerHTML = C.stores.filter(s => s.available).map(s => `<button type="button" class="chip st1" data-ls="${esc(s.id)}" aria-pressed="${A.includes(s.id)}" style="--c:${(STYLE[s.id] || ['#555'])[0]}">${esc(s.name)}${C.meta.stores[s.id]?.n ? '' : ' <small>solo ofertas</small>'}</button>`).join('');
  $('items').innerHTML = xs.length ? xs.map(itemRow).join('') : `<li class="empty">Tu lista está vacía. Escribe arriba lo que necesitas, díctalo o pega una lista que ya tengas.<button class="btn" id="demo">Probar con una lista de ejemplo</button></li>`;
  const spec = xs.some(x => !x.g);
  $('sw').hidden = !spec; $('maxsave').checked = st.maxSave; $('sw').classList.toggle('on', st.maxSave);
  $('swtxt').textContent = st.maxSave ? 'Activo: tus productos con marca se comparan con los de cualquier marca.' : 'Tienes productos con marca. Actívalo para compararlos con los de cualquier otra marca.';
  $('lact').hidden = !xs.length;
  $('cnt').textContent = xs.length; $('cnt').hidden = !xs.length;
  renderSug(); if ($('pick').open) renderPick();
  return xs;
}
const join = a => a.length > 1 ? a.slice(0, -1).join(', ') + ' y ' + a[a.length - 1] : a[0] || '';
const nst = n => n + (n > 1 ? ' súpers' : ' súper');
function renderTicket(xs) {
  const t = $('ticket'), bar = $('lbar'), A = sel(); bar.hidden = true; $('adj').hidden = true; $('reparto').classList.toggle('vacio', !xs.length);
  if (!xs.length) { t.innerHTML = '<div class="meta">Dónde comprar cada cosa</div><div class="big">0,00 €</div><p class="meta">Añade productos y te diremos qué comprar en cada súper para pagar lo mínimo.</p>'; return; }
  if (!A.length) { t.innerHTML = '<div class="warn">Elige al menos un súper en «Comparar en».</div>'; return; }
  const plan = M.plan(xs, A, st.pen, 3), L = plan.list, by = new Map(xs.map(x => [x.k, x])), names = ks => join(ks.map(k => esc(nameOf(k))));
  if (!L.length) { t.innerHTML = `<div class="warn">No tenemos precio de estos productos en ${join(A.map(s => esc(STORE[s].name)))}. Prueba a añadir otro súper.</div>`; return; }
  const rec = L[plan.rec], cur = L.find(c => c.n === st.opt) || rec, ref = L[0];
  let h = `<div class="meta">${cur === rec ? 'Lo que más te conviene' : 'Comprando en ' + nst(cur.n)}</div><div class="big">${eur(cur.tot)}</div><div class="meta">en ${join(cur.stores.map(s => esc(STORE[s].name)))}</div>`;
  if (cur.save > .004) h += `<div class="save">Ahorras ${eur(cur.save)} frente a comprarlo todo en ${esc(STORE[ref.stores[0]].name)}</div>`;
  if (L.length > 1) h += `<div class="plans" role="group" aria-label="A cuántos súpers quieres ir">${L.map(c => `<button class="plan" aria-pressed="${c === cur}" data-plan="${c.n}"><small>${nst(c.n)}</small><b>${eur(c.tot)}</b><small>${c.miss.length ? `faltan ${c.miss.length}` : c.save > .004 ? '−' + eur(c.save) : esc(STORE[c.stores[0]].name)}</small>${c === rec ? '<em>Recomendado</em>' : ''}</button>`).join('')}</div>`;
  else if (A.length > 1 && !cur.miss.length) h += `<p class="meta">Con estos precios no ganas nada yendo a otro súper.</p>`;
  if (cur === rec && cur.n === 1 && L[1] && !cur.miss.length) h += `<p class="meta">Ir a ${nst(L[1].n)} solo te ahorraría ${eur(L[1].save)}.</p>`;
  if (cur.miss.length) h += `<div class="warn">No está en ${cur.n > 1 ? 'estos súpers' : esc(STORE[cur.stores[0]].name)}: ${names(cur.miss)}.</div>`;
  if (plan.none.length) h += `<div class="warn">Sin precio en tus súpers: ${names(plan.none)}.</div>`;
  const prom = cur.asg.reduce((a, x) => a + x.o.full - x.o.cost, 0);
  if (prom > .004) h += `<div class="meta">Las promociones aportan ${eur(prom)} de ahorro.</div>`;
  const order = k => { const g = by.get(k).g; return g ? g.g ?? 90 : 91; };
  const groups = cur.stores.map(s => ({s, it: cur.asg.filter(a => a.s === s).sort((a, b) => order(a.k) - order(b.k))})).filter(g => g.it.length).map(g => ({...g, sub: g.it.reduce((a, x) => a + x.o.cost, 0)})).sort((a, b) => b.sub - a.sub);
  for (const g of groups) {
    h += `<div class="store" style="--c:${(STYLE[g.s] || ['#555'])[0]}"><div class="sh"><span>${storeChip(g.s)} <small>${g.it.length} ${g.it.length > 1 ? 'productos' : 'producto'}</small></span><span>${eur(g.sub)}</span></div>`;
    for (const {k, o} of g.it) {
      const p = P(o.i), hi = promoHint(o), done = !!st.done[k];
      h += `<label class="ln${done ? ' done' : ''}"><input type="checkbox" data-done="${esc(k)}" ${done ? 'checked' : ''}><span><b>${esc(nameOf(k))}</b><small>${esc([p.name, format(o)].filter(Boolean).join(' · '))}${o.promo && !hi ? `<span class="tag">${plabel(o.promo)}</span>` : ''}</small>${hi ? `<small class="hint">${esc(hi)}</small>` : ''}</span><span class="p">${o.full - o.cost > .004 ? `<s>${eur(o.full)}</s>` : ''}${eur(o.cost)}</span></label>`;
    }
    h += '</div>';
  }
  if (A.length > 1) {
    const full = plan.single.filter(x => !x.miss.length), mx = Math.max(...full.map(x => x.tot), .01), N = xs.length - plan.none.length;
    h += '<div class="bars"><h3>Si lo compras todo en un solo súper</h3>' + plan.single.map(x => `<div class="bar${x.miss.length ? ' part' : ''}" style="--c:${(STYLE[x.s] || ['#555'])[0]}"><span>${storeChip(x.s)}</span><b>${x.has ? eur(x.tot) : '—'}</b><em>${!x.miss.length ? (plan.none.length ? `Tiene los ${N} que hemos encontrado` : 'Lo tiene todo') : x.has ? `Tiene ${x.has} de ${N}` + (C.meta.stores[x.s]?.n ? '' : ' (solo vemos sus ofertas)') : 'No tenemos ningún precio'}</em>${full.length > 1 && !x.miss.length ? `<i style="width:${(x.tot / mx * 100).toFixed(1)}%"></i>` : ''}</div>`).join('') + '</div>';
  }
  t.innerHTML = h; $('adj').hidden = L.length < 2; $('pen').value = st.pen; $('penv').textContent = eur(st.pen);
  bar.innerHTML = `<span><b>${eur(cur.tot)}</b><small>en ${nst(cur.n)}${cur.save > .004 ? ` · ahorras ${eur(cur.save)}` : ''}</small></span><strong>Ver reparto</strong>`; bar.hidden = false;
  const worst = plan.single.filter(x => !x.miss.length).pop(); trackCalc(xs.length, worst ? Math.max(0, worst.tot - cur.tot) : 0);
}
function render() { if (!C) return; renderStatus(); renderStores(); renderShelf(); renderTicket(renderList()); if ($('v-buscar')?.hidden === false) renderResults(); if ($('v-ofertas')?.hidden === false) renderOffers(); save(); }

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
  if (wide) { renderPick(); const g = $('pgroups'), b = g.querySelector('[aria-pressed=true]'); if (b) g.scrollLeft = b.offsetLeft - g.offsetLeft - 20; $('pick').scrollIntoView({behavior: 'smooth', block: 'start'}); }
}
const grow = () => { const t = $('add'); t.style.height = ''; if (t.value) t.style.height = Math.max(50, Math.min(t.scrollHeight + 4, 220)) + 'px'; };
$('addform')?.addEventListener('submit', e => { e.preventDefault(); if (C) addText($('add').value); });
$('add')?.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (C) addText($('add').value); } });
$('add')?.addEventListener('beforeinput', e => { if (/^insert(LineBreak|Paragraph)$/.test(e.inputType)) { e.preventDefault(); if (C) addText($('add').value); } });
$('add')?.addEventListener('input', () => { grow(); if (C) renderSug(); });
$('pick')?.addEventListener('toggle', () => { if (C && $('pick').open) renderPick(); });
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b || !C && !b.dataset.openFb) return; const d = b.dataset;
  if (d.openFb) { openFeedback(); return; }
  if (d.tap) { addList(d.tap); toast(`${byKey(d.tap)?.name} · ${st.list[d.tap]} en la lista`); }
  else if (d.fav) { const i = st.fav.indexOf(d.fav); if (i < 0) { st.fav.push(d.fav); keepName(d.fav); toast('Guardado en tu armario'); track('armario/guardar', 'Guardar en armario'); } else st.fav.splice(i, 1); }
  else if (d.add) { addList(d.add); toast('Añadido a la lista'); track('lista/anadir', 'Añadir a la lista'); }
  else if (d.cmp) { openCmp = openCmp === +d.cmp ? null : +d.cmp; renderResults(); return; }
  else if (d.unfav) st.fav = st.fav.filter(x => x !== d.unfav);
  else if (d.sug) { const t = $('add').value, c = sugCut(t); addText(c > 0 ? t.slice(0, c) : '', {k: d.sug, n: +d.n}); return; }
  else if (d.addg) { addList(d.addg, M.generic(d.addg)?.d || 1); toast(`${nameOf(d.addg)} en la lista`); track('lista/anadir', 'Añadir a la lista'); }
  else if (d.pg) { pickG = +d.pg; renderPick(); return; }
  else if (d.tog) { if (st.list[d.tog]) dropItem(d.tog); else { addList(d.tog, M.generic(d.tog).d || 1); toast(`${nameOf(d.tog)} en la lista`); track('lista/anadir', 'Añadir a la lista'); } }
  else if (d.ls) { trackStores(); $('news').hidden = true; st.stores = st.stores.includes(d.ls) ? st.stores.filter(s => s !== d.ls) : [...st.stores, d.ls]; st.opt = null; }
  else if (d.exp) openIt = openIt === d.exp ? null : d.exp;
  else if (d.inc) { const g = isGen(d.inc) && M.generic(d.inc); st.list[d.inc] = g ? M.step(g, st.list[d.inc], 1) : (st.list[d.inc] || 0) + 1; }
  else if (d.dec) { const g = isGen(d.dec) && M.generic(d.dec), n = g ? M.step(g, st.list[d.dec], -1) : st.list[d.dec] - 1; if (n > 0) st.list[d.dec] = n; else dropItem(d.dec); }
  else if (d.no) { (st.no[d.k] ||= []).push(d.no); toast('Vale, buscamos el siguiente más barato'); track('lista/no-es-este', 'No es este'); }
  else if (d.yes) delete st.no[d.yes];
  else if (d.swap) swapItem(d.swap, d.to);
  else if (d.plan) { st.opt = +d.plan; track('lista/' + d.plan + '-supers', 'Elegir número de súpers'); }
  else if (d.ofs != null) { st.offStore = d.ofs; track('ofertas/filtro', 'Filtro de ofertas'); }
  else if (b.id === 'undo') { undoFn?.(); undoFn = null; $('toast').classList.remove('on'); }
  else if (b.id === 'demo') { track('lista/ejemplo', 'Lista de ejemplo'); addText(EXAMPLE); return; }
  else if (b.id === 'lbar') { $('reparto').scrollIntoView({behavior: 'smooth', block: 'start'}); return; }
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
$('pen')?.addEventListener('input', e => { st.pen = +e.target.value; render(); });
$('oq')?.addEventListener('input', debounce(() => renderOffers(), 150));
let qt; $('q')?.addEventListener('input', () => { clearTimeout(qt); qt = setTimeout(() => { openCmp = null; renderResults(); }, 150); trackSearch(norm($('q').value.trim())); });

const VIEWS = ['lista', 'supers', 'ofertas', 'buscar', 'armario'];
function route() {
  let v = location.hash.slice(1); if (!VIEWS.includes(v)) v = C && !sel().length ? 'supers' : 'lista';
  document.body.dataset.v = v;
  if (v === 'lista' && C) $('where').open = !sel().length;
  for (const k of VIEWS) { const sec = $('v-' + k), a = $('t-' + k); if (sec) sec.hidden = k !== v; if (a) k === v ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'); }
  if (v === 'ofertas') renderOffers();
  if (v === 'buscar') { renderResults(); setTimeout(() => $('q').focus(), 50); }
  track('/' + v, document.title + ' · ' + v, false);
  window.scrollTo(0, 0);
}
window.addEventListener('hashchange', route);
/* la barra con el total se esconde cuando el reparto ya está a la vista */
if ('IntersectionObserver' in window && $('ticket')) new IntersectionObserver(es => $('lbar').classList.toggle('off', es[es.length - 1].isIntersecting), {rootMargin: '0px 0px -140px 0px'}).observe($('ticket'));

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
  st.names ||= {}; st.no ||= {}; st.done ||= {};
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
  SEARCH = C.p.map(r => norm(r[2] + ' ' + r[3] + ' ' + r[12]));
  st.stores = st.stores.filter(s => STORE[s]);
  render(); route();
}).catch(err => { $('status').textContent = 'No se han podido cargar los precios. Inténtalo de nuevo más tarde.'; console.error(err); });

if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js', {updateViaCache: 'none'}).then(r => r.update()).catch(() => {});
}
