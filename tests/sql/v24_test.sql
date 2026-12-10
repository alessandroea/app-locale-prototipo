-- Test V24: categorie senza valore di partenza, chiusura degli SOS (chi l'ha creato o 3 «risolto»), rinnovo degli SOS.
-- Si lancia nello SQL Editor di Supabase DOPO aver eseguito supabase/19_v24_categorie_sos.sql.
-- Tutto viene annullato alla fine: il messaggio "RISULTATI V24 (tutto annullato)" è il risultato, non un errore.
-- Usa i due account di prova (A = chi crea, G = l'altro) e altre due persone qualsiasi per la soglia dei 3 «risolto».
do $t$
declare
  A uuid := (select id from public.profiles where username = 'ale23aga');
  G uuid := (select id from public.profiles where username = 'assolarigiovanni');
  X uuid; Y uuid;
  out text := ''; nid uuid; qid uuid; s1 uuid; s2 uuid; s3 uuid; s4 uuid; n int; ok boolean; p public.posts%rowtype; t text; e timestamptz;
begin
  select id into X from public.profiles where id not in (A, G) order by id limit 1;
  select id into Y from public.profiles where id not in (A, G, X) order by id limit 1;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  nid := public.create_post('n', null, null, 'Piazza', 45.70, 9.83, 2000, 3, 'Prova V24: notizia senza categoria', null, array[]::text[]);
  qid := public.create_post('q', null, null, 'Piazza', 45.70, 9.83, 2000, 3, 'Prova V24: domanda con Cibo', null, array['cibo']);
  s1 := public.create_post('s', null, null, 'Parco', 45.70, 9.83, 5000, 3, 'Prova V24: cane smarrito', null, array[]::text[]);
  s2 := public.create_post('s', null, null, 'Parco', 45.70, 9.83, 5000, 3, 'Prova V24: SOS con Non ancora', null, array[]::text[]);
  s3 := public.create_post('s', null, null, 'Parco', 45.70, 9.83, 5000, 3, 'Prova V24: SOS da rinnovare', null, array[]::text[]);
  s4 := public.create_post('s', null, null, 'Parco', 45.70, 9.83, 5000, 3, 'Prova V24: SOS in scadenza', null, array[]::text[]);
  reset role;
  -- 1-2. categorie
  select * into p from public.posts where id = nid;
  out := out || case when p.category = 'generico' and cardinality(p.categories) = 0 then 'OK 1: senza categoria = generico (non più info) | ' else 'ERRORE 1: ' || p.category || ' | ' end;
  select * into p from public.posts where id = qid;
  out := out || case when p.category = 'cibo' and p.categories = array['cibo'] then 'OK 2: categoria scelta salvata | ' else 'ERRORE 2 | ' end;
  -- 3. un «risolto» di G: avviso ad A senza «2 ore», l'SOS resta aperto
  insert into public.post_reactions (post_id, user_id, kind, created_at) values (s1, G, 'resolved', now() - interval '30 minutes');
  select body into t from public.notifications where user_id = A and post_id = s1 order by created_at desc limit 1;
  out := out || case when t like '%Lo chiudi tu%' and t not like '%2 ore%' and not public.sos_closed(s1) then 'OK 3: un risolto non chiude, avviso senza 2 ore | ' else 'ERRORE 3: ' || coalesce(t, 'nessun avviso') || ' | ' end;
  -- 4. al terzo «risolto» si chiude e A riceve l'avviso
  if X is null or Y is null then out := out || 'SALTATO 4: servono almeno 4 profili | ';
  else
    insert into public.post_reactions (post_id, user_id, kind, created_at) values (s1, X, 'resolved', now() - interval '20 minutes');
    ok := public.sos_closed(s1);
    insert into public.post_reactions (post_id, user_id, kind, created_at) values (s1, Y, 'resolved', now() - interval '10 minutes');
    select count(*) into n from public.notifications where user_id = A and post_id = s1 and body like 'Il tuo SOS è chiuso%';
    out := out || case when not ok and public.sos_closed(s1) and n = 1 then 'OK 4: chiuso al terzo risolto, avviso ad A | ' else 'ERRORE 4: ' || ok || ' ' || n || ' | ' end;
    -- 5. «Non ancora» di A azzera il conteggio: due risolto prima e uno dopo non chiudono
    insert into public.post_reactions (post_id, user_id, kind, created_at) values (s2, G, 'resolved', now() - interval '50 minutes'), (s2, X, 'resolved', now() - interval '40 minutes');
    insert into public.post_reactions (post_id, user_id, kind, created_at) values (s2, A, 'hold', now() - interval '30 minutes');
    insert into public.post_reactions (post_id, user_id, kind, created_at) values (s2, Y, 'resolved', now() - interval '20 minutes');
    out := out || case when not public.sos_closed(s2) then 'OK 5: dopo Non ancora si riparte da zero | ' else 'ERRORE 5 | ' end;
  end if;
  -- 6. chi l'ha creato chiude da solo
  insert into public.post_reactions (post_id, user_id, kind) values (s2, A, 'resolved');
  out := out || case when public.sos_closed(s2) then 'OK 6: chiuso da chi l''ha creato | ' else 'ERRORE 6 | ' end;
  -- 7-11. rinnovo: s3 pubblicato 2h30 fa per 3 ore, scade tra 30 minuti
  update public.posts set created_at = now() - interval '150 minutes', expires_at = now() + interval '30 minutes' where id = s3;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  begin perform public.renew_sos(s3); ok := false; exception when others then ok := true; end;
  reset role;
  out := out || case when ok then 'OK 7: solo chi l''ha creato rinnova | ' else 'ERRORE 7 | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  e := public.renew_sos(s3);
  reset role;
  select * into p from public.posts where id = s3;
  out := out || case when p.life = interval '3 hours' and p.expires_at = e and abs(extract(epoch from (p.expires_at - now() - interval '3 hours'))) < 5 and p.renewed_at is not null
    then 'OK 8: rinnovato per 3 ore da adesso | ' else 'ERRORE 8: ' || coalesce(p.life::text, '-') || ' | ' end;
  set local role authenticated;
  begin perform public.renew_sos(s3); ok := false; exception when others then ok := true; end;  -- ora scade tra 3 ore: troppo presto
  reset role;
  out := out || case when ok then 'OK 9: non si rinnova prima dell''ultima ora | ' else 'ERRORE 9 | ' end;
  update public.posts set expires_at = now() - interval '5 hours' where id = s3;            -- scaduto da 5 ore: ricompare
  set local role authenticated;
  begin perform public.renew_sos(s3); ok := true; exception when others then ok := false; end;
  reset role;
  select * into p from public.posts where id = s3;
  out := out || case when ok and p.expires_at > now() + interval '2 hours' then 'OK 10: scaduto da 5 ore, ricompare | ' else 'ERRORE 10 | ' end;
  update public.posts set expires_at = now() - interval '13 hours' where id = s3;           -- scaduto da 13 ore: troppo tardi
  set local role authenticated;
  begin perform public.renew_sos(s3); ok := false; exception when others then ok := true; end;
  begin perform public.renew_sos(s2); ok := ok and false; exception when others then null; end; -- chiuso: rifiutato
  reset role;
  out := out || case when ok then 'OK 11: dopo 12 ore o chiuso non si rinnova | ' else 'ERRORE 11 | ' end;
  -- 12. avviso di rinnovo un'ora prima: una volta sola, non per gli SOS chiusi
  update public.posts set expires_at = now() + interval '40 minutes' where id in (s4, s2);
  update public.posts set renew_notified_at = null where id in (s4, s2);
  perform public.sos_renew_reminders();
  perform public.sos_renew_reminders();
  select count(*) into n from public.notifications where user_id = A and post_id = s4 and kind = 'sos_renew';
  out := out || case when n = 1 and not exists (select 1 from public.notifications where post_id = s2 and kind = 'sos_renew')
    then 'OK 12: avviso di rinnovo una volta, non per i chiusi | ' else 'ERRORE 12: ' || n || ' | ' end;
  out := out || case when exists (select 1 from cron.job where jobname = 'app-locale-sos-rinnovo') then 'OK 13: lavoro ogni 5 minuti attivo' else 'ERRORE 13: lavoro programmato mancante' end;
  raise exception 'RISULTATI V24 (tutto annullato): %', out;
end $t$;
