/* 3. Dónde comprar: la recomendación, por qué, y qué coger en cada súper. También las preferencias. */

/* ---------- preferencias ---------- */
/* pri: euros que tiene que ahorrar cada súper de más */
const PRI = {
  ahorro: [0.01, 'Pagar lo mínimo', 'Vas a tantos súpers como haga falta, aunque el último ahorre unos céntimos.'],
  equilibrio: [3, 'Equilibrio', 'Vas a otro súper solo si te ahorra 3 € o más.'],
  comodidad: [8, 'Ir a pocos sitios', 'Vas a otro súper solo si te ahorra 8 € o más.'],
};
const MAX = {1: '1', 2: '2', 3: '3', 0: 'Los que hagan falta'};
/** trozos del formulario de preferencias: 'max', 'pri', 'home' y 'clubs'. Se usa en Súpers, en Dónde comprar y en Mis preferencias */
function prefs(parts) {
  const A = sel(),
    seg = (k, opts, on) =>
      `<div class="seg2" role="group">${opts.map(([v, t]) => `<button type="button" data-pref="${k}" data-val="${v}" aria-pressed="${String(v) === String(on)}">${t}</button>`).join('')}</div>`;
  const clubs = Object.entries(C.meta.clubs || {}).filter(([s]) => A.includes(s) || pref('clubs').includes(C.meta.clubs[s]));
  const html = {
    max: () =>
      `<div class="pf1"><h3>¿A cuántos súpers irías como mucho?</h3>${seg(
        'max',
        [1, 2, 3, 0].map(n => [n, MAX[n]]),
        pref('max')
      )}</div>`,
    pri: () =>
      `<div class="pf1"><h3>¿Qué prefieres?</h3>${seg(
        'pri',
        Object.entries(PRI).map(([k, v]) => [k, v[1]]),
        pref('pri')
      )}<p class="mute small">${PRI[pref('pri')][2]}</p></div>`,
    home: () => {
      const full = A.filter(s => !PART.includes(s)),
        part = A.filter(s => PART.includes(s)); // sin su surtido, no se sabe cuánto costaría allí toda la compra
      return full.length && A.length > 1
        ? `<div class="pf1"><label for="home-${parts.length}"><h3>¿Cuál es tu súper de siempre?</h3></label><select id="home-${parts.length}" data-pref="home"><option value="">Ninguno en especial</option>${full.map(s => `<option value="${esc(s)}" ${pref('home') === s ? 'selected' : ''}>${sname(s)}</option>`).join('')}</select><p class="mute small">Te diremos cuánto ahorras frente a hacer allí toda la compra, y solo te sacaremos de él si compensa.${part.length ? ` ${join(part.map(sname))} no ${part.length > 1 ? 'salen' : 'sale'} porque solo tenemos sus ofertas.` : ''}</p></div>`
        : '';
    },
    clubs: () =>
      clubs.length
        ? `<div class="pf1"><h3>¿Tienes alguna de estas?</h3>${clubs.map(([s, c]) => `<label class="chk"><input type="checkbox" data-pref="clubs" value="${esc(c)}" ${pref('clubs').includes(c) ? 'checked' : ''}> <span>${esc(c)} <small class="mute">(${sname(s)})</small></span></label>`).join('')}<p class="mute small">Algunos precios son solo para quien la tiene. Si no la marcas, contamos el precio normal.</p></div>`
        : '',
  };
  return parts.map(k => html[k]()).join('');
}
const setPref = (k, v) => {
  st.pref = {...st.pref, [k]: v};
  if (k !== 'home') st.opt = null;
  if (k === 'clubs') M.setClubs(v);
  track('preferencias/' + k, 'Preferencias');
};

/* el súper de siempre, si se puede usar para comparar */
const homeOf = () => (sel().includes(pref('home')) && !PART.includes(pref('home')) ? pref('home') : '');

/* ---------- las maneras de hacer la compra ---------- */
/** Repartida en varios súpers o toda en uno. La primera es la que recomendamos; más: lo que se ganaría con un súper más de los que quiere pisar */
function waysOf(xs, A) {
  const max = pref('max'),
    pen = PRI[pref('pri')][0],
    home = homeOf(),
    plan = M.plan(xs, A, {pen, max, home});
  if (!plan.list.length) return {plan, ways: []};
  const more = max && max < A.length ? M.plan(xs, A, {pen, max: max + 1, home}).list.find(c => c.n === max + 1) : null;
  const ways = [...new Set([plan.rec, ...plan.list])].map(c => ({...c, id: c.stores.join('+'), rec: c === plan.rec}));
  for (const s of plan.single)
    if (s.has && !ways.some(w => w.id === s.s))
      ways.push({
        n: 1,
        id: s.s,
        stores: [s.s],
        tot: s.tot,
        miss: s.miss,
        asg: xs.filter(x => x.by[s.s]).map(x => ({k: x.k, s: s.s, o: x.by[s.s]})),
      });
  ways.sort((a, b) => !!b.rec - !!a.rec || a.miss.length - b.miss.length || a.tot - b.tot);
  return {plan, ways, more, one: plan.list[0].n === 1 ? plan.list[0] : null};
}
/** Cuánto ahorra una manera de comprar y frente a qué: el súper de siempre, si lo ha dicho; si no, el más barato para comprarlo todo en un sitio */
function gainOf(w, xs, {ways, one}) {
  const home = homeOf();
  if (home && w.id !== home) {
    const v = M.versus(w, xs, home);
    if (v.n) return {v: v.v, from: v.tot, ref: home, home: true, lack: v.lack};
  }
  if (w.n > 1 && one) {
    const v = M.versus(w, xs, one.stores[0]);
    return {v: v.v, from: v.tot, ref: one.stores[0], lack: v.lack};
  }
  const next = w.n === 1 && !w.miss.length && ways.filter(x => x.n === 1 && !x.miss.length && x.tot > w.tot + 0.004)[0];
  return next ? {v: M.cents(next.tot - w.tot), from: next.tot, ref: next.stores[0], lack: 0, next: true} : null;
}
const inStores = c => (c.n > 1 ? `en ${nst(c.n)} (${join(c.stores.map(sname))})` : `en ${sname(c.stores[0])}`);
/** Por qué recomendamos esto, con las mismas cuentas que se enseñan */
function whyOf(cur, {plan, ways, more}) {
  const rec = ways[0],
    max = pref('max'),
    out = [];
  if (cur !== rec) {
    const d = M.cents(cur.tot - rec.tot);
    out.push(
      cur.miss.length > rec.miss.length
        ? `Aquí no está toda tu lista. Lo que recomendamos es comprar ${inStores(rec)}.`
        : d > 0.004
          ? `Lo que recomendamos es comprar ${inStores(rec)}: pagas ${eur(d)} menos.`
          : `Lo que recomendamos es comprar ${inStores(rec)}: pagas ${eur(-d)} más, pero ${rec.n < cur.n ? 'vas a menos sitios' : 'está todo'}.`
    );
    return out.join(' ');
  }
  if (cur.n > 1) {
    const per = cur.stores.map(s => [s, cur.asg.filter(a => a.s === s).length]).sort((a, b) => b[1] - a[1]);
    out.push(`${join(per.map(([s, n], i) => (i ? `${n} en ${sname(s)}` : `${npr(n)} ${n === 1 ? 'sale' : 'salen'} mejor en ${sname(s)}`)))}.`);
  }
  /* lo siguiente más barato: con un súper más, o en otro que no es el de siempre */
  const few = v => (v < 3 ? 'solo ' : '') + eur(v),
    less = c => M.cents(cur.tot - c.tot),
    up = plan.list.filter(c => c.miss.length === cur.miss.length && less(c) >= 0.05).sort((a, b) => a.n - b.n)[0];
  const extra = c => {
    const add = c.stores.filter(s => !cur.stores.includes(s));
    return c.stores.length - add.length === cur.n ? `Ir también a ${join(add.map(sname))}` : `Ir a ${nst(c.n)} (${join(c.stores.map(sname))})`;
  };
  if (up && up.n === cur.n)
    out.push(
      `${up.n > 1 ? `En ${join(up.stores.map(sname))}` : `Todo en ${sname(up.stores[0])}`} pagarías ${few(less(up))} menos. Si te viene bien, elígelo abajo.`
    );
  else if (up) out.push(`${extra(up)} te ahorraría ${few(less(up))}${cur.n > 1 ? ' más' : ''}. Si te viene bien, elígelo abajo.`);
  else if (more && more.miss.length === cur.miss.length && less(more) >= 0.05)
    out.push(`${extra(more)} te ahorraría ${eur(less(more))}${cur.n > 1 ? ' más' : ''}, pero has pedido ${nst(max)} como mucho.`);
  else if (more && more.miss.length < cur.miss.length) out.push(`Con un súper más estaría toda la lista, pero has pedido ${nst(max)} como mucho.`);
  else if (sel().length > cur.n && plan.single.length > 1)
    out.push(cur.n > 1 ? 'Ir a más súpers no ahorra nada más.' : 'Repartirla en más súpers no ahorra nada.');
  return out.join(' ');
}

/* ---------- la pantalla ---------- */
function renderBuy(xs) {
  const t = $('buy'),
    bar = $('lbar'),
    A = sel(),
    tune = $('tune')?.open,
    how = $('how')?.open;
  bar.hidden = true;
  if (!xs.length) {
    t.innerHTML =
      '<p class="empty">Primero escribe tu lista y aquí te diremos qué comprar en cada súper para pagar menos.</p><a class="btn dark" href="#lista">Hacer mi lista</a>';
    return;
  }
  if (!A.length) {
    t.innerHTML =
      '<p class="empty">Elige los súpers que te pillan bien y te diremos dónde comprar cada cosa.</p><a class="btn dark" href="#supers">Elegir mis súpers</a>';
    return;
  }
  const all = waysOf(xs, A),
    {plan, ways} = all,
    by = new Map(xs.map(x => [x.k, x])),
    names = ks => join(ks.map(k => esc(nameOf(k))));
  if (!ways.length) {
    t.innerHTML = `<div class="warn">No tenemos precio de estos productos en ${join(A.map(sname))}. <a href="#supers">Añade otro súper</a></div>`;
    return;
  }
  const rec = ways[0],
    cur = ways.find(w => w.id === st.opt) || rec,
    g = gainOf(cur, xs, all),
    ref = g?.ref;
  /* cuánto ahorras y frente a qué */
  const pct = g && g.from ? Math.round((g.v / g.from) * 100) : 0,
    where = `todo en ${sname(ref || cur.stores[0])}${g?.home ? ', tu súper de siempre' : ''}`;
  let h = `<div class="hero">${
    g && g.v >= 0.1
      ? `<p>Ahorras${pct ? ` un ${pct} %` : ''}</p><strong>${eur(g.v)}</strong><p>${g.lack ? `frente a comprarlo ${where} (sin contar ${npr(g.lack)} que allí no tenemos). En total pagas <b>${eur(cur.tot)}</b>` : g.next ? `Todo en ${sname(cur.stores[0])} te cuesta <b>${eur(cur.tot)}</b>. En ${sname(ref)}, ${eur(g.from)}` : `Pagas <b>${eur(cur.tot)}</b> en vez de ${eur(g.from)}, que es lo que cuesta ${where}`}</p>`
      : `<p>${cur.n > 1 ? 'En ' + nst(cur.n) + ' pagas' : `Todo en ${sname(cur.stores[0])}`}</p><strong>${eur(cur.tot)}</strong>${A.length < 2 ? '<p>Añade otro súper y te diremos cuánto puedes ahorrar. <a href="#supers">Añadir súper</a></p>' : g?.home ? `<p>En ${sname(ref)}, tu súper de siempre, ${Math.abs(g.v) < 0.1 ? 'pagarías casi lo mismo' : `pagarías ${eur(-g.v)} menos`}${g.lack ? ', pero allí no tenemos todo' : ''}</p>` : ''}`
  }</div>`;
  const why = whyOf(cur, all);
  if (why) h += `<p class="why">${why}</p>`;
  if (A.length > 1)
    h += `<details class="tune" id="tune"${tune ? ' open' : ''}><summary><span>${PRI[pref('pri')][1]}, ${pref('max') ? `${nst(pref('max'))} como mucho` : 'los súpers que hagan falta'}</span><b>Cambiar</b></summary>${prefs(['max', 'pri'])}</details>`;
  /* elegir cómo comprar */
  if (ways.length > 1) {
    const row = w => {
      const d = w.tot - rec.tot;
      return `<button class="way" data-way="${esc(w.id)}" aria-pressed="${w === cur}"><i aria-hidden="true"></i><span class="wn${w.n > 1 ? ' var' : ''}"><b>${w.n > 1 ? 'En ' + nst(w.n) : 'Todo en'}</b> <span>${w.stores.map(storeChip).join(' ')}</span></span><span class="wp"><b>${eur(w.tot)}</b><small class="${w.rec ? 'ok' : !w.miss.length && d > 0.004 ? 'up' : ''}">${w.miss.length ? `le ${w.miss.length > 1 ? 'faltan' : 'falta'} ${w.miss.length}` : w.rec ? 'Recomendado' : d > 0.004 ? '+' + eur(d) : d < -0.004 ? eur(-d) + ' menos' : 'Igual'}</small></span></button>`;
    };
    const first = ways.slice(0, 4),
      more = ways.slice(4);
    if (more.includes(cur)) first.push(...more.splice(more.indexOf(cur), 1));
    h += `<h2>Elige cómo comprar</h2><div class="ways">${first.map(row).join('')}${more.length ? `<details><summary>Ver ${more.length > 1 ? `las otras ${more.length} opciones` : 'otra opción'}</summary>${more.map(row).join('')}</details>` : ''}</div>`;
  }
  if (cur.miss.length) h += `<div class="warn">No está en ${cur.n > 1 ? 'estos súpers' : sname(cur.stores[0])}: ${names(cur.miss)}.</div>`;
  if (plan.none.length) h += `<div class="warn">Sin precio en tus súpers: ${names(plan.none)}.</div>`;
  /* qué coger en cada súper; en el resto, cuánto costaría cada cosa en el súper de referencia */
  const order = k => {
    const g = by.get(k).g;
    return g ? (g.g ?? 90) : 91;
  };
  const groups = cur.stores
    .map(s => {
      const it = cur.asg
        .filter(a => a.s === s)
        .map(a => ({...a, was: ref && s !== ref && (cur.n > 1 || g.home) ? by.get(a.k).by[ref] : null}))
        .sort((a, b) => order(a.k) - order(b.k));
      return {s, it, sub: it.reduce((t, x) => t + x.o.cost, 0), less: it.reduce((t, x) => t + (x.was ? x.was.cost - x.o.cost : 0), 0)};
    })
    .filter(g => g.it.length)
    .sort((a, b) => b.sub - a.sub);
  h +=
    `<h2>${cur.n > 1 ? 'Qué comprar en cada súper' : 'Tu compra'}</h2><div class="shops">` +
    groups
      .map(
        g =>
          `<section class="shop" style="--c:${color(g.s)}"><header>${storeChip(g.s)}<small>${npr(g.it.length)}</small><b>${eur(g.sub)}</b></header>${isOld(g.s) ? `<p class="old">Precios ${when(g.s)}: pueden haber cambiado.</p>` : ''}${g.less > 0.004 && cur.n > 1 ? `<p class="less">Aquí ahorras <b>${eur(g.less)}</b> frente a ${sname(ref)}</p>` : ''}${g.it
            .map(({k, o, was}) => {
              const p = P(o.i),
                hi = promoHint(o),
                done = !!st.done[k],
                d = was ? was.cost - o.cost : 0;
              return `<label class="ln${done ? ' done' : ''}"><input type="checkbox" data-done="${esc(k)}" ${done ? 'checked' : ''}><span><b>${esc(nameOf(k))}</b><small>${esc(nb([p.name, format(o)].filter(Boolean).join(' · ')))}${o.promo && !hi ? `<span class="tag">${esc(plabel(o.promo))}${o.promo.club ? ` con ${esc(o.promo.club)}` : ''}</span>` : ''}</small>${hi ? `<small class="hint">${esc(hi)}</small>` : ''}${was ? `<small class="was2">En ${sname(ref)}: ${eur(was.cost)}${was.got && Math.abs(was.got / o.got - 1) > 0.1 ? ` (${esc(nb(pack(was)))})` : ''}</small>` : ''}</span><span class="p">${o.full - o.cost > 0.004 ? `<s>${eur(o.full)}</s>` : ''}${eur(o.cost)}${d > 0.004 ? `<em>−${eur(d)}</em>` : d < -0.004 ? `<em class="neg">+${eur(-d)}</em>` : ''}</span></label>`;
            })
            .join('')}</section>`
      )
      .join('') +
    '</div>';
  h += `<p class="fin" id="fin"${Object.keys(st.done).length ? '' : ' hidden'}><button class="btn" id="finish">He terminado la compra</button> <small class="mute">Desmarca todo y deja la lista lista para la próxima vez.</small></p>`;
  h += `<details class="how" id="how"${how ? ' open' : ''}><summary>Cómo hemos hecho la cuenta</summary>${account(cur, by, plan)}</details>`;
  t.innerHTML = h;
  const g2 = rec === cur ? g : gainOf(rec, xs, all),
    good = g2 && !g2.next && g2.v >= 0.1;
  bar.innerHTML = `<span><b>${good ? `Ahorras ${eur(g2.v)}` : `Tu compra: ${eur(rec.tot)}`}</b><small>${good ? `Pagas ${eur(rec.tot)} ${rec.n > 1 ? 'en ' + nst(rec.n) : 'en ' + sname(rec.stores[0])}` : A.length > 1 ? `Lo mejor: ${rec.n > 1 ? 'en ' + nst(rec.n) : 'todo en ' + sname(rec.stores[0])}` : `en ${sname(rec.stores[0])}`}</small></span><strong>Dónde comprar</strong>`;
  bar.hidden = false;
  const worst = plan.single.filter(x => !x.miss.length).pop();
  trackCalc(xs.length, worst ? Math.max(0, worst.tot - cur.tot) : 0);
}
/* para comprar: el formato que hay que coger, si el nombre no lo dice ya */
function format(o) {
  if (o.w) return M.size(o.got, o.u) + ' al peso';
  const p = P(o.i),
    z = !o.u ? fsize(p) : o.u === 'env' ? '' : M.size(o.z, o.u),
    said = /\d\s?(g|gr|kg|l|ml|cl|uds?|unidades|rollos|dosis|lavados)\b/i.test(p.name);
  return o.k > 1 ? `${o.k} × ${z && !said ? z : 'ud'}`.replace(/^(\d+) × ud$/, '$1 uds') : said ? '' : z === '1 ud' ? '' : z;
}
/** De dónde sale cada número: fechas, ofertas contadas y sin contar, cantidades que no son exactas y lo que no hemos encontrado */
function account(cur, by, plan) {
  const li = (k, s, t) => `<li><b>${esc(nameOf(k))}</b>, ${sname(s)}: ${t}</li>`,
    sec = (t, a) => (a.length ? `<h3>${t}</h3><ul>${a.join('')}</ul>` : ''),
    yes = [],
    no = [],
    size = [];
  for (const {k, s, o} of cur.asg) {
    const x = by.get(k),
      p = P(o.i);
    if (o.promo) {
      const d = o.full - o.cost;
      if (d > 0.004)
        yes.push(
          li(
            k,
            s,
            `${esc(terms(o.promo))}${o.promo.club ? ` con ${esc(o.promo.club)}` : ''}. Ahorras ${eur(d)}.${p.fl ? ` Vale hasta el ${day(p.until)}.` : ''}`
          )
        );
    } else if (o.off)
      no.push(
        li(
          k,
          s,
          o.off.why === 'club'
            ? `${esc(terms(o.off.p))}, solo con ${esc(o.off.p.club)}. <button class="linkbtn" data-club="${esc(o.off.p.club)}">Tengo ${esc(o.off.p.club)}</button>`
            : o.off.why === 'old'
              ? `${esc(plabel(o.off.p))}. El precio es ${when(s)} y puede haber terminado.`
              : esc(o.off.p.x) + '.'
        )
      );
    if (x.g && o.got && Math.abs(o.got / (x.g.q * x.n) - 1) > 0.1 && !(x.g.l && o.k === Math.round(x.g.l[0] * x.n)))
      size.push(li(k, s, `en la lista pone ${esc(nb(M.amount(x.g, x.n)))} y te llevas ${esc(nb(pack(o)))}.`)); // dos barras de pan son dos barras, pesen lo que pesen
  }
  const src = cur.stores.map(s => {
    const f = flyersOf(s),
      web = C.meta.stores[s].updated;
    return `<li><b>${sname(s)}</b>: ${web ? `precios ${when(s)}, de su tienda online` : ''}${web && f.length ? '; y ' : ''}${f.length ? `ofertas del folleto «${esc(f[0].title)}», hasta el ${day(f[0].to)}` : ''}.</li>`;
  });
  return (
    sec('De cuándo son los precios', src) +
    sec('Ofertas que hemos contado', yes) +
    sec('Ofertas que no hemos contado', no) +
    sec('Cantidades que no son exactas', size) +
    `<p class="mute small">Hemos probado todas las combinaciones de tus súpers; las mejores están en «Elige cómo comprar». Los precios son de las tiendas online: en la tienda de tu barrio pueden variar. En los productos sin marca elegimos el más barato que encaja; puedes ver cuál es y cambiarlo en «Mi lista».</p>`
  );
}
