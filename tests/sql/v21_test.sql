-- Test V21: tipo del pin (Domanda, Notizia, SOS) e categorie multiple, SOS riconosciuto dal tipo.
-- Si lancia nello SQL Editor di Supabase DOPO aver eseguito supabase/17_v21_tipo_categorie.sql.
-- Tutto viene annullato alla fine: il messaggio "RISULTATI V21 (tutto annullato)" è il risultato, non un errore.
do $t$
declare
  A uuid := (select id from public.profiles where username = 'ale23aga');
  G uuid := (select id from public.profiles where username = 'assolarigiovanni');
  out text := ''; pid uuid; qid uuid; eid uuid; vid uuid; n int; r text; ok boolean; p public.posts%rowtype;
begin
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  -- 1. SOS con categoria Traffico (il bug del 04/12): tipo e categoria restano quelli scelti
  pid := public.create_post('s', null, null, 'A4', 45.70, 9.83, 5000, 48, 'Prova V21: SOS in coda', null, array['traffico']);
  -- 2. domanda con due categorie, senza doppioni
  qid := public.create_post('q', null, null, 'Piazza', 45.70, 9.83, 2000, 3, 'Prova V21: dove si mangia dopo la partita?', null, array['cibo','sport','cibo']);
  -- 3. notizia senza categorie
  eid := public.create_post('n', null, null, 'Piazza', 45.70, 9.83, 2000, 3, 'Prova V21: notizia senza categoria', null, array[]::text[]);
  -- 4. chiamata come la V20 (SOS = notizia con 'smarrito')
  vid := public.create_post('n', 'smarrito', null, 'Parco', 45.70, 9.83, 5000, 48, 'Prova V21: SOS dalla V20', null);
  -- 5. categoria non valida rifiutata
  begin
    perform public.create_post('q', null, null, 'X', 45.70, 9.83, 2000, 3, 'Prova V21: categoria sbagliata', null, array['pizza']); ok := false;
  exception when others then ok := true; end;
  reset role;
  select * into p from public.posts where id = pid;
  out := out || case when p.kind = 's' and p.categories = array['traffico'] and p.category = 'smarrito' then 'OK 1: SOS con Traffico salvato come SOS + Traffico | ' else 'ERRORE 1: ' || p.kind || ' ' || p.categories::text || ' | ' end;
  select * into p from public.posts where id = qid;
  out := out || case when p.kind = 'q' and p.categories = array['cibo','sport'] and p.category = 'cibo' then 'OK 2: due categorie, nell''ordine scelto | ' else 'ERRORE 2: ' || p.categories::text || ' | ' end;
  select * into p from public.posts where id = eid;
  out := out || case when p.kind = 'n' and cardinality(p.categories) = 0 then 'OK 3: categorie facoltative | ' else 'ERRORE 3 | ' end;
  select * into p from public.posts where id = vid;
  out := out || case when p.kind = 's' and cardinality(p.categories) = 0 and p.category = 'smarrito' then 'OK 4: chiamata della V20 ancora valida | ' else 'ERRORE 4: ' || p.kind || ' | ' end;
  out := out || case when ok then 'OK 5: categoria sconosciuta rifiutata | ' else 'ERRORE 5 | ' end;
  -- 6. avviso "Confermi?" per il tipo SOS; per una notizia con Emergenza l'avviso è quello normale
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  eid := public.create_post('n', null, null, 'Strada', 45.70, 9.83, 2000, 3, 'Prova V21: incidente', null, array['emergenza']);
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  insert into public.post_reactions (post_id, user_id, kind) values (pid, G, 'resolved'), (eid, G, 'resolved');
  reset role;
  select body into r from public.notifications where user_id = A and post_id = pid and kind = 'resolved';
  out := out || case when r like '%tuo SOS è risolto%Confermi?%' then 'OK 6: SOS riconosciuto dal tipo | ' else 'ERRORE 6: ' || coalesce(r,'nessuno') || ' | ' end;
  select body into r from public.notifications where user_id = A and post_id = eid and kind = 'resolved';
  out := out || case when r like '%dice che è risolto%' and r not like '%SOS%' then 'OK 7: Emergenza senza tipo SOS non chiede conferma | ' else 'ERRORE 7: ' || coalesce(r,'nessuno') || ' | ' end;
  -- 8. avviso agli amici del nuovo SOS
  select body into r from public.notifications where user_id = G and post_id = pid and actor_id = A and kind in ('post_new','nearby','zone');
  out := out || case when r is null or r like '%SOS%' then 'OK 8: avviso di un nuovo SOS con la parola SOS | ' else 'ERRORE 8: ' || r || ' | ' end;
  -- 9. nessun vecchio SOS rimasto come notizia
  select count(*) into n from public.posts where category = 'smarrito' and kind <> 's';
  out := out || case when n = 0 then 'OK 9: vecchi SOS passati al tipo SOS | ' else 'ERRORE 9: ' || n || ' | ' end;
  raise exception 'RISULTATI V21 (tutto annullato): %', out;
end $t$;
