begin;
create table public.food_releases (
    revision text primary key check (revision ~ '^[a-f0-9]{64}$'),
    published_at timestamptz not null default now(),
    products jsonb not null check (jsonb_typeof(products) = 'array' and jsonb_array_length(products) = 10),
    retrieval jsonb not null check (jsonb_typeof(retrieval) = 'object' and retrieval ? 'chunks')
);
alter table public.food_releases enable row level security;
revoke all on public.food_releases from public, anon, authenticated, service_role;
grant select, insert on public.food_releases to service_role;
notify pgrst, 'reload schema';
commit;
