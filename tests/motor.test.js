/* Pruebas del motor de la lista: node --test tests/ */
const test = require('node:test'), assert = require('node:assert/strict'), M = require('../web/motor.js');

/* catálogo de juguete: [cadena, id, nombre, marca, precio, €/ud, ref, cantidad, unidad, promo, antes, foto, alias, folleto, hasta] */
const p = [
  ['mercadona', '1', 'Leche entera Hacendado', 'Hacendado', .96, .96, 'l', 1, 'l'],
  ['mercadona', '2', 'Leche entera Hacendado, pack de 6', 'Hacendado', 5.76, .96, 'l', 6, 'l'],
  ['condis', '3', 'Leche condis entera 1 l', 'Condis', .99, .99, 'l', 1, 'l'],
  ['mercadona', '4', 'Huevos medianos M', '', 2.85, null, '', 12, 'ud'],
  ['condis', '5', 'Huevos condis 12 unidades', 'Condis', 2.5, null, '', 12, 'ud'],
  ['bonpreu', '6', 'Huevos M/L 24 uds', '', 4.99, null, '', 24, 'ud', '', null, '', '', 1, '2026-12-28'],
  ['mercadona', '7', 'Manzana Golden', '', .42, 2, 'kg', .21, 'kg'],
  ['caprabo', '8', 'Manzana golden', '', 1.8, 1.8, 'kg', 1, 'kg', '', null, '', '', 1, '2027-01-06'],
  ['mercadona', '9', 'Patatas', '', 4.3, .86, 'kg', 5, 'kg'],
  ['condis', '10', 'Patata bolsa 3 kg', '', 4.45, 1.48, 'kg', 3, 'kg'],
  ['mercadona', '11', 'Refresco Coca-Cola', 'Coca-Cola', 2.56, 1.28, 'l', 2, 'l'],
  ['mercadona', '12', 'Refresco cola Hacendado', 'Hacendado', 1.1, .55, 'l', 2, 'l'],
  ['condis', '13', 'Refresco coca cola 2 l', 'Coca-Cola', 2.9, 1.45, 'l', 2, 'l', '2x1'],
  ['mercadona', '14', 'Queso azul Hacendado', 'Hacendado', 2.1, 10.5, 'kg', .2, 'kg'],
  ['mercadona', '15', 'Pan de molde blanco Hacendado', 'Hacendado', .8, 1.7, 'kg', .46, 'kg'],
  ['mercadona', '16', 'Barra de pan', '', .5, 2, 'kg', .25, 'kg'],
  ['mercadona', '17', 'Queso lonchas gouda Hacendado', 'Hacendado', 2.05, 6.8, 'kg', .3, 'kg'],
];
const G = (i, n, e, g, u, q, s, ids, o = {}) => ({i, n, e, g, u, q, s, p: ids, ...o});
const gen = [
  G('leche-entera', 'Leche entera', '🥛', 0, 'l', 1, ['leche'], [0, 1, 2]),
  G('huevos', 'Huevos', '🥚', 0, 'ud', 6, ['docena de huevos'], [3, 4, 5], {l: [6, 'huevos', 'huevos'], d: 2}),
  G('manzanas', 'Manzanas', '🍎', 1, 'kg', 1, ['manzana'], [6, 7], {k: .2, w: [1]}),
  G('patatas', 'Patatas', '🥔', 1, 'kg', 3, ['patata'], [8, 9], {k: .2}),
  G('refresco-de-cola', 'Refresco de cola', '🥤', 2, 'l', 2, ['cola'], [10, 11, 12], {b: ['coca cola']}),
  G('pan-de-molde', 'Pan de molde', '🍞', 3, 'kg', .43, [], [14], {l: [1, 'paquete', 'paquetes']}),
  G('barra-de-pan', 'Barra de pan', '🥖', 3, 'kg', .2, ['pan'], [15], {l: [1, 'barra', 'barras']}),
  G('queso-en-lonchas', 'Queso en lonchas', '🧀', 0, 'kg', .2, ['queso'], [16]),
];
M.init({p: p.map(r => [...r, ...Array(15 - r.length).fill('')]), gen, grupos: ['🥛 Lácteos', '🍎 Fruta', '🥤 Bebidas', '🥖 Pan'], ca: {llet: 'leche', sencera: 'entera', ous: 'huevos', pa: 'pan', patates: 'patatas', motlle: 'molde', pomes: 'manzanas'}}, '2026-12-22');
const S = ['mercadona', 'condis', 'bonpreu', 'caprabo'];
const read = t => M.parse(t).map(x => x.wide ? x.wide : `${x.k} ${M.amount(M.generic(x.k), x.n)}${x.unknown ? ' ?' : ''}`);

test('entiende cantidades delante, detrás y sin ellas', () => {
  for (const [t, r] of Object.entries({
    'leche': 'g:leche-entera 1 L', '2 leche entera': 'g:leche-entera 2 L', 'leche x3': 'g:leche-entera 3 L', '6 litros de leche entera': 'g:leche-entera 6 L', 'leche 1,5 l': 'g:leche-entera 1,5 L',
    'huevos': 'g:huevos 12 huevos', '6 huevos': 'g:huevos 6 huevos', 'media docena de huevos': 'g:huevos 6 huevos', 'dos docenas de huevos': 'g:huevos 24 huevos',
    'medio kilo de manzanas': 'g:manzanas 500 g', 'kilo y medio de patatas': 'g:patatas 1,5 kg', 'patatas 500g': 'g:patatas 500 g', '6 manzanas': 'g:manzanas 1,2 kg', '2 panes de molde': 'g:pan-de-molde 2 paquetes', '3 barras de pan': 'g:barra-de-pan 3 barras',
  })) assert.deepEqual(read(t), [r], t);
});
test('separa listas escritas, pegadas, dictadas y en catalán', () => {
  const r = ['g:leche-entera 1 L', 'g:huevos 12 huevos', 'g:pan-de-molde 1 paquete'];
  for (const t of ['leche, huevos, pan de molde', 'leche\nhuevos\npan de molde', '1. Leche\n2. Huevos\n3. Pan de molde', '- leche\n- huevos\n- pan de molde', 'leche huevos pan de molde', 'leche, huevos y pan de molde', 'Llet sencera, ous i pa de motlle']) assert.deepEqual(read(t), r, t);
  assert.deepEqual(read('leche entera seis huevos dos kilos de patatas'), ['g:leche-entera 1 L', 'g:huevos 6 huevos', 'g:patatas 2 kg']);
  assert.deepEqual(read(''), []); assert.deepEqual(read(' , ; \n'), []);
});
test('una marca o algo raro se busca tal cual', () => {
  assert.deepEqual(read('coca cola'), ['t:coca cola 2 L']);
  assert.deepEqual(M.generic('t:coca cola').p.map(i => p[i][1]), ['11', '13']);          // no la cola de Hacendado
  assert.deepEqual(M.generic('t:queso azul').p.map(i => p[i][1]), ['14']);
  assert.deepEqual(read('huevos de colores'), ['g:huevos 12 huevos']);                    // sin resultados: el genérico que contiene
  assert.deepEqual(read('zzz'), ['t:zzz 1 ud ?']); assert.deepEqual(read('fruta'), ['🍎']);
});
test('lo más barato de cada súper', () => {
  const o = M.options(M.generic('g:leche-entera'), 6, S); assert.deepEqual(o.map(x => [x.s, +x.cost.toFixed(2)]), [['mercadona', 5.76], ['condis', 5.94]]);
  const h = M.options(M.generic('g:huevos'), 2, S); assert.deepEqual(h.map(x => [x.s, x.cost]), [['condis', 2.5], ['mercadona', 2.85], ['bonpreu', 4.99]]);
  const m = M.options(M.generic('g:manzanas'), 1, S); assert.deepEqual(m.map(x => [x.s, +x.cost.toFixed(2)]), [['caprabo', 1.8], ['mercadona', 2.1]]);   // al peso y por piezas
  assert.equal(M.options(M.generic('g:manzanas'), .5, ['caprabo'])[0].cost, .9);
  assert.equal(M.options(M.generic('g:leche-entera'), 1, S, ['mercadona:1'])[0].s, 'condis');                       // «No es este»
  assert.equal(M.options(M.generic('t:coca cola'), 2, ['condis'])[0].cost, 2.9);                                  // 2x1
});
test('promociones', () => {
  const c = (t, q, pr = 10) => +M.calc(pr, M.parsePromo(t), q).toFixed(2);
  assert.equal(c('3x2', 3), 20); assert.equal(c('3x2', 4), 30); assert.equal(c('2ª unidad -50%', 2), 15); assert.equal(c('Segunda Unidad 70%', 3), 23); assert.equal(c('2x6,50€', 2, 4), 6.5); assert.equal(c('Acumula 2€ en tu tarjeta', 2), 20);
});
test('reparto entre súpers', () => {
  const mk = (cs) => cs.map((c, i) => ({k: 'k' + i, by: Object.fromEntries(Object.entries(c).map(([s, cost]) => [s, {cost}]))}));
  let r = M.plan(mk([{a: 5, b: 3}, {a: 2, b: 4}, {a: 1}]), ['a', 'b'], 1);
  assert.deepEqual(r.list.map(c => [c.n, c.tot, c.miss.length, c.save]), [[1, 8, 0, 0], [2, 6, 0, 2]]); assert.equal(r.rec, 1);
  r = M.plan(mk([{a: 5, b: 4.5}, {a: 2, b: 4}]), ['a', 'b'], 1); assert.equal(r.list[r.rec].n, 1);                 // ahorrar 0,50 € no compensa otro viaje
  r = M.plan(mk([{a: 5}, {b: 2}, {}]), ['a', 'b'], 5); assert.equal(r.list[r.rec].n, 2); assert.deepEqual(r.none, ['k2']);   // primero, encontrarlo todo
  r = M.plan(mk([{a: 1, b: 1}]), ['a', 'b'], 1); assert.equal(r.list.length, 1);
  r = M.plan([], ['a'], 1); assert.deepEqual(r.list, []);
});
test('más y menos', () => {
  const l = M.generic('g:leche-entera'), m = M.generic('g:manzanas');
  assert.equal(M.step(l, 1, 1), 2); assert.equal(M.step(l, 1.5, 1), 2); assert.equal(M.step(l, 1.5, -1), 1); assert.equal(M.step(l, 1, -1), 0); assert.equal(M.step(m, 1, -1), .5); assert.equal(M.step(m, .5, -1), 0);
});
test('sugerencias', () => {
  assert.equal(M.suggest('hue')[0].g.i, 'huevos'); assert.equal(M.suggest('3 lech')[0].n, 3); assert.equal(M.suggest('llet')[0].g.i, 'leche-entera'); assert.deepEqual(M.suggest('xyz'), []);
});
test('cuánto se ahorra en un producto de un súper a otro', () => {
  const o = (cost, got, u = 'kg') => ({cost, got, u});
  assert.equal(M.saving([o(2, 1)]), null);
  let r = M.saving([o(2.85, 12, 'ud'), o(3.69, 12, 'ud')]); assert.equal(r.v.toFixed(2), '0.84'); assert.equal(r.many, false);
  r = M.saving([o(2.49, .25), o(2.5, .25), o(8.49, .5)]); assert.equal(r.v.toFixed(2), '0.01');   // el de medio kilo no cuenta: trae el doble
  r = M.saving([o(2.2, 1), o(3.9, 1.4)]); assert.equal(r.per, 'kilo'); assert.equal(r.v.toFixed(2), '0.59');
  assert.equal(M.saving([o(.69, .39), o(.9, .9)]), null);                                       // cuesta más, pero por kilo sale mejor
  assert.equal(M.saving([{cost: 1}, {cost: 1.5}]).v, .5);                                        // un producto concreto, con marca
});
