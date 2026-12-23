# Base de datos en la nube

**Estado: preparada y probada, sin activar.** Falta crear el proyecto en Supabase.

Guarda el catálogo de cada cadena, la evolución de sus precios y las correcciones hechas a mano. La web pública no
depende de ella: sigue leyendo su propio archivo, así que funciona igual si la base se para o no está activada.

| Pieza | Qué hace |
| --- | --- |
| `migrations/` | Crea las tablas y los permisos |
| `../nube.py` | Cada noche baja las correcciones y sube los precios. Sin clave, no hace nada |
| `../data/correcciones.json` | Última copia de las correcciones. Es la que usa la web |
| `../tests/test_nube.py` | Prueba las tablas y los permisos en un PostgreSQL de verdad |

## Activarla

1. Crear una cuenta en [supabase.com](https://supabase.com) y un proyecto gratuito en una región de la Unión Europea.
2. Ejecutar los archivos de `migrations/`, en orden.
3. Poner la dirección del proyecto en `SUPABASE_URL`, dentro de `.github/workflows/scrape.yml`. No es secreta.
4. Guardar la clave secreta (`sb_secret_...`) en GitHub: Settings › Secrets and variables › Actions, con el nombre
   `SUPABASE_SECRET`. Esa clave lo puede todo: no va nunca en el código, en la web ni en un chat.

La primera noche sube también los días guardados en `data/history`.

## Quién puede entrar

- **Cualquiera, con o sin cuenta:** no ve ni cambia nada.
- **Administradores** (tabla `admins`): ven los datos y hacen correcciones. No pueden tocar los precios leídos.
- **El proceso de cada noche,** con la clave secreta: sube precios.

Para dar permiso de administración a alguien que ya tiene cuenta:

```sql
insert into public.admins select id from auth.users where email = 'persona@ejemplo.com';
```

## Corregir un dato

Hay una corrección por producto. Se aplica la siguiente vez que se prepara la web y no borra lo que se leyó en la tienda.

| En `cambio` | Efecto |
| --- | --- |
| `{"ocultar": true}` | El producto no sale en la web |
| `{"precio": 1.25}` | Cambia el precio y vuelve a calcular el precio por kilo, litro o unidad |
| `{"sin_oferta": true}` | Quita la oferta y el precio tachado |
| `{"nombre": "...", "marca": "..."}` | Cambia el nombre o la marca |
| `{"cantidad": 6, "unidad": "l"}` | Corrige el formato |
| `{"no_es": ["leche-entera"]}` | Deja de contar como «leche entera» en las listas |

Con `hasta` se puede poner un último día. Mientras no haya base de datos, se puede escribir directamente en
`data/correcciones.json`:

```json
[{"cadena": "condis", "producto": "111006", "cambio": {"precio": 1.25}, "hasta": null}]
```

## Espacio

Solo se guardan los cambios de precio. Con los datos del 23 de diciembre de 2026 (25.269 productos) ocupa 9 MB. Si cada
día cambiara el 2 % de los precios, tras un año ocuparía unos 45 MB. El plan gratuito da 500 MB. En Mercadona cambia
menos del 1 % al día.

El plan gratuito para los proyectos con poca actividad durante una semana. La subida de cada noche es actividad, pero si
aun así se parara, la web no se entera y se reactiva desde su panel.
