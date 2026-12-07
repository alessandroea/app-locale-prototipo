-- App Locale – V21 (07/12/2026)
-- Nuovo pin: il TIPO è obbligatorio e a scelta singola (Domanda, Notizia, SOS); le CATEGORIE sono facoltative e anche più di una.
-- 1. posts.kind accetta 's' (SOS). Prima l'SOS era una notizia con categoria 'smarrito' e la categoria scelta andava persa
--    (bug segnalato da Giovanni il 04/12: SOS con Traffico riaperto come Notizia con «SOS e smarriti»).
-- 2. posts.categories (elenco, anche vuoto). La vecchia colonna category resta per la V20 ancora aperta su qualche telefono:
--    per un SOS vale 'smarrito' (così la V20 lo mostra ancora come SOS), per domande e notizie è la prima categoria scelta.
-- 3. «SOS e smarriti» diventa la categoria «Smarriti» (chiave 'smarriti'); 'smarrito' resta solo come segno dei vecchi SOS.
-- 4. Un SOS è tale per il tipo, non per la categoria Emergenza: conferma "Confermi?" e avvisi solo per il tipo SOS.
-- Compatibile con la V20 online: create_post accetta ancora la chiamata senza p_categories.

-- ===== 1–2. Tipo SOS e categorie multiple =====
alter table public.posts drop constraint if exists posts_kind_check;
alter table public.posts add constraint posts_kind_check check (kind in ('q', 'n', 's'));

alter table public.posts add column if not exists categories text[] not null default '{}';
alter table public.posts drop constraint if exists posts_categories_check;
alter table public.posts add constraint posts_categories_check check (
  cardinality(categories) <= 9
  and categories <@ array['emergenza','smarriti','traffico','trasporti','info','eventi','natura','sport','cibo']::text[]);

-- dati esistenti: i vecchi SOS diventano tipo SOS (la categoria scelta allora non era stata salvata);
-- le altre domande e notizie portano la loro categoria nel nuovo elenco
update public.posts set kind = 's' where category = 'smarrito' and kind <> 's';
update public.posts set categories = array[category]
  where cardinality(categories) = 0 and category in ('emergenza','traffico','trasporti','info','eventi','natura','sport','cibo');

drop function if exists public.create_post(text,text,text,text,double precision,double precision,int,int,text,text);
create or replace function public.create_post(p_kind text, p_category text, p_place_id text, p_place_label text,
  p_lat double precision, p_lng double precision, p_radius_m integer, p_hours integer, p_body text,
  p_photo_url text default null, p_categories text[] default null)
returns uuid language plpgsql security definer set search_path = '' as $$
declare v_lat double precision; v_lng double precision; v_label text; v_id uuid; v_cats text[]; v_cat text;
begin
  if not public.is_member() then raise exception 'Accesso non autorizzato'; end if;
  if p_kind is null or p_kind not in ('q', 'n', 's') then raise exception 'Scegli il tipo: Domanda, Notizia o SOS'; end if;
  if p_photo_url is not null and p_photo_url not like
     'https://tigxpqmedwlwthomvunb.supabase.co/storage/v1/object/public/post-photos/' || auth.uid()::text || '/%' then
    raise exception 'Foto non valida';
  end if;
  -- categorie: senza doppioni, nell'ordine scelto; la chiamata della V20 (una sola categoria) vale come elenco di una
  select coalesce(array_agg(c order by i), '{}') into v_cats from (
    select distinct on (c) c, i from unnest(coalesce(p_categories,
      case when p_category is null or p_category = 'smarrito' then '{}'::text[] else array[p_category] end)) with ordinality as t(c, i)
    order by c, i) x;
  if cardinality(v_cats) > 9 or not (v_cats <@ array['emergenza','smarriti','traffico','trasporti','info','eventi','natura','sport','cibo']::text[]) then
    raise exception 'Categoria non valida';
  end if;
  -- V20 mandava gli SOS come notizia con categoria 'smarrito'
  if p_kind = 'n' and p_category = 'smarrito' and p_categories is null then p_kind := 's'; end if;
  v_cat := case when p_kind = 's' then 'smarrito' else coalesce(v_cats[1], 'info') end;
  if p_place_id is not null then
    select lat, lng, name into v_lat, v_lng, v_label from public.places where id = p_place_id;
    if v_lat is null then raise exception 'Luogo sconosciuto'; end if;
  else
    if p_lat is null or p_lng is null then raise exception 'Serve la posizione'; end if;
    v_lat := round(p_lat::numeric, 3); v_lng := round(p_lng::numeric, 3); v_label := p_place_label;
  end if;
  insert into public.posts (kind, category, categories, place_id, place_label, lat, lng, radius_m, body, author_id, expires_at, photo_url)
  values (p_kind, v_cat, v_cats, p_place_id, coalesce(v_label, 'Posizione'), v_lat, v_lng,
          coalesce(p_radius_m, 1000), trim(p_body), auth.uid(),
          now() + make_interval(hours => least(greatest(coalesce(p_hours, 3), 1), 48)), p_photo_url)
  returning id into v_id;
  return v_id;
end $$;
revoke execute on function public.create_post(text,text,text,text,double precision,double precision,int,int,text,text,text[]) from public, anon;
grant execute on function public.create_post(text,text,text,text,double precision,double precision,int,int,text,text,text[]) to authenticated;

-- ===== 4. SOS riconosciuto dal tipo =====
create or replace function public.trg_reaction_notify()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_post public.posts%rowtype; v_name text; v_q text; v_sos boolean; r record;
begin
  select * into v_post from public.posts where id = new.post_id;
  if v_post.author_id is null then return new; end if;
  select display_name into v_name from public.profiles where id = new.user_id;
  v_q := left(v_post.body, 60) || case when char_length(v_post.body) > 60 then '…' else '' end;
  v_sos := v_post.kind = 's' or v_post.category = 'smarrito'; -- V21: dal tipo, non più dalla categoria Emergenza
  if new.kind = 'hold' then
    for r in select x.user_id from public.post_reactions x
             where x.post_id = new.post_id and x.kind = 'resolved' and x.user_id <> new.user_id loop
      perform public.notify(r.user_id, new.user_id, 'resolved', v_post.id,
        coalesce(v_name, 'Chi l''ha scritto') || ' dice che non è ancora risolto: “' || v_q || '”');
    end loop;
    return new;
  end if;
  if not (v_sos and new.kind = 'resolved')
     and exists (select 1 from public.post_follows f where f.post_id = new.post_id and f.user_id = v_post.author_id and f.muted) then
    return new;
  end if;
  perform public.notify(v_post.author_id, new.user_id, new.kind, v_post.id,
    case
      when new.kind = 'confirm' then coalesce(v_name, 'Qualcuno') || ' conferma: “' || v_q || '”'
      when v_sos then coalesce(v_name, 'Qualcuno') || ' dice che il tuo SOS è risolto: “' || v_q || '”. Confermi? Se non rispondi si chiude da solo tra 2 ore.'
      else coalesce(v_name, 'Qualcuno') || ' dice che è risolto: “' || v_q || '”'
    end);
  return new;
end $$;
revoke execute on function public.trg_reaction_notify() from public, anon, authenticated;

-- testo degli avvisi per un nuovo SOS (prima diceva "Domanda")
create or replace function public.trg_post_notify()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_name text; v_text text; r record; v_d text; v_what text; v_verb text;
begin
  if new.is_demo or new.author_id is null then return new; end if;
  select display_name into v_name from public.profiles where id = new.author_id;
  v_text := '“' || left(new.body, 60) || case when char_length(new.body) > 60 then '…' else '' end || '”';
  v_what := case new.kind when 'n' then 'Notizia' when 's' then 'SOS' else 'Domanda' end;
  v_verb := case new.kind when 'n' then ' ha pubblicato una notizia' when 's' then ' ha lanciato un SOS' else ' chiede' end;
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
        when 'nearby' then v_what || ' ' || v_d || ', ' || coalesce(v_name, 'qualcuno') || ' su ' || new.place_label || ': ' || v_text
        when 'zone' then 'Novità in ' || r.zone || ': ' || coalesce(v_name, 'qualcuno') || v_verb || ' su ' || new.place_label || ': ' || v_text
        else coalesce(v_name, 'Qualcuno') || case new.kind when 'q' then ' ha chiesto' else v_verb end || ' su ' || new.place_label || ': ' || v_text
      end);
  end loop;
  return new;
end $$;
revoke execute on function public.trg_post_notify() from public, anon, authenticated;
