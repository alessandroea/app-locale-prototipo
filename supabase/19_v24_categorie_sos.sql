-- App Locale – V24 (10/12/2026) – richieste di Giovanni dopo la prova di V23 (documento di progetto, sezione 4, e
-- 03_Ricerca/2026-12-10_Giovanni_riepilogo-richieste-prossima-versione.md, passi 4 e 5).
-- DA ESEGUIRE nell'editor SQL di Supabase PRIMA o SUBITO DOPO aver messo online la V24. Compatibile con la V23:
-- senza questo file la V24 funziona lo stesso, ma il rinnovo degli SOS resta nascosto e l'avviso di rinnovo non parte.
-- NON PROVATO sul database vero (Claude non ha accesso a Supabase): prova a secco con tests/sql/v24_test.sql.
--
-- 1. Categorie: un pin senza categoria non riceve più 'info' (che l'app mostrava come «Servizi e info").
--    La colonna category è obbligatoria, quindi senza categorie si salva 'generico': resta solo nel database e l'app non lo mostra mai.
-- 2. SOS: lo chiude solo chi l'ha creato; unica eccezione, si chiude da solo quando sos_close_n() persone dicono «risolto»
--    (3 nelle prime prove, poi 10: basta cambiare la funzione qui sotto e SOS_CLOSE_N nell'app). Niente più «si chiude da solo tra 2 ore».
--    La chiusura la calcola l'app (come in V20); qui cambiano i testi degli avvisi e c'è la funzione sos_closed() per il rinnovo.
-- 3. SOS: rinnovo. Un'ora prima della scadenza chi l'ha creato riceve un avviso (anche push) per rinnovarlo con la stessa durata
--    della pubblicazione, anche più volte. Se non lo fa il pin scompare alla scadenza ma NON viene cancellato: rinnovandolo entro 12 ore
--    ricompare con risposte, conferme e «risolto». La nuova scadenza parte dal momento del rinnovo.

-- ===== 1. Categorie: nessuna di partenza =====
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
  select coalesce(array_agg(c order by i), '{}') into v_cats from (
    select distinct on (c) c, i from unnest(coalesce(p_categories,
      case when p_category is null or p_category = 'smarrito' then '{}'::text[] else array[p_category] end)) with ordinality as t(c, i)
    order by c, i) x;
  if cardinality(v_cats) > 9 or not (v_cats <@ array['emergenza','smarriti','traffico','trasporti','info','eventi','natura','sport','cibo']::text[]) then
    raise exception 'Categoria non valida';
  end if;
  if p_kind = 'n' and p_category = 'smarrito' and p_categories is null then p_kind := 's'; end if;
  v_vis := case when p_kind = 's' then 'public' when p_visibility = 'friends' then 'friends' else 'public' end;
  -- V24: senza categorie 'generico' (prima 'info'); gli SOS mantengono 'smarrito' come segno per le versioni vecchie
  v_cat := case when p_kind = 's' then 'smarrito' else coalesce(v_cats[1], 'generico') end;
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

-- ===== 2. SOS: chiusura =====
-- soglia di «risolto» che chiude un SOS da solo (prime prove: 3; poi 10)
create or replace function public.sos_close_n() returns integer language sql immutable set search_path = '' as $$ select 3 $$;

-- chiuso = l'ha segnato risolto chi l'ha creato, oppure sos_close_n() altre persone dopo l'ultimo «Non ancora» di chi l'ha creato
create or replace function public.sos_closed(p_post uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.post_reactions r where r.post_id = p.id and r.user_id = p.author_id and r.kind = 'resolved')
      or (select count(*) from public.post_reactions r
          where r.post_id = p.id and r.kind = 'resolved' and r.user_id is distinct from p.author_id
            and r.created_at > coalesce((select max(h.created_at) from public.post_reactions h
                                         where h.post_id = p.id and h.user_id = p.author_id and h.kind = 'hold'), '-infinity'::timestamptz))
         >= public.sos_close_n()
  from public.posts p where p.id = p_post;
$$;
revoke execute on function public.sos_closed(uuid) from public, anon, authenticated;

create or replace function public.trg_reaction_notify()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_post public.posts%rowtype; v_name text; v_q text; v_sos boolean; r record; v_n int; v_left int;
begin
  select * into v_post from public.posts where id = new.post_id;
  if v_post.author_id is null then return new; end if;
  select display_name into v_name from public.profiles where id = new.user_id;
  v_q := left(v_post.body, 60) || case when char_length(v_post.body) > 60 then '…' else '' end;
  v_sos := v_post.kind = 's' or v_post.category = 'smarrito';
  if new.kind = 'hold' then
    for r in select x.user_id from public.post_reactions x
             where x.post_id = new.post_id and x.kind = 'resolved' and x.user_id <> new.user_id loop
      perform public.notify(r.user_id, new.user_id, 'resolved', v_post.id,
        coalesce(v_name, 'Chi l''ha scritto') || ' dice che non è ancora risolto: “' || v_q || '”');
    end loop;
    return new;
  end if;
  -- V24: con questo «risolto» l'SOS raggiunge la soglia e si chiude da solo: lo sa chi l'ha creato (anche con la discussione silenziata)
  if v_sos and new.kind = 'resolved' and new.user_id <> v_post.author_id then
    select count(*) into v_n from public.post_reactions x
      where x.post_id = new.post_id and x.kind = 'resolved' and x.user_id <> v_post.author_id
        and x.created_at > coalesce((select max(h.created_at) from public.post_reactions h
                                     where h.post_id = new.post_id and h.user_id = v_post.author_id and h.kind = 'hold'), '-infinity'::timestamptz);
    if v_n = public.sos_close_n() then
      perform public.notify(v_post.author_id, new.user_id, 'resolved', v_post.id,
        'Il tuo SOS è chiuso: ' || v_n || ' persone dicono che è risolto. “' || v_q || '”');
      return new;
    end if;
  end if;
  if not (v_sos and new.kind = 'resolved')
     and exists (select 1 from public.post_follows f where f.post_id = new.post_id and f.user_id = v_post.author_id and f.muted) then
    return new;
  end if;
  v_left := greatest(public.sos_close_n() - coalesce(v_n, 0), 1);
  perform public.notify(v_post.author_id, new.user_id, new.kind, v_post.id,
    case
      when new.kind = 'confirm' then coalesce(v_name, 'Qualcuno') || ' conferma: “' || v_q || '”'
      when v_sos then coalesce(v_name, 'Qualcuno') || ' dice che il tuo SOS è risolto: “' || v_q || '”. Confermi? Lo chiudi tu; si chiude da solo se lo dicono altre '
        || v_left || case when v_left = 1 then ' persona.' else ' persone.' end
      else coalesce(v_name, 'Qualcuno') || ' dice che è risolto: “' || v_q || '”'
    end);
  return new;
end $$;
revoke execute on function public.trg_reaction_notify() from public, anon, authenticated;

-- ===== 3. SOS: rinnovo =====
alter table public.posts
  add column if not exists life interval,                 -- durata della pubblicazione, salvata al primo rinnovo
  add column if not exists renewed_at timestamptz,        -- ultimo rinnovo (la scadenza riparte da qui)
  add column if not exists renew_notified_at timestamptz; -- avviso «scade tra un'ora» già mandato per questa scadenza

alter table public.notifications drop constraint if exists notifications_kind_check;
alter table public.notifications add constraint notifications_kind_check check (kind = any (array[
  'answer','answer_also','answer_follow','best','friend_request','friend_accept','post_new','confirm','resolved',
  'nearby','zone','group_post','group_reply','report','mention','sos_renew']));

-- rinnova un mio SOS: da un'ora prima della scadenza fino a 12 ore dopo; stessa durata della pubblicazione, a partire da adesso
create or replace function public.renew_sos(p_post uuid)
returns timestamptz language plpgsql security definer set search_path = '' as $$
declare v public.posts%rowtype; v_life interval; v_exp timestamptz;
begin
  if not public.is_member() then raise exception 'Accesso non autorizzato'; end if;
  select * into v from public.posts where id = p_post for update;
  if v.id is null or v.author_id is distinct from auth.uid() then raise exception 'Puoi rinnovare solo i tuoi SOS'; end if;
  if v.kind <> 's' then raise exception 'Si rinnovano solo gli SOS'; end if;
  if public.sos_closed(p_post) then raise exception 'Questo SOS è già chiuso'; end if;
  if now() < v.expires_at - interval '1 hour' then raise exception 'Si può rinnovare dall''ora prima della scadenza'; end if;
  if now() > v.expires_at + interval '12 hours' then raise exception 'Sono passate più di 12 ore dalla scadenza: pubblica un nuovo SOS'; end if;
  v_life := coalesce(v.life, v.expires_at - v.created_at);
  v_life := least(greatest(v_life, interval '1 hour'), interval '48 hours');
  v_exp := now() + v_life;
  update public.posts set life = v_life, renewed_at = now(), expires_at = v_exp, renew_notified_at = null where id = p_post;
  return v_exp;
end $$;
revoke execute on function public.renew_sos(uuid) from public, anon;
grant execute on function public.renew_sos(uuid) to authenticated;

-- avvisi «il tuo SOS scade tra meno di un'ora»: una volta per scadenza, solo SOS veri e non chiusi
create or replace function public.sos_renew_reminders()
returns integer language plpgsql security definer set search_path = '' as $$
declare r record; v_n int := 0; v_h int; v_q text;
begin
  for r in select p.* from public.posts p
           where p.kind = 's' and not p.is_demo and p.author_id is not null
             and p.expires_at > now() and p.expires_at <= now() + interval '1 hour'
             and p.renew_notified_at is null
           for update skip locked loop
    update public.posts set renew_notified_at = now() where id = r.id;
    continue when public.sos_closed(r.id);
    v_h := greatest(1, round(extract(epoch from coalesce(r.life, r.expires_at - coalesce(r.renewed_at, r.created_at))) / 3600)::int);
    v_q := left(r.body, 60) || case when char_length(r.body) > 60 then '…' else '' end;
    perform public.notify(r.author_id, null, 'sos_renew', r.id,
      'Il tuo SOS scade tra meno di un''ora: “' || v_q || '”. Serve ancora aiuto? Tocca per rinnovarlo per altre ' || v_h
      || case when v_h = 1 then ' ora.' else ' ore.' end || ' Se non lo rinnovi sparisce dalla mappa, ma puoi farlo ricomparire entro 12 ore.');
    v_n := v_n + 1;
  end loop;
  return v_n;
end $$;
revoke execute on function public.sos_renew_reminders() from public, anon, authenticated;

-- ogni 5 minuti (pg_cron è già attivo dalla V13 per la pulizia delle foto)
select cron.schedule('app-locale-sos-rinnovo', '*/5 * * * *', 'select public.sos_renew_reminders()');

-- Controlli dopo l'esecuzione:
--   select jobname, schedule from cron.job;                       -- deve comparire app-locale-sos-rinnovo
--   select public.sos_close_n();                                  -- 3
-- Per passare alla soglia di 10: create or replace function public.sos_close_n() ... select 10, e SOS_CLOSE_N=10 in index.html.
