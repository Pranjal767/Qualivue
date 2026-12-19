begin;

create schema research;
revoke all on schema research from public, anon, authenticated, service_role;
alter default privileges in schema research revoke all on tables from public, anon, authenticated, service_role;

create table research.categories (
    id uuid primary key default gen_random_uuid(),
    name text not null check (btrim(name) <> ''),
    parent_id uuid references research.categories(id),
    check (parent_id is distinct from id)
);
create table research.manufacturers (
    id uuid primary key default gen_random_uuid(),
    name text not null check (btrim(name) <> '')
);
create table research.brands (
    id uuid primary key default gen_random_uuid(),
    manufacturer_id uuid references research.manufacturers(id),
    name text not null check (btrim(name) <> '')
);
-- Unresolved manufacturers are kept as separate identities pending review.
create unique index research_brand_name_per_manufacturer
    on research.brands (manufacturer_id, lower(btrim(name))) where manufacturer_id is not null;

-- Modulo 10 over valid GTIN lengths. Keep the original text, including any leading zeroes.
create function research.valid_gtin(candidate text) returns boolean
language sql immutable strict set search_path = '' as $$
    select case when candidate ~ '^([0-9]{8}|[0-9]{12}|[0-9]{13}|[0-9]{14})$' and candidate ~ '[1-9]' then
        (select sum((substr(candidate, i, 1)::integer) *
            case when (length(candidate)-i) % 2 = 1 then 3 else 1 end) % 10 = 0
         from generate_series(1,length(candidate)) as positions(i))
    else false end
$$;

create table research.products (
    id uuid primary key default gen_random_uuid(),
    name text not null check (btrim(name) <> ''),
    brand_id uuid references research.brands(id),
    category_id uuid references research.categories(id),
    gtin text check (gtin is null or research.valid_gtin(gtin)),
    variant text
);
create unique index research_product_gtin_unique
    on research.products (lpad(gtin, 14, '0')) where gtin is not null;

create table research.batches (
    id uuid primary key default gen_random_uuid(),
    product_id uuid not null references research.products(id),
    code text not null check (btrim(code) <> ''),
    produced_on date,
    expires_on date,
    unique (id, product_id),
    check (expires_on is null or produced_on is null or expires_on >= produced_on)
);
create index research_batch_lookup on research.batches(product_id, code);

create table research.source_documents (
    id uuid primary key default gen_random_uuid(),
    kind text not null check (kind in ('laboratory_report','standard','regulatory_record','other')),
    title text not null check (btrim(title) <> ''),
    issuer text,
    external_reference text,
    url text check (url is null or url ~ '^https?://[^[:space:]]+$'),
    content_sha256 text check (content_sha256 is null or content_sha256 ~ '^[0-9a-f]{64}$'),
    published_on date,
    retrieved_at timestamptz,
    availability text not null default 'unknown' check (availability in ('available','unavailable','unknown')),
    review_status text not null default 'pending' check (review_status in ('pending','approved','rejected')),
    reviewed_at timestamptz,
    reviewer_reference text,
    unique (id, review_status),
    check (review_status <> 'approved' or (
        availability = 'available' and reviewed_at is not null and
        nullif(btrim(reviewer_reference),'') is not null and
        (url is not null or content_sha256 is not null or nullif(btrim(external_reference),'') is not null)
    ))
);

create table research.samples (
    id uuid primary key default gen_random_uuid(),
    product_id uuid references research.products(id),
    batch_id uuid,
    identity_source_id uuid references research.source_documents(id),
    sample_reference text,
    collected_on date,
    location_description text,
    foreign key (batch_id, product_id) references research.batches(id, product_id),
    check (batch_id is null or product_id is not null)
);

create table research.test_methods (
    id uuid primary key default gen_random_uuid(),
    name text not null check (btrim(name) <> ''),
    code text,
    revision text,
    source_document_id uuid references research.source_documents(id)
);

create table research.laboratory_reports (
    id uuid primary key default gen_random_uuid(),
    source_document_id uuid not null references research.source_documents(id),
    laboratory_name text,
    report_number text,
    issued_on date,
    unique (id, source_document_id)
);

create table research.laboratory_results (
    id uuid primary key default gen_random_uuid(),
    report_id uuid not null,
    source_document_id uuid not null,
    sample_id uuid references research.samples(id),
    method_id uuid references research.test_methods(id),
    analyte text not null check (btrim(analyte) <> ''),
    source_locator text,
    reported_method text,
    reported_value text,
    reported_unit text,
    reported_basis text,
    reported_detection_limit text,
    reported_quantification_limit text,
    reported_uncertainty text,
    result_status text not null default 'unknown'
        check (result_status in ('reported','not_detected','below_quantification','unavailable','unknown')),
    normalized_value numeric,
    normalized_unit text,
    normalized_basis text,
    normalized_operator text check (normalized_operator in ('eq','lt','lte','gt','gte')),
    normalization_note text,
    unique (id, source_document_id),
    foreign key (report_id, source_document_id) references research.laboratory_reports(id, source_document_id),
    check (num_nonnulls(normalized_value, normalized_unit, normalized_basis, normalized_operator, normalization_note) in (0,5)),
    check (normalized_value is null or (
        normalized_value::text not in ('NaN','Infinity','-Infinity') and
        result_status = 'reported' and nullif(btrim(reported_value),'') is not null and
        btrim(normalized_unit) <> '' and btrim(normalized_basis) <> '' and btrim(normalization_note) <> ''
    ))
);

-- Store verified readings from the source independently of subsequent conversions.
create function research.preserve_reported_measurement() returns trigger
language plpgsql set search_path = '' as $$
begin
    if row(new.report_id,new.source_document_id,new.analyte,new.source_locator,new.reported_method,
           new.reported_value,new.reported_unit,new.reported_basis,new.reported_detection_limit,
           new.reported_quantification_limit,new.reported_uncertainty,new.result_status)
        is distinct from
       row(old.report_id,old.source_document_id,old.analyte,old.source_locator,old.reported_method,
           old.reported_value,old.reported_unit,old.reported_basis,old.reported_detection_limit,
           old.reported_quantification_limit,old.reported_uncertainty,old.result_status) then
        raise exception using errcode = '23514', message = 'Record corrected source readings as a new result';
    end if;
    return new;
end;
$$;
create trigger preserve_reported_measurement before update on research.laboratory_results
    for each row execute function research.preserve_reported_measurement();

create table research.standards (
    id uuid primary key default gen_random_uuid(),
    source_document_id uuid not null references research.source_documents(id),
    title text not null check (btrim(title) <> ''),
    jurisdiction text not null check (btrim(jurisdiction) <> ''),
    revision text,
    unique (id, source_document_id)
);
create table research.standard_limits (
    id uuid primary key default gen_random_uuid(),
    standard_id uuid not null,
    source_document_id uuid not null,
    category_id uuid references research.categories(id),
    product_id uuid references research.products(id),
    applicability_note text,
    effective_from date,
    effective_until date,
    method_id uuid references research.test_methods(id),
    reported_method text,
    analyte text not null check (btrim(analyte) <> ''),
    unit text not null check (btrim(unit) <> ''),
    measurement_basis text not null check (btrim(measurement_basis) <> ''),
    comparison text not null check (comparison in ('lt','lte','eq','gte','gt')),
    limit_value numeric not null check (limit_value::text not in ('NaN','Infinity','-Infinity')),
    clause_locator text not null check (btrim(clause_locator) <> ''),
    unique (id, source_document_id),
    foreign key (standard_id, source_document_id) references research.standards(id, source_document_id),
    check (num_nonnulls(category_id, product_id) <= 1),
    check (category_id is not null or product_id is not null or nullif(btrim(applicability_note),'') is not null),
    -- End date is exclusive. Null bounds preserve dates not established from the source.
    check (effective_until is null or effective_from is null or effective_until > effective_from)
);

create table research.regulatory_actions (
    id uuid primary key default gen_random_uuid(),
    source_document_id uuid not null references research.source_documents(id),
    kind text not null check (kind in ('recall','import_rejection','enforcement','advisory','other')),
    authority text not null check (btrim(authority) <> ''),
    action_reference text,
    action_on date,
    reported_scope text,
    unique (id, source_document_id)
);
create table research.regulatory_action_targets (
    id uuid primary key default gen_random_uuid(),
    action_id uuid not null references research.regulatory_actions(id),
    product_id uuid references research.products(id),
    batch_id uuid references research.batches(id),
    sample_id uuid references research.samples(id),
    reported_identifier text not null check (btrim(reported_identifier) <> ''),
    source_locator text not null check (btrim(source_locator) <> ''),
    check (num_nonnulls(product_id, batch_id, sample_id) = 1)
);

create table research.findings (
    id uuid primary key default gen_random_uuid(),
    kind text not null check (kind in ('laboratory','regulatory','claim','other')),
    summary text not null check (btrim(summary) <> ''),
    product_id uuid references research.products(id),
    batch_id uuid references research.batches(id),
    sample_id uuid references research.samples(id),
    status text not null default 'draft' check (status in ('draft','published','withdrawn')),
    created_at timestamptz not null default now(),
    published_at timestamptz,
    publication_evidence_id uuid,
    publication_review_status text generated always as ('approved'::text) stored,
    check (num_nonnulls(product_id, batch_id, sample_id) <= 1),
    check ((status = 'published' and published_at is not null and publication_evidence_id is not null)
        or (status <> 'published' and publication_evidence_id is null))
);
create table research.finding_evidence (
    id uuid primary key default gen_random_uuid(),
    finding_id uuid not null references research.findings(id),
    document_id uuid references research.source_documents(id),
    laboratory_result_id uuid,
    standard_limit_id uuid,
    regulatory_action_id uuid,
    -- Provenance is mandatory independently of which entity the link cites.
    provenance_id uuid not null references research.source_documents(id),
    locator text,
    review_status text not null default 'pending' check (review_status in ('pending','approved','rejected')),
    required_source_status text generated always as
        (case when review_status = 'approved' then 'approved'::text end) stored,
    unique (finding_id, id, review_status),
    check (num_nonnulls(document_id, laboratory_result_id, standard_limit_id, regulatory_action_id) = 1),
    check (document_id is null or document_id = provenance_id),
    foreign key (laboratory_result_id, provenance_id) references research.laboratory_results(id, source_document_id),
    foreign key (standard_limit_id, provenance_id) references research.standard_limits(id, source_document_id),
    foreign key (regulatory_action_id, provenance_id) references research.regulatory_actions(id, source_document_id),
    foreign key (provenance_id, required_source_status) references research.source_documents(id, review_status)
);

-- Publish by updating the status, publication timestamp and witness in one statement.
-- The witness and its source cannot be removed, moved or downgraded while referenced.
alter table research.findings add constraint finding_approved_publication_evidence
    foreign key (id, publication_evidence_id, publication_review_status)
    references research.finding_evidence(finding_id, id, review_status);

create index research_evidence_provenance on research.finding_evidence(provenance_id);
create index research_lab_results_report on research.laboratory_results(report_id);
create index research_action_targets_action on research.regulatory_action_targets(action_id);
revoke all on all tables in schema research from public, anon, authenticated, service_role;
revoke all on all functions in schema research from public, anon, authenticated, service_role;

commit;
