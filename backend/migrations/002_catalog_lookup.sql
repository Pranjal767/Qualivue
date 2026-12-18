begin;

-- These checks protect the snapshot shape on new writes and preserve legacy rows.
alter table public.products
    add constraint products_label_nutrition_array
        check (not (label ? 'nutrition') or jsonb_typeof(label -> 'nutrition') = 'array') not valid,
    add constraint products_label_ingredients_text
        check (not (label ? 'ingredients_text') or jsonb_typeof(label -> 'ingredients_text') in ('string', 'null')) not valid,
    add constraint products_label_allergens_text
        check (not (label ? 'allergens_text') or jsonb_typeof(label -> 'allergens_text') in ('string', 'null')) not valid;

create index products_catalog_order_idx on public.products ((source <> 'demo'), lower(name), id);
create index products_category_brand_lower_idx on public.products (category_slug, lower(brand));

-- Each row is one variant. Brand and label evidence are part of its source snapshot.
-- strpos treats user's search terms as literal strings, including punctuation.
create function public.find_catalog_products(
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
    order by p.source <> 'demo', lower(p.name), p.id;
$$;

revoke all on function public.find_catalog_products(text, text[], text, text) from public, anon, authenticated;
grant execute on function public.find_catalog_products(text, text[], text, text) to service_role;

commit;
