-- Test V20: SOS risolto da un altro utente ("Non ancora"), avvisi a 500 m, risposte con un luogo.
-- Si lancia nello SQL Editor di Supabase DOPO aver eseguito supabase/16_v20_sos_luogo_avvisi.sql.
-- Tutto viene annullato alla fine: il messaggio "RISULTATI V20 (tutto annullato)" è il risultato, non un errore.
do $t$
declare
  A uuid := (select id from public.profiles where username = 'ale23aga');
  G uuid := (select id from public.profiles where username = 'assolarigiovanni');
  out text := ''; pid uuid; qid uuid; aid uuid; n int; r text; ok boolean;
begin
  -- 1. SOS di Alessandro, Giovanni lo segna risolto: avviso "Confermi?" anche se la discussione è silenziata
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  pid := public.create_post('n','smarrito',null,'Parco',45.70,9.83,5000,48,'Prova V20: cane smarrito',null);
  perform public.set_post_follow(pid, 'mute');
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  insert into public.post_reactions (post_id, user_id, kind) values (pid, G, 'resolved');
  reset role;
  select body into r from public.notifications where user_id = A and post_id = pid and kind = 'resolved';
  out := out || case when r like '%dice che il tuo SOS è risolto%Confermi?%' then 'OK 1: avviso "Confermi?" a chi ha creato l''SOS | ' else 'ERRORE 1: ' || coalesce(r,'nessuno') || ' | ' end;
  -- 2. Giovanni non può dire "Non ancora" su un SOS non suo
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  begin
    insert into public.post_reactions (post_id, user_id, kind) values (pid, G, 'hold'); ok := false;
  exception when others then ok := true; end;
  reset role;
  out := out || case when ok then 'OK 2: "Non ancora" solo per chi ha creato l''SOS | ' else 'ERRORE 2 | ' end;
  -- 3. Alessandro dice "Non ancora": Giovanni riceve l'avviso
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  insert into public.post_reactions (post_id, user_id, kind) values (pid, A, 'hold');
  reset role;
  select body into r from public.notifications where user_id = G and post_id = pid and actor_id = A and kind = 'resolved'; -- V21: c'è anche l'avviso agli amici del nuovo post
  out := out || case when r like '%non è ancora risolto%' then 'OK 3: chi aveva segnato risolto sa che non lo è ancora | ' else 'ERRORE 3: ' || coalesce(r,'nessuno') || ' | ' end;
  -- 4. domanda normale: testo di prima
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  qid := public.create_post('q','cibo',null,'Piazza',45.70,9.83,5000,3,'Prova V20: dove si mangia?',null);
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  insert into public.post_reactions (post_id, user_id, kind) values (qid, G, 'resolved');
  -- 5. risposta con un luogo, e risposta senza luogo come in V19
  aid := public.add_answer(qid, 'Andiamo da Mario', null, null, null, 'Pizzeria da Mario', 'Via Roma 3, Gorlago', 45.6741, 9.8262);
  perform public.add_answer(qid, 'Anche io', null, null, null);
  reset role;
  select body into r from public.notifications where user_id = A and post_id = qid and kind = 'resolved';
  out := out || case when r like '%dice che è risolto%' and r not like '%SOS%' then 'OK 4: domanda normale, avviso come prima | ' else 'ERRORE 4: ' || coalesce(r,'nessuno') || ' | ' end;
  select count(*) into n from public.answers where id = aid and place_name = 'Pizzeria da Mario' and place_lat = 45.6741 and place_addr like 'Via Roma%';
  out := out || case when n = 1 then 'OK 5: risposta con luogo salvata | ' else 'ERRORE 5 | ' end;
  select count(*) into n from public.answers where post_id = qid and body = 'Anche io' and place_name is null;
  out := out || case when n = 1 then 'OK 5b: risposta senza luogo come prima | ' else 'ERRORE 5b | ' end;
  -- 6. avvisi: 500 m di partenza
  select column_default into r from information_schema.columns where table_schema='public' and table_name='profiles' and column_name='alert_radius_m';
  out := out || case when r = '500' then 'OK 6: raggio degli avvisi di partenza 500 m | ' else 'ERRORE 6: ' || coalesce(r,'') || ' | ' end;
  raise exception 'RISULTATI V20 (tutto annullato): %', out;
end $t$;
