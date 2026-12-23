/* Motor de la lista de la compra. Aquí no hay nada de pantalla:
   - parse():   entiende lo que escribe la gente ("6 huevos, leche entera y 2 kg de patatas"), en castellano o catalán.
   - options(): lo más barato de cada súper para un producto y una cantidad.
   - calc():    lo que se paga de verdad por varias unidades con una oferta (las condiciones las prepara ofertas.py).
   - saving():  cuánto ahorra comprar un producto en el súper más barato.
   - plan():    reparte la lista entre 1, 2, 3… súpers. Prueba todas las combinaciones: el resultado es el mejor posible, no una aproximación.
   - versus():  cuánto ahorra una manera de comprar frente a hacerlo todo en un súper.
   Se prueba con Node: node --test tests/ */
const Motor = (() => {
  'use strict';
  let C = null,
    TODAY = '',
    TEXT = [],
    CA = {},
    GEN = [];
  const PHR = new Map(),
    SOR = new Map(),
    TXT = new Map();

  /* ---------- palabras ---------- */
  const norm = s =>
    String(s ?? '')
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '');
  const clean = s =>
    norm(s)
      .replace(/(\d)[.,](\d)/g, '$1.$2')
      .replace(/[^a-z0-9%.+ ]+/g, ' ')
      .replace(/\.(?!\d)/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  const split = s => clean(s).split(' ').filter(Boolean);
  const STOP = new Set('de del la el los las un una unos unas al d l en para por i y e o els les per dels'.split(' '));
  /* singular aproximado, igual para lo que se escribe y para el diccionario: huevos=huevo, nueces=nuez */
  const sing = w => {
    w = w.replace(/z$/, 'c');
    if (w.length > 3) w = w.replace(/s$/, '');
    if (w.length > 3) w = w.replace(/e$/, '');
    return w;
  };
  const useful = ws => ws.filter(w => !STOP.has(w));
  const key = ws => useful(ws).map(sing).join(' ');
  const sorted = ws => useful(ws).map(sing).sort().join(' ');
  const toSpanish = ws => ws.map(w => CA[w] || w).filter((w, i, a) => w !== a[i - 1]);

  /* ---------- cantidades ---------- */
  const NUM = {
    un: 1,
    una: 1,
    uno: 1,
    dos: 2,
    dues: 2,
    tres: 3,
    cuatro: 4,
    quatre: 4,
    cinco: 5,
    cinc: 5,
    seis: 6,
    sis: 6,
    siete: 7,
    ocho: 8,
    vuit: 8,
    nueve: 9,
    diez: 10,
    deu: 10,
    doce: 12,
    dotze: 12,
    medio: 0.5,
    media: 0.5,
    mig: 0.5,
    mitja: 0.5,
  };
  const UNI = {};
  for (const [u, f, names] of [
    ['kg', 1, 'kg kgs kilo kilos quilo quilos'],
    ['kg', 0.001, 'g gr grs gramo gramos gram grams'],
    ['l', 1, 'l lt litro litros litre litres'],
    ['l', 0.001, 'ml'],
    ['l', 0.01, 'cl'],
    ['ud', 1, 'ud uds unidad unidades unitat unitats'],
    ['ud', 12, 'docena docenas dotzena dotzenes'],
    ['ud', 1, 'rollo rollos capsula capsulas lavado lavados pastilla pastillas panales'],
  ])
    for (const n of names.split(' ')) UNI[n] = [u, f];
  const PACK = new Set(
    'paquete paquetes pack packs bote botes lata latas botella botellas brik briks barra barras bolsa bolsas caja cajas tarro tarros manojo manojos bandeja bandejas tableta tabletas sobre sobres carton cartones tarrina tarrinas garrafa garrafas malla mallas cabeza cabezas pieza piezas frasco frascos tetrabrik tetrabriks loncha lonchas ampolla ampolles llauna llaunes paquet paquets pot pots'.split(
      ' '
    )
  );
  /* cantidad al principio: "2", "2x", "500 g de", "medio kilo de", "una docena de", "3 latas de". i: palabras usadas; from: dónde está el envase */
  function quantity(ws) {
    let i = 0,
      n = null,
      u = null,
      f = 1,
      m = (ws[0] || '').match(/^(\d+(?:\.\d+)?)x?([a-z]*)$/);
    if (m && (!m[2] || UNI[m[2]])) {
      n = +m[1];
      i = 1;
      if (m[2]) [u, f] = UNI[m[2]];
    } else if (NUM[ws[0]]) {
      n = NUM[ws[0]];
      i = 1;
    }
    if (n != null && ws[i] === 'x') i++;
    if (
      !u &&
      UNI[ws[i]] &&
      (n != null ||
        /^(de|d)$/.test(ws[i + 1] || '') ||
        (/^[yi]$/.test(ws[i + 1] || '') && /^(medio|media|mig|mitja)$/.test(ws[i + 2] || '')) ||
        /^(docena|dotzena)$/.test(ws[i]))
    ) {
      [u, f] = UNI[ws[i]];
      n ??= 1;
      i++;
    }
    if (u && /^[yi]$/.test(ws[i]) && /^(medio|media|mig|mitja)$/.test(ws[i + 1])) {
      n += 0.5;
      i += 2;
    }
    let from = i,
      pack = false;
    if (n != null && !u && PACK.has(ws[i])) {
      pack = true;
      i++;
    }
    if (n != null && /^(de|d)$/.test(ws[i])) i++;
    return {n: n == null ? null : n * f, u, pack, i, from};
  }
  /* cantidad al final: "leche 2", "leche x2", "patatas 3 kg", "atún 3 latas" */
  function tail(ws) {
    for (let j = Math.max(1, ws.length - 3); j < ws.length; j++) {
      let t = ws.slice(j);
      if (t[0] === 'x') t = t.slice(1);
      else if (/^x\d+$/.test(t[0] || '')) t = [t[0].slice(1), ...t.slice(1)];
      if (!/^\d/.test(t[0] || '') && !(NUM[t[0]] && t.length > 1)) continue;
      const q = quantity(t);
      if (q.n != null && q.i === t.length) return {q, rest: ws.slice(0, j)};
    }
    return null;
  }
  /* de "6 huevos" o "2 kg" a veces la cantidad normal del producto (g.q) */
  function multiples(g, q) {
    if (!q || q.n == null) return g.d || 1;
    const r = x => Math.max(0.02, Math.round(x * 1e6) / 1e6);
    if (q.u === 'kg' || q.u === 'l') return g.u === 'kg' || g.u === 'l' ? r(q.n / g.q) : Math.max(1, Math.round(q.n));
    if (g.u === 'ud' && !q.pack && (q.u || q.n >= g.q)) return r(q.n / g.q);
    if (g.l && g.l[0] > 1 && !q.pack && q.n >= g.l[0]) return r(q.n / g.l[0]);
    if (g.u === 'lv' && q.u) return r(q.n / g.q);
    if (g.k && !g.l && !q.pack) return r((q.n * g.k) / g.q); // "6 manzanas"
    return Math.max(1, q.n);
  }

  /* ---------- reconocer productos ---------- */
  const lookup = ws => PHR.get(key(ws)) || PHR.get(key(toSpanish(ws)));
  const loose = ws => lookup(ws) || SOR.get(sorted(ws)) || SOR.get(sorted(toSpanish(ws)));
  /* la frase conocida más larga que haya dentro: "leche entera hacendado" contiene "leche entera" */
  function inside(ws) {
    for (let len = Math.min(7, ws.length); len; len--)
      for (let a = 0; a + len <= ws.length; a++) {
        const h = lookup(ws.slice(a, a + len));
        if (h) return h;
      }
    return null;
  }
  const rx = w =>
    new RegExp(
      '(?:^|[^a-z0-9])' +
        (/ces$/.test(w)
          ? w.slice(0, -3).replace(/[.+]/g, '\\$&') + '(?:z|ces)'
          : (w.length > 3 ? w.replace(/(?:es|s)$/, '') : w).replace(/[.+]/g, '\\$&'))
    );
  function find(ws) {
    const rs = ws.map(rx),
      out = [];
    if (rs.length) for (let i = 0; i < TEXT.length; i++) if (!dead(i) && rs.every(r => r.test(TEXT[i]))) out.push(i);
    return out;
  }
  /** productos con todas esas palabras, también si se escriben en catalán */
  function seek(t) {
    const ws = useful(split(t)),
      es = useful(toSpanish(split(t))),
      a = find(ws);
    return es.join() === ws.join() ? a : [...new Set([...a, ...find(es)])];
  }
  const median = a => {
    a = a.slice().sort((x, y) => x - y);
    return a[(a.length - 1) >> 1];
  };
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  /* texto libre ("coca cola", "leche de cabra", "champú anticaspa"): un genérico hecho sobre la marcha con los productos que tienen todas esas palabras */
  function free(text) {
    if (TXT.has(text)) return TXT.get(text);
    const ws = useful(split(text)),
      hit = inside(split(text)),
      es = useful(toSpanish(split(text)));
    let r = find(ws),
      g;
    if (!r.length && es.join() !== ws.join()) r = find(es);
    const own = hit ? r.map(i => hit.g.at.get(i)).filter(j => j != null) : [];
    if (own.length) g = {...hit.g, p: own.map(j => hit.g.p[j]), z: own.map(j => hit.g.z[j]), w: own.map(j => hit.g.w[j])};
    else {
      const first = r.filter(i => norm(C.p[i][2]).startsWith(ws[0]) || norm(C.p[i][2]).startsWith(es[0]));
      if (first.length) r = first;
      const by = {};
      for (const i of r) if (C.p[i][7]) (by[C.p[i][8]] ||= []).push(i);
      const u = Object.keys(by).sort((a, b) => by[b].length - by[a].length)[0];
      if (u) r = by[u];
      const z = r.map(i => (u ? C.p[i][7] : 1));
      g = {u: u || 'env', q: r.length ? median(z) : 1, p: r, z, w: r.map(() => false), e: hit?.g.e || ''};
    }
    g = {...g, i: null, t: text, n: cap(text), base: hit?.g || null, brand: !!hit?.brand, at: new Map(g.p.map((i, j) => [i, j]))};
    TXT.set(text, g);
    return g;
  }
  /* "Champu" -> "champú": recupera los acentos de lo que se escribió */
  function pretty(ws, raw) {
    const o = {};
    for (const w of String(raw).split(/[^\p{L}\p{N}%+.,-]+/u)) o[norm(w)] ||= w.toLowerCase();
    return ws.map(w => o[w] || w).join(' ');
  }
  function item(hit, q, ws, raw) {
    if (hit && !hit.brand) return {k: 'g:' + hit.g.i, n: multiples(hit.g, q)};
    const t = pretty(ws, raw),
      g = free(t);
    if (!g.p.length && g.base) return {k: 'g:' + g.base.i, n: multiples(g.base, q)};
    return {k: 't:' + t, n: multiples(g, q), unknown: !g.p.length};
  }
  /* una sola cosa: con la cantidad delante, detrás o sin cantidad */
  function one(ws, raw) {
    let h = loose(ws);
    if (h) return {sure: true, it: item(h, null, ws, raw)};
    if (/s$/.test(ws[0]) && (UNI[ws[0]] || PACK.has(ws[0])) && /^(de|d)$/.test(ws[1]) && (h = loose(ws.slice(2))))
      return {sure: true, it: item(h, null, ws.slice(2), raw)}; // "rollos de papel": sin decir cuántos
    const q = quantity(ws);
    if (q.n != null) {
      const a = ws.slice(q.from),
        b = ws.slice(q.i);
      if (a.length && (h = loose(a))) return {sure: true, it: item(h, {...q, pack: false}, a, raw)}; // "2 bolsas de basura"
      if (b.length && (h = loose(b))) return {sure: true, it: item(h, q, b, raw)};
      if (b.length) return {it: item(null, q, b, raw)};
    }
    const t = tail(ws);
    if (t) {
      h = loose(t.rest);
      return {sure: !!h, it: item(h, t.q, t.rest, raw)};
    }
    return {it: item(null, null, ws, raw)};
  }
  /* dictado sin comas: "leche entera huevos dos kilos de patatas". Solo si se reconoce todo */
  function dictated(ws, raw) {
    const out = [];
    let i = 0;
    while (i < ws.length) {
      if (/^[yi]$/.test(ws[i])) {
        i++;
        continue;
      }
      const q = quantity(ws.slice(i));
      let ok = null;
      for (const [a, qq] of q.n == null
        ? [[i, null]]
        : [
            [i + q.from, {...q, pack: false}],
            [i + q.i, q],
          ]) {
        for (let len = Math.min(7, ws.length - a); len > 0 && !ok; len--) {
          const part = ws.slice(a, a + len);
          if (STOP.has(part[len - 1]) || STOP.has(part[0])) continue;
          const h = lookup(part);
          if (h) ok = {h, qq, part, end: a + len};
        }
        if (ok) break;
      }
      if (!ok) return null;
      out.push(item(ok.h, ok.qq, ok.part, raw));
      i = ok.end;
    }
    return out;
  }
  /* palabras demasiado amplias: la web abre esa sección para elegir ("fruta" -> 🍎) */
  const WIDE = {};
  for (const [e, names] of [
    ['🍎', 'fruta frutas fruita fruites'],
    ['🥬', 'verdura verduras hortaliza hortalizas verdures'],
    ['🍗', 'carne carnes carn'],
    ['🐟', 'pescado pescados marisco mariscos peix'],
    ['🥓', 'embutido embutidos fiambre fiambres embotit embotits'],
    ['🧊', 'congelado congelados congelats'],
    ['🥤', 'bebida bebidas refresco refrescos begudes'],
    ['🧽', 'limpieza neteja'],
    ['🧴', 'higiene'],
    ['🧂', 'especia especias especies'],
    ['🥫', 'conserva conservas conserves salsa salsas'],
    ['🥖', 'bolleria'],
    ['🧀', 'quesos formatges'],
  ])
    for (const n of names.split(' ')) WIDE[n] = e;
  /* lo que se dice al dictar o al escribir una nota, y no es un producto: "Hola, necesito…", "Quiero comprar…", "Se ha acabado…" */
  const phrases = t =>
    t
      .split('|')
      .map(x => x.split(' '))
      .sort((a, b) => b.length - a.length);
  const TALK = phrases(
    'hola|buenas|buenas tardes|buenos dias|bon dia|oye|vale|por favor|porfa|gracias|tambien|ademas|tambe|pues|y|i|' +
      'necesito|necesitamos|necesitaria|necessito|necessitem|quiero|queremos|quisiera|vull|volem|hay que|cal|tengo que|tenemos que|he de|hemos de|haig de|' +
      'hace falta|hacen falta|me hace falta|me hacen falta|nos hace falta|nos hacen falta|fa falta|em fa falta|ens fa falta|falta|faltan|me falta|me faltan|nos falta|nos faltan|' +
      'se ha acabado|se han acabado|no queda|no quedan|comprar|compra|compramos|comprame|apunta|apuntame|anade|anademe|anadir|pon|ponme|trae|traer|traeme|coge|coger|un poco de|algo de|una mica de'
  );
  const THANKS = phrases('por favor|porfa|gracias|muchas gracias|si us plau|gracies|merci');
  const has = (ws, p, at) => p.every((w, i) => ws[at + i] === w);
  function quiet(ws) {
    for (let p; (p = TALK.find(p => has(ws, p, 0)));) ws = ws.slice(p.length);
    for (let p; (p = THANKS.find(p => ws.length >= p.length && has(ws, p, ws.length - p.length)));) ws = ws.slice(0, -p.length);
    return ws;
  }
  /* "Frutería: manzanas" es un título; "leche: 2", una cantidad; "pan: integral", un producto */
  function title(raw) {
    const m = raw.match(/^([^:]{2,40}):\s*(.*)$/);
    if (!m) return raw;
    if (!m[2]) return '';
    return /^\d+(?:[.,]\d+)?\s*[a-z]*\.?$/i.test(m[2]) || one(quiet(split(m[1])), m[1]).sure ? m[1] + ' ' + m[2] : m[2];
  }
  /** Texto de una o varias cosas -> [{k: 'g:leche-entera' | 't:coca cola', n: veces la cantidad normal, unknown} | {wide: '🍎', name}] */
  function parse(text) {
    const out = [];
    for (let raw of String(text ?? '')
      .replace(/(\d),(\d)/g, '$1.$2')
      .split(/[\n\r;,•·\t]+|\s[-–—]\s|(?<=[a-zà-ü]{3})\.\s+/i)) {
      raw = title(raw.replace(/^\s*(?:\d{1,2}[.)]\s+|[-–—*✓☐□]\s*)/, '').trim()); // "1. Leche", "- Leche"
      const ws = quiet(split(raw)),
        uw = useful(ws);
      if (!uw.length) continue;
      if (uw.length === 1 && WIDE[uw[0]]) {
        out.push({wide: WIDE[uw[0]], name: uw[0]});
        continue;
      }
      const a = one(ws, raw);
      if (a.sure) {
        out.push(a.it);
        continue;
      }
      const many = ws.length > 1 && dictated(ws, raw);
      if (many && many.length > 1) {
        out.push(...many);
        continue;
      }
      const parts = [[]];
      for (const w of ws) /^[yie]$/.test(w) ? parts.push([]) : parts[parts.length - 1].push(w);
      const bits = parts.filter(x => useful(x).length);
      if (bits.length > 1) {
        const wide = x => (useful(x).length === 1 ? WIDE[useful(x)[0]] : ''),
          bs = bits.map(x => (wide(x) ? {sure: true, it: {wide: wide(x), name: useful(x)[0]}} : one(x, raw)));
        if (bs.some(b => b.sure)) {
          out.push(...bs.map(b => b.it));
          continue;
        }
      }
      out.push(a.it);
    }
    return out;
  }
  /** Sugerencias mientras se escribe */
  function suggest(text, max = 6) {
    const ws = split(text),
      q = quantity(ws),
      rest = q.n != null && ws.length > q.i ? ws.slice(q.i) : ws,
      res = [];
    const go = list => {
      const t = useful(list);
      if (!t.length) return;
      GEN.forEach((g, gi) => {
        if (!g.p.length) return;
        let best = 0;
        g.phr.forEach((p, pi) => {
          if (!t.every(w => p.some(x => x.startsWith(w) || x.startsWith(sing(w))))) return;
          const same = t.filter(w => p.includes(sing(w))).length / t.length,
            whole = p.length === t.length; // "pan" -> primero, lo que se añadiría con "pan"
          const s =
            (pi ? 0 : 3) +
            (p[0].startsWith(sing(t[0])) || p[0].startsWith(t[0]) ? 4 : 0) +
            (whole ? (same === 1 ? 6 : 2) : 0) +
            3 * same -
            p.length * 0.1;
          if (s + 5 > best) best = s + 5;
        });
        if (best) res.push([best, -gi, g]);
      });
    };
    go(rest);
    if (!res.length) go(toSpanish(rest));
    return res
      .sort((a, b) => b[0] - a[0] || b[1] - a[1])
      .slice(0, max)
      .map(x => ({g: x[2], n: multiples(x[2], q.n != null ? q : null)}));
  }

  /* ---------- precios y ofertas ---------- */
  const cents = v => Math.round(v * 100 + 1e-6) / 100;
  /** Lo que se paga por q unidades a precio pr con la oferta p. Una oferta por producto y solo si se llevan las unidades que pide */
  function calc(pr, p, q) {
    switch (p?.t) {
      case 'nxm':
        return cents((Math.floor(q / p.n) * p.m + (q % p.n)) * pr); // 3x2
      case 'seg':
        return cents(Math.floor(q / 2) * (pr + cents(pr * (1 - p.d))) + (q % 2) * pr); // 2ª unidad −70 %
      case 'lote':
        return cents(Math.floor(q / p.n) * Math.min(p.p, p.n * pr) + (q % p.n) * pr); // 2 por 6,50 €
      case 'cada':
        return cents(q * (q >= p.n ? Math.min(p.p, pr) : pr)); // desde 3 unidades, a 0,89 €
      case 'pct':
        return cents(q * pr * (1 - p.d)); // −20 %
    }
    return cents(pr * q);
  }
  /** unidades que hay que llevarse para que valga la oferta */
  const units = p => (p.t === 'seg' ? 2 : p.n || 1);
  /* tarjetas y apps que tiene el usuario, y cadenas con los precios de hace días: sus ofertas pueden haber terminado */
  let CLUB = new Set(),
    OLD = new Set();
  const setClubs = a => {
      CLUB = new Set(a);
    },
    setOld = a => {
      OLD = new Set(a);
    };
  const offer = i => {
    const p = C.p[i][9];
    return !p ? null : typeof p === 'string' ? {t: 'info', x: p} : p;
  };
  /** por qué una oferta no entra en la cuenta: 'info' (solo informa), 'club' (hace falta una tarjeta) u 'old' (precio de hace días) */
  const unused = i => {
    const r = C.p[i],
      p = offer(i);
    return !p ? '' : p.club && !CLUB.has(p.club) && p.t !== 'info' ? 'club' : p.t === 'info' ? 'info' : OLD.has(r[0]) && !r[14] ? 'old' : '';
  };
  /** lo que cuestan q envases de un producto, con su oferta si se puede aplicar */
  function line(i, q) {
    const r = C.p[i],
      p = offer(i),
      no = unused(i),
      promo = p && !no ? p : null;
    return {i, s: r[0], price: r[4], promo, off: no ? {p, why: no} : null, cost: calc(r[4], promo, q), full: cents(r[4] * q)};
  }
  const dead = i => {
    const u = C.p[i][14];
    return !!u && u < TODAY;
  }; // oferta de folleto ya caducada
  /** Lo más barato de cada súper para n veces la cantidad normal del genérico g. Ordenado por precio. no: productos descartados */
  function options(g, n, stores, no) {
    const S = new Set(stores),
      best = new Map(),
      need = g.q * n;
    for (let j = 0; j < g.p.length; j++) {
      const i = g.p[j],
        r = C.p[i],
        z = g.z[j];
      if (!S.has(r[0]) || !z || dead(i) || no?.includes(r[0] + ':' + r[1])) continue;
      const w = g.w[j],
        k = w ? need / z : Math.max(1, Math.ceil(need / z - 0.12)); // 460 g valen por 500 g
      const l = line(i, k),
        got = k * z;
      if (w) {
        l.cost = l.full = cents(r[4] * k);
        l.promo = null;
      }
      /* llevarse más cantidad vale algo (1,3 l a 1,15 € antes que 0,6 l a 1,10 €); llevarse menos, se compensa */
      const score = got >= need ? l.cost * (1 - 0.12 * Math.min(1, got / need - 1)) : (l.cost * need) / got,
        b = best.get(r[0]);
      if (!b || score < b.score - 1e-9 || (score < b.score + 1e-9 && got > b.got)) best.set(r[0], {...l, k, z, w, got, score, u: g.u});
    }
    return [...best.values()].sort((a, b) => a.cost - b.cost || b.got - a.got);
  }
  /* trae bastante más cantidad: su precio no se puede comparar tal cual */
  const bigger = (o, b) => !!(o.got && b.got) && o.got > b.got * 1.35;
  const PER = {kg: 'kilo', l: 'litro', ud: 'unidad', lv: 'lavado'};
  /** Lo que ahorras comprando un producto en el súper más barato (opts[0]) y no en el más caro. Solo cuentan los que traen una cantidad parecida;
    si todos traen más, se compara el precio por kilo o litro ({per}). many: hay varios súpers más caros ("hasta").
    partial: súpers de los que solo conocemos el folleto. Seguro que tienen otros más baratos, así que no sirven para presumir de ahorro */
  function saving(opts, partial = []) {
    const [b, ...all] = opts,
      r = all.filter(o => !partial.includes(o.s));
    if (!r.length) return null;
    const like = r.filter(o => !bigger(o, b));
    if (like.length) return {v: Math.max(0, ...like.map(o => o.cost - b.cost)), many: like.length > 1, per: ''};
    const v = Math.max(...r.map(o => o.cost / o.got)) - b.cost / b.got;
    return v > 0.005 && PER[b.u] ? {v, many: r.length > 1, per: PER[b.u]} : null;
  }
  /** items: [{k, by: {súper: opción}}]. list: el mejor reparto para cada número de súpers (hasta max; 0 = sin límite).
    rec: el que compensa. Cada súper de más tiene que ahorrar más de pen euros, y dejar el de siempre (home), más de la mitad.
    Prueba todos los grupos de súpers, así que no hay ninguno mejor. */
  function plan(items, stores, {pen = 3, max = 0, home = ''} = {}) {
    const A = [...stores.filter(s => s === home), ...stores.filter(s => s !== home)].slice(0, 16), // a igual precio, en el de siempre
      none = items.filter(x => !A.some(s => x.by[s])),
      its = items.filter(x => A.some(s => x.by[s])),
      N = its.length,
      best = [];
    const stay = A[0] === home; // home va siempre el primero
    let pick = null;
    const cost = A.map(s => Float64Array.from(its, x => (x.by[s] ? x.by[s].cost : Infinity))),
      stops = Math.min(max || A.length, A.length);
    /* low: lo más barato de cada producto en el grupo; who: en qué súper */
    const walk = (from, sub, low, who) => {
      for (let a = from; a < A.length; a++) {
        const c = cost[a],
          l = low.slice(),
          w = who.slice();
        let tot = 0,
          miss = 0;
        for (let t = 0; t < N; t++) {
          if (c[t] < l[t] - 1e-9) {
            l[t] = c[t];
            w[t] = a;
          }
          if (l[t] === Infinity) miss++;
          else tot += l[t];
        }
        const set = [...sub, a],
          k = set.length,
          b = best[k],
          eff = tot + pen * (k - 1) + (stay && A[set[0]] !== home ? pen / 2 : 0);
        if (set.every(x => w.includes(x))) {
          // todos sirven para algo
          if (!b || miss < b.miss || (miss === b.miss && tot < b.tot - 1e-9)) best[k] = {sub: set, tot, miss, who: w};
          if (!pick || miss < pick.miss || (miss === pick.miss && (eff < pick.eff - 1e-9 || (eff < pick.eff + 1e-9 && k < pick.sub.length))))
            pick = {sub: set, tot, miss, who: w, eff};
        }
        if (k < stops) walk(a + 1, set, l, w);
      }
    };
    if (N) walk(0, [], new Float64Array(N).fill(Infinity), new Int8Array(N).fill(-1));
    const way = b => {
      const asg = [],
        miss = [];
      its.forEach((x, t) => {
        const a = b.who[t];
        a < 0 ? miss.push(x.k) : asg.push({k: x.k, s: A[a], o: x.by[A[a]]});
      });
      return {n: b.sub.length, stores: b.sub.map(s => A[s]), tot: cents(b.tot), miss, asg};
    };
    const list = [];
    for (const b of best.filter(Boolean)) {
      const prev = list[list.length - 1];
      if (prev && !(b.miss < prev.miss.length || (b.miss === prev.miss.length && b.tot < prev.tot - 0.005))) continue; // ir a más sitios sin ganar nada
      list.push(way(b));
    }
    const rec = pick && (list.find(c => c.stores.join() === pick.sub.map(s => A[s]).join()) || way(pick));
    /* cuánto costaría en cada súper por separado */
    const single = A.map((s, a) => {
      let tot = 0,
        has = 0;
      const miss = [];
      its.forEach((x, t) => (cost[a][t] === Infinity ? miss.push(x.k) : ((tot += cost[a][t]), has++)));
      return {s, tot: cents(tot), has, miss};
    }).sort((x, y) => x.miss.length - y.miss.length || x.tot - y.tot);
    return {list, rec, none: none.map(x => x.k), single};
  }
  /** Lo que ahorra una manera de comprar (de plan) frente a hacerlo todo en un súper, contando solo los productos que ese súper tiene (n) */
  function versus(way, items, store) {
    const by = new Map(items.map(x => [x.k, x.by[store]]));
    let there = 0,
      here = 0,
      n = 0;
    for (const a of way.asg) {
      const o = by.get(a.k);
      if (o) {
        there += o.cost;
        here += a.o.cost;
        n++;
      }
    }
    return {v: cents(there - here), tot: cents(there), n, lack: way.asg.length - n};
  }

  /* ---------- cantidades para leer ---------- */
  const num = v => v.toLocaleString('es-ES', {maximumFractionDigits: 2});
  /** 0.5 kg -> "500 g"; 6 ud -> "6 uds" */
  function size(v, u) {
    if (u === 'kg') return v < 0.9995 ? num(Math.round(v * 1000)) + ' g' : num(v) + ' kg';
    if (u === 'l')
      return v < 0.9995
        ? Math.abs(v * 100 - Math.round(v * 100)) < 1e-6
          ? num(Math.round(v * 100)) + ' cl'
          : num(Math.round(v * 1000)) + ' ml'
        : num(v) + ' L';
    if (u === 'lv') return num(v) + ' lavados';
    return num(v) + (v === 1 ? ' ud' : ' uds');
  }
  /** cantidad pedida: "12 huevos", "2 L", "1 barra" */
  function amount(g, n) {
    if (g.l) {
      const c = n * g.l[0];
      if (Math.abs(c - Math.round(c)) < 1e-6) {
        const v = Math.round(c);
        return v + ' ' + (v === 1 ? g.l[1] : g.l[2]);
      }
    }
    return size(Math.round(g.q * n * 1000) / 1000, g.u);
  }
  /* siguiente cantidad con + y −. Lo que va al peso baja también a la mitad; 0 = quitar */
  const step = (g, n, d) =>
    d > 0 ? Math.floor(n + 1e-6) + 1 : n > 1 + 1e-6 ? Math.ceil(n - 1e-6) - 1 : (g.k || g.w?.some(Boolean)) && n > 0.5 + 1e-6 ? 0.5 : 0;

  function init(catalog, today) {
    C = catalog;
    TODAY = today || '';
    PHR.clear();
    SOR.clear();
    TXT.clear();
    CA = {};
    for (const [a, b] of Object.entries(C.ca || {})) CA[norm(a)] = norm(b);
    TEXT = C.p.map(r => norm(r[2] + ' ' + r[3] + ' ' + (r[12] || '')));
    GEN = (C.gen || []).map(g => {
      const w = new Set(g.w || []);
      return {
        ...g,
        z: g.p.map((i, j) => g.z?.[j] ?? C.p[i][7]),
        w: g.p.map((_, j) => w.has(j)),
        at: new Map(g.p.map((i, j) => [i, j])),
        phr: [g.n, ...g.s, ...(g.b || [])].map(x => useful(split(x)).map(sing)),
      };
    });
    const add = (txt, g, brand) => {
      const ws = split(txt),
        a = key(ws),
        b = sorted(ws);
      if (a && !PHR.has(a)) PHR.set(a, {g, brand});
      if (b && !SOR.has(b)) SOR.set(b, {g, brand});
    };
    for (const g of GEN) add(g.n, g);
    for (const g of GEN) g.s.forEach(x => add(x, g));
    for (const g of GEN) (g.b || []).forEach(x => add(x, g, true));
    return GEN;
  }
  /** 'leche-entera', o 'leche-entera@pascual': solo los de esa marca */
  function byId(id) {
    const [a, b] = id.split('@'),
      g = GEN.find(g => g.i === a) || null;
    if (!g || !b) return g;
    if (!TXT.has(id)) {
      const js = g.p.map((_, j) => j).filter(j => norm(C.p[g.p[j]][3]) === b),
        pick = l => js.map(j => l[j]);
      TXT.set(id, {
        ...g,
        i: null,
        base: g,
        brand: true,
        n: `${g.n} ${js.length ? C.p[g.p[js[0]]][3] : cap(b)}`,
        p: pick(g.p),
        z: pick(g.z),
        w: pick(g.w),
        at: new Map(pick(g.p).map((i, j) => [i, j])),
      });
    }
    return TXT.get(id);
  }
  /** marcas de un genérico en esos súpers: primero, las que están en más súpers */
  function brands(g, stores, max = 8) {
    const S = new Set(stores),
      by = new Map();
    for (const i of g.p) {
      const r = C.p[i],
        b = norm(r[3]);
      if (!b || dead(i) || !S.has(r[0])) continue;
      const x = by.get(b) || by.set(b, {b, name: r[3], s: new Set(), n: 0}).get(b);
      x.s.add(r[0]);
      x.n++;
    }
    return [...by.values()].sort((x, y) => y.s.size - x.s.size || y.n - x.n).slice(0, max);
  }
  /** 'g:leche-entera', 'g:leche-entera@pascual' o 't:coca cola' -> genérico con sus productos */
  const generic = k => (k.startsWith('g:') ? byId(k.slice(2)) : k.startsWith('t:') ? free(k.slice(2)) : null);
  return {
    init,
    norm,
    parse,
    suggest,
    options,
    bigger,
    saving,
    plan,
    versus,
    calc,
    units,
    offer,
    unused,
    setClubs,
    setOld,
    cents,
    line,
    dead,
    size,
    amount,
    step,
    generic,
    brands,
    multiples,
    find: seek,
    all: () => GEN,
    text: i => TEXT[i],
  };
})();
if (typeof module !== 'undefined') module.exports = Motor;
