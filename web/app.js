/* Cesta al mínimo: web estática que lee data/catalog.json (generado cada día por GitHub Actions). */
{
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const eur = v => (v ?? 0).toLocaleString('es-ES', {style: 'currency', currency: 'EUR'});
const norm = s => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
const UNIT = {kg: 'kg', l: 'L', ud: 'ud'};

let C = null, KEY = new Map(), STORE = {}, SEARCH = [];
let st = {stores: [], fav: [], list: {}, lock: {}, names: {}, max: 2, pen: 1, maxSave: false};
try { const s = JSON.parse(localStorage.getItem('cesta-web-v1')); if (s) st = {...st, ...s}; } catch (e) {}
const save = () => { try { localStorage.setItem('cesta-web-v1', JSON.stringify(st)); } catch (e) {} };
let editing = false, openCmp = null;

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
const dead = i => { const u = C.p[i][14]; return !!u && u < TODAY; };   // oferta de folleto ya caducada
const day = d => new Date(d + 'T12:00:00').toLocaleDateString('es-ES', {day: 'numeric', month: 'short'}).replace('.', '');
const P = i => { const r = C.p[i]; return {i, store: r[0], id: r[1], name: r[2], brand: r[3], price: r[4], ppu: r[5], ref: r[6], size: r[7], unit: r[8], promo: r[9], prev: r[10], img: r[11], fl: r[13] || 0, until: r[14] || '', key: r[0] + ':' + r[1]}; };
const fsize = p => { if (!p.size) return ''; const [v, u] = p.unit === 'kg' && p.size < 1 ? [p.size * 1000, 'g'] : p.unit === 'l' && p.size < 1 ? [p.size * 100, 'cl'] : [p.size, UNIT[p.unit] || p.unit]; return v.toLocaleString('es-ES', {maximumFractionDigits: 2}) + ' ' + u; };
const flag = p => p.fl ? `<span class="fl">Folleto · hasta ${day(p.until)}</span>` : '';
const byKey = k => KEY.has(k) ? P(KEY.get(k)) : null;
const sel = () => st.stores.filter(s => STORE[s]?.available);
function parsePromo(t) {
  if (!t || /acumul|tarjeta/i.test(t)) return null; let m;                      // lo que se acumula en la tarjeta no baja el ticket de hoy
  if ((m = t.match(/(\d+)\s*x\s*(\d+(?:[.,]\d+)?)\s*€/i))) return {t: 'lot', n: +m[1], pr: +m[2].replace(',', '.')};   // 2x6,50€
  if ((m = t.match(/(\d+)\s*x\s*(\d+)/i)) && +m[1] > +m[2] && +m[1] <= 12) return {t: 'nxm', n: +m[1], m: +m[2]};
  if ((m = t.match(/(?:2\s*[ªa]?\s*(?:ud|unidad|u)\b|segunda\s+unidad)\D*(\d+)\s*%/i))) return {t: 'seg', d: m[1] / 100};
  if ((m = t.match(/-\s*(\d+)\s*%/))) return {t: 'pct', d: m[1] / 100};
  return null;
}
const plabel = p => p.t === 'lot' ? `${p.n} por ${eur(p.pr)}` : p.t === 'nxm' ? `${p.n}x${p.m}` : p.t === 'seg' ? `2ª ud −${Math.round(p.d * 100)}%` : `−${Math.round(p.d * 100)}%`;
const calc = (pr, p, q) => !p ? pr * q : p.t === 'lot' ? Math.floor(q / p.n) * Math.min(p.pr, p.n * pr) + q % p.n * pr : p.t === 'nxm' ? (Math.floor(q / p.n) * p.m + q % p.n) * pr : p.t === 'seg' ? (Math.floor(q / 2) * (2 - p.d) + q % 2) * pr : q * pr * (1 - p.d);
const line = (i, q) => { const p = P(i); let pr = parsePromo(p.promo); if (pr?.t === 'pct' && p.prev > p.price) pr = null; /* el precio ya lo lleva */ return {i, s: p.store, price: p.price, promo: pr, cost: calc(p.price, pr, q), full: p.price * q}; };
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

/* ---------- optimizador ---------- */
function optimize(maxSave) {
  const A = sel(), its = Object.entries(st.list).filter(([, q]) => q > 0), ok = [], unav = [];
  for (const [k, q] of its) {
    const i = KEY.get(k); if (i == null) { unav.push(k); continue; }
    const cs = cands(i, maxSave, st.lock[k]);
    (cs.length ? ok : unav).push(k); if (cs.length) ok[ok.length - 1] = [k, q, cs];
  }
  let best = null; const n = A.length;
  for (let m = 1; m < (1 << n); m++) {
    const sub = A.filter((s, i) => m >> i & 1); if (sub.length > st.max) continue;
    const S = new Set(sub); let tot = 0, asg = [], good = true;
    for (const [k, q, cs] of ok) {
      let b = null;
      for (const j of cs) { if (!S.has(C.p[j][0])) continue; const l = line(j, q); if (!b || l.cost < b.cost - 1e-9) b = l; }
      if (!b) { good = false; break; }
      asg.push({k, q, ...b}); tot += b.cost;
    }
    if (!good) continue;
    const used = new Set(asg.map(a => a.s)).size, g = tot + st.pen * Math.max(0, used - 1);
    if (!best || g < best.g - 1e-9 || (Math.abs(g - best.g) < 1e-9 && used < best.used)) best = {g, tot, asg, used};
  }
  return {best, unav, A};
}
function hint(a) {
  const p = a.promo; if (!p || p.t === 'pct') return '';
  const g = p.t === 'nxm' ? p.n : 2, r = a.q % g; if (!r) return '';
  const ex = g - r, dc = calc(a.price, p, a.q + ex) - a.cost; if (dc > ex * a.price * .75) return '';
  return `<div class="hint">Con ${ex} más (${dc < .005 ? 'gratis' : '+' + eur(dc)}) completas el ${plabel(p)}. <button data-addk="${esc(a.k)}" data-n="${ex}">Añadir</button></div>`;
}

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
  $('stores').innerHTML = C.stores.map(s => `<label class="st${s.available ? '' : ' off'}"><input type="checkbox" data-store="${esc(s.id)}" ${st.stores.includes(s.id) ? 'checked' : ''} ${s.available ? '' : 'disabled'}><span class="dot" style="--c:${(STYLE[s.id] || ['#555'])[0]}"></span><span><strong>${esc(s.name)}</strong><small>${s.available ? count(s.id) : 'Próximamente'}</small></span></label>`).join('');
  $('go-armario').toggleAttribute('hidden', !sel().length);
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
  out.innerHTML = res.length ? res.slice(0, 40).map(i => {
    const p = P(i); let h = `<li>${resultRow(p)}`;
    if (openCmp === i) {
      const ss = same(i).map(P), as = alt(i).map(P);
      const mn = Math.min(p.price, ...ss.map(x => x.price), ...as.map(x => x.price));
      h += `<div class="cmp">${ss.length ? '<h3>El mismo producto en otras cadenas</h3>' + ss.map(x => resultRow(x, 1).replace(eur(x.price), x.price === mn ? `<span class="cheap">${eur(x.price)}</span>` : eur(x.price))).join('') : ''}${as.length ? '<h3>Alternativas parecidas</h3>' + as.map(x => resultRow(x, 1)).join('') : ''}${!ss.length && !as.length ? '<p class="mute">Aún no hemos encontrado equivalentes.</p>' : ''}</div>`;
    }
    return h + '</li>';
  }).join('') : '<li class="empty">Sin resultados en tus súpers. Prueba con otras palabras o marca la casilla de arriba.</li>';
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
function renderList() {
  const e = Object.entries(st.list).filter(([, q]) => q > 0);
  $('items').innerHTML = e.length ? e.map(([k, q]) => {
    const p = byKey(k); if (!p) return `<li><span class="img"></span><span>${esc(st.names[k] || 'Producto retirado')}<small>${gone(k)}</small></span><span class="ctl"><button class="x" data-del="${esc(k)}" aria-label="Eliminar">×</button></span></li>`;
    return `<li>${img(p)}<span>${esc(p.name)}<small>${storeChip(p.store)} ${eur(p.price)}</small></span><span class="ctl"><span class="qty"><button data-dec="${esc(k)}" aria-label="Quitar uno">−</button><span>${q}</span><button data-inc="${esc(k)}" aria-label="Añadir uno">+</button></span><button class="x" data-del="${esc(k)}" aria-label="Eliminar">×</button></span>${st.maxSave ? `<label class="lock"><input type="checkbox" data-lock="${esc(k)}" ${st.lock[k] ? 'checked' : ''}> Solo esta marca, no me la cambies</label>` : ''}</li>`;
  }).join('') : '<li class="empty">Tu lista está vacía. Pulsa productos en <a href="#armario">tu armario</a>.</li>';
  $('maxs').innerHTML = sel().map((s, i) => i + 1).map(n => `<button aria-pressed="${st.max === n}" data-m="${n}">${n}</button>`).join('');
  $('pen').value = st.pen; $('penv').textContent = eur(st.pen);
  $('maxsave').checked = st.maxSave; $('sw').classList.toggle('on', st.maxSave);
  $('swtxt').textContent = st.maxSave ? 'Activo: elige el producto equivalente más barato aunque sea de otra marca.' : 'Apagado: compra exactamente tus productos. Actívalo para buscar equivalentes más baratos.';
  const n = e.reduce((a, [, q]) => a + q, 0); $('cnt').textContent = n; $('cnt').hidden = !n;
}
function renderTicket() {
  const t = $('ticket'), its = Object.entries(st.list).filter(([, q]) => q > 0);
  if (!its.length) { t.innerHTML = '<div class="meta">Total estimado</div><div class="big">0,00 €</div><p class="meta">Añade productos para ver el mejor reparto entre tus súpers.</p>'; return; }
  if (!sel().length) { t.innerHTML = '<div class="warn">Elige primero <a href="#supers">tus supermercados</a>.</div>'; return; }
  const R = optimize(st.maxSave), O = optimize(!st.maxSave), r = R.best, o = O.best;
  let h = `<div class="meta">${st.maxSave ? 'Máximo ahorro' : 'Tus productos de siempre'} · en ${R.A.map(s => STORE[s].name).join(', ')}</div>`;
  if (!r) { t.innerHTML = h + '<div class="big">—</div><div class="warn">Con ese máximo de supermercados no se puede comprar todo. Súbelo o activa Máximo ahorro.</div>'; return; }
  h += `<div class="big">${eur(r.tot)}</div><div class="meta">${r.used} ${r.used > 1 ? 'supermercados' : 'supermercado'}</div>`;
  if (o && !R.unav.length && !O.unav.length) {
    const d = st.maxSave ? o.tot - r.tot : r.tot - o.tot;
    if (d > .004) h += st.maxSave ? `<div class="save">Ahorras ${eur(d)} cambiando a productos equivalentes</div>` : `<div class="save">Con Máximo ahorro pagarías ${eur(o.tot)} (−${eur(d)})<button data-ms="1">Activar</button></div>`;
  }
  if (R.unav.length) h += `<div class="warn">No está en tus súpers: ${R.unav.map(k => esc(byKey(k)?.name || st.names[k] || 'un producto retirado')).join(', ')}.</div>`;
  const prom = r.asg.reduce((a, x) => a + x.full - x.cost, 0);
  if (prom > .004) h += `<div class="meta">Las ofertas aportan ${eur(prom)} de ahorro.</div>`;
  const groups = R.A.map(s => ({s, it: r.asg.filter(a => a.s === s)})).filter(g => g.it.length).map(g => ({...g, sub: g.it.reduce((a, x) => a + x.cost, 0)})).sort((a, b) => b.sub - a.sub);
  for (const g of groups) {
    h += `<div class="store" style="--c:${(STYLE[g.s] || ['#555'])[0]}"><div class="sh"><span>${storeChip(g.s)}</span><span>${eur(g.sub)}</span></div>`;
    for (const a of g.it) {
      const p = P(a.i), f = byKey(a.k);
      h += `<div class="ln"><span>${a.q} × ${esc(p.name)}${a.promo ? `<span class="tag">${plabel(a.promo)}</span>` : ''}</span><span class="p">${a.full - a.cost > .004 ? `<s>${eur(a.full)}</s>` : ''}${eur(a.cost)}</span>`;
      if (p.key !== a.k && f && !same(f.i).includes(a.i)) {
        let fb = null; for (const j of cands(f.i, false)) if (C.p[j][0] === a.s) { const l = line(j, a.q); if (!fb || l.cost < fb.cost) fb = l; }
        h += `<div class="swap">${fb && fb.cost - a.cost > .004 ? `En vez de tu ${esc(f.name)} (${eur(fb.cost)}) · ahorras ${eur(fb.cost - a.cost)}` : `Equivalente a tu ${esc(f.name)}, que no está en ${esc(STORE[a.s].name)}`}</div>`;
      }
      h += hint(a) + '</div>';
    }
    h += '</div>';
  }
  const singles = R.A.map(s => { let tot = 0, miss = 0; for (const [k, q] of its) { const i = KEY.get(k); if (i == null) { miss++; continue; } let b = null; for (const j of cands(i, st.maxSave, st.lock[k])) if (C.p[j][0] === s) { const c = line(j, q).cost; if (b == null || c < b) b = c; } b == null ? miss++ : tot += b; } return {s, tot, miss}; });
  const full = singles.filter(x => !x.miss).sort((a, b) => a.tot - b.tot), ref = full[0], mx = Math.max(...singles.map(x => x.tot), .01);
  const worst = full[full.length - 1];
  trackCalc(its.length, worst ? Math.max(0, worst.tot - r.tot) : 0);
  if (R.A.length > 1) h += '<div class="bars"><h3>Si lo compras todo en un solo súper</h3>' + singles.sort((a, b) => (a.miss - b.miss) || (a.tot - b.tot)).map(x => `<div class="bar"><span>${esc(STORE[x.s].name)}</span><i class="${x === ref ? 'best' : ''}" style="width:${(x.tot / mx * 100).toFixed(1)}%"></i><b>${eur(x.tot)}</b>${x.miss ? `<em>${x.miss > 1 ? `Le faltan ${x.miss} productos` : 'Le falta 1 producto'}</em>` : ''}</div>`).join('') + '</div>';
  t.innerHTML = h;
}
function render() { if (!C) return; renderStatus(); renderStores(); renderShelf(); renderList(); renderTicket(); if ($('v-buscar')?.hidden === false) renderResults(); if ($('v-ofertas')?.hidden === false) renderOffers(); save(); }

/* ---------- eventos ---------- */
let tt; const toast = m => { const e = $('toast'); e.textContent = m; e.classList.add('on'); clearTimeout(tt); tt = setTimeout(() => e.classList.remove('on'), 1400); };
const keepName = k => { const p = byKey(k); if (p) st.names[k] = p.name; };
const addList = (k, n = 1) => { st.list[k] = (st.list[k] || 0) + n; keepName(k); };
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
  if (d.openFb) { openFeedback(); return; }
  if (d.tap) { addList(d.tap); toast(`${byKey(d.tap)?.name} · ${st.list[d.tap]} en la lista`); }
  else if (d.fav) { const i = st.fav.indexOf(d.fav); if (i < 0) { st.fav.push(d.fav); keepName(d.fav); toast('Guardado en tu armario'); track('armario/guardar', 'Guardar en armario'); } else st.fav.splice(i, 1); }
  else if (d.add) { addList(d.add); toast('Añadido a la lista'); track('lista/anadir', 'Añadir a la lista'); }
  else if (d.cmp) { openCmp = openCmp === +d.cmp ? null : +d.cmp; renderResults(); return; }
  else if (d.unfav) st.fav = st.fav.filter(x => x !== d.unfav);
  else if (d.inc) addList(d.inc);
  else if (d.dec) { if (--st.list[d.dec] <= 0) delete st.list[d.dec]; }
  else if (d.del) delete st.list[d.del];
  else if (d.m) st.max = st.maxPref = +d.m;
  else if (d.ofs != null) { st.offStore = d.ofs; track('ofertas/filtro', 'Filtro de ofertas'); }
  else if (d.ms) { st.maxSave = true; track('maximo-ahorro/on', 'Máximo ahorro'); }
  else if (d.addk) addList(d.addk, +d.n);
  else if (b.id === 'editbtn') editing = !editing;
  else if (b.id === 'clear') st.list = {};
  else return;
  render();
});
document.addEventListener('change', e => {
  const t = e.target;
  if (t.dataset.store) { trackStores(); $('news').hidden = true; st.stores = t.checked ? [...new Set([...st.stores, t.dataset.store])] : st.stores.filter(s => s !== t.dataset.store); st.max = Math.min(st.maxPref || 2, Math.max(1, sel().length)); }
  else if (t.dataset.lock) { st.lock[t.dataset.lock] = t.checked; }
  else if (t.id === 'maxsave') { st.maxSave = t.checked; track('maximo-ahorro/' + (t.checked ? 'on' : 'off'), 'Máximo ahorro'); }
  else if (t.id === 'allstores') { renderResults(); return; }
  else return;
  render();
});
$('pen')?.addEventListener('input', e => { st.pen = +e.target.value; render(); });
$('oq')?.addEventListener('input', debounce(() => renderOffers(), 150));
let qt; $('q')?.addEventListener('input', () => { clearTimeout(qt); qt = setTimeout(() => { openCmp = null; renderResults(); }, 150); trackSearch(norm($('q').value.trim())); });

const VIEWS = ['supers', 'armario', 'ofertas', 'buscar', 'lista'];
function route() {
  let v = location.hash.slice(1); if (!VIEWS.includes(v)) v = C && !sel().length ? 'supers' : 'armario';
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
  st.names ||= {};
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
  C = data; STORE = Object.fromEntries(C.stores.map(s => [s.id, s]));
  C.p.forEach((r, i) => { if (!dead(i)) KEY.set(r[0] + ':' + r[1], i); });
  migrate();
  SEARCH = C.p.map(r => norm(r[2] + ' ' + r[3] + ' ' + r[12]));
  st.stores = st.stores.filter(s => STORE[s]);
  render(); route();
}).catch(err => { $('status').textContent = 'No se han podido cargar los precios. Inténtalo de nuevo más tarde.'; console.error(err); });

if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js', {updateViaCache: 'none'}).then(r => r.update()).catch(() => {});
}
