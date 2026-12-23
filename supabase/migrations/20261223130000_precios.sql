-- Cesta al mínimo · base de datos (Supabase, PostgreSQL)
--
-- Guarda el catálogo de cada cadena, sus cambios de precio y las correcciones hechas a mano.
-- La web pública sigue leyendo su propio archivo de datos: si esta base se para, la web funciona igual.
-- Solo entran el proceso de cada noche (con la clave secreta) y los administradores. Nadie más puede leer ni escribir.

-- ---------- administradores ----------
create table public.admins (
  usuario uuid primary key references auth.users (id) on delete cascade
);

create function public.es_admin() returns boolean
language sql stable security definer set search_path = ''
as $$ select exists (select 1 from public.admins a where a.usuario = auth.uid()) $$;

-- ---------- catálogo ----------
create table public.cadenas (
  id text primary key check (id ~ '^[a-z]{2,20}$'),
  nombre text not null
);

create table public.productos (
  cadena text not null references public.cadenas (id),
  id text not null,                 -- el código que usa la propia cadena
  nombre text not null,
  marca text,
  ean text,
  seccion text,
  cantidad numeric(10, 3),
  unidad text,
  alta date not null,               -- primer día que se vio
  baja date,                        -- primer día que ya no estaba; vacío = sigue a la venta
  primary key (cadena, id)
);
create index productos_ean on public.productos (ean) where ean is not null;

-- Solo los cambios: el precio de una fila vale hasta la fila siguiente. Así un año entero ocupa muy poco.
create table public.precios (
  cadena text not null,
  producto text not null,
  desde date not null,
  precio numeric(8, 2) not null check (precio > 0),   -- lo que paga cualquiera por una unidad
  antes numeric(8, 2),                                -- precio tachado, si está rebajado
  oferta jsonb,                                       -- condiciones de la oferta (ver ofertas.py)
  primary key (cadena, producto, desde),
  foreign key (cadena, producto) references public.productos (cadena, id) on delete cascade
);

-- ---------- correcciones ----------
-- Un arreglo por producto. Se aplica al preparar los datos de la web (build_web_data.py), sin tocar lo que se leyó de la tienda.
create table public.correcciones (
  cadena text not null references public.cadenas (id),
  producto text not null,
  cambio jsonb not null check (
    jsonb_typeof(cambio) = 'object' and cambio <> '{}'
    and cambio - array['ocultar', 'precio', 'sin_oferta', 'nombre', 'marca', 'cantidad', 'unidad', 'no_es'] = '{}'
  ),
  motivo text,
  hasta date,                       -- último día que se aplica; vacío = hasta que se borre
  autor uuid default auth.uid() references auth.users (id) on delete set null,
  creada timestamptz not null default now(),
  primary key (cadena, producto)
);

-- ---------- quién puede hacer qué ----------
alter table public.admins enable row level security;         -- sin reglas: nadie la ve desde fuera
alter table public.cadenas enable row level security;
alter table public.productos enable row level security;
alter table public.precios enable row level security;
alter table public.correcciones enable row level security;

revoke all on public.admins, public.cadenas, public.productos, public.precios, public.correcciones from anon, authenticated;
grant select on public.cadenas, public.productos, public.precios to authenticated;
grant select, insert, update, delete on public.correcciones to authenticated;
grant all on public.admins, public.cadenas, public.productos, public.precios, public.correcciones to service_role;

create policy "Los administradores ven las cadenas" on public.cadenas for select to authenticated using ((select public.es_admin()));
create policy "Los administradores ven los productos" on public.productos for select to authenticated using ((select public.es_admin()));
create policy "Los administradores ven los precios" on public.precios for select to authenticated using ((select public.es_admin()));
create policy "Los administradores corrigen" on public.correcciones for all to authenticated
  using ((select public.es_admin())) with check ((select public.es_admin()));

-- ---------- lo que usa el proceso de cada noche (nube.py) ----------
-- Guarda los productos de una cadena leídos un día. Se puede repetir el mismo día sin duplicar nada.
create function public.guardar_precios(p_cadena text, p_dia date, p_filas jsonb) returns jsonb
language plpgsql set search_path = ''
as $$
declare
  n_productos integer;
  n_precios integer;
begin
  insert into public.productos as p (cadena, id, nombre, marca, ean, seccion, cantidad, unidad, alta)
  select p_cadena, f.id, f.nombre, f.marca, f.ean, f.seccion, round(f.cantidad, 3), f.unidad, p_dia
  from jsonb_to_recordset(p_filas) as f (id text, nombre text, marca text, ean text, seccion text, cantidad numeric, unidad text)
  on conflict (cadena, id) do update
    set nombre = excluded.nombre, marca = excluded.marca, ean = excluded.ean, seccion = excluded.seccion,
        cantidad = excluded.cantidad, unidad = excluded.unidad, alta = least(p.alta, excluded.alta), baja = null
    where (p.nombre, p.marca, p.ean, p.seccion, p.cantidad, p.unidad, p.baja, least(p.alta, excluded.alta))
      is distinct from (excluded.nombre, excluded.marca, excluded.ean, excluded.seccion, excluded.cantidad, excluded.unidad, null::date, p.alta);
  get diagnostics n_productos = row_count;

  with hoy as (
    select f.id, round(f.precio, 2) as precio, round(f.antes, 2) as antes, f.oferta
    from jsonb_to_recordset(p_filas) as f (id text, precio numeric, antes numeric, oferta jsonb)
  ), distinto as (                  -- ¿ha cambiado respecto a lo último que sabíamos de días anteriores?
    select h.*, u.producto is null or (u.precio, u.antes, u.oferta) is distinct from (h.precio, h.antes, h.oferta) as cambia
    from hoy h
    left join lateral (
      select p.producto, p.precio, p.antes, p.oferta from public.precios p
      where p.cadena = p_cadena and p.producto = h.id and p.desde < p_dia
      order by p.desde desc limit 1
    ) u on true
  ), sobra as (                     -- segunda lectura del día: si vuelve a estar como ayer, el cambio de hoy no fue tal
    delete from public.precios p using distinto d
    where not d.cambia and p.cadena = p_cadena and p.producto = d.id and p.desde = p_dia
  )
  insert into public.precios as p (cadena, producto, desde, precio, antes, oferta)
  select p_cadena, d.id, p_dia, d.precio, d.antes, d.oferta from distinto d where d.cambia
  on conflict (cadena, producto, desde) do update
    set precio = excluded.precio, antes = excluded.antes, oferta = excluded.oferta
    where (p.precio, p.antes, p.oferta) is distinct from (excluded.precio, excluded.antes, excluded.oferta);
  get diagnostics n_precios = row_count;

  return jsonb_build_object('productos', n_productos, 'precios', n_precios);
end
$$;

-- Apunta qué productos han dejado de estar a la venta: los que no salen en la lista completa de hoy.
create function public.marcar_bajas(p_cadena text, p_dia date, p_ids text[]) returns integer
language plpgsql set search_path = ''
as $$
declare
  n integer;
begin
  if coalesce(cardinality(p_ids), 0) = 0 then
    raise exception 'La lista de productos de % está vacía: no se marca ninguna baja', p_cadena;
  end if;
  update public.productos set baja = p_dia where cadena = p_cadena and baja is null and id <> all (p_ids);
  get diagnostics n = row_count;
  return n;
end
$$;

revoke execute on function public.guardar_precios(text, date, jsonb), public.marcar_bajas(text, date, text[]), public.es_admin() from public, anon, authenticated;
grant execute on function public.guardar_precios(text, date, jsonb), public.marcar_bajas(text, date, text[]) to service_role;
grant execute on function public.es_admin() to authenticated, service_role;
