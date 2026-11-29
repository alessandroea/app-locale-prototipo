-- App Locale – V13 (2026-11-29): sicurezza e privacy (revisione del codice V12, commit 86b91a7)
-- Già applicata sul progetto Supabase "app-locale" (migrazione v13_sicurezza_privacy).
-- Gli amministratori (Alessandro e Giovanni) sono inseriti a parte in public.app_admins.

-- ===== 1. Colore e foto del profilo: solo valori sicuri (niente codice dentro l'HTML) =====
update public.profiles set color = '#3150F5' where color is null or color !~ '^#[0-9a-fA-F]{6}$';
alter table public.profiles alter column color set default '#3150F5';
alter table public.profiles add constraint profiles_color_hex check (color ~ '^#[0-9a-fA-F]{6}$');
alter table public.profiles add constraint profiles_avatar_url_storage check (
  avatar_url is null or avatar_url like 'https://tigxpqmedwlwthomvunb.supabase.co/storage/v1/object/public/avatars/%');

-- ===== 3. Blocco utenti nel database =====
create table if not exists public.user_blocks (
  blocker uuid not null default auth.uid() references auth.users(id) on delete cascade,
  blocked uuid not null references auth.users(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (blocker, blocked),
  check (blocker <> blocked)
);
create index if not exists user_blocks_blocked_idx on public.user_blocks (blocked);
alter table public.user_blocks enable row level security;
create policy "vedo chi ho bloccato" on public.user_blocks for select to authenticated
  using (blocker = (select auth.uid()));
create policy "blocco un utente" on public.user_blocks for insert to authenticated
  with check (blocker = (select auth.uid()) and (select public.is_member()));
create policy "sblocco un utente" on public.user_blocks for delete to authenticated
  using (blocker = (select auth.uid()));
revoke update on public.user_blocks from authenticated, anon;

create or replace function public.is_blocked_between(a uuid, b uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select a is not null and b is not null and exists (
    select 1 from public.user_blocks
    where (blocker = a and blocked = b) or (blocker = b and blocked = a));
$$;
revoke execute on function public.is_blocked_between(uuid, uuid) from public, anon;
grant execute on function public.is_blocked_between(uuid, uuid) to authenticated;

-- bloccando qualcuno si chiude anche l'amicizia (e le richieste in sospeso)
create or replace function public.trg_block_cleanup()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  delete from public.friendships
   where (requester_id = new.blocker and addressee_id = new.blocked)
      or (requester_id = new.blocked and addressee_id = new.blocker);
  delete from public.notifications where user_id = new.blocker and actor_id = new.blocked;
  return new;
end $$;
revoke execute on function public.trg_block_cleanup() from public, anon, authenticated;
create trigger user_blocks_cleanup after insert on public.user_blocks
  for each row execute function public.trg_block_cleanup();

-- niente richieste di amicizia tra persone bloccate
drop policy "chiedo l'amicizia" on public.friendships;
create policy "chiedo l'amicizia" on public.friendships for insert to authenticated
  with check ((select public.is_member()) and requester_id = (select auth.uid()) and status = 'pending'
    and not public.is_blocked_between(requester_id, addressee_id));

-- contenuti di chi è bloccato (in entrambe le direzioni) non visibili
drop policy "membri leggono i post" on public.posts;
create policy "membri leggono i post" on public.posts for select to authenticated
  using ((select public.is_member()) and not public.is_blocked_between((select auth.uid()), author_id));
drop policy "membri leggono le risposte" on public.answers;
create policy "membri leggono le risposte" on public.answers for select to authenticated
  using ((select public.is_member()) and not public.is_blocked_between((select auth.uid()), author_id));
drop policy "membri leggono i gruppi" on public.group_posts;
create policy "membri leggono i gruppi" on public.group_posts for select to authenticated
  using ((select public.is_member()) and not public.is_blocked_between((select auth.uid()), author_id));

-- nessun avviso da chi è bloccato
create or replace function public.notify(p_user uuid, p_actor uuid, p_kind text, p_post uuid, p_body text)
returns void language sql security definer set search_path = '' as $$
  insert into public.notifications (user_id, actor_id, kind, post_id, body)
  select p_user, p_actor, p_kind, p_post, p_body
  where p_user is not null and p_user is distinct from p_actor
    and not public.is_blocked_between(p_user, p_actor);
$$;

-- ===== 2. Posizione: revoca atomica e rispettata dalle regole del server =====
create or replace function public.trg_profile_share_off()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.share_location is false and old.share_location is distinct from false then
    delete from public.locations where user_id = new.id;   -- nella stessa transazione dell'aggiornamento
  end if;
  return new;
end $$;
revoke execute on function public.trg_profile_share_off() from public, anon, authenticated;
create trigger profiles_share_off after update of share_location on public.profiles
  for each row execute function public.trg_profile_share_off();

create or replace function public.share_location(p_lat double precision, p_lng double precision, p_accuracy integer, p_precision text, p_hours integer)
returns void language plpgsql security definer set search_path = '' as $$
declare v_lat double precision := p_lat; v_lng double precision := p_lng; v_prec text := coalesce(p_precision, 'exact');
begin
  if not public.is_member() then raise exception 'Accesso non autorizzato'; end if;
  if not coalesce((select share_location from public.profiles where id = auth.uid()), false) then
    delete from public.locations where user_id = auth.uid();
    return;                                   -- interruttore spento: non si salva niente
  end if;
  if p_lat is null or p_lng is null or abs(p_lat) > 90 or abs(p_lng) > 180 then raise exception 'Posizione non valida'; end if;
  if v_prec not in ('exact', 'area') then v_prec := 'exact'; end if;
  if v_prec = 'area' then v_lat := round(p_lat::numeric, 2); v_lng := round(p_lng::numeric, 2); end if;
  insert into public.locations (user_id, lat, lng, accuracy_m, precision, share_until, updated_at)
  values (auth.uid(), v_lat, v_lng, case when v_prec = 'area' then 1000 else least(greatest(coalesce(p_accuracy, 30), 1), 5000) end, v_prec,
          case when p_hours is null or p_hours <= 0 then null else now() + make_interval(hours => least(p_hours, 168)) end, now())
  on conflict (user_id) do update set lat = excluded.lat, lng = excluded.lng, accuracy_m = excluded.accuracy_m,
    precision = excluded.precision, share_until = case when p_hours = -1 then public.locations.share_until else excluded.share_until end,
    updated_at = now();
end $$;

drop policy "posizione mia o di amici che la condividono" on public.locations;
create policy "posizione mia o di amici che la condividono" on public.locations for select to authenticated
  using ((select public.is_member()) and (
    user_id = (select auth.uid())
    or ((share_until is null or share_until > now())
        and public.are_friends((select auth.uid()), user_id)
        and exists (select 1 from public.profiles p where p.id = user_id and p.share_location)
        and not public.is_blocked_between((select auth.uid()), user_id))));

-- ===== 4. Segnalazioni vere e moderazione =====
create table if not exists public.app_admins (
  user_id uuid primary key references auth.users(id) on delete cascade,
  added_at timestamptz not null default now()
);
alter table public.app_admins enable row level security;
revoke all on public.app_admins from anon, authenticated;

create or replace function public.is_admin()
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.app_admins where user_id = auth.uid());
$$;
revoke execute on function public.is_admin() from public, anon;
grant execute on function public.is_admin() to authenticated;

create table if not exists public.content_reports (
  id uuid primary key default gen_random_uuid(),
  reporter uuid not null default auth.uid() references auth.users(id) on delete cascade,
  target_type text not null check (target_type in ('post', 'answer', 'group_post', 'user')),
  target_id uuid not null,
  target_user uuid references auth.users(id) on delete set null,
  reason text not null check (reason in ('spam', 'offensivo', 'falso', 'pericoloso', 'privacy', 'altro')),
  note text check (char_length(note) <= 300),
  excerpt text,
  status text not null default 'aperta' check (status in ('aperta', 'rimosso', 'ignorata')),
  created_at timestamptz not null default now(),
  resolved_by uuid references auth.users(id) on delete set null,
  resolved_at timestamptz,
  unique (reporter, target_type, target_id)
);
create index if not exists content_reports_status_idx on public.content_reports (status, created_at desc);
alter table public.content_reports enable row level security;
create policy "vedo le mie segnalazioni o modero" on public.content_reports for select to authenticated
  using (reporter = (select auth.uid()) or (select public.is_admin()));
revoke insert, update, delete on public.content_reports from anon, authenticated;

alter table public.notifications drop constraint notifications_kind_check;
alter table public.notifications add constraint notifications_kind_check check (kind in (
  'answer', 'answer_also', 'answer_follow', 'best', 'friend_request', 'friend_accept', 'post_new', 'confirm', 'resolved',
  'nearby', 'zone', 'group_post', 'group_reply', 'report'));

create or replace function public.report_content(p_type text, p_id uuid, p_reason text, p_note text default null)
returns uuid language plpgsql security definer set search_path = '' as $$
declare v_user uuid; v_text text; v_post uuid; v_id uuid; r record;
begin
  if not public.is_member() then raise exception 'Accesso non autorizzato'; end if;
  if p_type = 'post' then select author_id, body, id into v_user, v_text, v_post from public.posts where id = p_id;
  elsif p_type = 'answer' then select author_id, body, post_id into v_user, v_text, v_post from public.answers where id = p_id;
  elsif p_type = 'group_post' then select author_id, body into v_user, v_text from public.group_posts where id = p_id;
  elsif p_type = 'user' then select id, display_name into v_user, v_text from public.profiles where id = p_id;
  else raise exception 'Tipo non valido'; end if;
  if v_user is null and v_text is null then raise exception 'Contenuto non trovato'; end if;
  if v_user = auth.uid() then raise exception 'Non puoi segnalare te stesso'; end if;
  insert into public.content_reports (reporter, target_type, target_id, target_user, reason, note, excerpt)
  values (auth.uid(), p_type, p_id, v_user, p_reason, nullif(trim(p_note), ''), left(v_text, 200))
  on conflict (reporter, target_type, target_id) do update set reason = excluded.reason, note = excluded.note, created_at = now(), status = 'aperta'
  returning id into v_id;
  for r in select user_id from public.app_admins loop
    insert into public.notifications (user_id, actor_id, kind, post_id, body)
    values (r.user_id, auth.uid(), 'report', v_post,
            'Nuova segnalazione (' || p_reason || '): “' || left(coalesce(v_text, ''), 60) || '”');
  end loop;
  return v_id;
end $$;
revoke execute on function public.report_content(text, uuid, text, text) from public, anon;
grant execute on function public.report_content(text, uuid, text, text) to authenticated;

create or replace function public.moderate_report(p_id uuid, p_action text)
returns void language plpgsql security definer set search_path = '' as $$
declare v public.content_reports%rowtype;
begin
  if not public.is_admin() then raise exception 'Solo gli amministratori possono moderare'; end if;
  select * into v from public.content_reports where id = p_id;
  if v.id is null then raise exception 'Segnalazione non trovata'; end if;
  if p_action = 'rimuovi' then
    if v.target_type = 'post' then delete from public.posts where id = v.target_id;
    elsif v.target_type = 'answer' then delete from public.answers where id = v.target_id;
    elsif v.target_type = 'group_post' then delete from public.group_posts where id = v.target_id;
    end if;
    update public.content_reports set status = 'rimosso', resolved_by = auth.uid(), resolved_at = now()
     where target_type = v.target_type and target_id = v.target_id and status = 'aperta';
  elsif p_action = 'ignora' then
    update public.content_reports set status = 'ignorata', resolved_by = auth.uid(), resolved_at = now() where id = p_id;
  else raise exception 'Azione non valida'; end if;
end $$;
revoke execute on function public.moderate_report(uuid, text) from public, anon;
grant execute on function public.moderate_report(uuid, text) to authenticated;

-- ===== 7. Gruppi: la risposta deve stare nello stesso gruppo del messaggio a cui risponde =====
create or replace function public.trg_group_post_parent()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_group uuid; v_parent uuid;
begin
  if new.parent_id is null then return new; end if;
  select group_id, parent_id into v_group, v_parent from public.group_posts where id = new.parent_id;
  if v_group is null then raise exception 'Messaggio non trovato'; end if;
  if v_group <> new.group_id then raise exception 'La risposta deve stare nello stesso gruppo'; end if;
  if v_parent is not null then raise exception 'Si risponde solo alle discussioni, non alle risposte'; end if;
  return new;
end $$;
revoke execute on function public.trg_group_post_parent() from public, anon, authenticated;
create trigger group_posts_parent_check before insert or update of parent_id, group_id on public.group_posts
  for each row execute function public.trg_group_post_parent();

-- avvisi dei gruppi: niente avvisi tra persone bloccate
create or replace function public.trg_group_post_notify()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_name text; v_group text; v_parent public.group_posts%rowtype; v_text text; r record;
begin
  select display_name into v_name from public.profiles where id = new.author_id;
  select name into v_group from public.groups where id = new.group_id;
  v_text := '“' || left(new.body, 60) || case when char_length(new.body) > 60 then '…' else '' end || '”';
  if new.parent_id is null then
    for r in select user_id from public.group_members where group_id = new.group_id and user_id <> new.author_id
               and not public.is_blocked_between(user_id, new.author_id) loop
      insert into public.notifications (user_id, actor_id, kind, group_id, body)
      values (r.user_id, new.author_id, 'group_post', new.group_id, coalesce(v_name, 'Qualcuno') || ' in ' || v_group || ': ' || v_text);
    end loop;
  else
    select * into v_parent from public.group_posts where id = new.parent_id;
    for r in select distinct x.uid from (
               select v_parent.author_id as uid
               union select author_id from public.group_posts where parent_id = new.parent_id) x
             where x.uid is not null and x.uid <> new.author_id and not public.is_blocked_between(x.uid, new.author_id) loop
      insert into public.notifications (user_id, actor_id, kind, group_id, body)
      values (r.uid, new.author_id, 'group_reply', new.group_id, coalesce(v_name, 'Qualcuno') || ' ha risposto in ' || v_group || ': ' || v_text);
    end loop;
  end if;
  return new;
end $$;

-- ===== 8. "Segui" salvato nel database, con avvisi veri =====
create table if not exists public.post_follows (
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  post_id uuid not null references public.posts(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (user_id, post_id)
);
create index if not exists post_follows_post_idx on public.post_follows (post_id);
alter table public.post_follows enable row level security;
create policy "vedo cosa seguo" on public.post_follows for select to authenticated using (user_id = (select auth.uid()));
create policy "seguo una conversazione" on public.post_follows for insert to authenticated
  with check (user_id = (select auth.uid()) and (select public.is_member()));
create policy "smetto di seguire" on public.post_follows for delete to authenticated using (user_id = (select auth.uid()));
revoke update on public.post_follows from authenticated, anon;

create or replace function public.trg_answer_notify()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_post public.posts%rowtype; v_name text; v_q text; r record;
begin
  if new.is_demo or new.author_id is null then return new; end if;
  select * into v_post from public.posts where id = new.post_id;
  select display_name into v_name from public.profiles where id = new.author_id;
  v_q := left(v_post.body, 60) || case when char_length(v_post.body) > 60 then '…' else '' end;
  perform public.notify(v_post.author_id, new.author_id, 'answer', v_post.id,
    coalesce(v_name, 'Qualcuno') || ' ha risposto alla tua domanda: “' || v_q || '”');
  for r in select distinct a.author_id from public.answers a
           where a.post_id = new.post_id and a.author_id is not null and a.id <> new.id
             and a.author_id <> new.author_id and a.author_id is distinct from v_post.author_id loop
    perform public.notify(r.author_id, new.author_id, 'answer_also', v_post.id,
      coalesce(v_name, 'Qualcuno') || ' ha risposto anche a: “' || v_q || '”');
  end loop;
  -- chi segue la conversazione (senza doppioni con chi ha già ricevuto un avviso qui sopra)
  for r in select f.user_id from public.post_follows f
           where f.post_id = new.post_id and f.user_id <> new.author_id and f.user_id is distinct from v_post.author_id
             and not exists (select 1 from public.answers a where a.post_id = new.post_id and a.author_id = f.user_id and a.id <> new.id) loop
    perform public.notify(r.user_id, new.author_id, 'answer_follow', v_post.id,
      coalesce(v_name, 'Qualcuno') || ' ha risposto a una conversazione che segui: “' || v_q || '”');
  end loop;
  return new;
end $$;

-- ===== 6. Foto: coda di pulizia quando si cancella un contenuto =====
create table if not exists public.storage_cleanup (
  id bigint generated always as identity primary key,
  bucket text not null,
  path text not null,
  queued_at timestamptz not null default now()
);
alter table public.storage_cleanup enable row level security;
revoke all on public.storage_cleanup from anon, authenticated;

create or replace function public.trg_queue_photo_cleanup()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_prefix text := 'https://tigxpqmedwlwthomvunb.supabase.co/storage/v1/object/public/';
begin
  if old.photo_url is not null and old.photo_url like v_prefix || 'post-photos/%' then
    insert into public.storage_cleanup (bucket, path) values ('post-photos', substr(old.photo_url, char_length(v_prefix || 'post-photos/') + 1));
  end if;
  return old;
end $$;
revoke execute on function public.trg_queue_photo_cleanup() from public, anon, authenticated;
create trigger posts_photo_cleanup after delete on public.posts for each row execute function public.trg_queue_photo_cleanup();
create trigger answers_photo_cleanup after delete on public.answers for each row execute function public.trg_queue_photo_cleanup();
create trigger group_posts_photo_cleanup after delete on public.group_posts for each row execute function public.trg_queue_photo_cleanup();

-- ===== 12. Limite di richieste per utente alla funzione "servizi" =====
create table if not exists public.api_usage (
  user_id uuid not null references auth.users(id) on delete cascade,
  bucket text not null,
  minute timestamptz not null,
  n int not null default 0,
  primary key (user_id, bucket, minute)
);
alter table public.api_usage enable row level security;
revoke all on public.api_usage from anon, authenticated;

create or replace function public.api_hit(p_user uuid, p_bucket text, p_limit int)
returns boolean language plpgsql security definer set search_path = '' as $$
declare v_n int;
begin
  insert into public.api_usage (user_id, bucket, minute, n) values (p_user, p_bucket, date_trunc('minute', now()), 1)
  on conflict (user_id, bucket, minute) do update set n = public.api_usage.n + 1
  returning n into v_n;
  if random() < 0.01 then delete from public.api_usage where minute < now() - interval '1 hour'; end if;
  return v_n <= p_limit;
end $$;
revoke execute on function public.api_hit(uuid, text, int) from public, anon, authenticated;

-- membro dell'app a partire dall'id (per le funzioni del server che non hanno il contesto utente)
create or replace function public.is_member_id(p_user uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from auth.users u join public.members m on lower(m.email) = lower(u.email) where u.id = p_user);
$$;
revoke execute on function public.is_member_id(uuid) from public, anon, authenticated;
