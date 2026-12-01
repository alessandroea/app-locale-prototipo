-- Test V16: consenso alla posizione, filtro delle parole, distanza negli avvisi.
-- Si lancia nello SQL Editor di Supabase (o con execute_sql). Tutto viene annullato alla fine.
-- Ultima esecuzione: 01/12/2026, 10 controlli su 10 OK.
do $t$
declare
  A uuid := (select id from public.profiles where display_name = 'Alessandro' limit 1);
  G uuid := (select id from public.profiles where display_name = 'Giovanni' limit 1);
  out text := ''; n int; pid uuid; r text; ok boolean;
begin
  ------------------------------------------------------------------ 1. consenso alla posizione
  update public.profiles set share_location = true, location_consent_at = null where id = A;   -- come un iscritto della V09-V15
  update public.profiles set location_consent_at = null where id = A;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  perform public.share_location(51.46, -0.30, 20, 'exact', 0);
  reset role;
  select count(*) into n from public.locations where user_id = A;
  out := out || case when n = 0 then 'OK 1: senza consenso esplicito la posizione non viene salvata | ' else 'ERRORE 1 | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  perform public.accept_privacy('2026-12-01', true);
  perform public.share_location(51.46, -0.30, 20, 'exact', 0);
  reset role;
  select count(*) into n from public.locations where user_id = A;
  out := out || case when n = 1 and (select privacy_accepted_at is not null and location_consent_at is not null from public.profiles where id = A)
                     then 'OK 1b: dopo il consenso la posizione si salva, con data del consenso | ' else 'ERRORE 1b | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  update public.profiles set share_location = false where id = A;
  reset role;
  out := out || case when (select location_consent_at is null from public.profiles where id = A) and not exists (select 1 from public.locations where user_id = A)
                     then 'OK 1c: spegnendo si ritira il consenso e la posizione sparisce | ' else 'ERRORE 1c | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  update public.profiles set share_location = true where id = A;
  reset role;
  out := out || case when (select location_consent_at is not null from public.profiles where id = A)
                     then 'OK 1d: accendere dal Profilo registra il consenso | ' else 'ERRORE 1d | ' end;
  out := out || case when (select column_default from information_schema.columns where table_schema='public' and table_name='profiles' and column_name='share_location') = 'false'
                     then 'OK 1e: per i nuovi iscritti la posizione parte spenta | ' else 'ERRORE 1e | ' end;

  ------------------------------------------------------------------ 2. filtro delle parole
  out := out || case when not public.text_allowed('Sei proprio uno str0nz0!') and not public.text_allowed('FIGLIO DI PUTTANA')
                      and public.text_allowed('C''è una festa a Gorlago stasera?') and public.text_allowed('Il treno è in ritardo, che coda')
                     then 'OK 2: il filtro blocca gli insulti (anche scritti con numeri) e lascia passare il resto | ' else 'ERRORE 2 | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  begin pid := public.create_post('q','info',null,'Prova',51.46,-0.30,1000,3,'Che coglione chi ha parcheggiato qui',null); out := out || 'ERRORE 2b: post offensivo accettato | ';
  exception when others then out := out || case when sqlerrm like '%parole non consentite%' then 'OK 2b: post offensivo rifiutato con un messaggio chiaro | ' else 'ERRORE 2b: ' || sqlerrm || ' | ' end; end;
  begin update public.profiles set display_name = 'bitch' where id = A; out := out || 'ERRORE 2c: nome offensivo accettato | ';
  exception when others then out := out || 'OK 2c: nome offensivo rifiutato | '; end;
  pid := public.create_post('q','eventi',null,'Via Postorre, Gorlago',51.4615,-0.3060,1000,3,'Com''è la festa di Sant''Andrea?',null);
  reset role;
  out := out || 'OK 2d: post normale pubblicato | ';

  ------------------------------------------------------------------ 3. distanza negli avvisi
  insert into public.alert_positions (user_id, location, updated_at)
  values (G, extensions.st_setsrid(extensions.st_makepoint(-0.3050, 51.4630), 4326)::extensions.geography, now())
  on conflict (user_id) do update set location = excluded.location, updated_at = now();
  update public.profiles set alerts_nearby = true, alert_radius_m = 1000 where id = G;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  pid := public.create_post('q','eventi',null,'Piazza',51.4615,-0.3060,1000,3,'Prova distanza avviso',null);
  reset role;
  select body into r from public.notifications where user_id = G and post_id = pid limit 1;
  out := out || case when r like 'Domanda a circa % m da dove eri%' or r like 'Domanda a meno di 150 m da dove eri%'
                     then 'OK 3: l''avviso dice "a circa X m da dove eri" (' || split_part(r, ',', 1) || ') | ' else 'ERRORE 3: ' || coalesce(r, 'nessun avviso') || ' | ' end;

  raise exception 'RISULTATI V16 (tutto annullato): %', out;
end $t$;
