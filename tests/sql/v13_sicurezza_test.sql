-- Test V13 sicurezza e privacy. Si lancia nello SQL Editor di Supabase (o con execute_sql).
-- Tutto avviene dentro un blocco che alla fine annulla ogni modifica: il database resta com'era.
-- Il risultato è nel messaggio finale: ogni riga è OK o ERRORE.
-- Ultima esecuzione: 30/11/2026 (con V15), 20 controlli su 20 OK.
do $t$
declare
  A uuid := (select id from public.profiles where display_name = 'Alessandro' limit 1);
  G uuid := (select id from public.profiles where display_name = 'Giovanni' limit 1);
  T uuid := (select id from public.profiles where display_name = 'Alessandro Agazzi' limit 1);
  out text := ''; ok boolean; n int; pid uuid; aid uuid; gid uuid; gp uuid; gp2 uuid; g2 uuid; rid uuid;
begin
  ------------------------------------------------------------------ 1. colore profilo
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  begin update public.profiles set color = '"><img src=x onerror=alert(1)>' where id = A; out := out || 'ERRORE 1: colore con codice accettato | ';
  exception when check_violation then out := out || 'OK 1: colore con codice rifiutato | '; end;
  begin update public.profiles set avatar_url = 'https://evil.example/x.png' where id = A; out := out || 'ERRORE 1b: foto esterna accettata | ';
  exception when check_violation then out := out || 'OK 1b: foto esterna rifiutata | '; end;
  reset role;

  ------------------------------------------------------------------ 2. posizione: revoca atomica
  update public.profiles set share_location = true where id in (A, G);
  insert into public.friendships (requester_id, addressee_id, status) values (A, G, 'accepted') on conflict do nothing;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  perform public.share_location(51.46, -0.30, 20, 'exact', 0);
  update public.profiles set share_location = false where id = G;            -- una sola operazione
  reset role;
  select count(*) into n from public.locations where user_id = G;
  out := out || case when n = 0 then 'OK 2: spegnendo la posizione viene cancellata subito | ' else 'ERRORE 2: posizione rimasta | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  perform public.share_location(51.46, -0.30, 20, 'exact', 0);               -- l'app prova a inviarla lo stesso
  reset role;
  select count(*) into n from public.locations where user_id = G;
  out := out || case when n = 0 then 'OK 2b: con interruttore spento il server non salva | ' else 'ERRORE 2b: salvata con interruttore spento | ' end;
  -- la regola di lettura rispetta l'interruttore anche se la riga esistesse ancora
  update public.profiles set share_location = true where id = G;
  insert into public.locations (user_id, lat, lng, accuracy_m, precision, updated_at) values (G, 51.46, -0.30, 20, 'exact', now())
    on conflict (user_id) do update set updated_at = now();
  alter table public.profiles disable trigger profiles_share_off;
  update public.profiles set share_location = false where id = G;            -- simulo una cancellazione fallita
  alter table public.profiles enable trigger profiles_share_off;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  select count(*) into n from public.locations where user_id = G;
  reset role;
  out := out || case when n = 0 then 'OK 2c: interruttore spento = posizione invisibile agli amici | ' else 'ERRORE 2c: amico vede ancora | ' end;

  ------------------------------------------------------------------ 3. blocco lato server
  update public.profiles set share_location = true where id = G;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  perform public.share_location(51.46, -0.30, 20, 'exact', 0);
  pid := public.create_post('q','info',null,'Test blocco',51.46,-0.30,1000,3,'Post di Giovanni per test blocco',null);
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  select count(*) into n from public.locations where user_id = G;
  out := out || case when n = 1 then 'OK 3a: prima del blocco l''amico vede la posizione | ' else 'ERRORE 3a: amico non vede | ' end;
  insert into public.post_follows (user_id, post_id) values (A, pid);         -- V15: Segui va messo prima del blocco (dopo è rifiutato)
  insert into public.user_blocks (blocked) values (G);
  select count(*) into n from public.locations where user_id = G;
  out := out || case when n = 0 then 'OK 3b: dopo il blocco la posizione non si vede | ' else 'ERRORE 3b: posizione ancora visibile | ' end;
  select count(*) into n from public.posts where id = pid;
  out := out || case when n = 0 then 'OK 3c: i post di chi è bloccato non si vedono | ' else 'ERRORE 3c: post visibile | ' end;
  begin insert into public.friendships (requester_id, addressee_id, status) values (A, G, 'pending'); out := out || 'ERRORE 3d: richiesta di amicizia accettata | ';
  exception when others then out := out || 'OK 3d: niente richieste tra bloccati | '; end;
  reset role;
  select count(*) into n from public.friendships where (requester_id = A and addressee_id = G) or (requester_id = G and addressee_id = A);
  out := out || case when n = 0 then 'OK 3e: bloccando si chiude l''amicizia | ' else 'ERRORE 3e: amicizia rimasta | ' end;
  -- anche se A segue la conversazione (da prima del blocco), non riceve avvisi da chi ha bloccato
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  aid := public.add_answer(pid, 'altra risposta', null, null, null);
  reset role;
  select count(*) into n from public.notifications where user_id = A and actor_id = G and post_id = pid;
  out := out || case when n = 0 then 'OK 3f: nessun avviso da chi è bloccato | ' else 'ERRORE 3f: avviso arrivato | ' end;
  delete from public.user_blocks where blocker = A and blocked = G;

  ------------------------------------------------------------------ 8. Segui con avvisi veri
  perform set_config('request.jwt.claims', json_build_object('sub',T,'role','authenticated','email',(select email from auth.users where id=T))::text, true);
  set local role authenticated;
  insert into public.post_follows (post_id) values (pid);
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  aid := public.add_answer(pid, 'risposta di Alessandro', null, null, null);
  reset role;
  select count(*) into n from public.notifications where user_id = T and kind = 'answer_follow' and post_id = pid;
  out := out || case when n = 1 then 'OK 8: chi segue riceve l''avviso | ' else 'ERRORE 8: avvisi a chi segue = ' || n || ' | ' end;

  ------------------------------------------------------------------ 4. segnalazioni e moderazione
  perform set_config('request.jwt.claims', json_build_object('sub',T,'role','authenticated','email',(select email from auth.users where id=T))::text, true);
  set local role authenticated;
  rid := public.report_content('answer', aid, 'offensivo', 'prova');
  begin perform public.moderate_report(rid, 'rimuovi'); out := out || 'ERRORE 4a: un utente normale modera | ';
  exception when others then out := out || 'OK 4a: solo gli amministratori moderano | '; end;
  reset role;
  select count(*) into n from public.notifications where kind = 'report' and user_id in (select user_id from public.app_admins);
  out := out || case when n >= 1 then 'OK 4b: gli amministratori ricevono l''avviso | ' else 'ERRORE 4b: nessun avviso agli amministratori | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  perform public.moderate_report(rid, 'rimuovi');
  reset role;
  select count(*) into n from public.answers where id = aid;
  out := out || case when n = 0 and (select status from public.content_reports where id = rid) = 'rimosso'
                     then 'OK 4c: rimozione dalla moderazione | ' else 'ERRORE 4c: contenuto non rimosso | ' end;

  ------------------------------------------------------------------ 7. gruppi: risposta nello stesso gruppo
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  gid := public.create_group('Test V13 gruppo uno', '', '#30a46c', '');
  g2 := public.create_group('Test V13 gruppo due', '', '#30a46c', '');
  insert into public.group_posts (group_id, author_id, body) values (gid, A, 'discussione') returning id into gp;
  begin insert into public.group_posts (group_id, parent_id, author_id, body) values (g2, gp, A, 'risposta nel gruppo sbagliato');
    out := out || 'ERRORE 7: risposta in un altro gruppo accettata | ';
  exception when others then out := out || 'OK 7: risposta in un altro gruppo rifiutata | '; end;
  insert into public.group_posts (group_id, parent_id, author_id, body) values (gid, gp, A, 'risposta giusta') returning id into gp2;
  begin insert into public.group_posts (group_id, parent_id, author_id, body) values (gid, gp2, A, 'risposta a una risposta');
    out := out || 'ERRORE 7b: risposta a una risposta accettata | ';
  exception when others then out := out || 'OK 7b: si risponde solo alle discussioni | '; end;
  reset role;

  ------------------------------------------------------------------ 6. foto in coda di pulizia
  update public.posts set photo_url = 'https://tigxpqmedwlwthomvunb.supabase.co/storage/v1/object/public/post-photos/' || G || '/test.jpg' where id = pid;
  delete from public.posts where id = pid;
  select count(*) into n from public.storage_cleanup where path = G || '/test.jpg';
  out := out || case when n = 1 then 'OK 6: la foto del post cancellato va in coda di pulizia | ' else 'ERRORE 6: foto non in coda | ' end;

  ------------------------------------------------------------------ 12. limite richieste
  ok := true;
  for n in 1..5 loop ok := public.api_hit(A, 'test', 3); end loop;
  out := out || case when not ok then 'OK 12: oltre il limite le richieste vengono fermate | ' else 'ERRORE 12: limite non applicato | ' end;
  out := out || case when public.is_member_id(A) and not public.is_member_id(gen_random_uuid()) then 'OK 12b: controllo membro dal server | ' else 'ERRORE 12b | ' end;

  raise exception 'RISULTATI V13 (tutto annullato): %', out;
end $t$;
