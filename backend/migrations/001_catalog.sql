begin;

create table if not exists public.products (
    id uuid primary key,
    source text not null check (source in ('demo', 'open_food_facts')),
    source_key text not null,
    barcode text,
    name text not null,
    brand text,
    variant text,
    category_slug text check (category_slug in ('cereals', 'biscuits', 'snacks', 'beverages')),
    image_url text,
    source_url text,
    label jsonb not null check (jsonb_typeof(label) = 'object'),
    fetched_at timestamptz not null,
    unique (source, source_key)
);

create index if not exists products_barcode_idx on public.products (barcode);
create index if not exists products_category_brand_idx on public.products (category_slug, brand);

create table if not exists public.recipes (
    slug text primary key,
    category_slug text not null check (category_slug in ('cereals', 'biscuits', 'snacks', 'beverages')),
    title text not null,
    minutes integer not null check (minutes > 0),
    ingredients jsonb not null check (jsonb_typeof(ingredients) = 'array'),
    steps jsonb not null check (jsonb_typeof(steps) = 'array'),
    allergens jsonb not null check (jsonb_typeof(allergens) = 'array')
);

create index if not exists recipes_category_idx on public.recipes (category_slug);

alter table public.products enable row level security;
alter table public.recipes enable row level security;
revoke all on public.products, public.recipes from public, anon, authenticated;
grant select, insert, update on public.products, public.recipes to service_role;

commit;
