/* Lo que comparten todas las pantallas: lo que se guarda en el móvil, los datos del catálogo y cómo se enseñan.
   Orden de carga (index.html): config, motor, base, catalogo, lista, comprar, app. */
const M = Motor,
  {norm, dead} = Motor;
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
const eur = v => (v ?? 0).toLocaleString('es-ES', {style: 'currency', currency: 'EUR'});
const UNIT = {kg: 'kg', l: 'L', ud: 'ud'};

/* ---------- lo que se guarda, solo en este dispositivo ---------- */
/* C: catálogo. KEY: "mercadona:4240" -> número de producto. STORE: súpers por id. OWN: productos de marca propia. PART: súpers con solo sus ofertas */
let C = null,
  KEY = new Map(),
  STORE = {},
  OWN = new Set(),
  PART = [];
/* list: {clave: cantidad} de la lista abierta. La clave es "g:leche-entera" (genérico, sin marca), "t:coca cola" (texto libre) o "mercadona:4240" (un producto concreto).
   lists: todas las listas; la abierta (cur) se copia aquí al guardar. pref: preferencias; las que no están valen lo de PREF */
let st = {stores: [], fav: [], list: {}, lock: {}, names: {}, no: {}, done: {}, opt: null, maxSave: false, lists: [], cur: '', pref: {}};
try {
  const s = JSON.parse(localStorage.getItem('cesta-web-v1'));
  if (s) st = {...st, ...s};
} catch (e) {}
const PREF = {max: 3, pri: 'equilibrio', home: '', clubs: []};
const pref = k => st.pref[k] ?? PREF[k];
const LIVE = ['list', 'no', 'lock', 'done', 'opt']; // lo que es de cada lista
const cur = () => st.lists.find(l => l.id === st.cur);
const save = () => {
  const l = cur();
  if (l) for (const k of LIVE) l[k] = st[k];
  try {
    localStorage.setItem('cesta-web-v1', JSON.stringify(st));
  } catch (e) {}
};

/* ---------- estadísticas (GoatCounter, sin cookies) ---------- */
const CFG = window.CESTA_CONFIG || {};
const GC = String(CFG.goatcounter || '')
  .trim()
  .toLowerCase();
const gcQueue = [];
if (/^[a-z0-9-]+$/.test(GC)) {
  const sc = document.createElement('script');
  sc.async = true;
  sc.src = 'https://gc.zgo.at/count.js';
  sc.dataset.goatcounter = `https://${GC}.goatcounter.com/count`;
  sc.dataset.goatcounterSettings = JSON.stringify({no_onload: true});
  sc.onload = () => gcQueue.splice(0).forEach(f => f());
  document.head.appendChild(sc);
}
function track(path, title, event = true) {
  if (!GC) return;
  const send = () => {
    try {
      window.goatcounter.count({path, title: title || path, event});
    } catch (e) {}
  };
  window.goatcounter?.count ? send() : gcQueue.push(send);
}
const debounce = (fn, ms) => {
  let t;
  return (...a) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...a), ms);
  };
};

/* ---------- fechas: de cuándo es cada precio ---------- */
const DAY = new Intl.DateTimeFormat('en-CA', {timeZone: 'Europe/Madrid'});
const TODAY = DAY.format(new Date());
const day = d => new Date(d + 'T12:00:00').toLocaleDateString('es-ES', {day: 'numeric', month: 'short'}).replace('.', '');
const plus = (d, n) => {
  const x = new Date(d + 'T12:00:00Z');
  x.setUTCDate(x.getUTCDate() + n);
  return x.toISOString().slice(0, 10);
};
const readOn = s => {
  const u = C.meta.stores[s]?.updated;
  return u ? DAY.format(new Date(u)) : '';
};
const age = s => {
  const d = readOn(s);
  return d ? Math.round((new Date(TODAY + 'T12:00:00Z') - new Date(d + 'T12:00:00Z')) / 864e5) : 0;
};
const isOld = s => age(s) > 1;
const flyersOf = s => (C.meta.flyers || []).filter(f => f.store === s && f.to >= TODAY);
const when = s => (readOn(s) ? (age(s) < 1 ? 'de hoy' : age(s) === 1 ? 'de ayer' : `del ${day(readOn(s))}`) : 'del folleto');

/* ---------- productos ---------- */
const P = i => {
  const r = C.p[i];
  return {
    i,
    store: r[0],
    id: r[1],
    name: r[2],
    brand: r[3],
    price: r[4],
    ppu: r[5],
    ref: r[6],
    size: r[7],
    unit: r[8],
    offer: M.offer(i),
    prev: r[10],
    img: r[11],
    fl: r[13] || 0,
    until: r[14] || '',
    key: r[0] + ':' + r[1],
  };
};
const byKey = k => (KEY.has(k) ? P(KEY.get(k)) : null);
const sel = () => st.stores.filter(s => STORE[s]?.available);
const live = a => (a || []).filter(j => !dead(j));
const same = i => live(C.same[i]),
  alt = i => live(C.alt[i]),
  sizes = i => live(C.fmt?.[i]);
const fsize = p => {
  if (!p.size) return '';
  const [v, u] =
    p.unit === 'kg' && p.size < 1 ? [p.size * 1000, 'g'] : p.unit === 'l' && p.size < 1 ? [p.size * 100, 'cl'] : [p.size, UNIT[p.unit] || p.unit];
  return v.toLocaleString('es-ES', {maximumFractionDigits: 2}) + ' ' + u;
};
const flag = p => (p.fl ? `<span class="fl">Folleto · hasta ${day(p.until)}</span>` : '');
const ppu = p => (p.ppu && p.ref ? `${eur(p.ppu)}/${UNIT[p.ref] || p.ref}` : '');
function cands(i, maxSave, locked) {
  const S = new Set(sel());
  return [i, ...same(i), ...(maxSave && !locked ? alt(i) : [])].filter(j => S.has(C.p[j][0]));
}
/* la página de cada producto en su tienda: se pide la primera vez que hace falta */
let LINKS = null;
function linkOf(p) {
  if (!LINKS) {
    LINKS = {};
    fetch('data/enlaces.json')
      .then(r => (r.ok ? r.json() : {}))
      .then(d => {
        LINKS = d;
        document.querySelectorAll('[data-link]').forEach(a => {
          const h = linkOf(byKey(a.dataset.link));
          if (h) {
            a.href = h;
            a.hidden = false;
          }
        });
      })
      .catch(() => {});
  }
  if (p.fl) return C.meta.flyers[p.fl - 1]?.url || '';
  const [base, ids] = LINKS[p.store] || [];
  return ids ? (ids[p.id] != null ? base + ids[p.id] : base && !Object.keys(ids).length ? base : '') : '';
}
const source = p => {
  const h = linkOf(p);
  return `<a class="src" data-link="${esc(p.key)}" href="${esc(h)}" target="_blank" rel="noopener"${h ? '' : ' hidden'}>${p.fl ? 'Ver el folleto' : 'Ver en su web'}</a>`;
};

/* ---------- ofertas ---------- */
/** texto corto de una oferta (condiciones en ofertas.py) */
const plabel = p =>
  p.t === 'lote'
    ? `${p.n} por ${eur(p.p)}`
    : p.t === 'nxm'
      ? `${p.n}x${p.m}`
      : p.t === 'seg'
        ? `2ª ud −${Math.round(p.d * 100)}%`
        : p.t === 'cada'
          ? p.n > 1
            ? `${p.n} o más, a ${eur(p.p)}`
            : eur(p.p)
          : p.t === 'pct'
            ? `−${Math.round(p.d * 100)}%`
            : p.x;
/** qué hay que hacer para que valga */
const terms = p =>
  p.t === 'nxm'
    ? `te llevas ${p.n} y pagas ${p.m}`
    : p.t === 'seg'
      ? `la 2ª unidad, con un ${Math.round(p.d * 100)} % de descuento`
      : p.t === 'lote'
        ? `${p.n} unidades por ${eur(p.p)}`
        : p.t === 'cada'
          ? p.n > 1
            ? `desde ${p.n} unidades, a ${eur(p.p)} cada una`
            : `a ${eur(p.p)}`
          : p.t === 'pct'
            ? `${Math.round(p.d * 100)} % de descuento`
            : p.x;
/** descuento real llevándose lo justo para que valga */
const cut = (price, p) => {
  const q = M.units(p);
  return Math.max(0, Math.round((1 - M.calc(price, p, q) / (price * q)) * 100));
};
/** etiqueta, descuento y tipo de lo que tiene rebajado un producto */
function offerOf(p) {
  const o = p.offer;
  if (isOld(p.store) && !p.fl) return null; // con precios de hace días no se puede saber si sigue
  if (o && o.t !== 'info')
    return {
      label: o.club ? `Con ${o.club}` : plabel(o),
      pct: cut(p.price, o),
      kind: o.club ? 'club' : o.t === 'seg' ? 'seg' : o.t === 'pct' ? 'baja' : 'varias',
    };
  if (p.prev && p.prev > p.price) {
    const pct = Math.round((1 - p.price / p.prev) * 100);
    return {label: pct >= 1 ? `−${pct}%` : 'Rebajado', pct, kind: 'baja'};
  }
  if (o)
    return /^llevando varias/i.test(o.x)
      ? {label: 'Llevando varias', pct: 0, kind: 'varias'}
      : o.club
        ? {label: 'Con tarjeta', pct: 0, kind: 'club'}
        : {label: 'Oferta', pct: 0, kind: 'baja'};
  return p.fl ? {label: 'Folleto', pct: 0, kind: 'folleto'} : null;
}

/* ---------- cómo se enseña cada súper y cada foto ---------- */
/* colores por cadena (no son sus logos: los logos oficiales se ponen en config.js con permiso) */
const STYLE = {
  mercadona: ['#0b7a3e', '#fff'],
  dia: ['#d7001f', '#fff'],
  bonpreu: ['#c8102e', '#fff'],
  alcampo: ['#e2001a', '#fff'],
  carrefour: ['#1e4fa1', '#fff'],
  lidl: ['#0050aa', '#ffe500'],
  plusfresc: ['#c2500a', '#fff'],
  condis: ['#d0102b', '#fff'],
  consum: ['#b85900', '#fff'],
  caprabo: ['#0b74b0', '#fff'],
  aldi: ['#0a2a66', '#fff'],
  bonarea: ['#7a4a12', '#fff'],
  ametller: ['#0f766e', '#fff'],
  lasirena: ['#4338a0', '#fff'],
};
const color = s => (STYLE[s] || ['#555'])[0];
const sname = s => esc(STORE[s].name);
function storeChip(id) {
  const [c, t] = STYLE[id] || ['#555', '#fff'],
    logo = (CFG.logos || {})[id],
    name = {bonpreu: 'Bonpreu', ametller: 'Ametller'}[id] || STORE[id]?.name || id;
  return `<span class="sb" style="--c:${c};--t:${t}">${logo ? `<img src="${esc(logo)}" alt="${esc(name)}">` : esc(name)}</span>`;
}
/* sin foto (folletos): un dibujo según el tipo de producto */
const ICONS = [
  [/\b(vino|cava|corpinnat|lambrusco|vermut|sangria)/, '🍷'],
  [/cerveza/, '🍺'],
  [/\b(whisky|ginebra|ron|vodka|licor|crema de whisky|anis)/, '🥃'],
  [/\b(cafe|capsulas)/, '☕'],
  [/\bleche|batido/, '🥛'],
  [/\b(yogur|flan|natillas|postre|mousse de choc)/, '🍮'],
  [/\bqueso|mascarpone/, '🧀'],
  [/mantequilla|margarina/, '🧈'],
  [/\b(jamon|paleta|chorizo|longaniza|fuet|lomo de cebo|embutid|loncheado|mortadela|salchich)/, '🥓'],
  [/\b(galleta|barquillo|melindro|marquesa|polvoron|mantecado|neula)/, '🍪'],
  [/\b(gamb|langostin|marisc|cigala|carabiner|buey de mar|bogavante)/, '🦐'],
  [/\b(calamar|pulpo|sepia|chipiron)/, '🐙'],
  [/\b(mejill|ostra|almeja|vieira|navaja)/, '🦪'],
  [/\b(salmon|bacalao|merluza|rape|rodaballo|lubina|dorada|atun|bonito|anchoa|surimi|gula|pescado|lenguado|sardina)/, '🐟'],
  [/\b(pollo|pavo|pato|capon|pularda)/, '🍗'],
  [/\b(ternera|vacuno|vaca|cerdo|cordero|cabrito|solomillo|entrecot|carne|hamburguesa|costilla|cochinillo|conejo|carpaccio)/, '🥩'],
  [/\b(foie|pate)/, '🥫'],
  [/turron|chocolate|bombon|cacao/, '🍫'],
  [/\b(helado|sorbete)/, '🍨'],
  [/\b(tronco|pastel|tarta|panettone|roscon)/, '🍰'],
  [/napolitana|croissant|bolleria/, '🥐'],
  [/\b(pan|panecillo|tosta|hojaldre|masa)/, '🥖'],
  [/pizza/, '🍕'],
  [/\b(patatas fritas|snack|nachos)/, '🍟'],
  [/\b(nuez|nueces|almendra|pistacho|cacahuete|pipas|anacardo|fruto)/, '🥜'],
  [/aceituna/, '🟢'],
  [/aceite/, '🏺'],
  [/arroz/, '🍚'],
  [/\b(pasta|macarron|tortellini|canelon|penne|rigatoni|tagliatelle|espagueti|fideo)/, '🍝'],
  [/\b(caldo|sopa|crema)/, '🍲'],
  [/huevo/, '🥚'],
  [/naranja|mandarina/, '🍊'],
  [/pina/, '🍍'],
  [/mango/, '🥭'],
  [/aguacate/, '🥑'],
  [/uva/, '🍇'],
  [/manzana/, '🍎'],
  [/platano|banana/, '🍌'],
  [/fresa|freson|arandano|frambuesa/, '🍓'],
  [/tomate/, '🍅'],
  [/cebolla/, '🧅'],
  [/patata/, '🥔'],
  [/\b(lechuga|ensalada|menestra|guisante|esparrago|verdura|alcachofa|escarola|cardo|judia)/, '🥬'],
  [/seta|champinon/, '🍄'],
  [/\bagua/, '💧'],
  [/refresco|tonica|cola|zumo|nectar|bebida/, '🥤'],
  [/panal/, '👶'],
  [/papel|servilleta/, '🧻'],
  [/detergente|suavizante|limpiador|lavavajillas|lejia/, '🧼'],
  [/champu|gel|desodorante|jabon|colonia|perfume/, '🧴'],
  [/cepillo|dentifric/, '🦷'],
  [/pila/, '🔋'],
  [/mayonesa|salsa|ketchup/, '🥫'],
];
const icon = p => {
  const n = norm(p.name);
  for (const [r, e] of ICONS) if (r.test(n)) return e;
  return '';
};
function img(p, cls = 'img') {
  const o = offerOf(p),
    burst = o ? `<b class="burst">${esc(o.label)}</b>` : '';
  const ic = icon(p),
    ph = ic
      ? `<span class="ic" aria-hidden="true">${ic}</span>`
      : `<svg viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" fill="#efeae0"/><path d="M10 16h20l-2 14H12z" fill="#c9bfae"/><path d="M15 16a5 5 0 0 1 10 0" stroke="#a89c86" stroke-width="2" fill="none"/></svg>`;
  return `<span class="${cls}">${burst}${p.img ? `<img src="${esc(p.img)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.outerHTML=this.parentNode.dataset.ph">` : ph}</span>`.replace(
    `class="${cls}"`,
    `class="${cls}" data-ph='${ph}'`
  );
}

/* ---------- frases ---------- */
const join = a => (a.length > 1 ? a.slice(0, -1).join(', ') + ' y ' + a[a.length - 1] : a[0] || '');
const nst = n => n + (n > 1 ? ' súpers' : ' súper');
const npr = n => n + (n === 1 ? ' producto' : ' productos');
/* que "250 g" no se parta en dos líneas */
const nb = t => t.replace(/(\d|×) (?=[\d×a-zA-Z])/g, '$1\u00a0');
let tt,
  undoFn = null;
function toast(m, undo) {
  const e = $('toast');
  undoFn = undo || null;
  e.innerHTML = esc(m) + (undo ? ' <button id="undo">Deshacer</button>' : '');
  e.classList.add('on');
  clearTimeout(tt);
  tt = setTimeout(() => e.classList.remove('on'), undo ? 5000 : 1800);
}
