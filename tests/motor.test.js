/* Pruebas del motor de la lista: node --test tests/ */
const test = require('node:test'),
  assert = require('node:assert/strict'),
  M = require('../web/motor.js');

/* catálogo de juguete: [cadena, id, nombre, marca, precio, €/ud, ref, cantidad, unidad, promo, antes, foto, alias, folleto, hasta] */
const p = [
  ['mercadona', '1', 'Leche entera Hacendado', 'Hacendado', 0.96, 0.96, 'l', 1, 'l'],
  ['mercadona', '2', 'Leche entera Hacendado, pack de 6', 'Hacendado', 5.76, 0.96, 'l', 6, 'l'],
  ['condis', '3', 'Leche condis entera 1 l', 'Condis', 0.99, 0.99, 'l', 1, 'l'],
  ['mercadona', '4', 'Huevos medianos M', '', 2.85, null, '', 12, 'ud'],
  ['condis', '5', 'Huevos condis 12 unidades', 'Condis', 2.5, null, '', 12, 'ud'],
  ['bonpreu', '6', 'Huevos M/L 24 uds', '', 4.99, null, '', 24, 'ud', '', null, '', '', 1, '2026-12-28'],
  ['mercadona', '7', 'Manzana Golden', '', 0.42, 2, 'kg', 0.21, 'kg'],
  ['caprabo', '8', 'Manzana golden', '', 1.8, 1.8, 'kg', 1, 'kg', '', null, '', '', 1, '2027-01-06'],
  ['mercadona', '9', 'Patatas', '', 4.3, 0.86, 'kg', 5, 'kg'],
  ['condis', '10', 'Patata bolsa 3 kg', '', 4.45, 1.48, 'kg', 3, 'kg'],
  ['mercadona', '11', 'Refresco Coca-Cola', 'Coca-Cola', 2.56, 1.28, 'l', 2, 'l'],
  ['mercadona', '12', 'Refresco cola Hacendado', 'Hacendado', 1.1, 0.55, 'l', 2, 'l'],
  ['condis', '13', 'Refresco coca cola 2 l', 'Coca-Cola', 2.9, 1.45, 'l', 2, 'l', {t: 'nxm', n: 2, m: 1}],
  ['mercadona', '14', 'Queso azul Hacendado', 'Hacendado', 2.1, 10.5, 'kg', 0.2, 'kg'],
  ['mercadona', '15', 'Pan de molde blanco Hacendado', 'Hacendado', 0.8, 1.7, 'kg', 0.46, 'kg'],
  ['mercadona', '16', 'Barra de pan', '', 0.5, 2, 'kg', 0.25, 'kg'],
  ['mercadona', '17', 'Queso lonchas gouda Hacendado', 'Hacendado', 2.05, 6.8, 'kg', 0.3, 'kg'],
  ['lidl', '18', 'Fresas 500 g', '', 5.75, 11.5, 'kg', 0.5, 'kg', {t: 'cada', n: 1, p: 3.99, club: 'Lidl Plus'}],
  ['condis', '19', 'Fresas 500 g', '', 4.5, 9, 'kg', 0.5, 'kg', {t: 'seg', d: 0.5}],
  ['bonpreu', '20', 'Fresas 500 g', '', 4.8, 9.6, 'kg', 0.5, 'kg', {t: 'seg', d: 0.5}, null, '', '', 1, '2026-12-28'],
];
const G = (i, n, e, g, u, q, s, ids, o = {}) => ({i, n, e, g, u, q, s, p: ids, ...o});
const gen = [
  G('leche-entera', 'Leche entera', '🥛', 0, 'l', 1, ['leche'], [0, 1, 2]),
  G('huevos', 'Huevos', '🥚', 0, 'ud', 6, ['docena de huevos'], [3, 4, 5], {l: [6, 'huevos', 'huevos'], d: 2}),
  G('manzanas', 'Manzanas', '🍎', 1, 'kg', 1, ['manzana'], [6, 7], {k: 0.2, w: [1]}),
  G('patatas', 'Patatas', '🥔', 1, 'kg', 3, ['patata'], [8, 9], {k: 0.2}),
  G('refresco-de-cola', 'Refresco de cola', '🥤', 2, 'l', 2, ['cola'], [10, 11, 12], {b: ['coca cola']}),
  G('pan-de-molde', 'Pan de molde', '🍞', 3, 'kg', 0.43, [], [14], {l: [1, 'paquete', 'paquetes']}),
  G('barra-de-pan', 'Barra de pan', '🥖', 3, 'kg', 0.2, ['pan'], [15], {l: [1, 'barra', 'barras']}),
  G('queso-en-lonchas', 'Queso en lonchas', '🧀', 0, 'kg', 0.2, ['queso'], [16]),
  G('fresas', 'Fresas', '🍓', 1, 'kg', 0.5, ['fresa'], [17, 18, 19]),
];
M.init(
  {
    p: p.map(r => [...r, ...Array(15 - r.length).fill('')]),
    gen,
    grupos: ['🥛 Lácteos', '🍎 Fruta', '🥤 Bebidas', '🥖 Pan'],
    ca: {llet: 'leche', sencera: 'entera', ous: 'huevos', pa: 'pan', patates: 'patatas', motlle: 'molde', pomes: 'manzanas'},
  },
  '2026-12-22'
);
const S = ['mercadona', 'condis', 'bonpreu', 'caprabo'];
const read = t => M.parse(t).map(x => (x.wide ? x.wide : `${x.k} ${M.amount(M.generic(x.k), x.n)}${x.unknown ? ' ?' : ''}`));

test('entiende cantidades delante, detrás y sin ellas', () => {
  for (const [t, r] of Object.entries({
    leche: 'g:leche-entera 1 L',
    '2 leche entera': 'g:leche-entera 2 L',
    'leche x3': 'g:leche-entera 3 L',
    '6 litros de leche entera': 'g:leche-entera 6 L',
    'leche 1,5 l': 'g:leche-entera 1,5 L',
    huevos: 'g:huevos 12 huevos',
    '6 huevos': 'g:huevos 6 huevos',
    'media docena de huevos': 'g:huevos 6 huevos',
    'dos docenas de huevos': 'g:huevos 24 huevos',
    'medio kilo de manzanas': 'g:manzanas 500 g',
    'kilo y medio de patatas': 'g:patatas 1,5 kg',
    'patatas 500g': 'g:patatas 500 g',
    '6 manzanas': 'g:manzanas 1,2 kg',
    '2 panes de molde': 'g:pan-de-molde 2 paquetes',
    '3 barras de pan': 'g:barra-de-pan 3 barras',
  }))
    assert.deepEqual(read(t), [r], t);
});
test('separa listas escritas, pegadas, dictadas y en catalán', () => {
  const r = ['g:leche-entera 1 L', 'g:huevos 12 huevos', 'g:pan-de-molde 1 paquete'];
  for (const t of [
    'leche, huevos, pan de molde',
    'leche\nhuevos\npan de molde',
    '1. Leche\n2. Huevos\n3. Pan de molde',
    '- leche\n- huevos\n- pan de molde',
    'leche huevos pan de molde',
    'leche, huevos y pan de molde',
    'Llet sencera, ous i pa de motlle',
  ])
    assert.deepEqual(read(t), r, t);
  assert.deepEqual(read('leche entera seis huevos dos kilos de patatas'), ['g:leche-entera 1 L', 'g:huevos 6 huevos', 'g:patatas 2 kg']);
  assert.deepEqual(read(''), []);
  assert.deepEqual(read(' , ; \n'), []);
});
test('entiende una frase, no solo una lista', () => {
  const r = ['g:leche-entera 1 L', 'g:huevos 12 huevos'];
  for (const t of [
    'Hola, necesito leche y huevos, por favor',
    'Quiero comprar leche y huevos.',
    'Me hace falta leche. También huevos',
    'Se ha acabado la leche y faltan huevos',
    'Lista: leche, huevos',
    'Para casa:\nleche\nhuevos\ngracias',
    'Necessito llet i ous, si us plau',
  ])
    assert.deepEqual(read(t), r, t);
  assert.deepEqual(read('Quiero comprar 2 kg de patatas y media docena de huevos'), ['g:patatas 2 kg', 'g:huevos 6 huevos']);
  assert.deepEqual(read('huevos: 6'), ['g:huevos 6 huevos']);
  assert.deepEqual(read('litros de leche'), ['g:leche-entera 1 L']);
  assert.deepEqual(read('pan: de molde'), ['g:pan-de-molde 1 paquete']);
  assert.deepEqual(read('fruta y refrescos'), ['🍎', '🥤']);
  assert.deepEqual(read('gracias'), []);
});
test('una marca o algo raro se busca tal cual', () => {
  assert.deepEqual(read('coca cola'), ['t:coca cola 2 L']);
  assert.deepEqual(
    M.generic('t:coca cola').p.map(i => p[i][1]),
    ['11', '13']
  ); // no la cola de Hacendado
  assert.deepEqual(
    M.generic('t:queso azul').p.map(i => p[i][1]),
    ['14']
  );
  assert.deepEqual(read('huevos de colores'), ['g:huevos 12 huevos']); // sin resultados: el genérico que contiene
  assert.deepEqual(read('zzz'), ['t:zzz 1 ud ?']);
  assert.deepEqual(read('fruta'), ['🍎']);
});
test('un genérico, pero de una marca', () => {
  const g = M.generic('g:refresco-de-cola@coca-cola');
  assert.equal(g.n, 'Refresco de cola Coca-Cola');
  assert.deepEqual(
    g.p.map(i => p[i][1]),
    ['11', '13']
  );
  assert.equal(g.base.i, 'refresco-de-cola');
  assert.deepEqual(
    M.brands(M.generic('g:refresco-de-cola'), S).map(b => [b.name, b.s.size]),
    [
      ['Coca-Cola', 2],
      ['Hacendado', 1],
    ]
  );
  assert.deepEqual(M.generic('g:leche-entera@noexiste').p, []);
  assert.equal(M.generic('g:noexiste@x'), null);
});
test('lo más barato de cada súper', () => {
  const o = M.options(M.generic('g:leche-entera'), 6, S);
  assert.deepEqual(
    o.map(x => [x.s, +x.cost.toFixed(2)]),
    [
      ['mercadona', 5.76],
      ['condis', 5.94],
    ]
  );
  const h = M.options(M.generic('g:huevos'), 2, S);
  assert.deepEqual(
    h.map(x => [x.s, x.cost]),
    [
      ['condis', 2.5],
      ['mercadona', 2.85],
      ['bonpreu', 4.99],
    ]
  );
  const m = M.options(M.generic('g:manzanas'), 1, S);
  assert.deepEqual(
    m.map(x => [x.s, +x.cost.toFixed(2)]),
    [
      ['caprabo', 1.8],
      ['mercadona', 2.1],
    ]
  ); // al peso y por piezas
  assert.equal(M.options(M.generic('g:manzanas'), 0.5, ['caprabo'])[0].cost, 0.9);
  assert.equal(M.options(M.generic('g:leche-entera'), 1, S, ['mercadona:1'])[0].s, 'condis'); // «No es este»
  assert.equal(M.options(M.generic('t:coca cola'), 2, ['condis'])[0].cost, 2.9); // 2x1
});
test('ofertas: lo que se paga de verdad', () => {
  const P = {
    '3x2': {t: 'nxm', n: 3, m: 2},
    '2x1': {t: 'nxm', n: 2, m: 1},
    '4x3': {t: 'nxm', n: 4, m: 3},
    seg70: {t: 'seg', d: 0.7},
    seg50: {t: 'seg', d: 0.5},
    seg30: {t: 'seg', d: 0.3},
    dos650: {t: 'lote', n: 2, p: 6.5},
    desde3: {t: 'cada', n: 3, p: 2},
    pct20: {t: 'pct', d: 0.2},
    info: {t: 'info', x: 'acumulas 2 €'},
  };
  for (const [pr, of, q, pays] of [
    [3, '3x2', 3, 6],
    [5, 'seg70', 2, 6.5],
    [4, 'seg50', 2, 6], // los tres ejemplos del encargo
    [3, '3x2', 1, 3],
    [3, '3x2', 2, 6],
    [3, '3x2', 4, 9],
    [3, '3x2', 6, 12],
    [3, '2x1', 1, 3],
    [3, '2x1', 2, 3],
    [3, '4x3', 4, 9],
    [3, '4x3', 5, 12],
    [5, 'seg70', 1, 5],
    [5, 'seg70', 3, 11.5],
    [10, 'seg30', 2, 17],
    [4, 'dos650', 1, 4],
    [4, 'dos650', 2, 6.5],
    [4, 'dos650', 3, 10.5],
    [3, 'dos650', 2, 6], // 2 por 6,50 € no puede salir más caro que sin oferta
    [3, 'desde3', 2, 6],
    [3, 'desde3', 3, 6],
    [3, 'desde3', 5, 10],
    [10, 'pct20', 3, 24],
    [10, 'info', 2, 20],
    [3.45, 'seg50', 2, 5.18],
  ])
    assert.equal(M.calc(pr, P[of], q), pays, `${q} × ${pr} € con ${of}`);
  assert.equal(M.calc(2, null, 3), 6);
  assert.equal(M.units(P.seg70), 2);
  assert.equal(M.units(P['4x3']), 4);
  assert.equal(M.units(P.pct20), 1);
});
test('la oferta solo cuenta si se compran las unidades que pide: no se añaden de más', () => {
  const f = M.generic('g:fresas'),
    una = M.options(f, 1, ['condis'])[0],
    dos = M.options(f, 2, ['condis'])[0];
  assert.deepEqual([una.k, una.cost], [1, 4.5]);
  assert.deepEqual([dos.k, dos.cost, dos.full], [2, 6.75, 9]);
});
test('precios de socio: solo para quien tiene la tarjeta', () => {
  const f = M.generic('g:fresas'),
    lidl = () => M.options(f, 1, ['lidl'])[0];
  assert.equal(lidl().cost, 5.75);
  assert.equal(lidl().off.why, 'club');
  assert.equal(lidl().off.p.p, 3.99);
  M.setClubs(['Lidl Plus']);
  assert.equal(lidl().cost, 3.99);
  assert.equal(lidl().off, null);
  M.setClubs([]);
});
test('con precios de hace días no se cuentan sus ofertas; las de folleto, hasta su último día', () => {
  const f = M.generic('g:fresas');
  M.setOld(['condis', 'bonpreu']);
  const c = M.options(f, 2, ['condis'])[0],
    b = M.options(f, 2, ['bonpreu'])[0];
  M.setOld([]);
  assert.deepEqual([c.cost, c.off.why], [9, 'old']);
  assert.deepEqual([b.cost, b.off], [7.2, null]);
});
const mk = cs => cs.map((c, i) => ({k: 'k' + i, by: Object.fromEntries(Object.entries(c).map(([s, cost]) => [s, {cost}]))}));
test('reparto entre súpers', () => {
  let r = M.plan(mk([{a: 5, b: 3}, {a: 2, b: 4}, {a: 1}]), ['a', 'b'], {pen: 1});
  assert.deepEqual(
    r.list.map(c => [c.n, c.tot, c.miss.length]),
    [
      [1, 8, 0],
      [2, 6, 0],
    ]
  );
  assert.equal(r.rec, r.list[1]);
  r = M.plan(
    mk([
      {a: 5, b: 4.5},
      {a: 2, b: 4},
    ]),
    ['a', 'b'],
    {pen: 1}
  );
  assert.equal(r.rec.n, 1); // ahorrar 0,50 € no compensa otro viaje
  r = M.plan(mk([{a: 5}, {b: 2}, {}]), ['a', 'b'], {pen: 5});
  assert.equal(r.rec.n, 2);
  assert.deepEqual(r.none, ['k2']); // primero, encontrarlo todo
  r = M.plan(mk([{a: 1, b: 1}]), ['a', 'b']);
  assert.equal(r.list.length, 1);
  r = M.plan([], ['a']);
  assert.deepEqual(r.list, []);
});
test('cuántos súpers y qué se prefiere', () => {
  const its = mk([
      {a: 5, b: 3, c: 9, d: 9},
      {a: 2, b: 4, c: 9, d: 9},
      {a: 6, b: 6, c: 4.5, d: 9},
      {a: 3, b: 3, c: 3, d: 2.6},
    ]),
    S = ['a', 'b', 'c', 'd'],
    n = o => {
      const r = M.plan(its, S, o);
      return [r.list.map(c => c.tot), r.rec.n];
    };
  assert.deepEqual(n({pen: 0.01}), [[16, 14, 12.5, 12.1], 4]); // pagar lo mínimo
  assert.deepEqual(n({pen: 1}), [[16, 14, 12.5, 12.1], 3]);
  assert.deepEqual(n({pen: 3}), [[16, 14, 12.5, 12.1], 1]); // con 3 € por súper de más, no compensa
  assert.deepEqual(n({pen: 0.01, max: 2}), [[16, 14], 2]);
  assert.deepEqual(n({pen: 0.01, max: 1}), [[16], 1]);
});
test('del súper de siempre solo se sale si compensa', () => {
  const its = mk([
      {a: 5, b: 4.9, c: 1},
      {a: 5, b: 4.9, c: 5.2},
    ]),
    S = ['b', 'c', 'a'],
    go = o => M.plan(its, S, o).rec;
  assert.deepEqual([go({pen: 3}).stores, go({pen: 3}).tot], [['c'], 6.2]);
  assert.deepEqual(go({pen: 3, home: 'a'}).stores, ['c']); // cambiar de súper ahorra 3,80 €
  assert.deepEqual(go({pen: 8, home: 'a'}).stores, ['a']); // pero no si se pide más
  assert.deepEqual(M.plan(its, ['b', 'a'], {pen: 3, home: 'a'}).rec.stores, ['a']); // ni por 0,20 €
  assert.deepEqual(go({pen: 0.01, home: 'a'}).stores, ['b', 'c']);
  assert.ok(!M.plan(its, S, {pen: 8, home: 'a'}).list.some(c => c.n === 1 && c.stores[0] === 'a')); // no es el más barato, pero es el que recomendamos
  const tie = M.plan(mk([{a: 2, b: 2}, {b: 1}]), ['b', 'a'], {pen: 0.01, home: 'a'}).rec; // a igual precio, lo menos posible fuera
  assert.deepEqual(tie.stores, ['b']);
});
test('el reparto es el mejor posible: igual que probarlo todo a mano', () => {
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647,
    S = ['a', 'b', 'c', 'd', 'e', 'f'];
  for (let round = 0; round < 60; round++) {
    const its = mk(Array.from({length: 9}, () => Object.fromEntries(S.filter(() => rnd() < 0.8).map(s => [s, Math.round(rnd() * 900 + 50) / 100])))),
      some = its.filter(x => Object.keys(x.by).length);
    const r = M.plan(its, S, {pen: 0.01});
    for (const c of r.list) {
      let best = null;
      for (let m = 1; m < 64; m++) {
        const sub = S.filter((_, i) => (m >> i) & 1);
        if (sub.length > c.n) continue;
        let tot = 0,
          miss = 0;
        for (const x of some) {
          const v = Math.min(...sub.map(s => x.by[s]?.cost ?? Infinity));
          v === Infinity ? miss++ : (tot += v);
        }
        if (!best || miss < best.miss || (miss === best.miss && tot < best.tot - 1e-9)) best = {miss, tot};
      }
      assert.equal(c.miss.length, best.miss);
      assert.ok(Math.abs(c.tot - best.tot) < 0.006, `${c.tot} ${best.tot}`);
      assert.ok(Math.abs(c.asg.reduce((t, a) => t + a.o.cost, 0) - c.tot) < 0.006); // lo que se enseña suma lo que se dice
    }
  }
});
test('ahorro frente al súper de siempre, contando solo lo que tiene', () => {
  const its = mk([{a: 5, b: 3}, {a: 2, b: 4}, {b: 1}]),
    r = M.plan(its, ['a', 'b'], {pen: 0.01}),
    c = r.rec;
  assert.deepEqual(M.versus(c, its, 'a'), {v: 2, tot: 7, n: 2, lack: 1});
  assert.deepEqual(M.versus(c, its, 'b'), {v: 2, tot: 8, n: 3, lack: 0});
});
test('más y menos', () => {
  const l = M.generic('g:leche-entera'),
    m = M.generic('g:manzanas');
  assert.equal(M.step(l, 1, 1), 2);
  assert.equal(M.step(l, 1.5, 1), 2);
  assert.equal(M.step(l, 1.5, -1), 1);
  assert.equal(M.step(l, 1, -1), 0);
  assert.equal(M.step(m, 1, -1), 0.5);
  assert.equal(M.step(m, 0.5, -1), 0);
});
test('sugerencias', () => {
  assert.equal(M.suggest('hue')[0].g.i, 'huevos');
  assert.equal(M.suggest('3 lech')[0].n, 3);
  assert.equal(M.suggest('llet')[0].g.i, 'leche-entera');
  assert.deepEqual(M.suggest('xyz'), []);
});
test('cuánto se ahorra en un producto de un súper a otro', () => {
  const o = (cost, got, u = 'kg') => ({cost, got, u});
  assert.equal(M.saving([o(2, 1)]), null);
  let r = M.saving([o(2.85, 12, 'ud'), o(3.69, 12, 'ud')]);
  assert.equal(r.v.toFixed(2), '0.84');
  assert.equal(r.many, false);
  r = M.saving([o(2.49, 0.25), o(2.5, 0.25), o(8.49, 0.5)]);
  assert.equal(r.v.toFixed(2), '0.01'); // el de medio kilo no cuenta: trae el doble
  r = M.saving([o(2.2, 1), o(3.9, 1.4)]);
  assert.equal(r.per, 'kilo');
  assert.equal(r.v.toFixed(2), '0.59');
  assert.equal(M.saving([o(0.69, 0.39), o(0.9, 0.9)]), null); // cuesta más, pero por kilo sale mejor
  assert.equal(M.saving([{cost: 1}, {cost: 1.5}]).v, 0.5); // un producto concreto, con marca
  const f = [
    {s: 'mercadona', cost: 1},
    {s: 'condis', cost: 1.2},
    {s: 'caprabo', cost: 5},
  ];
  assert.equal(M.saving(f, ['caprabo']).v.toFixed(2), '0.20'); // de Caprabo solo está el folleto: no se presume de 4 €
  assert.equal(M.saving([f[0], f[2]], ['caprabo']), null);
});
