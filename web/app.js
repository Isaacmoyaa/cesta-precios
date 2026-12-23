/* Cesta al mínimo: web estática que lee data/catalog.json (generado cada día por GitHub Actions).
   Aquí está el arranque, el cambio de pantalla y lo que pasa al tocar cada cosa. Las cuentas están en motor.js. */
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

/* ---------- pintar ---------- */
const seen = v => $('v-' + v)?.hidden === false;
function render() {
  if (!C) return;
  renderStatus();
  renderStores();
  renderShelf();
  renderBuy(renderList());
  if (seen('buscar')) renderResults();
  if (seen('ofertas')) renderOffers();
  if (seen('ajustes')) $('prefs').innerHTML = prefs(['max', 'pri', 'home', 'clubs']);
  if ($('lists').open) renderLists();
  save();
}
const VIEWS = ['supers', 'lista', 'comprar', 'ofertas', 'buscar', 'armario', 'ajustes'];
function route() {
  let v = location.hash.slice(1);
  if (!VIEWS.includes(v)) v = C && !sel().length ? 'supers' : 'lista';
  document.body.dataset.v = v;
  for (const k of VIEWS) {
    const sec = $('v-' + k),
      a = $('t-' + k);
    if (sec) sec.hidden = k !== v;
    if (a) k === v ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current');
  }
  if (C && v === 'ofertas') renderOffers();
  if (C && v === 'ajustes') $('prefs').innerHTML = prefs(['max', 'pri', 'home', 'clubs']);
  if (v === 'buscar') {
    renderResults();
    setTimeout(() => $('q').focus(), 50);
  }
  track('/' + v, document.title + ' · ' + v, false);
  window.scrollTo(0, 0);
}
window.addEventListener('hashchange', route);

/* ---------- escribir en la lista ---------- */
$('addform').addEventListener('submit', e => {
  e.preventDefault();
  if (C) addText($('add').value);
});
$('add').addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    if (C) addText($('add').value);
  }
});
$('add').addEventListener('beforeinput', e => {
  if (/^insert(LineBreak|Paragraph)$/.test(e.inputType)) {
    e.preventDefault();
    if (C) addText($('add').value);
  }
});
$('add').addEventListener('input', () => {
  grow();
  if (C) renderSug();
});
WIDE.addEventListener?.('change', () => {
  if (C && $('pick').open) renderPick();
});
$('pick').addEventListener('toggle', () => {
  if (!C) return;
  renderSug();
  if (!$('pick').open) return;
  renderPick();
  if ($('pick').getBoundingClientRect().top < 60) $('pick').scrollIntoView({block: 'start'});
});

/* ---------- al tocar ---------- */
/* un gesto por data-*: devuelve false si no hay que repintar */
const TAP = {
  tap: k => {
    addList(k);
    toast(`${byKey(k)?.name} · ${st.list[k]} en la lista`);
  },
  fav: k => {
    const i = st.fav.indexOf(k);
    if (i < 0) {
      st.fav.push(k);
      keepName(k);
      toast('Guardado en tu armario');
      track('armario/guardar', 'Guardar en armario');
    } else st.fav.splice(i, 1);
  },
  unfav: k => {
    st.fav = st.fav.filter(x => x !== k);
  },
  add: k => {
    addList(k);
    toast('Añadido a la lista');
    track('lista/anadir', 'Añadir a la lista');
  },
  addg: k => {
    addList(k, M.generic(k)?.d || 1);
    toast(`${nameOf(k)} en la lista`);
    track('lista/anadir', 'Añadir a la lista');
  },
  cmp: i => {
    openCmp = openCmp === +i ? null : +i;
    if (openCmp != null) track('buscar/comparar', 'Comparar');
    renderResults();
    return false;
  },
  sug: (k, d) => {
    const t = $('add').value,
      c = sugCut(t);
    addText(c > 0 ? t.slice(0, c) : '', {k, n: +d.n});
    return false;
  },
  pg: i => {
    hold(`[data-pg="${i}"]`, () => {
      pickG = pickG === +i && !WIDE.matches ? null : +i;
      renderPick();
    });
    return false;
  },
  tog: k => {
    hold(`[data-tog="${k}"]`, () => {
      if (st.list[k]) dropItem(k);
      else TAP.addg(k);
      render();
    });
    return false;
  },
  exp: k => {
    openIt = openIt === k ? null : k;
  },
  inc: k => {
    const g = isGen(k) && M.generic(k);
    st.list[k] = g ? M.step(g, st.list[k], 1) : (st.list[k] || 0) + 1;
  },
  dec: k => {
    const g = isGen(k) && M.generic(k),
      n = g ? M.step(g, st.list[k], -1) : st.list[k] - 1;
    if (n > 0) st.list[k] = n;
    else dropItem(k);
  },
  no: (p, d) => {
    (st.no[d.k] ||= []).push(p);
    toast('Vale, buscamos el siguiente más barato');
    track('lista/no-es-este', 'No es este');
  },
  yes: k => {
    delete st.no[k];
  },
  swap: (k, d) => swapItem(k, d.to),
  way: id => {
    st.opt = id;
    track(`comprar/${id.split('+').length}-supers`, 'Elegir cómo comprar');
  },
  ofs: id => {
    st.offStore = id;
    offShown = 60;
    track('ofertas/filtro', 'Filtro de ofertas');
  },
  pref: (k, d) => {
    if (d.val == null) return false;
    hold(`[data-pref="${k}"][data-val="${d.val}"]`, () => {
      setPref(k, k === 'max' ? +d.val : d.val);
      render();
    });
    return false;
  },
  club: c => {
    setPref('clubs', [...new Set([...pref('clubs'), c])]);
    toast(`Contamos los precios de ${c}`);
  },
  start: id => {
    startList(id);
    toast(`«${cur().name}», lista para empezar`);
    track('listas/empezar', 'Empezar lista');
  },
};
const PRESS = {
  undo: () => {
    undoFn?.();
    undoFn = null;
    $('toast').classList.remove('on');
  },
  demo: () => {
    track('lista/ejemplo', 'Lista de ejemplo');
    addText(EXAMPLE);
    return false;
  },
  lbar: () => {
    location.hash = 'comprar';
    return false;
  },
  editbtn: () => {
    editing = !editing;
  },
  clear: () => {
    const old = st.list,
      no = st.no;
    st.list = {};
    st.no = {};
    st.done = {};
    openIt = null;
    toast('Lista vacía', () => {
      st.list = old;
      st.no = no;
    });
  },
  more: () => {
    shown += 40;
    renderResults();
    return false;
  },
  offmore: () => {
    offShown += 60;
    renderOffers();
    return false;
  },
  finish: () => {
    st.done = {};
    const l = cur();
    if (l) l.last = TODAY;
    toast(l?.every ? `Hecho. La próxima, el ${day(nextOf(l))}` : 'Hecho. La lista queda guardada para la próxima');
    track('comprar/terminada', 'Compra terminada');
    window.scrollTo(0, 0);
  },
  lsbtn: () => {
    openLists();
    return false;
  },
  'm-lists': () => {
    openLists();
    return false;
  },
  lsnew: () => {
    newList();
    track('listas/nueva', 'Lista nueva');
    render();
    $('lsname').value = cur().name;
    $('lsname').focus();
    $('lsname').select();
    return false;
  },
  lsdup: () => {
    newList(cur());
    toast('Copia creada');
    track('listas/duplicar', 'Duplicar lista');
  },
  lsdel: () => {
    dropList(st.cur);
  },
  lsok: () => {
    closeLists();
    return false;
  },
};
function openLists() {
  if (!C) return;
  renderLists();
  const d = $('lists');
  if (d.showModal) d.showModal();
  else d.setAttribute('open', '');
}
/* "Listo": se ve la lista elegida, también si la ventana se abrió desde otra pantalla */
function closeLists() {
  $('lists').close();
  if (!seen('lista') && !seen('comprar')) location.hash = 'lista';
}
document.addEventListener('click', e => {
  if (!e.target.closest('#menu')) $('menu').open = false;
  else if (e.target.closest('a,.mbox button')) $('menu').open = false;
  if (e.target === $('lists')) {
    $('lists').close();
    return;
  } // fuera de la ventana
  const b = e.target.closest('button,[data-exp]');
  if (!b) return;
  const d = b.dataset;
  if (d.openFb) {
    openFeedback();
    return;
  }
  if (!C) return;
  const k = Object.keys(d).find(x => TAP[x]),
    run = k ? TAP[k](d[k], d) : PRESS[b.id] ? PRESS[b.id]() : false;
  if (run !== false) render();
});
document.addEventListener('change', e => {
  const t = e.target,
    d = t.dataset;
  if (d.store) {
    trackStores();
    $('news').hidden = true;
    st.stores = t.checked ? [...new Set([...st.stores, d.store])] : st.stores.filter(s => s !== d.store);
    st.opt = null;
  } else if (d.done) {
    if (t.checked) st.done[d.done] = 1;
    else delete st.done[d.done];
    t.closest('.ln').classList.toggle('done', t.checked);
    $('fin').hidden = !Object.keys(st.done).length;
    save();
    return;
  } else if (d.lock) st.lock[d.lock] = t.checked;
  else if (d.pref === 'home') setPref('home', t.value);
  else if (d.pref === 'clubs') setPref('clubs', t.checked ? [...new Set([...pref('clubs'), t.value])] : pref('clubs').filter(c => c !== t.value));
  else if (t.name === 'lsr') openList(t.value);
  else if (t.id === 'lsname') {
    const l = cur(),
      v = t.value.trim().slice(0, 40);
    if (v) l.name = v;
  } else if (t.id === 'lsevery') {
    const l = cur();
    l.every = +t.value;
    if (l.every && !l.last) l.last = TODAY;
    if (l.every) track('listas/repetir-' + l.every, 'Lista que se repite');
  } else if (t.id === 'maxsave') {
    st.maxSave = t.checked;
    track('maximo-ahorro/' + (t.checked ? 'on' : 'off'), 'Máximo ahorro');
  } else if (t.id === 'allstores') {
    shown = 40;
    renderResults();
    return;
  } else if (['ofk', 'ofc', 'ofm'].includes(t.id)) {
    offShown = 60;
    track('ofertas/filtro', 'Filtro de ofertas');
    renderOffers();
    return;
  } else return;
  render();
});
$('oq').addEventListener(
  'input',
  debounce(() => {
    offShown = 60;
    renderOffers();
  }, 150)
);
$('q').addEventListener(
  'input',
  debounce(() => {
    openCmp = null;
    shown = 40;
    renderResults();
    trackSearch(norm($('q').value.trim()));
  }, 150)
);
$('lsform').addEventListener('submit', e => {
  e.preventDefault();
  document.activeElement?.blur();
  closeLists();
});

/* ---------- opinión: solo si hay dónde recibirla (config.js) ---------- */
const canWrite = !!(CFG.feedbackEndpoint || CFG.owner?.email);
if (!canWrite)
  document.querySelectorAll('[data-open-fb],.fbl').forEach(e => {
    e.hidden = true;
  });
/* sin servidor, la opinión sale del correo de cada persona: no hace falta pedirle su dirección */
const byMail = canWrite && !CFG.feedbackEndpoint;
if (byMail) {
  const m = esc(CFG.owner.email);
  $('fbm').hidden = true;
  $('fbsend').textContent = 'Abrir mi correo';
  $('fbhow').innerHTML =
    `Se abre tu correo con el mensaje ya escrito y solo tienes que enviarlo. ¿No se abre? Escríbenos a <a href="mailto:${m}">${m}</a>.`;
}
function openFeedback() {
  const d = $('fb');
  if (d.showModal) d.showModal();
  else d.setAttribute('open', '');
  track('opinion/abrir', 'Abrir opinión');
}
$('fbform').addEventListener('submit', e => {
  if (e.submitter && e.submitter.value !== 'send') return;
  const r = new FormData(e.target).get('r') || '',
    text = $('fbtext').value.trim(),
    mail = $('fbmail').value.trim();
  if (!r && !text) {
    e.preventDefault();
    toast('Elige una puntuación o escribe algo');
    return;
  }
  if (r) track('opinion/' + r + '-estrellas', 'Valoración');
  if (byMail) {
    location.href = `mailto:${CFG.owner.email}?subject=${encodeURIComponent('Opinión sobre Cesta al mínimo' + (r ? ` (${r} de 5)` : ''))}&body=${encodeURIComponent(text)}`;
    toast('Falta un paso: envía el mensaje desde tu correo');
    return; // lo escrito se queda en el cuadro, por si el correo no se abre
  }
  const body = {
    valoracion: r,
    mensaje: text,
    email: mail,
    supers: sel().join(', '),
    productos_lista: Object.keys(st.list).length,
    fecha: new Date().toISOString(),
  };
  fetch(CFG.feedbackEndpoint, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', Accept: 'application/json'},
    body: JSON.stringify(body),
  })
    .then(x => toast(x.ok ? '¡Gracias por tu opinión!' : 'No se ha podido enviar. Inténtalo más tarde.'))
    .catch(() => toast('No se ha podido enviar. Inténtalo más tarde.'));
  $('fbtext').value = '';
  e.target.reset();
});
try {
  if (matchMedia('(display-mode: standalone)').matches && !sessionStorage.getItem('gc-app')) {
    sessionStorage.setItem('gc-app', '1');
    track('app/instalada', 'Abierta como app');
  }
} catch (e) {}

/* ---------- arranque ---------- */
/* pone al día lo guardado por versiones anteriores */
function migrate() {
  st.names ||= {};
  st.no ||= {};
  st.done ||= {};
  st.pref ||= {};
  if (typeof st.opt !== 'string') st.opt = null;
  delete st.pen;
  if (!Array.isArray(st.lists) || !st.lists.length) {
    st.lists = [{id: 'l1', name: 'Mi lista', every: 0, last: ''}];
    st.cur = 'l1';
  } // la lista de siempre pasa a ser la primera
  if (!cur()) st.cur = st.lists[0].id;
  /* los productos de Condis se guardaban por su nombre; ahora, por su número */
  const old = [...new Set([...st.fav, ...Object.keys(st.list)])].filter(k => k.startsWith('condis:') && !KEY.has(k));
  if (old.length) {
    const by = new Map();
    C.p.forEach(r => {
      if (r[0] === 'condis') by.set(norm(r[2]), 'condis:' + r[1]);
    });
    for (const k of old) {
      const n = by.get(norm(k.slice(7)));
      if (!n) continue;
      st.fav = [...new Set(st.fav.map(x => (x === k ? n : x)))];
      if (st.list[k]) {
        st.list[n] = (st.list[n] || 0) + st.list[k];
        delete st.list[k];
      }
    }
  }
  [...st.fav, ...Object.keys(st.list)].forEach(keepName);
  const on = C.stores.filter(s => s.available).map(s => s.id),
    fresh = st.known && sel().length ? on.filter(s => !st.known.includes(s)) : [];
  if (!st.known && st.stores.length) fresh.push(...on.filter(s => ['consum', 'caprabo', 'bonpreu'].includes(s) && !st.stores.includes(s)));
  st.known = [...new Set([...(st.known || []), ...on])];
  if (fresh.length) {
    $('news').innerHTML = `<b>Novedad:</b> ya puedes comparar también ${join(fresh.map(s => sname(s)))}. <a href="#supers">Añadir a mis súpers</a>`;
    $('news').hidden = false;
  }
}
fetch('data/catalog.json', {cache: 'no-cache'})
  .then(r => (r.ok ? r.json() : Promise.reject(r.status)))
  .then(data => {
    C = data;
    M.init(C, TODAY);
    STORE = Object.fromEntries(C.stores.map(s => [s.id, s]));
    OWN = new Set(C.propias || []);
    PART = C.stores.filter(s => s.available && !C.meta.stores[s.id].n).map(s => s.id);
    M.setOld(C.stores.filter(s => s.available && isOld(s.id)).map(s => s.id));
    M.setClubs(pref('clubs'));
    C.p.forEach((r, i) => {
      if (!dead(i)) KEY.set(r[0] + ':' + r[1], i);
    });
    migrate();
    st.stores = st.stores.filter(s => STORE[s]);
    offerFilters();
    render();
    route();
  })
  .catch(err => {
    $('load').textContent = 'No se han podido cargar los precios. Inténtalo de nuevo más tarde.';
    $('load').hidden = false;
    console.error(err);
  });

if ('serviceWorker' in navigator && location.protocol === 'https:')
  navigator.serviceWorker
    .register('sw.js', {updateViaCache: 'none'})
    .then(r => r.update())
    .catch(() => {});
