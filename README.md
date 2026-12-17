# cesta-precios

Base de datos de productos y precios de supermercados españoles, actualizada cada día de forma automática con GitHub Actions. Es la fuente de datos de la app *Cesta al mínimo* (comparador + lista de la compra con reparto óptimo entre súpers).

## Estado por cadena

| Cadena | Estado | Cómo se obtiene |
|---|---|---|
| Mercadona | ✅ Listo (~5.000 productos) | API JSON de tienda.mercadona.es, por almacén (`MERCADONA_WH`, por defecto `bcn1`) |
| Dia | 🧪 Beta | Páginas de categoría de dia.es (JSON embebido o tarjetas HTML) |
| Alcampo | ⏳ Pendiente | compraonline.alcampo.es |
| Bonpreu-Esclat | ⏳ Pendiente | compraonline.bonpreuesclat.cat |
| Carrefour | ⏳ Pendiente | carrefour.es (tiene protección anti-bots) |
| Lidl, Plusfresc | ⏳ Pendiente | Sin catálogo online completo: folletos de ofertas |

## Puesta en marcha

1. Sube este proyecto a un repositorio de GitHub.
2. En el repositorio: **Settings → Actions → General → Workflow permissions → Read and write**.
3. Pestaña **Actions → Actualizar precios → Run workflow** para la primera ejecución (la primera tarda más porque pide la ficha de cada producto de Mercadona para tener marca y EAN; después solo las de los productos nuevos).
4. A partir de ahí se ejecuta solo cada día a las 05:13 UTC.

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
