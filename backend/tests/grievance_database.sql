-- Run in a disposable PostgreSQL database after 004_grievances.sql.
begin;
insert into auth.users(id) values
    ('00000000-0000-0000-0000-000000000001'), ('00000000-0000-0000-0000-000000000002'),
    ('00000000-0000-0000-0000-000000000003'), ('00000000-0000-0000-0000-000000000004');
insert into food_watch.users(id,role) values
    ('00000000-0000-0000-0000-000000000001','public'), ('00000000-0000-0000-0000-000000000002','public'),
    ('00000000-0000-0000-0000-000000000003','reviewer'), ('00000000-0000-0000-0000-000000000004','administrator');
do $$
<<grievance_database>>
declare owner_id uuid := '00000000-0000-0000-0000-000000000001';
    other_id uuid := '00000000-0000-0000-0000-000000000002';
    reviewer uuid := '00000000-0000-0000-0000-000000000003';
    admin uuid := '00000000-0000-0000-0000-000000000004';
    grievance uuid; attachment uuid; info jsonb;
    command jsonb := '{"note":"Synthetic review decision"}';
    local_day date := (now() at time zone 'Asia/Kolkata')::date;
begin
    assert not has_function_privilege('anon','public.watch_read(uuid,text,uuid,integer,jsonb)','execute');
    assert not has_function_privilege('authenticated','public.watch_submit(uuid,jsonb,jsonb)','execute');
    assert not has_schema_privilege('service_role','food_watch','usage');
    grievance := public.watch_submit(owner_id,
        '{"product":"Milk","product_name":"Private pack name","party":"Test vendor","kind":"Local vendor","place":"Domlur, Bengaluru","date":"2020-01-01","observation":"Private synthetic text"}',
        '{"name":"synthetic.png","source_digest":"original","digest":"sanitized","content":"YQ=="}');
    select id into attachment from food_watch.attachments where food_watch.attachments.grievance = grievance_database.grievance;
    assert public.watch_read(null,'public',null,1)='[]'::jsonb;
    begin
        perform public.watch_read(other_id,'detail',grievance,1);
        raise exception 'IDOR read allowed';
    exception when no_data_found then null; end;
    begin
        perform public.watch_download(other_id,grievance,attachment);
        raise exception 'IDOR download allowed';
    exception when no_data_found then null; end;
    assert public.watch_download(owner_id,grievance,attachment)='YQ==';
    begin
        perform public.watch_role(reviewer,other_id,'reviewer');
        raise exception 'Reviewer granted a role';
    exception when insufficient_privilege then null; end;
    begin
        perform public.watch_role(admin,other_id,'administrator');
        raise exception 'Administrator elevation allowed';
    exception when insufficient_privilege then null; end;
    begin
        perform public.watch_transition(other_id,grievance,command || '{"status":"Under Review","version":1}',null);
        raise exception 'Public user made a decision';
    exception when insufficient_privilege then null; end;
    begin
        perform public.watch_transition(reviewer,grievance,command || '{"status":"Published","version":1}',null);
        raise exception 'Invalid transition allowed';
    exception when sqlstate 'PT409' then null; end;
    assert public.watch_transition(reviewer,grievance,command || '{"status":"Under Review","version":1}',null)=2;
    begin
        perform public.watch_transition(reviewer,grievance,command || '{"status":"Verified Evidence","version":1}',null);
        raise exception 'Stale transition allowed';
    exception when sqlstate 'PT409' then null; end;
    assert public.watch_transition(reviewer,grievance,command || '{"status":"More Evidence Required","version":2}',null)=3;
    assert public.watch_transition(reviewer,grievance,command || '{"status":"Under Review","version":3}',null)=4;
    assert public.watch_transition(reviewer,grievance,command || '{"status":"Verified Evidence","version":4}',null)=5;
    assert public.watch_transition(reviewer,grievance,command || jsonb_build_object(
        'status','Company Notified','version',5,'reference','Test only','deadline',local_day),null)=6;
    begin
        perform public.watch_transition(reviewer,grievance,command || '{"status":"No Response Received","version":6}',null);
        raise exception 'Same-day non-response allowed';
    exception when sqlstate 'PT409' then null; end;
    update food_watch.notifications set deadline=local_day-1 where food_watch.notifications.grievance=grievance_database.grievance;
    assert public.watch_transition(reviewer,grievance,command || '{"status":"No Response Received","version":6}',null)=7;
    assert public.watch_transition(reviewer,grievance,command || '{"status":"Response Received","version":7,"reply":"Synthetic response"}',null)=8;
    assert public.watch_transition(reviewer,grievance,command || '{"status":"Published","version":8}',null)=9;
    info := public.watch_read(null,'public',null,1)->0;
    assert info->>'status'='Published' and info->>'product'='Milk';
    assert public.watch_read(null,'public',null,1,'{"place":["Bandra, Mumbai"]}')='[]'::jsonb;
    assert jsonb_array_length(public.watch_read(null,'public',null,1,'{"product":"milk","place":["Domlur, Bengaluru"]}'))=1;
    assert not (info ?| array['observation','owner','party','history','attachments']);
    info := public.watch_read(owner_id,'detail',grievance,1);
    assert jsonb_array_length(info->'history')=1 and info->>'response' is null;
    info := public.watch_read(reviewer,'detail',grievance,1);
    assert jsonb_array_length(info->'history')=9;
    assert info->'response'->>'response'='Synthetic response';
    assert (select count(*) from food_watch.audit where subject=grievance)=11;
    assert public.watch_role(admin, reviewer, 'public')='public';
    begin
        perform public.watch_read(reviewer,'review',null,1);
        raise exception 'Former reviewer accessed queue';
    exception when insufficient_privilege then null; end;
end;
$$;
rollback;
