begin;

alter table public.products
    add column product_code text,
    add column category_name text,
    add column research_data jsonb not null
        default '{"standards":[],"evidence":[],"sources":[]}'::jsonb;

alter table public.products
    drop constraint if exists products_source_check,
    drop constraint if exists products_category_slug_check;

alter table public.products
    add constraint products_source_check
        check (source in ('demo', 'open_food_facts', 'talk4food_research')),
    add constraint products_category_slug_check
        check (category_slug is null or category_slug in (
            'cereals', 'biscuits', 'snacks', 'beverages', 'dairy', 'sweeteners', 'spices',
            'edible-oils', 'grains', 'pulses-and-flours', 'grains-and-flours', 'pulses',
            'staples', 'bakery', 'packaged-foods', 'animal-products'
        )),
    add constraint products_curated_identity
        check (
            (source = 'talk4food_research' and product_code ~ '^TF-P[0-9]{3}$'
                and product_code = source_key and category_name is not null)
            or (source <> 'talk4food_research' and product_code is null and category_name is null)
        ),
    add constraint products_research_data_shape
        check (
            jsonb_typeof(research_data) = 'object'
            and research_data ?& array['standards', 'evidence', 'sources']
            and jsonb_typeof(research_data -> 'standards') = 'array'
            and jsonb_typeof(research_data -> 'evidence') = 'array'
            and jsonb_typeof(research_data -> 'sources') = 'array'
        );

create unique index products_product_code_idx on public.products (product_code) where product_code is not null;
create index products_category_name_idx on public.products (category_slug, lower(category_name));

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
            where strpos(
                lower(concat_ws(' ', p.name, p.brand, p.variant, p.category_slug, p.category_name, p.product_code)),
                lower(term.value)
            ) = 0
        )
    order by case when p.source = 'talk4food_research' then 0
                  when (p.market -> 'country_tags') ? 'en:india' then 1
                  when p.source = 'demo' then 3
                  else 2 end,
             case when p.source = 'talk4food_research' then p.product_code else lower(p.name) end,
             p.id;
$$;

commit;
