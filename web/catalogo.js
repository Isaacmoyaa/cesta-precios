/* Súpers, buscador con comparación, ofertas y armario. */
let editing = false,
  openCmp = null,
  shown = 40,
  offShown = 60;

/* ---------- 1. súpers ---------- */
function renderStatus() {
  const by = {};
  for (const s of C.stores) if (s.available && readOn(s.id)) (by[readOn(s.id)] ||= []).push(s.name); // cada cadena, en su fecha
  const dates = Object.keys(by).sort((a, b) => by[b].length - by[a].length),
    say = d => (d === TODAY ? 'de hoy' : 'del ' + day(d));
  $('load').hidden = true;
  $('status').textContent = C.meta.demo
    ? 'Datos de ejemplo: precios inventados para probar la web.'
    : C.p.length
      ? `${C.p.length.toLocaleString('es-ES')} productos.${dates.length ? ` Precios ${say(dates[0])}${dates.length > 1 ? `, salvo ${join(dates.slice(1).map(d => `${join(by[d])} (${day(d)})`))}` : ''}.` : ''}`
      : 'Aún no hay precios: se cargan tras la primera actualización diaria.';
}
const count = id => {
  const m = C.meta.stores[id],
    f = v => v.toLocaleString('es-ES');
  return m.n ? f(m.n) + ' productos' : `Solo ofertas (${f(m.offers || 0)})`;
};
function renderStores() {
  const on = C.stores.filter(s => s.available),
    off = C.stores.filter(s => !s.available),
    n = sel().length;
  $('stores').innerHTML = on
    .map(
      s =>
        `<label class="st" style="--c:${color(s.id)}"><input type="checkbox" data-store="${esc(s.id)}" ${st.stores.includes(s.id) ? 'checked' : ''}><span><strong>${esc(s.name)}</strong><small>${count(s.id)}</small>${isOld(s.id) ? `<small class="old">Precios del ${day(readOn(s.id))}</small>` : ''}</span></label>`
    )
    .join('');
  $('soon').textContent = off.length ? `Más adelante: ${join(off.map(s => s.name))}.` : '';
  $('sprefs').innerHTML = prefs(['home', 'clubs']);
  $('go-lista').toggleAttribute('hidden', !n);
  $('go-lista').textContent = `Siguiente: ${entries().length ? 'ver' : 'hacer'} mi lista`;
}

/* ---------- buscar y comparar ---------- */
/* el genérico de un producto; si está en varios (huevos, huevos camperos), el más concreto */
const genOf = i =>
  M.all()
    .filter(g => g.at.has(i))
    .sort((a, b) => a.p.length - b.p.length)[0];
/** Los cuatro grados de parecido, de más a menos. Cada producto sale solo en el primero que cumple: nunca pasamos por iguales dos que no lo son */
function compare(i) {
  const me = C.p[i],
    used = new Set([i]),
    take = a => a.filter(j => !dead(j) && !used.has(j) && used.add(j)),
    g = genOf(i);
  /* el mejor de cada súper: de tamaño parecido y el más barato por kilo o litro; si no hay, el de tamaño más cercano */
  const unit = j => C.p[j][5] ?? C.p[j][4],
    far = j => {
      const r = me[7] && C.p[j][7] ? Math.abs(Math.log(C.p[j][7] / me[7])) : 0;
      return r < 0.35 ? 0 : r;
    };
  const cheap = a => {
    const b = {};
    for (const j of a) {
      const s = C.p[j][0],
        o = b[s];
      if (o == null || far(j) < far(o) || (far(j) === far(o) && unit(j) < unit(o))) b[s] = j;
    }
    return Object.values(b).sort((x, y) => unit(x) - unit(y));
  };
  const pool = g ? g.p.filter(j => C.p[j][8] === me[8]) : [];
  return [
    ['Exactamente el mismo producto', '', take(same(i)).sort((a, b) => C.p[a][4] - C.p[b][4])],
    ['El mismo producto, en otro tamaño', 'Fíjate en el precio por kilo, litro o unidad.', take(sizes(i))],
    [
      'Marca blanca equivalente',
      'El mismo tipo de producto, de la marca de cada súper.',
      take(cheap(pool.filter(j => OWN.has(j) && (!OWN.has(i) || C.p[j][0] !== me[0])))),
    ],
    [
      'Parecidos, pero no iguales',
      'De otra marca o con alguna diferencia en la receta.',
      take([...alt(i), ...cheap(pool)])
        .sort((a, b) => unit(a) - unit(b))
        .slice(0, 8),
    ],
  ].filter(x => x[2].length);
}
/* diferencia frente al que se compara: por kilo, litro o unidad si se puede */
function versusHTML(p, me) {
  const u = p.ppu && me.ppu && p.ref === me.ref,
    a = u ? p.ppu : p.price,
    b = u ? me.ppu : me.price,
    d = Math.round((a / b - 1) * 100);
  return Math.abs(d) < 1
    ? '<em class="same">igual</em>'
    : `<em class="${d < 0 ? 'ok' : 'up'}">${d < 0 ? '−' : '+'}${Math.abs(d)} %${u ? '/' + (UNIT[p.ref] || p.ref) : ''}</em>`;
}
const offerTag = p => {
  const o = p.offer;
  return !o || M.unused(p.i) === 'old'
    ? ''
    : o.t === 'info'
      ? `<small class="cond">${esc(o.x)}</small>`
      : `<span class="tag">${esc(plabel(o))}${o.club ? ` con ${esc(o.club)}` : ''}</span>`;
};
function resultRow(p, me) {
  const fav = st.fav.includes(p.key);
  return (
    `<div class="r">${img(p)}<div><div class="n">${esc(p.name)}</div>${p.prev ? `<div class="was">Antes ${eur(p.prev)}</div>` : ''}<div class="m">${storeChip(p.store)} ${esc(fsize(p))}${offerTag(p)}${flag(p)}</div></div><div class="p"><b>${eur(p.price)}</b><small>${esc(ppu(p))}</small>${me ? versusHTML(p, me) : ''}</div></div>` +
    (me
      ? ''
      : `<div class="ra"><button data-fav="${esc(p.key)}" aria-pressed="${fav}">${fav ? '★ En el armario' : '☆ Al armario'}</button><button data-add="${esc(p.key)}">+ Lista</button><button data-cmp="${p.i}" aria-expanded="${openCmp === p.i}">Comparar</button></div>`)
  );
}
/* primero, lo que se llama así ("leche" -> leche, no toallitas con leche); dentro, de menos a más por kilo, litro o unidad */
function search(text, S) {
  const w = norm(text)
      .trim()
      .split(/\s+/)[0]
      .replace(/(es|s)$/, ''),
    first = new RegExp(`^${w.replace(/[^a-z0-9]/g, '.')}(e?s)?(?![a-z])`),
    hits = [],
    unit = {};
  for (const i of M.find(text)) {
    const r = C.p[i];
    if (!S.has(r[0])) continue;
    const top = first.test(norm(r[2])) || first.test(norm(r[12])) ? 0 : 1;
    hits.push([i, top]);
    if (!top) unit[r[6]] = (unit[r[6]] || 0) + 1;
  }
  const main = Object.keys(unit).sort((a, b) => unit[b] - unit[a])[0]; // litros con litros: lo que va por unidades, detrás
  return hits
    .sort(
      (a, b) => a[1] - b[1] || (C.p[a[0]][6] !== main) - (C.p[b[0]][6] !== main) || (C.p[a[0]][5] ?? C.p[a[0]][4]) - (C.p[b[0]][5] ?? C.p[b[0]][4])
    )
    .map(x => x[0]);
}
function renderResults() {
  if (!C) return;
  const text = $('q').value.trim(),
    out = $('results');
  if (!text) {
    out.innerHTML = '<li class="empty">Escribe un producto para ver sus precios en tus supermercados.</li>';
    return;
  }
  const all = $('allstores').checked || !sel().length,
    res = search(text, new Set(all ? C.stores.map(s => s.id) : sel()));
  const gen = M.suggest($('q').value, 2)
    .map(({g}) => {
      const o = M.options(g, g.d || 1, sel())[0],
        k = 'g:' + g.i;
      return `<li class="gc"><span class="em" aria-hidden="true">${esc(g.e)}</span><div><b>${esc(g.n)}</b><small>Cualquier marca${o ? ` · ${esc(M.amount(g, g.d || 1))} por ${eur(o.cost)} en ${esc(STORE[o.s].name)}` : ''}</small></div><button class="btn" data-addg="${esc(k)}">+ Lista${st.list[k] ? ' ✓' : ''}</button></li>`;
    })
    .join('');
  out.innerHTML =
    gen +
    (res.length
      ? `<li class="n-res">${npr(res.length)}, de más barato a más caro por kilo, litro o unidad</li>` +
        res
          .slice(0, shown)
          .map(i => {
            const p = P(i);
            let h = `<li>${resultRow(p)}`;
            if (openCmp === i) {
              const gs = compare(i);
              h += `<div class="cmp">${gs.map(([t, note, js]) => `<h3>${t}</h3>${note ? `<p class="mute small">${note}</p>` : ''}${js.map(j => resultRow(P(j), p)).join('')}`).join('') || '<p class="mute">No hemos encontrado ninguno igual ni parecido.</p>'}<p class="small">${source(p)}</p></div>`;
            }
            return h + '</li>';
          })
          .join('') +
        (res.length > shown
          ? `<li class="empty"><button class="btn" id="more">Ver más (${(res.length - shown).toLocaleString('es-ES')})</button></li>`
          : '')
      : `<li class="empty">Sin resultados${all ? '. Prueba con otras palabras.' : ' en tus súpers. Prueba con otras palabras o marca la casilla de arriba.'}</li>`);
}

/* ---------- ofertas ---------- */
const KIND = {'': 'Todas', seg: '2ª unidad', varias: '3x2, 2x1 y lotes', baja: 'Rebajados', club: 'Con tarjeta o app', folleto: 'De folleto'};
let SECT = null; // producto -> sección, según los genéricos
function renderOffers() {
  if (!SECT) {
    SECT = new Map();
    for (const g of M.all()) for (const i of g.p) SECT.set(i, g.g);
  }
  const S = sel().length ? sel() : C.stores.filter(s => s.available).map(s => s.id),
    all = [],
    mine = new Set();
  const f = st.offStore && S.includes(st.offStore) ? [st.offStore] : S,
    words = norm($('oq').value.trim()).split(/\s+/).filter(Boolean);
  const late = S.filter(s => isOld(s) && C.meta.stores[s].updated); // sus ofertas pueden haber terminado
  $('ofs').innerHTML = [
    `<button data-ofs="" aria-pressed="${f.length === S.length}">Todos</button>`,
    ...S.map(id => `<button data-ofs="${esc(id)}" aria-pressed="${f.length === 1 && f[0] === id}" style="--c:${color(id)}">${sname(id)}</button>`),
  ].join('');
  const kind = $('ofk').value,
    sect = $('ofc').value,
    only = $('ofm').checked;
  if (only) {
    for (const k of [...Object.keys(st.list), ...st.fav]) {
      const g = isGen(k) ? M.generic(k) : null;
      if (g) g.p.forEach(i => mine.add(i));
      else if (KEY.has(k)) {
        const i = KEY.get(k);
        [i, ...same(i)].forEach(j => mine.add(j));
      }
    }
  }
  const F = new Set(f);
  for (let i = 0; i < C.p.length; i++) {
    if (
      !F.has(C.p[i][0]) ||
      dead(i) ||
      (only && !mine.has(i)) ||
      (words.length && !words.every(w => M.text(i).includes(w))) ||
      (sect !== '' && String(SECT.get(i) ?? 'x') !== sect)
    )
      continue;
    const p = P(i),
      o = offerOf(p);
    if (o && (!kind || (kind === 'folleto' ? p.fl : o.kind === kind))) all.push([o.pct, p]);
  }
  all.sort((a, b) => b[0] - a[0] || a[1].price - b[1].price);
  const fl = (C.meta.flyers || []).filter(x => F.has(x.store) && x.to >= TODAY);
  $('flyers').innerHTML = fl
    .map(
      x =>
        `<a class="flyer" style="--c:${color(x.store)}" href="${esc(x.url)}" target="_blank" rel="noopener"><strong>${sname(x.store)} · ${esc(x.title)}</strong><span>${x.n} ofertas hasta el ${day(x.to)} · ${esc(x.area)}</span>${x.note ? `<span class="fn">${esc(x.note)}</span>` : ''}<em>Ver el folleto original</em></a>`
    )
    .join('');
  $('offers').innerHTML = all.length
    ? all
        .slice(0, offShown)
        .map(([, p]) => {
          const fav = st.fav.includes(p.key),
            q = st.list[p.key] || 0,
            o = p.offer,
            n = o && o.t !== 'info' ? M.units(o) : 1;
          const cond = !o
            ? ''
            : o.t === 'info'
              ? o.x
              : n > 1
                ? `${n} por ${eur(M.calc(p.price, o, n))}: ${eur(M.calc(p.price, o, n) / n)} cada una`
                : o.club
                  ? `${eur(o.p)} con ${o.club}`
                  : '';
          return `<div class="prod deal${q ? ' in' : ''}">${img(p)}<strong>${esc(p.name)}</strong>${storeChip(p.store)}<span class="pr"><b>${eur(p.price)}</b>${p.prev ? ` <s>${eur(p.prev)}</s>` : ''}</span>${cond ? `<small class="cond">${esc(cond)}</small>` : ''}<small class="mute">${esc([fsize(p), p.size !== 1 ? ppu(p) : ''].filter(Boolean).join(' · '))}</small>${flag(p)}<div class="ra"><button data-fav="${esc(p.key)}" aria-pressed="${fav}" aria-label="${fav ? 'Quitar del armario' : 'Guardar en el armario'}">${fav ? '★' : '☆'}</button><button data-add="${esc(p.key)}">+ Lista${q ? ' (' + q + ')' : ''}</button></div></div>`;
        })
        .join('') +
      (all.length > offShown
        ? `<p class="empty"><button class="btn" id="offmore">Ver más ofertas (${(all.length - offShown).toLocaleString('es-ES')})</button></p>`
        : '')
    : `<p class="empty">${only ? 'Hoy no hay ofertas de los productos de tu lista ni de tu armario en estos súpers.' : kind || sect || words.length ? 'No hay ofertas así. Prueba a quitar algún filtro.' : 'Hoy no hay ofertas en estos súpers. Se actualizan cada mañana.'}</p>`;
  $('offn').textContent =
    (all.length ? `${all.length.toLocaleString('es-ES')} productos en oferta.` : '') +
    (late.length ? ` No enseñamos las de ${join(late.map(s => STORE[s].name))}: sus precios son de hace días y pueden haber terminado.` : '');
}
function offerFilters() {
  $('ofk').innerHTML = Object.entries(KIND)
    .map(([k, t]) => `<option value="${k}">${k ? t : 'Todas las ofertas'}</option>`)
    .join('');
  $('ofc').innerHTML =
    '<option value="">Todas las secciones</option>' +
    (C.grupos || []).map((n, i) => `<option value="${i}">${esc(n)}</option>`).join('') +
    '<option value="x">🛒 Otros productos</option>';
}

/* ---------- mi armario ---------- */
function cheapestNow(i) {
  // el más barato de ese producto exacto entre mis súpers
  let b = null;
  for (const j of cands(i, false)) {
    const p = P(j);
    if (!b || p.price < b.price) b = p;
  }
  return b;
}
const gone = k => (k.includes(':f-') ? 'La oferta del folleto ha terminado' : 'Ya no está a la venta');
function renderShelf() {
  $('shelf').innerHTML = st.fav.length
    ? st.fav
        .map(k => {
          const p = byKey(k);
          if (!p)
            return `<div class="prod"><strong>${esc(st.names[k] || 'Producto retirado')}</strong><small class="mute">${gone(k)}</small><button class="btn" data-unfav="${esc(k)}">Quitar</button></div>`;
          const q = st.list[k] || 0,
            c = cheapestNow(p.i);
          return `<div class="prod${q ? ' in' : ''}"><button class="prod-b" data-tap="${esc(k)}" aria-label="Añadir ${esc(p.name)} a la lista">${img(p)}<strong>${esc(p.name)}</strong>${storeChip(p.store)}<span class="pr">${c ? eur(c.price) + (c.store !== p.store ? ' en ' + sname(c.store) : '') : 'No está en tus súpers'}</span>${flag(p)}</button>${q ? `<span class="badge">${q}</span>` : ''}${editing ? `<button class="btn" data-unfav="${esc(k)}">Quitar</button>` : ''}</div>`;
        })
        .join('')
    : '<p class="empty">Tu armario está vacío. Ve a <a href="#buscar">Buscar</a> y guarda tus productos de siempre con ☆.</p>';
  $('editbtn').textContent = editing ? 'Listo' : 'Editar';
  $('editbtn').setAttribute('aria-pressed', editing);
}
