-- Run after 005_research.sql in a disposable database. All fixtures are synthetic and rolled back.
begin;

do $$
declare
    maker_a uuid; maker_b uuid; brand_a uuid; brand_b uuid;
    product_a uuid; product_b uuid; batch uuid; sample uuid;
    doc uuid; alternate_doc uuid; report uuid; measurement uuid; action uuid;
    standard uuid; method uuid; finding uuid; other_finding uuid; link uuid; other_link uuid;
begin
    assert not has_schema_privilege('anon', 'research', 'usage');
    assert not has_schema_privilege('authenticated', 'research', 'usage');
    assert not has_schema_privilege('service_role', 'research', 'usage');
    assert not has_table_privilege('authenticated', 'research.laboratory_results', 'select');
    assert (select count(*) from research.source_documents) = 0;
    assert (select count(*) from research.standard_limits) = 0;
    assert (select count(*) from research.findings) = 0;

    insert into research.manufacturers(name) values ('Synthetic manufacturer A') returning id into maker_a;
    insert into research.manufacturers(name) values ('Synthetic manufacturer B') returning id into maker_b;
    insert into research.brands(name,manufacturer_id) values ('Synthetic label',maker_a) returning id into brand_a;
    insert into research.brands(name,manufacturer_id) values ('Synthetic label',maker_b) returning id into brand_b;
    insert into research.brands(name) values ('Unresolved label'),('Unresolved label');
    begin
        insert into research.brands(name,manufacturer_id) values (' synthetic label ',maker_a);
        raise exception 'Manufacturer-scoped brand uniqueness failed';
    exception when unique_violation then null; end;

    insert into research.products(name,brand_id,gtin) values ('Synthetic A',brand_a,'00000017') returning id into product_a;
    insert into research.products(name,brand_id) values ('Synthetic B',brand_b) returning id into product_b;
    insert into research.products(name) values ('Synthetic C');
    begin
        insert into research.products(name,gtin) values ('Padded duplicate','00000000000017');
        raise exception 'Canonical GTIN uniqueness failed';
    exception when unique_violation then null; end;
    begin
        insert into research.products(name,gtin) values ('Invalid check digit','00000018');
        raise exception 'Invalid GTIN accepted';
    exception when check_violation then null; end;

    insert into research.batches(product_id,code) values (product_a,'0001-A') returning id into batch;
    insert into research.samples(product_id,batch_id) values (product_a,batch) returning id into sample;
    begin
        insert into research.samples(product_id,batch_id) values (product_b,batch);
        raise exception 'Sample linked to another product batch';
    exception when foreign_key_violation then null; end;

    insert into research.source_documents(kind,title,availability) values ('laboratory_report','Synthetic fixture','unavailable') returning id into doc;
    insert into research.source_documents(kind,title) values ('regulatory_record','Other synthetic fixture') returning id into alternate_doc;
    begin
        update research.source_documents set review_status='approved' where id=doc;
        raise exception 'Unavailable source approved';
    exception when check_violation then null; end;

    insert into research.laboratory_reports(source_document_id) values (doc) returning id into report;
    insert into research.laboratory_results(report_id,source_document_id,sample_id,analyte,
        reported_value,reported_unit,reported_basis,result_status)
    values (report,doc,sample,'Synthetic analyte',' <0.050 ','mg/kg','as received','reported')
    returning id into measurement;
    insert into research.laboratory_results(report_id,source_document_id,analyte,result_status)
        values (report,doc,'Unknown analyte result','unavailable');
    update research.laboratory_results set normalized_value=0.05, normalized_unit='mg/kg',
        normalized_basis='as received', normalized_operator='lt', normalization_note='Synthetic parse'
        where id=measurement;
    assert (select reported_value from research.laboratory_results where id=measurement) = ' <0.050 ';
    begin
        update research.laboratory_results set reported_basis='dry mass' where id=measurement;
        raise exception 'Original basis overwritten';
    exception when check_violation then null; end;

    insert into research.test_methods(name) values ('Synthetic method') returning id into method;
    insert into research.standards(source_document_id,title,jurisdiction) values (alternate_doc,'Synthetic test standard','Test')
        returning id into standard;
    insert into research.standard_limits(standard_id,source_document_id,product_id,method_id,effective_from,
        effective_until,analyte,unit,measurement_basis,comparison,limit_value,clause_locator)
    values (standard,alternate_doc,product_a,method,'2020-01-01','2021-01-01',
        'Synthetic analyte','mg/kg','dry mass','lte',1,'Synthetic section');
    begin
        update research.standard_limits set effective_until = effective_from where standard_id=standard;
        raise exception 'Empty effective date range accepted';
    exception when check_violation then null; end;

    insert into research.regulatory_actions(source_document_id,kind,authority)
        values (alternate_doc,'import_rejection','Synthetic issuer') returning id into action;
    insert into research.regulatory_action_targets(action_id,batch_id,reported_identifier,source_locator)
        values (action,batch,'0001-A','Synthetic lot row');
    insert into research.regulatory_action_targets(action_id,sample_id,reported_identifier,source_locator)
        values (action,sample,'test sample','Synthetic sample row');
    begin
        insert into research.regulatory_action_targets(action_id,batch_id,sample_id,reported_identifier,source_locator)
            values (action,batch,sample,'mixed','Synthetic invalid row');
        raise exception 'Ambiguous regulatory target accepted';
    exception when check_violation then null; end;

    insert into research.findings(kind,summary) values ('laboratory','Synthetic finding') returning id into finding;
    insert into research.findings(kind,summary) values ('other','Another synthetic finding') returning id into other_finding;
    begin
        insert into research.finding_evidence(finding_id,provenance_id) values (finding,doc);
        raise exception 'Missing evidence target accepted';
    exception when check_violation then null; end;
    begin
        insert into research.finding_evidence(finding_id,provenance_id,document_id,laboratory_result_id)
            values (finding,doc,doc,measurement);
        raise exception 'Multiple evidence targets accepted';
    exception when check_violation then null; end;
    begin
        insert into research.finding_evidence(finding_id,provenance_id,laboratory_result_id)
            values (finding,alternate_doc,measurement);
        raise exception 'Mismatched provenance accepted';
    exception when foreign_key_violation then null; end;
    insert into research.finding_evidence(finding_id,provenance_id,laboratory_result_id)
        values (finding,doc,measurement) returning id into link;
    begin
        update research.findings set status='published', published_at=now() where id=finding;
        raise exception 'Published without evidence';
    exception when check_violation then null; end;
    begin
        update research.finding_evidence set review_status='approved' where id=link;
        raise exception 'Approved link with unapproved source';
    exception when foreign_key_violation then null; end;
    begin
        update research.findings set status='published', published_at=now(), publication_evidence_id=link where id=finding;
        raise exception 'Published with a pending link';
    exception when foreign_key_violation then null; end;
    update research.source_documents set availability='available', review_status='approved', reviewed_at=now(),
        external_reference='Synthetic test reference',reviewer_reference='Synthetic reviewer' where id=doc;
    update research.finding_evidence set review_status='approved' where id=link;
    insert into research.finding_evidence(finding_id,provenance_id,document_id,review_status)
        values (other_finding,doc,doc,'approved') returning id into other_link;
    begin
        update research.findings set status='published', published_at=now(), publication_evidence_id=other_link where id=finding;
        raise exception 'Published with another finding evidence link';
    exception when foreign_key_violation then null; end;
    update research.findings set status='published', published_at=now(), publication_evidence_id=link where id=finding;
    begin
        delete from research.finding_evidence where id=link;
        raise exception 'Deleted active publication witness';
    exception when foreign_key_violation then null; end;
    begin
        update research.finding_evidence set review_status='rejected' where id=link;
        raise exception 'Revoked active publication witness';
    exception when foreign_key_violation then null; end;
    begin
        update research.source_documents set review_status='rejected' where id=doc;
        raise exception 'Revoked approved provenance still in use';
    exception when foreign_key_violation then null; end;
    update research.findings set status='withdrawn', publication_evidence_id=null where id=finding;
    update research.finding_evidence set review_status='rejected' where id in (link,other_link);
    update research.source_documents set review_status='rejected' where id=doc;
    assert (select status from research.findings where id=finding)='withdrawn';
end
$$;

rollback;
