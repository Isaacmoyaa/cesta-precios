/* 2. Mi lista: escribir o elegir productos, ver su precio en cada súper y guardar varias listas. */
let openIt = null,
  pickG = null;

/* ---------- productos de la lista ---------- */
const isGen = k => /^[gt]:/.test(k);
const entries = () => Object.entries(st.list).filter(([, q]) => q > 0);
const nameOf = k => (isGen(k) ? M.generic(k)?.n : byKey(k)?.name) || st.names[k] || 'Producto retirado';
const G_QUICK = [
  'leche-entera',
  'huevos',
  'barra-de-pan',
  'arroz',
  'macarrones',
  'aceite-de-oliva-virgen-extra',
  'tomate-frito',
  'atun-en-aceite',
  'yogur-natural',
  'platanos',
  'tomates',
  'patatas',
  'pechuga-de-pollo',
  'jamon-cocido',
  'cafe-molido',
  'papel-higienico',
];
const EXAMPLE =
  '2 leche entera, huevos, barra de pan, arroz, macarrones, aceite de oliva virgen extra, tomate frito, atún en aceite, yogur natural, queso rallado, jamón cocido, pechuga de pollo, plátanos, tomates, patatas, cebollas, café molido, agua mineral, papel higiénico, detergente';
/* un producto de la lista con lo más barato de cada súper */
function entry([k, n], stores = sel()) {
  const g = isGen(k) ? M.generic(k) : null;
  let opts = [];
  if (g) opts = M.options(g, n, stores, st.no[k]);
  else if (KEY.has(k)) {
    const i = KEY.get(k),
      any = st.maxSave && !st.lock[k] ? genOf(i) : null;
    if (any) opts = M.options(any, (n * any.z[any.at.get(i)]) / any.q, stores); // Máximo ahorro: cualquier marca, la misma cantidad
    const best = {};
    for (const j of any ? [] : cands(i, st.maxSave, st.lock[k])) {
      const l = {...M.line(j, n), k: n},
        b = best[l.s];
      if (!b || l.cost < b.cost - 1e-9) best[l.s] = l;
    }
    if (!any) opts = Object.values(best).sort((a, b) => a.cost - b.cost);
  }
  return {k, n, g, opts, by: Object.fromEntries(opts.map(o => [o.s, o]))};
}
const amountOf = x => (x.g ? M.amount(x.g, x.n) : x.n + (x.n > 1 ? ' uds' : ' ud'));
const emojiOf = x => x.g.e || icon({name: x.g.n}) || '🛒';
/* lo que te llevas: "2 × 1 L" */
function pack(o) {
  if (o.w) return M.size(o.got, o.u);
  const one = !o.u ? fsize(P(o.i)) : o.u === 'env' ? '' : M.size(o.z, o.u);
  return o.k > 1 ? (one && one !== '1 ud' ? `${o.k} × ${one}` : o.k + ' uds') : one;
}
/* "0,96 €/L" */
const each = o =>
  o.w
    ? `${eur(o.price)}/kg`
    : !o.u
      ? ppu(P(o.i))
      : o.u === 'env' || (o.u === 'ud' && o.got <= 1)
        ? ''
        : `${eur(o.cost / o.got)}/${{kg: 'kg', l: 'L', ud: 'ud', lv: 'lavado'}[o.u]}`;
/* completar una oferta: solo se avisa, nunca se añade nada a la lista */
function promoHint(o) {
  const p = o.promo;
  if (!p || o.w) return '';
  const g = M.units(p),
    r = p.t === 'cada' ? (o.k < g ? o.k : 0) : o.k % g;
  if (g < 2 || !r) return '';
  const ex = g - r,
    dc = M.calc(o.price, p, o.k + ex) - o.cost;
  if (dc > ex * o.price * 0.75) return '';
  return `Si te llevas ${ex} más (${dc < 0.005 ? 'gratis' : '+' + eur(dc)}) completas la oferta ${plabel(p)}`;
}
/* parecidos para corregir de un toque: "leche" -> entera, semidesnatada, sin lactosa… */
const word1 = s =>
  norm(s)
    .split(/[^a-z]+/)
    .filter(w => w.length > 2 && w !== 'para')[0] || '';
const fam = w => (w.length > 4 ? w.replace(/(es|s)$/, '') : w);
function relatives(g) {
  const w = fam(word1(g.s?.find(x => !/\s/.test(x)) || g.n)),
    all = M.all().filter(
      x =>
        x.i !== g.i &&
        x.p.length &&
        norm(x.n)
          .split(/[^a-z]+/)
          .some(y => fam(y) === w)
    );
  const far = x => (x.g !== g.g ? 2 : 0) + (fam(word1(x.n)) !== w ? 1 : 0);
  return all.sort((a, b) => far(a) - far(b)).slice(0, 8);
}

/* ---------- tarjeta de cada producto ---------- */
/* el ahorro, bien a la vista */
function pill(x) {
  const s = M.saving(x.opts, PART);
  if (!s) return '';
  if (s.v < 0.1) return `<span class="sv eq">${s.v < 0.005 ? 'Cuesta igual' : 'Casi igual'}</span>`;
  return `<span class="sv">Ahorras${s.many ? ' hasta' : ''}<b>${eur(s.v)}</b>${s.per ? 'por ' + s.per : ''}</span>`;
}
/* lo que cuesta de más en cada súper */
function diff(o, j, best) {
  if (!j) return '<span class="cd ok">Más barato</span>';
  if (M.bigger(o, best)) return '<span class="cd">Trae más</span>';
  return o.cost - best.cost < 0.005 ? '<span class="cd ok">Igual</span>' : `<span class="cd up">+${eur(o.cost - best.cost)}</span>`;
}
/* una línea por súper, del más barato al más caro. Si los envases no son iguales, también el precio por kilo, litro o unidad */
function prices(x) {
  const {k, opts} = x,
    best = opts[0],
    mixed = opts.some(o => o.got && best.got && Math.abs(o.got / best.got - 1) > 0.05),
    max = opts.length > 5 ? 4 : 5,
    rest = opts.slice(max);
  return `<ul class="cmpt" data-exp="${esc(k)}">${opts
    .slice(0, max)
    .map(
      (o, j) =>
        `<li class="${o.cost - best.cost < 0.005 ? 'best' : ''}">${storeChip(o.s)}<small>${esc(nb(pack(o)))}${mixed && each(o) ? `<br>${esc(each(o))}` : ''}</small><b>${eur(o.cost)}</b>${opts.length > 1 ? diff(o, j, best) : ''}</li>`
    )
    .join('')}${rest.length ? `<li class="rest">y ${nst(rest.length)} más, desde ${eur(rest[0].cost)}</li>` : ''}</ul>`;
}
/* la oferta de un producto: si se ha contado, cuánto quita; si no, por qué */
function offerNote(o) {
  if (o.promo)
    return o.full - o.cost > 0.004
      ? `<small class="cond"><span class="tag">${esc(plabel(o.promo))}</span> Ahorras ${eur(o.full - o.cost)}${o.promo.club ? ` con ${esc(o.promo.club)}` : ''}</small>`
      : '';
  if (!o.off) return '';
  const {p, why} = o.off;
  if (why === 'club')
    return `<small class="cond">Con ${esc(p.club)}, ${esc(terms(p))}. <button class="linkbtn" data-club="${esc(p.club)}">Tengo ${esc(p.club)}</button></small>`;
  return `<small class="cond">${esc(why === 'old' ? `Tenía la oferta ${plabel(p)}, pero el precio es ${when(o.s)} y no la contamos` : p.x)}</small>`;
}
/* abierto: el producto de cada súper, con su foto, y cómo cambiarlo */
function detail(x) {
  const {k, g, opts} = x;
  let h = opts
    .map((o, j) => {
      const p = P(o.i),
        hi = promoHint(o);
      return `<div class="opt${o.cost - opts[0].cost < 0.005 ? ' best' : ''}">${img(p)}<div class="ot">${storeChip(o.s)}<strong>${esc(p.name)}</strong><small>${esc([nb(pack(o)), each(o)].filter(Boolean).join(' · '))}</small>${flag(p)}${isOld(o.s) ? `<small class="old">Precio ${when(o.s)}</small>` : ''}${offerNote(o)}${hi ? `<small class="hint">${esc(hi)}</small>` : ''}<span class="ol">${g ? `<button class="linkbtn" data-no="${esc(p.key)}" data-k="${esc(k)}">No es este</button>` : ''}${source(p)}</span></div><div class="op"><b>${eur(o.cost)}</b>${o.full - o.cost > 0.004 ? `<s>${eur(o.full)}</s>` : ''}${opts.length > 1 ? diff(o, j, opts[0]) : ''}</div></div>`;
    })
    .join('');
  if (st.no[k]?.length)
    h += `<p class="small"><button class="linkbtn" data-yes="${esc(k)}">Recuperar ${st.no[k].length > 1 ? `los ${st.no[k].length} productos descartados` : 'el producto descartado'}</button></p>`;
  const alts = g ? [...(g.base && g.base.i ? [[g.base, 'Cualquier marca: ' + g.base.n]] : []), ...(g.i ? relatives(g) : []).map(r => [r, r.n])] : [];
  if (!g && KEY.has(k)) {
    const r = genOf(KEY.get(k));
    if (r) alts.push([r, 'Cualquier marca: ' + r.n]);
  }
  const bs = g?.i ? M.brands(g, sel()) : []; // con marca, solo se comparan los súpers que la tienen
  if (bs.length > 1)
    h += `<p class="small mute">¿Quieres una marca concreta?</p><div class="chips sib">${bs.map(b => `<button class="chip" data-swap="${esc(k)}" data-to="g:${esc(g.i)}@${esc(b.b)}">${esc(b.name)}${b.s.size > 1 ? ` <small>${b.s.size} súpers</small>` : ''}</button>`).join('')}</div>`;
  if (alts.length)
    h += `<p class="small mute">${g && !g.base ? '¿Querías otra cosa? Cámbialo por:' : 'Comparar con:'}</p><div class="chips sib">${alts.map(([r, t]) => `<button class="chip" data-swap="${esc(k)}" data-to="g:${esc(r.i)}">${esc(r.e)} ${esc(t)}</button>`).join('')}</div>`;
  if (!g && st.maxSave)
    h += `<label class="lock"><input type="checkbox" data-lock="${esc(k)}" ${st.lock[k] ? 'checked' : ''}> Solo esta marca, no me la cambies</label>`;
  return `<div class="det">${h}</div>`;
}
const TRASH =
  '<svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true"><path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
function itemCard(x) {
  const {k, n, g, opts} = x,
    A = sel(),
    p = g ? null : byKey(k),
    name = nameOf(k),
    open = openIt === k,
    low = g ? M.step(g, n, -1) <= 0 : n <= 1;
  let body;
  if (opts.length) {
    const no = A.filter(s => !x.by[s]).map(sname);
    body =
      (open ? detail(x) : prices(x)) +
      (opts.length === 1 && A.length > 1
        ? `<p class="no">Solo tenemos su precio en ${sname(opts[0].s)}.</p>`
        : open && no.length
          ? `<p class="no">Sin precio en ${join(no)}.</p>`
          : '');
  } else {
    const there =
      g || p ? [...new Set((g ? g.p : [KEY.get(k), ...same(KEY.get(k))]).filter(i => !dead(i)).map(i => C.p[i][0]))].filter(s => !A.includes(s)) : [];
    body = `<p class="no">${!g && !p ? gone(k) : !A.length ? 'Elige tus súpers para ver sus precios' : there.length ? `No lo encontramos en tus súpers. Sí está en ${join(there.map(sname))}` : 'No lo encontramos. Prueba con otra palabra'}.</p>${open ? detail(x) : ''}`;
  }
  const more =
    g || opts.length
      ? `<button class="more" data-exp="${esc(k)}" aria-expanded="${open}">${open ? 'Cerrar' : opts.length ? 'Ver productos' : 'Cambiar'}<i class="chev" aria-hidden="true"></i></button>`
      : '';
  return `<li class="${open ? 'open' : ''}"><div class="ph"><span class="em" aria-hidden="true">${g ? emojiOf(x) : p ? img(p) : '🛒'}</span><strong>${esc(name)}</strong>${pill(x)}</div>${body}<div class="pf"><span class="qty"><button data-dec="${esc(k)}" aria-label="${low ? 'Quitar' : 'Menos'} ${esc(name)}">${low ? TRASH : '−'}</button><span>${esc(amountOf(x))}</span><button data-inc="${esc(k)}" aria-label="Más ${esc(name)}">+</button></span>${more}</div></li>`;
}

/* ---------- escribir y elegir por secciones ---------- */
/* dónde empieza lo último que se está escribiendo (la coma de "1,5 l" no separa) */
const sugCut = t => Math.max(t.lastIndexOf('\n'), t.search(/,(?!\d)(?:[^,]|,(?=\d))*$/));
function renderSug() {
  const text = $('add').value,
    last = text.slice(sugCut(text) + 1),
    empty = !entries().length && !$('pick').open; // con las secciones abiertas, sobran
  const chip = (g, n) =>
    `<button type="button" class="chip" data-sug="g:${esc(g.i)}" data-n="${n}">${esc(g.e)} ${esc(g.n)}${n !== (g.d || 1) ? ' · ' + esc(M.amount(g, n)) : ''}</button>`;
  if (last.trim())
    $('sug').innerHTML = M.suggest(last, 6)
      .map(x => chip(x.g, x.n))
      .join('');
  else
    $('sug').innerHTML = empty
      ? '<small>O toca lo que te haga falta:</small>' +
        G_QUICK.map(id => M.generic('g:' + id))
          .filter(g => g?.p.length)
          .map(g => chip(g, g.d || 1))
          .join('')
      : '';
}
/* las secciones, separadas por líneas: en el móvil los productos salen debajo de la que se toca; en el ordenador, al lado */
const WIDE = matchMedia('(min-width:860px)');
function renderPick() {
  const all = M.all().filter(g => g.p.length),
    gs = (C.grupos || [])
      .map((n, i) => ({i, e: n.split(' ')[0], n: n.replace(/^\S+ /, ''), its: all.filter(g => g.g === i)}))
      .filter(s => s.its.length),
    rows = Math.ceil(gs.length / 2);
  if (WIDE.matches && !gs.some(s => s.i === pickG)) pickG = gs[0]?.i; // al lado siempre hay una abierta
  const has = g => !!st.list['g:' + g.i];
  $('aisles').style.setProperty('--n', rows);
  $('aisles').innerHTML = gs
    .map((s, j) => {
      const on = s.i === pickG,
        got = s.its.filter(has).length;
      return `<button type="button" class="aisle" data-pg="${s.i}" aria-expanded="${on}" style="--r:${(j % rows) + 1};--k:${Math.floor(j / rows) + 1}"><span class="em" aria-hidden="true">${esc(s.e)}</span><b>${esc(s.n)}</b>${got ? `<small aria-label="${got} en la lista">${got}</small>` : ''}<i class="chev" aria-hidden="true"></i></button>${on ? `<div class="aitems" role="group" aria-label="${esc(s.n)}"><h3>${esc(s.n)}</h3><div class="chips">${s.its.map(g => `<button type="button" class="chip" data-tog="g:${esc(g.i)}" aria-pressed="${has(g)}">${esc(g.e)} ${esc(g.n)}</button>`).join('')}</div></div>` : ''}`;
    })
    .join('');
}
/* que lo que se acaba de tocar no salte de sitio al repintar */
function hold(at, fn) {
  const it = () => [...document.querySelectorAll(at)].find(e => e.offsetParent),
    top = () => it()?.getBoundingClientRect().top,
    a = top(),
    focus = document.activeElement?.matches(at);
  fn();
  const b = top();
  if (focus) it()?.focus({preventScroll: true});
  if (a != null && b != null && Math.abs(b - a) > 1) window.scrollBy({top: b - a, behavior: 'instant'});
}
function renderList() {
  const xs = entries().map(e => entry(e)),
    A = sel(),
    many = xs.length > 0,
    part = A.filter(s => PART.includes(s)),
    late = A.filter(isOld);
  $('lh').innerHTML =
    many || st.lists.length > 1 ? `${esc(cur()?.name || 'Mi lista')} <small>${many ? npr(xs.length) : 'vacía'}</small>` : '¿Qué necesitas comprar?';
  $('lsbtn').textContent = st.lists.length > 1 ? `Mis listas (${st.lists.length})` : 'Mis listas';
  $('lsbtn').hidden = !many && st.lists.length < 2;
  $('cmpin').innerHTML = !A.length
    ? 'Todavía no has elegido súpers. <a href="#supers">Elegir mis súpers</a>'
    : A.length < 2
      ? `Solo miramos ${sname(A[0])}. <a href="#supers">Añade otro súper</a> para ver cuánto ahorras.`
      : many
        ? `Comparamos ${nst(A.length)}. <a href="#supers">Cambiar</a>${part.length ? `<br>De ${join(part.map(sname))} solo tenemos sus ofertas.` : ''}${late.length ? `<br><span class="old">Los precios de ${join([...new Set(late.map(when))].map(w => `${join(late.filter(s => when(s) === w).map(sname))} son ${w}`))}: pueden haber cambiado.</span>` : ''}`
        : '';
  $('items').innerHTML = many
    ? xs.map(itemCard).join('')
    : '<li class="empty"><button class="btn" id="demo">Probar con una lista de ejemplo</button></li>';
  const spec = xs.some(x => !x.g);
  $('sw').hidden = !spec;
  $('maxsave').checked = st.maxSave;
  $('sw').classList.toggle('on', st.maxSave);
  $('swtxt').textContent = st.maxSave
    ? 'Activo: comparamos tus productos de marca con los de cualquier marca.'
    : 'Compara tus productos de marca con los de cualquier otra marca.';
  $('lact').hidden = !many;
  renderDue();
  renderSug();
  if ($('pick').open) renderPick();
  return xs;
}

/* ---------- cambios en la lista ---------- */
const keepName = k => {
  const n = isGen(k) ? M.generic(k)?.n : byKey(k)?.name;
  if (n) st.names[k] = n;
};
/* lo nuevo, arriba */
const addList = (k, n = 1) => {
  const q = Math.round(((st.list[k] || 0) + n) * 1e6) / 1e6;
  if (st.list[k]) st.list[k] = q;
  else st.list = {[k]: q, ...st.list};
  delete st.done[k];
  keepName(k);
};
function dropItem(k) {
  const old = {...st.list},
    no = st.no[k];
  delete st.list[k];
  delete st.done[k];
  delete st.no[k];
  if (openIt === k) openIt = null;
  toast(`${nameOf(k)} fuera de la lista`, () => {
    st.list = old;
    if (no) st.no[k] = no;
  });
}
/* cambia un producto por otro sin moverlo de sitio */
function swapItem(k, to) {
  const x = entry([k, st.list[k]]),
    g = M.generic(to),
    i = KEY.get(k);
  const got = x.g ? (x.g.u === g.u ? x.g.q * x.n : 0) : i != null && g.at.has(i) ? g.z[g.at.get(i)] * x.n : 0; // la misma cantidad, si se puede comparar
  const n = got ? Math.max(1, Math.round(got / g.q)) : g.d || 1,
    out = {};
  for (const [a, q] of Object.entries(st.list))
    if (a === k) out[to] = (st.list[to] && to !== k ? st.list[to] : 0) + n;
    else if (a !== to) out[a] = q;
  st.list = out;
  delete st.no[k];
  delete st.done[k];
  keepName(to);
  openIt = to;
}
function addText(text, extra) {
  const r = [...M.parse(text), ...(extra ? [extra] : [])],
    wide = r.find(x => x.wide),
    its = r.filter(x => x.k),
    bad = its.filter(x => x.unknown);
  if (!r.length) return;
  its
    .slice()
    .reverse()
    .forEach(x => addList(x.k, x.n));
  $('add').value = '';
  grow();
  if (its.length) track('lista/anadir', 'Añadir a la lista');
  if (wide) {
    const gi = C.grupos.findIndex(x => x.startsWith(wide.wide));
    if (gi >= 0) {
      pickG = gi;
      $('pick').open = true;
    }
  }
  render();
  toast(
    bad.length
      ? `No encontramos «${nameOf(bad[0].k)}», pero queda apuntado`
      : wide
        ? `Elige en ${join([...new Set(r.filter(x => x.wide).map(x => x.wide))].map(e => `«${C.grupos.find(n => n.startsWith(e))?.replace(/^\S+ /, '')}»`))} lo que necesitas`
        : its.length === 1
          ? `${nameOf(its[0].k)}: ${amountOf(entry([its[0].k, st.list[its[0].k]], []))}`
          : `${its.length} productos añadidos`
  );
  if (wide)
    setTimeout(
      () => (WIDE.matches ? $('pick') : document.querySelector('.aisle[aria-expanded=true]'))?.scrollIntoView({behavior: 'smooth', block: 'start'}),
      60
    );
}
const grow = () => {
  const t = $('add');
  t.style.height = '';
  if (t.value) t.style.height = Math.max(50, Math.min(t.scrollHeight + 4, 220)) + 'px';
};

/* ---------- varias listas ---------- */
const EVERY = {0: 'No se repite', 7: 'Cada semana', 14: 'Cada 2 semanas', 30: 'Cada mes'};
const nItems = l => Object.values(l.list || {}).filter(q => q > 0).length;
const nextOf = l => (l.every && l.last ? plus(l.last, l.every) : '');
const isDue = l => !!nextOf(l) && nextOf(l) <= TODAY && nItems(l) > 0;
function newList(from) {
  // vacía, o copia de otra
  save();
  const names = new Set(st.lists.map(l => l.name)),
    base = from ? `${from.name} (copia)` : 'Lista';
  let name = from ? base : `Lista ${st.lists.length + 1}`,
    n = 2;
  while (names.has(name)) name = from ? `${base} ${n++}` : `Lista ${st.lists.length + n++}`;
  const l = {
    id: 'l' + Date.now().toString(36),
    name,
    list: {...from?.list},
    no: {...from?.no},
    lock: {...from?.lock},
    done: {},
    opt: from?.opt || null,
    every: 0,
    last: '',
  };
  st.lists.push(l);
  openList(l.id);
}
function openList(id) {
  save();
  const l = st.lists.find(x => x.id === id);
  if (!l) return;
  st.cur = id;
  for (const k of LIVE) st[k] = k === 'opt' ? (l.opt ?? null) : l[k] || {};
  openIt = null;
  pickG = null;
}
function dropList(id) {
  const i = st.lists.findIndex(l => l.id === id),
    l = st.lists[i];
  if (!l || st.lists.length < 2) return;
  save();
  st.lists.splice(i, 1);
  if (st.cur === id) {
    const to = st.lists[Math.max(0, i - 1)];
    st.cur = '';
    openList(to.id);
  }
  toast(`«${l.name}» borrada`, () => {
    st.lists.splice(i, 0, l);
    openList(l.id);
    renderLists();
  });
}
/* empezar otra vez: todo sin marcar */
function startList(id) {
  openList(id);
  st.done = {};
  const l = cur();
  l.last = TODAY;
}
function renderLists() {
  const l = cur();
  if (!l) return;
  l.list = st.list;
  $('lsrows').innerHTML = st.lists
    .map(
      x =>
        `<label class="lsr"><input type="radio" name="lsr" value="${esc(x.id)}" ${x.id === st.cur ? 'checked' : ''}><span><b>${esc(x.name)}</b><small>${[nItems(x) ? npr(nItems(x)) : 'vacía', x.every ? `${EVERY[x.every].toLowerCase()}, ${isDue(x) ? 'toca ya' : 'la próxima, el ' + day(nextOf(x))}` : ''].filter(Boolean).join(' · ')}</small></span></label>`
    )
    .join('');
  if (document.activeElement !== $('lsname')) $('lsname').value = l.name;
  $('lsevery').innerHTML = Object.entries(EVERY)
    .map(([k, t]) => `<option value="${k}" ${+k === (l.every || 0) ? 'selected' : ''}>${t}</option>`)
    .join('');
  $('lsdel').hidden = st.lists.length < 2;
}
/* no hay avisos en el móvil sin servidor: se recuerda al abrir la web */
function renderDue() {
  const l = st.lists.find(isDue);
  $('due').hidden = !l;
  if (l) $('due').innerHTML = `Toca hacer «${esc(l.name)}». <button class="linkbtn" data-start="${esc(l.id)}">Empezar</button>`;
}
