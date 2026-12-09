-- V22 (09/12/2026) – Pin visibili a tutti (di base) o solo agli amici. Gli SOS sono sempre pubblici.
-- DA ESEGUIRE nell'editor SQL di Supabase PRIMA di mettere online la V22 (altrimenti l'app V22 funziona lo stesso ma l'icona degli amici
-- non compare e ogni pin resta pubblico). NON PROVATO sul database vero: Giovanni/Claude non hanno accesso a Supabase. Alessandro: leggi e prova prima su una copia.
-- Compatibile con V21: le chiamate senza p_visibility continuano a funzionare (pubblico).
-- ATTENZIONE: create_post cambia firma (nuovo parametro in fondo): la vecchia funzione a 11 parametri viene eliminata e ricreata.

alter table public.posts add column if not exists visibility text not null default 'public';
alter table public.posts drop constraint if exists posts_visibility_check;
alter table public.posts add constraint posts_visibility_check check (visibility in ('public','friends'));
alter table public.posts drop constraint if exists posts_sos_pubblico;
alter table public.posts add constraint posts_sos_pubblico check (kind <> 's' or visibility = 'public');

-- lettura: pubblici a tutti i membri, "solo amici" solo all'autore e ai suoi amici (sempre senza bloccati). Le risposte seguono il pin:
-- la sottoquery su posts è soggetta alla stessa regola.
drop policy if exists "membri leggono i post" on public.posts;
create policy "membri leggono i post" on public.posts for select to authenticated
  using ((select public.is_member()) and not public.is_blocked_between((select auth.uid()), author_id)
    and (visibility = 'public' or author_id = (select auth.uid()) or public.are_friends((select auth.uid()), author_id)));
drop policy if exists "membri leggono le risposte" on public.answers;
create policy "membri leggono le risposte" on public.answers for select to authenticated
  using ((select public.is_member()) and not public.is_blocked_between((select auth.uid()), author_id)
    and exists (select 1 from public.posts p where p.id = post_id));

-- create_post con visibilità
drop function if exists public.create_post(text,text,text,text,double precision,double precision,int,int,text,text,text[]);
create or replace function public.create_post(p_kind text, p_category text, p_place_id text, p_place_label text,
  p_lat double precision, p_lng double precision, p_radius_m integer, p_hours integer, p_body text,
  p_photo_url text default null, p_categories text[] default null, p_visibility text default 'public')
returns uuid language plpgsql security definer set search_path = '' as $$
declare v_vis text; v_lat double precision; v_lng double precision; v_label text; v_id uuid; v_cats text[]; v_cat text;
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
  -- V22: pubblico a tutti di base; solo amici a richiesta; gli SOS sono sempre pubblici
  v_vis := case when p_kind = 's' then 'public' when p_visibility = 'friends' then 'friends' else 'public' end;
  v_cat := case when p_kind = 's' then 'smarrito' else coalesce(v_cats[1], 'info') end;
  if p_place_id is not null then
    select lat, lng, name into v_lat, v_lng, v_label from public.places where id = p_place_id;
    if v_lat is null then raise exception 'Luogo sconosciuto'; end if;
  else
    if p_lat is null or p_lng is null then raise exception 'Serve la posizione'; end if;
    v_lat := round(p_lat::numeric, 3); v_lng := round(p_lng::numeric, 3); v_label := p_place_label;
  end if;
  insert into public.posts (kind, category, categories, place_id, place_label, lat, lng, radius_m, body, author_id, expires_at, photo_url, visibility)
  values (p_kind, v_cat, v_cats, p_place_id, coalesce(v_label, 'Posizione'), v_lat, v_lng,
          coalesce(p_radius_m, 1000), trim(p_body), auth.uid(),
          now() + make_interval(hours => least(greatest(coalesce(p_hours, 3), 1), 48)), p_photo_url, v_vis)
  returning id into v_id;
  return v_id;
end $$;
revoke execute on function public.create_post(text,text,text,text,double precision,double precision,int,int,text,text,text[],text) from public, anon;
grant execute on function public.create_post(text,text,text,text,double precision,double precision,int,int,text,text,text[],text) to authenticated;

-- avvisi: i pin solo amici avvisano solo gli amici (non chi è vicino o segue la zona)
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
      where new.visibility = 'public' and m.alerts_nearby and a.updated_at > now() - interval '3 days'
        and extensions.st_dwithin(a.location, new.location, least(new.radius_m, m.alert_radius_m))
      union all
      select z.user_id, 2, 'zone', z.name, null
      from public.followed_zones z join membri m on m.id = z.user_id
      where new.visibility = 'public' and extensions.st_dwithin(z.location, new.location, z.radius_m)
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

-- Prova a mano dopo l'esecuzione (con due utenti, amici e non):
--   1) A pubblica con p_visibility='friends': B (amico) lo vede, C (non amico) no.
--   2) A pubblica un SOS con p_visibility='friends': risulta comunque 'public'.
--   3) C non riceve avvisi "nearby"/"zone" per il pin solo amici; B riceve "post_new".
