-- App Locale – V16 (2026-12-01): informativa privacy e consenso alla posizione, filtro delle parole,
-- distanze negli avvisi più chiare. Applicata sul progetto Supabase "app-locale" (migrazione v16_privacy_filtro_distanze).

-- ===== 1. Informativa privacy e consenso esplicito alla posizione =====
-- Il GDPR non accetta un consenso già spuntato: dalla V16 la posizione per gli amici parte SPENTA
-- e si accende solo con un gesto della persona (all'iscrizione, nella finestra del consenso o dal Profilo).
alter table public.profiles add column if not exists privacy_accepted_at timestamptz;
alter table public.profiles add column if not exists privacy_version text;
alter table public.profiles add column if not exists location_consent_at timestamptz;
alter table public.profiles alter column share_location set default false;

-- Accendere la posizione è un consenso: lo registro con data e ora; spegnerla lo ritira.
create or replace function public.trg_location_consent()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.share_location and not coalesce(old.share_location, false) then new.location_consent_at := now(); end if;
  if not new.share_location then new.location_consent_at := null; end if;
  return new;
end $$;
revoke execute on function public.trg_location_consent() from public, anon, authenticated;
drop trigger if exists profiles_location_consent on public.profiles;
create trigger profiles_location_consent before update of share_location on public.profiles
  for each row execute function public.trg_location_consent();

-- Una sola chiamata dalla finestra del consenso: accetta l'informativa e sceglie la posizione
create or replace function public.accept_privacy(p_version text, p_share_location boolean)
returns void language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_member() then raise exception 'Accesso non autorizzato'; end if;
  update public.profiles
     set privacy_accepted_at = now(), privacy_version = left(coalesce(p_version, ''), 20),
         share_location = coalesce(p_share_location, false),
         location_consent_at = case when coalesce(p_share_location, false) then now() else null end
   where id = auth.uid();
  if not coalesce(p_share_location, false) then delete from public.locations where user_id = auth.uid(); end if;
end $$;
revoke execute on function public.accept_privacy(text, boolean) from public, anon;
grant execute on function public.accept_privacy(text, boolean) to authenticated;

-- Chi non ha mai dato il consenso esplicito (posizione accesa di default dalla V09) non viene salvato
-- finché non conferma: il server rifiuta in silenzio e cancella l'ultima posizione.
create or replace function public.share_location(p_lat double precision, p_lng double precision, p_accuracy integer, p_precision text, p_hours integer)
returns void language plpgsql security definer set search_path = '' as $$
declare v_lat double precision := p_lat; v_lng double precision := p_lng; v_prec text := coalesce(p_precision, 'exact');
begin
  if not public.is_member() then raise exception 'Accesso non autorizzato'; end if;
  if not coalesce((select share_location and location_consent_at is not null from public.profiles where id = auth.uid()), false) then
    delete from public.locations where user_id = auth.uid();
    return;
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

-- Gli amici vedono la posizione solo di chi ha dato il consenso
drop policy if exists "posizione mia o di amici che la condividono" on public.locations;
create policy "posizione mia o di amici che la condividono" on public.locations for select using (
  (select public.is_member()) and (user_id = (select auth.uid()) or (
    (share_until is null or share_until > now()) and public.are_friends((select auth.uid()), user_id)
    and exists (select 1 from public.profiles p where p.id = locations.user_id and p.share_location and p.location_consent_at is not null)
    and not public.is_blocked_between((select auth.uid()), user_id))));

-- ===== 2. Filtro delle parole (richiesto dall'App Store per i contenuti degli utenti) =====
-- Elenco modificabile dagli amministratori dallo SQL Editor: insert into public.banned_words values ('parola');
-- Si confronta la parola intera, senza accenti, con le sostituzioni più comuni (0→o, 1→i, 3→e, 4→a, @→a, $→s).
create table if not exists public.banned_words (word text primary key check (word = lower(word) and char_length(word) between 2 and 40));
alter table public.banned_words enable row level security;   -- nessuna regola: la leggono solo le funzioni del database
insert into public.banned_words (word) values
  ('stronzo'),('stronza'),('stronzi'),('stronze'),('coglione'),('cogliona'),('coglioni'),('vaffanculo'),('fanculo'),
  ('troia'),('troie'),('puttana'),('puttane'),('zoccola'),('zoccole'),('bastardo'),('bastarda'),('bastardi'),
  ('figlio di puttana'),('frocio'),('froci'),('ricchione'),('ricchioni'),('negro'),('negri'),('negra'),('terrone'),('terroni'),
  ('mongoloide'),('cazzone'),('testa di cazzo'),('pezzo di merda'),
  ('fuck'),('fucking'),('motherfucker'),('cunt'),('nigger'),('nigga'),('faggot'),('retard'),('whore'),('slut'),('bitch'),('kys'),('kill yourself')
on conflict do nothing;

create or replace function public.text_norm(t text)
returns text language sql immutable set search_path = '' as $$
  select regexp_replace(
           translate(lower(coalesce(t, '')), 'àáâäèéêëìíîïòóôöùúûüç0134@$', 'aaaaeeeeiiiioooouuuucoieaas'),
           '[^a-z]+', ' ', 'g');
$$;

create or replace function public.text_allowed(t text)
returns boolean language sql stable security definer set search_path = '' as $$
  select not exists (
    select 1 from public.banned_words w
    where ' ' || public.text_norm(t) || ' ' like '% ' || w.word || ' %');
$$;
revoke execute on function public.text_allowed(text) from public, anon;
grant execute on function public.text_allowed(text) to authenticated;   -- l'app lo usa per avvisare prima di inviare

-- (correzione delle 09:03, migrazione v16_fix_text_filter: la prima versione usava un CASE su new.name/new.body che in
--  PL/pgSQL fallisce sulle tabelle senza quel campo; per 13 minuti ha bloccato i nuovi post. Ora legge i campi come JSON.)
create or replace function public.trg_text_filter()
returns trigger language plpgsql security definer set search_path = '' as $$
declare j jsonb := to_jsonb(new); v text;
begin
  v := concat_ws(' ', j->>'body', j->>'place_label', j->>'name', j->>'description', j->>'display_name', j->>'username');
  if not public.text_allowed(v) then
    raise exception 'Il testo contiene parole non consentite: riformulalo, per favore' using errcode = 'P0001', hint = 'filtro';
  end if;
  return new;
end $$;
revoke execute on function public.trg_text_filter() from public, anon, authenticated;
drop trigger if exists posts_text_filter on public.posts;
create trigger posts_text_filter before insert or update of body, place_label on public.posts for each row execute function public.trg_text_filter();
drop trigger if exists answers_text_filter on public.answers;
create trigger answers_text_filter before insert or update of body on public.answers for each row execute function public.trg_text_filter();
drop trigger if exists group_posts_text_filter on public.group_posts;
create trigger group_posts_text_filter before insert or update of body on public.group_posts for each row execute function public.trg_text_filter();
drop trigger if exists groups_text_filter on public.groups;
create trigger groups_text_filter before insert or update of name, description on public.groups for each row execute function public.trg_text_filter();
drop trigger if exists profiles_text_filter on public.profiles;
-- solo in modifica: l'iscrizione crea il profilo dal nome dell'email e non deve mai bloccarsi
create trigger profiles_text_filter before update of display_name, username on public.profiles for each row execute function public.trg_text_filter();

-- ===== 3. Distanza negli avvisi "vicino a te" =====
-- Prima: "(111 m)" calcolato dall'ultima posizione salvata per gli avvisi (arrotondata a circa 100 m e
-- aggiornata ogni 300 m o 10 minuti), mentre la mappa mostra la distanza dal GPS di adesso: due numeri diversi.
-- Ora l'avviso dice "a circa X m da dove eri" (arrotondato a 50 m); l'app mostra accanto la distanza di adesso.
create or replace function public.trg_post_notify()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_name text; v_text text; r record; v_d text;
begin
  if new.is_demo or new.author_id is null then return new; end if;
  select display_name into v_name from public.profiles where id = new.author_id;
  v_text := '“' || left(new.body, 60) || case when char_length(new.body) > 60 then '…' else '' end || '”';
  for r in
    with membri as (
      select p.id, p.alerts_nearby, p.alert_radius_m from public.profiles p
      join auth.users u on u.id = p.id
      join public.members m on lower(m.email) = lower(u.email)
      where p.id <> new.author_id
    ), cand as (
      select m.id, 1 as pri, 'nearby' as kind, null::text as zone,
             round(extensions.st_distance(a.location, new.location))::int as d
      from membri m join public.alert_positions a on a.user_id = m.id
      where m.alerts_nearby and a.updated_at > now() - interval '3 days'
        and extensions.st_dwithin(a.location, new.location, least(new.radius_m, m.alert_radius_m))
      union all
      select z.user_id, 2, 'zone', z.name, null
      from public.followed_zones z join membri m on m.id = z.user_id
      where extensions.st_dwithin(z.location, new.location, z.radius_m)
      union all
      select m.id, 3, 'post_new', null, null
      from membri m where public.are_friends(new.author_id, m.id)
    )
    select distinct on (id) id, kind, zone, d from cand order by id, pri, zone
  loop
    v_d := case when r.d is null then '' when r.d < 150 then 'a meno di 150 m da dove eri'
                when r.d < 1000 then 'a circa ' || (round(r.d / 50.0) * 50)::int || ' m da dove eri'
                else 'a circa ' || round(r.d / 1000.0, 1) || ' km da dove eri' end;
    perform public.notify(r.id, new.author_id, r.kind, new.id,
      case r.kind
        when 'nearby' then case when new.kind = 'n' then 'Notizia' else 'Domanda' end
             || ' ' || v_d || ', ' || coalesce(v_name, 'qualcuno') || ' su ' || new.place_label || ': ' || v_text
        when 'zone' then 'Novità in ' || r.zone || ': ' || coalesce(v_name, 'qualcuno')
             || case when new.kind = 'n' then ' ha pubblicato una notizia' else ' chiede' end || ' su ' || new.place_label || ': ' || v_text
        else coalesce(v_name, 'Qualcuno') || case when new.kind = 'n' then ' ha pubblicato una notizia' else ' ha chiesto' end
             || ' su ' || new.place_label || ': ' || v_text
      end);
  end loop;
  return new;
end $$;

-- ===== 4. Categoria: niente più "Servizi e info" automatico =====
-- L'app ora chiede di scegliere la categoria (e ne propone una dal testo). Il database resta compatibile
-- con la V15 online, che manda sempre una categoria.
