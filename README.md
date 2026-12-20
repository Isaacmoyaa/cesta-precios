# cesta-precios

Base de datos de productos y precios de supermercados españoles, actualizada cada día de forma automática con GitHub Actions. Es la fuente de datos de la app *Cesta al mínimo* (comparador + lista de la compra con reparto óptimo entre súpers).

## Estado por cadena

| Cadena | Estado | Cómo se obtiene |
|---|---|---|
| Mercadona | ✅ Listo (~5.000 productos) | API JSON de tienda.mercadona.es, por almacén (`MERCADONA_WH`, por defecto `bcn1`) |
| Dia | ⛔ En pausa | Su API bloquea el acceso automático (Akamai). No se salta esa protección: hace falta permiso o un acuerdo de datos con Dia |
| Alcampo | ⛔ En pausa | Su robots.txt lo permite, pero responde con un desafío anti-robots a los servidores de GitHub. Scraper listo (`python run.py alcampo`) |
| Condis | 🧪 Beta | Páginas de categoría de compraonline.condis.es (su robots.txt lo permite); diagnóstico en el registro de la primera ejecución |
| Consum | ⛔ Pendiente de permiso | Su robots.txt prohíbe leer su API (`/api/`) |
| Bonpreu-Esclat | ⛔ En pausa | Responde con un desafío anti-robots a los servidores de GitHub. El scraper está listo (`python run.py bonpreu`) para cuando haya permiso |
| Carrefour | ✅ Con permiso de la cadena | API de listados por categorías (`/cloud-api/plp-food-papi`), con precio tachado y promociones |
| Lidl, Plusfresc | ⏳ Pendiente | Sin catálogo online completo: folletos de ofertas |

## Puesta en marcha

1. Sube este proyecto a un repositorio de GitHub.
2. En el repositorio: **Settings → Actions → General → Workflow permissions → Read and write**.
3. **Settings → Pages → Source: GitHub Actions** (para publicar la web).
4. Pestaña **Actions → Actualizar precios → Run workflow** para la primera ejecución (la primera tarda más porque pide la ficha de cada producto de Mercadona para tener marca y EAN; después solo las de los productos nuevos).
5. A partir de ahí se ejecuta solo cada día a las 05:13 UTC.

## La web

Está en `web/` (HTML, CSS y JavaScript sin dependencias, instalable en el móvil como app). Cada ejecución diaria genera `web/data/catalog.json` y la publica en GitHub Pages: `https://<tu-usuario>.github.io/<repositorio>/`.

- **Mis súpers**: el usuario elige en qué cadenas compra; todo lo demás se limita a ellas.
- **Buscar**: precios y precio por kilo/litro en sus súpers, con botón *Comparar* (mismo producto en otras cadenas y alternativas parecidas).
- **Mi armario**: sus productos de siempre, con foto; un toque los añade a la lista.
- **Lista**: reparto óptimo entre sus súpers con máximo de tiendas, coste de ir a una más, ofertas y *Máximo ahorro* (con opción de bloquear la marca de un producto).

Las equivalencias las calcula `build_web_data.py`: mismo EAN = mismo producto; nombre parecido + mismo formato = alternativa.

Probar en local sin datos reales:

```bash
python tools/demo_data.py /tmp/demo && python build_web_data.py --src /tmp/demo
python -m http.server --directory web   # abre http://localhost:8000
```

## Estadísticas, opiniones y textos legales

Todo se configura en `web/config.js`:

- `goatcounter`: código de tu cuenta gratuita de [GoatCounter](https://www.goatcounter.com/) (estadísticas sin cookies). Registra páginas vistas y eventos: súpers elegidos, búsquedas, productos guardados, listas calculadas, tramo de ahorro mostrado, uso de Máximo ahorro, valoraciones y si se abre como app instalada.
- `feedbackEndpoint`: dirección de un formulario que acepte JSON (por ejemplo [Formspree](https://formspree.io/)). Si está vacío, el botón *Opinar* abre el correo con el mensaje preparado.
- `owner`: tus datos (nombre, NIF, dirección y correo), que aparecen en `privacidad.html` y `aviso-legal.html`. Mientras falten, esas páginas lo marcan en rojo.

## En tu ordenador

```bash
pip install -r requirements.txt
python run.py mercadona --details   # o: python run.py  (todas)
python build_db.py                  # crea data/cesta.db (SQLite)
python -m unittest discover -s tests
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

1. Ajustar Dia con el registro de la primera ejecución y añadir Alcampo y Bonpreu-Esclat.
2. **Emparejar productos iguales entre cadenas**: primero por EAN y después con IA (nombre + marca + formato) para las marcas propias, guardando la equivalencia en una tabla `matches`.
3. Ofertas de folleto (3x2, 2ª unidad…) de Lidl y Plusfresc.
4. Publicar `data/latest` como JSON para que la app lo lea directamente.

## Uso responsable

Los scrapers solo leen información pública de precios, sin iniciar sesión ni datos personales, con pausas entre peticiones y una sola pasada al día. Revisa las condiciones de uso de cada web y consulta con un abogado antes de usar estos datos con fines comerciales.
