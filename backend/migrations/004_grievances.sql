begin;
create schema if not exists food_watch;
revoke all on schema food_watch from public, anon, authenticated, service_role;

create table food_watch.users (
    id uuid primary key references auth.users(id),
    role text not null default 'public' check (role in ('public','reviewer','administrator')),
    created_at timestamptz not null default now()
);
create table food_watch.products (name text primary key);
create table food_watch.parties (
    name text not null, kind text not null check (kind in ('Local vendor','Packaged brand')),
    primary key (name, kind)
);
create table food_watch.batches (
    id uuid primary key default gen_random_uuid(),
    product text not null references food_watch.products,
    party text not null, kind text not null, code text not null,
    foreign key (party,kind) references food_watch.parties,
    unique (product,party,kind,code)
);
create table food_watch.locations (name text primary key);
insert into food_watch.locations values ('Indiranagar, Bengaluru'), ('Domlur, Bengaluru'),
    ('Koramangala, Bengaluru'), ('Jayanagar, Bengaluru'), ('Bandra, Mumbai'), ('Dadar, Mumbai');

create table food_watch.grievances (
    id uuid primary key default gen_random_uuid(), owner uuid not null references food_watch.users,
    created_at timestamptz not null default now(), product text not null references food_watch.products,
    public_category text not null check (public_category in ('Milk','Turmeric Powder','Honey','Mustard Oil','Other')),
    party text not null, kind text not null, batch_id uuid references food_watch.batches,
    place text not null references food_watch.locations, sample_on date not null,
    observation text not null, status text not null default 'Submitted',
    verification text not null default 'unreviewed' check (verification in ('unreviewed','more_evidence_required','verified_evidence')),
    version int not null default 1,
    foreign key (party,kind) references food_watch.parties
);
create index on food_watch.grievances (owner, created_at desc);
create index on food_watch.grievances (status, created_at desc);
create table food_watch.attachments (
    id uuid primary key default gen_random_uuid(), grievance uuid not null references food_watch.grievances,
    uploader uuid not null references food_watch.users, created_at timestamptz not null default now(),
    purpose text not null check (purpose in ('submission','response')),
    original_name text not null, source_digest text not null, digest text not null,
    content bytea not null check (octet_length(content) between 1 and 5242880),
    unique (grievance,purpose)
);
create table food_watch.decisions (
    grievance uuid not null references food_watch.grievances, version int not null,
    actor uuid not null references food_watch.users, at timestamptz not null default now(),
    status text not null, note text not null, primary key (grievance,version)
);
create table food_watch.notifications (
    grievance uuid primary key references food_watch.grievances, actor uuid not null references food_watch.users,
    at timestamptz not null default now(), deadline date not null, reference text not null
);
create table food_watch.responses (
    grievance uuid primary key references food_watch.grievances, actor uuid not null references food_watch.users,
    at timestamptz not null default now(), response text not null
);
create table food_watch.audit (
    id uuid primary key default gen_random_uuid(), actor uuid not null references food_watch.users,
    at timestamptz not null default now(), action text not null, subject uuid not null, details jsonb not null
);

create function food_watch.record_event(actor_id uuid, action_name text, subject_id uuid, data jsonb)
returns void language sql set search_path = '' as $$
    insert into food_watch.audit(actor, action, subject, details) values (actor_id, action_name, subject_id, data);
$$;

create function public.watch_profile(actor_id uuid) returns text
language plpgsql security definer set search_path = '' as $$
begin
    insert into food_watch.users(id) values (actor_id) on conflict do nothing;
    return (select role from food_watch.users where id=actor_id);
end;
$$;

create function public.watch_role(actor_id uuid, target_id uuid, new_role text) returns text
language plpgsql security definer set search_path = '' as $$
declare previous text;
begin
    if (select role from food_watch.users where id=actor_id) is distinct from 'administrator' then
        raise exception using errcode='42501', message='Administrator role required';
    end if;
    select role into previous from food_watch.users where id=target_id for update;
    if not found then raise exception using errcode='P0002', message='Account not found'; end if;
    if previous='administrator' or new_role not in ('public','reviewer') or new_role is null then
        raise exception using errcode='42501', message='Administrator roles are provisioned separately';
    end if;
    if previous <> new_role then
        update food_watch.users set role=new_role where id=target_id;
        perform food_watch.record_event(actor_id,'role_changed',target_id,jsonb_build_object('from',previous,'to',new_role));
    end if;
    return new_role;
end;
$$;

create function food_watch.store_attachment(actor_id uuid, case_id uuid, file_purpose text, file_data jsonb)
returns void language plpgsql set search_path = '' as $$
declare file_id uuid;
begin
    if file_data is null then return; end if;
    insert into food_watch.attachments(grievance,uploader,purpose,original_name,source_digest,digest,content)
    values (case_id,actor_id,file_purpose,file_data->>'name',file_data->>'source_digest',
        file_data->>'digest',decode(file_data->>'content','base64'))
    returning id into file_id;
    perform food_watch.record_event(actor_id,'attachment_stored',case_id,
        jsonb_build_object('id',file_id,'purpose',file_purpose,'digest',file_data->>'digest'));
end;
$$;

create function public.watch_submit(actor_id uuid, draft jsonb, file_data jsonb) returns uuid
language plpgsql security definer set search_path = '' as $$
declare case_id uuid; batch_key uuid;
    product_name text := coalesce(draft->>'product_name',draft->>'product');
begin
    insert into food_watch.products values (product_name) on conflict do nothing;
    insert into food_watch.parties values (draft->>'party',draft->>'kind') on conflict do nothing;
    if nullif(draft->>'batch','') is not null then
        insert into food_watch.batches(product,party,kind,code)
        values (product_name,draft->>'party',draft->>'kind',draft->>'batch')
        on conflict (product,party,kind,code) do nothing;
        select id into batch_key from food_watch.batches where product=product_name
            and party=draft->>'party' and kind=draft->>'kind' and code=draft->>'batch';
    end if;
    insert into food_watch.grievances(owner,product,public_category,party,kind,batch_id,place,sample_on,observation)
    values (actor_id,product_name,draft->>'product',draft->>'party',draft->>'kind',batch_key,draft->>'place',
        (draft->>'date')::date,draft->>'observation') returning id into case_id;
    insert into food_watch.decisions(grievance,version,actor,status,note)
    values(case_id,1,actor_id,'Submitted','Submitted for review');
    perform food_watch.record_event(actor_id,'submitted',case_id,'{}');
    perform food_watch.store_attachment(actor_id,case_id,'submission',file_data);
    return case_id;
end;
$$;

create function public.watch_transition(actor_id uuid, case_id uuid, command jsonb, file_data jsonb)
returns integer language plpgsql security definer set search_path = '' as $$
declare current_case food_watch.grievances;
    next_state text := command->>'status';
    local_day date := (clock_timestamp() at time zone 'Asia/Kolkata')::date;
    due date;
    actor_role text;
begin
    select role into actor_role from food_watch.users where id=actor_id for share;
    if actor_role is null or actor_role not in ('reviewer','administrator') then
        raise exception using errcode='42501', message='Reviewer role required';
    end if;
    select * into current_case from food_watch.grievances where id=case_id for update;
    if not found then raise exception using errcode='P0002', message='Grievance not found'; end if;
    if current_case.version is distinct from (command->>'version')::int then
        raise exception using errcode='PT409', message='Grievance changed. Reload before recording a decision';
    end if;
    if next_state is null or not (case current_case.status
        when 'Submitted' then next_state in ('Under Review','Closed')
        when 'Under Review' then next_state in ('More Evidence Required','Verified Evidence','Closed')
        when 'More Evidence Required' then next_state in ('Under Review','Closed')
        when 'Verified Evidence' then next_state in ('Company Notified','Closed')
        when 'Company Notified' then next_state in ('Response Received','No Response Received','Closed')
        when 'No Response Received' then next_state in ('Response Received','Published','Closed')
        when 'Response Received' then next_state in ('Published','Closed')
        when 'Published' then next_state='Closed' else false end) then
        raise exception using errcode='PT409', message='Status transition is not permitted';
    end if;
    if next_state='Company Notified' then
        due := (command->>'deadline')::date;
        if due is null or due < local_day then
            raise exception using errcode='PT409', message='Response deadline must be today or later';
        end if;
        insert into food_watch.notifications(grievance,actor,deadline,reference)
        values(case_id,actor_id,due,command->>'reference');
    elsif next_state='No Response Received' then
        select deadline into due from food_watch.notifications where grievance=case_id;
        if due is null or local_day <= due then
            raise exception using errcode='PT409', message='Response deadline has not passed';
        end if;
    elsif next_state='Response Received' then
        insert into food_watch.responses(grievance,actor,response) values(case_id,actor_id,command->>'reply');
        perform food_watch.store_attachment(actor_id,case_id,'response',file_data);
    end if;
    update food_watch.grievances set status=next_state, version=version+1,
        verification=case next_state when 'Verified Evidence' then 'verified_evidence'
            when 'More Evidence Required' then 'more_evidence_required' else verification end
        where id=case_id;
    insert into food_watch.decisions(grievance,version,actor,status,note)
    values(case_id,current_case.version+1,actor_id,next_state,command->>'note');
    perform food_watch.record_event(actor_id,'decision',case_id,
        jsonb_build_object('from',current_case.status,'to',next_state,'version',current_case.version+1));
    return current_case.version+1;
end;
$$;

create function public.watch_read(actor_id uuid, mode text, case_id uuid, page_no int, filters jsonb default '{}') returns jsonb
language plpgsql security definer set search_path = '' as $$
declare actor_role text; result jsonb;
begin
    select role into actor_role from food_watch.users where id=actor_id;
    if mode='review' and coalesce(actor_role,'') not in ('reviewer','administrator') then
        raise exception using errcode='42501', message='Reviewer role required';
    end if;
    if mode='detail' then
        select to_jsonb(g) || jsonb_build_object(
            'date',g.sample_on,'batch',b.code,
            'history',coalesce((select jsonb_agg(to_jsonb(d)-'grievance' order by d.version)
                from food_watch.decisions d where d.grievance=g.id
                    and (actor_role in ('reviewer','administrator') or d.status='Submitted')),'[]'),
            'notification',case when actor_role in ('reviewer','administrator') then
                (select to_jsonb(n)-'grievance' from food_watch.notifications n where n.grievance=g.id) end,
            'response',case when actor_role in ('reviewer','administrator') then
                (select to_jsonb(r)-'grievance' from food_watch.responses r where r.grievance=g.id) end,
            'attachments',coalesce((select jsonb_agg(jsonb_build_object('id',a.id,'name',a.original_name,
                'purpose',a.purpose,'created_at',a.created_at,'digest',a.digest))
                from food_watch.attachments a where a.grievance=g.id
                    and (actor_role in ('reviewer','administrator') or a.purpose='submission')),'[]'))
        into result from food_watch.grievances g left join food_watch.batches b on g.batch_id=b.id
        where g.id=case_id and (g.owner=actor_id or actor_role in ('reviewer','administrator'));
        if result is null then raise exception using errcode='P0002', message='Grievance not found'; end if;
        return result;
    end if;
    if mode not in ('public','mine','review') then
        raise exception using errcode='42501', message='Invalid view';
    end if;
    select coalesce(jsonb_agg(row), '[]') into result from (
        select g.id,case when mode='public' then g.public_category else g.product end as product,
            g.kind,g.place,g.sample_on as date,g.status,g.verification,g.created_at
        from food_watch.grievances g
        where (mode='public' and g.status='Published'
            and (not (filters ? 'product') or strpos(lower(g.public_category),lower(filters->>'product'))>0)
            and (not (filters ? 'kind') or g.kind=filters->>'kind')
            and (not (filters ? 'verification') or g.verification=filters->>'verification')
            and (not (filters ? 'start') or g.sample_on >= (filters->>'start')::date)
            and (not (filters ? 'end') or g.sample_on <= (filters->>'end')::date)
            and (not (filters ? 'place') or (filters->'place') ? g.place)) or (mode='mine' and g.owner=actor_id) or mode='review'
        order by g.created_at desc,g.id limit 50 offset 50 * (page_no-1)
    ) row;
    return result;
end;
$$;

create function public.watch_download(actor_id uuid, case_id uuid, file_id uuid) returns text
language plpgsql security definer set search_path = '' as $$
declare payload text;
begin
    select encode(a.content,'base64') into payload from food_watch.attachments a
    join food_watch.grievances g on g.id=a.grievance join food_watch.users u on u.id=actor_id
    where a.id=file_id and g.id=case_id and (u.role in ('reviewer','administrator')
        or (g.owner=actor_id and a.purpose='submission'));
    if not found then raise exception using errcode='P0002', message='Attachment not found'; end if;
    perform food_watch.record_event(actor_id,'attachment_downloaded',case_id,jsonb_build_object('id',file_id));
    return payload;
end;
$$;

revoke all on function public.watch_profile(uuid), public.watch_role(uuid,uuid,text),
    public.watch_submit(uuid,jsonb,jsonb), public.watch_transition(uuid,uuid,jsonb,jsonb),
    public.watch_read(uuid,text,uuid,integer,jsonb), public.watch_download(uuid,uuid,uuid)
    from public, anon, authenticated, service_role;
grant execute on function public.watch_profile(uuid), public.watch_role(uuid,uuid,text),
    public.watch_submit(uuid,jsonb,jsonb), public.watch_transition(uuid,uuid,jsonb,jsonb),
    public.watch_read(uuid,text,uuid,integer,jsonb), public.watch_download(uuid,uuid,uuid) to service_role;
commit;
