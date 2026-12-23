# cesta-precios

Base de datos de productos y precios de supermercados españoles, actualizada cada día de forma automática con GitHub Actions. Es la fuente de datos de la app *Cesta al mínimo* (comparador + lista de la compra con reparto óptimo entre súpers).

## Estado por cadena

| Cadena | Estado | Cómo se obtiene |
|---|---|---|
| Mercadona | ✅ Listo (~5.000 productos) | API JSON de tienda.mercadona.es, por almacén (`MERCADONA_WH`, por defecto `bcn1`) |
| Dia | ⛔ En pausa | Su API bloquea el acceso automático (Akamai). No se salta esa protección: hace falta permiso o un acuerdo de datos con Dia |
| Alcampo | ⛔ En pausa | Su robots.txt lo permite, pero responde con un desafío anti-robots a los servidores de GitHub. Scraper listo (`python run.py alcampo`) |
| Condis | ✅ Listo | Páginas de categoría de compraonline.condis.es con un navegador normal (`scrapers/render.py`), hasta el final de cada listado |
| Carrefour | ⏳ Con permiso, a falta de acceso | Su web responde 403 (protección anti-robots) a los servidores de GitHub y no se salta: hace falta que abran el acceso. Scraper listo (`python run.py carrefour`): API de listados por categorías, con precio tachado y promociones |
| Aldi | ✅ Listo (~2.500 productos) | Páginas de `aldi.es/productos` y `aldi.es/ofertas` |
| La Sirena | ✅ Listo (~800 productos) | API pública de catálogo de lasirena.es |
| Ametller Origen | ✅ Listo (~3.300 productos) | Páginas de categoría de su tienda online |
| bonÀrea | ✅ Listo (~800 productos) | Páginas de categoría de bonarea-online.com con un navegador normal |
| Consum | 📰 Ofertas del folleto | Su robots.txt prohíbe leer la API de la tienda (`/api/`): solo el folleto público (`data/folletos/`) |
| Caprabo | 📰 Ofertas del folleto | Su tienda online bloquea el acceso automático: solo el folleto público (`data/folletos/`) |
| Bonpreu-Esclat | 📰 Ofertas del folleto | Su tienda online responde con un desafío anti-robots: solo el folleto público (`data/folletos/`). El scraper de la tienda está listo (`python run.py bonpreu`) para cuando haya permiso |
| Lidl | ✅ Listo, solo ofertas de la semana (~120) | No tiene catálogo online de alimentación: se leen las ofertas de la semana que publica en `lidl.es/c/alimentacion` |
| Plusfresc | ✅ Listo (~5.600 productos) | Tienda online compra.plusfresc.cat (sin robots.txt), con un navegador normal y los precios de su zona por defecto (Lleida) |

Aldi, Lidl, La Sirena, Ametller Origen, bonÀrea, Condis y Plusfresc permiten la lectura (su `robots.txt` lo permite o no tienen), pero no han dado un permiso expreso. Si alguna pide que se retiren sus datos, basta con quitarla de `DEFAULT` en `run.py` y borrar su archivo de `data/latest`.

### Control de los precios leídos

El 23 de diciembre de 2026 la primera lectura real de tres cadenas confundió el precio por kilo con el del envase. Desde entonces:

- `run.py` descarta los precios «de antes» que en realidad son el precio por kilo o litro (`clean_previous`).
- `build_web_data.py` compara cada cadena con las demás: si el precio por kilo, litro o unidad de sus productos genéricos sale a menos de la mitad o a más del doble, esa cadena **no se publica** hasta revisarla y queda un aviso en la ejecución de GitHub (`cadenas_raras` en `genericos.py`).
- Una cadena con precios de hace más de 14 días deja de publicarse hasta que se pueda leer otra vez (`CADUCA`). Con precios de hace 2 días o más, la web avisa y no cuenta sus ofertas: pueden haber terminado.

## Ofertas

`ofertas.py` convierte lo que escribe cada cadena («2ªu 50%», «Llévate 3 y paga 2», «2x6,50€») en condiciones: tipo, unidades que hay que llevarse, descuento o precio, y si hace falta una tarjeta o app. La web nunca interpreta textos: recibe las condiciones y `calc` (`web/motor.js`) echa la cuenta.

| Tipo | Ejemplo | Cómo se cuenta |
|---|---|---|
| `nxm` | 3x2, 2x1, «Llévate 3 y paga 2» | Pagas `m` de cada `n`; las que sobran, a precio normal |
| `seg` | 2ª unidad −70 % | Una de cada dos, con descuento |
| `lote` | 2x6,50 €, «Dto 1,39 € comprando 2» | `n` unidades por `p` euros |
| `cada` | «A partir de 3, 0,89 € cada una» | A ese precio si llegas a `n` |
| `pct` | −20 % (solo folletos) | Sobre el precio de antes |
| `info` | «acumulas 1 € en la tarjeta» | Se enseña, no se cuenta |

- El precio de un producto es siempre el que paga cualquiera por una unidad. Lo que es solo para socios (Lidl Plus, Club Ametller Origen) va como oferta con `club`, y solo se cuenta si el usuario dice que tiene esa tarjeta.
- Una oferta solo se aplica si la lista ya llega a las unidades que pide. Si falta poco, se avisa, pero nunca se añade nada.
- Si una cadena estrena una forma de escribir sus ofertas, se añade en `ofertas.py` con un caso en `tests/test_ofertas.py`. Si aparecen muchos textos que no se saben contar, queda un aviso en la ejecución de GitHub.

## Folletos de ofertas

Cada folleto es un archivo en `data/folletos/<cadena>-<fecha de inicio>.json`:

```json
{"store": "consum", "title": "Oferta de Navidad", "from": "2026-12-17", "to": "2027-01-06", "url": "https://… (folleto original)", "area": "Tiendas Consum de Barcelona",
 "offers": [{"name": "Cerveza 12x25 cl", "brand": "Estrella Damm", "size": 3.0, "unit": "l", "price": 6.96, "prev": 8.37, "page": 12}]}
```

- `promo`: oferta que baja el ticket (`2ª unidad -70%`, `3x2`, `2x6,50€`). `club`: ahorro que se acumula en la tarjeta; se muestra, pero no se descuenta del total.
- `from` / `to` en una oferta: si vale menos días que el folleto. Cuando pasa su último día, la web la retira sola.
- `note` (en el folleto): aclaración que se enseña en la web. Bonpreu-Esclat solo da el precio medio «comprant-ne 2»; el de 1 unidad se calcula: medio × 2 ÷ (2 − descuento), y en el 3x2, medio × 3 ÷ 2.
- `eans`: códigos de barras, si el folleto los trae; sirven para emparejar con otras cadenas.
- Solo se recogen datos (producto, precio, condiciones y fechas), nunca las fotos ni los textos del folleto, y siempre con enlace al original.
- Al subir o cambiar un archivo de esa carpeta, la web se publica sola con las ofertas nuevas.

## Puesta en marcha

1. Sube este proyecto a un repositorio de GitHub.
2. En el repositorio: **Settings → Actions → General → Workflow permissions → Read and write**.
3. **Settings → Pages → Source: GitHub Actions** (para publicar la web).
4. Pestaña **Actions → Actualizar precios → Run workflow** para la primera ejecución (la primera tarda más porque pide la ficha de cada producto de Mercadona para tener marca y EAN; después solo las de los productos nuevos).
5. A partir de ahí se ejecuta solo cada día a las 03:13 UTC (04:13 en España en invierno).

## La web

Está en `web/` (HTML, CSS y JavaScript sin dependencias, instalable en el móvil como app). Cada ejecución diaria genera `web/data/catalog.json` y la publica en GitHub Pages: `https://<tu-usuario>.github.io/<repositorio>/`.

| Archivo | Qué hay |
|---|---|
| `motor.js` | Las cuentas, sin nada de pantalla: entender lo escrito, ofertas, lo más barato de cada súper y el reparto |
| `base.js` | Lo que se guarda en el móvil, fechas, productos y cómo se enseña cada cosa |
| `catalogo.js` | Súpers, Buscar y comparar, Ofertas y Mi armario |
| `lista.js` | Mi lista, las secciones y las listas guardadas |
| `comprar.js` | Dónde comprar y las preferencias |
| `app.js` | Arranque, cambio de pantalla y lo que pasa al tocar |

Son tres pasos, siempre a la vista:

1. **Súpers**: el usuario elige en qué cadenas compra; todo lo demás se limita a ellas.
2. **Mi lista**: se escribe lo que hace falta sin marcas («leche entera, 6 huevos, 2 kg de patatas», también en catalán, pegado de otra app o dictado). Cada producto es una tarjeta con su precio en cada súper, del más barato al más caro, cuánto más cuesta en los demás (en rojo) y cuánto se ahorra (en amarillo). «Ver productos» enseña cuál es en cada súper, con su foto, y permite cambiarlo.
3. **Dónde comprar**: cuánto se ahorra en total y por qué, las maneras de hacer la compra (todo en un súper o repartida) y qué coger en cada uno, con lo que costaría en el otro. En «Cómo hemos hecho la cuenta» están las fechas, las ofertas contadas y sin contar y las cantidades que no son exactas.

En **Ofertas** están las promociones y bajadas de precio, con filtros por súper, tipo, sección y «solo lo de mi lista». En el menú: **Buscar y comparar**, **Mi armario** (los productos de siempre; con *Máximo ahorro* se comparan con los de cualquier marca), **Mis listas** (varias, con nombre, que se pueden duplicar y repetir cada semana) y **Mis preferencias**.

**Preferencias** (`PRI` y `prefs` en `comprar.js`): cuántos súpers como mucho, cuánto tiene que ahorrar cada súper de más (0,01 €, 3 € u 8 €), el súper de siempre (el ahorro se cuenta frente a él) y las tarjetas de socio.

**Comparar** enseña cuatro grados y nunca los mezcla: el mismo producto, el mismo en otro tamaño, la marca blanca equivalente (mismo genérico, de la marca del súper) y los parecidos.

El ahorro de un producto solo cuenta los súpers donde te llevas una cantidad parecida (hasta un 35 % más). Si todos los demás traen más, se compara el precio por kilo o litro (`saving` en `motor.js`).

### Productos genéricos

`genericos.py` tiene una tabla con unos 430 productos sin marca (leche entera, huevos, arroz…). Cada fila dice qué cantidad se compra normalmente, qué palabras debe tener el nombre, cuáles no, y cómo lo llama la gente. `build_web_data.py` la usa para saber qué productos de cada cadena valen para cada genérico, y `web/motor.js` hace el resto en el móvil: entender lo escrito, elegir y repartir.

- **Si la web elige un producto equivocado**, se añade una palabra a la columna «excluye» de su fila y un caso en `tests/test_genericos.py`.
- Lo que no está en la tabla se busca por texto en todos los nombres («queso azul», «champú anticaspa»).
- Dentro de un súper, llevarse más cantidad por casi el mismo precio cuenta a favor; entre súpers se compara lo que se paga de verdad.
- Primero se intenta comprar todo; después, el menor precio. `plan` prueba todas las combinaciones de súpers, así que no hay ninguna más barata; una prueba lo compara con hacerlo a mano.
- `leche-entera@pascual` es el genérico de una sola marca: solo se comparan los súpers que la tienen.

Las equivalencias las calcula `build_web_data.py`: mismo EAN, o misma marca + mismas palabras + mismo formato = mismo producto; sin el formato = otro tamaño; nombre parecido + formato parecido = alternativa. Las marcas se reconocen con `brands.py` y las propias de cada cadena están en `PROPIAS`.

Probar en local sin datos reales:

```bash
python tools/demo_data.py /tmp/demo && python build_web_data.py --src /tmp/demo
python -m http.server --directory web   # abre http://localhost:8000
```

## Estadísticas, opiniones y textos legales

Todo se configura en `web/config.js`:

- `goatcounter`: código de tu cuenta gratuita de [GoatCounter](https://www.goatcounter.com/) (estadísticas sin cookies). Registra páginas vistas y eventos: súpers elegidos, búsquedas, productos guardados, listas calculadas, tramo de ahorro mostrado, uso de Máximo ahorro, valoraciones y si se abre como app instalada.
- `feedbackEndpoint`: dirección de un formulario que acepte JSON (por ejemplo [Formspree](https://formspree.io/)). Si está vacío, el botón de opinión abre el correo de `owner.email`. Si tampoco hay correo, el botón no se enseña: nadie recibiría el mensaje.
- `owner`: tus datos (nombre, NIF, dirección y correo), que aparecen en `privacidad.html` y `aviso-legal.html`. Mientras falten, esas páginas lo marcan en rojo.

## En tu ordenador

```bash
pip install -r requirements.txt
python run.py mercadona --details   # o: python run.py  (todas)
python build_db.py                  # crea data/cesta.db (SQLite)
python -m unittest discover -s tests
node --test tests/motor.test.js     # el motor de la lista
python -m unittest tests.test_web   # la web en un navegador (después de build_web_data.py)
npx prettier --write web/*.js       # formato del código
```

## Datos que genera

- `data/latest/<cadena>.json`: catálogo actual completo.
- `data/history/AAAA-MM-DD/<cadena>.csv.gz`: foto diaria de precios, para ver la evolución.
- `data/cesta.db`: SQLite con las tablas `products`, `prices` (historial) y `stores`. También se adjunta como artefacto en cada ejecución.

Mismos campos para todas las cadenas:

| Campo | Ejemplo |
|---|---|
| `store`, `store_product_id` | `mercadona`, `4740` |
| `name`, `brand`, `ean` | `Aceite de oliva virgen extra Hacendado`, `Hacendado`, `8480000…` |
| `category`, `subcategory` | `Aceite, especias y salsas`, `Aceite, vinagre y sal > Aceite de oliva` |
| `price` | `4.00` (€ el artículo) |
| `size`, `size_unit` | `1.0`, `l` |
| `price_per_unit`, `reference_unit` | `4.00`, `l` (para comparar formatos distintos) |
| `previous_price`, `promo` | precio anterior y texto de la oferta, si hay |
| `image`, `url`, `scraped_at` | |

Las cadenas que se ejecutan cada día están en `DEFAULT` dentro de `run.py`. Antes de pedir nada se lee el `robots.txt` de cada web y solo se usan las rutas permitidas. Si una web responde con un bloqueo o un desafío anti-robots, el scraper se detiene y no intenta saltarlo.

Si una cadena devuelve muchos menos productos de lo normal (web caída o cambio de diseño), **no se sobrescriben** sus datos del día anterior y el aviso queda en el registro de Actions.

## Consultas útiles

```sql
-- Leche semidesnatada más barata por litro en cada cadena
SELECT store, name, price, price_per_unit FROM products
WHERE name LIKE '%leche semidesnatada%' ORDER BY price_per_unit LIMIT 20;

-- Productos que han subido de precio esta semana
SELECT p.store, p.name, a.price AS antes, b.price AS ahora
FROM prices a JOIN prices b USING (store, store_product_id) JOIN products p USING (store, store_product_id)
WHERE a.day = date('now','-7 day') AND b.day = date('now') AND b.price > a.price;
```

## Próximos pasos

1. Lectura automática de los folletos cada semana. El de Bonpreu-Esclat lleva el texto en la página (se puede leer sin IA); los de Consum y Caprabo hay que leerlos mirando la página.
2. Pantalla de inicio, ficha de producto con la evolución del precio y marcas preferidas para toda la lista.
3. Base de datos y cuentas (Supabase), cuando haga falta sincronizar listas, mandar avisos o corregir datos sin tocar el código. El repositorio crece unos 2 MB al día con los precios: conviene moverlos antes de llegar a 1 GB.
4. Asistente con IA sobre el mismo motor: la IA entiende y explica; los precios y totales los calcula siempre `motor.js`.

## Uso responsable

Los scrapers solo leen información pública de precios, sin iniciar sesión ni datos personales, con pausas entre peticiones y una sola pasada al día. Revisa las condiciones de uso de cada web y consulta con un abogado antes de usar estos datos con fines comerciales.
