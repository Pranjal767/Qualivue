begin;

alter table public.products
    add column market jsonb,
    add constraint products_market_evidence_shape check (
        market is null or (
            jsonb_typeof(market) = 'object'
            and market ?& array['country_tags', 'source', 'verification_status', 'source_url', 'observed_at']
            and jsonb_typeof(market -> 'country_tags') = 'array'
            and market -> 'country_tags' <> '[]'::jsonb
            and market @> '{"source":"open_food_facts","verification_status":"source_reported"}'::jsonb
            and jsonb_typeof(market -> 'source_url') = 'string'
            and jsonb_typeof(market -> 'observed_at') = 'string'
        )
    );

create index products_market_order_idx on public.products ((
    case when source = 'demo' then 2
         when (market -> 'country_tags') ? 'en:india' then 0
         else 1 end
), lower(name), id);

-- Keep the existing RPC signature, security invoker, and execute grants.
create or replace function public.find_catalog_products(
    category_filter text,
    terms text[],
    brand_filter text,
    barcode_filter text
)
returns setof public.products
language sql
stable
security invoker
set search_path = ''
as $$
    select p.*
    from public.products as p
    where (category_filter is null or p.category_slug = category_filter)
        and (brand_filter is null or lower(p.brand) = lower(brand_filter))
        and (barcode_filter is null or p.barcode = barcode_filter)
        and not exists (
            select 1
            from unnest(terms) as term(value)
            where strpos(lower(concat_ws(' ', p.name, p.brand, p.variant, p.category_slug)), lower(term.value)) = 0
        )
    order by case when p.source = 'demo' then 2
                  when (p.market -> 'country_tags') ? 'en:india' then 0
                  else 1 end,
             lower(p.name), p.id;
$$;

commit;
