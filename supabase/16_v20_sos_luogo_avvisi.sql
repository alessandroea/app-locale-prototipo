-- App Locale – V20 (04/12/2026)
-- 1. SOS segnato Risolto da un altro utente: chi l'ha creato riceve un avviso chiaro ("Confermi?") e può rispondere
--    "Non ancora risolto" (reazione 'hold', solo per chi ha scritto il post); chi aveva segnalato Risolto riceve la risposta.
--    La chiusura automatica dopo 2 ore senza risposta è calcolata dall'app (nessun lavoro programmato).
-- 2. Raggio degli avvisi: valore di partenza 500 m (prima 1 km). I profili ancora al vecchio valore di partenza passano a 500 m.
-- 3. Risposte con un luogo cliccabile ("Andiamo da…"): nome, indirizzo e coordinate del posto scelto, facoltativi.
-- Tutto è compatibile con la V19 già online (add_answer accetta ancora la chiamata senza luogo).

-- ===== 1. SOS: "Non ancora risolto" =====
alter table public.post_reactions drop constraint if exists post_reactions_kind_check;
alter table public.post_reactions add constraint post_reactions_kind_check check (kind in ('confirm', 'resolved', 'hold'));

drop policy if exists "confermo" on public.post_reactions;
create policy "confermo" on public.post_reactions for insert to authenticated
  with check ((select public.is_member()) and user_id = (select auth.uid())
    and (kind <> 'hold' or exists (select 1 from public.posts p where p.id = post_reactions.post_id and p.author_id = (select auth.uid()))));

create or replace function public.trg_reaction_notify()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_post public.posts%rowtype; v_name text; v_q text; v_sos boolean; r record;
begin
  select * into v_post from public.posts where id = new.post_id;
  if v_post.author_id is null then return new; end if;
  select display_name into v_name from public.profiles where id = new.user_id;
  v_q := left(v_post.body, 60) || case when char_length(v_post.body) > 60 then '…' else '' end;
  v_sos := v_post.category in ('smarrito', 'emergenza');
  -- chi ha creato l'SOS dice "non ancora": lo sa chi l'aveva segnato risolto
  if new.kind = 'hold' then
    for r in select x.user_id from public.post_reactions x
             where x.post_id = new.post_id and x.kind = 'resolved' and x.user_id <> new.user_id loop
      perform public.notify(r.user_id, new.user_id, 'resolved', v_post.id,
        coalesce(v_name, 'Chi l''ha scritto') || ' dice che non è ancora risolto: “' || v_q || '”');
    end loop;
    return new;
  end if;
  -- per un SOS l'avviso "è risolto" arriva anche se la discussione è silenziata: serve la conferma di chi l'ha scritto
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

-- ===== 2. Raggio degli avvisi: 500 m di partenza =====
alter table public.profiles alter column alert_radius_m set default 500;
update public.profiles set alert_radius_m = 500 where alert_radius_m = 1000;

-- ===== 3. Risposte con un luogo =====
alter table public.answers
  add column if not exists place_name text check (place_name is null or char_length(place_name) between 1 and 80),
  add column if not exists place_addr text check (place_addr is null or char_length(place_addr) <= 160),
  add column if not exists place_lat double precision check (place_lat is null or place_lat between -90 and 90),
  add column if not exists place_lng double precision check (place_lng is null or place_lng between -180 and 180);
alter table public.answers drop constraint if exists answers_place_all_or_none;
alter table public.answers add constraint answers_place_all_or_none
  check ((place_name is null) = (place_lat is null) and (place_lat is null) = (place_lng is null));

drop function if exists public.add_answer(uuid, text, double precision, double precision, text);
create or replace function public.add_answer(p_post_id uuid, p_body text, p_lat double precision, p_lng double precision,
  p_photo_url text default null, p_place_name text default null, p_place_addr text default null,
  p_place_lat double precision default null, p_place_lng double precision default null)
returns uuid language plpgsql security definer set search_path = '' as $$
declare v_dist int; v_id uuid; v_pn text := nullif(trim(p_place_name), '');
begin
  if not public.is_member() then raise exception 'Accesso non autorizzato'; end if;
  if p_photo_url is not null and p_photo_url not like
     'https://tigxpqmedwlwthomvunb.supabase.co/storage/v1/object/public/post-photos/' || auth.uid()::text || '/%' then
    raise exception 'Foto non valida';
  end if;
  if v_pn is null or p_place_lat is null or p_place_lng is null then
    v_pn := null;
  end if;
  if p_lat is not null and p_lng is not null then
    select round(extensions.st_distance(p.location,
             extensions.st_setsrid(extensions.st_makepoint(p_lng, p_lat), 4326)::extensions.geography))::int
      into v_dist from public.posts p where p.id = p_post_id;
  end if;
  insert into public.answers (post_id, body, distance_m, author_id, photo_url, place_name, place_addr, place_lat, place_lng)
  values (p_post_id, trim(p_body), v_dist, auth.uid(), p_photo_url, left(v_pn, 80),
          case when v_pn is null then null else left(nullif(trim(p_place_addr), ''), 160) end,
          case when v_pn is null then null else p_place_lat end,
          case when v_pn is null then null else p_place_lng end)
  returning id into v_id;
  return v_id;
end $$;
revoke execute on function public.add_answer(uuid, text, double precision, double precision, text, text, text, double precision, double precision) from public, anon;
grant execute on function public.add_answer(uuid, text, double precision, double precision, text, text, text, double precision, double precision) to authenticated;
